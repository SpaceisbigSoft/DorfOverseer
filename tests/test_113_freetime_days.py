"""(0.113 freetime) Soldiers whose squad rests get days free of work; what keeps everybody busy, by the week.

    python tests/test_113_freetime_days.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import planner  # noqa: E402,F401
import planner_freetime as F  # noqa: E402
from effects import freetime_soldiers as EF  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG  # noqa: E402

SRC = (ROOT / "lua" / "ai-feat-freetime.lua").read_text(encoding="utf-8")

WORLD = r"""
      SITE, NOW, UNITS, HALT, BURROW = {}, 1000 * 1200, {}, false, {}
      SQ = {[7] = {orders = {}, cur_routine_idx = 1}, [8] = {orders = {}, cur_routine_idx = 0}}
      LAB = {[0] = 'MINE', [1] = 'HAUL_ITEM', [2] = 'DIAGNOSE', [3] = 'BREWER'}
      NEED = {[1] = 'PrayOrMeditate', [2] = 'MakeMerry', [3] = 'BeWithFriends'}
      MAN = function(id, squad, needs)
        local l = {} for k, f in pairs(needs or {}) do table.insert(l, {id = k, focus_level = f}) end
        UNITS[id] = {id = id, mood = -1, military = {squad_id = squad or -1}, job = {}, social_activities = {},
                     status = {labors = {[0] = false, [1] = true, [2] = true, [3] = true}, current_soul = {personality = {needs = l}}}}
        return UNITS[id]
      end
      local env = setmetatable({}, {__index = _G})
      local function copy(v) if type(v) ~= 'table' then return v end local o = {} for k, x in pairs(v) do o[k] = copy(x) end return o end
      local mods = {['ai-util'] = {abs_tick = function() return NOW end, site_get = function(k, d) return copy(SITE[k]) or d end,
                                   site_put = function(k, d) SITE[k] = copy(d) return true end},
                    ['ai-status'] = {is_halted = function() return HALT end}, ['ai-labor'] = {rec_member_ids = function() return BURROW end},
                    ['ai-society'] = {killer_held = function(u) return u.held == true end}}
      env.reqscript = function(n) return mods[n] end
      local labor = setmetatable({_last_item = 3}, {__index = function(_, k)
        if type(k) == 'number' then return LAB[k] end
        for i, n in pairs(LAB) do if n == k then return i end end end})
      env.df = {need_type = NEED, unit_labor = labor, unit = {find = function(i) return UNITS[i] end}, squad = {find = function(i) return SQ[i] end},
                job_type = {[1] = 'SmoothFloor', [2] = 'StoreItemInBin', [3] = 'Sleep', [4] = 'MakeCrafts'},
                global = {plotinfo = {alerts = {routines = {[0] = {name = 'Constant training'}, [1] = {name = 'Ready'}}}}}}
      env.dfhack = {df2utf = function(s) return s end,
        units = {isCitizen = function() return true end, isAdult = function(u) return not u.child end, isSane = function() return true end,
                 getReadableName = function(u) return 'd' .. u.id end, setAutomaticProfessions = function(u) u.again = (u.again or 0) + 1 end,
                 getCitizens = function() local l = {} for i = 1, 40 do if UNITS[i] then table.insert(l, UNITS[i]) end end return l end}}
      assert(load(SRC, 'freetime', 't', env))()
      ENV = env
      LABS = function(id) local l = {} for i = 0, 3 do l[#l + 1] = UNITS[id].status.labors[i] and '1' or '0' end return table.concat(l) end
"""


def world():
    need_lua()
    from lupa.lua53 import LuaRuntime
    rt = LuaRuntime(unpack_returned_tuples=True)
    rt.globals().SRC = SRC
    rt.execute(WORLD)
    return rt


@test("free days: soldiers of a resting squad who badly miss prayer first; care stays; nobody on duty, no worker, no friendless")
def _():
    out = world().execute(r"""
      MAN(1, 7, {[2] = -90000}) MAN(2, 7, {[1] = -12000}) MAN(3, 8, {[1] = -90000}) MAN(4, -1, {[1] = -90000}) MAN(5, 7, {[3] = -90000})
      local dry = ENV.free_days({most = 1, days = 7, dry_run = true})
      local before = LABS(2)
      local r = ENV.free_days({most = 1, days = 7})
      local a, b = LABS(2), LABS(1)
      local r2 = ENV.free_days({most = 5, days = 7})
      return dry.added[1], before, r.added[1], a, b, r2.members, LABS(1), LABS(3) .. LABS(4) .. LABS(5)
    """)
    assert out == ("d2", "0111", "d2", "0010", "0111", 2, "0010", "0111" * 3), out


@test("a leave ends on duty, an order, a halt, a silent brain, the burrow; the work comes back; the details' gift is taken again")
def _():
    out = world().execute(r"""
      local o = {}
      local function go(what, undo)
        SITE, UNITS = {}, {}
        MAN(1, 7, {[1] = -90000})
        ENV.free_days({most = 1, days = 7})
        UNITS[1].status.labors[1] = true          -- the work details gave it back
        NOW = NOW + 1200 ENV.ensure()
        local held = LABS(1)
        what() NOW = NOW + 200 ENV.ensure()
        table.insert(o, held .. '>' .. LABS(1) .. ' ' .. (next(SITE['ai-overseer/freetime'].why) or 'on leave'))
        undo()
      end
      go(function() end, function() end)
      go(function() SQ[7].cur_routine_idx = 0 end, function() SQ[7].cur_routine_idx = 1 end)
      go(function() SQ[7].orders = {1} end, function() SQ[7].orders = {} end)
      go(function() HALT = true end, function() HALT = false end)
      go(function() BURROW = {[1] = true} end, function() BURROW = {} end)
      go(function() NOW = NOW + 7 * 1200 SITE['ai-overseer/freetime'].days = 14 end, function() end)
      return table.concat(o, '|')
    """)
    assert out == ("0010>0010 on leave|0010>0111 back on duty|0010>0111 back on duty|0010>0111 halted|"
                   "0010>0111 in the burrow|0010>0111 nobody asks"), out


@test("each leave is judged by the need; a short one is not, unless the need was met; not asked again for a month")
def _():
    out = world().execute(r"""
      for i = 1, 3 do MAN(i, 7, {[1] = -90000 + i}) end
      ENV.free_days({most = 3, days = 7})
      UNITS[1].status.current_soul.personality.needs[1].focus_level = 400
      UNITS[2].military.squad_id = 8
      NOW = NOW + 1200 ENV.ensure()
      for _ = 1, 3 do NOW = NOW + 2 * 1200 ENV.free_days({most = 3, days = 7}) end
      local s = ENV.section()
      UNITS[2].military.squad_id = 7
      NOW = NOW + 3 * 1200
      local again = ENV.free_days({most = 3, days = 7})
      return s.tally.n, s.tally.met, s.tally.need.PrayOrMeditate.n, #s.out, s.why.time, #again.added, again.added[1]
    """)
    assert out == (2, 1, 2, 0, 1, 1, "d2"), out


@test("the week: what each group was at, in shares; children are not counted")
def _():
    out = world().execute(r"""
      MAN(1) MAN(2) MAN(3, 7) MAN(4, 8) MAN(5).child = true
      UNITS[1].job.current_job = {job_type = 1}
      UNITS[3].job.current_job = {job_type = 2}
      UNITS[4].social_activities = {1}
      local first = ENV.section().week
      NOW = NOW + 7 * 1200
      local w = ENV.section().week
      return first == nil, w.days, w.worker.n, w.worker.smooth, w.worker.free, w.resting.haul, w.duty.social
    """)
    assert out == (True, 7, 2, 50, 50, 100, 100), out


def report(**kw):
    s = {"date": {"year": 257, "tick": 5000}, "dwarves": {"total": 99, "adults": 95, "in_squads": 50}, "stocks": {"drink": 1089, "prepared_meals": 1124},
         "others_on_map": {"threats_that_can_reach_dwarves": 0}, "civ_alert": False, "freetime": {"out": []},
         "needs": {"needs": {"PrayOrMeditate": {"badly_soldiers": 20}, "TakeItEasy": {"badly_soldiers": 17}}},
         "military": {"squads": [{"id": 1, "members": 10, "routine": "Ready", "orders": 0}, {"id": 2, "members": 10, "routine": "Constant training"}]}}
    s.update(kw)
    return s


def ask(s, cfg=None, how=F.rule):
    out = []
    how(s, SimpleNamespace(cfg={**CFG, **(cfg or {})}, memory=SimpleNamespace(ext={})), out, [])
    return [p.action for p in out]


@test("the rule: only while a squad is off duty, nothing is short or dangerous; what goes wrong calls them back")
def _():
    assert ask(report()) == [{"type": "free_days", "most": 9, "days": 7, "pray": True}], ask(report())
    training = {"squads": [{"id": 2, "members": 10, "routine": "Constant training"}]}
    away = {"out": [{"id": 5}]}
    assert ask(report(military=training)) == [] and ask({k: v for k, v in report().items() if k != "freetime"}) == []
    back = [{"type": "free_days", "release": True}]
    for bad in ({"civ_alert": True}, {"others_on_map": {"threats_that_can_reach_dwarves": 1}}, {"stocks": {"drink": 10, "prepared_meals": 1124}},
                {"stocks": {}}, {"_errors": {"needs": "x"}}):
        assert ask(report(**bad)) == [], bad
        assert ask(report(freetime=away, **bad)) == back, bad
    poor = {"out": [], "tally": {"n": 24, "met": 2}}
    assert ask(report(freetime=poor)) == [] and len(ask(report(freetime={**poor, "tally": {"n": 24, "met": 3}}))) == 1
    assert ask(report(freetime=away), how=F.off) == back and ask(report(), how=F.off) == []


@test("the feature through plan(): on, the week told once; the switch off calls them back")
def _():
    import features
    assert "freetime" in features.FEATURES and "freetime" not in features.ERRORS, features.ERRORS
    mem = SimpleNamespace(ext={})
    s = report(freetime={"out": [], "week": {"at": 9, "days": 7, "worker": {"n": 90, "work": 60, "haul": 30, "free": 10}}, "tally": {"n": 3, "met": 1}})
    said = F.note(s, mem, CFG)
    assert said == ["what kept them busy, the last 7 days: workers: 60% at work, 30% hauling, 10% free"], said
    assert F.note(s, mem, CFG) == [] and F.journal(mem)[0]["week"]["worker"]["haul"] == 30 and F.journal(mem) == []


@test("the effect and the measures read the tally and the week; a fort without them says nothing")
def _():
    chk = EF.EFFECTS[0]["check"]
    a, r = {"type": "free_days", "most": 9}, {"ok": True, "added": ["x"]}
    b, n = report(freetime={"out": [], "tally": {"n": 3, "met": 1}}), report(freetime={"out": [], "tally": {"n": 5, "met": 2}})
    assert chk(b, n, a, r) is True and chk(b, b, a, r) is None and chk(b, n, a, {"ok": True}) is None
    assert chk(b, report(freetime={"out": [], "tally": {"n": 5, "met": 1}}), a, r) is False
    vals = {m["name"]: m["read"](n) for m in EF.MEASURES}
    assert vals["free days that met a need, %"] == 40.0 and vals["soldiers who badly miss prayer, %"] == 40.0, vals
    assert all(m["read"]({}) is None for m in EF.MEASURES)


@test("fort B's real reports: no squad off duty, nothing; the two on Ready in winter, free days")
def _():
    d = Path("/home/claude/plan/ev/game3/long/scn-20261225165924-0317/forts/run-scn-20261225165924-0317-1430/states")
    if not d.is_dir():
        return
    got = {}
    for f in d.glob("*.json"):
        s = json.loads(f.read_text(encoding="utf-8"))
        s = s.get("state", s)
        s["freetime"] = {"out": []}
        got[f.stem] = [a.get("most") for a in ask(s)]
    assert got == {"257-summer": [], "257-autumn": [], "257-winter": [9], "258-spring": []}, got


finish()
