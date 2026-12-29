"""(0.119 review, lane field) What two outside readers found in the squads' new rules, each case red before its mend: nobody called
away from the enemies inside; the limit on how far a squad is led out holds; nobody sent out alone; helms after empty places.
The field is that of tests/test_119_fhome_field.py (the armies games of 28 Dec 2026).

    python tests/test_119_gfield_review.py
"""
from __future__ import annotations

import contextlib
import copy
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402
_test, harness.test = harness.test, (lambda name, *_a, **_k: (lambda f: f))
_finish, harness.finish = harness.finish, (lambda *a, **k: None)
with contextlib.redirect_stdout(io.StringIO()):
    import test_111_muster_fight as F  # noqa: E402
    import test_118p_brain as P  # noqa: E402
    import test_119_fmisc_readings as KIT  # noqa: E402
harness.test, harness.finish = _test, _finish
import planner_holdfast as H  # noqa: E402
import planner_military_few as FEW  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402

CFG = F.CFG
CAMP = P.foes(60, 1200, (225, 60, 161))
IN = (130, 135, 165)                       # just inside the gate
GATE, OUT = (133, 131, 165), (160, 112, 165)


def order(sid, kill, **kw):
    return Proposal("squad_attack", dict({"type": "squad_orders", "squad_id": sid, "kill": list(kill)}, **kw), "x", 0)


def look(m, foes, squads, props=(), inside=(), off=None, note=True, power=None):
    """One cycle. `squads`: {id: (place, how many outside or None for no word, its standing list)}."""
    s = F.scene(copy.deepcopy(foes), squads=[F.squad(*r) for r in F.SQUADS if r[0] in squads])
    s["entrances"]["intruders_inside"] = list(inside)
    for q in s["military"]["squads"]:
        at, out, kill = squads[q["id"]]
        n = q["members"]
        if out is None:
            s["muster"]["where"].pop(str(q["id"]), None)
        else:
            s["muster"]["where"][str(q["id"])] = dict(zip("xyz", at), n=n, out=min(n, out), ready_out=min(n, out), together=n)
        if kill:
            q.update(ai_orders=1, orders=1, kill_ids=list(kill))
        if power:
            q["power"].update(power=power[q["id"]], melee_power=power[q["id"]])
    if off is not None:
        H.holdfast(m).setdefault("siege", {})["army"] = {"on": not off, "t": 0}
    if note:
        H.note_kill_orders(s, m, CFG)
    notes = []
    got = H._squad_matchup_filter(s, m, CFG, list(props), notes)
    kills = {p.action["squad_id"]: sorted(p.action["kill"]) for p in got if p.action.get("kill")}
    back = {i for p in got if p.rule == "squad_recall" for i in p.action.get("squads") or [p.action.get("squad_id")]}
    return kills, back, notes, s


def ids(ts):
    return [t["id"] for t in ts]


# --- those inside -------------------------------------------------------------------------

@test("a third of the squad lost to those inside: it fights on, off those outside on its list; outside: it falls back as before")
def _():
    ins, camp = P.foes(4, 1500, IN), CAMP
    for kill, inside, want, home in ((ids(ins), ids(ins), {}, set()), (ids(ins) + [1200, 1201], ids(ins), {206: ids(ins)}, set()),
                                     (ids(ins), [], {}, {206})):
        m = Memory()
        H.holdfast(m)["kill"] = {"206": {"ids": kill, "since": 0, "members": 16}}
        kills, back, notes, _s = look(m, ins + camp, {206: (IN, 0, kill)}, inside=inside)
        assert back == home and kills == want, (kill, inside, kills, back, notes)


@test("a list with some inside and some outside is turned to those inside, whichever way the squad was counted (an order this cycle, the rest of the army)")
def _():
    ins, camp = P.foes(2, 1500, IN), P.foes(60, 1200, (128, 118, 165))
    mixed = ids(ins) + [1258, 1259]
    for props in ([order(206, (ids(ins) + ids(camp))[:50])], [order(206, ids(camp)[:50])],
                  [order(206, (ids(ins) + ids(camp))[:50]), order(214, (ids(ins) + ids(camp))[:50])]):
        kills, back, notes, _s = look(Memory(), ins + camp, {203: ((80, 185, 167), 0, ()), 206: (IN, 0, ()), 214: (IN, 0, mixed)},
                                      props, inside=ids(ins))
        assert 214 not in back, (len(props), back, notes)
        assert kills.get(214) == ids(ins), (len(props), kills, notes)


