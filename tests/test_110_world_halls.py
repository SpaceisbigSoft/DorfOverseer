#!/usr/bin/env python3
"""0.110 1.13 (lane world): a public dining hall is a noble's own only when the others seat half the fort."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
from harness import finish, need_lua, test  # noqa: E402
need_lua()
from lupa.lua53 import LuaRuntime  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

GAME = r"""
local CIV, TABLE = 9, 8
local ZT = {[3] = 'DiningHall', [4] = 'MeetingHall'}
local all, people, owner = {}, {}, {id = 5, owned_buildings = {}}
people[1] = owner
for i = 2, PEOPLE do people[i] = {id = 100 + i, owned_buildings = {}} end
local function zone(id, t, x1, x2, y1, y2, unit)
    table.insert(all, {id = id, type = t, x1 = x1, x2 = x2, y1 = y1, y2 = y2, z = 5, assigned_unit_id = unit or -1,
                       getType = function() return CIV end})
end
local function tables(n, x, y)
    for i = 0, n - 1 do table.insert(all, {id = 1000 + #all, x1 = x + i % 8, y1 = y + i // 8, z = 5, getType = function() return TABLE end,
        getBuildStage = function() return SITES and 0 or 1 end, getMaxBuildStage = function() return 1 end}) end
end
zone(480, 3, 0, 19, 0, 9); tables(BIG, 0, 0)
zone(481, 3, 30, 42, 0, 9); tables(SMALL, 30, 0)
if TAVERN then zone(482, 4, 30, 42, 0, 9) end
local env = setmetatable({}, {__index = _G})
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {global = {world = {buildings = {all = all}}}, building_type = {Civzone = CIV, Table = TABLE}, civzone_type = ZT,
          unit = {find = function(id) return id == 5 and owner or nil end}}
env.dfhack = {units = {getCitizens = function() return people end, getReadableName = function(u) return 'dwarf ' .. u.id end,
        getNoblePositions = function(u) if u == owner then
            return {{position = {code = 'BOOKKEEPER', required_office = 0, required_bedroom = 0, required_dining = 1, required_tomb = 0}}} end end},
    buildings = {setOwner = function(z, u) z.assigned_unit_id = u.id; table.insert(u.owned_buildings, z); return true end,
        findCivzonesAt = function(p) local out = {}
            for _, b in ipairs(all) do if b.getType() == CIV and p.x >= b.x1 and p.x <= b.x2 and p.y >= b.y1 and p.y <= b.y2 then
                table.insert(out, b) end end
            return out end}}
local D = setmetatable({}, {__index = env})
env.reqscript = function(n)
    if n == 'ai-noble-demands' then return D end
    if n == 'ai-util' then return {report_citizens = function() return people end} end
    return {is_strip = function() return false end}
end
assert(load(DEMANDS, 'ai-noble-demands', 't', D))()
assert(load(NOBLES, 'ai-nobles', 't', env))()
return env
"""


def game(people, big, small, tavern=False):
    lua = LuaRuntime(unpack_returned_tuples=True)
    g = lua.globals()
    g.PEOPLE, g.BIG, g.SMALL, g.TAVERN = people, big, small, tavern
    g.DEMANDS, g.NOBLES = module_src("ai-noble-demands.lua"), module_src("ai-nobles.lua")
    return lua.execute(GAME)


@test("run200: zone 481 (8 of 56 tables) with 120 dwarves is not given: the other hall seats 48, 60 are wanted")
def _():
    env = game(120, 48, 8)
    free = env.rooms_survey().free
    assert free.dining == 0 and free.dining_any == 1, dict(free)
    r = env.give_room(5, "dining", False)
    assert not r.ok and r.rejected and "no dining hall to spare" in r.error, dict(r)
    r = env.give_room(5, "dining", True, None, True)
    assert r.ok and r.zone == 481, "the switch off: the smallest of two goes, as before"


@test("the others seat three quarters of the fort (0.118y; was half): the smallest is given, and then none is left to spare")
def _():
    assert game(96, 48, 8).rooms_survey().free.dining == 0
    env = game(64, 48, 8)
    assert env.rooms_survey().free.dining == 1
    r = env.give_room(5, "dining", False)
    assert r.ok and r.zone == 481, dict(r)
    assert env.rooms_survey().free.dining == 0


@test("a tavern's hall, one without tables, and the only hall with tables are never given")
def _():
    assert game(20, 48, 8, tavern=True).rooms_survey().free.dining == 0
    assert game(20, 48, 0).rooms_survey().free.dining == 0
    assert game(20, 0, 8).rooms_survey().free.dining == 0


@test("review: tables not built yet seat nobody; tables that can't be read: no hall is given")
def _():
    lua = LuaRuntime(unpack_returned_tuples=True)
    g = lua.globals()
    g.PEOPLE, g.BIG, g.SMALL, g.TAVERN, g.SITES = 20, 48, 8, False, True
    g.DEMANDS, g.NOBLES = module_src("ai-noble-demands.lua"), module_src("ai-nobles.lua")
    env = lua.execute(GAME)
    assert env.rooms_survey().free.dining == 0
    g.SITES = False
    env = lua.execute(GAME)
    assert env.rooms_survey().free.dining == 1
    env.dfhack.buildings.findCivzonesAt = None
    assert env.rooms_survey().free.dining == 0 and not env.give_room(5, "dining", False).ok


@test("the brain: the bridge's count is followed; the switch off asks for any hall")
def _():
    from planner_config import PLANNER_CONFIG
    from planner_society import _noble_rooms_rule
    s = {"noble_rooms": {"nobles": [{"unit_id": 5, "name": "Urist", "office": "BARON", "needs": ["dining"]}],
                         "free": {"dining": 0, "dining_any": 1}}, "settings": {"traits": {"deference": 100}}}

    def went(cfg):
        out = []
        _noble_rooms_rule(s, cfg, out)
        return [p.action for p in out]
    assert went(PLANNER_CONFIG) == []
    off = went(dict(PLANNER_CONFIG, mandates_halls_on=False))
    assert len(off) == 1 and off[0]["any_hall"] is True, off
    s["noble_rooms"]["free"]["dining"] = 1
    assert "any_hall" not in went(PLANNER_CONFIG)[0]


@test("the effects file reads a report")
def _():
    from effects import world_public_halls as E
    now = {"buildings": {"dining": {"hall": 48, "owned_halls": 1}}, "dwarves": {"total": 120}}
    a = {"type": "give_room", "kind": "dining"}
    assert E.seats_kept({}, now, a, {}) is False and E.seats_per_100(now) == 40 and E.owned_halls({}) is None
    assert E.seats_kept({}, now, dict(a, kind="tomb"), {}) is None


if __name__ == "__main__":
    finish()
