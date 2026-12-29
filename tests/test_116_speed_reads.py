"""(0.116 speed) The looks and sections that read the same thing again and again: bridge_watch (every 5 ticks while a pull
waits), the walled cells' strays, the draft's "digs for the fort", the skilled without their
work, the missions' sites. Each beside the text it had before, on made-up forts: the same answers, fewer reads.

    python tests/test_116_speed_reads.py
"""
from __future__ import annotations

import re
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
        __len = function() N.n = N.n + 1 return t[0] ~= nil and #t + 1 or #t end, __raw = t,
        __pairs = function() return pairs(t) end})
end
function raw(p) return getmetatable(p).__raw end
function F(f) return function(...) N.c = N.c + 1 return f(...) end end
-- DF's ipairs starts at 0; these lists are Lua's own, read one by one
function show(v)
    if type(v) ~= 'table' then return tostring(v) end
    local ks = {}
    for k in pairs(v) do table.insert(ks, k) end
    table.sort(ks, function(a, b) return tostring(a) < tostring(b) end)
    for i, k in ipairs(ks) do ks[i] = tostring(k) .. '=' .. show(v[k]) end
    return '{' .. table.concat(ks, ',') .. '}'
end
"""


def part(name: str, first: str, last: str = "") -> str:
    """The function `first` of lua/<name> (to the end of `last`)."""
    s = (LUADIR / name).read_text(encoding="utf-8")
    i = s.index(first)
    return s[i:s.index("\nend\n", s.index(last or first, i)) + 5]


def swap(s: str, *pairs) -> str:
    for a, b in pairs:
        assert s.count(a) == 1, (s.count(a), a)
        s = s.replace(a, b)
    return s


def runtime(*srcs):
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(BASE)
    for s in srcs:
        lua.execute(s)
    return lua


def both(new: str, old: str, runs) -> tuple:
    """The same runs in the text of now and of before: the same words; the reads and calls of each."""
    got = []
    for src in (new, old):
        lua = runtime(src)
        got.append(([lua.eval(r) for r in runs], lua.eval("N.n"), lua.eval("N.c")))
    for r, a, b in zip(runs, got[0][0], got[1][0]):
        assert a == b, (r, a, b)
    return got[0], got[1]


# --- the bridge ---------------------------------------------------------------------------------------------------
BRIDGE = r"""
IMMINENT, WIDE, BRIDGE_PATH_STEPS, CROSS_STILL, CROSS_LONG, CROSS_GAP, CROSSING = 12, 32, 20, 300, 1200, 300, {}
T = 0
now_tick_abs = function() return T end
trader_unit = F(function(u) return raw(u).trader == true end)
local un = {}
for k, f in pairs({isDead = 'dead', isDanger = 'danger', isInvader = 'invader', isAnimal = 'animal', isCitizen = 'citizen'}) do
    un[k] = F(function(u) local v = raw(u)[f] if v == 'err' then error('unread') end return v == true end)
end
dfhack = {units = un}
df = {global = {plotinfo = {civ_id = 1}, world = {units = {active = {}}}}}
local function sign(a) return a > 0 and 1 or a < 0 and -1 or 0 end
local function one()
    local r = math.random
    local x, y, z = r(0, 90), r(0, 60), r(0, 9) < 6 and 5 or r(0, 40)
    local gx, gy, gz = r(0, 90), r(0, 60), r(0, 9) < 6 and 5 or r(0, 40)
    if r(4) == 1 then gx, gy, gz = r(43, 48), r(28, 33), 5 end
    if r(5) == 1 then x, y, z = r(41, 50), r(26, 35), r(4, 6) end
    local px, py, pz, n = {}, {}, {}, 0
    local cx, cy, cz, idle = x, y, z, r(3) == 1
    local over = r(3) == 1 and {r(44, 47), r(29, 32), 5} or nil        -- its way leads over the bridge and on
    while not idle and n < 60 do
        local tx, ty, tz = gx, gy, gz
        if over then tx, ty, tz = table.unpack(over) end
        if cx == tx and cy == ty and cz == tz then if over then over = nil goto more else break end end
        cx, cy, cz = cx + sign(tx - cx), cy + sign(ty - cy), cz + sign(tz - cz)
        px[n], py[n], pz[n], n = cx, cy, cz, n + 1
        ::more::
    end
    return {id = r(1, 400), pos = P{x = x, y = y, z = z}, flags1 = P{caged = r(20) == 1, chained = false}, civ_id = r(3) == 1 and 2 or 1,
        path = r(30) ~= 1 and P{path = P{x = P(px), y = P(py), z = P(pz)}, dest = not (idle and r(2) == 1) and P{x = gx, y = gy, z = gz} or nil} or nil,
        dead = r(15) == 1 or r(40) == 1 and 'err', danger = r(12) == 1 or r(40) == 1 and 'err', invader = r(25) == 1,
        animal = r(8) == 1, citizen = r(3) ~= 1 or r(20) == 1 and 'err', trader = r(8) == 1}
