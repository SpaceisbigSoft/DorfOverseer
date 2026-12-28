"""(0.119 round 2, home) Squads in the field come home, are not led on, and the guards of a quiet gate go at those inside.
From the armies games of 28 Dec 2026 (scn-20261228153738-1ba6 armies 4, 5 and 7; scn-20261228153845-47a6 army 9).

    python tests/test_119_fhome_field.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import test_111_muster_fight as F  # noqa: E402
import test_118p_brain as P  # noqa: E402
import planner_holdfast as H  # noqa: E402
import planner_military_few as FEW  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402

CFG = F.CFG
ARMY = P.foes(60, 1200, (225, 60, 161), can_reach_dwarves=True)


def field(m, foes, sid=215, at=(207, 80, 161), out=7, kill=(), order=None, after=None):
    """One look: squad `sid` with its men at `at`, the standing order `kill`, the rules' new order `order`."""
    s = F.scene(foes, squads=[F.squad(*r) for r in F.SQUADS if r[0] == sid])
    n = s["military"]["squads"][0]["members"]
    s["muster"]["where"] = {str(sid): dict(zip("xyz", at), n=n, out=min(out, n), ready_out=min(out, n), together=n)}
    if kill:
        s["military"]["squads"][0].update(ai_orders=1, orders=1, kill_ids=list(kill))
    if after is not None:
        H.holdfast(m)["fell_back"] = {str(sid): abs_tick(s) - after}
    H.note_kill_orders(s, m, CFG)
    props, notes = [], []
    if order:
        props = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": sid, "kill": list(order)}, "x", 0)]
    got = H._squad_matchup_filter(s, m, CFG, props, notes)
    return ([sorted(p.action["kill"]) for p in got if p.action.get("kill")], [p for p in got if p.rule == "squad_recall"], notes)


# army 9: 192 called back at 18112, some 114 tiles out; sent at one alone again at 18914, 802 ticks later
LONE = P.foes(1, 1400, (150, 110, 165), can_reach_dwarves=True)


@test("called back and still out there 800 ticks later: no new order; home: the odds decide again; after two days too")
def _():
    ids = [t["id"] for t in ARMY + LONE]
    for at, out, after, goes in (((170, 110, 163), 7, 802, False), ((112, 155, 168), 0, 802, True), ((112, 155, 168), 2, 802, True),
                                 ((170, 110, 163), 7, 2500, True)):
        kills, _back, notes = field(Memory(), ARMY + LONE, at=at, out=out, order=ids[-50:], after=after)
        assert bool(kills) is goes, (at, out, after, kills, notes)


def led(where, sent_at=(144, 127, 165), at=(170, 105, 163), army=ARMY, order=True):
    """Army 7: sent from the gate at two near it; the two are at `where` now, their army beyond."""
    m, two = Memory(), P.foes(2, 1500, sent_at, can_reach_dwarves=True)
    ids = [t["id"] for t in two]
    field(m, two + ARMY, at=(133, 131, 165), out=0, kill=ids)          # the order given, the squad still inside
    H.holdfast(m).setdefault("siege", {})["army"] = {"on": False, "t": 0}
    now = P.foes(2, 1500, where, can_reach_dwarves=True)
    return field(m, now + army, at=at, kill=ids, order=ids if order else None)


@test("the two it was sent at run to their army: the squad comes home, with a new order or the standing one")
def _():
    for order in (True, False):
        kills, back, notes = led((195, 92, 161), order=order)
        assert not kills and (order or len(back) == 1 and H.GO_AGAIN in back[0].reason), (order, kills, back, notes)
        assert not order or any("hold the gate" in x for x in notes), notes          # (a new order: the odds had it at the gate)


@test("near the gate, or no farther than it was sent: it goes on; ten tiles of slack for those on its list")
def _():
    for where, sent_at in (((160, 115, 165), (144, 127, 165)), ((180, 110, 163), (144, 127, 165)), ((195, 92, 161), (200, 100, 161))):
        _k, back, notes = led(where, sent_at, order=False)
        assert not back, (where, sent_at, notes)


