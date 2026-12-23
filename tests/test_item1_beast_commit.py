"""(item1) The forgotten-beast hunt commits once posted (C, 29 Nov 22:52-23:01):
the plan "the squads close in" re-sent squad 182's station every cycle between
two cavern doors (x113 y173 z125, x130 y126 z164) as the beast walked about,
and its verdict flipped between "can win" and "too weak" as squads left to eat.

  * the door the hunt chose is kept for its beast; chosen again only when it
    is lost or the beast is clearly at another way;
  * the can-win verdict on the Switch: held in the band (on at the bar, off
    at beast_win_off_share of it) and through the hold below it;
  * an identical squad_station already in force is not sent again.

    python tests/test_item1_beast_commit.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from planner import Memory, plan, PLANNER_CONFIG  # noqa: E402
from planner_record import record  # noqa: E402
from planner_switch import note_switches  # noqa: E402
import planner_matchup as PM  # noqa: E402
import planner_beast_commit as BC  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
CFG = PLANNER_CONFIG
A = {"x": 5, "y": 6, "z": 121}
B = {"x": 40, "y": 40, "z": 121}
T0 = 1_000_000.0


def squad(i, melee, **kw):
    q = {"id": i, "name": f"Squad{i}", "members": 6, "size": 10, "leader": True, "orders": 0, "ai_orders": 0,
         "power": {"power": melee, "melee_power": melee, "ranged_power": 0.0, "armed": 6, "ranged": 0}}
    q.update(kw)
    return q


def beast(pos):
    return {"id": 50, "name": "Ozkak", "great_danger": True, "kinds": ["ForgottenBeast"], "facts": 1,
            "size": 60000 * 25, "can_reach_dwarves": False, "layer": "Cavern1", "pos": dict(pos),
            "distance_to_nearest_dwarf": 200}


NEED = PM.judge(beast({"x": 0, "y": 0, "z": 0}), [])["need"]
UNIT = PM.judge(beast({"x": 0, "y": 0, "z": 0}), [squad(1, NEED)])["ratio"]   # the odds one NEED of melee gives


def two(r):
    """Two squads' powers that make odds r against the beast (its abilities weighed)."""
    return [NEED * r / UNIT / 2] * 2


def fort(pos, powers, doors=(A, B), wall=T0, stationed=None):
    s = copy.deepcopy(BASE)
    s["date"]["season"] = "spring"
    s["wall_time"] = wall
    ops = [dict(d, kind="gate", building="Door", built=True, locked=True, sealed=True) for d in doors]
    s["threats"] = {"sealed": {"all caverns": {"doors": len(ops), "days": 2}}, "openings": {"list": ops, "n": len(ops)}}
    s["deep"] = {"caverns": [{"name": "Cavern1", "discovered": True, "open": True, "z_top": 120, "z_bottom": 110,
                              "open_at": A, "column": []}],
                 "dangers": [{"id": 50, "name": "Ozkak", "kind": "forgotten beast", "layer": "Cavern1"}],
                 "cursed": []}
    s["others_on_map"]["threats"] = [beast(pos)]
    s["others_on_map"]["threats_that_can_reach_dwarves"] = 0
    s["military"]["squads"] = []
    for i, p in enumerate(powers, start=1):
        q = squad(i, p)
        st = (stationed or {}).get(i)
        if st:
            q.update(stationed=dict(st), ai_orders=1, orders=1)
        elif stationed:
            q.update(parched=1)       # (0.106) an order in force shows in the report: a squad without one is
            #                           off its station, or, as here, thirsty: the bridge refuses it a while
        s["military"]["squads"].append(q)
    return s


def cycle(s, m):
    note_switches(s, m)
    # the kill plan's own behaviour: since 0.106 (caverns_hunt_keeps_seal, on) no hunt opens the seal
    old, PLANNER_CONFIG["caverns_hunt_keeps_seal"] = PLANNER_CONFIG["caverns_hunt_keeps_seal"], False
    try:
        props, notes = plan(s, m)
    finally:
        PLANNER_CONFIG["caverns_hunt_keeps_seal"] = old
    record([(p, {"ok": True}) for p in props if p.rule == "beast_hunt"], s, m)
    return props, notes


