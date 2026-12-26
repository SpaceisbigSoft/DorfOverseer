"""(0.113 needs, 3.9) Furniture left lying in the shop that made it is free furniture. Fort B, y257 (0.111, 279 days alone):
no furniture pile, so the chairs, tables, racks and chests stayed in the mason's shop; the report's supplies counted 5
chairs and 6 tables, the larger home's and the court's stock 0, and one more was ordered all year.

    python tests/test_113_needs_shopstock.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

WORLD = r"""
local util, homes, rooms, court = ...
local BT = {Workshop = 1, Furnace = 2, Chair = 3, Box = 4, 'Workshop', 'Furnace', 'Chair', 'Box'}
local function building(t) return {getType = function() return t end} end
local LISTS = {}
local n = 0
local function item(list, at, flags)
    n = n + 1
    local i = {id = n, flags = flags or {}, held = at and building(at) or nil, getMaterial = function() return 0 end,
               getMaterialIndex = function() return 1 end, getType = function() return 0 end, getSubtype = function() return -1 end}
    i.flags.on_ground = at == nil
    LISTS[list] = LISTS[list] or {}
    table.insert(LISTS[list], i)
    return i
end
local env = setmetatable({}, {__index = _G})
env.df = {global = {world = {items = {other = LISTS}}}, building_type = BT}
env.dfhack = {items = {getHolderBuilding = function(i) return i.held end, getPosition = function(i) return 1, 2, 3 end,
                       getValue = function(i) return 10 * i.id end, getHolderUnit = function() end},
              matinfo = {decode = function() return {material = {flags = {IS_STONE = true}}, inorganic = {flags = {}}} end}}
env.require = function() return {} end
local U = setmetatable({}, {__index = env})
assert(load(util, 'ai-util', 't', U))()
env.reqscript = function(k) if k == 'ai-util' then return U end return {} end
env.PART_LOCALS = {U = U}
local H = setmetatable({}, {__index = env})
assert(load(homes, 'ai-homes-furnish', 't', H))()
local R = setmetatable({}, {__index = env})
assert(load(rooms, 'ai-court-rooms', 't', R))()
R.GAME.bag = function() return false end
local C = setmetatable({}, {__index = env})
assert(load(court, 'ai-feat-court', 't', C))()
return item, BT, H.stock_furniture, R.free_pieces, C.free_statues
"""


def world():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = [(ROOT / "lua" / f"{n}.lua").read_text(encoding="utf-8") for n in ("ai-util", "ai-homes-furnish", "ai-court-rooms", "ai-feat-court")]
    src[0] = src[0][src[0].index("UNFREE = {"):src[0].index("-- --- near danger?")]       # (the one list of what is free)
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, *lua.execute(WORLD, *src)


@test("a chair in the mason's shop or the glass furnace is in store, for a home and for a noble; one in a room is not")
def _():
    lua, item, BT, stock, pieces, statues = world()
    assert not len(stock().Chair or {}) and not len(pieces("Chair"))
    item("CHAIR", BT.Workshop), item("CHAIR", BT.Furnace), item("CHAIR", BT.Chair), item("CHAIR", None)
    assert len(stock().Chair) == 3 and len(pieces("Chair")) == 3, (len(stock().Chair), len(pieces("Chair")))
    item("STATUE", BT.Workshop), item("STATUE", BT.Box)
    assert len(stock().Statue) == 1 and len(statues()) == 1


@test("in a job, forbidden, an artifact: not free there either")
def _():
    lua, item, BT, stock, pieces, statues = world()
    for f in ("in_job", "forbid", "artifact", "dump"):
        item("TABLE", BT.Workshop, lua.table_from({f: True}))
    assert not len(stock().Table) and not len(pieces("Table"))


if __name__ == "__main__":
    finish()
