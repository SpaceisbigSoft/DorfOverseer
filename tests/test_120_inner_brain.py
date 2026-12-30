from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

# Exercise the planner and the Lua dispatch for bridges inside the fort.
from contextlib import contextmanager  # noqa: E402
from unittest.mock import patch  # noqa: E402

import features  # noqa: E402
import planner_inner_bridge as P  # noqa: E402
import planner_mechanisms as M  # noqa: E402
import planner_siege_lane as L  # noqa: E402
from design_rules import PRESET_SLIDERS  # noqa: E402
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, Memory, Proposal  # noqa: E402

features.load()
ON = {"on": True, "raise": True}
OFF = {"on": False, "raise": False}
GATE = {"id": 1, "kind": "surface", "x": 20, "y": 50, "z": 100, "sealed": True, "gatehouse": "none",
        "equipment": [{"id": 5, "kind": "hatch"}]}
PARTS = "a bridge inside the fort: its lever and link"


class Ctx:
    def __init__(self, memory=None, citizens=60, now=1_000_000, traits=None, **cfg):
        self.cfg = {**PLANNER_CONFIG, **P.CONFIG, **cfg}
        self.memory = Memory() if memory is None else memory
        self.traits = {"militarism": 20, "fortification": 70} if traits is None else traits
        self.rules, self.citizens, self.now = {}, citizens, now


def report(**kw):
    return {"switches": dict(ON), "bridges": [], "links": 0, **kw}


def fort(**kw):
    return {
        "date": {"year": 250, "tick": 1000}, "dwarves": {"total": 60, "in_squads": 10}, "civ_alert": False,
        "others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 0}, "settings": {},
        "stocks": {"food": 900, "drink": 900}, "entrances": {"entrances": [dict(GATE)], "free_mechanisms": 9},
        "military": {"squads": []}, "defence": {"switches": dict(ON), "works": [], "breach": {"known": 1}},
        "inner_bridges": report(), **kw,
    }


def ask(rule, s, ctx=None):
    proposals, notes = [], []
    rule(s, Ctx() if ctx is None else ctx, proposals, notes)
    return proposals, notes


def actions(proposals):
    return [p.action for p in proposals]


@contextmanager
def lane_quiet(value=True):
    original = L.lane_quiet
    L.lane_quiet = lambda s, memory, traits, cfg: value
    try:
        yield
    finally:
        L.lane_quiet = original


@test("War-hold and Hermit hold want a bridge once they meet the citizen minimum")
def _():
    ctx = Ctx(inner_bridge_fortification=999)
    for name in ("War-hold", "Hermit hold"):
        traits = dict(PRESET_SLIDERS[name])
        assert P.wants_one(traits, 49, ctx.cfg) == (False, "")
        assert P.wants_one(traits, 50, ctx.cfg) == (True, f"{name} with 50 dwarves")
    assert P.wants_one(PRESET_SLIDERS["War-hold"], None, ctx.cfg) == (False, "")


@test("Monastery needs a high Fortification slider, and a malformed slider cannot qualify")
def _():
    cfg = Ctx().cfg
    traits = dict(PRESET_SLIDERS["Monastery"])
    assert P.wants_one(traits, 60, cfg) == (False, "")
    traits["fortification"] = 70
    assert P.wants_one(traits, 60, cfg) == (True, "Fortification 70")
    traits["fortification"] = cfg["inner_bridge_fortification"]
    assert P.wants_one(traits, 60, cfg) == (True, "Fortification 50")
    for bad in (None, [], "high", False, float("nan")):
        traits["fortification"] = bad
        assert P.wants_one(traits, 60, cfg) == (False, "")


@test("the largest share supplies the fort type for a mixed design")
def _():
    cfg = Ctx().cfg
    with patch.object(P, "mix_of", return_value=[("Hermit hold", 60), ("Monastery", 40)]):
        assert P.wants_one({}, 60, cfg) == (True, "Hermit hold with 60 dwarves")
    with patch.object(P, "mix_of", return_value=[("Monastery", 60), ("War-hold", 40)]):
        assert P.wants_one({}, 60, cfg) == (False, "")


