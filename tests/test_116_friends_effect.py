"""(0.116 friends) What the friends' places, the free days and the months off do, beside those left alone.

    python tests/test_116_friends_effect.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402

_run, harness.finish = harness.finish, lambda *a, **k: None      # (the neighbours' worlds, not their tests)
import test_113_freetime_days as TT  # noqa: E402
import test_113_friends_table as FR  # noqa: E402
import test_item35_war_leisure as W  # noqa: E402
harness.RESULTS.clear()
harness.finish = _run
import planner_care_effect as CE  # noqa: E402
import planner_freetime as FT  # noqa: E402
import planner_friends as F  # noqa: E402
import planner_leisure as PL  # noqa: E402
from effects import health_care as HC  # noqa: E402
from features import f_health as FH  # noqa: E402
from harness import finish, test  # noqa: E402
from planner_core import PLANNER_CONFIG, Proposal  # noqa: E402


@test("friends: the lonely who got no place are judged a week later by the same tally; one who came in after all is not; a dry run books nobody")
def _():
    rt, _env = FR.world()
    out = rt.execute(r"""
      local U = ENV.reqscript('ai-util')
      U.site_put = function(k, d) SITE[k] = d return true end
      for i = 1, 6 do DWARF(i) end
      for i = 1, 5 do LONELY(i) end
      LIKE(1, 2, 70, 3) LIKE(2, 1, 70, 3) LIKE(3, 6, 20, 2)
      local function seat(dry)
        local d = {members = {}, out = {}, friends = {}, soldiers = {}, place = 'hall', friend_days = 7}
        ENV.seat{d = d, now = NOW, dry_run = dry, may = function() return true end, civilians = 2, soldiers = 0, name = function(u) return 'd' .. u.id end,
                 admit = function(u) d.members[tostring(u.id)] = NOW return true end}
        return d
      end
      seat(true)
      local dry = SITE['ai-overseer/friends-watch'] == nil
      local d = seat()
      SITE['ai-overseer/recreation'] = d
      local n = 0 for _ in pairs(SITE['ai-overseer/friends-watch'].open) do n = n + 1 end
      NOW = NOW + 3 * 1200
      local early = ENV.friends_section().others == nil
      d.members['5'] = NOW
      HF[103].info.relationships.hf_visual[1].meet_count = 6
      UNITS[4].status.current_soul.personality.needs[1].focus_level = 400
      NOW = NOW + 4 * 1200
      local o = ENV.friends_section().others
      return dry, n, early, o.n, o.need, o.talked, o.talks, d.tally == nil, next(SITE['ai-overseer/friends-watch'].open) == nil
    """)
    assert out == (True, 3, True, 2, 1, 1, 4, True, True), out


@test("free days: who got no place is judged as a leave is; back on duty he is not; what those on leave were at is named")
def _():
    out = TT.world().execute(r"""
      for i = 1, 4 do MAN(i, 7, {[1] = -90000 + i}) end
      MAN(5, 7)
      ENV.free_days({most = 1, days = 7})
      UNITS[1].job.current_job = {job_type = 4}
      ENV.section()
      UNITS[2].status.current_soul.personality.needs[1].focus_level = 400
      UNITS[4].military.squad_id = 8
      NOW = NOW + 4 * 1200 ENV.free_days({most = 1, days = 7, hold = true}) NOW = NOW + 3 * 1200
      ENV.ensure()
      local s = ENV.section()
      return s.tally.n, s.tally.met, s.others.n, s.others.met, s.others.need.PrayOrMeditate.n, s.week.jobs.leave.MakeCrafts, next(SITE['ai-overseer/freetime'].watch) == nil
    """)
    assert out == (1, 0, 2, 1, 2, 1, True), out


@test("a cure goes on only while it does better than being left alone, once enough of both are judged")
def _():
    def fr(n, need, on=0, oneed=0):
        return {"friends": {"stays": {"hall": {"n": n, "need": need, "met": need}}, "others": {"n": on, "need": oneed}}}
    c = F.CONFIG
    assert F.worth_it(fr(23, 0, 60, 30), c) and F.worth_it(fr(24, 4), c) and not F.worth_it(fr(24, 2), c)
    assert F.worth_it(fr(24, 4, 23, 23), c), "too few untouched yet"
    assert not F.worth_it(fr(24, 4, 24, 3), c) and F.worth_it(fr(24, 6, 24, 4), c)

    def ft(n, met, on, omet):
        return {"freetime": {"tally": {"n": n, "met": met}, "others": {"n": on, "met": omet}}}
    assert FT.worth_it(ft(30, 6, 30, 4), FT.CONFIG) and not FT.worth_it(ft(30, 4, 30, 4), FT.CONFIG)


@test("the burrow's cure is no trial of the friends' places, and does not end with them")
def _():
    a = {"type": "recreation", "max": 8, "days": 28, "friends": 4, "friend_days": 7, "circle": True}
    book = {"now": {"BeWithFriends/civilians": 45.0}}
    assert not CE.opened(book, a, 0, "recreation", {"ok": True, "added": ["Minkot, Armorer"]}), "in for his spirits"
    assert CE.opened(book, a, 0, "recreation", {"ok": True, "added": ["Minkot, Armorer", "Led, Doctor (for friends)"]})
    m = SimpleNamespace(ext={"health": {"care": {"rest": {"recreation": 10**9}}}})

    def go(rows, **kw):
        s = {"needs": {"stressed": rows}, "society": {"recreation": {"members": 2}}, "dwarves": {"stress": {}}}
        ps, notes = [Proposal("recreation", {**a, **kw}, "x", 4)], []
        FH.care_filter(s, SimpleNamespace(cfg={**PLANNER_CONFIG, "health_on": True}, memory=m, now=10**9 - 1200), ps, notes)
        return [p.action for p in ps]
    low = {"id": 5, "stress": "miserable"}
    assert go([low]) == [{"type": "recreation", "max": 8, "days": 28}], go([low])
    assert go([], soldiers=4) == [{"type": "recreation", "max": 8, "days": 28, "circle": True, "soldiers": 4}], go([], soldiers=4)
    for rows in ([], [{**low, "stress": "very_unhappy"}], [{**low, "squad": True}]):
        assert go(rows)[0].get("release") is True, rows


@test("the ledger: friends missed less is said by the stays judged since, not by a share of the fort")
def _():
    check = next(e for e in HC.EFFECTS if e["action"] == "recreation")["check"]

    def rep(badly, total, **stays):
        return {"needs": {"needs": {"BeWithFriends": {"badly": badly}}}, "dwarves": {"total": total}, "friends": {"stays": {"hall": stays}}}
    a, r = {"type": "recreation"}, {"added": ["Led, Doctor (for friends)"]}
    assert check(rep(50, 80, n=2, need=0), rep(50, 99, n=9, need=0), a, r) is False, "the fort grew: nobody was helped"
    assert check(rep(50, 99, n=2, need=0), rep(50, 99, n=9, need=1), a, r) is True
    assert check(rep(50, 99, n=2), rep(20, 99, n=2), a, r) is None and check(rep(50, 99), rep(20, 99, n=9), a, {"added": ["Minkot, Armorer"]}) is None


def _rests(short, lonely=0, mt=0):
    """Game 6, 28 Sandstone: 5 squads, the short of drink or prayer spread over them, no need else missed by a third."""
    s = W.war_fort(n_squads=5, short=short)
    s["dwarves"]["stress"] = {"content": 80, "fine": 12, "unhappy": 4}
    s["needs"]["needs"] = {"PrayOrMeditate": {"badly": 20, "badly_soldiers": sum(n for _s, n in short)}, "MartialTraining": {"badly": 27, "badly_soldiers": mt}}
    m = W.Memory()
    m.squads_trained = [10, 11, 12, 13, 14]
    out = []
    PL.war_leisure_rule(s, dict(PLANNER_CONFIG, health_on=True, health_soldiers_on=True), out, m)
    return [(p.action["squad_id"], p.reason) for p in out]


@test("prayer missed all over the army, by no squad mostly: the squad most of whom miss it rests; under a fifth nobody does")
def _():
    got = _rests([(9, 2), (9, 5), (9, 3), (9, 2), (7, 1)])
    assert [g[0] for g in got] == [11] and "13 soldiers badly miss drink or prayer, 5 of its" in got[0][1], got
    assert _rests([(9, 1), (9, 1), (9, 1), (9, 1), (7, 0)]) == []
    assert _rests([(9, 2), (9, 5), (9, 3), (9, 2), (7, 1)], mt=14) == [], "more long to train"


finish()
