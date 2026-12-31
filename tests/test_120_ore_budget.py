from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import json  # noqa: E402
from types import SimpleNamespace  # noqa: E402
from unittest.mock import patch  # noqa: E402

from features import f_ore_budget as feature  # noqa: E402
import planner_ore_budget as b  # noqa: E402
from planner_config import PLANNER_CONFIG  # noqa: E402

CFG = {**PLANNER_CONFIG, **b.CONFIG}
from planner_core import Proposal, TICKS_PER_DAY  # noqa: E402


def _state(bars=0, ore=0, people=100, squads=0):
    return {
        "dwarves": {"total": people, "in_squads": squads},
        "industry": {"ore_stock": ore},
        "military": {"gear": {"bars": {"IRON": bars}}},
    }


def _vein(count=30, rule="ore", metal="IRON", **extra):
    return Proposal(rule, {"type": "mine_ore", "metal": metal, "count": count, **extra}, "a vein", 5)


@test("The open ore cap follows population, configuration and the Mining slider")
def _():
    s = _state()
    assert b.cap(s, {}) == 360
    assert b.cap(s, dict(CFG, ore_budget_base=20, ore_budget_per_dwarf=2)) == 220
    s["settings"] = {"traits": {"mining": 150}}
    assert b.cap(s, CFG) == 1018
    s["settings"] = {"traits": {"mining": []}}
    assert b.cap(s, CFG) == 360
    assert b.cap({"dwarves": {"total": True}, "settings": []}, CFG) == 60


@test("Missing or junk counters read as zero and junk actions and replies are ignored")
def _():
    p = _vein()
    assert b.opened(None) == 0
    assert b.opened(SimpleNamespace()) == 0
    assert b.opened(SimpleNamespace(ext=[])) == 0
    memory = SimpleNamespace(ext={})
    assert b.opened(memory) == 0
    for junk in ([], {"tiles": "15"}, {"tiles": True}, {"tiles": -2}):
        memory.ext["ore_budget"] = junk
        assert b.opened(memory) == 0
        for tiles in (0, -3, True, None, "3"):
            b.record(p.action, {"ok": True, "tiles": tiles}, memory, 5)
        b.record(None, {"ok": True}, memory, 5)
        b.record(p.action, [], memory, 5)
        assert memory.ext["ore_budget"] == junk
    b.record(p.action, {"ok": True, "tiles": 3}, memory, 6)
    assert memory.ext["ore_budget"] == {"tiles": 3, "last": 6}
    b.record(p.action, {"ok": True}, None, 7)


@test("Useful ore accounts for bars, ore boulders and the proposing rule")
def _():
    s = _state(bars=35, ore=2)
    s["military"]["gear"]["bars"]["STEEL"] = 5
    assert b.useful(s, _vein(), CFG) == 2
    assert b.useful(s, _vein(rule="prospect"), CFG) == 28
    assert b.useful(s, _vein(rule="saga_vein"), CFG) == 28
    s["industry"]["ore_stock"] = 40
    assert b.useful(s, _vein(), CFG) == 0
    assert b.useful(s, _vein(rule="prospect"), CFG) == 0
    assert b.useful(s, _vein(rule="gear_ore"), CFG) == 30
    assert b.useful(s, _vein(metal="GEM"), CFG) == 30
    assert b.useful({}, _vein(), CFG) == 30
    assert b.useful(_state(ore="2"), _vein(), CFG) == 30
    assert b.useful(_state(bars=True), _vein(), CFG) == 30


@test("Need uses the squad reserve and requires both stores to be reported")
def _():
    assert b.need(_state(bars=5, ore=1))
    assert not b.need(_state(bars=6, ore=1))
    assert b.need(_state(bars=11, ore=2, squads=10))
    assert not b.need(_state(bars=12, ore=2, squads=10))
    assert b.need(_state(bars=5, ore=1, squads=[]))
    assert not b.need({})
    assert not b.need(_state(bars=0, ore=None))
    assert not b.need(_state(bars="0", ore=0))
    s = _state()
    s["military"]["gear"]["bars"] = {}
    assert b.need(s)


@test("A poor fort keeps the original proposal and action at full count")
def _():
    p = _vein()
    action = p.action
    proposals, notes = [p], []
    b.rule(_state(), SimpleNamespace(ext={}), CFG, proposals, notes)
    assert len(proposals) == 1 and proposals[0] is p
    assert p.action is action and p.action["count"] == 30 and p.reason == "a vein"
    assert notes == []


@test("A whole vein smaller than the minimum can still be mined")
def _():
    p = _vein(count=4)
    action = p.action
    proposals, notes = [p], []
    memory = SimpleNamespace(ext={"ore_budget": {"tiles": 356}})
    b.rule(_state(bars=46), memory, CFG, proposals, notes)
    assert len(proposals) == 1 and proposals[0] is p
    assert p.action is action and p.reason == "a vein"
    assert notes == []


@test("Five useful tiles of a larger vein are dropped with one stores note")
def _():
    proposals, notes = [_vein(), _vein(metal="COPPER")], []
    b.rule(_state(bars=45), None, CFG, proposals, notes)
    assert proposals == []
    assert notes == ["no vein mined: bars and ore enough in store"]


