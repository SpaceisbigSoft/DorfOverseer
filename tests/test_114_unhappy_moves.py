"""(0.114 unhappy) Who rose or fell within a week and what he felt: the bridge's reading, the journal, the ranking.

    python tests/test_114_unhappy_moves.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import planner  # noqa: E402,F401
import planner_minds_moves as MM  # noqa: E402
from features import f_health  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

CFG = dict(PLANNER_CONFIG)

LUA = r"""
    local now = 1200 * 1000 + 5
    local U = {abs_tick = function(y, t) if y then return y * 403200 + t end return now end}
    local env = setmetatable({}, {__index = _G})
    env.reqscript = function(n)
        if n == 'ai-util' then return U end
        if n == 'ai-military' then return {nursing_mothers = function() return {[3] = true} end} end
        if n == 'ai-welfare' then return {ARRIVALS = {[55] = 254}} end
        error(n)
    end
    env.df = {emotion_type = {[1] = 'HORROR', [2] = 'JOY', attrs = {[1] = {divider = 8}, [2] = {divider = -4}}},
              unit_thought_type = {[7] = 'Attacked', [8] = 'Talked', [9] = 'Argument'}}
    env.dfhack = {df2utf = function(s) return s end, units = {
        getReadableName = function(u) return u.name end, getStressCategory = function(u) return u.cat end,
        isAdult = function(u) return not u.kid end, getNoblePositions = function(u) return u.post and {{}} or nil end}}
    local function em(t, th, st, day, back, rel) return {type = t, thought = th, strength = st, relative_strength = rel, year = 0, year_tick = day * 1200, flags = {remembered_longterm = back}} end
    local all = {}
    local function dwarf(id, cat, stress, more)
        local u = {id = id, name = 'd' .. id, cat = cat, military = {squad_id = -1}, status = {current_soul = {personality = {stress = stress, emotions = {}}}}}
        for k, v in pairs(more or {}) do u[k] = v end
        table.insert(all, u)
        return u, u.status.current_soul.personality
    end
    local a, pa = dwarf(1, 3, 9000, {military = {squad_id = 4}, hist_figure_id = 55})
    local b, pb = dwarf(2, 2, 12000, {kid = true})
    local c, pc = dwarf(3, 1, 30000)
    local d = dwarf(4, 5, 0, {post = true})
    dwarf(5, 5, 0)
    local reads = 0
    U.citizens = function() reads = reads + 1 return all end
    assert(load(SRC, 'moves', 't', env))()
    local first = env.report()
    now = now + 3 * 1200
    local mid = env.report()
    now = now + 4 * 1200
    pa.stress, a.cat = 11000, 2
    pa.emotions = {em(1, 7, 100, 1003), em(1, 7, 50, 1004), em(1, 9, 400, 900), em(2, 8, 40, 1005)}
    pa.memories = {shortterm = {[0] = em(1, 9, 80, 1)}, longterm = {[7] = em(1, 7, 100, 1)}, core_memories = {{memory = em(1, 7, 20, 1)}}}
    pa.debug = {total_distress_gain = 700, flags = {on = false}}
    pb.stress = 15000
    pb.emotions = {em(1, 7, 0, 1002, true, 60), em(1, 7, 0, 1006, true, 10)}
    pc.stress, c.cat = 24000, 2
    pc.emotions = {em(2, 8, 100, 1006)}
    d.status.current_soul.personality.stress = 100
    local r = env.report()
    local same = env.report() == r
    now = now + 1200
    local kept = env.report() == r
    now = 1200 * 500
    local back = env.report().waiting
    local x, y, z = r.up[1], r.up[2], r.down[1]
    return {first = first.waiting, mid = mid.waiting, same = same, kept = kept, reads = reads, back = back, up = #r.up, down = #r.down, days = r.days,
            x = x.id, xw = x.who, xf = x.from, xt = x.to, xn = #x.bad, xb = x.bad[1].t .. x.bad[1].k .. x.bad[1].n .. ',' .. x.bad[1].v .. ',' .. x.bad[1].ago, xg = x.good[1].v,
            xc = table.concat(x.carries, ','), xd = x.df.distress_gain, arrived = x.arrived,
            y = y.id, yw = y.who, yb = y.bad[1].from .. y.bad[1].n .. ',' .. y.bad[1].v .. ',' .. y.bad[1].r .. ',' .. y.bad[1].ago, yd = y.df == nil,
            z = z.id, zw = z.who, zm = z.moved, low = r.groups.soldier.low, rose = r.groups.child.rose, still = r.groups.office.rose, workers = r.groups.worker.n}