def stations(props):
    return [p.action for p in props if p.rule == "beast_hunt" and p.action.get("type") == "squad_station"]


def xyz(a):
    return {k: a[k] for k in ("x", "y", "z")}


NEAR_A = {"x": 20, "y": 20, "z": 115}     # A 47, B 58: nearer A, not clearly
NEAR_B = {"x": 25, "y": 25, "z": 115}     # A 57, B 48: nearer B, not clearly
AT_B = {"x": 40, "y": 40, "z": 118}       # B 9, A 78: clearly at B


@test("two doors, the beast walking between them: the first door is kept, no station sent back and forth")
def _():
    m = Memory()
    strong = two(3.0)
    props, _n = cycle(fort(NEAR_A, strong), m)
    st = stations(props)
    assert {a["squad_id"] for a in st} == {1, 2} and all(xyz(a) == A for a in st), st
    assert m.beast_hunt["stage"] == "posting" and m.beast_hunt["door"] == A, m.beast_hunt
    # squad 1 got there, squad 2 drinks first; the beast nearer B, then A, then B (the C journal's flips)
    on = {1: A}
    for k, pos in enumerate((NEAR_B, NEAR_A, NEAR_B, NEAR_A, NEAR_B), start=1):
        props, notes = cycle(fort(pos, strong, wall=T0 + 40 * k, stationed=on), m)
        st = stations(props)
        assert not st, (k, st)                       # B never asked; squad 2's order to A is in force
        assert m.beast_hunt["door"] == A and m.beast_hunt["stage"] == "posting", (k, m.beast_hunt)
        assert any("the cavern door at x5 y6 z121" in n for n in notes), notes
    # the order was sent long ago and squad 2 is on no post: sent again, to the same door
    props, _n = cycle(fort(NEAR_B, strong, wall=T0 + 1000, stationed=on), m)
    st = stations(props)
    assert [a["squad_id"] for a in st] == [2] and xyz(st[0]) == A, st


@test("the kept door: chosen again when the beast is clearly at the other way, or when the door is lost")
def _():
    m = Memory()
    strong = two(3.0)
    cycle(fort(NEAR_A, strong), m)
    props, _n = cycle(fort(AT_B, strong, wall=T0 + 40, stationed={1: A}), m)
    st = stations(props)
    assert {a["squad_id"] for a in st} == {1, 2} and all(xyz(a) == B for a in st), st
    assert m.beast_hunt["door"] == B
    p = next(p for p in props if p.rule == "beast_hunt" and p.action.get("type") == "squad_station")
    assert "the post moved: it is at another way" in p.reason, p.reason
    # door B lost (gone from the openings): door A, though the beast is at B
    props, _n = cycle(fort(AT_B, strong, doors=(A,), wall=T0 + 80), m)
    st = stations(props)
    assert st and all(xyz(a) == A for a in st), st
    assert m.beast_hunt["door"] == A
    # pure: a kept door missing from the list, the nearest; no record, the nearest
    row, why = BC.kept_door(m, 50, NEAR_B, [dict(B)], CFG)
    assert row == B and "no longer a way" in why
    assert BC.kept_door(Memory(), 50, NEAR_B, [dict(B), dict(A)], CFG) == (B, "")
    assert BC.kept_door(m, 51, NEAR_B, [dict(B), dict(A)], CFG)[0] == B, "another beast's door isn't kept"