@test("Each limiting bound is explained and other actions keep their order and identity")
def _():
    quarry = Proposal("quarry", {"type": "quarry", "count": 20}, "stone", 4)
    tunnel = Proposal("explore", {"type": "explore_dig", "count": 20}, "a tunnel", 3)
    for bars, used, why in ((38, 0, "what the fort can use"), (0, 348, "348 of 360 tiles of open ore")):
        p = _vein(rule="prospect", prospect=True)
        original = p.action
        proposals, notes = [quarry, p, tunnel], []
        memory = SimpleNamespace(ext={"ore_budget": {"tiles": used}})
        b.rule(_state(bars=bars, ore=18 if bars else 0), memory, CFG, proposals, notes)
        assert len(proposals) == 3
        assert proposals[0] is quarry and proposals[1] is p and proposals[2] is tunnel
        assert p.action == dict(original, count=12)
        assert p.action is not original and original["count"] == 30
        assert p.reason == f"a vein (12 of 30 tiles: {why})"
        assert notes == []


@test("A fort at its cap with enough in reserve drops the vein")
def _():
    memory = SimpleNamespace(ext={"ore_budget": {"tiles": 360}})
    proposals, notes = [_vein()], []
    b.rule(_state(bars=20), memory, CFG, proposals, notes)
    assert proposals == []
    assert notes == ["no vein mined: 360 of 360 tiles of open ore for 100 dwarves"]


@test("Need permits a small dig at the cap after 28 days or with no prior dig")
def _():
    s = _state()
    memory = SimpleNamespace(ext={"ore_budget": {"tiles": 360, "last": 0}})
    gap = 28 * TICKS_PER_DAY
    with patch.object(b, "abs_tick", return_value=gap - 1):
        proposals, notes = [_vein()], []
        b.rule(s, memory, CFG, proposals, notes)
        assert proposals == []
        assert notes == ["no vein mined: 360 of 360 tiles of open ore for 100 dwarves"]
    with patch.object(b, "abs_tick", return_value=gap):
        p, prospect = _vein(), _vein(rule="prospect")
        action = p.action
        proposals, notes = [p, prospect], []
        b.rule(s, memory, CFG, proposals, notes)
        assert len(proposals) == 1 and proposals[0] is p
        assert p.action is not action and p.action == dict(action, count=10)
        assert prospect.action["count"] == 30
        assert notes == ["no vein mined: 360 of 360 tiles of open ore for 100 dwarves"]
    del memory.ext["ore_budget"]["last"]
    p = _vein(count=6)
    action = p.action
    proposals, notes = [p], []
    b.rule(s, memory, CFG, proposals, notes)
    assert len(proposals) == 1 and proposals[0] is p
    assert p.action is not action and p.action["count"] == 6
    assert notes == []


@test("Gem veins use open ore allowance even when metal stores are full")
def _():
    s = _state(bars=75, ore=30)
    p = _vein(rule="prospect", metal="GEM", prospect=True)
    memory = SimpleNamespace(ext={"ore_budget": {"tiles": 348}})
    proposals, notes = [p], []
    b.rule(s, memory, CFG, proposals, notes)
    assert len(proposals) == 1 and proposals[0] is p
    assert p.action["count"] == 12 and p.action["metal"] == "GEM"
    assert p.reason == "a vein (12 of 30 tiles: 348 of 360 tiles of open ore)"
    assert notes == []
    b.record(p.action, {"ok": True, "tiles": 12}, memory, 5)
    assert b.opened(memory) == 360
    b.rule(s, memory, CFG, proposals, notes)
    assert proposals == []
    assert notes == ["no vein mined: 360 of 360 tiles of open ore for 100 dwarves"]


@test("Only a switch set to True enables the filter")
def _():
    p = _vein()
    action = p.action
    proposals, notes = [p], ["existing note"]
    for cfg in ({}, {"ore_budget_on": False}, {"ore_budget_on": 1}):
        b.rule(_state(bars=80), None, cfg, proposals, notes)
        assert len(proposals) == 1 and proposals[0] is p
        assert p.action is action and p.reason == "a vein"
        assert notes == ["existing note"]


@test("The recorder adds successful digs and the counter survives JSON")
def _():
    memory = SimpleNamespace(ext={})
    action = _vein().action
    record = feature.FEATURE["record"]
    record(action, {"ok": True, "tiles": 12}, memory, 100)
    record(action, {"ok": False, "tiles": 5}, memory, 101)
    record(action, {"ok": 1, "tiles": 5}, memory, 102)
    record(action, {"ok": True, "dry_run": True, "tiles": 5}, memory, 103)
    record({"type": "quarry", "count": 5}, {"ok": True}, memory, 104)
    assert memory.ext == {"ore_budget": {"tiles": 12, "last": 100}}
    restored = SimpleNamespace(ext=json.loads(json.dumps(memory.ext)))
    assert b.opened(restored) == 12
    record(action, {"ok": True}, restored, 105)
    assert restored.ext == {"ore_budget": {"tiles": 42, "last": 105}}
    record(action, {"ok": True, "new_tiles": 0, "tiles": 5}, restored, 106)
    assert restored.ext == {"ore_budget": {"tiles": 42, "last": 105}}
    assert b.opened(memory) == 12


