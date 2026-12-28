"""(0.119 cross-check army) The day's mends together: squads that should go still go, and nobody goes where they mustn't.

    python tests/test_119_xarmy_goes.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402
harness.finish = lambda *a: None
import test_119_narchers_squads as A  # noqa: E402
import test_119_nalarm_days as D  # noqa: E402
import test_119_nodds_round as N  # noqa: E402
harness.finish = finish
import planner_holdfast as H  # noqa: E402
from planner import Memory  # noqa: E402

DAY = 1200
GATE = [{"id": 1, "kind": "surface", "x": 137, "y": 123, "z": 161, "closed": False}]

# battle: named, [(ticks after, how many there, every squad against all of them: printed that night, or by the same weight a head)]
NIGHT = {1: (51, [(0, 19, 4.0), (200, 48, 1.1)]), 2: (87, [(0, 30, 2.0), (700, 87, 0.68)]),
         3: (104, [(0, 32, 1.6), (300, 51, 1.0), (600, 82, 0.7)]), 4: (120, [(0, 35, 1.2), (5000, 120, 0.35), (8000, 25, 1.7)]),
         5: (158, [(0, 50, 0.6), (300, 77, 0.4)]), 6: (159, [(0, 64, 1.1), (500, 158, 0.45)]),
         7: (155, [(0, 71, 0.7), (1500, 143, 0.35), (9000, 22, 1.4)]), 8: (140, [(0, 67, 0.95), (300, 128, 0.5)])}
GOES = {1: [True, True], 2: [False] * 2, 3: [False] * 3, 4: [False, False, True], 5: [False] * 2, 6: [False] * 2,
        7: [False, False, True], 8: [False] * 2}


@test("the night's eight battles: the first is met at once, seven armies are waited for at the gate, and gone out at once beatable")
def _():
    for b, (size, looks) in NIGHT.items():
        f, last, got, out = N.Fight(), 0, [], set()
        for t, n, r in looks:
            army = N.tuned(n, N.ALL_POWER / r)
            f.look(army, prep=N.named(size), after=max(1, t - last), out={i: [t["id"] for t in army][:50] for i in out})
            last, out = t, (out | set(f.kills)) - f.back
            got.append(bool(out))
            assert out or f.gate, (b, t, "neither out nor at the gate", f.notes)
        assert got == GOES[b], (b, got)


@test("an army at 1.3x with one man in ten of each squad at work outside: they go all the same; four of ten outside: not yet")
def _():
    army = N.tuned(51, N.ALL_POWER / 1.3)

    def some_out(k):
        def go(s, _m):
            for w in s["muster"]["where"].values():
                if w["n"] > k:
                    w.update(out=k, together=w["n"] - k)
        return go
    assert N.Fight().look(army, prep=some_out(1)).kills
    assert not N.Fight().look(army, prep=some_out(4)).kills


@test("an order at one troll before the gate, a hundred and fifty of his army 20 tiles on: judged with them; the troll truly alone: they go")
def _():
    troll = N.foes(1, 900, at=(140, 110, 165), size=9000)
    army = N.foes(150, 1000, at=(140, 77, 165))
    f = N.Fight().look(troll + army, listed=[900], sent=[203])
    assert not f.kills, (f.kills, f.notes)
    f = N.Fight().look(troll, listed=[900], sent=[203])
    assert f.kills == {203: {900}}, f.notes


def bows(n, at, first=3000):
    return [dict(t, id=first + i, name=f"Ago {i}, Goblin Crossbowman") for i, t in enumerate(N.foes(n, at=at, size=6000))]


def far(s, _m):
    s["entrances"]["entrances"] = [dict(e) for e in GATE]


@test("already out after a crossbowman now 95 tiles off: off the list; nobody else on it: home. At 62 tiles they stay on him")
def _():
    away, near = bows(1, (232, 41, 161)), N.foes(1, 1000, at=(150, 90, 161), size=6000)
    f = N.Fight().look(away + near, out={203: [3000, 1000]}, sent=[], prep=far)
    assert f.kills == {203: {1000}} and not f.back, (f.kills, f.back, f.notes)
    f = N.Fight().look(away, out={203: [3000]}, sent=[], prep=far)
    assert f.back == {203} and not f.kills, (f.kills, f.back, f.notes)
    f = N.Fight().look(bows(1, (199, 123, 161)), out={203: [3000]}, sent=[], prep=far)
    assert not f.back and not f.kills, (f.back, f.kills)
    f = N.Fight().look(away, out={200: [3000]}, sent=[], prep=far)          # the crossbows' own
    assert not f.back


@test("far shooters three squads together beat: with the axes kept home the archers don't go alone; those they beat, they do")
def _():
    size = N.tuned(40, N.ALL_POWER / 1.02)[0]["size"]
    f = N.Fight().look([dict(t, size=size) for t in bows(40, (232, 41, 161))], prep=far)
    assert not f.kills, (f.kills, f.notes)
    f = N.Fight().look(bows(2, (232, 41, 161)), prep=far, sent=[200, 203])
    assert set(f.kills) <= {200}, f.kills


@test("called back from outside, and one enemy gets in: they go at him at once; a cave beast is no vanguard of the army")
def _():
    big = N.foes(1, 700, at=(100, 160, 167), size=1500000)

    def rested(s, m):
        from planner_core import abs_tick
        H.holdfast(m)["fell_back"] = {str(i): abs_tick(s) - 100 for i in N.X.ALL}
    f = N.Fight().look(big, inside=[700], sent=[192], prep=rested)
    assert f.kills, f.notes
    cave = [dict(t, invader=False, layer="Cavern1") for t in N.foes(1, 800, at=(100, 160, 100), size=6000)]
    f = N.Fight().look(cave, sent=[203], prep=N.named(140))
    assert f.kills == {203: {800}}, (f.kills, f.notes)


def lone(kind):
    row = {"thief": {"name": "Kobold Thief", "race": "KOBOLD", "thief": "thief"}, "snatcher": {"name": "Goblin Snatcher", "thief": "snatcher"},
           "beast": {"name": "Black Bear", "race": "BEAR_BLACK", "invader": False, "animal": True}}[kind]
    return dict(N.foes(1, 700, at=(140, 60, 165), size=6000)[0], distance_to_nearest_dwarf=2, **row)


@test("one kobold, snatcher or wild beast at a civilian outside is met: alone, beside another whose squads are just called off, while an army is on its way")
def _():
    from planner_core import Proposal
    for kind in ("thief", "snatcher", "beast"):
        him = lone(kind)
        assert N.Fight().look([him], sent=[214]).kills == {214: {700}}, kind
        f = N.Fight().look([him], sent=[214], prep=N.named(140))
        assert f.kills == {214: {700}}, (kind, "no vanguard", f.notes)
        others = [dict(lone("thief"), id=701 + i, pos={"x": 142 + i, "y": 60, "z": 165}) for i in range(3)]
        for n in (1, 3):                       # (two in all, and more than lone_intruder_max)
            f = N.Fight()
            s = N.X.F.scene([him] + others[:n])
            for q in s["military"]["squads"]:
                if q["id"] in (203, 206):
                    q.update(ai_orders=1, orders=1, kill_ids=[t["id"] for t in others[:n]])
            props = [Proposal("squad_recall", {"type": "squad_orders", "squad_id": i, "clear": True}, "given up", 1) for i in (203, 206)]
            props.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": 214, "kill": [700]}, "x", 0))
            notes = []
            got = H._squad_matchup_filter(s, f.m, N.X.CFG, props, notes)
            assert any(700 in (p.action.get("kill") or ()) for p in got), (kind, n, notes)


@test("one of an army beside the lone target is weighed once, not twice")
def _():
    from planner_army_round import met_by
    a, b, c = N.foes(3, 700)
    got = met_by(N.X.F.scene([a, b, c]), Memory(), N.X.CFG, [a, b], [b, c], [])
    assert [t["id"] for t in got] == [700, 701, 702], [t["id"] for t in got]


@test("beginners are led by a seasoned melee squad, never by the archers alone")
def _():
    def free(*ids):
        def go(s, _m):
            for q in s["military"]["squads"]:
                if q["id"] == 192:
                    q["power"] = dict(q["power"], power=150.0, melee_power=150.0, skill=8.8)
                if q["id"] == 200:
                    q["power"] = dict(q["power"], skill=30.0)
                if q["id"] not in ids:
                    q.update(orders=1, ai_orders=0)
        return go
    few = N.foes(5, at=(140, 60, 165), size=2000)
    f = N.Fight().look(few, sent=[192], prep=free(192, 200))
    assert not f.kills, (f.kills, f.notes)


@test("a fort at its number of soldiers with 8 archers of 10: a second crossbow squad for the birds; more men wanted: first those")
def _():
    s = A.fort([A.sq(1, 10), A.sq(2, 8, True), A.sq(3, 10, power=20.0)], bolts=600, crossbows_total=30)
    from planner_archers import hold
    q = s["military"]["squads"]
    def why(more):
        return hold(s, s["military"]["gear"], A.CFG, Memory(), s["settings"]["traits"], q, [q[1]], q[2], True, more)
    assert why(0) == "" and "isn't full" in why(2), (why(0), why(2))


@test("Militarism -100 with two squads: the bowyer's shop is asked for the squad that waits for crossbows")
def _():
    s = A.fort([A.sq(1, 10), A.sq(2, 6)], mil=-100, bowyer=False, bolts=0, crossbows_total=0)
    p = A.rule(s, [1, 2], True)
    assert any(x.action.get("shops") == ["Bowyers"] for x in p), [x.action for x in p]


# --- the Monastery and its ettin -------------------------------------------------------------

def monastery(power=27.6, own=None, policy="never", preset="Monastery", **row):
    base = D.ettin([D.BRIDGE, D.LID], **row)

    def change(w, d, s):
        base(w, d, s)
        s["settings"].update(attack_policy=policy, preset=preset, attack_policy_own=own)
        for q in s["military"]["squads"]:
            q["power"].update(power=power, melee_power=power, ranged_power=0.0, armed=q["members"], in_hand=q["members"], skill=2.0, wounded=0)
            q["ai_uniform"] = "Melee, metal armor"
    return change


def sent(days=20, n=30, **kw):
    """The days on which a squad was ordered at the ettin (it came on day 3)."""
    class W(D.Scene):
        def act(self, a):
            if a.get("type") == "squad_orders" and a.get("kill"):
                hits.append(self.day)
            return super().act(a)
    hits: list = []
    w = W(n, "ettin", days, monastery(**kw), D.CFG)
    w.run()
    assert not getattr(w, "fails", None), w.fails
    return hits, w


@test("shut in by an ettin the guard beats 1.8x: it goes in the first days (28 Dec: no hiding from a beast they can kill; it was a week); "
      "not at poor odds, not against the player's own never")
def _():
    hits, w = sent()
    assert hits and 3 <= min(hits) <= 5, (hits, w.whys[-6:])
    for kw in ({"power": 12.0}, {"own": True}, {"preset": "Hermit hold"}, {"preset": None}):
        assert sent(**kw)[0] == [], kw


@test("the report's own setting is untouched, a hunt still asks it; nothing read this cycle: as it was")
def _():
    import planner_hunt as PH
    import planner_shut_in as Q
    from planner_core import abs_tick, player_rules
    s, m = D.over_roof(), Memory()
    s["settings"].update(attack_policy="never", preset="Monastery")
    for q in s["military"]["squads"]:
        q["power"].update(power=60.0, melee_power=60.0, armed=q["members"], in_hand=q["members"], wounded=0)
    s["others_on_map"]["threats"][0].update(size=824319)
    for d in range(9):
        s["date"]["tick"] += DAY
        said = Q.note(s, m, D.CFG)
        assert bool(said) is (d >= 1) and (player_rules(s)["attack_policy"] == "ordinary") is (d >= 1), (d, said)
    assert s["settings"]["attack_policy"] == "never" and "Rules tab" in PH._blocked(s, m, D.CFG, player_rules(s), "all")
    s["_errors"] = {"others_on_map": "x"}
    Q.note(s, m, D.CFG)
    assert player_rules(s)["attack_policy"] == "ordinary"
    s["_errors"] = {}
    s["others_on_map"]["threats"] = []
    s["date"]["tick"] += 2 * DAY
    assert Q.note(s, m, D.CFG) == "" and player_rules(s)["attack_policy"] == "never" and Q.KEY not in m.ext and abs_tick(s)


@test("lua: 'never' set by hand or asked for is told as the player's own; a preset applied afterwards is the preset's again")
def _():
    need_lua()
    import gui_behaviour as G
    import test_preset as TP
    S = G.settings_module()
    TP.H.persist["ai-overseer/own-rules"] = None
    S.apply_preset("Monastery", None, "window")
    assert S.own_rules().attack_policy is None
    S.own_rule("attack_policy")
    assert S.own_rules().attack_policy is True
    S.apply_preset("Monastery", None, "window")
    assert S.own_rules().attack_policy is None
    for f, words in (("lua/gui/ai-overseer.lua", "S.own_rule"), ("lua/ai-bridge-actions-civic.lua", "S.own_rule('attack_policy')"),
                     ("lua/ai-bridge-sections.lua", "attack_policy_own")):
        assert words in (ROOT / f).read_text(encoding="utf-8"), f


if __name__ == "__main__":
    finish()
