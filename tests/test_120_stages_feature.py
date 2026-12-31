from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from types import SimpleNamespace  # noqa: E402

from lupa.lua53 import LuaRuntime  # noqa: E402

from features import f_stages  # noqa: E402
from planner_core import Proposal  # noqa: E402


def make_bridge():
    lua = LuaRuntime()
    load_feature = lua.eval("""
        function(src, name)
            local stub = {
                flags = {check_off = true},
                clock = {cur_year = 2, cur_year_tick = 403100},
                writes = 0, slices = 0, syncs = 0,
                stage_forgets = 0, reload_forgets = 0,
            }
            local builder = {
                STAGES_KEY = 'stages',
                stages_state = function() return stub.flags end,
                stages_on = function(which) return not stub.flags[which .. '_off'] end,
                site_put = function(key, flags)
                    assert(key == 'stages')
                    stub.flags = flags
                    stub.writes = stub.writes + 1
                end,
                stages_row = function()
                    if stub.fail_now then error(string.rep('x', 200), 0) end
                    return {stage = 'dig'}
                end,
                reload_row = function() return {conflict_n = 2} end,
                reload_step = function(ms)
                    assert(ms == 15)
                    stub.slices = stub.slices + 1
                    return stub.loading == true
                end,
                projects_read_only = function()
                    return {list = {
                        {id = 1, phase = 'dig'},
                        {id = 2, phase = 'furnish'},
                        {id = 3, phase = 'decorate'},
                        {id = 4, phase = 'done'},
                        {id = 5, phase = 'cancelled'},
                        {id = 6, phase = 'planned'},
                    }}
                end,
                stage_forget = function()
                    stub.stage_forgets = stub.stage_forgets + 1
                    if stub.fail_forget then error('stage forget failed') end
                end,
                reload_forget = function() stub.reload_forgets = stub.reload_forgets + 1 end,
            }
            local modules = {
                ['ai-builder'] = builder,
                ['ai-stages-book'] = {
                    report = function(n) return {limit = n} end,
                    states = function(map)
                        stub.synced = map
                        stub.syncs = stub.syncs + 1
                    end,
                },
                ['ai-status'] = {is_halted = function() return stub.halted end},
            }
            local env = setmetatable({
                reqscript = function(name) return assert(modules[name], name) end,
                df = {global = stub.clock},
            }, {__index = _G})
            assert(load(src, name, 't', env))()
            return env.FEATURE, stub
        end
    """)
    path = ROOT / "lua" / "ai-feat-stages.lua"
    feature, stub = load_feature(path.read_text(encoding="utf-8"), "@" + str(path))
    return lua, feature, stub


def make_context(**cfg):
    return SimpleNamespace(cfg=cfg, memory=SimpleNamespace(ext={}))


@test("bridge mode changes both flags and rejects invalid or repeated settings")
def _():
    lua, feature, stub = make_bridge()
    mode = feature.actions.stages_mode
    invalid = mode(lua.table(check="true", reload=0))
    assert invalid.ok is False and invalid.rejected is True
    assert invalid.error == "stages_mode needs check, reload or live_rock: true or false"

    args = lua.table(check=True, reload=False)
    result = mode(args)
    assert result.ok is True and result.check is True and result.reload is False
    assert result.dry_run is None
    assert stub.flags.check_off is None and stub.flags.reload_off is True

    repeated = mode(args)
    assert repeated.ok is False and repeated.rejected is True
    assert repeated.error == "the bridge is set so already"
    assert stub.writes == 1


@test("bridge mode dry run leaves the saved flags untouched")
def _():
    lua, feature, stub = make_bridge()
    result = feature.actions.stages_mode(lua.table(reload=False, dry_run=True))
    assert result.ok is True and result.dry_run is True
    assert result.check is False and result.reload is False
    assert stub.writes == 0
    assert stub.flags.check_off is True and stub.flags.reload_off is None


@test("live rock ships on and can be switched off through the planner and bridge")
def _():
    lua, feature, stub = make_bridge()
    row = feature.sections.stages()
    assert row.live_rock is True
    proposals = []
    f_stages.mode_rule({"stages": {"live_rock": row.live_rock}}, make_context(stages_live_rock_on=False), proposals, [])
    assert [p.action for p in proposals] == [{"type": "stages_mode", "live_rock": False}]
    assert feature.actions.stages_mode(lua.table(live_rock=False)).ok
    assert feature.sections.stages().live_rock is False and stub.flags.check_off is True


