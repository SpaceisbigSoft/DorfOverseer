"""0.114 freeze: a food pile without DFHack's slow import (1.4-4.9 s each on 25 Dec), and searches that read less and find the same."""
from __future__ import annotations

from harness import test, finish  # noqa: E402
from lua_modules_util import LUA_DIR
from lupa.lua53 import LuaRuntime


def text(name):
    return (LUA_DIR / name).read_text(encoding="utf-8")


def cut(src, a, b):
    i = src.index(a)
    return src[i:src.index(b, i)]


WORLD = r"""
SRC, NUMBERS = ...
local KINDS = {'Meat','Fish','UnpreparedFish','Eggs','Plants','PlantDrink','CreatureDrink','PlantCheese','CreatureCheese','Seed',
    'PlantGrowth','PlantPowder','CreaturePowder','Glob','PlantLiquid','CreatureLiquid','MiscLiquid','Paste','Pressed'}
local cats, types = {}, {}
local function vec(n, v)          -- a DF vector: from 0, # its length, no writing past the end
    local d, len = {}, 0
    local m = {}
    function m:resize(k) for i = len, k - 1 do d[i] = v end len = k end
    m:resize(n)
    return setmetatable({}, {__len = function() return len end,
        __index = function(_, k) if k == 'resize' then return m.resize end assert(k >= 0 and k < len, 'out of range') return d[k] end,
        __newindex = function(_, k, x) assert(k >= 0 and k < len, 'out of range') assert(type(x) == type(v), 'wrong type') d[k] = x end})
end
VEC = vec
for i, k in ipairs(KINDS) do cats[k] = i - 1; types[i - 1] = vec(3 * i, 0) end
function new_pile(id)
    local f = {prepared_meals = false}
    for l in pairs(LISTS) do f[l] = vec(0, NUMBERS and 0 or false) end
    return {id = id, settings = {food = f, flags = {food = false, wood = false}}}
end
PILES, CALLS, SLOW = {}, {}, {}
df = {building = {find = function(i) return PILES[i] end}, organic_mat_category = cats, global = {world = {raws = {mat_table = {organic_types = types}}}}}
local plug = {import_settings = function(name, o) table.insert(SLOW, name) if name == 'library/cat_food' then PILES[o.id].settings.flags.food = 'dfhack' end end}
PLUG = plug
real_require = require
function require(n) if n == 'plugins.stockpiles' then return plug end return real_require(n) end
-- as place.lua: the plugin's table taken once, its function looked up at each call
local held = plug
local qf = {apply_blueprint = function(p)
    table.insert(CALLS, p.mode .. (p.dry_run and ' dry' or ''))
    if p.dry_run then return {place_designated = {value = 1}} end
    for i, cat in ipairs(p.data) do
        PILES[i] = new_pile(i)
        if cat == 'boom' then error('unable to place stockpile') end
        held.import_settings('library/cat_' .. cat, {id = i, mode = 'enable', filters = nil})
    end
    return {place_designated = {value = #p.data}} end}
layouts = {to_data = function(c) return c end}
function reqscript(n) return assert(({quickfort = qf})[n], n) end
assert(load(SRC, 'builder'))()
LISTS = FOOD_LISTS
function all_on(id)
    local f = PILES[id].settings.food
    if not (f.prepared_meals == true) or PILES[id].settings.flags.food ~= true then return false end
    for l, k in pairs(FOOD_LISTS) do
        if #f[l] ~= #types[cats[k]] or #f[l] == 0 then return false end
        for i = 0, #f[l] - 1 do if not (f[l][i] == 1 or f[l][i] == true) then return false end end
    end
    return true
end
"""


def world(numbers=True):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(WORLD, cut(text("ai-builder.lua"), "FOOD_FAST = true", "-- (0.105.40b) why digging (x, y, z) is refused"), numbers)
    return lua, lua.eval


@test("a storage level of wood and food: every food on, all 19 lists as long as the game's, and DFHack asked for the wood alone")
def _():
    for numbers in (True, False):
        lua, e = world(numbers)
        n = e("quickfort_apply('place', {'wood', 'food', 'food'}, 5, 1, 1).place_designated.value")
        assert n == 3 and e("all_on(2) and all_on(3)") is True
        assert e("table.concat(SLOW, ' ')") == "library/cat_wood"
        assert e("FOOD_FILLED.n") == 2 and e("FOOD_FILLED.old") == 0
        assert e("PILES[2].settings.flags.wood") is False


@test("DFHack's own function is back afterwards, also when the blueprint throws, and the error is told as before")
def _():
    lua, e = world()
    lua.execute("OLD = PLUG.import_settings")
    assert e("(pcall(quickfort_apply, 'place', {'boom'}, 5, 1, 1))") is False
    assert "unable to place stockpile" in e("select(2, pcall(quickfort_apply, 'place', {'boom'}, 5, 1, 1))")
    e("quickfort_apply('place', {'food'}, 5, 1, 1)")
    assert e("PLUG.import_settings == OLD") is True