@test("those too far come off the list, the others stay on it; an army they can beat is followed as far as it runs")
def _():
    from planner_led_on import keep_near
    m, foes = Memory(), P.foes(1, 1500, (150, 120, 165)) + P.foes(1, 1501, (210, 70, 161)) + ARMY
    field(m, foes, at=(133, 131, 165), out=0, kill=[1500])
    s = F.scene(foes, squads=[F.squad(*r, ai_orders=1, orders=1, kill_ids=[1500, 1501]) for r in F.SQUADS if r[0] == 215])
    s["muster"]["where"]["215"].update(x=150, y=115, z=165, out=7)
    for on, want in ((False, [[1500]]), (True, [])):
        H.holdfast(m).setdefault("siege", {})["army"] = {"on": on, "t": 0}
        assert [p.action["kill"] for p in keep_near(s, m, CFG, [], [])] == want, on


# army 4, tick 22319: 203 after the one inside at 25.6x, the others at the shut gate x108 y149; the army at the other side
def breach(n, army=(200, 90, 161), there=(203,), where=None, size=6000):
    ins = P.foes(n, 1500, (140, 128, 163), can_reach_dwarves=True)
    for t in ins:
        t["size"] = size
    foes = ins + (P.foes(60, 1200, army, can_reach_dwarves=True) if army else [])
    ids = [t["id"] for t in ins]
    squads = [F.squad(*r, ai_orders=1, orders=1, **({"kill_ids": ids} if r[0] in there else {"guarding": True}))
              for r in F.SQUADS if r[0] in (203, 206, 214, 215)]
    s = F.scene(foes, squads=squads)
    for i in (206, 214, 215):
        s["muster"]["where"][str(i)].update(where or {"x": 108 + i % 5, "y": 152, "z": 169})
    s["entrances"]["intruders_inside"] = ids
    props = []
    FEW.guards_in(s, CFG, squads, ids, {t["id"]: t for t in foes}, set(), props)
    out = H._squad_matchup_filter(s, Memory(), CFG, props, [])
    return {p.action["squad_id"] for p in out if p.action.get("kill")}


@test("four inside, one squad on them at good odds, nobody near the gate the others keep: they go too, one stays")
def _():
    assert breach(4) == {206, 214}, breach(4)


@test("one inside: the nearest guard goes too, no third squad; no army behind him: one squad is enough")
def _():
    assert len(breach(1)) == 1 and breach(1, there=(203, 206)) == set(), breach(1)
    assert breach(1, army=None) == set()


@test("the enemy near their gate, or their place not told: the guards stay")
def _():
    assert breach(4, army=(115, 130, 170)) == set()
    assert breach(4, where={"x": None}) == set()


@test("a squad on those inside is not called back from them because one on its list ran out again (army 5, tick 155780)")
def _():
    ins, army = P.foes(2, 1500, (130, 135, 165), can_reach_dwarves=True), P.foes(60, 1200, (128, 118, 165), can_reach_dwarves=True)
    ids = [t["id"] for t in ins]
    s = F.scene(ins + army, squads=[F.squad(*r) for r in F.SQUADS if r[0] in (203, 206, 214)])
    s["entrances"]["intruders_inside"] = ids
    for q in s["military"]["squads"]:
        if q["id"] in (203, 214):
            q.update(ai_orders=1, orders=1, kill_ids=ids + [1200, 1201])
    props = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": 206, "kill": (ids + [t["id"] for t in army])[:50]}, "x", 0)]
    got = H._squad_matchup_filter(s, Memory(), CFG, props, [])
    assert not [p for p in got if p.rule == "squad_recall"], [p.reason for p in got]
    kills = {p.action["squad_id"]: sorted(p.action["kill"]) for p in got if p.action.get("kill")}
    assert kills.get(203) == ids and kills.get(214) == ids, kills


if __name__ == "__main__":
    finish()