@test("bridge report keeps the other parts when one part fails")
def _():
    _, feature, stub = make_bridge()
    assert feature.sections.stages().now.stage == "dig"
    stub.fail_now = True
    row = feature.sections.stages()
    assert row.check is False and row.reload is True
    assert row.now is None and row.error == "x" * 160
    assert row.load.conflict_n == 2 and row.book.limit == 8


@test("bridge scans in slices and syncs after the cooldown or a clock rewind")
def _():
    _, feature, stub = make_bridge()
    stub.loading = True
    feature.ensure()
    assert stub.slices == 1 and stub.syncs == 0

    stub.loading = False
    feature.ensure()
    assert stub.slices == 2 and stub.syncs == 1
    assert [stub.synced[i] for i in range(1, 7)] == ["ordered", "dug", "dug", "done", "given up", None]

    stub.clock.cur_year += 1
    stub.clock.cur_year_tick = 1100
    feature.ensure()
    assert stub.slices == 3 and stub.syncs == 1

    stub.clock.cur_year_tick = 1101
    feature.ensure()
    assert stub.slices == 4 and stub.syncs == 2

    stub.clock.cur_year_tick = 1100
    feature.ensure()
    assert stub.slices == 5 and stub.syncs == 3


@test("a halted bridge skips the reload scan and book sync")
def _():
    _, feature, stub = make_bridge()
    stub.halted = True
    feature.ensure()
    assert stub.slices == 0 and stub.syncs == 0


@test("load and unload forget both parts and reset the sync clock")
def _():
    _, feature, stub = make_bridge()
    feature.ensure()
    assert stub.syncs == 1

    stub.fail_forget = True
    for count, forget in enumerate((feature.on_load, feature.on_unload), start=1):
        forget()
        assert stub.stage_forgets == stub.reload_forgets == count
        feature.ensure()
        assert stub.syncs == count + 1


@test("planner proposes one mode action containing only the differing flags")
def _():
    ctx = make_context(stages_check_on=False)
    proposals = []
    for snapshot in ({}, {"stages": {"check": False, "reload": True}}, {"stages": {"check": 1}}):
        f_stages.mode_rule(snapshot, ctx, proposals, [])
    assert proposals == []

    f_stages.mode_rule({"stages": {"check": True, "reload": True}}, ctx, proposals, [])
    assert len(proposals) == 1
    assert proposals.pop().action == {"type": "stages_mode", "check": False}

    f_stages.mode_rule({"stages": {"check": True, "reload": False}}, ctx, proposals, [])
    assert len(proposals) == 1
    proposal = proposals[0]
    assert proposal.rule == "stages_mode" and proposal.priority == 5
    assert proposal.action == {"type": "stages_mode", "check": False, "reload": True}


@test("planner notes describe refusals and reload conflicts")
def _():
    ctx = make_context()
    notes = []
    f_stages.note_rule({"stages": {"book": {"worst": {"reason": "water", "n": 1, "of": 0}},
                                  "load": {"conflict_n": True}}}, ctx, [], notes)
    assert notes == []

    snapshot = {"stages": {
        "book": {"worst": {"reason": "aquifer", "n": 3, "of": 8}},
        "load": {"conflict_n": 2},
    }}
    f_stages.note_rule(snapshot, ctx, [], notes)
    assert notes == [
        "places for new works: 3 of 8 asked for this season were refused for one reason: water-bearing rock",
        "after loading: 2 places where two plans or water stand against each other; those tiles wait, the rest goes on",
    ]


@test("planner remembers this cycle's reasons and copies only actions that gain a reason")
def _():
    ctx = make_context()
    ctx.memory.ext["stages"] = {"why": {"old": "last cycle"}}
    action = {"type": "start_project", "kind": "farm"}
    proposal = Proposal("farm", action, "x" * 150, 10)
    ignored = Proposal("other", {"type": "start_project", "kind": 7}, "ignored", 10)
    proposals = [proposal, ignored]

    f_stages.why_filter({}, ctx, proposals, [])
    assert proposals == [proposal, ignored]
    assert proposal.action == {"type": "start_project", "kind": "farm"}
    assert ctx.memory.ext["stages"]["why"] == {"farm": "x" * 140}
    f_stages.why_filter({}, ctx, [], [])
    assert ctx.memory.ext["stages"]["why"] == {"farm": "x" * 140}

    enriched = f_stages.with_why(action, ctx.memory)
    assert enriched is not action and enriched == {**action, "why": "x" * 140}
    assert f_stages.with_why(enriched, ctx.memory) is enriched
    for memory in (None, SimpleNamespace(), SimpleNamespace(ext=[])):
        assert f_stages.with_why(action, memory) is action
        f_stages.why_filter({}, SimpleNamespace(memory=memory), proposals, [])


if __name__ == "__main__":
    sys.exit(finish())
