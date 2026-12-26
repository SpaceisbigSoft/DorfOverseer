"""(0.115 costs) The watches that ran most in the game of 0.114 (the caverns' seal 89 ms a game day, the wells' shafts 60) and the survey of the ways into the cavern: the same answers from fewer reads.

    python tests/test_115_costs_watches.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

LUA = ROOT / "lua"


def cut(name, head):
    """A function of a Lua file, from its line to its `end`."""
    src = (LUA / name).read_text(encoding="utf-8")
    return re.search(r"^" + re.escape(head) + r".*?^end$", src, re.M | re.S).group(0)


def runtime():
    from lupa.lua53 import LuaRuntime
    return LuaRuntime(unpack_returned_tuples=True)


# every read of a unit is counted; one in ten can't be read here and there
UNITS = r"""
READS, EACH = 0, {}
function counted(t, bad)
    return setmetatable({}, {__index = function(_, k)
        READS = READS + 1
        if bad and k == bad then error('unread ' .. k) end
        return t[k] end, __len = function() READS = READS + 1 return #t end})
end
"""

SEAL = UNITS + r"""
GROUPS, FAIL = 0, false
local names = {}
dfhack = {units = {isActive = function(u) return u.active end, isDead = function(u) return u.dead end,
    isCitizen = function(u) return u.citizen end, isGreatDanger = function(u) return u.great end},
    maps = {getWalkableGroup = function(p) return p.x % 3 end}}
df = {global = {world = {units = {}}}}
function xyz2pos(x, y, z) return {x = x, y = y, z = z} end
SEAL_GREAT = {'isGreatDanger'}
for k, f in pairs(dfhack.units) do dfhack.units[k] = function(u) READS = READS + 1 return f(u) end end
function citizens() GROUPS = GROUPS + 1 if FAIL then error('citizens') end return {}, {[1] = true} end
-- (0.116) the look asks for the walk groups alone, of the citizens themselves
function report_citizens() GROUPS = GROUPS + 1 if FAIL then error('citizens') end return {{pos = {x = 1, y = 5, z = 5}}} end
function reqscript(n) error('no ' .. n) end
function lure_held() return {[7] = true} end
function name_of(u) return 'n' .. u.id end
function seal_watch_wants(b) return type(b) == 'table' and b.great == true and (b.flier == true or b.reach == true) end
function make(seed, great)
    math.randomseed(seed)
    local l = {}
    for i = 1, 60 do
        local r = math.random
        l[i] = counted({id = i, active = r() < 0.9, dead = r() < 0.4, citizen = r() < 0.2, great = r() < great,
            flags1 = {caged = r() < 0.1, chained = false}, pos = counted({x = r(1, 90), y = 5, z = r(1, 100)}),
            enemy = {caste_flags = {FLIER = r() < 0.2}}}, r() < 0.05 and 'pos' or nil)
    end
    df.global.world.units.active = l
end
function look(ids, z1, z2)
    READS, GROUPS = 0, 0
    local ok, b = pcall(seal_watch_danger, {beast_ids = ids, z1 = z1, z2 = z2})
    if not ok then return 'failed' end
    return b and table.concat({b.id, tostring(b.flier), tostring(b.reach), tostring(b.planned), b.name}, ' ') or 'none'
end
"""
OLD_DANGER = r"""
function old_danger(plan)
    local ids = {}
    for _, id in ipairs(plan.beast_ids or {}) do ids[id] = true end
    local _, groups = citizens()
    local held = lure_held()
    for _, u in ipairs(df.global.world.units.active) do
        local ok, hit = pcall(function()
            if not dfhack.units.isActive(u) or dfhack.units.isDead(u) then return nil end
            if u.flags1.caged or u.flags1.chained or held[u.id] or dfhack.units.isCitizen(u, true) then return nil end
            if not (ids[u.id] or plan.z1 and u.pos.z >= plan.z1 and u.pos.z <= plan.z2 + 3) then return nil end
            if not dfhack.units.isGreatDanger(u) then return nil end
            local b = {great = true, flier = u.enemy.caste_flags.FLIER, id = u.id}
            b.reach = groups[u.pos.x % 3] == true
            if ids[u.id] then b.reach = true; b.planned = true end
            if seal_watch_wants(b) then b.name = name_of(u) return b end
        end)
        if ok and hit then return hit end
    end
end
"""


@test("the caverns' seal: the same danger on 60 lists; the citizens walked only for a great danger of the plan's")
def _():
    need_lua()
    src = cut("ai-threats-seal.lua", "function seal_watch_danger(")
    new, old = runtime(), runtime()
    new.execute(SEAL + src)
    old.execute(SEAL + OLD_DANGER + "seal_watch_danger = old_danger")
    kinds, few, many = set(), 0, 0
    for seed in range(60):
        got = []
        for lua in (new, old):
            g = lua.globals()
            g.make(seed, (0.0, 0.3, 0.8)[seed % 3])
            got.append(g.look(lua.table(4, 9) if seed % 2 else lua.table(), *((10, 30) if seed % 4 < 3 else (None, None))))
        assert got[0] == got[1], (seed, got)
        kinds.add(got[0].split(" ")[0])
        if seed % 3 == 0:
            assert new.globals().GROUPS == 0 and old.globals().GROUPS == 1
            few, many = few + new.globals().READS, many + old.globals().READS + 98 * 6      # (98 citizens: where each stands, under the sky?, his walk group)
    assert len(kinds) > 5 and "none" in kinds
    assert few * 2 < many, (few, many)
    # the citizens unread: still the watch's error when a beast's reach hangs on them
    new.globals().make(5, 1.0)
    new.globals().FAIL = True
    new.execute("for _, u in ipairs(df.global.world.units.active) do u.enemy.caste_flags.FLIER = false end")
    assert new.globals().look(new.table(), 1, 100) == "failed"


@test("a shaft's levels: read only where somebody stands beside it, once each; the same open levels")
def _():
    need_lua()
    lua = runtime()
    lua.execute("ASKED = 0 local T = {'WALL', 'FLOOR', 'RAMP', 'EMPTY', 'STAIR_UPDOWN'} "
                "function builder() return {tile_info = function(x, y, z) ASKED = ASKED + 1 "
                "if z % 7 == 6 then return nil end return {shape = T[z % 5 + 1], building = z % 11 == 3} end} end\n"
                + cut("ai-well-safety.lua", "local function column_open_levels(").replace("local function", "function", 1))
    g = lua.globals()
    is_open = g.column_open_levels(lua.table_from({"x": 1, "y": 1, "hz": 10, "top": 60}))
    assert g.ASKED == 0, "the whole column read at once"
    shapes = ("WALL", "FLOOR", "RAMP", "EMPTY", "STAIR_UPDOWN")
    for _twice in range(2):
        for z in range(5, 66):
            want = 10 <= z <= 60 and z % 7 != 6 and shapes[z % 5] in ("EMPTY", "STAIR_UPDOWN") and z % 11 != 3
            assert bool(is_open(z)) == want, z
    assert g.ASKED == 51


@test("the ways into the cavern: while a shaft keeps the answer 'not shut' no pass is paid for four weeks; else as before")
def _():
    need_lua()
    lua = runtime()
    src = (LUA / "ai-cavern-ways.lua").read_text(encoding="utf-8")
    env = lua.execute(r"""
        local src = ...
        NOW, PASSES, SHAFT = 100000, 0, false
        local env = setmetatable({}, {__index = _G})
        dfhack = {maps = {}}
        local mods = {['ai-util'] = {abs_tick = function() return NOW end, site_get = function(_, d) return d end},
            ['ai-cavern-way'] = {plan_cells = function() return {} end}, ['ai-cavern-feet'] = {capped = function() end},
            ['ai-cavern-lids'] = {holds = function() return true end, WHY = 'x'},
            ['ai-builder'] = {elevation_offset = function() return 0 end}}
        function reqscript(n) return assert(mods[n], n) end
        assert(load(src, 'ways', 't', env))()
        env.READER_FN = function() return function() return {shape = 'WALL', g = 0} end end
        env.CELLS_FN = function() end
        env.DIMS_FN = function() return 1, 1 end
        env.GROUPS_FN = function() PASSES = PASSES + 1 return {[1] = true}, 1 end
        env.BREAK_FN = function() return {} end
        env.SHAFTS_FN = function() return {tiles = {}, list = {{project_id = 5, x = 3, y = 3, z = 9, ok = not SHAFT, state = SHAFT and 'open' or 'closed'}}} end
        return env""", src)
    g = lua.globals()
    d = lua.table_from({"layer": "Cavern1", "z_bottom": 3, "z_top": 8, "plan": lua.table()})
    st = lua.table_from({"state": "breach", "breached": False})

    def report(day):
        g.NOW = 100000 + int(day * 1200)
        out = lua.table()
        env.report(out, d, st)
        return out.ways

    assert report(0).closed is True and g.PASSES == 1
    report(6.9), report(7.1)
    assert g.PASSES == 2                                    # shut: looked at again after a week, as before
    g.SHAFT = True
    w = report(8)
    assert w.closed is False and w.complete is True and w.open[1].kind == "shaft"
    for day in range(9, 35):
        assert report(day).closed is False
    assert g.PASSES == 2, g.PASSES
    report(35.2)
    assert g.PASSES == 3
    g.SHAFT = False                                         # the hatch shut again: the kept walk is too old to say "shut", a pass at the next report
    assert report(44).closed is False
    assert report(44.5).closed is True
    assert g.PASSES == 4
    env.advance(d, 6, True)                                 # the marking's own whole walk, whatever is kept
    assert g.PASSES == 5


if __name__ == "__main__":
    finish()