@test("five inside, the squad at home beats them at even odds only: those just called back from outside go too; rested ones enough: not")
def _():
    ins = P.foes(5, 1500, IN)
    from planner_military_threats import threat_power
    need = sum(threat_power(t) for t in ins)
    for home, want in ((1.2, {206, 214, 215}), (2.4, {206})):
        m = Memory()
        s0 = F.scene(ins)
        H.holdfast(m)["fell_back"] = {"214": abs_tick(s0) - 100, "215": abs_tick(s0) - 100}
        kills, _b, notes, _s = look(m, ins, {206: (IN, 0, ()), 214: (OUT, 8, ()), 215: (OUT, 7, ())}, [order(206, ids(ins))], inside=ids(ins),
                                    power={206: need * home, 214: need * 0.45, 215: need * 0.4})
        assert set(kills) == want, (home, kills, notes)


# --- not led on ---------------------------------------------------------------------------

@test("they run while the squad still gathers inside: the limit is where they were when it was sent")
def _():
    m, near, far = Memory(), P.foes(2, 1500, (144, 127, 165)), P.foes(2, 1500, (195, 92, 161))
    kill = ids(near)
    look(m, near + CAMP, {215: (GATE, 0, kill)}, off=True)
    look(m, far + CAMP, {215: (GATE, 0, kill)}, off=True)
    kills, back, notes, _s = look(m, far + CAMP, {215: (OUT, 7, kill)}, off=True)
    assert back == {215}, (kills, notes)


@test("the order's own distance counts, not that of the next report")
def _():
    m, near, far = Memory(), P.foes(2, 1500, (144, 127, 165)), P.foes(2, 1500, (195, 92, 161))
    s = look(m, near + CAMP, {215: (GATE, 0, ())}, off=True)[3]
    H.note_holdfast(order(215, ids(near)), {"ok": True}, s, m, abs_tick(s))
    _k, back, notes, _s = look(m, far + CAMP, {215: (OUT, 7, ids(near))}, off=True)
    assert back == {215}, notes


@test("one far one on the list lets nobody follow the near ones as far")
def _():
    m = Memory()
    two = P.foes(1, 1500, (144, 127, 165)), P.foes(1, 1501, (205, 85, 161))
    look(m, two[0] + two[1] + CAMP, {215: (GATE, 0, [1500, 1501])}, off=True)
    ran = P.foes(1, 1500, (195, 92, 161))
    kills, back, notes, _s = look(m, ran + two[1] + CAMP, {215: (OUT, 7, [1500, 1501])}, off=True)
    assert kills == {215: [1501]} and not back, (kills, back, notes)


@test("a report without the soldiers' places: neither the limit nor the rest until they are home is forgotten")
def _():
    m, near, far = Memory(), P.foes(2, 1500, (144, 127, 165)), P.foes(2, 1500, (195, 92, 161))
    look(m, near + CAMP, {215: (GATE, 0, ids(near))}, off=True)
    look(m, near + CAMP, {215: (OUT, 7, ids(near))}, off=True)
    _k, back, notes, _s = look(m, far + CAMP, {215: (OUT, None, ids(near))}, off=True)
    assert back == {215}, notes
    s = look(m, far + CAMP, {215: (OUT, None, ())}, off=True)[3]
    H.holdfast(m)["fell_back"] = {"215": abs_tick(s) - 900}
    assert H.regrouping(s, m, CFG) == {"215"}
    s = look(m, far + CAMP, {215: (IN, 0, ())}, off=True)[3]
    assert H.regrouping(s, m, CFG) == set(), "home"
    m2 = Memory()                                            # a bridge that never tells: half a day, as before
    s = look(m2, far + CAMP, {215: (OUT, None, ())}, off=True)[3]
    H.holdfast(m2)["fell_back"] = {"215": abs_tick(s) - 900}
    assert H.regrouping(s, m2, CFG) == set()


@test("a new soldier, a uniform: no order, the squad is still held to its limit")
def _():
    m, near, far = Memory(), P.foes(2, 1500, (144, 127, 165)), P.foes(2, 1500, (195, 92, 161))
    look(m, near + CAMP, {215: (GATE, 0, ids(near))}, off=True)
    fill = Proposal("squad_fill", {"type": "squad_fill", "squad_id": 215}, "x", 3)
    _k, back, notes, _s = look(m, far + CAMP, {215: (OUT, 7, ids(near))}, [fill], off=True)
    assert back == {215}, notes


