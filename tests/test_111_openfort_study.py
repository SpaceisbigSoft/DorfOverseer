"""(0.111 openfort) The scholars' time to write: the rule (brain/planner_study.py) and the bridge (lua/ai-society-study.lua).

    python tests/test_111_openfort_study.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import planner_study as S  # noqa: E402
from digest import normalize  # noqa: E402
from planner import PLANNER_CONFIG as CFG, TICKS_PER_DAY as DAY, note_cycle, plan, record  # noqa: E402
from test_110_taverns_doors import Fort  # noqa: E402


def fort():
    f = Fort("private")
    f.s["taverns"]["study"] = {"n": 0}
    f.s["paper"] = {"writing": {"own": 0, "scholars": 3}}
    lib = next(e for e in f.s["locations"]["list"] if e["type"] == "LIBRARY")
    lib["jobs"] = {"SCHOLAR": {"filled": 3, "posts": 3}}
    lib["have"]["paper"] = 8
    f.s["dwarves"]["needs_medical_care"] = 0
    f.s["military"]["soldiers"] = 40         # (0.114) with 66 of 95 nobody is over the 45% at work, and no term begins
    f.lib = lib
    return f


def asked(f, cfg=CFG):
    s = normalize(copy.deepcopy(f.s))
    note_cycle(s, f.m)
    f.norm = s
    f.m.crisis, f.m.recovery = {}, {}
    return [p for p in plan(s, f.m, cfg)[0] if p.rule == "taverns_study"]


@test("B, summer 257: three scholars, paper, no work of its own: two get two weeks; then not before a season has gone")
def _():
    f = fort()
    assert asked(f)[0].action["max"] == 1                    # (0.114) a War-hold; one floor for every fort: two
    p = asked(f, {**CFG, "gear_floor_by_type_on": False})
    assert [x.action for x in p] == [{"type": "study_term", "max": 2, "days": 14}], p
    f.s["taverns"]["study"] = {"n": 2, "last": f.now()}
    assert not asked(f)
    f.pass_days(20)
    f.s["taverns"]["study"]["n"] = 0
    assert not asked(f)
    f.pass_days(70)
    assert asked(f)
    f.lib["have"]["paper"] = 0
    f.lib["blank"] = 0
    assert not asked(f), "nothing to write on"
    f = fort()
    f.s["military"]["soldiers"] = 66         # the fort as it was: every worker is needed
    assert not asked(f) and asked(f, {**CFG, "gear_workforce_on": False})


@test("an enemy or patients: called back, and none sent; the switch off: called back, then nothing; an older bridge: nothing")
def _():
    f = fort()
    f.s["civ_alert"] = True
    assert not asked(f)
    f.s["taverns"]["study"]["n"] = 2
    assert [x.action for x in asked(f)] == [{"type": "study_term", "release": True}]
    f = fort()
    off = {**CFG, "taverns_study_on": False}
    assert not asked(f, off)
    f.s["taverns"]["study"]["n"] = 1
    assert asked(f, off)[0].action.get("release") is True
    f = fort()
    f.s["taverns"].pop("study")
    assert not asked(f)


@test("judged by the works: four terms without one and it rests a year; a new one and the count begins afresh")
def _():
    f = fort()
    for _i in range(4):
        p = asked(f)
        assert p, _i
        record([(p[0], {"ok": True})], f.norm, f.m)
        f.pass_days(90)
    assert not asked(f)
    f.s["paper"]["writing"]["own"] = 1
    assert asked(f), f.m.ext["taverns"]


WORLD = r"""
local src = ...
local W = {site = {}, now = 100000, units = {}, squads = {}}
local function list(t) return setmetatable({}, {__index = function(_, k) return t[k + 1] end, __len = function() return #t end,
  __ipairs = function() return ipairs(t) end}) end
local env = setmetatable({}, {__index = _G})
W.occ = {}
env.df = {abstract_building_type = {[1] = 'LIBRARY'}, occupation_type = {[5] = 'SCHOLAR', [6] = 'SCRIBE'},
  unit = {find = function(id) return W.units[id] end}, unit_labor = {DIAGNOSE = 1, MINE = 0}}
