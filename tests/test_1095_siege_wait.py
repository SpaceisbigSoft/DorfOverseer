"""(0.109.5) A siege at bad odds: the squads hold the gate till drink, food or the mood fails, not till day 4.
Thirty days through the real planner, orders persisting (the fake fort of test_1094_review_squads).
python3 tests/test_1095_siege_wait.py"""
from __future__ import annotations

import copy
import sys

from harness import ROOT, finish, test

sys.path.insert(0, str(ROOT / "brain"))
import actuator_claims  # noqa: E402
import planner_matchup as PM  # noqa: E402
import planner_siege_hold as SH  # noqa: E402
import scenario_siege as SC  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory  # noqa: E402

DAY = 1200
DRY = {"no_food": "the shelter holds no food"}


class Siege:
    """A fort of four squads, cycle by cycle: thirsty after `dry` days on a post, fine half a day after it is let off."""

    def __init__(self, power, dry=99.0, day_s=13.0):
        self.m, self.dry, self.day_s, self.alert, self.day = Memory(), dry, day_s, False, 0.0
        self.base, self.sq, self.on, self.off = SC.base_state(power=power), [], {}, {}
        for i in range(11, 15):
            self.sq.append(dict(copy.deepcopy(self.base["military"]["squads"][0]), id=i, name=f"S{i}", members=10, at="free", kill=[],
                                parched=None, power={"power": power, "melee_power": power, "armed": 10, "coverage": 1.0,
                                                     "weapons": {"iron": 10}}))
            self.on[i], self.off[i] = 0.0, 9.0

    def _row(self, q):
        r, at = {k: v for k, v in q.items() if k not in ("at", "kill")}, q["at"]
        n = 0 if at == "free" else 1
        return dict(r, ai_orders=n, orders=n, kill_ids=list(q["kill"]) or None, guarding=at == "gate" or None,
                    stationed=dict(q["spot"]) if at == "post" else None, sheltering=at in ("post", "shelter") or None)

    def cycle(self, day, rows, talk=False, shut=False, **army):
        dt, self.day = day - self.day, day
        for q in self.sq:
            i = q["id"]
            self.on[i], self.off[i] = (self.on[i], self.off[i] + dt) if q["at"] == "free" else (self.on[i] + dt, 0.0)
            if self.off[i] >= 0.5:
                self.on[i], q["parched"] = 0.0, None
            if self.on[i] >= self.dry:
                q["parched"] = 4
            if q["at"] == "kill":
                q["kill"] = [k for k in q["kill"] if k in {t["id"] for t in rows}]
                q["at"] = "kill" if q["kill"] else "free"
        s = SC.at(self.base, day, copy.deepcopy(rows), wall_time=1.7e9 + day * self.day_s, civ_alert=self.alert,
                  civ_alert_shelter="ai" if self.alert else None, alarm_foes={"n": 0, "lurk": 0, "watch": {}})
        actuator_claims._clock = lambda: s["wall_time"]
        s["military"].update(squads=[self._row(q) for q in self.sq], soldiers=sum(q["members"] for q in self.sq))
        s["entrances"].update(armed=self.alert or shut, scanned=True, citizens_outside=0 if shut else 4,
                              intruders_inside=[t["id"] for t in rows if t.get("in_fort")])
        s["entrances"]["entrances"][0]["closed"] = shut
        s["muster"] = {"outside": [t["id"] for t in rows if not t.get("in_fort")],
                       "squads": {str(q["id"]): {"n": 10, "near": 10 if q["at"] == "post" else 0} for q in self.sq}}
        ids = [t["id"] for t in rows if t["id"] < 9000]
        s["parley"] = {"ok": True, "armies": [dict({"id": 5, "civ": 294, "name": "D", "n": len(ids), "ids": ids}, **army)] if talk else []}
        self.s, (_props, self.chosen, self.notes) = s, SC.cycle(s, self.m)
        for p in self.chosen:
            a, t = p.action, p.action["type"]
            if t == "civ_alert":
                self.alert = self.m.ai_alert_raised = bool(a.get("on"))
            for q in self.sq:
                if q["id"] != a.get("squad_id") and q["id"] not in (a.get("squads") or []):
                    continue
                if t == "squad_orders":
                    q.update(at="free" if a.get("clear") else "kill", kill=list(a.get("kill") or []))
                elif t in ("guard_gate", "archer_post"):
                    q.update(at="gate", kill=[])
                elif t in ("squad_station", "shelter_squads") and not q["parched"]:      # (the bridge refuses the thirsty)
                    at = a if t == "squad_station" else a.get("station")
                    q.update(at="post" if at else "shelter", kill=[], spot={k: at[k] for k in "xyz"} if at else None)
        return self.now()

    def now(self):
        return [q["at"] for q in self.sq]

    def out(self):
        return sum(q["at"] == "kill" for q in self.sq)


