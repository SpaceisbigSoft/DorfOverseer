"""(0.106.3) What B's first long runs of 0.106.2 showed (23 Dec, were_inside: 11 dwarves,
36 days, two full moons, nobody died):
  - the cursed walled in over the moon were read as stranded, and a way was asked to be dug
    to them, in beast form too (only the lie of the rock refused it);
  - one "nothing to do" held every well_safety step for 336 days;
  - a cavern well's shaft stood open to the cavern with no hatch until its last level was dug;
  - "no cell that locks" said with four walled cells ready;
  - the third soldier's axe chosen in steel that an open order had claimed, iron in store.

    python tests/test_1063_runs.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal, _refused_wait, note_refusal  # noqa: E402
from planner_gates_stuck import note_second_way  # noqa: E402
from planner_gear_arms import arms_orders  # noqa: E402
from planner_threats import _walled_for_all, _were_cell_notes  # noqa: E402
from planner_wells_water import _well_lid_rule  # noqa: E402
from test_106_weres import World, start_of  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

DAY = 1200
CFG = dict(PLANNER_CONFIG)


if LuaRuntime:
    @test("lua: the walled-in are kept_ids over the moon, her baby too; never past the time limit or once a wall comes down")
    def _():
        w = World()
        w.x("G.unit(2, 'Mother', 22, {cursed = true}); G.unit(3, 'Baby', 22, {baby = true, carried = 2, "
            "relationship_ids = {Mother = 2}}); G.unit(4, 'Third', 25, {cursed = true})")
        w.start(want=3, t=start_of(16))
        assert not list(w.F.kept_ids().keys())
        w.run(start_of(27) + 600)
        assert sorted(w.F.kept_ids().keys()) == [2, 3, 4], sorted(w.F.kept_ids().keys())
        w.x("local r = F.load_state().inside['4']; r.tick = r.tick - 9000")          # the watcher dead: not exempt
        assert sorted(w.F.kept_ids().keys()) == [2, 3]
        w.x("for _, v in pairs(F.load_state().vaults) do v.phase = 'open' end")
        assert not list(w.F.kept_ids().keys())

    GATES = r"""
    local src, kept = ...
    local e = setmetatable({}, {__index = _G})
    e.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
    e.PART_VERSIONS = {}
    e.U = {abs_tick = function() return 5000 end}
    e.key = function(x, y, z) return x .. ',' .. y .. ',' .. z end
    e.DAY_TICKS = 1200
    e.gates_feat = function() return nil end
    e.reqscript = function(n)
        assert(n == 'ai-feat-weres')
        if not kept then error('no such script') end
        return {kept_ids = function() return {[1] = true} end} end
    e.visible_dangers = function() return {} end
    e.df = {global = {world = {buildings = {other = {ZONE_MEETING_HALL = {{centerx = 5, centery = 5, z = 10}}}}}}}
    e.dfhack = {units = {getCitizens = function() return {{id = 1, pos = {x = 9, y = 9, z = 10}}, {id = 2, pos = {x = 7, y = 9, z = 10}}} end,
                         getReadableName = function(u) return 'n' .. u.id end},
                maps = {getWalkableGroup = function(p) return p.x == 5 and 1 or p.x end,
                        getTileFlags = function() return {} end}}
    e.GATES = {scanned = true, inside = {}, entrances = {}, splits_at = 5000}
    e.ours = function() return e.dfhack.units.getCitizens(true) end   -- the hub's (ai-gates.lua) fallback
    assert(load(src, 'ai-gates-save', 't', e))()
    e.STRANDED_SINCE[1] = 100
    return e
    """

    @test("lua: one walled in for the moon is not stranded and his clock is cleared; the other cut off still is; unread: as before")
    def _():
        src = (ROOT / "lua" / "ai-gates-save.lua").read_text(encoding="utf-8")
        lua = LuaRuntime(unpack_returned_tuples=True)
        e = lua.execute(GATES, src, True)
        r = e.stranded_citizens()
        assert r.total == 1 and r.list[1].id == 2 and r.list[1].cause == "no_path", r.total
        assert e.STRANDED_SINCE[1] is None
        assert lua.execute(GATES, src, False).stranded_citizens().total == 2


@test("second way: a dwarf up a tree is no reason for a second way in; one with no path is")
def _():
    def s(**k):
        return {"date": {"year": 251, "tick": 4460}, "entrances": {"stranded": [
            {"id": 1, "cause": "no_path", "out_ticks": 450, **k}]}}
    m = Memory()
    note_second_way(s(perch={"kind": "tree"}), m)
    assert not (getattr(m, "second_way", None) or {}).get("stranded_ever")
    note_second_way(s(), m)
    assert m.second_way["stranded_ever"]


@test("well_safety: 'nothing to do' (the watcher was quicker) waits days, not a year; other goals met still a year")
def _():
    m, now = Memory(), 101241991
    p = Proposal("well_safety", {"type": "well_safety"}, "dig the next level", 2)
    r = {"ok": False, "nothing_to_do": True, "error": "nothing to do: the watcher runs"}
    waits = []
    for _i in range(5):
        note_refusal(m, p, r, now, "0.106.3")
        waits.append(_refused_wait(m, p, now, "0.106.3"))
    assert waits == [1, 2, 4, 4, 4], waits
    q = Proposal("water_traffic", {"type": "restrict_water", "levels": [1], "x": 1, "y": 2}, "", 2)
    note_refusal(m, q, r, now, "0.106.3")
    assert _refused_wait(m, q, now, "0.106.3") == 336


def lid(**k):
    return {"date": {"year": 251, "tick": 38791}, "stocks": {"mechanisms": 2, "mechanisms_free": 2}, "projects": {"well_lids": [dict(
        {"project_id": 19, "x": 134, "y": 131, "z": 166, "elevation": 37, "state": "none", "gate": "no_hatch",
         "digging": True, "gate_mechanisms": 2, "watching": True,
         "shaft_hatch": {"x": 134, "y": 131, "z": 152}}, **k)]}}


@test("cavern well: its shaft open below and still being dug above: the hatch is asked for now, not weeks later")
def _():
    for breaking, asked in ((True, False), (None, True)):
        props = []
        _well_lid_rule(lid(**({"breaking": True} if breaking else {})), props, [], Memory())
        got = [p for p in props if p.action["type"] == "well_shaft"]
        assert bool(got) is asked, (breaking, [p.reason for p in props])
    assert "hatch at the shaft's bottom" in got[0].reason, got[0].reason


@test("were notes: no 'no cell that locks' with a walled cell ready for each; said with one short, or the watcher dead")
def _():
    rows = [{"id": i, "name": f"D{i}", "days_cursed": 34} for i in (1, 2, 3)]
    ww = {"armed": True, "on": True, "beat_age": 40, "fails": 0, "free": 4, "inside": [], "rows": []}
    for free, age, said in ((4, 40, False), (3, 40, False), (2, 40, True), (4, 99999, True)):
        notes = []
        s = {"werewatch": dict(ww, free=free, beat_age=age)}
        _were_cell_notes(CFG, rows, notes, _walled_for_all(s, CFG, rows))
        assert any("no cell that locks" in n for n in notes) is said, (free, age, notes)


@test("arms: steel an open order has claimed is not chosen for the axe while there is iron; unclaimed steel is")
def _():
    def run(orders):
        s = {"military": {"gear": {"bars": {"STEEL": 1, "IRON": 8}}}, "orders": orders}
        truth = {"soldiers": 3, "ahead": 0, "rows": {"weapons": {"given": 2, "need": 3, "held": 0, "spare": 0, "target": 3}}}
        props = []
        arms_orders(s, Memory(), CFG, truth, [("weapons", "metal_battle_axe", "weapons", 1)], props, [])
        return [p.action["material"] for p in props]
    helms = [{"id": 98, "by_ai": True, "recipe": "metal_helm", "material": "INORGANIC:STEEL", "amount_left": 1}]
    assert run([]) == ["INORGANIC:STEEL"]
    assert run(helms) == ["INORGANIC:IRON"]


if __name__ == "__main__":
    finish()