env.dfhack = {df2utf = function(s) return s end,
  world = {getCurrentSite = function() return {buildings = {{flags = {}, occupations = W.occ, getType = function() return 1 end}}} end},
  units = {isCitizen = function() return true end, isAlive = function(u) return not u.dead end,
    getNoblePositions = function(u) return u.noble and {1} or nil end, getReadableName = function(u) return 'dwarf ' .. u.id end}}
local U = {site_get = function(k, d) return W.site[k] or d end, site_put = function(k, v) W.site[k] = v; W.puts = (W.puts or 0) + 1 return true end,
  abs_tick = function() return W.now end, report_citizens = function() local t = {}; for _, u in pairs(W.units) do table.insert(t, u) end return t end}
local B = {killer_held = function() return false end,
  rec_labors_off = function(d, id, u) local n = 0; d.labors[id] = d.labors[id] or {}
    for i = 0, 1 do if u.status.labors[i] then u.status.labors[i] = false; d.labors[id][i] = true; n = n + 1 end end return n end,
  rec_labors_back = function(d, id, u) for i in pairs(d.labors[id] or {}) do u.status.labors[i] = true end end}
env.reqscript = function(n) return ({['ai-util'] = U, ['ai-society-burrows'] = B, ['ai-labor'] = {rec_member_ids = function() return {} end}})[n] end
W.M = setmetatable({}, {__index = env})
assert(load(src, 'ai-society-study', 't', W.M))()
function W.add(id, post, doc)
  W.units[id] = {id = id, mood = -1, military = {squad_id = -1}, health = {flags = {needs_healthcare = false}},
                 status = {labors = {[0] = true, [1] = doc or false}}}
  if post then table.insert(W.occ, {type = post, unit_id = id}) end
end
return W
"""


def world():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    w = lua.execute("return function(...) " + WORLD + " end")((ROOT / "lua" / "ai-society-study.lua").read_text(encoding="utf-8"))
    for i in (1, 2, 3):
        w.add(i, 5)
    w.add(4, 6)
    return lua, w


@test("the bridge: two scholars' labours off, kept off at each report, given back after the days; another one next time")
def _():
    need_lua()
    lua, w = world()
    r = w.M.study_term(lua.eval("{max = 2, days = 14, dry_run = true}"))
    assert r.ok and w.units[1].status.labors[0] and w.puts is None
    r = w.M.study_term(lua.eval("{max = 2, days = 14}"))
    assert r.ok and r.members == 2 and not w.units[1].status.labors[0] and not w.units[2].status.labors[0]
    assert w.units[3].status.labors[0] and w.units[4].status.labors[0], "a scribe is no scholar"
    assert dict(w.M.member_ids()) == {1: True, 2: True}
    w.units[1].status.labors[0] = True                  # a work detail gave it back
    w.now = w.now + 5 * DAY
    assert w.M.tend().n == 2 and not w.units[1].status.labors[0]
    w.now = w.now + 9 * DAY
    t = w.M.tend()
    assert t.n == 0 and t.ended.time == 2 and w.units[1].status.labors[0] and w.units[2].status.labors[0]
    r = w.M.study_term(lua.eval("{max = 2, days = 14}"))
    assert r.ok and r.members == 1 and not w.units[3].status.labors[0] and w.units[1].status.labors[0]


@test("the bridge: drafted, in a mood, hurt or no scholar any more: back to work at once; the last diagnoser never goes")
def _():
    need_lua()
    for change in ("units[1].military.squad_id = 7", "units[1].mood = 2", "units[1].health.flags.needs_healthcare = true", "occ[1].unit_id = -1"):
        lua, w = world()
        w.M.study_term(lua.eval("{max = 1, days = 14}"))
        assert not w.units[1].status.labors[0]
        lua.globals().W = w
        lua.execute("W." + change)
        assert w.M.tend().n == 0 and w.units[1].status.labors[0], change
    lua, w = world()
    w.units[1].status.labors[1] = True
    r = w.M.study_term(lua.eval("{max = 3, days = 14}"))
    assert r.members == 2 and w.units[1].status.labors[0]
    r = w.M.study_term(lua.eval("{release = true}"))
    assert r.released == 2 and w.units[2].status.labors[0]
    # an older save loaded: the term began "later than now"
    w.now = w.now + 60 * DAY
    w.M.study_term(lua.eval("{max = 1, days = 14}"))
    w.now = w.now - 30 * DAY
    assert w.M.tend().n == 0


assert S.CONFIG["taverns_study_on"] is True
finish()
