"""(0.111 oldforts) What wears old forts down: old infections that stand still, lighter days that never help, the dead and
the webs that only grow. Numbers from the season reports of A, B, C and F (years 252-257).

    python tests/test_111_oldforts_years.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import planner  # noqa: E402,F401
import planner_infection as PI  # noqa: E402
import planner_minds as PM  # noqa: E402
import planner_stress_years as SY  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_bedrest import _bed_rest_rule  # noqa: E402
from planner_care import _infection_rule  # noqa: E402
from planner_core import abs_tick  # noqa: E402
from planner_industry_disposal import _clutter_rules  # noqa: E402

CFG = dict(PLANNER_CONFIG, health_people_on=False, health_people_places_on=False)      # (0.112) judged as 0.111 did: test_112_people_effect has the rest
DAY = 1200


def off(*names):
    return dict(CFG, **{n: False for n in names})


def mem():
    m = Memory()
    m.ext = {"health": {}, "homes": {}}
    return m


def at(day, **more):
    return dict({"date": {"year": 257, "tick": day * DAY}, "civ_alert": False, "dwarves": {"total": 98}}, **more)


def infected(day, rith=117, needs=()):
    rows = [(17583, "Rith", rith), (16788, "Inod", 91), (18318, "Erith", 75)]
    who = [{"id": i, "name": n, "load": v, "kind": "rediag", "needs": list(needs) if i == 17583 else [], "why": "up"} for i, n, v in rows]
    return at(day, infection={"infected": 3, "untreated": 3, "bleeding": 0, "chronic": 3, "not_patients": 3, "hospital_zones": 1, "free_beds": 5,
                              "cleaners": 25, "diagnosers": 2, "idle_untreated": 0, "worst": [{"id": i, "name": n, "load": v} for i, n, v in rows],
                              "bed": {"rediag_waiting": 3, "treat_waiting": 0, "ready_rediag": 2, "ready_treat": 0, "trials": 0, "healthy_diagnosers": 2,
                                      "stats": {"rediag_failed": 3, "rediag_tried": 4}, "who": who}})


def care(s, m, cfg=CFG):
    p, notes = [], []
    _infection_rule(s, cfg, p, notes, m)
    _bed_rest_rule(s, cfg, p, notes, m)
    return p, notes


# --- infections -----------------------------------------------------------------------------------

@test("B's three old infections, the same load for two years: one line, no patients, no trial; the switch off: the old words")
def _():
    m = mem()
    for d in range(1, 60, 4):
        s = infected(d)
        PI.note(s, m, CFG, abs_tick(s))
    p, notes = care(s, m)
    assert not p and len(notes) == 1 and "stand still" in notes[0] and "Rith (117 of the 300" in notes[0], (p, notes)
    for cfg, mm in ((off("health_infection_on"), m), (CFG, None), (CFG, mem())):
        _p, old = care(s, mm, cfg)
        assert len(old) == 2 and "3 citizens have infected wounds" in old[0] and "trial is stopped (3 failed" in old[1], old


@test("one that grows is no still one: said with the days left, and the trial opens again for it as the heaviest")
def _():
    m = mem()
    for d in range(1, 60, 4):
        s = infected(d)
        PI.note(s, m, CFG, abs_tick(s))
    s = infected(75, rith=150)
    PI.note(s, m, CFG, abs_tick(s))
    p, notes = care(s, m)
    rest = [x for x in p if x.rule == "bed_rest"]
    assert rest and rest[0].action["rediag"] is True, (p, notes)
    assert any("grows again (117 to 150 in 74 days" in n for n in notes), notes
    assert any("2 old infection(s) stand still" in n for n in notes), notes
    assert not [x for x in care(s, m, off("health_infection_on"))[0] if x.rule == "bed_rest"], "as before: stopped for good"


@test("a patient DF asks a treatment for is never a still one; an older save or a new load begins again; the book stays small")
def _():
    m = mem()
    for d in range(1, 60, 4):
        s = infected(d, needs=["surgery"])
        PI.note(s, m, CFG, abs_tick(s))
    assert PI.split(s, m, CFG)[0] == {16788, 18318}
    early = infected(1)
    PI.note(early, m, CFG, abs_tick(early))
    assert PI.split(early, m, CFG)[0] == set(), "time went back: counted anew"
    m.ext["health"]["inf"] = {"1": "x", "2": [1, 2], "17583": None}
    PI.note(early, m, CFG, abs_tick(early))
    assert set(m.ext["health"]["inf"]) == {"17583", "16788", "18318"}
    PI.note(dict(early, infection={"error": "x"}), m, CFG, abs_tick(early))
    assert len(m.ext["health"]["inf"]) == 3, "an unread report ends nothing"


# --- the long unhappy ------------------------------------------------------------------------------

def minds(day=21, rows=None, stressed=(), **more):
    # B, 21 Malachite 257, as reported
    rows = rows if rows is not None else [
        {"id": 17400, "name": "Kel", "days": 1017, "cat": 2, "lt": 30727, "lt0": 6180},
        {"id": 17576, "name": "Mafol", "days": 68, "cat": 0, "lt": 23244, "lt0": 19439},
        {"id": 17952, "name": "Onul", "days": 992, "cat": 1, "lt": 37215, "lt0": 3222},
        {"id": 18804, "name": "Alath", "days": 795, "cat": 1, "lt": 45116, "lt0": 5485}]
    return at(day, minds={"list": rows}, needs={"stressed": list(stressed)}, **more)


def turns(s, m, cfg=CFG):
    p = []
    SY.turn(s, m, cfg, abs_tick(s), p)
    return p


@test("B, 257: 992 lighter days and 34,000 more long-term stress: they end, the one who mends and the new one keep theirs")
def _():
    s, m = minds(), mem()
    p = turns(s, m)
    assert [(x.rule, x.action) for x in p] == [("minds_turn", {"type": "mind_quiet", "unit_id": 17952, "release": True})], p
    assert "3222 to 37215" in p[0].reason
    assert turns(s, m, off("health_turn_on")) == [] and turns(dict(s, civ_alert=True), m) == []
    assert turns(dict(s, _errors={"minds": "x"}), m) == [] and turns(dict(s, minds={"error": "x"}), m) == []


@test("half a year is needed, a season when another waits for a full house of places; one whose stress falls stays")
def _():
    one = [{"id": 1, "name": "A", "days": 100, "cat": 0, "lt": 9000, "lt0": 3000}]
    full = one + [{"id": i, "name": "x", "days": 5, "cat": 0, "lt": 1, "lt0": 0} for i in (2, 3, 4)]
    waiting = [{"id": 9, "name": "Waits", "stress": "miserable", "longterm": 100}]
    assert turns(minds(rows=one, stressed=waiting), mem()) == []
    assert turns(minds(rows=full), mem()) == []
    p = turns(minds(rows=full, stressed=waiting), mem())
    assert p and p[0].action["unit_id"] == 1 and "goes to Waits" in p[0].reason
    falls = [{"id": 1, "name": "A", "days": 400, "cat": 1, "lt": 3000, "lt0": 3000}]
    assert turns(minds(rows=falls), mem()) == []


@test("once ended, not put back on lighter days for a season: the next in line is asked, he goes to the burrow")
def _():
    m = mem()
    s = minds(rows=[], stressed=[{"id": 17952, "name": "Onul", "stress": "very_unhappy", "longterm": 37215},
                                 {"id": 5, "name": "Next", "stress": "very_unhappy", "longterm": 2000}])
    now = abs_tick(s)

    def quiet(cfg=CFG):
        p = []
        PM.quiet(s, m, cfg, 98, p)
        return [x.action.get("unit_id") for x in p]
    assert quiet() == [17952]
    SY.record({"type": "mind_quiet", "unit_id": 17952, "release": True}, m, now - 10 * DAY)
    assert quiet() == [5] and quiet(off("health_turn_on")) == [17952]
    m.ext["health"]["turned"] = {"17952": now - 90 * DAY}
    assert quiet() == [17952]
    SY.record({"type": "mind_quiet", "release": True}, m, now)
    SY.record({"type": "mind_quiet", "unit_id": 7, "max": 4}, m, now)
    assert set(m.ext["health"]["turned"]) == {"17952"}, "only one let go for want of help is booked"


@test("who comes near madness within a year is named, by the measured pace; children and the mending are not")
def _():
    rows = [{"id": 1, "name": "Alath", "stress": "very_unhappy", "longterm": 45110}, {"id": 2, "name": "Kid", "child": True, "stress": "miserable", "longterm": 49000},
            {"id": 3, "name": "Dastot", "stress": "unhappy", "longterm": 15673}, {"id": 4, "name": "Mafol", "stress": "miserable", "longterm": 31000}]
    w = SY.coming(minds(stressed=rows), CFG)
    assert w.startswith("2 citizen(s)") and "Alath (45 thousand), Mafol (31 thousand)" in w, w
    assert SY.coming(minds(stressed=rows), off("health_turn_on")) == "" and SY.coming(minds(), CFG) == ""


# --- what only grows ---------------------------------------------------------------------------------

def clutter(counts, cfg=CFG, webs=None, dead=0, reach=0):
    m = Memory()
    s = at(100, mood_help={"webs": {"reach": reach}}, needs={"bones": 50, "cloth_kinds": {"silk": 0}}, supplies={"cloth_kinds": {"silk": 0}, "thread_kinds": {"silk": 0}})
    m.census = {"tick": abs_tick(s), "items": {"counts": counts, "webs": webs or {}}, "units": {"counts": {"total": 806, "dead": 454, "dead_scrubbable": dead}}}
    p, notes = [], []
    _clutter_rules(s, cfg, p, notes, m)
    return [x for x in p if x.rule in ("remove_webs", "dead_units")], notes


@test("C, 257: 450 dead ducks and geese on the active list at full speed: scrubbed from 200, not from 1,000 only")
def _():
    p, _n = clutter({}, dead=450)
    assert [x.action for x in p] == [{"type": "scrub_dead_units"}]
    assert clutter({}, dead=450, cfg=off("health_caps_on"))[0] == [] and clutter({}, dead=150)[0] == []


@test("C, 257: 11,806 webs kept for the weavers, all where nobody has ever been: those go; seen ones stay; off: all stay")
def _():
    c, webs = {"webs": 11806, "webs_removable": 11806}, {"hidden": 11806}
    p, notes = clutter(c, webs=webs)
    assert any("the spider webs stay" in n for n in notes), notes
    assert [x.action for x in p] == [{"type": "remove_webs", "max": CFG["remove_webs_max"], "hidden": True}], p
    assert clutter(c, webs=webs, cfg=off("health_caps_on"))[0] == []
    assert clutter(c, webs={"hidden": 300})[0] == [] and clutter(c)[0] == []


# --- lua ------------------------------------------------------------------------------------------------

LUA_WHY = r"""
    local now = 257 * 403200 + 158820
    local U = {abs_tick = function(y, t) if y then return y * 403200 + t end return now end}
    local env = setmetatable({}, {__index = _G})
    env.reqscript = function() return U end
    env.df = {emotion_type = {attrs = {[1] = {divider = 1}, [2] = {divider = -2}, [3] = {divider = 0}}}, unit_thought_type = {[7] = 'WitnessDeath', [8] = 'AdmireOwnBuilding'}}
    env.dfhack = {df2utf = function(s) return s end, units = {getReadableName = function(u) return u.name end, getStressCategory = function(u) return u.cat end}}
    local function em(t, th, st, y, back) return {type = t, thought = th, strength = st, year = y, year_tick = 100000, flags = {remembered_longterm = back}} end
    local function dwarf(id, cat, lt, p)
      p = p or {}; p.longterm_stress = lt; p.emotions = p.emotions or {}
      return {id = id, name = 'd' .. id, cat = cat, status = {current_soul = {personality = p}}}
    end
    local lts = {}
    for i = 0, 7 do lts[i] = em(3, 0, 0, 250) end
    lts[0] = em(1, 7, 60, 255)
    local worst = dwarf(4, 0, 40000, {stress = 98000, time_without_eustress = 1200 * 500, time_without_distress = 2400, combat_hardened = 3,
      traits = {STRESS_VULNERABILITY = 91}, emotions = {em(1, 7, 50, 257, true), em(1, 7, 10, 257), em(2, 8, 30, 257), em(1, 7, 900, 254)},
      memories = {longterm = lts, core_memories = {{memory = em(1, 7, 40, 253)}}}})
    U.citizens = function() return {dwarf(1, 5, 90000), dwarf(2, 1, 3000), worst, {id = 9, name = 'broken', cat = 0}} end
    assert(load(SRC, 'why', 't', env))()
    local r = env.report()
    U.citizens = function() error('read twice in a day') end
    local again = env.report()
    local a, b = r.list[1], r.list[2]
    return {n = #r.list, same = again.list == r.list, id = a.id, good = a.no_good_days, bad = a.no_bad_days, facet = a.facets.STRESS_VULNERABILITY, stress = a.stress,
            year = table.concat(a.year, ','), eased = table.concat(a.good, ','), rem = a.remembered, mem = table.concat(a.memories, ','), id2 = b.id, none = b.no_good_days == nil}