"""


def lua_run(name, script):
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals().SRC = (ROOT / "lua" / name).read_text(encoding="utf-8")
    return dict(lua.execute(script))


@test("lua: a week between two looks; who fell a class first; a thought from memory with strength 0 is named, with what else DF keeps of it")
def _():
    r = lua_run("ai-minds-moves.lua", LUA)
    want = {"first": 7, "mid": 4, "same": True, "kept": True, "reads": 3, "back": 7, "up": 2, "down": 1, "days": 7,
            "x": 1, "xw": "soldier", "xf": 3, "xt": 2, "xn": 1, "xb": "AttackedHORROR2,19,3", "xg": 10, "xc": "Attacked 15,Argument 10", "xd": 700, "arrived": 254,
            "y": 2, "yw": "child", "yb": "long2,0,60,1", "yd": True, "z": 3, "zw": "mother", "zm": -6000, "low": 1, "rose": 1, "still": 0, "workers": 1}
    assert r == want, {k: (r.get(k), v) for k, v in want.items() if r.get(k) != v}


@test("lua minds_why: bad thoughts from memory are counted by name even at strength 0")
def _():
    r = lua_run("ai-minds-why.lua", r"""
    local U = {abs_tick = function(y, t) if y then return y * 403200 + t end return 403200 * 250 end}
    local env = setmetatable({}, {__index = _G})
    env.reqscript = function() return U end
    env.df = {emotion_type = {attrs = {[1] = {divider = 8}, [2] = {divider = -8}}}, unit_thought_type = {[7] = 'Attacked', [8] = 'Talked'}}
    env.dfhack = {df2utf = function(s) return s end, units = {getReadableName = function(u) return 'x' end, getStressCategory = function(u) return 0 end}}
    local function em(t, th) return {type = t, thought = th, strength = 0, year = 249, year_tick = 390000, flags = {remembered_shortterm = true}} end
    U.citizens = function() return {{id = 1, status = {current_soul = {personality = {longterm_stress = 5, emotions = {em(1, 7), em(1, 7), em(2, 8)}}}}}} end
    assert(load(SRC, 'why', 't', env))()
    local r = env.report().list[1]
    return {again = table.concat(r.relived, ','), n = r.remembered, year = #r.year}
    """)
    assert r == {"again": "Attacked 2", "n": 3, "year": 0}, r


def mem():
    m = Memory()
    m.ext = {"health": {}, "homes": {}}
    return m


def week(day, up=(), down=(), **more):
    return dict({"date": {"year": 257, "tick": 5000}, "civ_alert": True, "dwarves": {"total": 98}, "minds": {"list": [{"id": 1}]},
                 "minds_moves": {"day": day, "days": 7, "groups": {"soldier": {"n": 40, "low": 3, "rose": 2, "fell": 1, "sum": 900}}, "up": list(up), "down": list(down)}}, **more)


def rise(uid, who, moved, *bad):
    return {"id": uid, "name": f"d{uid}", "who": who, "from": 3, "to": 2, "was": 9000, "stress": 9000 + moved, "moved": moved, "bad": list(bad), "good": []}


def feel(t, v, n=1, back=None):
    return {"t": t, "k": "HORROR", "v": v, "n": n, "s": v, "r": 0, "sev": 0, "ago": 1, **({"from": back} if back else {})}


@test("each week is told once: a line for each mover with his cause, what is done for him and what was on; then the groups")
def _():
    m, s = mem(), week(100, [rise(1, "worker", 4000, feel("NeedsUnfulfilled", 0, 9), feel("Attacked", 0, 3, "long")), rise(2, "child", 900)],
                       [dict(rise(3, "worker", -5000), good=[feel("Talked", 12)])])
    lines = MM.note(s, m, CFG)
    assert [(x["way"], x.get("cause")) for x in lines] == [("up", "again: Attacked"), ("up", "nothing he felt"), ("down", "Talked"), ("all", None)], lines
    assert lines[0]["done"] == ["lighter days"] and lines[0]["around"] == ["alarm"] and "done" not in lines[1], lines
    assert MM.note(s, m, CFG) == [] and len(MM.note(dict(s, minds_moves=dict(s["minds_moves"], day=107)), m, CFG)) == 4


@test("the ranking: by dwarves, then stress; the same dwarf counts once; said from ten rises on")
def _():
    m = mem()
    for w in range(5):
        MM.note(week(100 + 7 * w, [rise(1, "worker", 9000, feel("Miasma", 13)), rise(2 + w, "soldier", 1000, feel("Attacked", 50))]), m, CFG)
        assert bool(MM.words(m, CFG)) == (w == 4), w
    assert [(r[0], r[1], r[2], r[3]) for r in MM.ranking(m)] == [("Attacked", 5, 5, 5000), ("Miasma", 1, 5, 45000)], MM.ranking(m)
    assert MM.words(m, CFG) == "what made dwarves unhappier: Attacked (5 dwarves, +5000, most a soldier), Miasma (1 dwarves, +45000, most a worker)", MM.words(m, CFG)


@test("off, unread, still waiting or broken: nothing is written, nothing breaks")
def _():
    m = mem()
    assert MM.note(week(100, [rise(1, "worker", 900)]), m, dict(CFG, health_moves_on=False)) == [] and "moves" not in m.ext["health"]
    for sec in (None, {"error": "x"}, {"waiting": 4}, {"day": "x"}, []):
        assert MM.note(dict(week(1), minds_moves=sec), m, CFG) == []
    assert MM.note(dict(week(100, [rise(1, "worker", 900)]), _errors={"minds_moves": "x"}), m, CFG) == []
    MM.note(week(100, [None, {"id": "x"}, {"id": 4}]), m, CFG)


@test("through the health feature: the lines reach the journal beside the others")
def _():
    m = mem()
    f_health.note_cycle(week(100, [rise(1, "worker", 900, feel("Miasma", 13))]), m, CFG)
    assert [x["cause"] for x in f_health.journal({}, m) if x["kind"] == "mind_move" and x["way"] == "up"] == ["Miasma"]
    assert CFG["health_moves_on"] is True and "minds_moves" in f_health.FEATURE["sections"]


@test("the measure: how many of the week's risers have no cause read")
def _():
    from effects import people_unhappy as E
    read = next(m["read"] for m in E.MEASURES if "no cause" in m["name"])
    assert read(week(1, [rise(1, "worker", 900, feel("Miasma", 13)), rise(2, "child", 900)])) == 50.0
    assert read({}) is None and read({"minds_moves": {"waiting": 3}}) is None


if __name__ == "__main__":
    finish()