@test("the switch rule proposes both settings together with priority six")
def _():
    s = fort()
    assert ask(P.switch_rule, s) == ([], [])
    for ctx, want in (
        (Ctx(inner_bridge_raise_on=False), {"on": True, "raise": False}),
        (Ctx(inner_bridge_on=False), OFF),
    ):
        proposals, notes = ask(P.switch_rule, s, ctx)
        assert notes == [] and len(proposals) == 1
        assert proposals[0] == Proposal("inner_bridge_switch", {"type": "inner_bridge_switch", "switches": want},
                                        "the switches of the bridges inside the fort as the settings have them", 6)

    s["inner_bridges"]["switches"] = {"on": 1, "raise": True}
    assert actions(ask(P.switch_rule, s)[0]) == [{"type": "inner_bridge_switch", "switches": ON}]


@test("the off hook clears either live switch with priority one")
def _():
    s = fort()
    for switches in (ON, {"on": True}, {"raise": True}):
        s["inner_bridges"]["switches"] = switches
        proposals, notes = ask(P.off, s)
        assert notes == []
        assert proposals == [Proposal("inner_bridge_switch", {"type": "inner_bridge_switch", "switches": OFF},
                                      "switch off the bridges inside the fort", 1)]
    for switches in (OFF, {}, [], {"other": True}, {"on": 1}):
        s["inner_bridges"]["switches"] = switches
        assert ask(P.off, s) == ([], [])


@test("unread reports are ignored by the rules, the journal cycle, and mechanism demand")
def _():
    cases = [fort(inner_bridges=value) for value in (None, [], 17, {"error": None, "switches": ON})]
    cases += [fort(_errors=errors) for errors in (["inner_bridges"], {"inner_bridges": "unread"})]
    missing = fort()
    del missing["inner_bridges"]
    cases.append(missing)
    ctx = Ctx()
    ctx.memory.ext["inner_bridge"] = {"wanted": True, "seen": {"1": "building"}}
    for s in cases:
        assert P.section(s) == {}
        for rule in (P.rule, P.switch_rule, P.off):
            assert ask(rule, s, ctx) == ([], [])
        assert P.mechanisms_ahead(s, ctx.memory) == (0, "")
        assert P.note(s, ctx.memory, ctx.cfg) == []
    assert ctx.memory.ext["inner_bridge"] == {"wanted": True, "seen": {"1": "building"}}
    assert P.journal({}, ctx.memory) == []


@test("when switched off there is no work proposal, even with a bridge and links waiting")
def _():
    s = fort(inner_bridges=report(switches=OFF, bridges=[{"id": 4, "state": "asked"}], links=5))
    ctx = Ctx(inner_bridge_on=False)
    for rule in (P.rule, P.switch_rule, P.off):
        assert ask(rule, s, ctx) == ([], [])
    assert ask(P.rule, s) == ([], [])
    s["inner_bridges"]["switches"] = ON
    assert ask(P.rule, s, ctx) == ([], [])
    s["inner_bridges"]["switches"] = {"on": 1}
    assert ask(P.rule, s) == ([], [])


@test("a young fort, an unrestful lane, and a lane short of links each defer the work")
def _():
    s = fort()
    ctx = Ctx()
    with patch.object(P, "young_fort", return_value=True):
        assert ask(P.rule, s, ctx) == ([], [])
    with lane_quiet(False):
        assert ask(P.rule, s, ctx) == ([], [])
    with lane_quiet(), patch.object(L, "_links_short", return_value=True):
        assert ask(P.rule, s, ctx) == ([], [])
    assert ctx.memory.ext["inner_bridge"]["wanted"] is True


@test("a neck search precedes links and gives the reason for wanting a bridge")
def _():
    s = fort(inner_bridges=report(links=2, refused=[]))
    cases = (
        (Ctx(), "Fortification 70"),
        (Ctx(traits=PRESET_SLIDERS["War-hold"], inner_bridge_fortification=999), "War-hold with 60 dwarves"),
    )
    with lane_quiet():
        for ctx, why in cases:
            proposals, notes = ask(P.rule, s, ctx)
            assert notes == [] and actions(proposals) == [{"type": "inner_bridge", "op": "search"}]
            assert proposals == [Proposal("inner_bridge", proposals[0].action, f"look for a bridge inside the fort: {why}", 5)]
            assert ctx.memory.ext["inner_bridge"]["wanted"] is True


@test("a small fort, a zero neck cap, and an existing neck each prevent a search")
def _():
    s = fort()
    with lane_quiet():
        assert ask(P.rule, s, Ctx(citizens=49)) == ([], [])
        assert ask(P.rule, s, Ctx(inner_bridge_max=0)) == ([], [])
        ctx = Ctx()
        s["inner_bridges"]["bridges"] = [{"id": 4, "who": "neck", "state": "given_up"}]
        assert ask(P.rule, s, ctx) == ([], [])
        assert ctx.memory.ext["inner_bridge"]["wanted"] is False


