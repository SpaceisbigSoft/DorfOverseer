"""(R37 items 2+3) The were cells build only what holds a werebeast, and cage traps.

Fort F, 5 Dec: the were_cells level parked 30 days on "Bed:2" (park_project)
and was finished with "2 building(s) placed but not built in 85 days". A
changed werebeast (BUILDINGDESTROYER:2, TRAPAVOID) smashes a bed anyway. Now
each cell gets its drawbridge and its lever first and no bed, then a cage
trap on the corridor tile in front of the cell's other column (never the
lever's or the bridge's tile; the corridor tile on the bridge's other side
stays free, so nothing placed blocks the walk onto the bridge). The cage
traps are rooms_at werecageN; ai-werecells counts them in its report
(cage_traps, cage_traps_built) and a cell is ready without them.

    python tests/test_r37_were_cells.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None


def layouts():
    from lua_modules_util import module_src
    lua = LuaRuntime(unpack_returned_tuples=True)
    M = lua.eval("function(src) local env = setmetatable({}, {__index=_G}); "
                 "assert(load(src, 'ai-layouts', 't', env))(); return env end")(module_src("ai-layouts.lua"))
    return lua, M


@test("lua: were_cells: per cell bridge, lever, cage trap in that order; no bed; traps on the corridor in front")
def _():
    need_lua()
    lua, M = layouts()
    for n in (1, 3, 4, 8):
        for orient in (0, 1, 2, 3):
            L = M.make("were_cells", lua.table_from({"cells": n, "style": lua.table_from({"orient": orient})}))
            build = [(c.x, c.y, str(c.text)) for c in L.build.values()]
            at = {str(c.text): (c.x, c.y) for c in L.rooms_at.values()}
            tiles = {(x, y) for x, col in L.tiles.items() for y in col.keys()}
            furn = dict(L.furniture.items())
            assert not [b for b in build if b[2] == "b"] and "Bed" not in furn, (n, orient, build)
            assert furn == {"Bridge": n, "Lever": n, "CageTrap": n}, furn
            assert L.summary.cells == n and L.summary.cage_traps == n, dict(L.summary.items())
            # the order: each cell's bridge, then its lever, then its cage trap
            kinds = ["B" if t in ("gw(1x1)", "gx(1x1)") else t for _, _, t in build]
            assert kinds == ["B", "Tl", "Tc"] * n, kinds
            used = {(x, y) for x, y, _ in build}
            assert len(used) == len(build), "two buildings on one tile"
            for i in range(1, n + 1):
                bx, by = at[f"werebridge{i}"]
                lx, ly = at[f"werelever{i}"]
                cx, cy = at[f"werecage{i}"]
                assert (cx, cy, "Tc") in build and (cx, cy) in tiles
                assert (cx, cy) not in ((bx, by), (lx, ly))
                # beside the lever, in front of the cell (diagonal to the bridge), on the corridor
                assert abs(cx - lx) + abs(cy - ly) == 1 and abs(cx - bx) == 1 and abs(cy - by) == 1
                # the cell's box does not touch the trap
                room = [(c.x, c.y) for c in L.rooms_at.values() if str(c.text) == f"were{i}(2x2)"][0]
                cell = {(room[0] + dx, room[1] + dy) for dx in (0, 1) for dy in (0, 1)}
                assert all(abs(cx - x) > 1 or abs(cy - y) > 1 for x, y in cell), (i, cell, (cx, cy))
                # the bridge has a dug corridor neighbour with no building: the walk in is never blocked
                free = [(bx + dx, by + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                        if (bx + dx, by + dy) in tiles and (bx + dx, by + dy) not in used
                        and (bx + dx, by + dy) not in cell]
                assert free, (n, orient, i, (bx, by))


WERE = r"""
local src = ...
local G = {tiles = {}, units = {}, links = {}}
local e = setmetatable({G = G}, {__index = _G})
e.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
e.df = {global = {world = {units = {active = G.units}}},
        building_type = {Bridge = 'Bridge', Trap = 'Trap'}, trap_type = {Lever = 'Lever', CageTrap = 'CageTrap'},
        job_type = {LinkBuildingToTrigger = 'Link'}}