@test("Feature hooks swallow errors and a failed filter leaves proposals as they were")
def _():
    ctx = SimpleNamespace(memory=SimpleNamespace(ext={}), cfg={**PLANNER_CONFIG, **feature.FEATURE["config"]})
    p, q = _vein(), _vein()
    first_action, second_action = p.action, q.action
    proposals, notes = [p, q], ["existing note"]
    [(phase, run)] = feature.FEATURE["rules"]
    assert phase == "filter"
    with patch.object(b, "useful", side_effect=[12, RuntimeError("unavailable")]):
        run(_state(), ctx, proposals, notes)
    assert len(proposals) == 2 and proposals[0] is p and proposals[1] is q
    assert p.action is first_action and q.action is second_action
    assert p.reason == q.reason == "a vein"
    assert notes == ["existing note"]
    run(_state(bars=38), ctx, proposals, notes)
    assert p.action["count"] == q.action["count"] == 12
    with patch.object(b, "record", side_effect=RuntimeError("unavailable")):
        feature.FEATURE["record"](p.action, {"ok": True}, ctx.memory, 0)
    assert ctx.memory.ext == {}


@test("Embark books only fresh ore marks across two orders for the same vein")
def embark_ore_budget():
    from harness import need_lua
    need_lua()
    from embark_world import Embark
    from planner import Memory, plan, record
    from planner_core import PLANNER_CONFIG as planner_config

    game = Embark("flat")
    game.lua.execute("""
        local W = ...
        local z = 58
        for x = 64, 79 do
            W.set(x, 66, z, 'FLOOR', {hidden=false, outside=false, sub=true})
            for y = 67, 69 do
                W.set(x, y, z, 'WALL', {hidden=y > 67, outside=false, sub=true, ore=true})
            end
        end
        W.people(68, 66, z)
    """, game.W)
    industry = game.mod("ai-bridge").SECTIONS.industry
    cfg = dict(planner_config, ore_budget_base=24, ore_budget_per_dwarf=0)
    memory = Memory()

    def read():
        report = game.call(industry)
        if isinstance(report, tuple):
            report = report[0]
        s = _state(bars=38, ore=0, people=7)
        clock = game.g.df["global"]
        s.update(date={"year": clock.cur_year, "tick": clock.cur_year_tick},
                 industry=report, buildings={"other": {"FarmPlot": 1}, "furnaces": {"Smelter": 1}},
                 labor={"miners": 2, "dig": len(game.W.marked())}, stocks={"food": 140, "drink": 140},
                 settings={}, projects={"open": []}, moods={}, supplies={"fuel": 30}, orders=[])
        return s

    for _ in range(2):
        state = read()
        assert state["industry"]["ores"]["IRON"]["ore"] == "HEMATITE"
        proposals, notes = plan(state, memory, cfg)
        mines = [p for p in proposals if p.rule == "ore"]
        assert len(mines) == 1, notes
        proposal = mines[0]
        args = {k: v for k, v in proposal.action.items() if k != "type"}
        assert args == {"metal": "IRON", "count": 12}, args
        before = len(game.W.marked())
        preview = game.act("mine_ore", **args, dry_run=True)
        assert preview["ok"] and preview["dry_run"] and len(game.W.marked()) == before, preview
        record([(proposal, preview)], state, memory, cfg)
        assert b.opened(memory) == before
        reply = game.act("mine_ore", **args)
        assert reply["ok"] and len(game.W.marked()) > before, reply
        record([(proposal, reply)], state, memory, cfg)
        memory = Memory.from_dict(json.loads(json.dumps(memory.to_dict())))
        assert b.opened(memory) == len(game.W.marked()), (b.opened(memory), len(game.W.marked()), reply)
        game.W.tick(8 * TICKS_PER_DAY)

    state = read()
    proposals, notes = plan(state, memory, cfg)
    assert not any(p.action.get("type") == "mine_ore" for p in proposals)
    assert "no vein mined: 18 of 24 tiles of open ore for 7 dwarves" in notes, notes
    proposals, _ = plan(state, memory, dict(cfg, ore_budget_on=False))
    [unlimited] = [p for p in proposals if p.rule == "ore"]
    assert unlimited.action["count"] == 40

    assert game.work() == 18
    assert not len(game.W.marked())
    game.lua.execute("""
        -- Embark finishes dig marks without producing items. Give it two of the mined boulders.
        local ore = {flags={}, getMaterial=function() return 0 end, getMaterialIndex=function() return 3 end}
        df.global.world.items.other.BOULDER = {ore, ore}
    """)
    state = read()
    assert state["industry"]["ore_stock_by"]["HEMATITE"]["n"] == 2
    proposals, _ = plan(state, memory, cfg)
    [smelt] = [p for p in proposals if p.rule == "smelt"]
    assert smelt.action["material"] == "INORGANIC:HEMATITE" and smelt.action["amount"] == 2


if __name__ == "__main__":
    sys.exit(finish())