@test("what cannot be filled (a list or a kind DF renamed) goes the old way, and is counted; so with the short way off")
def _():
    lua, e = world()
    lua.execute("df.organic_mat_category.Glob = nil")
    e("quickfort_apply('place', {'food'}, 5, 1, 1)")
    assert e("table.concat(SLOW, ' ')") == "library/cat_food" and e("FOOD_FILLED.old") == 1 and e("#PILES[1].settings.food.meat") == 0
    lua, e = world()
    lua.execute("FOOD_FAST = false")
    e("quickfort_apply('place', {'food'}, 5, 1, 1)")
    assert e("table.concat(SLOW, ' ')") == "library/cat_food"


@test("an import with filters, another mode or another preset is DFHack's")
def _():
    lua, e = world()
    lua.execute("""PILES[1] = new_pile(1)
        with_fast_food(function()
            PLUG.import_settings('library/cat_food', {id = 1, mode = 'enable', filters = {'meat'}})
            PLUG.import_settings('library/cat_food', {id = 1, mode = 'disable'})
            PLUG.import_settings('library/booze', {id = 1, mode = 'enable'})
        end)""")
    assert e("#SLOW") == 3 and e("FOOD_FILLED.n") == 0


@test("the well's search: a floor is read whole only where water_below has something to say; its answers are the same")
def _():
    wells = text("ai-builder-wells.lua")
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(r"""
    SHAPES = {'WALL', 'FLOOR', 'EMPTY'}
    MAP = {}
    local attrs = {}
    for i in ipairs(SHAPES) do attrs[i] = {shape = i} end
    df = {tiletype = {attrs = attrs}, tiletype_shape = SHAPES}
    local function at(x, y, z) return MAP[z] and MAP[z][x] end
    dfhack = {maps = {getTileFlags = function(x, y, z) return at(x, y, z) end,
                      getTileType = function(x, y, z) local t = at(x, y, z) return t and t.tt end}}
    function tile_info(x, y, z)
        local t = at(x, y, z)
        return t and {shape = SHAPES[t.tt], liquid = t.flow_size > 0, depth = t.flow_size, outside = t.outside,
                      feature = t.feature_local or t.feature_global, stagnant = t.st, magma = false, salt = false}
    end
    math.randomseed(7)
    for z = 1, 5 do MAP[z] = {} for x = 1, 4000 do
        if math.random() > 0.02 then
            MAP[z][x] = {tt = math.random() < 0.5 and 3 or math.random(1, 2), flow_size = math.random() < 0.2 and math.random(1, 7) or 0,
                         outside = math.random() < 0.05, feature_local = math.random() < 0.05, feature_global = false, st = math.random() < 0.3}
        end
    end end
    """)
    lua.execute(cut(wells, "WELL_MAX_DROP = 30", "-- The best spot for a well"))
    wrong, left_out, drops = lua.eval(r"""(function()
        local wrong, out, drops = 0, 0, 0
        for x = 1, 4000 do
            local drop, why = water_below(x, 1, 5 + 0)
            if drop then drops = drops + 1 end
            if not under_worth(x, 1, 4) then out = out + 1 if drop or why then wrong = wrong + 1 end end
        end
        return wrong, out, drops
    end)()""")
    assert wrong == 0 and left_out > 800 and drops > 50, (wrong, left_out, drops)
    assert "under_worth(x, y, z - 1)" in cut(wells, "function find_well_spot", "\nend\n")


@test("restrict_water: the same tiles marked, the AI's own paint and the player's kept apart, no table made for each tile")
def _():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(r"""
    TABLES = 0
    function xyz2pos(x, y, z) TABLES = TABLES + 1 return {x = x, y = y, z = z} end
    function reject(e) return {ok = false, error = e} end
    function whole_number(v) return math.tointeger(v) end
    function reqscript() return {ai_value = function(x) return x == 12 and 3 or nil end} end
    df = {tiletype_material = {FROZEN_LIQUID = 9}, tiletype = {attrs = {{material = 1}, {material = 9}}},
          tile_traffic = {Normal = 0, Low = 1, High = 3, Restricted = 2}}
    F = {}
    local function at(x, y, z)
        if type(x) == 'table' then x, y, z = x.x, x.y, x.z end
        local k = x .. ',' .. y .. ',' .. z
        F[k] = F[k] or {flow_size = (z == 3 and (x == 10 or x == 12 or x == 13)) and 4 or 0, liquid_type = false, traffic = (x == 12 or x == 13) and 3 or 0,
                        tt = z == 3 and x == 11 and 2 or 1}
        return F[k]
    end
    dfhack = {maps = {getTileSize = function() return 30, 30, 6 end, getTileFlags = at, getTileType = function(...) return at(...).tt end}}
    """)
    lua.execute(cut(text("ai-bridge-actions-civic.lua"), "function act_restrict_water(a)", "-- (0.104.42) Memorial slabs"))
    lua.execute("R = act_restrict_water({levels = {3}, x = 11, y = 11, radius = 5})")
    e = lua.eval
    assert e("R.water_tiles") == 44 and e("R.marked") == 33, (e("R.water_tiles"), e("R.marked"))    # 4 columns of 11; the player's High (x13) stays
    assert e("F['13,11,4'].traffic") == 3 and e("F['11,11,4'].traffic") == 2 and e("F['12,11,4'].traffic") == 2
    assert e("TABLES") == 44
    lua.execute("R = act_restrict_water({levels = {3}, x = 11, y = 11, radius = 5})")
    assert e("R.already") is True


if __name__ == "__main__":
    finish()
