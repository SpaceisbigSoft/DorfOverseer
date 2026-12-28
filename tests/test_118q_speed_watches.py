"""(0.118 q1-speed) The dearest of our looks in fort B's year (27 Dec): full_hands_told 56 s, cavern_seal 30 to 58, brawls 30, and the
report's mood_stock 14. The same answers from fewer reads.

    python tests/test_118q_speed_watches.py
"""
from __future__ import annotations

import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

LUA = ROOT / "lua"


def text(name):
    return (LUA / f"{name}.lua").read_text(encoding="utf-8")


def between(name, a, b):
    src = text(name)
    i = src.index(a)
    return src[i:src.index(b, i)]


def runtime():
    need_lua()
    from lupa.lua53 import LuaRuntime
    return LuaRuntime(unpack_returned_tuples=True)


REPORTS = r"""
READS, NOW, DAY, INTERRUPT_MAX_REPORTS, INTERRUPT_WINDOW = 0, 0, 1200, 60, 2400
U = {abs_tick = function(y, t) return y * 403200 + t end}
function now_tick() return NOW end
LIST = {}                        -- DF's own: from 0 on, the newest last
local function seen(r) return setmetatable({}, {__index = function(_, k) READS = READS + 1 return r[k] end}) end
df = {global = {world = {status = {reports = setmetatable({}, {__len = function() return #LIST end,
    __index = function(_, i) local r = LIST[i + 1] if not r then error('no report ' .. i) end return seen(r) end})}}}}
function add(id, text, cont) table.insert(LIST, {id = id, year = NOW // 403200, time = NOW % 403200, text = text, repeat_count = 0,
    flags = {continuation = cont}, pos = {x = -1}}) end
function want(t) return t:find('cancels Store item', 1, true) ~= nil and t:find('Drop-off inaccessible', 1, true) ~= nil end
function plain(w) local out = {} for _, r in ipairs(cancel_rows(w)) do if want(r.text) then out[#out + 1] = r.n .. '|' .. r.text end end
    table.sort(out) return table.concat(out, '\n') end
function kept(w) local out = {} for _, r in ipairs(kept_cancels('a', w, want)) do out[#out + 1] = r.n .. '|' .. r.text end
    table.sort(out) return table.concat(out, '\n') end
"""


def reports():
    lua = runtime()
    lua.execute(REPORTS)
    lua.execute(between("ai-threats-survey", "local function read_cancels", "local function race_name"))
    return lua, lua.globals()


@test("DF's cancels kept from look to look: as read whole, through repeats, long lines, the list's front cut off, rows too old and another save")
def _():
    lua, g = reports()
    texts = ("Urist, Miner cancels Store item in bin: Drop-off inaccessible.", "Rith, Cook cancels Store item in barrel: Drop-off inaccessible.",
             "Olin cancels Drink: Interrupted.", "The Fluffy Wambler is born.")
    some = 0
    for seed in range(12):
        rng, ident = random.Random(seed), 1000 * seed
        lua.execute("LIST = {}")
        g.NOW = 500 * seed + 1000
        for _look in range(250):
            g.NOW += rng.choice((1, 50, 50, 50, 400))
            for _n in range(rng.choice((0, 0, 1, 2, 9))):
                ident += rng.choice((1, 1, 3))
                if rng.random() < 0.3:                                 # a line of two reports
                    g.add(ident, "Mafol Umamiteb, Doctor cancels Store item in bin:", False)
                    if rng.random() < 0.3:
                        assert g.kept(9000) == g.plain(9000)           # (read between its two halves)
                    ident += 1
                    g.add(ident, "Drop-off inaccessible.", True)
                else:
                    g.add(ident, rng.choice(texts), False)
            lua.execute("local n = ... for _, r in ipairs(LIST) do if (r.id * 7 + n) % 11 == 0 then r.repeat_count = r.repeat_count + n % 5 end end", rng.randrange(99))
            if rng.random() < 0.1:
                lua.execute("for _ = 1, math.min(#LIST, ...) do table.remove(LIST, 1) end", rng.randrange(1, 20))
            if rng.random() < 0.02:
                lua.execute("LIST = {}")
            if rng.random() < 0.02:                                    # an earlier save loaded: its list ends sooner, its clock is behind
                lua.execute("for _ = 1, #LIST // 2 do table.remove(LIST) end")
                g.NOW = max([0, *(r.year * 403200 + r.time for r in g.LIST.values())]) + 5
                ident += 100
            got = g.kept(9000)
            assert got == g.plain(9000), (seed, _look, got, g.plain(9000))
            some += bool(got)
    assert some > 500, some