e.dfhack = {units = {isDead = function() return false end},
            buildings = {findAtTile = function(p) return G.tiles[p.x .. ',' .. p.y .. ',' .. p.z] end}}
function G.bld(id, t, tt, stage) return {id = id, jobs = {}, trap_type = tt,
    gate_flags = {raised = false, raising = false, lowering = false},
    getType = function() return t end, getBuildStage = function() return stage or 1 end,
    getMaxBuildStage = function() return 1 end} end
G.tiles['11,13,10'] = G.bld(900, 'Bridge')
G.tiles['11,14,10'] = G.bld(901, 'Trap', 'Lever')
G.links[900] = {901}
G.gates = {lever_links = function() return G.links end}
e.reqscript = function(n) if n == 'ai-gates' then return G.gates end error('reqscript ' .. tostring(n)) end
assert(load(src, 'ai-werecells', 't', e))()
e.projects = function() return {list = {{id = 7, kind = 'were_cells', phase = 'done', z = 10, anchor = {x = 10, y = 10},
    cells = {were = {{x = 0, y = 1, text = 'were1(2x2)'}, {x = 1, y = 3, text = 'werebridge1'},
                     {x = 1, y = 4, text = 'werelever1'}, {x = 0, y = 4, text = 'werecage1'}}}}}} end
return e
"""


def were_env(no_cage_name=False):
    from lua_modules_util import module_src
    lua = LuaRuntime(unpack_returned_tuples=True)
    E = lua.execute(WERE, module_src("ai-werecells.lua"))
    if no_cage_name:
        lua.execute("local E = ...; E.df.trap_type.CageTrap = nil", E)
    return lua, E


@test("lua: ai-werecells: werecageN read; a cell is ready with no bed and its cage trap unbuilt; report counts the traps")
def _():
    need_lua()
    lua, E = were_env()
    cs = E.cells()
    assert len(cs) == 1, [c.key for c in cs.values()]
    c = cs[1]
    assert len(c.cages) == 1 and (c.cages[1].x, c.cages[1].y, c.cages[1].z) == (10, 14, 10)
    # no bed anywhere, no cage trap placed yet: ready all the same (bridge + lever built, linked, lowered)
    assert E.ready(c)[0]
    rep = E.report(None)
    assert rep.ready == 1 and rep.cage_traps == 1 and rep.cage_traps_built is None, dict(rep)
    # a placed, unbuilt cage trap: still ready, not counted built
    lua.execute("local E = ...; E.G.tiles['10,14,10'] = E.G.bld(902, 'Trap', 'CageTrap', 0)", E)
    assert E.ready(c)[0]
    rep = E.report(None)
    assert rep.ready == 1 and rep.cage_traps == 1 and rep.cage_traps_built is None, dict(rep)
    lua.execute("local E = ...; E.G.tiles['10,14,10'] = E.G.bld(902, 'Trap', 'CageTrap', 1)", E)
    rep = E.report(None)
    assert rep.cage_traps == 1 and rep.cage_traps_built == 1, dict(rep)
    # the lever's tile is never taken for a cage trap (a lever is a Trap building too)
    assert E.building_at(c.lever, "cage") is None
    # a df without the CageTrap name (an old fake): none found, nothing throws
    lua, E = were_env(no_cage_name=True)
    lua.execute("local E = ...; E.G.tiles['10,14,10'] = E.G.bld(902, 'Trap', nil, 1)", E)
    rep = E.report(None)
    assert rep.ready == 1 and rep.cage_traps == 1 and rep.cage_traps_built is None, dict(rep)


@test("lua: ai-werecells: an older level (no werecageN) reports no cage traps")
def _():
    need_lua()
    lua, E = were_env()
    lua.execute("local E = ...; local p = E.projects(); table.remove(p.list[1].cells.were, 4); "
                "E.projects = function() return p end", E)
    c = E.cells()[1]
    assert c.cages is None and E.ready(c)[0]
    rep = E.report(None)
    assert rep.cage_traps is None and rep.cage_traps_built is None, dict(rep)


if __name__ == "__main__":
    finish()
