"""(0.115 costs) killzones, siege_lane and way_out: the walks that made them dear (90-240, 55 and 66 ms a report in the
fourth game), the same answers from a part of the reads.

    python tests/test_115_costs_walks.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
import lua_modules_util as LM  # noqa: E402

LUA = ROOT / "lua"

# 0.114's own two walks: the ground walked in rings, each citizen's place on its own
OLD_EDGE = """local function reaches_edge(k)
    local known = edge_cache[k]
    if known ~= nil then return known end
    local W, H = map_size()
    local seen, queue, head, result = {[k] = true}, {k}, 1, nil
    local tail = 1
    local function visit(nk, nx, ny, nz)
        if seen[nk] then return end
        local nt = TK(nk, nx, ny, nz)
        if nt and nt.walk and (nt.outside or nt.canopy) and not nt.hidden then
            seen[nk] = true
            tail = tail + 1
            queue[tail] = nk
        end
    end
    while head <= tail do
        local ck = queue[head]
        head = head + 1
        local x, y, z = unkey(ck)
        if x <= 0 or y <= 0 or x >= W - 1 or y >= H - 1 then result = true break end
        if tail > COURTYARD_LIMIT then result = true break end   -- that big: the surface
        local t = TK(ck, x, y, z)
        moves_k(ck, x, y, z, t, visit)
    end
    result = result or false
    for vk in pairs(seen) do edge_cache[vk] = result end
    return result
end
"""

FAKE = r"""
local src, W, H, D = ...
local M = {t = {}, reads = 0}
local env = setmetatable({}, {__index = _G})
env.df = {global = {world = {buildings = {all = {}, other = {TRAP = {}, ZONE_MEETING_HALL = {}}}, units = {active = {}}}}}
env.dfhack = {maps = {}, units = {getCitizens = function() return {} end}, buildings = {}, onStateChange = {},
              persistent = {getSiteData = function(_, d) return d end, saveSiteData = function() end}}
env.reqscript = function(n) error('no ' .. n) end
assert(load(src, 'ai-gates', 't', env))()
env.map_size = function() return W, H, D end
env.tile = function(x, y, z)
    M.reads = M.reads + 1
    if x < 0 or y < 0 or z < 0 or x >= W or y >= H or z >= D then return nil end
    return M.t[x + y * W + z * W * H] or {walk = false, shape = 'WALL', material = 'STONE'}
end
env.ai_surface_box_keys = function() return {} end
function M.set(x, y, z, shape, outside, more)
    M.t[x + y * W + z * W * H] = {walk = shape ~= 'WALL' and shape ~= 'EMPTY', shape = shape, outside = outside,
        material = more == 'tree' and 'TREE' or 'STONE', canopy = more == 'canopy', hidden = more == 'hidden',
        feature = more == 'cave'}