@test("3,000 reports: a look reads a fiftieth or less, a dead vector is an answer as before")
def _():
    lua, g = reports()
    g.INTERRUPT_MAX_REPORTS = 4000
    lua.execute("for i = 1, 3000 do NOW = i * 10 add(i, i % 300 == 0 and 'Urist, Miner cancels Store item in bin: Drop-off inaccessible.' or 'A dwarf sneezes.') end")
    g.READS = 0
    a = g.plain(33600)
    whole, g.READS = g.READS, 0
    assert g.kept(33600) == a and g.READS <= whole * 1.1
    g.READS = 0
    lua.execute("NOW = NOW + 50 add(3001, 'Rith, Cook cancels Store item in bin: Drop-off inaccessible.') LIST[3000].repeat_count = 49")
    b = g.kept(33600)
    few = g.READS
    assert b == g.plain(33600) != a and few * 50 <= whole, (few, whole)
    lua.execute("df.global.world.status.reports = nil")
    assert g.kept(33600) == g.plain(33600) == ""


WATCH = r"""
local src = ...
CLOCK, LOOKUPS, TICK, MODS = 0, 0, 1, {x = {v = 1}, y = {}}
SC_MAP_UNLOADED = 4
os = setmetatable({clock = function() return CLOCK end}, {__index = os})
df = {global = {pause_state = false}}
dfhack = {onStateChange = {}, printerr = function() end, BASE_G = _G}
UTIL = {SPEED_ON = true, abs_tick = function() return TICK end}
function reqscript(n) LOOKUPS = LOOKUPS + 1 if n == 'ai-util' then return UTIL end if not MODS[n] then error('no ' .. n) end return MODS[n] end
dfhack.reqscript = reqscript
assert(load(src, 'w'))()
function look(...) local names = {...} local ok, v = dfhack.ai_watched(function() local r for _, n in ipairs(names) do r = reqscript(n) end return r end, 'a') return ok and v end
LOOKUPS = 0
"""


@test("scripts are looked up on the disk once in two real seconds by all the looks together; a new version is taken up then, a failed look-up is never kept")
def _():
    lua = runtime()
    lua.execute(WATCH, text("ai-watches"))
    g = lua.globals()
    for n in range(20):                                    # two seconds of the brawls' watch: every 10 ticks at 100 a second
        g.TICK, g.CLOCK = 10 * n, 0.1 * n - 0.001 * (n > 0)
        assert g.look("x", "y", "x") is not False
    assert g.LOOKUPS == 2, g.LOOKUPS
    lua.execute("MODS.x = {v = 2} CLOCK = 2.5")
    assert g.look("x").v == 2 and g.LOOKUPS == 3
    assert g.look("z") is False and g.look("z") is False and g.LOOKUPS == 5
    lua.execute("MODS.z = {v = 9}")
    assert g.look("z").v == 9
    lua.execute("dfhack.onStateChange['ai-watches'](4) LOOKUPS = 0")
    assert g.look("x").v == 2 and g.LOOKUPS == 1
    lua.execute("LOOKUPS = 0 reqscript('x') reqscript('x')")
    assert g.LOOKUPS == 2                                  # outside a look: the disk, as before
    lua.execute("UTIL.SPEED_ON = false LOOKUPS = 0")
    g.look("x", "x")
    assert g.LOOKUPS == 2


SEAL = r"""
local apart_src, lockable = ...
LOADS, PROJECTS, FREE = 0, {list = {}}, {}
local B = {load_projects = function() LOADS = LOADS + 1 return PROJECTS end}
local WS = {builder = function() return B end, geom = function(p) return p.g end, keepers = function() return {} end}
WS.fort_doors = function(data) local out = {} for _, p in ipairs((data or B.load_projects()).list) do table.insert(out, {x = p.x, y = p.y, z = p.z, project_id = p.id, rescue = p.rescue}) end return out end
local function at(o, data, k) for _, p in ipairs((data or B.load_projects()).list) do if p.x == o.x and p.y == o.y and p.z == o.z then return p[k] end end end
WS.door_blocked = function(o, cits, data) return at(o, data, 'who') end
WS.door_seal_skip = function(o, data) return at(o, data, 'skip') end
local mods = {['ai-well-safety'] = WS, ['ai-cavern-feet'] = {holding_open = function(id) return id % 5 == 0 end}, ['ai-feat-seal'] = {frees = function() return false end},
    ['ai-cavern-ways'] = {switch = function() return true end}, ['ai-cavern-way'] = {SITE_KEY = 'w'},
    ['ai-util'] = {site_get = function(_, d) return d end, abs_tick = function() return 1 end}}
dfhack = {}
function reqscript(n) return mods[n] or error('no ' .. n) end
local A = setmetatable({}, {__index = _G})
assert(load(apart_src, 'apart', 't', A))()
mods['ai-cavern-apart'] = A
A.frees = function(p) return FREE[p.x] == true end
assert(load(lockable, 'lockable'))()
function all(ctx)
    local out = {}
    for _, o in ipairs(OPENINGS) do
        local can, why, who, code = seal_lockable(o, {building = 'Door'}, ctx)
        table.insert(out, table.concat({tostring(can), tostring(why), tostring(who), tostring(code), tostring(A.lets(o.x, o.y, o.z, ctx and ctx.data)), tostring(A.spares(o.x, o.y, o.z, ctx and ctx.data))}, '|'))
    end
    return table.concat(out, '\n')
end
"""