"""


@test("lua minds_why: how long nothing good came, what he lives through again, the memories he carries; an unreadable field is left out")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua" / "ai-minds-why.lua").read_text(encoding="utf-8")
    lua.globals().SRC = src
    r = lua.execute(LUA_WHY)
    assert dict(r) == {"n": 2, "same": True, "id": 4, "good": 500, "bad": 2, "facet": 91, "stress": 98000, "year": "WitnessDeath (remembered) 50,WitnessDeath 10",
                       "eased": "AdmireOwnBuilding 15", "rem": 1, "mem": "WitnessDeath 100", "id2": 2, "none": True}, dict(r)




@test("lua mind_quiet: one alone let go, his work given back, not taken again for a season; the others keep their days")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals().SRC = (ROOT / "lua" / "ai-feat-homes.lua").read_text(encoding="utf-8")
    r = lua.execute(r"""
    local store = {list = {['5'] = {since = 0, cat0 = 1, lt0 = 3000, off = {'HAUL_BODY'}}, ['6'] = {since = 0, cat0 = 0, lt0 = 1, off = {}}}, out = {}}
    local U = {site_get = function() return store end, site_put = function(_, d) store = d end, abs_tick = function() return 1200 * 200 end}
    local env = setmetatable({}, {__index = _G})
    env.reqscript = function(n) if n == 'ai-util' then return U end error(n) end
    local u = {id = 5, mood = -1, military = {squad_id = -1}, flags4 = {only_do_assigned_jobs = true}, status = {labors = {[1] = false}, current_soul = {personality = {longterm_stress = 37215}}}}
    env.df = {unit = {find = function(i) return i == 5 and u or nil end}, unit_labor = {HAUL_BODY = 1, HAUL_REFUSE = 2}}
    env.dfhack = {units = {isCitizen = function() return true end, isAdult = function() return true end, isSane = function() return true end,
                  getStressCategory = function() return 1 end, setAutomaticProfessions = function() end}}
    assert(load(SRC, 'homes', 't', env))()
    local dry = env.mind_quiet({unit_id = 5, release = true, dry_run = true})
    local kept = store.list['5'] ~= nil
    local got = env.mind_quiet({unit_id = 5, release = true})
    local again = env.mind_quiet({unit_id = 5, max = 4})
    local none = env.mind_quiet({unit_id = 77, release = true})
    return {dry = dry.ok, kept = kept, ok = got.ok, n = got.released, days = got.days, lt0 = got.lt0, lt = got.longterm, gone = store.list['5'] == nil, other = store.list['6'] ~= nil,
            mark = u.flags4.only_do_assigned_jobs, labour = u.status.labors[1], again = again.ok, none = none.rejected}
    """)
    assert dict(r) == {"dry": True, "kept": True, "ok": True, "n": 1, "days": 200, "lt0": 3000, "lt": 37215, "gone": True, "other": True, "mark": False,
                       "labour": True, "again": False, "none": True}, dict(r)


if __name__ == "__main__":
    finish()