def quarters(a, b):
    return [x / 4 for x in range(int(a * 4), int(b * 4))]


def play(power, days=30, dry=3.0, n=30, dist=150, shut=False, short=None, beast=0):
    """{day: what the squads are at}, the fort; short: the day from which the shelter has no food; shut: from day 1.25."""
    f, seen = Siege(power, dry=dry), {}
    for d in quarters(0, days):
        in_ = shut and d > 1
        rows = SC.army(n, dist if d > 1 else 100, reach=not in_)
        if beast:
            rows = [dict(rows[0], id=8000, name="titan", invader=False, great_danger=True, size=beast)]
        if short is not None and d >= short:
            f.m.shelter_supply = dict(DRY, tick=int((100 + d) * DAY))
        seen[d] = f.cycle(d, rows, shut=in_)
    return seen, f


def first_out(seen):
    return min((d for d, now in seen.items() if "kill" in now), default=None)


@test("30 days, a weak fort: nobody goes out, no squad is on duty for more than 5 days without a drink; before, day 5")
def _():
    f = Siege(12.0, dry=3.0)
    for d in quarters(0, 30):
        f.cycle(d, SC.army(30, 150))
        assert not f.out() and "post" not in f.now(), (d, f.now(), f.notes[-3:])
        assert max(f.on.values()) < 5, (d, f.on)
    CFG["siege_hold_on"] = False
    try:
        assert 4 <= first_out(play(12.0, 8)[0]) <= 6
    finally:
        CFG["siege_hold_on"] = True


@test("30 days, a strong fort: out on the first day, as before")
def _():
    seen, _f = play(60.0)
    assert first_out(seen) <= 0.5 and all("kill" in now for d, now in seen.items() if d > 0.5), seen


@test("the shelter without food on day 10: every squad goes, those at the gate too, thirsty turns or none")
def _():
    for dry in (3.0, 99.0):
        seen, f = play(12.0, 14, dry=dry, short=10)
        assert 10 <= first_out(seen) <= 11 and seen[13.75] == ["kill"] * 4, (dry, seen)


@test("besiegers at the shut gate: held while there is food; without it the squads sortie at 0.5x, all of them")
def _():
    assert first_out(play(12.0, 20, dist=8, shut=True)[0]) is None
    seen, f = play(12.0, 14, dist=8, shut=True, short=10)
    assert first_out(seen) == 10 and seen[10] == ["kill"] * 4 and f.m.alarm_gov["sortie"]["short"], (seen[10], f.m.alarm_gov)


@test("a great beast outside at 0.7x: hidden from for 30 days, the squads in the shelter drinking in turns; short, they go")
def _():
    seen, f = play(12.0, beast=60000000)
    assert first_out(seen) is None and max(f.on.values()) < 5, f.on
    assert 10 <= first_out(play(12.0, 14, beast=60000000, short=10)[0]) <= 13


def siege(alert=True, days=5):
    s, m = SC.at(SC.base_state(), 10, SC.army(30, 150), civ_alert=alert), Memory()
    from planner_core import abs_tick
    m.holdfast = {"siege": {"since": abs_tick(s) - days * DAY, "last": abs_tick(s), "unhappy": 0.02}}
    return s, m


def later(s, days):
    s["date"]["tick"] += int(days * DAY)


@test("the days, two marks: from 1.25x, on down to 1.0x, again a day after; not known odds end nothing")
def _():
    s, m = siege()
    ask = lambda r: "lasted" in PM.all_out(s, m, CFG, r, [7000, 7001])  # noqa: E731
    assert not PM.all_out(s, m, CFG) and not ask(0.5) and not ask(1.2)
    assert ask(1.3) and ask(1.05) and ask(1.0)
    assert not ask(0.99) and not ask(1.3)
    later(s, 0.5)
    assert not ask(1.3)
    later(s, 0.6)
    assert ask(1.3) and not PM.all_out(s, m, CFG, 1.1, [9])           # (another enemy: its own mark)
    s, m = siege(days=3)
    assert not PM.all_out(s, m, CFG, 1.3, [7000])


