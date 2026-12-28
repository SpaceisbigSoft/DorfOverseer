"""(0.109.1 birds) Agitated birds and the alarm (brain/planner_fliers.py), and one ambusher gone to
ground (features/f_alarm._lone_gone). The night of 24 Dec: 17 citizens dead of agitated giant birds,
12 with the alarm down.

    python3 tests/test_1092_birdalarm.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import alarm_year as Y  # noqa: E402  (puts brain/ on the path)
from harness import finish, test  # noqa: E402

import planner_alarm_held as H  # noqa: E402
import planner_fliers as F  # noqa: E402
from features import f_alarm  # noqa: E402
from planner import Memory, PLANNER_CONFIG, note_cycle, plan  # noqa: E402
from planner_core import TICKS_PER_DAY, held_off_threats, reachable_threats  # noqa: E402

CFG = dict(PLANNER_CONFIG)
OFF = dict(CFG, wild_fliers_on=False)


def bird(i, d, reach=None, name="Agitated Giant Cardinal", **kw):
    return dict({"id": i, "name": name, "animal": True, "agitated": True, "flier": True, "layer": "upper_levels", "size": 20000,
                 "can_reach_dwarves": reach, "distance_to_nearest_dwarf": d, "levels_from_nearest_dwarf": 0, "hostile": True}, **kw)


def goblin(i, d, reach, **kw):
    return dict({"id": i, "name": "Goblin", "invader": True, "layer": "upper_levels", "size": 6000, "can_reach_dwarves": reach,
                 "distance_to_nearest_dwarf": d, "levels_from_nearest_dwarf": 0, "pos": {"x": 1, "y": 1, "z": 170}}, **kw)


def fort(rows, day=0, up=False, armed=False, out=0, burrow=True):
    s = Y.base(30)
    y, t = divmod((100 + day) * TICKS_PER_DAY, 336 * TICKS_PER_DAY)
    s["date"].update(year=260 + y, tick=int(t))
    s["wall_time"] = 1e6 + day * 12.5
    s["others_on_map"].update(threats=rows, threats_that_can_reach_dwarves=sum(r["can_reach_dwarves"] is True for r in rows))
    s["civ_alert"], s["civ_alert_shelter"] = up, "ai"
    s["entrances"].update(armed=armed, citizens_outside=out, scanned_tick=int(t))
    s["hunt"], s["field_watch"] = {"targets": []}, {"wild": []}
    s["near_gates"] = {"on": False, "radius": 25, "members": 0, "gates": 1, "far": [], "far_total": 0} if burrow else {}
    return s


def look(s, m=None, cfg=CFG):
    m = m or Memory()
    F.note(s, m, cfg)
    return sorted(i for i in reachable_threats(s, {}, cfg)), m


@test("a bird in the air within 30 tiles counts, alone too; one far off, walled apart, or as small as a raven does not; "
      "switched off, none does")
def _():
    assert look(fort([bird(1, 29)]))[0] == [1]
    assert look(fort([bird(1, 45), bird(2, 29, False), bird(3, 5, size=127)]))[0] == []
    assert look(fort([bird(1, 29)]), cfg=OFF)[0] == []


@test("perched far off or in the air, three of them are the same birds: no alarm at 110 tiles, one within 60")
def _():
    assert look(fort([bird(i, 111, True) for i in (1, 2, 3, 4)]))[0] == []
    assert look(fort([bird(i, 55) for i in (1, 2, 3)]))[0] == [1, 2, 3]
    assert look(fort([bird(i, 111, True) for i in (1, 2, 3, 4)]), cfg=OFF)[0] == [1, 2, 3, 4]


@test("one that has killed counts at once, however far; three days on only within 60 tiles; one known by its own name within 60")
def _():
    s, m = fort([bird(7, 100)]), Memory()
    F.note_kills(s, m, [{"kind": "death", "own_civ": True, "animal": False, "killer_id": 7, "killer_kind": "animal"}])
    assert look(s, m)[0] == [7]
    assert look(fort([bird(7, 100)], 5), m)[0] == [] and look(fort([bird(7, 58)], 6), m)[0] == [7]
    assert look(fort([bird(8, 58, name='Kithang "Scarcered", Agitated Giant Sparrow')]))[0] == [8]
    m = look(fort([bird(9, 100)]))[1]
    assert look(fort([bird(9, 100, name='Kithang "Scarcered", Agitated Giant Sparrow')], 1), m)[0] == [9]


@test("two marks and a hold: it counts from 30 tiles, on at 50, and a day after it has gone past 60; not again at 50")
def _():
    m, got = Memory(), []
    for day, d in enumerate((50, 28, 50, 59, 70, 80, 50, 28)):
        got.append(bool(look(fort([bird(1, d)], day), m)[0]))
    assert got == [False, True, True, True, False, False, False, True], got


@test("five days of alarm for birds that stay, then work near the gates; up again after the rest, or for one that kills; no "
      "burrow: 28 days")
def _():
    old = dict(CFG, wild_fliers_in_on=False)

    def run(days, burrow=True, kill=None, cfg=old):
        m, on = Memory(), []
        m.ai_alert_raised = True
        for d in range(days):
            s = fort([bird(1, 10)], d, up=not on or on[-1], burrow=burrow)
            if d == kill:
                F.note_kills(s, m, [{"kind": "death", "own_civ": True, "killer_id": 1, "killer_kind": "animal"}])
            on.append(bool(look(s, m, cfg)[0]))
            if not on[-1]:
                assert F.work_near(s, m, cfg)
        return on
    on = run(20)
    assert on == [True] * 5 + [False] * 10 + [True] * 5, on
    assert run(12, kill=8)[7:9] == [False, True]
    # (0.119) the first day only; the other four the civilians are kept in without it (test_119_nalarm_days)
    assert run(20, cfg=CFG) == [True] + [False] * 10 + [True] + [False] * 8 and run(8, kill=4, cfg=CFG)[3:6] == [False, True, False]
    assert run(28, burrow=False) == [True] * 28 and not run(30, burrow=False)[28]


@test("held off: one goblin at the shut gate with birds overhead is not all held off; with them far away he is; switched off "
      "the birds aren't seen")
def _():
    for d, want in ((10, []), (50, []), (120, [1])):
        s = fort([goblin(1, 40, False), bird(2, d)], up=True, armed=True)
        look(s)
        assert [t["id"] for t in H.held_rows(s, CFG)] == want, d
        assert [t["id"] for t in H.held_rows(s, CFG, True)] == want, d
    s = fort([goblin(1, 40, False), bird(2, 50)], up=True, armed=True)
    look(s, cfg=OFF)
    assert len(H.held_rows(s, OFF)) == 1


def gates(rows, armed, m=None, day=0, cfg=CFG, **kw):
    m = m or Memory()
    s = fort(rows, day, armed=armed, **kw)
    note_cycle(s, m, cfg)
    return [p.action["type"] for p in plan(s, m, cfg)[0] if p.rule == "gates"], m


@test("no gate shut for birds alone; for a goblin or a titan with them yes; armed for a goblin now gone, opened after the quiet days")
def _():
    assert gates([bird(1, 10)], False)[0] == [] and gates([bird(i, 10, True) for i in (1, 2, 3)], False)[0] == []
    assert gates([bird(i, 10, True) for i in (1, 2, 3)], False, cfg=OFF)[0] == ["arm_gates"]
    assert gates([bird(1, 10), goblin(2, 40, True), goblin(3, 40, True), goblin(4, 40, True)], False)[0] == ["arm_gates"]
    titan = dict(bird(5, 10, None, "Titan"), animal=None, agitated=None, great_danger=True, kinds=["Titan"], size=9000000)
    assert "arm_gates" in gates([titan], False)[0]
    m = gates([bird(1, 10), goblin(2, 40, True)], True, up=True)[1]
    assert gates([bird(1, 10)], True, m, 1, up=True)[0] == [] and gates([bird(1, 10)], True, m, 4, up=True)[0] == ["open_gates"]


@test("the alarm never calls a bird about gone (B 08:48: 'gone (Agitated Giant Cardinal here ...)'); one far off it does")
def _():
    m = Memory()
    m.ai_alert_raised, m.quiet_cycles, m.last_threat_tick = True, 9, 1
    up = {"foes": {"1": ["Cardinal", "here"]}, "wild": ["1"]}
    s = fort([bird(1, 45)], up=True)
    look(s, m)
    assert f_alarm._calm(s, up, m, CFG) == [] and f_alarm._calm(s, up, m, OFF) == ["1"]
    s = fort([bird(1, 90)], 3, up=True)
    look(s, m)
    assert "1" in f_alarm._calm(s, up, m, CFG)


def ambusher(cfg=CFG, **kw):
    w = Y.World(30, "ambusher", 30, cfg=cfg, **kw)
    w.run()
    assert not getattr(w, "fails", None), w.fails
    return w.log


@test("one ambusher spotted who hides again: the alarm down two days after he was last seen (F: 10.5); switched off, long after")
def _():
    log = ambusher()
    assert log[0] == (10, True) and log[1][0] <= 14 and len(log) == 2, log
    old = ambusher(dict(CFG, alarm_lone_on=False))
    assert old[1][0] >= 19, old


@test("bird folk are judged as the birds: far off they hold nothing, near they count")
def _():
    s = fort([bird(1, 111, animal=None, size=4000)], up=True, armed=True)
    assert look(s)[0] == [] and held_off_threats(s) == []
    assert look(fort([bird(1, 20, animal=None, size=4000)]))[0] == [1]


finish()
