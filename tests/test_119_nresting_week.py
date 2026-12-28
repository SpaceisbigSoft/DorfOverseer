"""(0.119, night of 28 Dec) A resting squad's free week together, and free days without work.

War-hold 7bb2: on free days men were still at work in 22% of 946 looks, 82 of them MakeCrafts, a job DFHack's idle-crafting hands
out without asking for a labour; 48 of 51 soldiers badly missed friends; free days came one man at a time.

    python tests/test_119_nresting_week.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import planner  # noqa: E402,F401
import planner_freetime as F  # noqa: E402
from features import f_freetime as FF  # noqa: E402
from harness import finish, test  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG  # noqa: E402

DAY = 1200


def world():
    f = ROOT / "tests" / "test_113_freetime_days.py"
    ns = {"__file__": str(f), "__name__": "t113"}
    exec(compile(f.read_text(encoding="utf-8").split("\n@test(")[0], str(f), "exec"), ns)
    rt = ns["world"]()
    rt.execute(r"""
      ENV.df.building_type = {Workshop = 1, Furnace = 2, Table = 3}
      ENV.df.inv_item_role_type = {Hauled = 0, Worn = 2}
      ENV.dfhack.job = {getHolder = function(j) return j.at and {getType = function() return j.at end} end,
                        removeWorker = function(j) j.by.job.current_job = nil j.left = true return true end}
      local man = MAN
      MAN = function(...) local u = man(...) u.flags4, u.inventory = {only_do_assigned_jobs = false}, {} return u end
      JOB = function(id, at, flags) local j = {job_type = 4, at = at, flags = flags or {}, by = UNITS[id]} UNITS[id].job.current_job = j return j end
      ONLY = function() local l = {} for i = 1, 20 do if UNITS[i] then l[#l + 1] = UNITS[i].flags4.only_do_assigned_jobs and '1' or '0' end end return table.concat(l) end
      BUSY = function() local n = 0 for i = 1, 20 do if UNITS[i] and UNITS[i].job.current_job then n = n + 1 end end return n end
    """)
    return rt


@test("free days take the bench job off him, one handed to him later too; not what he carries for, what is first, nor his meal")
def _():
    out = world().execute(r"""
      for i = 1, 4 do MAN(i, 7, {[1] = -90000}) end
      local a = JOB(1, 1) JOB(2, 1, {do_now = true}) JOB(3, 1) JOB(4, 3)
      UNITS[3].inventory = {{mode = 0, item = {}}}
      ENV.free_days({most = 4, days = 7})
      local first, left = BUSY(), a.left
      JOB(1, 1)                                  -- idle-crafting's, although he has no labour on
      UNITS[3].inventory = {{mode = 2, item = {}}}
      NOW = NOW + 200 ENV.ensure()
      return left, first, BUSY(), UNITS[1].job.current_job == nil, ONLY()
    """)
    assert out == (True, 3, 2, True, "1111"), out


@test("the 'only assigned work' mark: ours comes off at the end, one that was there stays, one cleared meanwhile is not set again")
def _():
    out = world().execute(r"""
      for i = 1, 3 do MAN(i, 7, {[1] = -90000}) end
      UNITS[2].flags4.only_do_assigned_jobs = true
      ENV.free_days({most = 3, days = 7})
      local on = ONLY()
      NOW = NOW + 200 ENV.ensure()
      UNITS[3].flags4.only_do_assigned_jobs = false
      NOW = NOW + 200 ENV.ensure() NOW = NOW + 200 ENV.ensure()
      local mid = ONLY()
      ENV.free_days({release = true})
      return on, mid, ONLY()
    """)
    assert out == ("111", "110", "010"), out


SQUAD = r"""
      for i = 1, 10 do MAN(i, 7, i < 10 and {[3] = -90000} or {}) end      -- (nine of ten miss friends alone: no single leave for them)
      MAN(11, 8, {[1] = -90000}) MAN(12, -1, {[1] = -90000})
"""


@test("the whole squad together, those too who miss nothing badly; to the end of its week, judged apart with friends")
def _():
    out = world().execute(SQUAD + r"""
      local dry = ENV.free_days({squad = 7, most = 10, days = 7, dry_run = true})
      local r = ENV.free_days({squad = 7, most = 10, days = 7})
      local two = ENV.free_days({squad = 7, most = 10, days = 7}).rejected
      local one = ENV.free_days({most = 9, days = 7})                 -- single leaves: none beside it, and none of it called back
      for i = 1, 3 do UNITS[i].status.current_soul.personality.needs[1].focus_level = 300 end
      NOW = NOW + 6 * 1200 ENV.ensure()
      local s = ENV.section()
      local held, squad = #s.out, s.out[1].squad
      NOW = NOW + 1200 ENV.ensure()
      s = ENV.section()
      return dry.members, r.members, two, one.ok, held, squad, #s.out, s.squads.n, s.squads.met, s.squads.need.BeWithFriends.n, s.tally == nil, s.weeks['7'], ONLY(), LABS(1)
    """)
    assert out == (10, 10, True, False, 10, 7, 0, 9, 3, 9, True, 7, "0" * 12, "0111"), out


@test("duty, a call back or a halt ends the week at once and its turn comes again; only a squad off duty, no larger than asked")
def _():
    out = world().execute(r"""
      local o = {}
      local function go(what, undo)
        SITE, UNITS = {}, {}""" + SQUAD + r"""
        ENV.free_days({squad = 7, most = 10, days = 7})
        local n = #ENV.section().out
        NOW = NOW + 1200 what() NOW = NOW + 200 ENV.ensure()
        local s = ENV.section()
        table.insert(o, n .. '>' .. #s.out .. (s.weeks and 'taken' or 'again') .. (s.squads and 'judged' or '') .. LABS(1))
        undo()
      end
      go(function() SQ[7].cur_routine_idx = 0 end, function() SQ[7].cur_routine_idx = 1 end)
      go(function() ENV.free_days({release = true}) end, function() end)
      go(function() HALT = true end, function() HALT = false end)
      SITE = {}
      return table.concat(o, '|'), ENV.free_days({squad = 8, most = 10, days = 7}).ok, ENV.free_days({squad = 7, most = 9, days = 7}).ok
    """)
    assert out == ("10>0again0111|10>0again0111|10>0again0111", False, False), out


def fort(**kw):
    """The War-hold on 9 Granite 254: 178 (ten men) and 213 (four) on Ready, five squads at drill."""
    now = 254 * 403200 + 9754
    def q(i, n, r):
        return {"id": i, "name": f"squad {i}", "members": n, "routine": r, "orders": 0, "ai_orders": 0}
    short = {178: (10, 9), 196: (1, 1), 197: (10, 10), 204: (10, 10), 213: (4, 4), 217: (10, 10), 220: (6, 5)}
    s = {"date": {"year": 254, "tick": 9754}, "dwarves": {"total": 99, "adults": 95, "in_squads": 51}, "stocks": {"drink": 1089, "prepared_meals": 1124},
         "others_on_map": {"threats_that_can_reach_dwarves": 0}, "civ_alert": False, "freetime": {"out": []},
         "needs": {"needs": {"TakeItEasy": {"badly_soldiers": 24}, "PrayOrMeditate": {"badly_soldiers": 16}, "BeWithFriends": {"badly_soldiers": 48}}},
         "society": {"recreation": {"squads": {str(k): {"n": n, "short": b, "short_np": 2} for k, (n, b) in short.items()}}},
         "military": {"squads": [q(k, n, "Ready" if k in (178, 213) else "Constant training") for k, (n, _) in short.items()]}}
    s.update(kw)
    mem = SimpleNamespace(ext={"gear": {"rested_at": {"178": now - 5 * DAY, "213": now - 7 * DAY}}})
    return s, mem


def ask(s, mem, **cfg):
    out = []
    for _, r in FF.FEATURE["rules"]:
        r(s, SimpleNamespace(cfg={**CFG, **FF.FEATURE["config"], **cfg}, memory=mem), out, [])
    return [p.action for p in out if p.action.get("squad") or p.action.get("release") or cfg.get("all")]


@test("the War-hold's resting squad gets its week, by turns; never the last guard, in danger, late in its month or too large")
def _():
    from planner_gear_state import gear_mem
    s, mem = fort()
    gear_mem(mem).update(rested_at={"178": 254 * 403200 + 9754 - 5 * DAY, "213": 254 * 403200 + 9754 - 7 * DAY})
    week = {"type": "free_days", "squad": 178, "most": 10, "days": 7}
    assert ask(s, mem) == [week], ask(s, mem)
    assert ask(fort(freetime={"out": [], "weeks": {"178": 80}})[0], mem) == [{**week, "squad": 213}]
    assert ask(fort(freetime={"out": [], "weeks": {"178": 84, "213": 83}})[0], mem) == [week]
    assert ask(fort(freetime={"out": [], "weeks": {"178": 80, "213": 80}})[0], mem) == []
    assert ask(fort(civ_alert=True)[0], mem) == [] == ask(fort(stocks={"drink": 10, "prepared_meals": 9})[0], mem)
    assert ask(fort(others_on_map={"threats_that_can_reach_dwarves": 1})[0], mem) == []
    assert ask(fort(dwarves={"total": 60, "adults": 54, "in_squads": 29})[0], mem) == [{**week, "squad": 213}]
    alone = fort()[0]
    alone["military"]["squads"] = [q for q in alone["military"]["squads"] if q["id"] in (178, 196, 213)]
    assert ask(alone, mem) == []
    assert ask(fort(freetime={"out": [], "squads": {"n": 24, "met": 2}})[0], mem) == [] == ask(s, mem, freetime_squad_on=False)
    gear_mem(mem).update(rested_at={"178": 254 * 403200 + 9754 - 15 * DAY})
    assert ask(s, mem) == []


@test("while a squad has its week nobody else is given free days; danger calls it back, a poor tally of single leaves does not")
def _():
    s, mem = fort(freetime={"out": [{"id": i, "squad": 178, "days": 2} for i in range(10)], "tally": {"n": 40, "met": 0}})
    assert ask(s, mem, all=True) == []
    s["civ_alert"] = True
    assert ask(s, mem, all=True) == [{"type": "free_days", "release": True}]


finish()
