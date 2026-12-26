"""(0.116) The dearest watches of the seventh game: the fights' (every 10 ticks), the caverns' seal and the wells' digs
(every 50), the berserk's (25). The same answers from far fewer reads: the dead left out by their place in the list, the
conflicts known by id, the great beasts alone, a job's kind asked before its place.

    python tests/test_116c_brawls_watches.py

N116_OLD=<a copy of the code before> compares with that code itself, not with this one walking everything.
"""
from __future__ import annotations

import ast
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

LUA = ROOT / "lua"
OLD = os.environ.get("N116_OLD")


def const(fname: str, name: str) -> str:
    for node in ast.parse((ROOT / "tests" / fname).read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(name)


def fights_src(folder: Path) -> str:
    """ai-fights.lua with its part's text in it (tests/lua_modules_util.py's way, from any copy)."""
    part = (folder / "ai-fights-scan.lua").read_text(encoding="utf-8")
    return "PART_SOURCES = {['ai-fights-scan'] = [=====[\n" + part + "]=====]}\n" + (folder / "ai-fights.lua").read_text(encoding="utf-8")


# A fort of made-up people played on for some passes. READS: every field of a unit or an activity, every call to DFHack.
PLAY = r"""
local KEPT, SEED, STEPS, KSRC, CALM = ...
READS = 0
local function count(t)
    return setmetatable({}, {__index = function(_, k) READS = READS + 1 return t[k] end,
        __newindex = function(_, k, v) t[k] = v end})
end
for name, f in pairs(E.dfhack.units) do E.dfhack.units[name] = function(...) READS = READS + 1 return f(...) end end
E.df.soldier_mood_type.Enraged, E.df.soldier_mood_type.Tantrum = 1, 2
E.df.activity_entry_type[51] = 'TrainingSession'
E.df.global.unit_next_id = 1
E.df.activity_entry.find = function(id)
    READS = READS + 1
    local n = READS
    for _, a in pairs(W.acts) do if a.id == id then READS = n return a end end
    READS = n
end
local plain_conflict, plain_activity = W.conflict, W.activity
local function wrap() W.acts[#W.acts] = count(W.acts[#W.acts]) local l = {} for i, a in ipairs(W.acts) do l[i] = a end W.all = W.vec(l) end
if KEPT then
    local K = setmetatable({}, {__index = E})
    K.dfhack = setmetatable({onStateChange = {}}, {__index = E.dfhack})
    assert(load(KSRC, 'ai-units-kept', 't', K))()
    K.IS_LIST = function(v) return true end
    E.IS_DF_LIST = K.IS_LIST
    local real = E.reqscript
    E.reqscript = function(n) if n == 'ai-units-kept' then return K end return real(n) end
end
math.randomseed(SEED)
local R = math.random
local next_id, next_act = 1, 1
local raws = {}
local function add(dead)
    local id = next_id
    next_id = next_id + 1
    E.df.global.unit_next_id = next_id
    local animal = R(6) == 1
    local t = {id = id, dead = dead, citizen = not dead and not animal and R(8) > 1, animal = animal, civ_id = R(10) == 1 and 9 or 7,
        visitor = R(12) == 1, undead = R(40) == 1, actions = W.vec({}), activities = W.vec({}),
        body = {blood_count = 100, blood_max = 100}, military = {squad_id = -1}, tantrum = R(30) == 1, countdown = 500}
    if R(25) == 1 then t.counters = nil t.bad = true end
    W.unit(t)
    if t.bad then t.counters = nil end                       -- one that can't be read
    raws[id] = t
    W.units[id] = count(t)
end
local function strike(a, b, grip)
    raws[a].actions = W.vec({{type = 9}, {type = 1, data = {attack = {target_unit_id = b, attack_body_part_id = 3, timer1 = 1, timer2 = 1,
        wrestle_info = {grapple_attack = grip or -1}}}}})
end
if CALM then                                                -- the seventh game's fort on a quiet day: 560 on the list, 384 dead, six pairs at their drill
    for i = 1, 560 do
        add(i % 35 >= 11)
        raws[i].counters = {soldier_mood = -1, soldier_mood_countdown = 0, suffocation = 0}
        raws[i].actions = W.vec(i % 2 == 0 and {{type = 9}} or {})
    end
    for i = 1, 150 do plain_activity(i, 99, {i, i + 1}) wrap() end
    local fit = {}
    for i = 1, 560 do if raws[i].citizen and #fit < 12 then fit[#fit + 1] = i end end
    for i = 1, 12, 2 do
        strike(fit[i], fit[i + 1])
        plain_activity(150 + i, 20, {fit[i], fit[i + 1]}) wrap()
        raws[fit[i]].activities = W.vec({150 + i})
    end
    local said = {}
    for step = 1, STEPS do
        E.df.global.cur_year, E.df.global.cur_year_tick = 0, 5000 + step * 10
        if step == 11 then READS = 0 end                     -- (the pairs counted, the lists walked)
        said[#said + 1] = E.encode({E.pass(5000 + step * 10), E.state().counts})
    end
    return table.concat(said, '\n'), READS, STEPS - 10
end
for i = 1, 150 do add(i % 3 ~= 0) end
local function some() local id repeat id = R(1, next_id - 1) until W.units[id] return id end
local function alive() local id repeat id = some() until not raws[id].dead return id end
local out = {}
for step = 1, STEPS do
    local now = 5000 + step * 10
    E.df.global.cur_year, E.df.global.cur_year_tick = 0, now
    if R(9) == 1 then add(false) end
    if R(12) == 1 then raws[alive()].dead = true end
    if R(20) == 1 then W.units[some()] = nil end             -- off the map
    if R(15) == 1 then raws[alive()].counters = {soldier_mood = R(0, 3), soldier_mood_countdown = 300, suffocation = 0} end
    if R(3) == 1 then strike(alive(), alive(), R(5) == 1 and 1 or -1) end
    if R(4) == 1 then raws[alive()].actions = W.vec({{type = 9}}) end
    if R(4) == 1 then                                        -- two at their drill, both ways or one
        local a, b = alive(), alive()
        if a ~= b then
            strike(a, b)
            if R(2) == 1 then strike(b, a) end
            if R(3) > 1 then
                plain_activity(next_act, 20, R(2) == 1 and {a, b} or {}) wrap()
                raws[a].activities = W.vec({next_act}) next_act = next_act + 1
            end
        end
    end
    if R(4) == 1 then plain_activity(next_act, 99, {alive()}) wrap() next_act = next_act + 1 end
    if R(6) == 1 then
        local a, b = alive(), alive()
        if a ~= b then
            local lv = R(0, 6)
            plain_conflict(next_act, {{units = {a}, level = lv}, {units = {b}, level = lv}}) wrap()
            next_act = next_act + 1
            if R(2) == 1 then strike(a, b, 1) end
        end
    end
    if R(5) == 1 and #W.acts > 0 then table.remove(W.acts, R(#W.acts)) local l = {} for i, a in ipairs(W.acts) do l[i] = a end W.all = W.vec(l) end
    if R(25) == 1 then raws[alive()].counters = {soldier_mood = -1, soldier_mood_countdown = 0, suffocation = 5} end
    local d = E.pass(now)
    local S = E.state()
    table.insert(out, E.encode({d, S.counts, S.log, S.spars_recent, W.removed, S.error or 'none'}))
end
return table.concat(out, '\n'), READS, E.encode(E.state().counts)
"""


def play(folder: Path, kept: bool, seed: int, steps: int = 60, calm: bool = False):
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    # (the fake game hands E and W to the case; ours is a function of its own, called after)
    lua.execute(const("test_item1_fights.py", "FAKE"), fights_src(folder), "_G.E, _G.W = E, W")
    lua.execute("E.df.activity_entry = {}")
    return lua.execute(PLAY, kept, seed, steps, (LUA / "ai-units-kept.lua").read_text(encoding="utf-8"), calm)


@test("the fights' watch: 24 made-up forts, 60 passes each: every count, log line, dwarf taken out and spar the same")
def _():
    need_lua()
    few = many = 0
    seen = {}
    for seed in range(24):
        a, na, counts = play(LUA, True, seed)
        b, nb, _c = play(Path(OLD) / "lua" if OLD else LUA, False, seed)
        for i, (x, y) in enumerate(zip(a.split("\n"), b.split("\n"))):
            assert x == y, (seed, i, x[:1500], y[:1500])
        few, many = few + na, many + nb
        for k, v in json.loads(counts).items():
            seen[k] = seen.get(k, 0) + v
    print("   reads and calls:", many, "->", few, seen)
    for k in ("seen", "capped", "separated", "tantrums_ended", "attacks", "spars", "chokes"):
        assert seen[k] > 0, (k, seen)
    assert few < many, (few, many)


@test("the fights' watch on a quiet day, six pairs at their drill: the same, and the reads of one pass")
def _():
    need_lua()
    a, na, n = play(LUA, True, 1, 50, True)
    b, nb, _n = play(Path(OLD) / "lua" if OLD else LUA, False, 1, 50, True)
    assert a == b
    print("   reads and calls a pass:", nb // n, "->", na // n)
    assert na < (0.5 if OLD else 0.6) * nb, (na, nb)      # (this code walking everything has the other savings already)


KEPT_BASE = r"""
READS = 0
local function count(t) return setmetatable({}, {__index = function(_, k) READS = READS + 1 return t[k] end,
    __len = function() local n = 0 while t[n] ~= nil do n = n + 1 end return n end}) end
SC_MAP_UNLOADED = 1
T = 0
df = {global = {cur_year = 0, cur_year_tick = 0, unit_next_id = 100, world = {units = {}}}}
dfhack = {units = {isDead = function(u) return u.dead == true end, isGreatDanger = function(u) if u.bad then error('x') end return u.great == true end}, onStateChange = {}}
raw = {}
function put() local l = {} for i, u in ipairs(raw) do l[i - 1] = u end df.global.world.units.active = count(l) end
function at(t) df.global.cur_year_tick = t end
function ids(places) if not places then return 'nil' end local o = {} for _, u in each(places) do o[#o + 1] = u.id end return table.concat(o, ' ') end
"""


@test("the kept places: whoever comes, goes or is made is seen at once, one raised within 100 ticks; a great one unread is looked at; no list of DF's: nil")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(KEPT_BASE)
    lua.execute((LUA / "ai-units-kept.lua").read_text(encoding="utf-8"))
    lua.execute("for i = 1, 9 do raw[i] = {id = i, dead = i % 3 == 0, great = i == 3 or i == 5} end put()")
    assert lua.eval("living()") is None                     # (a table: walked whole by the caller)
    lua.execute("IS_LIST = function() return true end G = {'isGreatDanger'}")
    assert lua.eval("ids(living())") == "1 2 4 5 7 8" and lua.eval("ids(great(G))") == "3 5"
    lua.execute("raw[10] = {id = 10, great = true} put()")                                    # one comes
    assert lua.eval("ids(living())") == "1 2 4 5 7 8 10" and lua.eval("ids(great(G))") == "3 5 10"
    lua.execute("table.remove(raw, 1) put()")                                                 # one goes: all places move
    assert lua.eval("ids(living())") == "2 4 5 7 8 10" and lua.eval("ids(great(G))") == "3 5 10"
    lua.execute("table.remove(raw, 1) raw[#raw + 1] = {id = 11, great = true} put()")         # one goes, one comes: the same length
    assert lua.eval("ids(living())") == "4 5 7 8 10 11" and lua.eval("ids(great(G))") == "3 5 10 11"
    lua.execute("at(50) raw[1].dead = false")                                                 # 3 raised
    lua.execute("n0 = READS X = living()")
    assert lua.eval("READS - n0") <= 3, "the list is not walked at each look"
    lua.execute("at(100)")
    assert lua.eval("ids(living())") == "3 4 5 7 8 10 11"
    lua.execute("raw[2].bad = true at(1300)")
    assert lua.eval("ids(great(G))") == "3 4 5 10 11"
    lua.execute("raw[2].bad = false at(1400)")
    assert lua.eval("ids(great(G))") == "3 5 10 11"
    lua.execute("at(20)")                                                                     # an older save
    assert lua.eval("ids(living())") == "3 4 5 7 8 10 11"
    lua.execute("df.global.unit_next_id = nil df.global.cur_year = nil")
    assert lua.eval("living()") is None


@test("the caverns' seal: the same danger on 200 lists of 500, two in three dead; reads down by nine in ten")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src115 = (ROOT / "tests" / "test_115_costs_watches.py").read_text(encoding="utf-8")
    units = re.search(r'^UNITS = r"""(.*?)"""', src115, re.M | re.S).group(1)
    seal = units + re.search(r'^SEAL = UNITS \+ r"""(.*?)"""', src115, re.M | re.S).group(1)
    body = re.search(r"^function seal_watch_danger\(.*?^end$", (LUA / "ai-threats-seal.lua").read_text(encoding="utf-8"), re.M | re.S).group(0)
    more = r"""
    LURES = 0
    local held = lure_held
    function lure_held() LURES = LURES + 1 return held() end
    function big(seed, great)
        math.randomseed(seed)
        local l, r = {}, math.random
        for i = 1, 500 do
            l[i - 1] = counted({id = i, active = r() < 0.9, dead = r() < 0.67, citizen = r() < 0.2, great = r() < great,
                flags1 = {caged = r() < 0.1, chained = false}, pos = counted({x = r(1, 90), y = 5, z = r(1, 100)}),
                enemy = {caste_flags = {FLIER = r() < 0.2}}}, r() < 0.02 and 'pos' or nil)
        end
        df.global.world.units.active = setmetatable(l, {__len = function() return 500 end})
        df.global.cur_year, df.global.cur_year_tick, df.global.unit_next_id = 0, seed, 501
    end
    ipairs = function(t) if t[0] == nil then return next_, t, 0 end local i = -1 return function() i = i + 1 if t[i] ~= nil then return i, t[i] end end end
    function next_(t, i) i = i + 1 if t[i] ~= nil then return i, t[i] end end
    """
    few = many = 0
    got = set()
    lua = {}
    for kept in (True, False):
        L = lua[kept] = LuaRuntime(unpack_returned_tuples=True)
        L.execute(seal + body + more)
        L.execute("K = setmetatable({}, {__index = _G}) assert(load(..., 'kept', 't', K))() K.IS_LIST = function() return true end",
                  (LUA / "ai-units-kept.lua").read_text(encoding="utf-8"))
        if kept:
            L.execute("function reqscript(n) if n == 'ai-units-kept' then return K end error(n) end")
    for seed in range(200):
        said = []
        for kept, L in lua.items():
            g = L.globals()
            g.big(seed, (0.0, 0.004, 0.02, 0.2)[seed % 4])
            L.execute("K.clear()")
            args = (L.table(4, 9) if seed % 3 else L.table(), *((10, 30) if seed % 5 else (None, None)))
            first = g.look(*args)
            again = g.look(*args)                               # (the look of 50 ticks later: the list as it was)
            assert first == again
            said.append(first)
            if kept:
                few += g.READS
            else:
                many += g.READS
        assert said[0] == said[1], (seed, said)
        got.add(said[0].split(" ")[0])
    print("   reads:", many, "->", few, len(got), "different answers")
    assert len(got) > 20 and "none" in got and few < 0.1 * many, (few, many)


@test("a shaft's digs among 650 jobs: the same rows, the place asked of the digs alone")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    was = r"""
    function old_jobs(cols)
        local out = {}
        pcall(function()
            local link = df.global.world.jobs.list.next
            while link do
                local j = link.item
                if j and cols[j.pos.x .. ',' .. j.pos.y] then
                    local okt, name = pcall(function() return df.job_type[j.job_type] end)
                    if okt and (name == 'DigChannel' or name == 'Dig' or name == 'CarveRamp') then
                        table.insert(out, {id = j.id, x = j.pos.x, y = j.pos.y, z = j.pos.z, suspended = j.flags.suspend == true, job = j})
                    end
                end
                link = link.next
            end
        end)
        return out
    end"""
    new = re.search(r"^function column_jobs\(.*?^end$", (LUA / "ai-well-safety.lua").read_text(encoding="utf-8"), re.M | re.S).group(0)
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(was + "\n" + new + r"""
    READS = 0
    local function count(t) return setmetatable({}, {__index = function(_, k) READS = READS + 1 return t[k] end}) end
    df = {job_type = {[3] = 'Dig', [4] = 'DigChannel', [5] = 'CarveRamp', [6] = 'GatherPlants', Dig = 3, DigChannel = 4, CarveRamp = 5, GatherPlants = 6}, global = {world = {jobs = {list = {}}}}}
    math.randomseed(4)
    local head
    for i = 1, 650 do
        head = count({next = head, item = i % 50 ~= 0 and count({id = i, job_type = i % 30 == 0 and math.random(3, 5) or 6, pos = count({x = math.random(1, 4), y = 1, z = i}), flags = {suspend = i % 60 == 0}}) or nil})
    end
    df.global.world.jobs.list.next = head
    function run(f) READS = 0 local o = {} for _, r in ipairs(f({['1,1'] = true, ['2,1'] = true})) do o[#o + 1] = r.id .. ':' .. r.x .. r.y .. r.z .. tostring(r.suspended) end return table.concat(o, ' '), READS end
    """)
    a, na = lua.eval("run(column_jobs)")
    b, nb = lua.eval("run(old_jobs)")
    print("   reads:", nb, "->", na)
    assert a == b and len(a.split()) > 3 and na < 0.6 * nb, (a, b, na, nb)
    lua.execute("df.job_type.Dig, df.job_type.DigChannel, df.job_type.CarveRamp = nil, nil, nil")
    assert lua.eval("run(column_jobs)")[0] == b                 # (the names unread: every job, as before)


@test("the seal's walls: between two looks its record is not copied; where the people stand is read once a look, twice only with a live beast of the plan's")
def _():
    src = (LUA / "ai-feat-seal.lua").read_text(encoding="utf-8")
    beat = src[src.index("function beat()"):src.index("function opened()")]
    assert beat.index("LOOK_EVERY then return") < beat.index("if off() then return")
    leaks = src[src.index("local function leaks("):src.index("local function seal_of(")]
    assert leaks.index("GAME.unit(id)") < leaks.index("ground()")


if __name__ == "__main__":
    finish()