end
function look(seed, n)
    math.randomseed(seed)
    CROSSING = {}
    local list, out = {}, {}
    for i = 1, n do local u = one() list[i] = P(u) end
    df.global.world.units.active = list
    local b = {id = 9, x1 = 44, x2 = 47, y1 = 29, y2 = 32, z = 5}
    for _, t in ipairs({0, 100, 290, 310, 700, 1300}) do T = t table.insert(out, show(bridge_watch(b))) end
    return table.concat(out, ' ') .. show(CROSSING)
end
"""


@test("a bridge looked at: the same word on who is on it, near it, on his way over it, for 300 made-up crowds; fewer reads")
def _():
    need_lua()
    head = BRIDGE + part("ai-gates-watch.lua", "function no_headway") + "local NEAR_BOX = 4\n" \
        + part("ai-gates-watch-look.lua", "function is_wagon") + "fierce_unit = function() return false end\n"
    watch = part("ai-gates-watch.lua", "function bridge_watch")
    steps = part("ai-gates-watch-look.lua", "function bridge_steps")
    each = swap(steps, ("i = i + d\n", "i = i + 1\n"))
    was = swap(watch, ("if close_by or steps then", "if close_by or okp and dz <= BRIDGE_PATH_STEPS and d <= BRIDGE_PATH_STEPS then"),
               ("= not close_by and okp and dz <= BRIDGE_PATH_STEPS and d <= BRIDGE_PATH_STEPS and bridge_steps(u, b)", "= nil"))
    a, b = both(head + steps + watch, head + each + was, [f"look({s}, {(3, 12, 90)[s % 3]})" for s in range(300)])
    print("   reads, calls:", b[1:], "->", a[1:])
    words = " ".join(a[0])
    for w in ("cross=true", "on=true", "enemy=true", "coming=true", "merchant=true", "unknown=true", "still="):
        assert w in words, w
    assert a[1] < 0.75 * b[1] and a[2] < 0.85 * b[2], (a[1:], b[1:])


# --- the walled cells ---------------------------------------------------------------------------------------------
CELLS = r"""
local T = 1
dfhack = {units = {}}
MOVED = {}
GAME = {shape = function(x) return x % 5 == 0 and 'FLOOR' or 'WALL' end, lost_record = function(u) return raw(u).vamp == true end}
strangers_out = function() end
changed = function(u) return raw(u).form == true end
cursed = function(u) return raw(u).cursed == true end
danger = function() return DANGER end
key_of = function(v) return v.x .. ',' .. v.y .. ',' .. v.z end
way_out_tile = function(v) return v.x % 7 ~= 0 and {x = v.x + 9, y = v.y, z = v.z} or nil end
wall_down = function(v, why) table.insert(MOVED, 'down ' .. key_of(v) .. why) end
local function say(a, b) table.insert(MOVED, a .. ' ' .. b) end
local function unit_name(u) return 'u' .. raw(u).id end
local function user_of(d, key) for id, r in pairs(d.inside) do if r.key == key then return id end end end
local function move(u, p) local w = raw(u) if w.stuck then return false, 'no' end w.pos = P{x = p.x, y = p.y, z = p.z} return true end
"""
CELLS_RUN = r"""
function look(seed, nv, n)
    math.randomseed(seed)
    MOVED = {}
    local r, d, list, keys = math.random, {vaults = {}, inside = {}}, {}, {}
    DANGER = ({true, false})[r(3)]
    -- (one cell alone each: the order of a table's keys is no part of the answer)
    for i = 1, nv do
        local v = {x = r(1, 30), y = i, z = 7, door = {x = r(1, 9), y = i}, phase = ({'ready', 'wall', 'bad', 'dig'})[r(4)]}
        local k = key_of(v)
        d.vaults[k] = v
        table.insert(keys, v)
    end
    for i = 1, n do
        local v = keys[r(nv)]
        local at = r(6) == 1 and P{x = v.x, y = v.y, z = v.z} or P{x = r(1, 40), y = r(nv), z = r(6, 8)}
        list[i] = P{id = i, pos = at, vamp = r(9) == 1, cursed = r(5) == 1, form = r(12) == 1, stuck = r(6) == 1,
            syndromes = r(9) ~= 1 and P{active = {}} or nil}
        if r(20) == 1 then d.inside[tostring(i)] = {key = key_of(v), babies = {r(n)}} end
    end
    strays(d, list, 0, 5)
    table.sort(MOVED)
    return table.concat(MOVED, '|') .. show(d)
end
"""


@test("whoever stands in a walled cell unrecorded: found and answered as before; everybody's place read once, not for each cell")
def _():
    need_lua()
    s = (LUADIR / "ai-feat-weres.lua").read_text(encoding="utf-8")
    at = re.search(r"^function tile_no.*\nlocal function at\(u, p\).*\n", s, re.M).group(0)
    body = part("ai-feat-weres.lua", "local function strays")
    was = swap(body, ("ipairs(by[tile_no(v)] or {})", "ipairs(list)"), ("if not by then", "if false then"))
    run = "\nfunction G_strays(...) return strays(...) end\n" + CELLS_RUN
    a, b = both(CELLS + at + body + run, CELLS + at + was + run, [f"look({s}, {(2, 9, 16)[s % 3]}, 92)" for s in range(120)])
    print("   reads:", b[1], "->", a[1])
    words = " ".join(a[0])
    assert all(w in words for w in ("adopted", "put out", "bad_vault", "vampire walled in: kept")), "too few cases"
    assert a[1] < 0.4 * b[1], (a[1], b[1])


@test("an animal in a walled cell is still put out, one beside it is not")
def _():
    need_lua()
    s = (LUADIR / "ai-feat-weres.lua").read_text(encoding="utf-8")
    lua = runtime(CELLS, re.search(r"^function tile_no.*\n", s, re.M).group(0),
                  "local is, say, unit_name, move = function() return false end, function(a, b) table.insert(MOVED, b) end, "
                  "function(u) return 'u' .. raw(u).id end, function(u) return true end\n" + part("ai-weres-vaults.lua", "function strangers_out"),
                  "df = {global = {world = {units = {active = {P{id = 1, pos = P{x = 3, y = 4, z = 5}}, P{id = 2, pos = P{x = 4, y = 4, z = 5}}, "
                  "P{id = 3, pos = P{x = 3, y = 4, z = 5}}}}}}}\n"
                  "strangers_out({inside = {}, vaults = {a = {x = 3, y = 4, z = 5, door = {x = 2, y = 4}, phase = 'ready'}}}, {{id = 3}})")
    assert lua.eval("table.concat(MOVED, '|')") == "u1 was walled in 3,4,5: put out"


# --- the draft and the diggers ------------------------------------------------------------------------------------
DIG = r"""
local REC = {}
df = {unit_labor = {MINE = 0}}
record = function() N.c = N.c + 1 return {ids = REC.ids, crew = {size = REC.size}} end
is_on = function(r) return r.crew.size > 0 end
GAME = {citizens = function() return LIST end}
local function holds(u, name) N.c = N.c + 1 return u.status.labors[0] == true end
"""
DIG_RUN = r"""
function fort(seed, n, miners, crew)
    math.randomseed(seed)
    LIST = {}
    for i = 1, n do LIST[i] = P{id = i, military = P{squad_id = math.random(5) == 1 and 3 or -1}, status = P{labors = P{[0] = false}}} end
    for _ = 1, miners do raw(raw(raw(LIST[math.random(n)]).status).labors)[0] = true end
    REC.ids, REC.size = {}, crew
    for i = 1, crew do REC.ids[i] = math.random(n) end
end
function whole() local out, d = {}, diggers() for _, u in ipairs(LIST) do table.insert(out, tostring(d[u.id] == true)) end return table.concat(out, ' ') end
function each() local out = {} for _, u in ipairs(LIST) do table.insert(out, tostring(diggers(u)[u.id] == true)) end return table.concat(out, ' ') end
"""


@test("who digs for the fort: asked for one dwarf the same as the whole list says; no walk over everybody for one who is no miner")
def _():
    need_lua()
    lua = runtime(DIG + part("ai-feat-dig_crew.lua", "function diggers") + DIG_RUN)
    seen = set()
    for s in range(60):
        lua.eval(f"fort({s}, 90, {(0, 1, 2, 7)[s % 4]}, {(0, 0, 4)[s % 3]})")
        w = lua.eval("whole()")
        assert w == lua.eval("each()"), s
        seen.add(w.count("true"))
    assert {0, 1} <= seen and max(seen) > 2, seen
    lua.eval("fort(3, 90, 7, 0)")
    lua.execute("N.n, N.c = 0, 0")
    lua.eval("each()")
    calls = lua.eval("N.c")
    print("   calls for 90 dwarves:", 90 * 91, "at most before ->", calls)
    assert calls < 600, calls
    assert "diggers(u)[u.id]" in (LUADIR / "ai-military-draft.lua").read_text(encoding="utf-8")


# --- the skilled without their work -------------------------------------------------------------------------------
LABOR = r"""
SKILLED = 3
local LIST, DETAILS = {}, {}
U = {abs_tick = function() return 1000 end, site_get = function() N.c = N.c + 1 return GIVEN end}
GIVEN_KEY, GIVEN_HOLD = 'k', 500
df = {unit_labor = {_last_item = 40}, job_skill = {}, work_detail_mode = {[0] = 'OnlySelectedDoesThis', [1] = 'EverybodyDoesThis'}}
for i = 0, 40 do df.unit_labor[i] = 'L' .. i df.job_skill['S' .. i] = i + 100 end
local function details() return DETAILS end
local function enum(e, k) if k == nil then return nil end return e[k] end
skill_token_for = function(l) return l % 5 ~= 0 and 'S' .. l or nil end
rec_member_ids = function() return REC end
kept_miner_ids = function() return KEPT end
local function report_citizens() return LIST end
local function grown(u) N.c = N.c + 3 return not raw(u).child end
local function in_squad(u) return u.military.squad_id >= 0 end
"""
LABOR_OLD = r"""
function skilled_off(limit)
    local list = details() or {}
    local out = {}
    local seen = {}
    local rec, kept = rec_member_ids(), kept_miner_ids()
    for _, d in ipairs(list) do
        local okm, m = pcall(function() return df.work_detail_mode[d.flags.mode] end)
        if okm and m ~= 'EverybodyDoesThis' and m ~= 'NobodyDoesThis' then
            for l = 0, df.unit_labor._last_item do
                local okl, allowed = pcall(function() return d.allowed_labors[l] end)
                if okl and allowed and not seen[l] then
                    seen[l] = true
                    local tok = df.unit_labor[l]
                    local sk = enum(df.job_skill, skill_token_for(l))
                    local n = 0
                    local lost = given_lately(tok)
                    if sk then
                        for _, u in ipairs(report_citizens(true)) do
                            if grown(u) and not in_squad(u) and not u.status.labors[l] and skill(u, sk) >= SKILLED
                                    and not kept[u.id] and not rec[u.id] and not is_member(d, u.id) and not lost[u.id] then
                                n = n + 1
                            end
                        end
                    end
                    if n > 0 and tok then table.insert(out, {labor = tok, skilled = n, detail = tostring(d.name)}) end
                end
            end
        end
    end
    table.sort(out, function(a, b) return a.skilled > b.skilled end)
    local r = {}
    for i = 1, math.min(limit or 10, #out) do r[i] = out[i] end
    return r
end
"""
LABOR_RUN = r"""
function look(seed, n)
    math.randomseed(seed)
    local r = math.random
    LIST, DETAILS, REC, KEPT, GIVEN = {}, {}, {[r(n)] = true}, {[r(n)] = true}, {}
    for i = 1, n do
        local sk, lab = {}, {}
        for k = 1, r(0, 9) do sk[k] = P{id = 100 + r(0, 40), rating = r(0, 6)} end
        for _ = 1, 4 do lab[r(0, 40)] = true end
        LIST[i] = P{id = i, child = r(6) == 1, military = P{squad_id = r(5) == 1 and 2 or -1},
            status = P{labors = P(lab), current_soul = r(20) ~= 1 and P{skills = P(sk)} or nil}}
    end
    for i = 1, 8 do
        local a = {}
        for _ = 1, 6 do a[r(0, 40)] = true end
        DETAILS[i] = {name = 'd' .. i, flags = {mode = i == 8 and 1 or 0}, allowed_labors = a, assigned_units = {r(n), r(n), r(n)}}
    end
    for i = 1, 12 do GIVEN['L' .. r(0, 40)] = {[tostring(r(n))] = r(400, 1000), [tostring(r(n))] = r(400, 1000)} end
    return show(skilled_off(50))
end
"""


@test("the skilled whose work is not theirs: the same rows for 150 made-up forts; childhood, squads and skills read once a dwarf")
def _():
    need_lua()
    fns = "\n".join(part("ai-labor.lua", f"local function {n}(") for n in ("given_state", "given_lately", "skill", "skills_of", "is_member"))
    a, b = both(LABOR + fns + part("ai-labor.lua", "function skilled_off") + LABOR_RUN, LABOR + fns + LABOR_OLD + LABOR_RUN,
                [f"look({s}, {(3, 30, 92)[s % 3]})" for s in range(150)])
    print("   reads, calls:", b[1:], "->", a[1:])
    assert "skilled=" in " ".join(a[0])
    assert a[1] < 0.4 * b[1] and a[2] < 0.2 * b[2], (a[1:], b[1:])


# --- the missions' sites ------------------------------------------------------------------------------------------
SITES = r"""
MAX_SITES, OWNER_CIV = 8, nil
df = {world_site_type = {[1] = 'Town'}, site_flag_type = {RUINED = 1, HIDDEN = 2}, global = {world = {world_data = {}}}}
local function int(v) return math.tointeger(v) or v end
local function name_of(n) return n end
local function enum_name(e, v) return e[v] or tostring(v) end
local function hostile(r) return r == 'War' end
local function resolver() return function(c) return ({[2] = 'War', [3] = 'Peace', [4] = 'NoContact'})[c] end end
site_owner = function(s) local c = s.civ_id local o = s.cur_owner_id if c < 0 then c = nil end if o < 0 then return c, c, c end return o, c or o, c end
site_landmass = function(s) return raw(s).land end
other_landmass = function(a, b) return a ~= nil and b ~= nil and a ~= b end
R = {rd = function(_, f) local ok, v = pcall(f) if ok then return v end end, note = function(l) table.insert(NOTES, l) end}
"""
SITES_RUN = r"""
function look(seed, n)
    math.randomseed(seed)
    NOTES = {}
    local r, all = math.random, {}
    for i = 1, n do
        local ruin = r(5) == 1
        all[i - 1] = P{id = i, civ_id = r(-1, 4), cur_owner_id = r(4) == 1 and -1 or r(1, 6), pos = r(50) ~= 1 and P{x = r(0, 60), y = r(0, 60)} or nil,
            flag = r(15) ~= 1 and P{RUINED = ruin, HIDDEN = r(4) == 1} or nil, resident_count = r(3) == 1 and 0 or 9, type = 1, name = 's' .. i, land = r(2)}
    end
    df.global.world.world_data.sites = P(all)
    return show(sites(R, 1, 6, seed % 9 == 0 and -5 or r(n))) .. table.concat(NOTES, ',')
end
"""
WAS_NEAREST = """local function nearest(list, n)
    table.sort(list, function(a, b) return a.dist < b.dist or (a.dist == b.dist and a.id < b.id) end)
    return {table.unpack(list, 1, math.min(n, #list))}
end
"""


@test("the sites round the fort: the same nearest, ruins and counts in 90 made-up worlds; for one that somebody holds fewer reads")
def _():
    need_lua()
    s = (LUADIR / "ai-missions.lua").read_text(encoding="utf-8")
    item = re.search(r"^local function item_of.*\n", s, re.M).group(0)
    nearer = re.search(r"^local function nearer.*\n", s, re.M).group(0)
    near = part("ai-missions.lua", "local function nearest")
    each = part("ai-missions.lua", "local function each")
    body = part("ai-missions.lua", "local function sites")
    was, n = re.subn(r"^            -- \(0\.116\) held by somebody and no ruin.*?^            end\n", "", body, flags=re.M | re.S)
    assert n == 1
    a, b = both(SITES + item + nearer + near + each + body + SITES_RUN, SITES + item + WAS_NEAREST + each + was + SITES_RUN,
                [f"look({k}, {(1, 5, 40, 1429)[k % 4]})" for k in range(90)])
    print("   reads:", b[1], "->", a[1])
    assert "n_ruined_all=" in " ".join(a[0]) and "inaccessible=another landmass" in " ".join(a[0])
    assert a[1] < 0.92 * b[1], (a[1], b[1])


# --- the free floor round a shop -----------------------------------------------------------------------------------
RING = r"""
FEEDER_NEAR = 9
local function open_at(x, y) return OPEN[y * 100 + x] == true end
local function free_inside(B, x, y, z, reserved) N.c = N.c + 1 return open_at(x, y) end
local function free_floor(x, y, z, ground) N.c = N.c + 1 return open_at(x, y) end
local function reserved_areas() return {} end
local function builder() return {tile_taken = function(x, y) return TAKEN[y * 100 + x] == true end} end
"""
RING_WAS = r"""
local function was(x1, y1, x2, y2, w, h, reach, free)
    for d = 2, reach do
        for ry = y1 - d - h + 1, y2 + d do
            for rx = x1 - d - w + 1, x2 + d do
                local gx = math.max(x1 - (rx + w - 1), rx - x2, 0)
                local gy = math.max(y1 - (ry + h - 1), ry - y2, 0)
                N.n = N.n + 1
                if math.max(gx, gy) == d then
                    local ok = true
                    for yy = ry, ry + h - 1 do for xx = rx, rx + w - 1 do if ok and not free(xx, yy) then ok = false end end end
                    if ok then return {x = rx, y = ry, z = 5, w = w, h = h} end
                end
            end
        end
    end
end
function look(seed)
    math.randomseed(seed)
    local r = math.random
    OPEN, TAKEN = {}, {}
    for i = 0, 9999 do OPEN[i] = r(100) <= ({4, 30, 55})[seed % 3 + 1] TAKEN[i] = r(12) == 1 end
    local x1, y1, w, h, reach = r(30, 60), r(30, 60), r(1, 4), r(1, 4), r(2, 20)
    local x2, y2 = x1 + r(0, 4), y1 + r(0, 4)
    N.c = 0
    local a = show(feeder_rect(x1, y1, x2, y2, 5, w, h, false, reach))
    local n1 = N.c
    N.c = 0
    local b = show(was(x1, y1, x2, y2, w, h, reach, free_floor))
    local n2 = N.c
    local c = show(inside_rect({x1 = x1, y1 = y1, x2 = x2, y2 = y2, z = 5}, w, h, reach, {}))
    local d = show(was(x1, y1, x2, y2, w, h, reach, function(x, y) return open_at(x, y) and not TAKEN[y * 100 + x] end))
    return a == b and c == d, a, c, n1, n2
end
"""


@test("room for a pile round a shop: the same place, the nearest first, in 400 made-up floors; each tile asked once")
def _():
    need_lua()
    lua = runtime(RING + part("ai-food-store.lua", "function inside_rect") + part("ai-builder-rooms.lua", "function feeder_rect") + RING_WAS)
    got = [lua.eval(f"look({s})") for s in range(400)]
    assert all(g[0] for g in got), [k for k, g in enumerate(got) if not g[0]][:5]
    assert 50 < sum(g[1] != "nil" for g in got) < 400 and 50 < sum(g[2] != "nil" for g in got) < 400
    now, was = sum(g[3] for g in got), sum(g[4] for g in got)
    print("   tiles asked:", was, "->", now)
    assert now < 0.8 * was, (now, was)


# --- the buildings of a kind --------------------------------------------------------------------------------------
@test("the buildings of a kind: in the game's order, walked once in a report; outside one nothing is kept")
def _():
    need_lua()
    src = part("ai-util.lua", "function report_memo") + part("ai-util.lua", "function buildings_of")
    lua = runtime("""df = {global = {world = {buildings = {all = {}}}}}
    for i = 1, 1400 do df.global.world.buildings.all[i] = {id = i, getType = function() N.c = N.c + 1 return i % 7 end} end
    function ids(l) local o = {} for _, b in ipairs(l) do table.insert(o, b.id) end return table.concat(o, ' ') end""", src)
    want = " ".join(str(i) for i in range(1, 1401) if i % 7 == 3)
    assert lua.eval("ids(buildings_of(3))") == want and lua.eval("ids(buildings_of(99))") == "" and lua.eval("N.c") == 2800
    lua.execute("REPORT_CTX, N.c = {}, 0")
    assert lua.eval("ids(buildings_of(3))") == want and lua.eval("ids(buildings_of(99))") == ""
    lua.execute("for k = 0, 9 do buildings_of(k) end")
    assert lua.eval("N.c") == 1400
    lua.execute("REPORT_CTX = nil; table.remove(df.global.world.buildings.all, 3)")
    assert lua.eval("ids(buildings_of(3))") == want[2:], "an action sees what stands now"


if __name__ == "__main__":
    finish()
