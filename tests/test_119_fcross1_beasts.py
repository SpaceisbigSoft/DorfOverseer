"""(0.119 cross) The danger rules of 28 Dec together: planner_beast_gate beside the military rules, the alarm, the bait room. Four lanes
made them the same day. Traced for 30 days with the War-hold, Garden fort and Monastery of the night of 28 Dec and a fort of 12:

  * an ettin or a roc near the dwarves that never fought: squads out, the gates open and everybody in the shelter to the end;
  * trolls that had beaten two squads back: two more were sent on the day of rest, by the military rules, past the raised bar;
  * a titan too strong: 30 days of alarm, in which nobody could train or forge what was waited for;
  * a beast the bait room had: "the squads go out at it", and nobody went.

    python tests/test_119_fcross1_beasts.py
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, test  # noqa: E402
_test, harness.test = harness.test, (lambda name, *_a, **_k: (lambda f: f))
_finish, harness.finish = harness.finish, (lambda *a, **k: None)
with contextlib.redirect_stdout(io.StringIO()):
    import test_119_ebeast_gate as E  # noqa: E402
harness.test, harness.finish = _test, _finish
import planner_beast_gate as BG  # noqa: E402
from planner_military_threats import threat_power  # noqa: E402

T, CFG, W, titan, fort = E.T, E.CFG, E.W, E.titan, E.fort
BRIDGE = [{"id": 195, "kind": "bridge"}]


def calm(power):
    f = fort(power)
    f.alert = f.m.ai_alert_raised = False       # (it goes up by the planner's own word: only such a one comes down again)
    return f


def play(f, a, b, foes, told=None, bait=None, ways=None):
    """As the game has it: in reach by foot with a gate open, a door-breaker 20 tiles off "near" either way."""
    if ways:
        for e in f.base["entrances"]["entrances"]:
            e.update(equipment=ways, outer=[], bridges_unworked=[])
    for d in W.quarters(a, b):
        if bait is not None:
            f.base["bait"] = bait(d)
        f.look(d, [dict(t, can_reach_dwarves=None if t.get("flier") else not f.shut) for t in foes])
        for j in BG.journal(f.s, f.m):
            (told if told is not None else []).append((d, j))
    return f


def open_days(f):
    return sum(not shut for _d, _n, _a, shut in f.log) / 4


ROC = dict(kinds=["MegaBeast"], name="Roc", flier=True, trap_avoid=False)
TROLLS = [T.beast(id=8000 + i, great_danger=False, kinds=[], destroyer=True, invader=True, name=f"troll {i}", size=200000) for i in range(5)]


@test("a titan or a roc near the dwarves that never comes to a fight: home after 12 days at most, the gates shut, three days of rest")
def _():
    for foe in (titan(), titan(**ROC)):
        f = play(fort(), 0, 16, [foe])
        assert T.went(f) is not None and T.went(f) <= 1, f.log[:6]
        shut = [d for d, _n, _a, sh in f.log if sh and d > 2]
        assert shut and shut[0] <= 13.5 and sum(1 for d in shut) >= 10, (foe["name"], shut[:3], f.log[-1], BG.record(f.m))


@test("a roc near the dwarves: one word, not two: the squads that go are the squads judged; far off, archers alone")
def _():
    told = []
    f = play(fort(), 0, 3, [titan(**ROC)], told=told)
    assert f.out() == 4 and [j["decision"] for _d, j in told] == ["go"], (f.now(), told)
    far = dict(titan(**ROC), distance_to_nearest_dwarf=90)
    f = play(fort(), 0, 3, [far])
    assert T.went(f) is None and "archers" in BG.record(f.m)["waits"], BG.record(f.m)


@test("beaten back by trolls 20 tiles off behind the raised bridge: nobody is sent on the day of rest, nor under the raised bar after it")
def _():
    need = sum(threat_power(t) for t in TROLLS)
    f = play(fort(need * 3), 0, 1.5, TROLLS)
    assert f.out() >= 2, f.now()
    for q in f.sq:
        q["members"] = 5
        q["power"] = dict(q["power"], armed=5, weapons={"iron": 5}, wounded=1, power=need * 1.4 / 4, melee_power=need * 1.4 / 4)
    f.log = []
    play(f, 1.5, 8, TROLLS)
    r = BG.record(f.m)
    assert r["mode"] == "hold" and r["n"] == 1 and r["bar"] > 1.4, r
    late = [x for x in f.log if x[0] >= 2]
    assert not [x for x in late if "kill" in x[1]] and all(x[3] for x in late), late


@test("a pack of trolls judged at three times: twice their strength goes, not the fewest that make 1.25x")
def _():
    need = sum(threat_power(t) for t in TROLLS)
    f = play(fort(need * 3), 0, 1.5, TROLLS)
    assert f.out() == 3, (f.now(), f.notes[-6:])


@test("a titan too strong before raised bridges: the alarm comes down after days, the gates stay shut, nobody goes; by a hatch it stays up")
def _():
    f = play(calm(30.0), 0, 20, [titan(destroyer=True)], ways=BRIDGE)
    assert T.went(f) is None and all(x[3] for x in f.log), f.log[-1]
    up = sum(al for _d, _n, al, _s in f.log) / 4
    assert up <= 6 and not f.alert, (up, f.log[-1])
    f = play(calm(30.0), 0, 20, [titan(destroyer=True)], ways=[{"id": 5, "kind": "hatch"}])
    assert f.alert and sum(al for _d, _n, al, _s in f.log) / 4 >= 19, f.log[-1]
    fire = titan(destroyer=True, fire_breather=True)
    assert play(calm(30.0), 0, 20, [fire], ways=BRIDGE).alert, "a fire breather: as before"


@test("...and stronger squads by then: the alarm up again first, then they go")
def _():
    f = play(calm(30.0), 0, 10, [titan(destroyer=True)], ways=BRIDGE)
    assert not f.alert
    for q in f.sq:
        q["power"].update(power=40.0, melee_power=40.0)
    f.log = []
    play(f, 10, 13, [titan(destroyer=True)], ways=BRIDGE)
    d = T.went(f)
    assert d is not None and next(x for x, _n, al, _s in f.log if al) <= d and next(x for x, _n, _a, s in f.log if not s) >= d, f.log


@test("the bait room has it: left to that, and said so; three days and it is not in: they go")
def _():
    foe = dict(titan(trap_avoid=False), name="Ettin", kinds=["SemiMegabeast"])

    def bait(_d):
        return {"state": "ready", "stage": "done", "bait": True, "traps": {"planned": 3, "built": 3, "loaded": 3, "full": 0},
                "coming": [{"id": 8000, "name": "Ettin", "d": 20, "way": True, "sees": True, "folk": False}]}
    was = CFG.get("bait_on"), CFG.get("bait_leave_on")
    CFG.update(bait_on=True, bait_leave_on=True, bait_leave_days=3)
    try:
        told = []
        f = play(fort(), 0, 6, [foe], told=told, bait=bait)
    finally:
        CFG.update(bait_on=was[0], bait_leave_on=was[1])
    d = T.went(f)
    assert d is not None and 3 <= d <= 4, (d, f.log[:20])
    assert [j["decision"] for _x, j in told] == ["trap", "go"] and "bait room" in told[0][1]["text"], told


@test("the Monastery, too weak: it waits for stronger squads, not for a rule nobody is there to change")
def _():
    f = fort(30.0)
    f.base["settings"].update(attack_policy="never", preset="Monastery")
    play(f, 0, 2, [titan()])
    assert "better armed squads" in BG.record(f.m)["waits"] and "Rules tab" not in BG.record(f.m)["waits"], BG.record(f.m)


if __name__ == "__main__":
    finish()
