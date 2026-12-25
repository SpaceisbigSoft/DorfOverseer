"""(0.112 people) The care for the unhappy judged man by man, by the stress itself. Numbers of forts A and B, 252-257.

    python tests/test_112_people_effect.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import planner_comfort as PC  # noqa: E402
import planner_minds as PM  # noqa: E402
import planner_people_effect as PE  # noqa: E402
import planner_stress_years as SY  # noqa: E402
from effects import people_unhappy as EF  # noqa: E402
from features import f_health as FH  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402

CFG = dict(PLANNER_CONFIG)
DAY = 1200


def off(*names):
    return dict(CFG, **{n: False for n in names})


def mem():
    m = Memory()
    m.ext = {"health": {}, "homes": {}}
    return m


def label(v):
    return "miserable" if v >= 50000 else "very_unhappy" if v >= 25000 else "unhappy"


def man(i, stress, lt=1000, **more):
    return dict({"id": i, "name": f"Man {i}, Planter", "stress": label(stress), "stress_now": stress, "longterm": lt}, **more)


def at(day, rows=(), quiet=(), miserable=0, **more):
    s = {"date": {"year": 250 + day // 336, "tick": day % 336 * DAY}, "civ_alert": False, "others_on_map": {"threats_that_can_reach_dwarves": 0},
         "dwarves": {"total": 98, "in_squads": 40, "stress": {"miserable": miserable}}, "military": {"soldiers": 40},
         "needs": {"stressed": list(rows)}, "minds": {"list": list(quiet)}}
    s.update(more)
    return s


def run(m, days, stress_at, cfg=CFG, i=1, **more):
    """A day at a time: his stress by stress_at(day). The last report."""
    s = None
    for d in days:
        s = at(d, [man(i, stress_at(d), **more)])
        PE.note(s, m, cfg, abs_tick(s))
        PE.names(s, m)
    return s


def turned(m, day, cfg=CFG, stress=60000):
    row = {"id": 1, "name": "Alath", "days": 795, "cat": 1, "lt": 45116, "lt0": 5485}
    s = at(day, [man(1, stress)], [row])
    p = []
    SY.turn(s, m, cfg, abs_tick(s), p)
    return [x.action for x in p]


@test("B's Alath, 100,000 to 73,000 in nine months of lighter days: they go on, though the long-term stress rose (0.111 ended them)")
def _():
    m = mem()
    run(m, range(0, 260, 7), lambda d: 100000 - 107 * d)
    assert turned(m, 259) == []
    old = off("health_people_on")
    assert turned(m, 259, old) == [{"type": "mind_quiet", "unit_id": 1, "release": True}], "the fault of 0.111"


@test("one whose stress stood still for half a year on lighter days loses the place; one not known so long keeps it")
def _():
    m = mem()
    run(m, range(0, 200, 7), lambda d: 98000 + d)
    assert turned(m, 199) == [{"type": "mind_quiet", "unit_id": 1, "release": True}]
    m = mem()
    run(m, range(100, 200, 7), lambda d: 98000)
    assert turned(m, 199) == []
    s = at(5, [man(1, 98000)])
    PE.note(s, m, CFG, abs_tick(s))
    assert m.ext["health"]["people"]["marks"] == {"1": [[abs_tick(s), 98000]]}, "an older save loaded: counted anew"


@test("C's Uzol, 18,000 in a squad for four years: home after half a year, one a month; captains and the mending stay")
def _():
    def asks(m, s, cfg=CFG):
        p = []
        PC.danger_release(s, m, cfg, p)
        return p
    m = mem()
    s = run(m, range(0, 175, 7), lambda d: 18000, squad=True)
    p = asks(m, s)
    assert [(x.rule, x.action) for x in p] == [("stress_danger", {"type": "stress_release", "unit_id": 1, "stuck": 168})], p
    assert "168 days" in p[0].reason
    assert asks(m, s, off("health_people_soldier_on")) == [] and asks(m, s, off("health_people_on")) == []
    assert asks(m, dict(s, civ_alert=True)) == []
    PE.record(p[0].action, {"ok": True, "name": "Uzol"}, m, abs_tick(s))
    assert asks(m, s) == [], "the next in a month"
    m = mem()
    assert asks(m, run(m, range(0, 175, 7), lambda d: 18000, squad=True, leader=True)) == []
    m = mem()
    assert asks(m, run(m, range(0, 175, 7), lambda d: 19900 - 50 * d, squad=True)) == []
    m = mem()                              # A's Etur: 36,000, long-term stress still under nought: it waited for 10,000
    s = run(m, range(0, 90, 7), lambda d: 36700, squad=True, lt=-1479)
    assert [x.action["stuck"] for x in asks(m, s)] == [84]


@test("game 2: Alath, on lighter days and 23,000 stressed, is not drafted by the fill; a content one may be; off: as before")
def _():
    from planner_core_fort import recently_home
    row = {"id": 18804, "name": "Alath", "days": 800, "cat": 2, "lt": 45437, "lt0": 5485}
    s = at(3, [man(18804, 23400), man(7, 15000), man(8, 15000, squad=True)], [row])
    m = mem()
    PE.note(s, m, CFG, abs_tick(s))
    assert recently_home(s, m) == [7, 18804]
    PE.note(s, m, off("health_people_on"), abs_tick(s))
    assert recently_home(s, m) == [] and recently_home(s, Memory()) == [] and recently_home(s, None) == []
    PE.note(s, m, off("health_people_soldier_on"), abs_tick(s))
    assert recently_home(s, m) == []


@test("B, 256: eight miserable and four places: each has one; a tenth of the fort, eight at most; off: four")
def _():
    rows = [man(i, 60000) for i in range(1, 9)]
    held = [{"id": i, "name": "x", "days": 5, "cat": 0, "lt": 1, "lt0": 0} for i in (1, 2, 3, 4)]
    s = at(10, rows, held, miserable=8)

    def quiet(cfg):
        p = []
        PM.quiet(s, mem(), cfg, 98, p)
        return [x.action for x in p]
    assert quiet(off("health_people_places_on")) == []
    got = quiet(CFG)
    assert got and got[0]["unit_id"] == 5 and got[0]["max"] == 8, got
    assert PE.places(at(1, miserable=20), CFG, 4) == 8 and PE.places(at(1, miserable=1), CFG, 4) == 4
    assert PE.places({"dwarves": {}}, CFG, 1) == 1


@test("the recreation burrow no longer takes the plain unhappy: the word goes, and the ask when nobody else is meant")
def _():
    def ask(s, cfg=CFG, **more):
        p, notes = [Proposal("recreation", {"type": "recreation", "max": 19, "days": 28, "unhappy": True, **more}, "24% unhappy", 4)], []
        PE.plain(s, cfg, p, notes)
        return [x.action for x in p], notes
    assert ask(at(1, miserable=2))[0] == [{"type": "recreation", "max": 19, "days": 28}]
    assert ask(at(1), friends=4)[0][0].get("friends") == 4
    got, notes = ask(at(1))
    assert got == [] and "left out" in notes[0]
    assert ask(at(1), off("health_people_plain_on"))[0][0]["unhappy"] is True
    assert ask(at(1, society={"recreation": {"members": 3}}))[0], "those inside are looked after"


@test("each cure is judged on its man after 28 days, in the journal, beside those left alone")
def _():
    m = mem()
    FH.note_cycle(at(0, [man(1, 60000), man(2, 30000), man(3, 18000, squad=True)]), m, CFG)
    now = abs_tick(at(0))
    FH.record({"type": "mind_quiet", "unit_id": 1, "max": 4}, {"ok": True}, m, now)
    FH.record({"type": "recreation", "max": 8}, {"ok": True, "added": ["Man 2, Planter", "Man 3, Planter (soldier off duty)"]}, m, now)
    kinds = {k: e["kind"] for k, e in m.ext["health"]["people"]["open"].items()}
    assert kinds == {"1": "quiet", "2": "burrow", "3": "squad"}, kinds
    FH.note_cycle(at(28, [man(1, 57000), man(3, 18100, squad=True)]), m, CFG)
    rows = [r for r in FH.journal({}, m) if r["what"].startswith("person")]
    assert [(r["what"], r["verdict"], r["after"]) for r in rows] == [("person: lighter days", "helped", 57000),
                                                                    ("person: the recreation burrow", "better", None)], rows
    assert m.ext["health"]["people"]["tally"] == {"quiet": {"helped": 1}, "burrow": {"better": 1}, "squad": {"none": 1}}
    m.ext["health"]["people"]["tally"]["quiet"] = {"helped": 4, "none": 2}
    assert PE.words(m).endswith("lighter days 4 of 6")


@test("a full list says nothing of one no longer on it; an unread report, odd memory and the switch off change nothing")
def _():
    m = mem()
    full = [man(i, 60000 - i) for i in range(1, 9)]
    s = at(0, full)
    PE.note(s, m, CFG, abs_tick(s))
    s = at(30, [man(i, 60000) for i in range(2, 10)])
    PE.note(s, m, CFG, abs_tick(s))
    assert "1" in m.ext["health"]["people"]["marks"] and sum(m.ext["health"]["people"]["tally"]["alone"].values()) == 7
    before = str(m.ext)
    for bad in (dict(s, _errors={"needs": "x"}), dict(s, needs={}), {"date": s["date"]}):
        assert PE.note(bad, m, CFG, abs_tick(s)) == [] and str(m.ext) == before
    m.ext["health"]["people"] = {"marks": {"1": "x", "2": [[1]], "3": None}, "open": {"4": 5, "5": {"kind": "z"}}, "tally": {"alone": {}}}
    PE.note(s, m, CFG, abs_tick(s))
    m2 = mem()
    assert PE.note(s, m2, off("health_people_on"), abs_tick(s)) == [] and PE.still(m2, 1, 84, 0) is None


@test("the effects file: out of the squad, the unhappy share, the worst need")
def _():
    a = {"type": "stress_release", "unit_id": 3, "stuck": 168}
    assert EF._home({}, at(1, [man(3, 18000)]), a, {}) is True and EF._home({}, at(1, [man(3, 18000, squad=True)]), a, {}) is False
    assert EF._home({}, {}, a, {}) is None and EF._home({}, at(1), {"unit_id": 3}, {}) is None
    r = {"dwarves": {"total": 100, "stress": {"miserable": 2, "very_unhappy": 3, "unhappy": 9}}, "needs": {"needs": {"A": {"badly": 7}, "B": {"badly": 54}}}}
    assert (EF._unhappy(r), EF._miserable(r), EF._worst_need(r)) == (14.0, 2, 54.0) and EF._unhappy({}) is None and EF._worst_need({}) is None


LUA_HOMES = r"""
    local site, now = {}, 100 * 1200
    local U = {abs_tick = function() return now end, site_get = function(k, d) return site[k] or d end, site_put = function(k, v) site[k] = v end,
               name_of_raw = function(u) return u.name end}
    local function dwarf(id, cat, sq, pos)
      return {id = id, name = 'd' .. id, cat = cat, mood = -1, military = {squad_id = sq or -1, squad_position = pos or 3}, flags4 = {only_do_assigned_jobs = false},
              status = {labors = {[1] = true, [2] = true}, current_soul = {personality = {longterm_stress = 5, stress = 18000}}}}
    end
    local units = {[1] = dwarf(1, 1), [2] = dwarf(2, 2, 7), [3] = dwarf(3, 3, 7), [4] = dwarf(4, 2, 7, 0), [5] = dwarf(5, 5, 7), [6] = dwarf(6, 5, 7), [7] = dwarf(7, 5, 7)}
    local env = setmetatable({}, {__index = _G})
    env.reqscript = function(n)
      if n == 'ai-util' then return U end
      if n == 'ai-bridge' then return {get_others_on_map = function() return {threats_that_can_reach_dwarves = 0} end} end
      return {free = function() return false end}
    end
    env.df = {unit = {find = function(i) return units[i] end}, unit_labor = {HAUL_BODY = 1, HAUL_REFUSE = 2}, squad = {find = function() return {id = 7, orders = {}} end},
              global = {plotinfo = {alerts = {civ_alert_idx = 0}}}}
    env.dfhack = {df2utf = function(s) return s end, military = {removeFromSquad = function(i) units[i].military.squad_id = -1 return true end},
      units = {getStressCategory = function(u) return u.cat end, isCitizen = function() return true end, isAdult = function() return true end, isSane = function() return true end,
               getReadableName = function(u) return u.name end, getCitizens = function() local l = {} for _, u in pairs(units) do table.insert(l, u) end return l end}}
    assert(load(SRC, 'homes', 't', env))()
    local out = {}
    -- the hall crew's mark stood when he began; the crew lets him go, then the player clears it
    local u = units[1]
    u.flags4.only_do_assigned_jobs = true
    out.began = env.mind_quiet({unit_id = 1, max = 8}).ok
    u.flags4.only_do_assigned_jobs = false
    local sec = env.minds_section()
    out.stays, out.marked, out.stress = #sec.list == 1 and sec.ended == nil, u.flags4.only_do_assigned_jobs, sec.list[1].stress_now
    u.flags4.only_do_assigned_jobs = false
    sec = env.minds_section()
    out.over = #sec.list == 0 and sec.ended[1].why
    -- the soldier who does not mend
    out.plain = env.stress_release({unit_id = 2}).error
    out.stuck = env.stress_release({unit_id = 2, stuck = 168}).ok
    out.content = env.stress_release({unit_id = 3, stuck = 168}).error
    out.captain = env.stress_release({unit_id = 4, stuck = 168}).error
    out.short = env.stress_release({unit_id = 2, stuck = 10}).ok
    return out
