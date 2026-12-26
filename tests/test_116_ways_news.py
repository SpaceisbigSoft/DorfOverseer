"""(0.116 ways) A way opened between two surveys of the ways into a cavern: named within days, for a small part of a survey's reads.

    python tests/test_116_ways_news.py        (NEWS=0: without ai-cavern-news, as in 0.115)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import whole_src  # noqa: E402

LUA = ROOT / "lua"
DAY = 1200
WITH = os.environ.get("NEWS") != "0"

# 144 x 144, 14 levels; the cavern's levels are DF's 2 to 10 west of x 100, rock of the fort's own east of it and in a
# block of 20 x 20 round the fort's stair at 40,40; halls at levels 4 and 8 there; a big mine at 8, from x 104
WORLD = r"""
SRC_WAYS, SRC_NEWS, SRC_J, SEED, NEWS = ...
math.randomseed(SEED)
SC_MAP_UNLOADED = 1
READS, NOW, SHAFT, PASSES = 0, 100000, true, 0
local NX, NY, NZ = 9, 9, 14
local names = {'WALL', 'FLOOR', 'STAIR_UPDOWN', 'EMPTY', 'RAMP', 'WALL', 'WALL'}
SHAPE = {WALL = 1, FLOOR = 2, STAIR = 3, EMPTY = 4, RAMP = 5, BUILT = 6}
local attrs = {}
for i in ipairs(names) do attrs[i] = {shape = i, material = i == 6 and 9 or 1} end
local function counted(t) return setmetatable({}, {__index = function(_, k) READS = READS + 1 return t[k] end}) end
local blocks, RAW = {}, {}
local function in_fort(x, y) return math.abs(x - 40) <= 10 and math.abs(y - 40) <= 10 end
for z = 0, NZ - 1 do for bx = 0, NX - 1 do for by = 0, NY - 1 do
    local wt, tt, de = {}, {}, {}
    local raw = {w = {}, t = {}, d = {}}
    local deep = z >= 2 and z <= 10 and bx <= 6
    for lx = 0, 15 do
        local w, t, d = {}, {}, {}
        for ly = 0, 15 do
            local x, y = bx * 16 + lx, by * 16 + ly
            local cave = deep and x < 100 and not in_fort(x, y)
            local s, g = 1, 0
            if cave then
                local q = math.random()
                if q < 0.4 then s, g = 2, 7 elseif q < 0.5 then s = 4 elseif q < 0.55 then s, g = 5, 7 end
            elseif x == 40 and y == 40 then s, g = 3, 3
            elseif (z == 4 or z == 8) and math.abs(x - 40) <= 7 and math.abs(y - 40) <= 7 then s, g = 2, 3
            elseif z == 8 and x >= 104 and x % 3 ~= 0 then s, g = 2, 3 end
            w[ly], t[ly] = g, s
            d[ly] = {feature_global = cave, feature_local = false, flow_size = 0}
        end
        raw.w[lx], raw.t[lx], raw.d[lx] = w, t, d
        wt[lx], tt[lx], de[lx] = counted(w), counted(t), counted(d)
    end
    local k = bx + by * 100 + z * 10000
    RAW[k] = raw
    blocks[k] = counted({walkable = wt, tiletype = tt, designation = de, global_feature = deep and 0 or -1, local_feature = -1})
