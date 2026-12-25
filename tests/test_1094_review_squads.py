"""(0.109.4 review) Squads and enemies as one system: two rules that undo each other over a siege's cycles.
Orders persist from cycle to cycle here, in the shapes the bridge reports (a squad on a station is `sheltering` too,
kill_ids left out without a kill order). python3 tests/test_1094_review_squads.py"""
from __future__ import annotations

import copy
import sys

from harness import ROOT, finish, test

sys.path.insert(0, str(ROOT / "brain"))
import actuator_claims  # noqa: E402
import planner_parley as PP  # noqa: E402
import scenario_siege as SC  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory  # noqa: E402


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


@test("a weak fort, a long siege: the one or two squads let off the gate to drink never go at the army alone")
def _():
    for day_s in (13.0, 48.0):                          # the usual pace, and one too slow for a muster
        f, drank = Siege(12.0, dry=3.0, day_s=day_s), set()
        for d in quarters(0, 14):
            f.cycle(d, SC.army(30, 150))
            drank |= {q["id"] for q in f.sq if q["at"] == "free"}
            gone = sum(q["at"] in ("kill", "post") for q in f.sq)
            assert not (gone and "gate" in f.now()), (day_s, d, f.now(), f.notes[-4:])
        assert drank == {11, 12, 13, 14}, drank


@test("a parley held for days, then one goblin near a dwarf or three inside: those are fought, and no all-out attack on the rest")
def _():
    for inside in (False, True):
        f = Siege(12.0, dry=3.0)
        for d in quarters(0, 12):
            rows = SC.army(30, 150)
            if d == 6 and not inside:
                rows[3]["distance_to_nearest_dwarf"] = 30
            if 6 <= d < 6.75 and inside:
                rows += [dict(SC.army(1, 3)[0], id=9000 + i, in_fort=True, layer=None) for i in range(3)]
            f.cycle(d, rows, talk=True)
            assert not any(set(q["kill"]) & set(range(7000, 7100)) for q in f.sq), (inside, d, f.now())
            assert f.out() > 0 or not (inside and 6 <= d < 6.75), (d, f.now())
        assert PP.held(f.m, CFG) == {"5"}
    # nobody asks to talk any more: four days at the gate as in any siege, then the wait is over as before
    from planner_matchup import all_out
    f.cycle(12, SC.army(30, 150))
    assert not all_out(f.s, f.m, CFG, 1.3, [7000]) and f.m.holdfast["siege"]["let_be"]
    for d in quarters(12.25, 16.25):
        f.cycle(d, SC.army(30, 150))
    assert "the siege has lasted" in all_out(f.s, f.m, CFG, 1.3, [7000])     # (0.109.5) at good odds


@test("three squads fall back beaten: the one kept home doesn't go at thirty alone in the same cycle")
def _():
    f = Siege(40.0)
    for d in (0, 0.1, 0.2):
        f.cycle(d, SC.army(30, 150))
    assert f.now() == ["kill", "kill", "kill", "free"], f.now()
    for q in f.sq[:3]:
        q["members"], q["power"] = 6, dict(q["power"], power=24.0, melee_power=24.0, armed=6, weapons={"iron": 6})
    f.cycle(0.3, SC.army(30, 150))
    assert "kill" not in f.now(), (f.now(), [p.reason for p in f.chosen])


@test("the muster: a squad called off this cycle is no sortie to join")
def _():
    import planner_muster as MU
    from planner_core import Proposal
    from test_106_muster import fort, squad
    foes = [{"id": 19700 + i, "name": "Goblin", "invader": True, "size": 60000, "can_reach_dwarves": True,
             "distance_to_nearest_dwarf": 100, "pos": {"x": 285, "y": 10, "z": 175}} for i in range(30)]
    ids = [t["id"] for t in foes]
    for back, want in ((None, "squad_orders"), ({"type": "shelter_squads", "squads": [1]}, "squad_station"),
                       ({"type": "squad_orders", "squad_id": 1, "clear": True}, "squad_station")):
        s, m = fort([dict(squad(1), ai_orders=1, orders=1, kill_ids=ids), squad(2)], foes, wall=1000.0), Memory()
        MU.note_cycle(s, m, CFG)
        ps = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": 2, "kill": ids}, "x", 0)]
        ps += [Proposal("squad_recall", back, "beaten", 0)] if back else []
        MU.muster_filter(s, m, CFG, ps, [])
        assert [p.action["type"] for p in ps if p.action.get("squad_id") == 2] == [want], (back, ps)


@test("the gates shut on an army that walks in to talk: no alarm for a sortie nobody is sent on, and no try used up")
def _():
    f = Siege(30.0)
    for d in quarters(0, 2.5):
        f.cycle(d, SC.army(8, 150, reach=False), talk=True, shut=True, size=49)
        assert PP.held(f.m, CFG) == {"5"} and not f.alert, (d, [p.reason for p in f.chosen])
        # (the first cycle's note is written before the army is known to ask)
        assert not (d and f.m.alarm_gov.get("sortie")) and not f.m.alarm_gov.get("sortie_tried"), f.m.alarm_gov
    f = Siege(30.0)                                      # not asking: the sortie as ever
    for d in quarters(0, 1):
        f.cycle(d, SC.army(8, 150, reach=False), shut=True)
    assert f.m.alarm_gov.get("sortie"), f.m.alarm_gov


@test("thirty goblins at the shut gate: the squads that drank are back at it at once, the thirsty not")
def _():
    f = Siege(12.0, dry=3.0)
    seen = {d: f.cycle(d, SC.army(30, 8 if d > 1 else 100, reach=d <= 1), shut=d > 1) for d in quarters(0, 5)}
    let = min(d for d, now in seen.items() if d and "free" in now)
    assert "gate" in seen[let + 0.5] and "free" not in seen[let + 0.5], seen
    assert seen[let] == seen[let + 0.25] == ["free"] * 4, seen


@test("the all-out attack waits for the squads at the gate, not for archers at their post")
def _():
    for what, rule, goes in (("gate", "gate_guard", False), ("post", "archer_post", True)):
        f = Siege(12.0)
        f.cycle(0, SC.army(30, 150))
        assert f.now() == ["gate"] * 4
        for q in f.sq[:3]:
            q.update(at="free")
        f.m.claims["squads"]["14"].update(what=what, rule=rule)
        f.m.holdfast["siege"]["since"] -= 5 * 1200
        CFG["siege_hold_on"] = False                     # (0.109.5: with it on those at the gate go too)
        try:
            f.cycle(0.1, SC.army(30, 150))
        finally:
            CFG["siege_hold_on"] = True
        assert ("post" in f.now() or "kill" in f.now()) == goes, (what, f.now())


finish()
