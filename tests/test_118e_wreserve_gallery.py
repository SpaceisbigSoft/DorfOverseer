"""(0.118, the day games of 27 Dec) reserve_beasts: the floor over the reserve's stair waited 100 days, nobody could walk to it. The rooms' repair
had walled up the reserve's gallery: two walls, and three days later a third, judged with the first two (placed, not built) as open floor.

    python tests/test_118e_wreserve_gallery.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
from harness import finish, make_test, need_lua  # noqa: E402

lua_test = make_test(before=need_lua)

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

# the part alone, on a small level: '#' rock, '.' floor, 'D' the room's door. The room is x 3-5, y 3-5.
STUB = r"""
local src, rows = ...
local E = setmetatable({}, {__index = _G})
E.CISTERN_STANDABLE = {FLOOR = true}
E.planned, E.built = {}, {}
E.load_projects = function() return {list = {}} end
E.layouts = {}
E.reqscript = function() return {open_tiles = function() end} end
E.units_on_tiles = function() return 0 end
E.zone_types = function(x, y) return x >= 3 and x <= 5 and y >= 3 and y <= 5 and {'Bedroom'} or {} end
local function k(x, y) return x .. ',' .. y end
E.building_at = function(x, y) return E.planned[k(x, y)] end
E.tile_info = function(x, y)
    local c = rows[y + 1] and rows[y + 1]:sub(x + 1, x + 1) or '#'
    if c == '' or c == '#' or E.built[k(x, y)] then return {shape = 'WALL'} end
    return {shape = 'FLOOR', building = c == 'D' or E.planned[k(x, y)] or nil}
end
local f = assert(load(src, 'rooms-walls', 't', E))
f()
E.room_zones = function() return {{id = 1, x1 = 3, y1 = 3, x2 = 5, y2 = 5, z = 7}} end
E.building_kind_at = function(x, y)
    if rows[y + 1]:sub(x + 1, x + 1) == 'D' then return 'Door' end
    if x == 3 and y == 3 then return 'Bed' end
end
E.planned_walls = function()
    local out = {}
    for _, w in pairs(E.planned) do table.insert(out, w) end
    return out
end
function E.place(gaps) for _, g in ipairs(gaps) do E.planned[k(g.x, g.y)] = {x = g.x, y = g.y, z = g.z} end end
function E.build() for a in pairs(E.planned) do E.built[a] = true end; E.planned = {} end
-- can one walk from a to b?
function E.meet(ax, ay, bx, by)
    local seen, q, i = {[k(ax, ay)] = true}, {{ax, ay}}, 1
    while q[i] do
        local x, y = q[i][1], q[i][2]; i = i + 1
        if x == bx and y == by then return true end
        for dx = -1, 1 do for dy = -1, 1 do
            local n = k(x + dx, y + dy)
            if not seen[n] and x + dx >= 0 and y + dy >= 0 and E.tile_info(x + dx, y + dy).shape == 'FLOOR' then
                seen[n] = true; table.insert(q, {x + dx, y + dy})
            end
        end end
    end
    return false
end
return E
"""
# the gallery comes from the right and ends at the room: three tiles of its wall (x 6, y 3 to 5) are open
MAP = ["##########",
       "#........#",
       "####D#####",
       "###....###",
       "###.......",
       "###....###",
       "##########"]


def room():
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua" / "ai-builder-rooms-walls.lua").read_text(encoding="utf-8")
    return lua.execute(STUB, src, lua.table_from(MAP))


@lua_test("one wall of the last way in is never placed while the others are only planned")
def _():
    E = room()
    assert E.meet(4, 1, 9, 4)
    for turn in range(3):                       # three looks before a mason comes
        gaps, _rooms, total = E.room_gaps(40)
        assert total == (2 if turn == 0 else 0), (turn, total, [(g.x, g.y) for g in gaps.values()])
        E.place(gaps)
    E.build()
    assert E.meet(4, 1, 9, 4), "the gallery is shut off from the fort"


@lua_test("once they are built the answer is the same: the last gap stays")
def _():
    E = room()
    E.place(E.room_gaps(40)[0])
    E.build()
    assert E.room_gaps(40)[2] == 0 and E.meet(4, 1, 9, 4)


finish()