"""


@test("lua ai-feat-homes: another crew's mark let go does not end lighter days, yours does; the stuck soldier goes, a captain stays")
def _():
    lua = need_lua()
    if lua is None:
        return
    lua.globals().SRC = (ROOT / "lua" / "ai-feat-homes.lua").read_text(encoding="utf-8")
    r = dict(lua.execute(LUA_HOMES))
    assert r["began"] and r["stays"] and r["marked"] and r["stress"] == 18000 and r["over"] == "cleared", r
    assert r["plain"] == "not near breaking" and r["stuck"] and r["content"] == "not near breaking" and "leader" in r["captain"] and not r["short"], r


LUA_WHY = r"""
    local U = {abs_tick = function(y, t) if y then return t end return 100 * 1200 end}
    local env = setmetatable({}, {__index = _G})
    env.reqscript = function() return U end
    env.df = {emotion_type = {attrs = {[1] = {divider = -8}, [2] = {divider = 4}}}, unit_thought_type = {[7] = 'Syndrome', [8] = 'Prayer'}}
    env.dfhack = {df2utf = function(s) return s end, units = {getReadableName = function() return 'x' end, getStressCategory = function(u) return u.cat end}}
    local function em(t, th, st, day) return {type = t, thought = th, strength = st, year = 1, year_tick = day * 1200, flags = {}} end
    local function dwarf(cat, ems) return {id = cat, cat = cat, status = {current_soul = {personality = {longterm_stress = 1, emotions = ems}}}} end
    U.citizens = function() return {dwarf(1, {em(1, 8, 8, 90), em(1, 7, 800, 10)}), dwarf(5, {em(1, 7, 160, 90), em(2, 7, 99, 90)}), dwarf(4, {}), {id = 9, cat = 3}} end
    assert(load(SRC, 'why', 't', env))()
    local c = env.report().comforts
    return {low = c.low.n .. ':' .. table.concat(c.low.eased, ','), rest = c.rest.n .. ':' .. table.concat(c.rest.eased, ','), again = env.report().comforts == c}
"""


@test("lua ai-minds-why: the comforts of a month by head, the unhappy beside the rest")
def _():
    lua = need_lua()
    if lua is None:
        return
    lua.globals().SRC = (ROOT / "lua" / "ai-minds-why.lua").read_text(encoding="utf-8")
    r = dict(lua.execute(LUA_WHY))
    assert r == {"low": "1:Prayer 1.0", "rest": "3:Syndrome 6.7", "again": True}, r


if __name__ == "__main__":
    finish()