@test("every squad at the gate, half the army gone after day 4 (1.6x): they are asked, and go")
def _():
    f = Siege(20.0)
    for d in quarters(0, 5):
        f.cycle(d, SC.army(30, 150))
    assert f.now() == ["gate"] * 4, f.now()
    for d in quarters(5, 6):
        f.cycle(d, SC.army(15, 150))
    assert f.out() > 0, (f.now(), f.notes[-4:])


@test("a reason that goes away with squads out for it stands a day; with none out, not")
def _():
    s, m = siege()
    m.shelter_supply = dict(DRY)
    assert "no food" in PM.all_out(s, m, CFG)
    m.shelter_supply = {}
    out = dict(s["military"]["squads"][0], ai_orders=1, kill_ids=[7000])
    home, s["military"]["squads"] = s["military"]["squads"], [out]
    later(s, 0.5)
    assert "no food" in PM.all_out(s, m, CFG)
    later(s, 0.6)
    assert not PM.all_out(s, m, CFG)
    m.shelter_supply = dict(DRY)
    assert PM.all_out(s, m, CFG)
    m.shelter_supply, s["military"]["squads"] = {}, home
    assert not PM.all_out(s, m, CFG)


@test("the alarm down: DF's store empty of drink (no well, no water zone) or of all food is short; not read is not")
def _():
    from planner_core_fort import ALL_FOOD
    s, m = siege(alert=False)
    s["stocks"].update({k: 5 for k in ALL_FOOD}, drink=5)
    s["buildings"].setdefault("other", {})["Well"] = 0
    s["buildings"]["zones"] = {}
    assert not SH.fort_short(s, m, CFG)
    s["stocks"]["drink"] = 0
    assert "no drink left" in PM.all_out(s, m, CFG)
    s["buildings"]["zones"] = {"WaterSource": 1}
    assert not SH.fort_short(s, m, CFG)
    s["stocks"].update({k: 0 for k in ALL_FOOD}, drink=5)
    assert "no food left" in SH.fort_short(s, m, CFG)
    assert not SH.fort_short(s, m, dict(CFG, siege_hold_on=False))
    assert not SH.fort_short(dict(s, _errors={"stocks": "x"}), m, CFG)
    del s["stocks"][ALL_FOOD[0]]
    assert not SH.fort_short(s, m, CFG)


@test("three of four squads out by the mark, the fourth still at the gate: its own odds alone don't turn the mark off")
def _():
    f = Siege(20.0)
    for d in quarters(0, 7):
        f.cycle(d, SC.army(30 if d < 5 else 14, 150))
    assert f.now() == ["kill"] * 3 + ["gate"], f.now()
    assert [r["on"] for r in f.m.holdfast["siege"]["go"]] == [True], f.m.holdfast["siege"]
    f.cycle(7, SC.army(30, 150)[13:] + [dict(t, id=t["id"] + 500) for t in SC.army(5, 150)])      # five more: 1.1x, those out 0.8x
    f.cycle(7.25, SC.army(30, 150)[13:] + [dict(t, id=t["id"] + 500) for t in SC.army(5, 150)])
    assert f.now()[3] != "gate", (f.now(), f.m.holdfast["siege"], f.notes[-4:])


@test("a rule that only asks, with some of the squads, leaves the siege's marks as they are")
def _():
    s, m = siege()
    sq = s["military"]["squads"][0]
    t = dict(s["others_on_map"]["threats"][0], id=8000, great_danger=True)
    assert PM.all_out(s, m, CFG, 1.3, [8000])
    was, asked, real = copy.deepcopy(m.holdfast), [], PM.all_out
    PM.all_out = lambda *a: asked.append(real(*a)) or asked[-1]
    try:
        assert not PM.fight_judged(s, m, CFG, [dict(t, size=60000000)], [dict(sq, power={"power": 1.0, "melee_power": 1.0, "armed": 10})])[0]
    finally:
        PM.all_out = real
    assert set(asked) == {""} and m.holdfast == was, (asked, m.holdfast, was)


finish()
