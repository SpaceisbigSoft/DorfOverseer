"""(0.106.2) What the two bench runs of 23 Dec on fort B showed besides their
staged dangers (logs scn-20261223132306-cc16, five goblins, and
scn-20261223133308-23d4, werebeasts):

- a water source zone in the frost: the pool under the ground 10 tiles off is
  asked for, not only the cavern lake 78 tiles off that was never opened;
- a gate opened for a citizen shut out calls them in: no shelter patch keeps
  them where they stand (the gate had opened twice for nobody);
- "all restricted already" said of one water doesn't hold back another's.

    python tests/test_1062_logs.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish, need_lua  # noqa: E402
import planner_hazards as H  # noqa: E402
import planner_wells_water as W  # noqa: E402
from planner import Memory, PLANNER_CONFIG, Proposal  # noqa: E402
from planner_core import TICKS_PER_DAY  # noqa: E402
from planner_core_refusals import _refused_wait, note_refusal  # noqa: E402

# the second survey of the werebeast run (its note at 7 Granite; the near box's rows carry no `underground`)
BODIES = [{"kind": "river", "nearest": {"d": 95, "x": 200, "y": 90, "z": 160}, "stagnant_share": 0, "tiles": 18},
          {"kind": "surface", "nearest": {"d": 73, "x": 61, "y": 196, "z": 172}, "stagnant_share": 100, "tiles": 9},
          {"kind": "cavern", "nearest": {"d": 78, "x": 135, "y": 131, "z": 136}, "stagnant_share": 0,
           "seen_share": 0, "tiles": 12372},
          {"kind": "pool", "nearest": {"d": 10, "x": 108, "y": 158, "z": 167}, "stagnant_share": 100, "tiles": 65}]
POOL, LAKE = {"x": 108, "y": 158, "z": 167}, {"x": 135, "y": 131, "z": 136}


def hurt(frost):
    return {"date": {"year": 251, "season": "spring", "tick": 30997}, "dwarves": {"total": 8, "needs_medical_care": 3},
            "stocks": {"drink": 231}, "society": {"parched": 0}, "others_on_map": {"threats_that_can_reach_dwarves": 0},
            "buildings": {"zones": {}}, "water": {"bodies": BODIES}, "env_hazards": {"frost": frost}}


@test("water zone, the surface freezing: the pool under the ground first, the cavern lake last, no surface water")
def _():
    props = []
    W._water_zone_rule(hurt({"freezing": True, "surface_temp": 9990, "wells": [], "zones": []}), props, [],
                       PLANNER_CONFIG)
    assert [p.action["points"] for p in props] == [[POOL, LAKE]], props


@test("water zone, the zones' water frozen: the same pool (frost_water_zone)")
def _():
    props, frost = [], {"freezing": True, "wells": [], "zones": [{"x": 1, "y": 1, "z": 172, "water": "ice"}]}
    s = hurt(frost)
    H._frost(s, PLANNER_CONFIG, s["env_hazards"], Memory(), props, [])
    assert [p.action["points"] for p in props if p.rule == "frost_water_zone"] == [[POOL, LAKE]], props


@test("restrict_water: 'nothing to do' holds that water a year, not the water a later survey finds")
def _():
    m, now = Memory(), 1000 * TICKS_PER_DAY
    def ask(x, y, levels):
        return Proposal("ice_traffic", {"type": "restrict_water", "levels": levels, "x": x, "y": y, "radius": 60}, "", 2)
    said = {"ok": False, "nothing_to_do": True, "rejected": True, "error": "all 7 tiles are already restricted"}
    note_refusal(m, ask(124, 168, [172, 171, 170]), said, now)
    assert _refused_wait(m, ask(124, 168, [172, 171, 170]), now + TICKS_PER_DAY)
    assert _refused_wait(m, ask(119, 147, [172, 171, 170]), now + TICKS_PER_DAY) is None
    assert _refused_wait(m, ask(124, 168, [172, 171, 170, 169]), now + TICKS_PER_DAY) is None


def gate_rig(alarm=1):
    """The founding stair's hatch shut by the AI, citizen 1 out on the surface."""
    import test_r32_gatesplit as G32
    E, G = G32.rig(closed=True)
    E.GATES.closed[1] = True
    G.calls, G.later = G32.LUA.table(), G32.LUA.table()
    G32.LUA.execute("""local E, alarm = ...
        E.df.global.plotinfo = {alerts = {civ_alert_idx = alarm}}
        local G = E.G
        local old = E.reqscript
        E.reqscript = function(n)
            if n == 'ai-society' then return {refresh_shelter = function()
                local ids = {}
                for id in pairs(E.GATES.let_in or {}) do ids[#ids + 1] = id end
                table.insert(G.calls, ids)
                return {refreshed = true, tiles = 5}
            end} end
            return old(n)
        end
        E.dfhack.timeout = function(n, unit, f) table.insert(G.later, {n = n, unit = unit, f = f}); return 1 end
    """, E, alarm)
    return E, G


@test("open_entrance with the alarm on: whoever is shut out there is called in, the shelter redrawn now and once more")
def _():
    need_lua()
    E, G = gate_rig()
    r = E.open_entrance(1)
    assert r.ok and r.opened == 1 and r.let_in == 1, dict(r)
    assert len(G.calls) == 1 and list(G.calls[1].values()) == [1], "the shut-out one alone, known before the redraw"
    mine = [x for x in G.later.values() if x.n == E.LET_IN_TICKS + 1 and x.unit == "ticks"]
    assert len(mine) == 1
    mine[0].f()
    assert len(G.calls) == 2


@test("open_entrance: no alarm, or a dry run: nobody called, no redraw")
def _():
    need_lua()
    E, G = gate_rig(alarm=0)
    r = E.open_entrance(1)
    assert r.ok and r.let_in is None and len(G.calls) == 0, dict(r)
    E, G = gate_rig()
    assert E.open_entrance(1, True).ok and len(G.calls) == 0 and E.GATES.let_in is None


@test("cover_cut_off: a cut-off citizen gets a patch where they stand; one called in gets none until the time is over")
def _():
    need_lua()
    import test_construct_gates as CG
    lua, env, got = CG.shelter_world("function() return true, false end")
    # the shelter is walk group 1 (x under 115), citizen 7 stands in group 2
    run = lua.execute("""local env = ...
        env.df.global.cur_year, env.df.global.cur_year_tick = 251, 5000
        env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
        local gates = env.reqscript('ai-gates').GATES
        local patched
        env.dfhack.units.getCitizens = function() return {{id = 7, pos = {x = 120, y = 150, z = 170}}} end
        env.dfhack.maps.getWalkableGroup = function(p) return p.x < 115 and 1 or 2 end
        env.dfhack.maps.isValidTilePos = function() return true end
        local blk = {map_pos = {x = 96, y = 144, z = 170}}
        env.dfhack.burrows.listBlocks = function() return {blk} end
        env.dfhack.burrows.isAssignedBlockTile = function() return true end
        env.dfhack.burrows.setAssignedTile = function() patched = patched + 1 end
        return function(let_until)
            patched = 0
            gates.let_in = let_until and {[7] = let_until} or nil
            local _, people = env.cover_cut_off({id = 4})
            return people, patched
        end""", env)
    now = lua.eval("function(e) return e.SOCIETY_PART_LOCALS.U.abs_tick() end")(env)
    people, tiles = run(None)
    assert people == 1 and tiles > 0
    assert tuple(run(now + 600)) == (0, 0)
    assert run(now)[0] == 1 and run(now + 999999)[0] == 1, "over, or from another save's time: covered as before"


if __name__ == "__main__":
    finish()
