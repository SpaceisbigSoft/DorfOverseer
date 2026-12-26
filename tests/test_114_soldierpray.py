"""(0.114 soldierpray) Who misses prayer rests first, is put in no burrow without a temple, and is seen when he prays.

    python tests/test_114_soldierpray.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import planner_freetime as F  # noqa: E402
import planner_leisure as PL  # noqa: E402
from effects import freetime_soldiers as EF  # noqa: E402
from harness import finish, test  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402


def helpers(name: str, until: str) -> SimpleNamespace:
    """A neighbour test's world and report (its file ends in finish(), so it is not imported)."""
    f = ROOT / "tests" / name
    ns = {"__file__": str(f), "__name__": "helpers"}
    text = f.read_text(encoding="utf-8")
    exec(compile(re.sub(r"(?ms)^@test\(.*?(?=^def [a-z]|^@test|\Z)", "", text.split(until)[0]), str(f), "exec"), ns)  # noqa: S102
    return SimpleNamespace(**ns)


T = helpers("test_113_freetime_days.py", '@test("the rule: only while')
W = helpers("test_item35_war_leisure.py", "def rests(")


def world():
    rt = T.world()
    rt.execute(r"""
      local df = ENV.df
      ACT = {[1] = {type = 1}, [2] = {type = 2}, [3] = {type = 3}}
      df.activity_entry = {find = function(i) return ACT[i] end}
      df.activity_entry_type = {[1] = 'TrainingSession', [2] = 'Prayer', [3] = 'Socialize'}
    """)
    return rt


@test("the week tells who prayed: a need that rose, by god; a falling need, a tiny rise and a first look are no prayer")
def _():
    out = world().execute(r"""
      MAN(1, 7, {[1] = -20000}) MAN(2, 7, {[1] = -300}) MAN(3, 8, {[1] = -20000}) MAN(4, 8, {[2] = -20000}) MAN(5, -1, {[1] = 50})
      ENV.section()
      local function set(id, f) UNITS[id].status.current_soul.personality.needs[1].focus_level = f end
      NOW = NOW + 1200 set(1, 400) set(2, -290) set(3, -21000) ENV.section()
      NOW = NOW + 1200 set(1, 390) ENV.section()
      NOW = NOW + 5 * 1200
      local p = ENV.section().week.prayer
      return p.resting.men, p.resting.bad, p.resting.prayed, p.duty.men, p.duty.bad, p.duty.prayed, p.worker.prayed
    """)
    assert out == (2, 0, 1, 1, 1, 0, 0), out


@test("at prayer, at drill and in company told apart; a fake without the game's lists reads as before")
def _():
    out = world().execute(r"""
      MAN(1, 8).social_activities = {1} MAN(2, 7).social_activities = {3, 2} MAN(3, 7).social_activities = {3}
      MAN(4, 7).individual_drills = {9} MAN(5, 7)
      local l = {} for i = 1, 5 do l[i] = ENV.kind_of(UNITS[i]) end
      return table.concat(l, ' ')
    """)
    assert out == "drill pray social drill free", out


@test("prays_first: only one who badly misses prayer, only while the brain asks, and not long after its last word")
def _():
    out = world().execute(r"""
      MAN(1, 7, {[1] = -20000}) MAN(2, 7, {[2] = -20000}) MAN(3, 7, {[1] = -20000})
      local o = {}
      local function say() table.insert(o, tostring(ENV.prays_first(UNITS[1])) .. tostring(ENV.prays_first(UNITS[2]))) end
      say() ENV.free_days({most = 1, days = 7, pray = true}) say()
      NOW = NOW + 8 * 1200 say()
      ENV.free_days({most = 1, days = 7}) say()
      return table.concat(o, ' ')
    """)
    assert out == "falsefalse truefalse falsefalse falsefalse", out


@test("the tavern's corner takes no soldier who badly misses prayer; the whole hall does, and civilians as before")
def _():
    src = (ROOT / "lua" / "ai-society-burrows.lua").read_text(encoding="utf-8")
    fn = re.search(r"may = (function\(u, sol\)\n.*?\n            end),", src, re.S).group(1)
    out = T.world().eval("""(function(src)
      local env = {pcall = pcall, d = {place = 'close'}, rec_soldier_base = function(u) return u.ok end, rec_base = function() return true end,
                   reqscript = function() return {prays_first = function(u) return u.pray end} end}
      local may = load('return ' .. src, 'may', 't', env)()
      local l = {}
      local function say(...) table.insert(l, tostring(may(...))) end
      say({ok = true, pray = true}, true) say({ok = true, pray = false}, true) say({ok = false}, true) say({pray = true}, false)
      env.d.place = 'hall' say({ok = true, pray = true}, true)
      env.d.place = 'close' env.reqscript = function() error('no part') end say({ok = true, pray = true}, true)
      return table.concat(l, ' ')
    end)""")(fn)
    assert out == "false true false true true true", out


def _rest(on: bool):
    # B, Moonstone 257: nobody's squad mostly short, 17 soldiers miss rest; the two never rested have 1 short each
    s = W.war_fort(n_squads=6, short=[(1, 1), (10, 5), (10, 6), (9, 3), (7, 4), (1, 1)])
    s["dwarves"]["stress"] = {"content": 80, "fine": 12, "unhappy": 6}
    s["needs"]["needs"] = {"TakeItEasy": {"badly": 20, "badly_soldiers": 25}, "MartialTraining": {"badly": 3, "badly_soldiers": 0}}
    m = W.Memory()
    m.squads_trained = [10, 11, 12, 13, 14, 15]
    now = W.abs_tick(s)
    m.war_leisure = {str(i): now - 100 * W.TICKS_PER_DAY for i in (11, 13, 14)} | {"12": now - 20 * W.TICKS_PER_DAY}
    out = []
    cfg = dict(PLANNER_CONFIG, health_on=True, health_soldiers_on=True, **{"freetime_on": True, "freetime_pray_on": on})
    PL.war_leisure_rule(s, cfg, out, m)
    return [p.action["squad_id"] for p in out]


@test("the squad most of whom miss prayer rests first, not the one longest without a month off; one lately rested waits; off: as before")
def _():
    assert _rest(False) == [10], _rest(False)
    assert _rest(True) == [11], _rest(True)


@test("the order carries `pray` only with the switch; the week's note and the measures")
def _():
    assert T.ask(T.report())[0].get("pray") is True
    assert "pray" not in T.ask(T.report(), {**T.CFG, **F.CONFIG, "freetime_pray_on": False})[0]
    week = {"at": 5, "days": 7, "duty": {"n": 9, "drill": 80}, "prayer": {"duty": {"men": 20, "bad": 9, "prayed": 0}, "leave": {"men": 4, "bad": 1, "prayed": 3}}}
    said = F.note({"freetime": {"out": [], "week": week}}, T.SimpleNamespace(ext={}), {})[0]
    assert "80% at drill" in said and "soldiers on duty: 9 of 20 badly miss it, 0 prayers seen" in said, said
    read = {m["name"]: m["read"]({"freetime": {"week": week}}) for m in EF.MEASURES}
    assert read["prayers in a week for 100 believers in training"] == 0.0
    assert read["prayers in a week for 100 believers on free days"] == 75.0


if __name__ == "__main__":
    finish()
