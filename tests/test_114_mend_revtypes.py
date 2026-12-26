"""(0.114 mend rev-types) The guard, the floor of workers, friends and free days do not undo each other, by fort type.

    python tests/test_114_mend_revtypes.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402
import planner  # noqa: E402,F401
import features  # noqa: E402

features.load()
import fort_types as FT  # noqa: E402
import planner_army_size as AS  # noqa: E402
import planner_freetime as F  # noqa: E402
import planner_workforce as W  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory, Proposal  # noqa: E402
from planner_friends import table  # noqa: E402
from planner_military_squads import civilian_cap, soldiers_wanted  # noqa: E402

CFG = dict(PLANNER_CONFIG, gear_afford_on=True)


def head(name):
    """A neighbour's stand-ins for the game, without its tests."""
    path = ROOT / "tests" / name
    ns = {"__name__": "head", "__file__": str(path)}
    exec(compile(path.read_text(encoding="utf-8").split("\n@test(", 1)[0], str(path), "exec"), ns)
    return SimpleNamespace(**ns)


TF, TT = head("test_113_freetime_days.py"), head("test_113_friends_table.py")


def fort(preset, adults, soldiers, friends=0, **off):
    s = FT.fort(preset, adults, soldiers)
    s["dwarves"]["off_work"] = {"burrow": 0, "study": 0, "hospital": 0, "unfit": 0, **off}
    s["society"]["recreation"] = {"members": off.get("burrow", 0), "for_friends": friends}
    return s


@test("a guard of 3 stands in every type from 15 adults on, however many are at the cure; the bigger army still gives way")
def _():
    for p in ("War-hold", "Garden fort", "Monastery"):
        for n in (15, 16, 17, 20, 22):
            for off in (0, 4, 10):
                s = fort(p, n, 3, burrow=off)
                assert soldiers_wanted(s, s["dwarves"]["total"], CFG, False, Memory()) >= 3, (p, n, off)
    s = fort("War-hold", 60, 32, burrow=10)
    assert soldiers_wanted(s, 62, CFG, False, Memory()) == civilian_cap(s, CFG) == 28
    assert soldiers_wanted(fort("Garden fort", 7, 0), 7, CFG, False, Memory()) == 0
    # five weeks of four at the cure: nobody of the three goes home
    m = Memory()
    for day in range(36):
        s = fort("Garden fort", 16, 3, burrow=4)
        s["date"]["tick"] = 50000 + day * 1200
        q = [{"id": 1, "members": 3, "size": 10, "leader": True, "ai_uniform": "x"}]
        _lo, hi = AS.held_numbers(s, m, CFG, soldiers_wanted(s, 17, CFG, False, m), {}, civilian_cap(s, CFG))
        ps = []
        AS.army_trim(s, m, CFG, 3, hi, q, s["military"], -30, {}, False, False, ps, [])
        assert not ps, (day, ps[0].action)


def settled(s, **action):
    p = Proposal("recreation", {"type": "recreation", "max": 8, "days": 28, "near": True, **action}, "r", 4)
    ps = [p]
    W.settle(s, CFG, ps, [])
    return ps[0].action if ps else {}


@test("a day's patients send no friend back to work, but take no new one in; who stays off work does")
def _():
    # 16 adults of a Garden fort: 3 soldiers, a floor of 10
    base = settled(fort("Garden fort", 16, 3, friends=1, burrow=1), friends=1)
    assert "friends_most" not in base and base["friends"] == 1, base
    sick = settled(fort("Garden fort", 16, 3, friends=1, burrow=1, hospital=3), friends=1)
    assert "friends_most" not in sick and not sick.get("friends"), sick
    cure = settled(fort("Garden fort", 16, 3, friends=1, burrow=4, unfit=1), friends=1)
    assert cure["friends_most"] == 0, cure


@test("a very unhappy child takes no friend's place: the burrow takes none")
def _():
    s = fort("Garden fort", 16, 3)
    s["needs"]["stressed"] = [{"id": i, "stress": "very_unhappy", "child": True} for i in range(4)]
    assert settled(s, friends=1)["friends"] == 1
    for x in s["needs"]["stressed"]:
        x["child"] = False
    assert not settled(s, friends=1).get("friends")


@test("friends inside keep their corner when fewer are lonely than the rule asks")
def _():
    def near(members, **kw):
        s = fort("Garden fort", 60, 5, friends=members, burrow=members)
        s.update(kw)
        ps = [Proposal("recreation", {"type": "recreation", "max": 8, "days": 28}, "r", 4)]
        table(s, CFG, ps, [])
        return ps[0].action.get("near")
    assert near(3) is True and near(0) is None
    assert near(3, friends={"stays": {"close": {"n": 30, "met": 0, "need": 0}}}) is None       # (given up)


@test("free days: begun with half as much again in store, called back only at the urgent line")
def _():
    def why(per, away):
        s = {"dwarves": {"total": 100}, "stocks": {"drink": per * 100, "prepared_meals": 900}, "civ_alert": False, "date": {"year": 1, "tick": 0},
             "others_on_map": {"threats_that_can_reach_dwarves": 0}, "freetime": {"out": [{}] * away}}
        ps = []
        F.rule(s, SimpleNamespace(cfg=CFG), ps, [])
        assert bool(ps) == bool(away and F.hindrance(s, CFG, away)), (per, away)
        return F.hindrance(s, CFG, away)
    assert why(2.9, 0) and not why(3.1, 0) and not why(2.9, 4) and why(1.9, 4)


@test("a leave or a stay the fort cut short is no failure of the cure; one that ran its week is")
def _():
    out = TF.world().execute(r"""
      MAN(1, 7, {[1] = -90000}) MAN(2, 7, {[1] = -90000})
      local o = {}
      local function n() return (SITE['ai-overseer/freetime'].tally or {}).n or 0 end
      ENV.free_days({most = 2, days = 7}) NOW = NOW + 3 * 1200
      ENV.free_days({release = true}) o[1] = n()
      NOW = NOW + 40 * 1200
      ENV.free_days({most = 2, days = 7}) NOW = NOW + 3 * 1200
      SQ[7].cur_routine_idx = 0 ENV.ensure() SQ[7].cur_routine_idx = 1 o[2] = n()
      NOW = NOW + 40 * 1200
      for _ = 1, 4 do ENV.free_days({most = 2, days = 7}) NOW = NOW + 2 * 1200 end
      ENV.free_days({most = 2, days = 7}) o[3] = n()
      return table.concat(o, ' ')
    """)
    assert out == "0 0 2", out
    rt, _env = TT.world()
    out = rt.execute(r"""
      DWARF(1) LONELY(1)
      local o = {}
      for i, why in ipairs({'release', 'needed at work', 'no drink', 'all out', 'none', 'time'}) do
        local d = {days = 28, stays = {['1'] = {at = NOW - 5 * 1200, met = 1, talks = 1, friends = 0, place = 'close'}}}
        ENV.left(d, '1', UNITS[1], NOW, why ~= 'none' and why or nil)
        o[i] = d.tally and d.tally.close.n or 0
      end
      return table.concat(o, ' ')
    """)
    assert out == "0 0 0 0 0 1", out


if __name__ == "__main__":
    finish()
