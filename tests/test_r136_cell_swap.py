"""(0.105.136) A, 28 Nov 16:46-16:54: Sibrek's cell had another dwarf in it.
moon_cell refused the move 8 times ("someone else in the cell") as the moon
came and never tried another room; he changed outside and killed. Now a move
refused for that, with the change close (move_in) or CELL_SWAP_AFTER times,
takes another free room nobody stands in, and the refusal names who is there.

    python tests/test_r136_cell_swap.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

# the item18 test's game, copied (importing that file runs its tests)
def lua_env():
    try:
        from lupa.lua53 import LuaRuntime  # noqa: F401
    except ImportError:
        return None, None
    import test_threats as TT
    LUA, E = TT.LUA, TT.LUA.execute(TT.GAME, TT.SRC)
    LUA.execute("""local E = ...; local G = E.G
        E.df.tiletype = {attrs = setmetatable({}, {__index = function() return {shape = 'F'} end})}
        E.df.tiletype_shape = {F = 'FLOOR'}
        E.dfhack.maps.getTileType = function() return 1 end
        E.dfhack.maps.getWalkableGroup = function() return 1 end
        E.df.building_type.Civzone = 'Civzone'
        E.dfhack.job = {removeWorker = function(j) G.dropped = (G.dropped or 0) + 1 end}
        E.dfhack.units.teleport = function(u, p) u.pos = {x = p.x, y = p.y, z = p.z}; G.moved = (G.moved or 0) + 1 return true end
        local shelter = {id = 5, name = 'AI shelter', units = {}}
        G.shelter = shelter
        local list = setmetatable({shelter}, {__index = {insert = function(self, _, b) rawset(self, #self + 1, b) end}})
        E.df.global.plotinfo.burrows = {list = list, next_id = 6}
        E.df.burrow = {new = function() return {units = {}} end}
        E.dfhack.burrows.isAssignedUnit = function(b, u) return b.units[u.id] == true end
        E.dfhack.burrows.setAssignedUnit = function(b, u, on) b.units = b.units or {}; b.units[u.id] = on or nil end
        local z = {id = 77, x1 = 0, y1 = 0, x2 = 2, y2 = 2, z = 10}
        table.insert(G.buildings, z)
        table.insert(E.df.global.world.buildings.other.ZONE_DUNGEON, z)
        local door = {id = 31, door_flags = {forbidden = false}, getType = function() return 'Door' end}
        table.insert(G.buildings, door)
        G.tiles['3,1,10'] = door; G.door = door""", E)
    return LUA, E


SECOND = """local E = ...; local G = E.G
    local z = {id = 78, x1 = 10, y1 = 0, x2 = 12, y2 = 2, z = 10}
    table.insert(G.buildings, z)
    table.insert(E.df.global.world.buildings.other.ZONE_DUNGEON, z)
    local door = {id = 32, door_flags = {forbidden = false}, getType = function() return 'Door' end}
    table.insert(G.buildings, door)
    G.tiles['13,1,10'] = door; G.door2 = door"""


def setup(with_second=True):
    LUA, E = lua_env()
    if LUA is None:
        return None, None
    if with_second:
        LUA.execute(SECOND, E)
    LUA.execute("""local E = ...; local G = E.G
        G.units[4] = {id = 4, name = 'Sibrek', race = 1, enemy = {normal_race = -1}, pos = {x = 1, y = 30, z = 10},
                      opponent = {unit_id = -1}}""", E)
    return LUA, E


def zone_of(E):
    return E.G.saved["ai-overseer/threats"].cells["4"].zone


@test("lua: the change close and another dwarf in the cell: another room taken, moved in, said; who is named")
def _():
    LUA, E = setup()
    if LUA is None:
        return
    G = E.G
    r = E.moon_cell(LUA.table_from([4]), False, False)          # placed, not moved (no move_in, just placed)
    first = zone_of(E)
    assert first in (77, 78) and not G.moved, dict(r)
    inside = "{x = 1, y = 1, z = 10}" if first == 77 else "{x = 11, y = 1, z = 10}"
    LUA.execute("local E = ...; E.G.citizens[1] = {id = 12, name = 'Urist', pos = %s}" % inside, E)
    r = E.moon_cell(LUA.table_from([4]), False, False, None, LUA.table_from({"move_in": True}))
    assert r.not_moved and "someone else in the cell" in r.not_moved[1] and "Urist" in r.not_moved[1], dict(r)
    assert r.swapped and len(r.swapped) == 1, dict(r)
    assert zone_of(E) != first and G.moved == 1 and r.moved, dict(r)


@test("lua: no other free room: the cell kept, the refusal said as before")
def _():
    LUA, E = setup(with_second=False)
    if LUA is None:
        return
    G = E.G
    E.moon_cell(LUA.table_from([4]), False, False)
    LUA.execute("local E = ...; E.G.citizens[1] = {id = 12, name = 'Urist', pos = {x = 1, y = 1, z = 10}}", E)
    r = E.moon_cell(LUA.table_from([4]), False, False, None, LUA.table_from({"move_in": True}))
    assert zone_of(E) == 77 and not G.moved and not r.swapped and "someone else" in r.not_moved[1], dict(r)


@test("lua: the only other room has someone in it too: not taken")
def _():
    LUA, E = setup()
    if LUA is None:
        return
    G = E.G
    E.moon_cell(LUA.table_from([4]), False, False)
    LUA.execute("""local E = ...; local G = E.G
        G.citizens[1] = {id = 12, name = 'Urist', pos = {x = 1, y = 1, z = 10}}
        G.citizens[2] = {id = 13, name = 'Ast', pos = {x = 11, y = 1, z = 10}}""", E)
    first = zone_of(E)
    r = E.moon_cell(LUA.table_from([4]), False, False, None, LUA.table_from({"move_in": True}))
    assert zone_of(E) == first and not G.moved and not r.swapped, dict(r)


@test("lua: far from the moon (no move_in): another room only after CELL_SWAP_AFTER refusals")
def _():
    LUA, E = setup()
    if LUA is None:
        return
    G = E.G
    E.moon_cell(LUA.table_from([4]), False, False)
    first = zone_of(E)
    inside = "{x = 1, y = 1, z = 10}" if first == 77 else "{x = 11, y = 1, z = 10}"
    LUA.execute("local E = ...; E.G.citizens[1] = {id = 12, name = 'Urist', pos = %s}" % inside, E)
    n = int(E.CELL_SWAP_AFTER)
    for k in range(n):
        LUA.execute("local E = ...; local c = E.G.saved['ai-overseer/threats'].cells['4']; c.tick = c.tick - 1300", E)
        r = E.moon_cell(LUA.table_from([4]), False, False)
        if k < n - 1:
            assert zone_of(E) == first and not r.swapped, (k, dict(r))
    assert r.swapped and zone_of(E) != first and G.moved == 1, dict(r)


@test("lua: a dry run swaps nothing")
def _():
    LUA, E = setup()
    if LUA is None:
        return
    E.moon_cell(LUA.table_from([4]), False, False)
    first = zone_of(E)
    inside = "{x = 1, y = 1, z = 10}" if first == 77 else "{x = 11, y = 1, z = 10}"
    LUA.execute("local E = ...; E.G.citizens[1] = {id = 12, name = 'Urist', pos = %s}" % inside, E)
    r = E.moon_cell(LUA.table_from([4]), False, True, None, LUA.table_from({"move_in": True}))
    assert zone_of(E) == first and not r.swapped and r.would_move, dict(r)


finish()