@test("a new target too far out: refused, and the squad goes on with the one near the gate it beats, or with the one inside")
def _():
    from planner_led_on import keep_near
    for inside in ([], [1500]):
        m, foes = Memory(), P.foes(1, 1500, (150, 120, 165)) + P.foes(1, 1501, (210, 70, 161)) + CAMP
        s = look(m, foes, {215: (GATE, 0, [1500])}, off=True, inside=inside)[3]
        s["muster"]["where"]["215"].update(x=150, y=115, z=165, out=7)
        got = keep_near(s, m, CFG, [order(215, [1501])], [])
        assert got == [], (inside, [(p.rule, p.action) for p in got])
    s["entrances"]["intruders_inside"] = []                  # an army beside the near one: home
    for n, t in enumerate(t for t in s["others_on_map"]["threats"] if t["id"] < 1500):
        t["pos"] = {"x": 151 + n % 8, "y": 112 + n // 8, "z": 165}
    got = keep_near(s, m, CFG, [order(215, [1501])], [])
    assert [p.rule for p in got] == ["squad_recall"], [(p.rule, p.action) for p in got]


@test("a strike judged with a squad that may not go so far: the other doesn't go alone; strong enough by itself: it goes")
def _():
    from planner_led_on import keep_near
    from planner_military_threats import threat_power
    group = P.foes(6, 1501, (195, 92, 161))
    need = sum(threat_power(t) for t in group)
    for alone, want in ((0.7, []), (3.0, [214])):
        m, foes = Memory(), P.foes(1, 1500, (150, 120, 165)) + group + P.foes(60, 1200, (225, 10, 161))
        s = look(m, foes, {214: (GATE, 0, ()), 215: (GATE, 0, [1500])}, off=True, power={214: need * alone, 215: need})[3]
        s["muster"]["where"]["215"].update(x=150, y=115, z=165, out=7)
        got = keep_near(s, m, CFG, [order(i, ids(group)) for i in (214, 215)], [])
        assert [p.action["squad_id"] for p in got if p.action.get("kill")] == want, (alone, [(p.rule, p.action) for p in got])


@test("one inside whom only the interrupters' list names stays on the squad's list when the far one comes off it")
def _():
    from planner_led_on import keep_near
    m, foes = Memory(), P.foes(1, 1501, (144, 127, 165)) + CAMP
    s = look(m, foes, {215: (GATE, 0, [1501])}, off=True)[3]
    s["muster"]["where"]["215"].update(x=150, y=115, z=165, out=7)
    s.setdefault("threats", {})["interrupters"] = {"list": [{"id": 77, "name": "goblin"}]}
    got = keep_near(s, m, CFG, [order(215, [77, 1200])], [])
    assert [p.action.get("kill") for p in got] == [[77]], [(p.rule, p.action) for p in got]


# --- the gate -----------------------------------------------------------------------------

@test("five trolls at the shut gate take twice their strength, a goblin on no list beside them or not")
def _():
    from planner_military_threats import threat_power
    trolls = P.foes(5, 1500, (140, 118, 165), destroyer=True, name="Troll")
    need = sum(threat_power(t) for t in trolls)
    for more in ([], P.foes(1, 1600, (146, 118, 165))):
        m = Memory()
        H.holdfast(m)["beast_gate"] = {"ids": ids(trolls), "mode": "go"}
        sq = {i: (IN, 0, ()) for i in (203, 206, 214, 215)}
        kills, _b, notes, _s = look(m, trolls + more, sq, [order(i, ids(trolls)) for i in sq], power={i: need * 0.8 for i in sq})
        assert len(kills) >= 3, (len(more), kills, notes)


def hands(beast=None, **kw):
    ins = P.foes(4, 1500, (140, 128, 163), **kw)
    foes = ins + P.foes(60, 1200, (200, 90, 161)) + (P.foes(1, 1700, (112, 140, 169), **beast) if beast else [])
    sq = [F.squad(*r, ai_orders=1, orders=1, **({"kill_ids": ids(ins)} if r[0] == 203 else {"guarding": True}))
          for r in F.SQUADS if r[0] in (203, 206, 214, 215)]
    s = F.scene(foes, squads=sq)
    for i in (206, 214, 215):
        s["muster"]["where"][str(i)].update(x=108 + i % 5, y=152, z=169)
    th = {t["id"]: t for t in foes}
    return {q["id"] for q in FEW.more_hands(s, CFG, [q for q in sq if q.get("guarding")], [sq[0]], [th[i] for i in ids(ins)], th)}


@test("the guards stay with a beast of no army near their gate, and no axe goes at a fire breather inside")
def _():
    assert len(hands()) == 2
    assert hands(dict(invader=False, great_danger=True)) == set() and hands(dict(invader=False, destroyer=True)) == set()
    assert hands(fire_breather=True) == set()


# --- the hand-out -------------------------------------------------------------------------

@test("lua kit: the empty places of every slot first, then the caps; no more than the hand-out's limit, a dry run too")
def _():
    need_lua()
    for limit, head0, shirts in ((3, [61], 2), (4, [63], 2)):
        env, eq, sq, head, seq = KIT.helm_world()
        assert env.assign_kit(True, 2).would_assign <= 2
        sq.positions[1].occupant = 201                       # two shirts and a pair of gloves lack, and there is a cap to change
        sq.positions[1].equipment.uniform[1][0] = None
        r = env.assign_kit(False, limit)
        assert r.by.armor == shirts and r.by.gloves == 1 and head(0) == head0, (limit, dict(r.by), head(0))


if __name__ == "__main__":
    finish()