@test("strength wobbling round the bar as squads leave to eat: the verdict held, the squads stay posted")
def _():
    m = Memory()
    # a forgotten beast's melee bar is 2.0 (planner_beast_posture); the off line 0.7 of it (1.4)
    props, _n = cycle(fort(NEAR_A, two(2.2)), m)                            # 2.2: can win, posted
    assert stations(props) and m.beast_hunt["stage"] == "posting"
    on = {1: A}
    for k, r in enumerate((1.8, 2.3, 1.6, 1.9, 1.5), start=1):
        s = fort(NEAR_A, two(r), wall=T0 + 40 * k, stationed=on)
        props, notes = cycle(s, m)
        assert m.beast_hunt["stage"] == "posting", (k, r, m.beast_hunt, notes)
        assert m.beast_hunt["tactic"] == "melee", (k, m.beast_hunt)
        assert not any("kept sealed" in n for n in notes if n.startswith("Ozkak")), (k, notes)
        assert not stations(props), (k, stations(props))
    # a sharp dip under the off line inside the hold: still held, the hold said
    props, notes = cycle(fort(NEAR_A, two(1.2), wall=T0 + 240, stationed=on), m)
    assert m.beast_hunt["stage"] == "posting", (m.beast_hunt, notes)
    line = [n for n in notes if n.startswith("Ozkak")]
    assert line and "held" in line[0] and "since its last change" in line[0], line
    # under the off line past the hold: too weak, the hunt lets go
    props, notes = cycle(fort(NEAR_A, two(1.2), wall=T0 + 3600, stationed=on), m)
    assert m.beast_hunt["stage"] == "trap", (m.beast_hunt, notes)
    assert any(n.startswith("Ozkak") and "kept sealed" in n for n in notes), notes


@test("not yet committed: the band doesn't start a hunt (on only at the bar)")
def _():
    m = Memory()
    props, notes = cycle(fort(NEAR_A, two(1.8)), m)                            # 1.8: under the bar
    assert not stations(props) and m.beast_hunt.get("stage") == "trap", (m.beast_hunt, notes)
    props, notes = cycle(fort(NEAR_A, two(2.1), wall=T0 + 40), m)
    assert stations(props) and m.beast_hunt["stage"] == "posting"


@test("the verdict, pure: held_verdict keeps a committed plan ready in the band and leaves others alone")
def _():
    m = Memory()
    m.beast_hunt = {"id": 50, "stage": "posting", "door": A}
    p = {"goal": "melee", "tactic": "cage", "ready": False, "no_melee": "", "melee": (180.0, 100.0), "bar": 1.0,
         "mbar": 2.0, "missing": ["stronger squads"], "ranged": (0.0, 100.0)}
    q = BC.held_verdict({"wall_time": T0}, m, CFG, 50, dict(p))
    assert q["ready"] and q["tactic"] == "melee" and q["held"] and not q["missing"], q
    q = BC.held_verdict({"wall_time": T0}, m, CFG, 50, dict(p, melee=(130.0, 100.0)))
    assert not q["ready"], "under the off line with nothing booked: off"
    q = BC.held_verdict({"wall_time": T0}, m, CFG, 50, dict(p, no_melee="it breathes fire"))
    assert not q["ready"], "no melee at all: never held into melee"
    m.beast_hunt["stage"] = "trap"
    assert not BC.held_verdict({"wall_time": T0}, m, CFG, 50, dict(p))["ready"], "not committed: no band"


@test("station_due: the same station in force not sent again; sent again when moved elsewhere or stale")
def _():
    h = {}
    BC.note_sent({"wall_time": T0}, h, 7, A)
    assert not BC.station_due({"wall_time": T0 + 10}, h, {"id": 7}, A, CFG)
    assert BC.station_due({"wall_time": T0 + 10}, h, {"id": 7}, B, CFG), "another door"
    assert BC.station_due({"wall_time": T0 + 10}, h, {"id": 7, "stationed": dict(B)}, A, CFG), "moved since"
    assert BC.station_due({"wall_time": T0 + 400}, h, {"id": 7}, A, CFG), "stale"
    assert BC.station_due({"wall_time": T0}, h, {"id": 8}, A, CFG), "never sent"


finish()