@test("a refused neck gives a note and can be searched again when the retry expires")
def _():
    s = fort(inner_bridges=report(refused={"neck": {"why": "no safe lever site", "retry_days": 2}}))
    ctx = Ctx()
    with lane_quiet():
        assert ask(P.rule, s, ctx) == ([], ["no place for a bridge inside the fort: no safe lever site"])
        assert ctx.memory.ext["inner_bridge"]["wanted"] is False
        s["inner_bridges"]["links"] = 1
        assert actions(ask(P.rule, s, ctx)[0]) == [{"type": "inner_bridge", "op": "links"}]
        s["inner_bridges"]["refused"]["neck"]["retry_days"] = 0
        proposals, notes = ask(P.rule, s, ctx)
        assert actions(proposals) == [{"type": "inner_bridge", "op": "search"}] and notes == []
        assert ctx.memory.ext["inner_bridge"]["wanted"] is True


@test("only the lowest eligible id gets a step, including a ready row at the neck stage")
def _():
    s = fort(inner_bridges=report(links=3))
    ignored = [
        {"id": 0, "state": "ready"},
        {"id": 1, "state": "testing", "stage": "neck"},
        {"id": 2, "state": "up"},
        {"id": 3, "state": "given_up"},
        {"id": [], "state": "asked"},
    ]
    with lane_quiet(), patch.object(P, "gates_need", return_value=4):
        for state, stage in (("asked", "site"), ("building", "lever"), ("ready", "neck")):
            s["inner_bridges"]["bridges"] = [{"id": 12, "state": "asked"}, *ignored,
                                             {"id": 8, "state": state, "stage": stage, "neck": {"x": 5}}]
            proposals, notes = ask(P.rule, s)
            act = {"type": "inner_bridge", "op": "step", "id": 8, "gates": 4}
            assert notes == [] and proposals == [
                Proposal("inner_bridge", act, f"a bridge inside the fort, its lever on the safe side ({stage})", 5),
            ]


@test("a waiting step is asked once per day for its own id")
def _():
    row = {"id": 6, "state": "building"}
    s = fort(inner_bridges=report(bridges=[row], links=2))
    ctx = Ctx()
    start = ctx.now
    with lane_quiet(), patch.object(P, "gates_need", return_value=0):
        assert actions(ask(P.rule, s, ctx)[0]) == [{"type": "inner_bridge", "op": "step", "id": 6, "gates": 0}]
        assert ctx.memory.ext["inner_bridge"]["asked"] == {"6": start}
        row["wait"] = "construction"
        ctx.now = start + TICKS_PER_DAY - 1
        assert ask(P.rule, s, ctx) == ([], [])
        row["id"] = 7
        assert actions(ask(P.rule, s, ctx)[0])[0]["id"] == 7
        row["id"] = 6
        ctx.now = start + TICKS_PER_DAY
        assert actions(ask(P.rule, s, ctx)[0])[0]["id"] == 6
        assert ctx.memory.ext["inner_bridge"]["asked"] == {"6": ctx.now, "7": ctx.now - 1}


@test("the mechanism reserve counts were cells, gates, and kill zones")
def _():
    demand = [("were cells", 2, ""), ("gates", 3, ""), ("kill zones", 4, ""),
              ("inner bridges", 6, ""), ("gates", 1, "another gate")]
    s, ctx = fort(), Ctx()
    with patch.object(M, "mechanism_demand", return_value=demand) as asked:
        assert P.gates_need(s, ctx.cfg, ctx.memory) == 10
    asked.assert_called_once_with(s, ctx.cfg, ctx.memory)


