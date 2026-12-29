"""(0.119) A great beast, a building destroyer or a flier at the SHUT gate: the squads go out only when food or drink is completely
gone (the owner, 27 Dec), then every fit squad together, whatever the odds; and what comes after.
Game days through the real planner, orders persisting (the fake fort of test_1095_siege_wait), the store's numbers in the report.

    python tests/test_119_lastout_beast.py
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import harness  # noqa: E402
_keep = {k: (v.copy() if hasattr(v, "copy") else v) for k, v in vars(harness).items() if isinstance(v, (int, list, dict))}
with contextlib.redirect_stdout(io.StringIO()):
    import test_1095_siege_wait as W  # noqa: E402
for _k, _v in _keep.items():
    setattr(harness, _k, _v)
import actuator_claims  # noqa: E402
import planner_lastout as LO  # noqa: E402
import planner_matchup as PM  # noqa: E402
from planner_core import abs_tick as PA_NOW  # noqa: E402
from planner_core_fort import ALL_FOOD  # noqa: E402

SC, CFG, DAY = W.SC, W.CFG, W.DAY
CFG["beastgate_on"] = False      # (a troll they can beat is gone out at at once: planner_beast_gate, tests/test_119_ebeast_gate.py)
FULL = {"drink": 400, "food": 400}
DRY = {"drink": 0, "food": 400}


def beast(dist=20, reach=False, **kw):
    t = dict(SC.army(1, dist, reach=reach)[0], id=8000, name="the titan", invader=False, great_danger=True, kinds=["Titan"], size=20000000)
    return dict(t, **kw)


class Fort(W.Siege):
    """W.Siege whose report also has the store, the wells and the errors, and whose gate the planner itself opens and shuts."""

    def __init__(self, power=12.0, **kw):
        super().__init__(power, **kw)
        self.shut, self.alert, self.store, self.wells, self.zones, self.err = True, True, dict(FULL), 0, {}, {}
        self.m.ai_alert_raised, self.log = True, []

    def look(self, day, rows, **store):
        self.store = dict(self.store, **store)
        make = SC.at

        def at(*a, **kw):
            s = make(*a, **kw)
            s["stocks"].update({k: 0 for k in ALL_FOOD}, drink=self.store["drink"])
            s["stocks"][ALL_FOOD[0]] = self.store["food"]
            s["buildings"].setdefault("other", {})["Well"] = self.wells
            s["buildings"]["zones"] = dict(self.zones)
            for k, v in self.err.items():
                s[k] = {"error": v}
            return s
        turn = SC.cycle

        def cycle(s, m):
            s["entrances"]["armed"] = self.shut          # (the watcher stands down once open_gates went)
            return turn(s, m)
        SC.at, SC.cycle = at, cycle
        try:
            self.cycle(day, rows, shut=self.shut)
        finally:
            SC.at, SC.cycle = make, turn
        for p in self.chosen:
            t = p.action["type"]
            if t == "open_gates":
                assert p.action.get("at_once") is True or not LO.targets(self.m), "nobody pulls a lever from the shelter"
                self.shut = False
            elif t in ("arm_gates", "close_threatened_gates"):
                self.shut = True
        self.log.append((day, self.now(), self.alert, self.shut))
        return self

    def days(self, a, b, rows, **store):
        for d in W.quarters(a, b):
            self.look(d, rows(d) if callable(rows) else rows, **store)
        return self


def went(f):
    return next((d for d, now, _a, _s in f.log if "kill" in now), None)


@test("gathering to go out at it on their third day in the shelter: nobody is sent off to eat for two days; without that fight they are")
def _():
    import copy
    import planner_army as PA
    f = Fort()
    f.look(0, [beast()], **DRY)
    for going in (True, False):
        s, m = copy.deepcopy(f.s if hasattr(f, "s") else SC.at(0, [beast()])), f.m
        s["others_on_map"]["threats"], s["civ_alert"] = [], True
        for q in s["military"]["squads"]:
            q.update(sheltering=True, parched=1)
        m.shelter_since = {str(q["id"]): PA_NOW(s) - 4 * DAY for q in s["military"]["squads"]}
        m.shelter_rest = {}
        m.holdfast = {"lastout": {"on": PA_NOW(s), "ids": [8000]}} if going else {}
        out = []
        PA._shelter_squads_rule(s, m, CFG, out, [])
        assert bool([p for p in out if p.rule == "squad_recall"]) is not going, (going, out)


@test("food and drink in store: nobody goes out in 30 days, the shelter short, the mood bad or not")
def _():
    f = Fort().days(0, 10, [beast()])
    f.m.shelter_supply = dict(W.DRY, tick=1)
    f.days(10, 30, [beast()])
    assert went(f) is None and f.shut, f.log[-1]


@test("no drink at all: every squad goes together at hopeless odds, the alarm up, the gates open behind them")
def _():
    for foe in (beast(), beast(great_danger=False, kinds=[], destroyer=True, invader=True, name="troll", size=200000),
                beast(flier=True, name="the roc"), beast(fire_breather=True, name="the dragon")):
        f = Fort(power=2.0).days(0, 2, [foe]).days(2, 6, [foe], **DRY)
        d = went(f)
        assert d is not None and 2.5 <= d <= 3.5, (foe["name"], d, f.notes[-6:])
        end = f.log[-1]
        assert end[1] == ["kill"] * 4 and end[2] is True and end[3] is False, (foe["name"], end, f.notes[-6:])
        assert all(q["kill"] == [8000] for q in f.sq)


@test("no food at all, drink in plenty: they go too")
def _():
    assert went(Fort().days(0, 1, [beast()]).days(1, 4, [beast()], drink=400, food=0)) is not None


@test("one drink left, a well that gives water, a water zone, or the stocks not read: they stay")
def _():
    one = Fort().days(0, 6, [beast()], drink=1)
    well, zone, bad, part = Fort(), Fort(), Fort(), Fort()
    well.wells, zone.zones = 1, {"WaterSource": 1}
    bad.err = {"stocks": "x"}
    part.err = {"buildings": "x"}
    for f in (one, well, zone, bad, part):
        f.store["drink"] = 1 if f is one else 0
        f.days(6, 12, [beast()])
        assert went(f) is None and f.shut, (f.log[-1], f.notes[-4:])


@test("dry for a moment (a drink brewed before half a day is up): they stay, and the half day is counted anew")
def _():
    f = Fort().look(0, [beast()])
    for n in range(12):
        f.look(0.25 + n / 4, [beast()], drink=0 if n % 2 == 0 else 1)
    assert went(f) is None, f.log


@test("out, and one meal or drink comes in: not called back; stores back but the beast near: not; stores back and it far: back")
def _():
    f = Fort().days(0, 1, [beast()]).days(1, 3, [beast()], **DRY)
    assert f.out() == 4
    f.days(3, 5, [beast(reach=True)], drink=3)
    assert f.out() == 4 and not f.shut, f.log[-3:]
    f.days(5, 6, [beast(reach=True)], drink=400)
    assert f.out() == 4, f.log[-3:]
    f.days(6, 7, [beast(dist=90, reach=True)])
    assert f.out() == 0, (f.log[-4:], f.notes[-5:])


@test("back home and dry again: out no sooner than a day after")
def _():
    f = Fort().days(0, 1, [beast()]).days(1, 3, [beast()], **DRY).days(3, 4.5, [beast(dist=90)], **FULL)
    assert f.out() == 0
    home = next(d for d, now, _a, _s in f.log if d > 3 and "kill" not in now)
    f.shut = True
    f.log = []
    f.days(4.5, 8, [beast()], **DRY)
    assert went(f) is not None and went(f) - home >= 1, (home, f.log)


@test("once out the squads are not called back for their losses, nor when the beast comes in by the open gate")
def _():
    f = Fort().days(0, 1, [beast()]).days(1, 3, [beast()], **DRY)
    for q in f.sq[:2]:
        q["members"] = 5
        q["power"] = dict(q["power"], armed=5, wounded=1, weapons={"iron": 5})
    f.days(3, 4, [beast(reach=True)])
    assert f.out() == 4, (f.now(), f.notes[-5:])
    f.days(4, 5, [beast(reach=True, dist=3, in_fort=True)])
    assert f.out() == 4 and not f.shut, (f.log[-1], f.notes[-5:])


@test("the thirsty go as well, for there is nothing to drink; the unarmed, the badly hurt, the trainees and the player's squad stay")
def _():
    f = Fort(dry=0.5).days(0, 1, [beast()])
    f.days(1, 4, [beast()], **DRY)
    assert f.out() == 4, (f.now(), f.notes[-5:])
    f = Fort().days(0, 1, [beast()])
    s = f.s
    qs = s["military"]["squads"]
    qs[0]["power"] = dict(qs[0]["power"], armed=0, weapons={}, in_hand=0)
    qs[1]["power"] = dict(qs[1]["power"], wounded=9)
    qs[2]["training"] = True
    assert [q["id"] for q in LO.fit(s, CFG, [8000])] == [14]
    qs[3].update(orders=1, ai_orders=0)
    assert LO.fit(s, CFG, [8000]) == []


@test("a lone troll a strong fort beats many times over: all of them go too, not as few as are enough; and no thirsty squad has to drink first")
def _():
    troll = beast(90, great_danger=False, kinds=[], destroyer=True, invader=True, name="troll", size=60000)
    f = Fort(power=200.0).days(0, 1, [troll]).days(1, 4, [troll], **DRY)
    assert f.out() == 4, (f.now(), f.notes[-4:])
    from planner_core import Proposal
    from planner_squad_owner import MUSTER_WHAT, rest_filter
    f.s["military"]["squads"][0]["parched"] = 4
    ask = lambda last: rest_filter(f.s, {}, CFG, ps := [Proposal("squad_attack", {"type": "squad_station", "squad_id": 11, "x": 1, "y": 1,  # noqa: E731
                                                                                 "z": 1, "what": MUSTER_WHAT}, "x", 0)], [], last=last) or len(ps)
    assert ask(True) == 1 and ask(False) == 0


@test("the alarm down when the store runs out: it goes up first, and no gate opens before")
def _():
    f = Fort().days(0, 1, [beast()])
    f.alert = f.m.ai_alert_raised = False
    f.m.alarm_gov = {}
    f.days(1, 5, [beast()], **DRY)
    first_open = next(d for d, _n, _a, s in f.log if not s)
    assert went(f) is not None and all(a for d, _n, a, _s in f.log if d >= went(f)) and first_open >= went(f), f.log


@test("archers are named first at a flier or a breather")
def _():
    f = Fort()
    f.sq[3]["ai_uniform"] = "crossbow"
    f.sq[3]["power"] = dict(f.sq[3]["power"], ranged_power=12.0, ranged=10)
    f.days(0, 1, [beast()])
    for foe, first in ((beast(flier=True), 14), (beast(), 11)):
        f.m.holdfast["lastout"] = {"on": 1, "why": "x", "ids": [8000]}
        s = dict(f.s, others_on_map={"threats": [foe]}, civ_alert=True)
        got = [p for p in LO.rule(s, f.m, CFG, [], []) if p.action["type"] == "squad_orders"]
        assert len(got) == 4 and got[0].action["squad_id"] == first, [p.action for p in got]


@test("an ordinary army at the shut gate: as before (the shelter short: they sortie); trolls in it, held off: out when dry")
def _():
    f = Fort().days(0, 2, SC.army(30, 8, reach=False))
    f.m.shelter_supply = dict(W.DRY, tick=1)
    f.days(2, 4, SC.army(30, 8, reach=False))
    assert f.out() == 4 and "lastout" not in f.m.holdfast, (f.now(), f.notes[-4:])
    army = SC.army(30, 8, reach=False)
    army[0].update(destroyer=True, name="troll")
    f = Fort().days(0, 2, army)
    f.m.shelter_supply = dict(W.DRY, tick=1)
    f.days(2, 6, army)
    assert went(f) is None
    f.days(6, 9, army, **DRY)
    assert f.out() == 4, (f.now(), f.notes[-4:])


def both(rows, power=12.0, then=None, a=2, b=6):
    """The same days with the switch on and off: [(fort, its log)]."""
    got = []
    for sw in (True, False):
        CFG["lastout_on"] = sw
        try:
            f = Fort(power=power).days(0, a, rows)
            then(f)
            got.append(f.days(a, b, rows))
        finally:
            CFG["lastout_on"] = True
    return got


def short(f):
    f.m.shelter_supply = dict(W.DRY, tick=1)


def dry(f):
    f.store.update(DRY)


def with_trolls(n=30, reach=True):
    rows = SC.army(n + 2, 40, reach=reach)
    for t in rows[:2]:
        t.update(destroyer=True, name="troll")
    return rows


@test("an army with two trolls, or led by a titan, able to reach: the shelter short or the fort dry, as before, switch on or off")
def _():
    led = [beast(40, reach=True, size=100000)] + SC.army(30, 40)
    for rows in (with_trolls(), led):
        for then in (short, dry):
            on, off = both(rows, then=then)
            assert went(off) is not None and went(off) >= 2, (then.__name__, off.log[-3:], off.notes[-4:])
            assert on.log == off.log and not LO.targets(on.m), (then.__name__, on.log[-6:], off.log[-6:])


@test("that army called too strong to go out at (siege_army_off), the shelter short: the wait ends as before")
def _():
    led = [beast(40, reach=True, size=100000)] + SC.army(30, 40)
    on, off = both(led, then=short, b=2.5)
    for f in (on, off):
        f.m.holdfast["siege"] = {"since": 0, "last": f.s["date"]["tick"], "unhappy": 0.0, "army": {"on": False, "t": 0}}
        f.s["entrances"]["entrances"][0]["closed"] = True
        assert PM.siege_army_off(f.m)
        assert "food" in PM.all_out(f.s, f.m, CFG, 0.3, [t["id"] for t in led])
        f.m.shelter_supply = {}
        f.m.holdfast["siege"].pop("worn", None)


@test("one troll alone, or with two goblins: the shelter short, they stay; dry, they go")
def _():
    for rows in (with_trolls(0)[:1], with_trolls(2)[1:]):
        rows = [dict(t, can_reach_dwarves=False, distance_to_nearest_dwarf=90) for t in rows]
        f = Fort().days(0, 2, rows)
        short(f)
        assert went(f.days(2, 6, rows)) is None, (f.log[-1], f.notes[-3:])
        near = dict(f.s["others_on_map"], threats=[dict(t, can_reach_dwarves=True) for t in rows])
        f.m.holdfast["siege"] = {"since": 0, "last": f.s["date"]["tick"], "unhappy": 0.0}
        assert PM.all_out(dict(f.s, others_on_map=near), f.m, CFG, 0.5, [t["id"] for t in rows]) == ""
        f.m.holdfast.pop("siege")
        assert went(f.days(6, 9, rows, **DRY)) is not None and f.out() == 4, (f.log[-1], f.notes[-3:])


@test("the wait's other reasons: none at a beast behind the shut gate, all of them at an army or with the gate open")
def _():
    f = Fort().days(0, 6, [beast(reach=True)])
    f.m.shelter_supply = dict(W.DRY, tick=1)
    f.m.holdfast["siege"] = {"since": 0, "last": f.s["date"]["tick"], "unhappy": 0.0}
    assert PM.all_out(f.s, f.m, CFG, 3.0, [8000]) == ""
    f.s["entrances"]["entrances"][0]["closed"] = False
    assert "food" in PM.all_out(f.s, f.m, CFG, 3.0, [8000])


@test("switched off, or never attack on the Rules tab: nobody goes")
def _():
    CFG["lastout_on"] = False
    try:
        assert went(Fort().days(0, 1, [beast()]).days(1, 5, [beast()], **DRY)) is None
    finally:
        CFG["lastout_on"] = True
    f = Fort()
    f.base["settings"]["attack_policy"] = "never"
    assert went(f.days(0, 1, [beast()]).days(1, 5, [beast()], **DRY)) is None


finish()
