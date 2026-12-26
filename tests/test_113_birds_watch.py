"""(0.113 birds) The game's own watch answers birds by the brain's own marks (lua/ai-birds-watch 'wide'), and the alarm
for birds that only fly by comes down once they are gone (brain/planner_fliers.calm).

    python3 tests/test_113_birds_watch.py
"""

from __future__ import annotations

import ast
import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import planner_fliers as F  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

# the made-up game of test_1092_birdwatch, without running its tests
SRC = (ROOT / "tests/test_1092_birdwatch.py").read_text(encoding="utf-8")
NS = {"__file__": str(ROOT / "tests/test_1092_birdwatch.py"), "__name__": "birdwatch"}
_tree = ast.parse(SRC)
_tree.body = [n for n in _tree.body if not (isinstance(n, ast.FunctionDef) and n.name == "_")
              and not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Call) and getattr(n.value.func, "id", "") == "finish")]
with contextlib.redirect_stdout(io.StringIO()):
    exec(compile(_tree, "birdwatch", "exec"), NS)
Game, state = NS["Game"], NS["state"]
CFG = dict(PLANNER_CONFIG)


def flock(g, *xs):
    return [g.bird(20 + i, x) for i, x in enumerate(xs)]


@test("game4: six birds 35 tiles from the civilians outside that then scatter: the alarm within 300 ticks; the watch of 0.112 ('on') is silent")
def _():
    for mode, want in (("on", 0), ("wide", 1)):
        g = Game(mode)
        g.man(1)
        g.W.run(1200)
        bs = flock(g, 135, 135, 136, 137, 138, 134)
        g.W.run(1500)
        assert g.W.alarms == want, (mode, g.W.alarms)
        for i, b in enumerate(bs):
            b.pos.x = 170 + 20 * i
        g.W.run(3300)
        assert g.W.alarms == want and g.gates_as_they_were() and g.rep().errors == 0, (mode, g.rep().error)
    r = g.rep().birds_watch
    assert r.v == 2 and r.mode == "wide" and r.alarm.flock == 6, dict(r)


@test("one bird 28 tiles off: at once in 'wide'; one or two at 45: never; in the brain's rest ('attack') neither one near nor a flock")
def _():
    for mode, xs, want in (("wide", (128,), 1), ("wide", (145,), 0), ("wide", (145, 150), 0), ("wide", (145, 150, 155), 1),
                           ("on", (128,), 0), ("attack", (110, 111, 112, 113), 0), ("off", (101, 102, 103), 0)):
        g = Game(mode)
        g.man(1)
        flock(g, *xs)
        g.W.run(6000)
        assert g.W.alarms == want, (mode, xs, g.W.alarms)


@test("a flock seen by one look only flies by: nothing; soldiers alone outside: nothing")
def _():
    g = Game("wide")
    g.man(1)
    bs = flock(g, 300, 300, 300)
    g.W.run(1300)
    looks = 0
    for k in range(40):                        # (50 ticks a beat, the watch looks every other one: in for one look at a time)
        for b in bs:
            b.pos.x = 150 if k % 4 == 0 else 300
        g.W.run(1400 + 100 * k)
        looks += k % 4 == 0
    assert g.W.alarms == 0 and looks == 10
    g = Game("wide")
    g.man(2, squad=5)
    flock(g, 120, 121, 122)
    g.W.run(5000)
    assert g.W.alarms == 0


@test("a flock that stays at 40 tiles, the alarm lowered every day by the player: one alarm, not one a day")
def _():
    g = Game("wide")
    g.man(1)
    flock(g, 140, 141, 142, 143)
    for d in range(12):
        g.W.run(2000 + 1200 * d)
        g.lower()
    assert g.W.alarms == 1, g.W.alarms


@test("(round 2) a flock told, all birds gone for days, another flock at 45 tiles: a second alarm; back within the day: none")
def _():
    for back, want in ((6000, 2), (2400, 1)):
        g = Game("wide")
        g.man(1)
        bs = flock(g, 140, 141, 142)
        g.W.run(1500)
        assert g.W.alarms == 1
        g.lower()
        g.W.run(2000)
        for b in bs:
            b.agitated = False              # (none on the map any more)
        g.W.run(back)
        for i in range(3):
            g.bird(40 + i, 145 + i)
        g.W.run(back + 1000)
        assert g.W.alarms == want, (back, g.W.alarms)


@test("0.112 lowers the alarm the day its bird is dead: another of the flock near a civilian sounds it at once, and not when that one lives")
def _():
    for dead, want in ((True, 2), (False, 1)):
        g = Game("wide")
        g.man(1)
        a, b = flock(g, 110, 200)
        g.W.run(1300)
        assert g.W.alarms == 1
        g.W.run(1800)
        a.isDead = dead
        g.lower()
        b.pos.x = 112
        g.W.run(2100)
        assert g.W.alarms == want, (dead, g.W.alarms)


@test("the brain asks for 'wide' of a game side that knows it, 'on' of an older one or switched off, 'attack' in its rest")
def _():
    s = state(1000)
    assert F.watch_mode(s, Memory(), CFG) == "on"
    s["arrivals"]["birds_watch"] = {"v": 2}
    assert F.watch_mode(s, Memory(), CFG) == "wide"
    assert F.watch_mode(s, Memory(), dict(CFG, wild_fliers_watch_on=False)) == "on"
    m = Memory()
    m.alarm_gov = {"fliers": {"rest": {"since": 1, "till": 2}}}
    assert F.watch_mode(s, m, CFG) == "attack"


@test("a bird that flew by: let go a day after it left the 60 tiles, not three quiet days later; one about or that killed is not")
def _():
    m = Memory()
    m.ai_alert_raised = True
    got = {}
    for t in range(1000, 5000, 600):
        d = 25 if t < 2000 else 120
        s = state(t, d=d)
        F.note(s, m, CFG)
        got[t] = (F.calm(s, CFG, False, ["9"]), F.calm(s, dict(CFG, wild_fliers_watch_on=False), False, ["9"]))
    assert not any(new for t, (new, _) in got.items() if t < 2800) and all(new == ["9"] for t, (new, _) in got.items() if t >= 3000), got
    assert not any(old for _, old in got.values())
    m.alarm_gov["fliers"]["kills"] = {"9": m.alarm_gov["fliers"]["at"]}
    s = state(5000, d=120)
    F.note(s, m, CFG)
    assert F.calm(s, CFG, False, ["9"]) == []


@test("the scene tells where the birds were, look by look, up to the alarm")
def _():
    from scenario_orders import _where
    rows = [{"t": 100, "near": 35, "within": 6, "alarm": False}, {"t": 200, "near": None, "within": 0, "alarm": False},
            {"t": 300, "near": 12, "within": 1, "alarm": True}, {"t": 400, "near": 3, "within": 1, "alarm": True}]
    assert _where({"looks": rows}) == "100: 35/6, 200: -/0, 300: 12/1!", _where({"looks": rows})
    assert _where({}) == "not written"


finish()