@test("known free mechanisms must cover the gate reserve before the inner bridge's lever or link")
def _():
    row = {"id": 6, "state": "building", "mechanisms": 3}
    s = fort(inner_bridges=report(bridges=[row], links=2))
    ctx = Ctx()
    with lane_quiet(), patch.object(L, "_links_short", return_value=False), patch.object(P, "gates_need", return_value=4):
        for stage, wants in (("link", None), ("build", "lever")):
            row.update(stage=stage, wants=wants)
            for k in ("asked", "same"):
                ctx.memory.ext.get("inner_bridge", {}).pop(k, None)
            s["entrances"]["free_mechanisms"] = 6
            assert ask(P.rule, s, ctx) == ([], ["a bridge inside the fort waits for mechanisms: the gates come first"])
            assert "asked" not in ctx.memory.ext["inner_bridge"]
            for free in (7, None, []):
                s["entrances"]["free_mechanisms"] = free
                assert actions(ask(P.rule, s, ctx)[0]) == [{"type": "inner_bridge", "op": "step", "id": 6, "gates": 4}]
        ctx.memory.ext["inner_bridge"].pop("same")
        s["entrances"]["free_mechanisms"] = 0
        row.update(stage="build", wants=None)
        assert actions(ask(P.rule, s, ctx)[0])[0]["op"] == "step"
        row.update(stage="link", mechanisms=0)
        assert actions(ask(P.rule, s, ctx)[0])[0]["op"] == "step"


@test("links are asked only below their cap and only when the report has some")
def _():
    sec = report(bridges=[{"id": 2, "who": "neck", "state": "ready"}, {"who": []}], links=2)
    s = fort(inner_bridges=sec)
    with lane_quiet():
        assert actions(ask(P.rule, s)[0]) == [{"type": "inner_bridge", "op": "links"}]
        sec["bridges"].append({"id": 3, "who": "link:gate", "state": "given_up"})
        assert ask(P.rule, s, Ctx(inner_bridge_links_max=1)) == ([], [])
        assert actions(ask(P.rule, s, Ctx(inner_bridge_links_max=2))[0]) == [{"type": "inner_bridge", "op": "links"}]
        for value in (0, None, {}):
            sec["links"] = value
            assert ask(P.rule, s, Ctx(inner_bridge_links_max=2)) == ([], [])


@test("mechanism demand sums pending rows and reserves three for a wanted neck")
def _():
    ctx = Ctx()
    sec = report()
    s = fort(inner_bridges=sec)
    assert P.mechanisms_ahead(s, ctx.memory) == (0, "")
    ctx.memory.ext["inner_bridge"] = {"wanted": True}
    for empty in ([], {}):
        sec["bridges"] = empty
        assert P.mechanisms_ahead(s, ctx.memory) == (3, PARTS)
    sec["bridges"] = [{"who": "neck", "state": "ready", "stage": "neck", "mechanisms": 9},
                      {"state": "up", "mechanisms": 8}, {"state": "given_up", "mechanisms": 7}]
    assert P.mechanisms_ahead(s, ctx.memory) == (0, "")
    sec["bridges"] += [{"state": "asked", "mechanisms": 2}, {"state": "building", "mechanisms": 3},
                       {"state": "testing", "mechanisms": 4}, {"state": "asked", "mechanisms": []}, []]
    assert P.mechanisms_ahead(s, ctx.memory) == (9, PARTS)
    sec["switches"] = {"on": False, "raise": True}
    assert P.mechanisms_ahead(s, ctx.memory) == (0, "")
    sec.update(switches=ON, bridges=[{"state": "asked", "mechanisms": 0}])
    assert P.mechanisms_ahead(s, ctx.memory) == (0, "")


@test("the journal records one line per bridge milestone or movement")
def _():
    ctx = Ctx()
    old = {"id": 1, "state": "ready", "x": 1, "y": 2}
    new = {"id": 2, "state": "building", "x": 4, "y": 5}
    failed = {"id": 3, "state": "asked"}
    sec = report(bridges=[old, new, failed])
    s = fort(inner_bridges=sec)
    assert P.note(s, ctx.memory, ctx.cfg) == []
    assert P.journal(s, ctx.memory) == []

    new["state"] = "ready"
    failed.update(state="given_up", given_up="no reachable lever")
    sec["last"] = {"id": 1, "up": True, "why": "hostiles near the bridge", "tick": 1001}
    old["state"] = "up"
    for _ in range(2):
        assert P.note(s, ctx.memory, ctx.cfg) == []
    sec["last"] = {"id": 1, "up": False, "why": "the way is clear", "tick": 1002}
    old["state"] = "ready"
    for _ in range(2):
        P.note(s, ctx.memory, ctx.cfg)

    assert P.journal(s, ctx.memory) == [
        {"kind": "defence", "text": "a bridge now stands inside the fort at x4 y5, its lever on the safe side"},
        {"kind": "defence", "text": "a bridge inside the fort was given up: no reachable lever"},
        {"kind": "defence", "text": "a bridge inside the fort was raised: hostiles near the bridge"},
        {"kind": "defence", "text": "a bridge inside the fort was let down: the way is clear"},
    ]
    assert P.journal(s, ctx.memory) == []
    assert ctx.memory.ext["inner_bridge"]["seen"] == {"1": "ready", "2": "ready", "3": "given_up"}
    assert ctx.memory.ext["inner_bridge"]["last"] == 1002


