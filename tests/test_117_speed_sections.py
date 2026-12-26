"""(0.117 speed) Report sections of a grown fort that asked the same thing again and again: the plants and what they
brew (supplies), the plants a still may take (farms_kitchen), what grows on each plot (farms), the marks on every item
(disposal), the underworld's blocks (deep). Each beside the text of 0.116, on made-up forts: the same answers; the
reads of the game's things and the calls counted.

    python tests/test_117_speed_sections.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

LUADIR = ROOT / "lua"

# N.n counts every field read of a P{...}, N.c every call of a function made with F
BASE = r"""
N = {n = 0, c = 0}
function P(t)
    return setmetatable({}, {__index = function(_, k) N.n = N.n + 1 return t[k] end, __newindex = function(_, k, v) t[k] = v end,
        __len = function() return #t end, __raw = t})
end
function raw(p) return getmetatable(p).__raw end
function F(f) return function(...) N.c = N.c + 1 return f(...) end end
function show(v)
    if type(v) ~= 'table' then return tostring(v) end
    local ks, o = {}, {}
    for k in pairs(v) do ks[#ks + 1] = k end
    table.sort(ks, function(a, b) return tostring(a) < tostring(b) end)
    for i, k in ipairs(ks) do o[i] = tostring(k) .. '=' .. show(v[k]) end
    return '{' .. table.concat(o, ',') .. '}'
end
"""


def text(name: str, first: str, last: str) -> str:
    s = (LUADIR / name).read_text(encoding="utf-8")
    i = s.index(first)
    return s[i:s.index(last, i) + len(last)]


def swap(s: str, *pairs) -> str:
    for a, b in pairs:
        assert s.count(a) == 1, (s.count(a), a)
        s = s.replace(a, b)
    return s


def both(new: str, old: str, head: str, tail: str, runs: list, less: float, calls: bool = False) -> None:
    """The same runs in the text of now and of 0.116: the same words; the reads and calls together (calls: these alone)
    under `less` of before."""
    from lupa.lua53 import LuaRuntime
    got = []
    for src in (new, old):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(BASE + head + src + tail)
        got.append(([lua.eval(r) for r in runs], lua.eval("N.n"), lua.eval("N.c")))
    for r, a, b in zip(runs, got[0][0], got[1][0]):
        assert a == b, (r, a, b)
    assert len(set(got[0][0])) > 1, "every made-up fort says the same: the test sees nothing"
    a, b = ((0 if calls else g[1]) + g[2] for g in got)
    print(f"   reads {got[1][1]} -> {got[0][1]}, calls {got[1][2]} -> {got[0][2]}")
    assert a < less * b, (a, b)


# --- supplies: which plants brew ------------------------------------------------------------------------------------
@test("supplies: the brewable units of a store of plants and growths; a material is asked once")
def _():
    need_lua()
    head = r"""
local function mat(t, i) return i ~= 8 and {material = P{reaction_product = P{id = P{'A', t % 3 == 0 and 'DRINK_MAT' or 'B', 'C'}}}} or nil end
dfhack = {matinfo = {decode = F(function(it) return mat(raw(it).t, raw(it).i) end)}}
"""
    now = text("ai-bridge-report-supplies.lua", "function brewable(item)", "\nend\n") + "\n" + \
        text("ai-bridge-report-supplies.lua", "local function brewable_once()", "\nend\n")
    tail = r"""
function store(seed)
    math.randomseed(seed)
    local list, n = {}, 0
    for k = 1, 400 do
        local t, i, bad = math.random(2, 4), math.random(1, 8), math.random(50) == 1
        list[k] = P{t = t, i = i, mat_type = not bad and t or nil, mat_index = i}
    end
    local ask = ONCE()
    for k, it in ipairs(list) do if ask(it) then n = n + k end end
    return n
end
"""
    both(now + "ONCE = brewable_once\n", now + "ONCE = function() return brewable end\n", head, tail,
         [f"store({s})" for s in range(12)], 0.5)


# --- farms_kitchen: the plants a still may take ---------------------------------------------------------------------
@test("farms_kitchen: the free brewable plants the dwarves can walk to, in the same order; a barrel's tile asked once")
def _():
    need_lua()
    new = text("ai-feat-farms.lua", "local function brew_plants()", "\nend\n")
    a = new.index("    local walk = {}")
    old = new[:a] + new[new.index("    for _, it in ipairs(df.global.world.items.other.PLANT)"):]
    i, j = old.index("            if raws[k] then\n"), old.index("    return out")
    old = old[:i] + """            local x, y, z = dfhack.items.getPosition(it)
            if raws[k] and x and groups[B.walk_group(x, y, z)] and not dfhack.items.getHolderUnit(it) then
                table.insert(out, {kind = raws[k], n = it:getStackSize(), x = x, y = y, z = z})
            end
        end
    end
""" + old[j:]
    head = r"""
local B = {citizen_groups = function() return {[2] = true, [5] = true} end,
    walk_group = F(function(x, y, z) return (x * 7 + y * 3 + z) % 6 end),
    plant_brews = F(function(r) return raw(r).i % 3 ~= 0 and 'plant' or r.i == 3 and 'growth' or nil end), plant_thread = F(function(r) return r.i == 4 end)}
reqscript = function() return B end
df = {plant_raw = {find = F(function(i) return i < 9 and P{i = i, id = 'P' .. i} or nil end)}, global = {world = {items = {other = {}}}}}
dfhack = {items = {getPosition = F(function(it) local r = raw(it) return r.x, r.y, r.z end), getHolderUnit = F(function(it) return raw(it).held end)}}
"""
    tail = r"""
function store(seed)
    math.randomseed(seed)
    local r, list = math.random, {}
    for k = 1, 500 do
        local gone, n = r(40) == 1, r(1, 9)
        list[k] = P{flags = P{forbid = r(20) == 1, in_job = r(20) == 1, rotten = r(30) == 1}, mat_index = r(1, 9), mat_type = 419,
            x = not gone and r(1, 6) or nil, y = r(1, 5), z = r(1, 2), held = r(20) == 1 and {} or nil, getStackSize = function() return n end}
    end
    df.global.world.items.other.PLANT = list
    return show(brew_plants())
end
"""
    new, old = (s.replace("local function brew_plants()", "function brew_plants()") for s in (new, old))
    both(new, old, head, tail, [f"store({s})" for s in range(12)], 0.6, calls=True)


# --- farms: what grows where ----------------------------------------------------------------------------------------
@test("farms: each plot's crops, choices and idle seasons as before; a kind of place asked once a season")
def _():
    need_lua()
    new = text("ai-builder-farms-crops.lua", "function crop_grows_on(", "\nend\n") + "\n" + \
        text("ai-builder-farms-crops.lua", "function farm_plot_list(", "\nend\n")
    a, b = new.index("    -- (0.117 speed) the crops in store"), new.index("    for _, b in ipairs(farm_plot_buildings())")
    old = swap(new[:a] + new[b:], ("""            local cands, nb = growing(place, s), 0
            local n = #cands
            for _, c in ipairs(cands) do
                any[c.idx] = true
                if s == season and c.brews then nb = nb + 1 end
            end
""", """            local n, nb, cands = 0, 0, {}
            for idx, c in pairs(seeds) do
                local r = c > 0 and plant_raw(idx)
                if r and crop_in_season(r, s) and crop_grows_on(r, place) then
                    n = n + 1
                    any[idx] = true
                    table.insert(cands, {idx = idx, brews = plant_brews(r) ~= nil})
                    if s == season and plant_brews(r) ~= nil then nb = nb + 1 end
                end
            end
"""))
    head = r"""
SEASON_FLAGS = {'SPRING', 'SUMMER', 'AUTUMN', 'WINTER'}
ez = function(z) return z end
season_number = function() return 7 end
RAWS, PLOTS = {}, {}
plant_raw = F(function(i) return RAWS[i] end)
plant_flag = F(function(r, n) return r.flags[n] end)
crop_underground = F(function(r) return r.flags.UNDER == true end)
crop_in_season = F(function(r, s) return r.flags[SEASON_FLAGS[s + 1]] == true end)
plant_brews = F(function(r) return r.brews end)
plot_place = F(function(x) return PLOTS[x].place end)
farm_plot_buildings = function() local o = {} for i, p in ipairs(PLOTS) do o[i] = p.b end return o end
farm_crops_data = function() return {set = SETS} end
local seen = {fresh = function(r, c) local o = {} for _, e in ipairs(c) do if e.idx % 4 ~= r then o[#o + 1] = e end end return o end,
              pick_record = function(_, id) return tonumber(id) % 4 end, crop_stands = function(_, n, _, left) return n > 2 or left == 0 end}
settler = function() return SETTLED and seen or nil end
reqscript = function() error('none here') end
"""
    tail = r"""
function fields(seed, all)
    math.randomseed(seed)
    local r = math.random
    RAWS, PLOTS, SETS, SETTLED = {}, {}, {}, seed % 2 == 0
    local seeds = {}
    for i = 1, 22 do
        local f = {SEED = r(12) ~= 1, UNDER = r(3) == 1, BIOME_GRASS = r(3) > 1, BIOME_TAIGA = r(3) > 1, GOOD = r(9) == 1, EVIL = r(9) == 1, SAVAGE = r(9) == 1}
        for _, s in ipairs(SEASON_FLAGS) do f[s] = r(3) > 1 end
        RAWS[i] = P{id = 'C' .. i, flags = P(f), brews = r(2) == 1 and 'plant' or nil}
        if r(5) > 1 then seeds[i] = r(0, 6) end
    end
    for n = 1, 45 do
        local under = r(2) == 1
        local evil, savage = r(6) == 1, r(4) == 1
        local id = {}
        for s = 0, 3 do id[s] = r(4) == 1 and -1 or r(1, 23) end
        PLOTS[n] = {place = {under = under, biome = not under and (r(2) == 1 and 'GRASS' or 'TAIGA') or nil,
                             align = r(5) > 1 and {good = false, evil = evil, savage = savage} or nil},
                    b = {id = n, centerx = n, centery = 1, z = 3, x1 = 1, x2 = 3, y1 = 1, y2 = 2, plant_id = id}}
        if r(2) == 1 then SETS[tostring(n)] = {id[0], id[1], id[2], id[3]} end
    end
    return show(farm_plot_list(seeds, seed % 4, all))
end
"""
    both(new, old, head, tail, [f"fields({s}, {'true' if s % 3 else 'nil'})" for s in range(12)], 0.4)


# --- disposal: the marks --------------------------------------------------------------------------------------------
@test("disposal: the marks counted as before on items gone, forbidden, melted and dumped; an unmarked item read twice, not four times")
def _():
    need_lua()
    s = (LUADIR / "ai-disposal.lua").read_text(encoding="utf-8")
    i = s.index("    local dumps, spots\n")
    loop = s[i:s.index("    out.smelters, out.magma_smelters", i)]
    old = swap(loop, ("        local dump, melt = f.dump, f.melt        -- (0.117 speed) the marks first: hardly an item of 20,000 has one\n", ""),
               ("if (dump or melt) and not (f.removed", "if not (f.removed"), ("            if dump then", "            if f.dump then"),
               ("if melt then", "if f.melt then"))
    head = r"""
position = function(it) return raw(it).x, 1, 1 end
outside_tile = function(x) return x % 2 == 0 end
dump_zones = function() return {} end
in_dump = function(_, x) return x > 7 end
U = {danger_spots = function() return {} end, near_danger = function(_, x) return x == 4 end}
"""
    wrap = ("function marks(seed)\n    math.randomseed(seed)\n    local r, list = math.random, {}\n    for k = 1, 600 do\n"
            "        list[k] = P{x = r(9), flags = P{removed = r(30) == 1, garbage_collect = r(30) == 1, forbid = r(3) == 1,"
            " dump = r(20) == 1, melt = r(25) == 1}}\n    end\n    local out = {marked_dump = 0, marked_melt = 0, marked_dump_outside = 0}\n")
    end = "\n    return show(out)\nend\n"
    both(wrap + loop + end, wrap + old + end, head, "", [f"marks({s})" for s in range(12)], 0.7)


# --- deep: the underworld's blocks ----------------------------------------------------------------------------------
@test("deep: a round of the underworld's blocks: seen or not as before, whichever of its 16 tiles is open; a quarter of the reads and calls")
def _():
    need_lua()
    src = (LUADIR / "ai-util-dig.lua").read_text(encoding="utf-8")
    walk = text("ai-util-dig.lua", "local function hazard_block(", "\nend\n")
    new = walk + "\n" + text("ai-util-dig.lua", "local function under_seen(b)", "\nend\n")
    assert "if under_seen(b) then acc.base.underworld_seen = true end" in src
    assert int(src.split("HAZARD_SLICE_MS = ")[1].split()[0]) * 3 == 30      # a third of the time for under a third of the work
    head = r"""
deep_inorganic = function() return false end
block_tube = function(b) local f = b.local_feature if f == nil or f < 0 then return nil end return false end
block_global = function(b) local f = b.global_feature if f == nil or f < 0 then return nil end return 'under' end
df = {block_square_event_mineralst = {is_instance = F(function() return true end)}}
dfhack = {maps = {}}
function world(seed)
    math.randomseed(seed)
    local r, blocks, list = math.random, {}, {}
    local open = seed % 3 > 0 and r(40) or 0
    for k = 1, 40 do
        local d = {}
        for x = 0, 15 do local row = {} for y = 0, 15 do row[y] = P{hidden = true} end d[x] = P(row) end
        if k == open then d[r(0, 15)] = nil end
        for x = 0, 15 do if not d[x] then local row = {} for y = 0, 15 do row[y] = P{hidden = r(4) > 1} end d[x] = P(row) end end
        blocks[k] = P{map_pos = P{x = k * 16, y = 0, z = 3}, block_events = P{P{inorganic_mat = 5}}, local_feature = -1, global_feature = 9, designation = P(d)}
        list[k] = {k * 16, 0, 3, under = true}
    end
    dfhack.maps.getTileBlock = F(function(x) return blocks[x // 16] end)
    dfhack.maps.isTileVisible = F(function(x, y) return raw(raw(raw(raw(blocks[x // 16]).designation)[x % 16])[y % 16]).hidden == false end)
    return list
end
"""
    seen = r"""
function round(seed)
    local base = {underworld_seen = false}
    for _, b in ipairs(world(seed)) do
        if not base.underworld_seen then
            %s
        end
    end
    return base.underworld_seen
end
"""
    both(new + seen % "if under_seen(b) then base.underworld_seen = true end",
         walk + seen % "hazard_block(dfhack.maps.getTileBlock(b[1], b[2], b[3]), base, {}, nil, {})", head, "",
         [f"round({s})" for s in range(24)], 0.28)


if __name__ == "__main__":
    finish()