@test("the seal's openings: the same word on each with the projects read once as with the record copied for every one of them")
def _():
    kinds = set()
    for seed in range(40):
        lua, rng = runtime(), random.Random(seed)
        lua.execute(SEAL, text("ai-cavern-apart"), between("ai-threats-survey", "function seal_lockable", "-- (0.105.26 seal fix) What the seal holds"))
        g, t = lua.globals(), lua.table_from
        wells = [{"id": n + 1, "x": n, "y": 1, "z": 5, "g": t({"x": 100 + n, "y": 1, "hz": 3}), "rescue": rng.random() < 0.3 or None,
                  "who": "Urist" if rng.random() < 0.3 else None, "skip": "its gate" if rng.random() < 0.3 else None} for n in range(8)]
        g.PROJECTS.list = t([t({k: v for k, v in w.items() if v is not None}) for w in wells])
        for n in range(8):
            g.FREE[100 + n] = rng.random() < 0.3
        g.OPENINGS = t([t({"x": n, "y": 1, "z": 5, "source": "cavern well" if n < 8 else "scan"}) for n in range(10)])
        want, many = g.all(None), g.LOADS
        g.LOADS = 0
        got = g["all"](lua.eval("{data = reqscript('ai-well-safety').builder().load_projects()}"))
        assert got == want, (seed, got, want)
        assert g.LOADS == 1 and many >= 30, (g.LOADS, many)
        kinds |= {row.split("|")[3] for row in want.split("\n")}
    assert kinds == {"nil", "blocked", "skip"}, kinds


@test("the seal's own calls hand the projects on: the full seal and its walls' look")
def _():
    seal, walls = text("ai-threats-seal"), between("ai-feat-seal", "function look(dry)", "function off()")
    assert "pcall(seal_lockable, o, nil, ctx)" in seal and re.search(r"spares\(b\.centerx, b\.centery, b\.z, ctx\.data\)", seal)
    assert "A.lets(b.centerx, b.centery, b.z, data)" in walls
    release = between("ai-cavern-apart", "function release(", "-- A door the seal locked before")
    assert "save_projects" not in release                  # (so the look's copy holds through its releases)


MOOD = r"""
DECODED = 0
NAMES = {[0] = {[1] = 'INORGANIC:IRON', [2] = 'INORGANIC:PIG_IRON', [3] = 'INORGANIC:RUBY'}, [7] = {[-1] = 'COAL:COKE'}, [4] = {[-1] = 'GLASS_GREEN'}, [5] = {[-1] = 'GLASS_CLEAR'}}
dfhack = {matinfo = {decode = function(it) DECODED = DECODED + 1 local t = NAMES[it.mt] and NAMES[it.mt][it.mi] return t and {getToken = function() return t end} or nil end}}
U = {} df = {global = {world = {items = {other = {}}}}}
function M() return {CLOTH_DIM = 1, item_standing = function(it) return it.st end} end
function reqscript() error('none') end
STOCK_ENOUGH = 100
function fort_group() return 1 end
function group_at(it) return it.g end
function item(mt, mi, st, g, n, bare)
    local it = {id = 1, mt = mt, mi = mi, st = st, g = g, getStackSize = function() return n end}
    if not bare then it.getActualMaterial = function() return mt end it.getActualMaterialIndex = function() return mi end end
    return it
end
function fill() for _, k in ipairs({'BAR', 'CLOTH', 'SKIN_TANNED', 'WOOD', 'ROUGH', 'SMALLGEM', 'BLOCKS', 'CORPSEPIECE'}) do df.global.world.items.other[k] = {} end end
function count() local out = {} count_stock(out) local r = {} for k, v in pairs(out) do if k ~= 'far' then r[#r + 1] = k .. v end end
    for k, v in pairs(out.far) do r[#r + 1] = 'far' .. k .. v end table.sort(r) return table.concat(r, ' ') end
"""


@test("a mood's stock: the same counts with a material's name asked once a count; items whose material can't be asked are read one by one")
def _():
    body = between("ai-feat-moods", "-- (0.118 speed) asked once a material", "-- --- trees ---")
    for seed in range(20):
        got = {}
        for bare in (True, False):
            lua, rng = runtime(), random.Random(seed)
            lua.execute(MOOD)
            lua.execute(body)
            g = lua.globals()
            g.fill()
            for _n in range(300):
                lst = g.df["global"].world["items"].other[rng.choice(("BAR", "ROUGH"))]
                mt, mi = rng.choice(((0, 1), (0, 2), (0, 3), (7, -1), (4, -1), (5, -1), (9, 9)))
                lst[len(lst) + 1] = g.item(mt, mi, rng.choice(("free", "forbidden")), rng.choice((1, 1, 2)), rng.choice((1, 3)), bare)
            got[bare] = (g.count(), g.DECODED)
        assert got[True][0] == got[False][0], (seed, got)
        assert got[False][1] <= 7 < 100 < got[True][1], got


finish()