@test("the journal keeps the newest six lines and tolerates junk fields")
def _():
    ctx = Ctx()
    ctx.memory.ext["inner_bridge"] = []
    sec = report(bridges={}, last={"tick": [], "up": []}, refused=[])
    s = fort(inner_bridges=sec)
    assert P.note(s, ctx.memory, ctx.cfg) == []
    sec["bridges"] = [False, {"id": [], "state": "ready"}, {"id": 12, "state": []}]
    for tick in range(8):
        sec["last"] = {"up": True, "why": f"report {tick}", "tick": tick}
        assert P.note(s, ctx.memory, ctx.cfg) == []
    assert P.journal(s, ctx.memory) == [
        {"kind": "defence", "text": f"a bridge inside the fort was raised: report {tick}"} for tick in range(2, 8)
    ]


@test("the Lua feature dispatches actions, reports, and lifecycle calls")
def _():
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime()
    load_feature = lua.eval("""
        function(src)
            local calls, work = {}, {}
            local function recorder(name)
                return function(...)
                    calls[#calls + 1] = table.pack(name, ...)
                    if name == 'keep_ground' then error('keep_ground failed') end
                    return {ok = true, links = 2}
                end
            end
            for _, name in ipairs({'search', 'ask_links', 'step', 'raise', 'lower', 'cancel',
                                   'set_switches', 'report', 'unload', 'keep_ground', 'watch_ensure'}) do
                work[name] = recorder(name)
            end
            local env = setmetatable({reqscript = function(name)
                assert(name == 'ai-inner-bridge')
                return work
            end}, {__index = _G})
            assert(load(src, '@lua/ai-feat-inner_bridge.lua', 't', env))()
            return env.FEATURE, calls, env.PART_VERSION
        end
    """)
    feature, calls, version = load_feature((ROOT / "lua" / "ai-feat-inner_bridge.lua").read_text(encoding="utf-8"))
    assert feature["name"] == "inner_bridge" and version == "0.110.0"
    assert sorted(feature["dry_ok"].values()) == ["inner_bridge", "inner_bridge_switch"]

    def args(index):
        call = calls[index]
        return tuple(call[i] for i in range(1, call["n"] + 1))

    def work(op, **kw):
        return feature["actions"]["inner_bridge"](lua.table_from({"op": op, **kw}))

    assert work("search", dry_run=True)["ok"] is True
    assert work("links")["ok"] is True
    assert [args(i) for i in range(1, 4)] == [("search", True), ("ask_links", False), ("watch_ensure",)]
    assert work("step", id=5.0, gates=3.0, dry_run=True)["ok"] is True
    name, bridge_id, opts, dry = args(4)
    assert (name, bridge_id, opts["gates"], dry) == ("step", 5, 3, True)
    work("step", id=2.5, gates="3", dry_run=True)
    name, bridge_id, opts, dry = args(5)
    assert (name, bridge_id, opts["gates"], dry) == ("step", None, 0, True)
    work("raise", id=5, why="é" * 81, dry_run=True)
    work("lower", id=5, why=False, dry_run=True)
    work("cancel", id=5, dry_run=True)
    assert args(6) == ("raise", 5, "é" * 80, True)
    assert args(7) == ("lower", 5, "", True)
    assert args(8) == ("cancel", 5, True)
    rejected = work("unknown", dry_run=True)
    assert rejected["ok"] is False and rejected["rejected"] is True and rejected["error"] == "no such step"

    switch = feature["actions"]["inner_bridge_switch"]
    assert switch(lua.table(switches=True))["rejected"] is True
    assert switch(lua.table(switches=lua.table_from(OFF), dry_run=True))["ok"] is True
    name, switches, dry = args(9)
    assert (name, switches["on"], switches["raise"], dry) == ("set_switches", False, False, True)
    assert feature["sections"]["inner_bridges"]()["links"] == 2
    feature["on_load"]()
    feature["ensure"]()
    feature["on_unload"]()
    assert [args(i) for i in range(10, 16)] == [
        ("report",), ("unload",), ("keep_ground",), ("watch_ensure",), ("watch_ensure",), ("unload",),
    ]


if __name__ == "__main__":
    sys.exit(finish())