end end end
function set(x, y, z, shape, g)
    local r = RAW[x // 16 + (y // 16) * 100 + z * 10000]
    r.t[x % 16][y % 16], r.w[x % 16][y % 16] = SHAPE[shape], g
end
function groups_become(old, new)
    for _, r in pairs(RAW) do for lx = 0, 15 do for ly = 0, 15 do
        if r.w[lx][ly] == old then r.w[lx][ly] = new end end end end
end
JOBS = {}
local jl = {}
function xyz2pos(x, y, z) return {x = x, y = y, z = z} end
df = {tiletype = {attrs = attrs}, tiletype_shape = names, tiletype_material = {CONSTRUCTION = 9},
      job_type = {Dig = 1, RemoveConstruction = 2, Haul = 5},
      global = {world = {map = {x_count_block = NX, y_count_block = NY, z_count = NZ}, jobs = {list = jl}}}}
function jobs(list)
    local at = jl
    jl.next = nil
    for _, p in ipairs(list) do at.next = {item = {job_type = p[4], pos = {x = p[1], y = p[2], z = p[3]}}}; at = at.next end
end
dfhack = {maps = {getTileBlock = function(x, y, z)
    if type(x) == 'table' then x, y, z = x.x, x.y, x.z end
    if x < 0 or y < 0 or z < 0 or x >= NX * 16 or y >= NY * 16 or z >= NZ then return nil end
    return blocks[x // 16 + (y // 16) * 100 + z * 10000] end,
    getWalkableGroup = function(p) READS = READS + 1
        return RAW[p.x // 16 + (p.y // 16) * 100 + p.z * 10000].w[p.x % 16][p.y % 16] end}, onStateChange = {}}
local mods = {}
function reqscript(n) return mods[n] or error('no ' .. n) end
local function module(src, name)
    local env = setmetatable({}, {__index = _G})
    assert(load(src, name, 't', env))()
    return env
end
mods['ai-util'] = {abs_tick = function() return NOW end, site_get = function(_, d) return d end,
    citizens = function() return {{pos = {x = 40, y = 40, z = 4}}, {pos = {x = 40, y = 40, z = 8}}} end}
mods['ai-cavern-way'] = {plan_cells = function() return {} end}
mods['ai-cavern-feet'] = {capped = function() return false end}
mods['ai-cavern-lids'] = {holds = function() return false end, WHY = 'x'}
mods['ai-builder'] = {elevation_offset = function() return 0 end}
mods['ai-cavern-junctions'] = module(SRC_J, 'junctions')
W = module(SRC_WAYS, 'ways')
mods['ai-cavern-ways'] = W
if NEWS then N = module(SRC_NEWS, 'news'); mods['ai-cavern-news'] = N; N.LOOK_S = 1000 end
local was = W.cave_near
DOORS = {}
W.BREAK_FN = function() return DOORS end
W.SHAFTS_FN = function() return {tiles = {}, list = SHAFT and {{project_id = 5, x = 3, y = 3, z = 9, ok = false, state = 'open'}} or {}} end
W.SLICE_S = 1000
D = {layer = 1, z_bottom = 2, z_top = 10, started = 0, plan = {}}
AT = nil
function report(day)
    NOW = 100000 + math.floor(day * 1200)
    READS = 0
    local out = {}
    W.report(out, D, {state = 'breach', breached = false})
    local S = W.SURVEY
    if S.done and S.done.at ~= AT then PASSES, AT = PASSES + 1, S.done.at end
    return out.ways, READS
end
"""


def world(seed=1, news=None):
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    on = WITH if news is None else news
    src = [(LUA / n).read_text(encoding="utf-8") if (LUA / n).exists() else "" for n in ("ai-cavern-ways.lua", "ai-cavern-news.lua")]
    lua.globals().load(WORLD)(src[0], src[1], whole_src("ai-cavern-junctions.lua"), seed, on)
    return lua.globals()


def jobs_of(g, rows):
    t = g.load("return {}")()
    for i, row in enumerate(rows):
        r = g.load("return {}")()
        for k, v in enumerate(row):
            r[k + 1] = v
        t[i + 1] = r
    return t


def split(g):
    g.load("""for z = 2, 10 do for x = 0, 99 do for y = 0, 143 do
        if not (math.abs(x - 40) <= 10 and math.abs(y - 40) <= 10) then
            local b = dfhack.maps.getTileBlock(x, y, z)
            if b.walkable[x % 16][y % 16] ~= 0 then set(x, y, z, 'FLOOR', 7) end
        end end end end""")()


def ways(w):
    return {(c.x, c.y, c.z) for c in w.W.SURVEY.done.contacts.values()}


def named(g, spot, frm=5.0, to=27):
    """Days until the spot stands on the list, and the whole surveys paid for it."""
    first = g.PASSES
    day = frm
    while day < to:
        v, _ = g.report(day)
        if spot in ways(g):
            assert v.closed is False
            return day - frm, g.PASSES - first
        day += 1
    return None, g.PASSES - first


def quiet_start(seed=1):
    g = world(seed)
    for day in (0, 1.1, 2.2):
        v, _ = g.report(day)
    assert v.closed is False and g.PASSES == 1 and not ways(g), ways(g)
    return g


def cave_floor(g, x, y, z):
    """The cavern's tile there is floor, and its rock beside is left."""
    g.set(x, y, z, "FLOOR", 7)


@test("nothing opens: 28 days of looks cost less than one survey, and none more is paid")
def _():
    g = world(2)
    _, whole = g.report(0)
    total = [g.report(1.1 * n)[1] for n in range(1, 25)]
    print(f"  a survey reads {whole}; 24 reports of looks {sum(total)} ({sum(total) / whole:.2f}), the dearest {max(total)}, later {total[-1]}; blocks {g.W.SURVEY.done.watch and g.W.SURVEY.done.watch.n}")
    assert g.PASSES == 1
    if WITH:
        assert max(total) < whole / 8 and sum(total) < whole, (sum(total), whole)
        w = g.W.SURVEY.done.watch
        assert w.error is None and w.looks > 24 and w.found == 0 and not w.full, (w.error, w.looks)


@test("a tile dug from the hall's edge out to the cavern: named at the next report, no survey paid")
def _():
    g = quiet_start()
    cave_floor(g, 51, 40, 4)
    for x in (48, 49, 50):
        g.set(x, 40, 4, "FLOOR", 3)
    assert named(g, (50, 40, 4)) == (0, 0)


@test("a wall of the fort's taken down at the cavern's edge; its rock mined out from the cavern's side")
def _():
    g = world()
    for x in (48, 49):
        g.set(x, 40, 4, "FLOOR", 3)
    g.set(50, 40, 4, "BUILT", 0)
    cave_floor(g, 51, 40, 4)
    for y in (39, 41):
        g.set(51, y, 4, "WALL", 0)
    g.report(0), g.report(1.1)
    assert not ways(g)
    g.set(50, 40, 4, "FLOOR", 3)
    assert named(g, (50, 40, 4)) == (0, 0)
    g = world()
    for x in (48, 49, 50):
        g.set(x, 40, 4, "FLOOR", 3)
        for z in (3, 5):
            for y in (39, 40, 41):
                g.set(51, y, z, "WALL", 0)
    for y in (39, 40, 41):
        g.set(51, y, 4, "WALL", 0)
    g.report(0), g.report(1.1)
    assert not ways(g), ways(g)
    g.set(51, 40, 4, "FLOOR", 7)
    assert named(g, (50, 40, 4)) == (0, 0)


@test("a flooded tunnel beside the lake runs dry")
def _():
    g = world()
    for x in (48, 49, 50):
        g.set(x, 40, 4, "FLOOR", 0)
    cave_floor(g, 51, 40, 4)
    g.report(0), g.report(1.1)
    assert not ways(g)
    for x in (48, 49, 50):
        g.set(x, 40, 4, "FLOOR", 3)
    assert named(g, (50, 40, 4)) == (0, 0)


@test("a new stair from above, blocks away from the fort's others: by its dig jobs")
def _():
    g = quiet_start()
    g.jobs(jobs_of(g, [(100, 100, z, 1) for z in range(13, 8, -1)] + [(3, 3, 0, 5)]))
    g.report(4)
    g.jobs(jobs_of(g, []))
    cave_floor(g, 99, 100, 10)
    for z in (13, 12, 11, 10):
        g.set(100, 100, z, "STAIR", 3)
    assert named(g, (100, 100, 10)) == (0, 0)
@test("the fort's walk joins the cavern's: never `closed` from that report on; a survey once the hold is over; one that finds nothing doubles it")
def _():
    g = quiet_start()
    g.SHAFT = False
    assert g.report(2.5)[0].closed is True
    g.groups_become(7, 3)                     # (joined somewhere the looks have no eye on)
    v, _ = g.report(2.8)
    assert v.closed is False and v.joined is True and "joined" in v.words, dict(v)
    assert g.PASSES == 1, "the hold since the last survey was not kept"
    g.report(3.2)
    assert g.PASSES == 2
    n, day = g.PASSES, 4.0
    g.SHAFT = True
    walks = []
    for i in range(48):                       # opens and shuts all day long
        g.groups_become(3 if i % 2 else 7, 7 if i % 2 else 3) if i % 2 == 0 else split(g)
        g.report(day)
        if g.PASSES > n:
            walks.append(day)
            n = g.PASSES
        day += 1.1
    gaps = [round(b - a) for a, b in zip(walks, walks[1:])]
    assert len(walks) <= 5 and all(b >= a for a, b in zip(gaps, gaps[1:])), (walks, gaps)


@test("a pocket beside the cavern the fort did not reach: named once it does")
def _():
    g = world()
    for x in (48, 49, 50):
        g.set(x, 40, 6, "FLOOR", 5)
    cave_floor(g, 51, 40, 6)
    g.report(0), g.report(1.1)
    assert not ways(g)
    for x in (48, 49, 50):
        g.set(x, 40, 6, "FLOOR", 3)
    assert named(g, (50, 40, 6)) == (0, 0)


@test("what the looks add is what a whole survey finds: 12 made-up diggings, and a report's budget only spreads them over days")
def _():
    import random
    for seed in range(12):
        g = quiet_start(seed)
        g.report(3)
        rnd = random.Random(seed)
        if seed % 3 == 0:
            if WITH:
                g.N.LOOK_S = 0               # a block a report at the least
        x = y = 40
        z = rnd.choice((4, 8))
        dx, dy = rnd.choice(((1, 0), (-1, 0), (0, 1), (0, -1)))
        for _n in range(rnd.randint(9, 11)):
            x, y = x + dx, y + dy
            if max(abs(x - 40), abs(y - 40)) <= 10:
                g.set(x, y, z, "FLOOR", 3)
        day = 4.0
        while day < 27:
            g.report(day)
            day += 0.2 if seed % 3 == 0 else 1.1
        got = ways(g)
        assert g.PASSES == 1
        g.W.advance(g.D, 1000, True)
        assert got == ways(g), (seed, got ^ ways(g))


@test("dug behind the survey's back while it still walks, slice after slice: found by the first looks after it")
def _():
    g = world(3)
    g.W.SLICE_S = 0                                   # a block a report
    cave_floor(g, 51, 40, 4)
    n = 0
    while not (g.W.SURVEY and g.W.SURVEY.done):
        g.report(n * 0.001)
        n += 1
        if n == 81 * 7:                               # (levels 1 to 12: past level 4 by now)
            for x in (48, 49, 50):
                g.set(x, 40, 4, "FLOOR", 3)
    assert n > 900 and not ways(g)
    assert named(g, (50, 40, 4), 3) == (0, 0)


@test("wiring: the module is the bridge's; without it the survey is as before")
def _():
    assert "'ai-cavern-news'" in (LUA / "ai-bridge.lua").read_text(encoding="utf-8")
    g = world(1, False)
    g.report(0)
    for day in range(1, 28):
        assert g.report(day)[1] < 100
    assert g.PASSES == 1


if __name__ == "__main__":
    finish()
