"""(0.114 round 2) Free days and friends' corners: what the second review found.

    python tests/test_114_round2_people.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402
import planner  # noqa: E402,F401
import fort_types as FT  # noqa: E402
import planner_freetime as F  # noqa: E402
import planner_workforce as W  # noqa: E402
from planner_core import PLANNER_CONFIG, Proposal  # noqa: E402
from planner_friends import table  # noqa: E402

CFG = dict(PLANNER_CONFIG, gear_afford_on=True)


def head(name):
    """A neighbour's stand-ins for the game, without its tests."""
    path = ROOT / "tests" / name
    ns = {"__name__": "head", "__file__": str(path)}
    exec(compile(path.read_text(encoding="utf-8").split("\n@test(", 1)[0], str(path), "exec"), ns)  # noqa: S102
    return SimpleNamespace(**ns)


TF, TT = head("test_113_freetime_days.py"), head("test_113_friends_table.py")
SET = "local function set(id, f, k) UNITS[id].status.current_soul.personality.needs[k or 1].focus_level = f end "


@test("a table of looks from before 0.114, reloaded in the running game: the week is told and the next begins")
def _():
    out = TF.world().execute(r"""
      MAN(1, 7, {[1] = -300})
      ENV.LOOKS = {at = NOW - 7 * 1200, groups = {resting = {n = 4, free = 4}}}
      local w = ENV.section().week
      return w and w.days, w and w.resting.free, ENV.LOOKS.at == NOW
    """)
    assert out == (7, 100, True), out


@test("the prayer that ends his free days is told of the free days; a prayer to each of two gods is two")
def _():
    out = TF.world().execute(SET + r"""
      MAN(1, 7, {[1] = -20000}) MAN(2, 7, {[1] = -300})
      table.insert(UNITS[2].status.current_soul.personality.needs, {id = 1, deity_id = 9, focus_level = -500})
      ENV.free_days({most = 1, days = 7, pray = true}) ENV.section()
      NOW = NOW + 1200 set(1, 400) set(2, 400) set(2, 400, 2) ENV.ensure()
      local home = next(SITE['ai-overseer/freetime'].list) == nil
      ENV.section() NOW = NOW + 1200 ENV.section() NOW = NOW + 5 * 1200
      local p = ENV.section().week.prayer
      return home, p.leave and p.leave.prayed, p.resting.prayed
    """)
    assert out == (True, 1, 2), out


@test("another map: its looks begin anew, though its clock is close; a reload of the file alone keeps them")
def _():
    out = TF.world().execute(SET + r"""
      MAN(1, 7, {[1] = -9000}) ENV.section()
      ENV.FEATURE.on_unload('replaced')
      local kept = ENV.LOOKS ~= nil and next(ENV.FAITH) ~= nil
      ENV.FEATURE.on_unload('map')
      NOW = NOW + 1200 set(1, -400) ENV.section()
      return kept, ENV.LOOKS.at == NOW, next(ENV.LOOKS.prayed) == nil
    """)
    assert out == (True, True, True), out
    rt, env = TT.world()
    rt.globals().E = env
    out = rt.execute(r"""
      local F = E or ENV
      F.BASE, F.LAST = {at = 1}, {}
      F.FEATURE.on_unload('replaced') local kept = F.BASE ~= nil
      F.FEATURE.on_unload('map') return kept, F.BASE == nil and F.LAST == nil
    """)
    assert out == (True, True), out


@test("a leave the fort cut short after two days is asked again in three days; one that ran its time in a month")
def _():
    out = TF.world().execute(r"""
      MAN(1, 7, {[1] = -90000})
      ENV.free_days({most = 1, days = 7}) NOW = NOW + 3 * 1200
      ENV.free_days({release = true}) NOW = NOW + 3 * 1200
      local a = ENV.free_days({most = 1, days = 3})
      NOW = NOW + 3 * 1200 ENV.ensure() NOW = NOW + 3 * 1200
      local b = ENV.free_days({most = 1, days = 3})
      return a.ok, a.members, b.ok
    """)
    assert out == (True, 1, False), out


@test("store between the two lines: who is on free days stays, nobody joins them")
def _():
    def ask(drink, away):
        s = {"dwarves": {"total": 100, "adults": 95}, "stocks": {"drink": drink, "prepared_meals": 1200}, "civ_alert": False,
             "others_on_map": {"threats_that_can_reach_dwarves": 0}, "freetime": {"out": [{"id": 5}] * away},
             "needs": {"needs": {"PrayOrMeditate": {"badly_soldiers": 20}}},
             "military": {"squads": [{"id": 1, "members": 10, "routine": "Ready", "orders": 0}]}}
        ps = []
        F.rule(s, SimpleNamespace(cfg=CFG), ps, [])
        return [p.action for p in ps]
    go = {"type": "free_days", "most": 9, "days": 7, "pray": True}
    assert ask(260, 1) == [{**go, "hold": True}] and ask(260, 0) == [], ask(260, 1)
    assert ask(900, 1) == ask(900, 0) == [go] and ask(100, 1) == [{"type": "free_days", "release": True}], ask(900, 1)
    out = TF.world().execute(r"""
      MAN(1, 7, {[1] = -90000}) ENV.free_days({most = 1, days = 7}) MAN(2, 7, {[1] = -90000})
      NOW = NOW + 1200
      local h = ENV.free_days({most = 5, days = 7, hold = true})
      local t = SITE['ai-overseer/freetime'].ticked == NOW
      return h.ok, #h.added, h.members, t, ENV.free_days({most = 5, days = 7}).members
    """)
    assert out == (True, 0, 1, True, 2), out


@test("only soldiers in the friends' corner: it is not drawn anew under them, by either rule")
def _():
    def fort(n):
        s = FT.fort("Garden fort", 60, 5)
        s["dwarves"]["off_work"] = {"burrow": 0, "study": 0, "hospital": 0, "unfit": 0}
        s["society"]["recreation"] = {"members": n, "for_friends": 0, "for_soldiers": n}
        return s
    for n, want in ((3, True), (0, None)):
        ps = [Proposal("recreation", {"type": "recreation", "max": 8, "days": 28}, "r", 4)]
        table(fort(n), CFG, ps, [])
        assert ps[0].action.get("near") is want, (n, ps[0].action)
    s = fort(3)
    s["dwarves"]["off_work"]["unfit"] = 40           # (no place for a civilian)
    ps = [Proposal("recreation", {"type": "recreation", "max": 8, "days": 28, "near": True, "friends": 2, "friend_days": 7}, "r", 4)]
    W.settle(s, CFG, ps, [])
    assert ps and not ps[0].action.get("friends") and ps[0].action.get("near") is True, ps and ps[0].action


if __name__ == "__main__":
    finish()