end
function M.random(seed, open)
    math.randomseed(seed)
    M.t = {}
    local shapes = {'FLOOR', 'FLOOR', 'FLOOR', 'RAMP', 'STAIR_UP', 'STAIR_DOWN', 'STAIR_UPDOWN'}
    local more = {'tree', 'canopy', 'canopy', 'hidden', 'cave'}
    for z = 0, D - 1 do for y = 0, H - 1 do for x = 0, W - 1 do
        if math.random() < open then
            M.set(x, y, z, shapes[math.random(#shapes)], math.random() < 0.7, math.random() < 0.15 and more[math.random(5)] or nil)
        end
    end end end
end
local function fresh() env.cache, env.edge_cache = {}, {} end
M.fresh = fresh
-- every tile asked, in an order of the seed's; each fresh-th with nothing known
function M.yards(seed, every)
    local list, out = {}, {}
    for i = 0, W * H * D - 1 do list[#list + 1] = i end
    math.randomseed(seed)
    for i = #list, 2, -1 do local j = math.random(i); list[i], list[j] = list[j], list[i] end
    fresh()
    for n, i in ipairs(list) do
        if every > 0 and n % every == 0 then fresh() end
        local x, y, z = i % W, i // W % H, i // (W * H)
        local k = env.key(x, y, z)
        out[i + 1] = env.inside_or_courtyard(env.T(x, y, z), k) and 'i' or '.'
    end
    return table.concat(out)
end
function M.starts(seed, n)
    math.randomseed(seed)
    local s = {}
    for i = 1, n do s[i] = {x = math.random(0, W - 1), y = math.random(0, H - 1), z = math.random(0, D - 1), id = i} end
    local out = {}
    for _, p in ipairs(env.fort_starts(s)) do out[#out + 1] = p.id end
    local seen, count, op = env.explore(s)
    out[#out + 1] = 'n' .. count
    for _, o in ipairs(op) do out[#out + 1] = o.inside .. '>' .. o.out .. o.kind end
    return table.concat(out, ' ')
end
-- ninety citizens all over the hall: how many stand in the fort, and the neighbours looked at for it
function M.hall()
    local s, n = {}, 0
    for i = 0, 89 do s[#s + 1] = {x = 51 + (i % 10) * 4, y = 51 + i // 10 * 4, z = 0} end
    local was = env.key
    debug.sethook(function() n = n + 1 end, '', 100)
    local got = #env.fort_starts(s)
    debug.sethook()
    return got, n
end
return env, M
"""


def gates(w, h, d, old=False):
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = LM.module_src("ai-gates.lua")
    if old:
        def was(m):
            return OLD_EDGE.rstrip("\n")
        scan = (LUA / "ai-gates-scan.lua").read_text(encoding="utf-8")
        wings = (LUA / "ai-gates-wings.lua").read_text(encoding="utf-8")
        scan2, n = re.subn(r"^local function reaches_edge\(k\)\n.*?^end$", was, scan, flags=re.M | re.S)
        wings2, m = re.subn(r"^ *if big\[nk\] then small = false return end.*\n", "", wings, flags=re.M)
        assert n == 1 and m <= 1
        src = src.replace(LM._lua_string(scan), LM._lua_string(scan2)).replace(LM._lua_string(wings), LM._lua_string(wings2))
        assert LM._lua_string(scan2) in src and LM._lua_string(wings2) in src
    return lua.execute(FAKE.replace("env.map_size", "env.key = function(x, y, z) return (z * 4096 + y) * 4096 + x end\nenv.map_size", 1), src, w, h, d)


@test("a courtyard or the surface: the same for every tile of 40 made-up maps, whatever was asked before")
def _():
    need_lua()
    (new, a), (old, b) = gates(26, 22, 3), gates(26, 22, 3, True)
    kinds = set()
    for seed in range(40):
        for e in (new, old):
            e.COURTYARD_LIMIT = (30, 200, 6000)[seed % 3]
        opened = (0.3, 0.42, 0.5, 0.7)[seed % 4]
        a.random(seed, opened), b.random(seed, opened)
        for every in (0, 7):
            x, y = a.yards(seed, every), b.yards(seed + 100, every)
            assert x == y, (seed, every)
        kinds |= set(x)
    assert kinds == {"i", "."}


@test("where the citizens stand and the openings: the same list in the same order on 40 maps")
def _():
    need_lua()
    (new, a), (old, b) = gates(26, 22, 3), gates(26, 22, 3, True)
    got = set()
    for seed in range(40):
        for e in (new, old):
            e.LEDGE_MAX = (12, 40, 120)[seed % 3]
        opened = (0.35, 0.45, 0.6)[seed % 3]
        a.random(seed, opened), b.random(seed, opened)
        x, y = a.starts(seed, 60), b.starts(seed, 60)
        assert x == y, seed
        got.add(x)
    assert len(got) > 30


def fort(m, n=144):
    """Open ground n x n, a gate in its middle, a hall of 40 x 40 under it."""
    for x in range(n):
        for y in range(n):
            m.set(x, y, 1, "FLOOR", True)
    for x in range(50, 90):
        for y in range(50, 90):
            m.set(x, y, 0, "FLOOR", False)


@test("the ground round a gate 72 tiles from the edge: a tenth of the tiles read; ninety citizens in one hall: half the work")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime  # noqa: F401
    reads, halls = [], []
    for old in (False, True):
        env, m = gates(144, 144, 2, old)
        fort(m)
        m.fresh()
        m.reads = 0
        assert not env.inside_or_courtyard(env.T(72, 72, 1), env.key(72, 72, 1))
        one = m.reads
        assert not env.inside_or_courtyard(env.T(75, 70, 1), env.key(75, 70, 1))
        reads.append((one, m.reads))
        halls.append(m.hall())
    assert halls[0][0] == halls[1][0] == 90 and halls[0][1] * 2 < halls[1][1], halls
    assert reads[0][0] * 10 < reads[1][0] and reads[0][1] * 8 < reads[1][1], reads


KZ = r"""
local src = ...
local C = {starts = 0, maps = 0, just = nil}
local env = setmetatable({}, {__index = _G})
env.df = {global = {world = {units = {active = {}}, items = {other = {}}, buildings = {other = {}}}}}
env.dfhack = {units = {}, maps = {}}
local U = {site_get = function(_, d) return d end, now_tick = function() return C.now end, citizens = function() return {} end,
           REPORT_CTX = {}, dig_forbidden = function() end}
function U.spared(name, n) C[name] = (C[name] or 0) + n end
env.reqscript = function(n) return n == 'ai-util' and U or error('no ' .. n) end
assert(load(src, 'ai-killzone', 't', env))()
local function key(x, y, z) return (z * 4096 + y) * 4096 + x end
local G = {GATES = {scanned = true, scanned_tick = 5, inside = {}, entrances = {{id = 1, x = 10, y = 10, z = 5, kind = 'surface', sealed = true}}},
     key = key, unkey = function(k) return k % 4096, (k // 4096) % 4096, k // (4096 * 4096) end,
     citizen_starts = function() return {{x = 20, y = 10, z = 5}} end, deep_road_keys = function() return {} end,
     free_mechanism_count = function() return 3 end, free_levers = function() return {} end, cache = {old = 1}, edge_cache = {}}
for x = 10, 20 do G.GATES.inside[key(x, 10, 5)] = true end
function G.fort_starts(s) C.starts = C.starts + 1; G.cache, G.edge_cache = {just = C.starts}, {} return s end
function G.T(x, y, z) C.cache = G.cache
    return x >= 10 and x <= 20 and y == 10 and z == 5 and {walk = true, shape = 'FLOOR'} or nil end
function G.moves(x, y, z, t, fn) fn(x + 1, y, z) fn(x - 1, y, z) end
env.gates = function() return G end
env.siege_mod = function() return {tile = G.T, survey = function() return {fortifications = 1, posts = 2} end} end
return env, C, G
"""


def plain(v):
    return {k: plain(v[k]) for k in v.keys()} if hasattr(v, "keys") else v


@test("killzones: with every corridor's plan kept nobody walks from the citizens; the same rows; a new scan walks again")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, C, G = lua.execute(KZ, (LUA / "ai-killzone.lua").read_text(encoding="utf-8"))
    C.now = 1000
    first = plain(env.report(None))
    assert first["entrances"][1]["state"] == "possible" and C.starts == 1, first
    assert C.cache["just"] == 1, "the tiles the citizens' walks read just now are read again"
    C.now = 2000
    second = plain(env.report(None))
    assert C.starts == 1 and C.kz_starts_less == 1, "the citizens' places walked for nothing"
    assert first.pop("plans") == {"kept": 0, "walked": 1} and second.pop("plans") == {"kept": 1, "walked": 0}
    assert first == second
    G.GATES.scanned_tick = 6                    # the gates mapped again: at once, not after the six days
    env.report(None)
    assert C.starts == 2
    G.GATES.scanned_tick, C.now = 6, 2000 + 6 * 1200
    env.report(None)
    assert C.starts == 3


EDGE = r"""
local src, W, H, D, seed = ...
math.randomseed(seed)
local C = {tile = 0, block = 0, index = 0, saved = 0}
local function counted(t) return setmetatable({}, {__index = function(_, k) C.index = C.index + 1 return t[k] end}) end
local blocks, RAW = {}, {}
local function bk(x, y, z) return x // 16 + (y // 16) * 64 + z * 4096 end
for z = 0, D - 1 do for by = 0, (H - 1) // 16 do for bx = 0, (W - 1) // 16 do
    if math.random() < 0.6 then
        local w, raw, bare = {}, {}, math.random() < 0.93      -- (most of a border is rock)
        for lx = 0, 15 do
            local c = {}
            for ly = 0, 15 do c[ly] = not bare and math.random() < 0.3 and math.random(1, 40) or 0 end
            w[lx], raw[lx] = counted(c), c
        end
        RAW[bk(bx * 16, by * 16, z)] = raw
        blocks[bk(bx * 16, by * 16, z)] = {walkable = counted(w)}
    end
end end end
local env = setmetatable({}, {__index = _G})
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {global = {world = {map = {x_count = W, y_count = H, z_count = D}}, plotinfo = {site_id = 1}}}
env.dfhack = {maps = {
    getWalkableGroup = function(p) C.tile = C.tile + 1
        if p.x < 0 or p.y < 0 or p.x >= W or p.y >= H then return 0 end
        local r = RAW[bk(p.x, p.y, p.z)]
        return r and r[p.x % 16][p.y % 16] or 0 end,
    getTileBlock = function(x, y, z) C.block = C.block + 1 return blocks[bk(x, y, z)] end}}
local U = {REPATH = {n = 0}, abs_tick = function() return 1 end, repath_summary = function() end, spared = function(k, n) C[k] = (C[k] or 0) + n end}
env.reqscript = function(n) return n == 'ai-util' and U or error('no ' .. n) end
assert(load(src, 'ai-way-out', 't', env))()
function C.thaw()
    for z = 0, D - 1 do for bx = 0, W // 16 - 1 do
        local r = RAW[bk(bx * 16, 0, z)]
        local any = r == nil
        for lx = 0, 15 do any = any or r[lx][0] ~= 0 end
        if not any then r[5][0] = 77 return bx * 16 + 5, 0, z end
    end end
end
return env, C
"""


@test("way_out: the edge's walk groups by blocks are those by tiles, on odd sizes too; most reads leave the empty strips out")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    for i, (w, h) in enumerate(((144, 144), (96, 192), (48, 33), (17, 40), (1, 20), (20, 1), (31, 2))):
        lua = LuaRuntime(unpack_returned_tuples=True)
        env, C = lua.execute(EDGE, (LUA / "ai-way-out.lua").read_text(encoding="utf-8"), w, h, 9, i)
        got = plain(env.edge_groups(True))
        n, tiles = env.EDGE.tiles, C.tile
        assert tiles == 0 and C.block > 0, "still asked tile by tile"
        C.block = C.index = 0
        env.WAY.reports = 10                    # the next read that is due
        assert plain(env.edge_groups()) == got and env.EDGE.tiles == n
        quick = C.block + C.index
        want, m = env.edge_groups_of(w, h, 0, 8, env.group_at)
        assert got == plain(want) and n == m, (w, h, n, m)
        if w > 90:
            assert quick * 5 < C.tile * 2 and C.edge_calls_less > C.tile, (quick, C.tile)      # (a call and a table a tile)
        # a game that gives no block: tile by tile, as before
        env.dfhack.maps.getTileBlock = None
        assert plain(env.edge_groups(True)) == got and env.EDGE.tiles == n


@test("way_out: a strip walkable since is seen at once by a verdict of 'shut', else at the tenth read at the latest")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, C = lua.execute(EDGE, (LUA / "ai-way-out.lua").read_text(encoding="utf-8"), 96, 96, 9, 3)
    env.edge_groups(True)
    spot = C.thaw()                             # a strip without a walkable tile gets group 77
    assert spot
    reads = 0
    for due in range(1, 12):
        env.WAY.reports = due * 10
        reads += 1
        if 77 in plain(env.edge_groups()):
            break
    assert 1 < reads == env.EDGE_WHOLE_EVERY, reads
    env.EDGE.strips, env.EDGE.quick = lua.table(), 0
    env.WAY.reports = 500
    assert 77 not in plain(env.edge_groups())
    assert 77 in plain(env.edge_groups(True))
    env.edge_groups()
    env.EDGE.strips, env.EDGE.quick = lua.table(), 0
    env.gates = None
    env.citizen_spots = lua.eval("function() return {{x = %d, y = %d, z = %d}} end" % spot)
    env.EDGE.groups = lua.table()               # the cached groups say shut: read whole before it is said
    row = plain(env.report())
    assert row["open"] is True and row["fresh"] is True, row


@test("what was spared is added up in the bridge's perf section and kept in perf.jsonl's rows")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    text = (LUA / "ai-util-helpers.lua").read_text(encoding="utf-8")
    lua.execute(re.search(r"^SPARED = .*?^end$", text, re.M | re.S).group(0))
    lua.execute("df = {global = {enabler = {calculated_fps = 99}}} local U = _G "
                "function reqscript(n) if n == 'ai-util' then return U end error('no ' .. n) end")
    part = (LUA / "ai-bridge-features.lua").read_text(encoding="utf-8")
    lua.execute(re.search(r"^function perf_section\(.*?^end$", part, re.M | re.S).group(0))
    g = lua.globals()
    empty = plain(g.perf_section(lua.table(), lua.table(), 5, 1))
    assert "error" not in empty and "spared" not in empty, empty
    g.spared("edge_calls", 300), g.spared("edge_calls", 20), g.spared("yard_tiles", 0)
    assert plain(g.perf_section(lua.table(), lua.table(), 5, 1))["spared"] == {"edge_calls": 320}
    sys.path.insert(0, str(ROOT / "brain"))
    import perf
    src = Path(perf.__file__).read_text(encoding="utf-8")
    assert '"spared": p["spared"]' in src


if __name__ == "__main__":
    finish()
