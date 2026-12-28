"""(0.118y) How actions are held back and given up: holds that outlived their reason.

    python tests/test_118y_choosing_holds.py

The games of 27 Dec: carry_first, dig_stale and bodies_clear held "a possible loop: done 80 times in the last year" in 8 of them, for
28 days each time; ten rules at 84 days for one shaft that let no level be dug (DFBench-3, 13:43).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import planner_attempts as A  # noqa: E402
import planner_core_refusals as R  # noqa: E402
import planner_stuck as PS  # noqa: E402
from digest import normalize  # noqa: E402
from planner import Memory, PLANNER_CONFIG, Proposal, abs_tick, plan  # noqa: E402

DAY, YEAR = 1200, 336 * 1200
NOW = 300 * YEAR + 100 * DAY


def fort(tick=NOW, **extra):
    s = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
    s["date"] = {"year": tick // YEAR, "tick": tick % YEAR, "day": 1, "month": "Granite", "season": "spring"}
    s.update(extra)
    return normalize(s)


# --- the year's loop limit ---------------------------------------------------------------

@test("a haul, a stale dig and the rotting dead, asked once a day by design, are no loop at 80 a year; at 400 they are")
def _():
    for t in ("carry_first", "dig_stale", "bodies_clear"):
        m, p = Memory(), Proposal(t, {"type": t}, "r", 4)
        m.action_log = {R.refusal_key(p): [NOW - i * 2 * DAY for i in range(120)]}
        assert R._loop_count(m, p, NOW) is None, t
        m.action_log = {R.refusal_key(p): [NOW - i * DAY // 2 for i in range(400)]}
        assert R._loop_count(m, p, NOW) == 400, t


@test("any other action is a loop at 80 as before")
def _():
    m, p = Memory(), Proposal("cloth", {"type": "work_order", "recipe": "x"}, "r", 4)
    m.action_log = {R.refusal_key(p): [NOW - i * 2 * DAY for i in range(80)]}
    assert R._loop_count(m, p, NOW) == 80


# --- a long refusal and the fort that changed ----------------------------------------------

WHY = "no safe level found near 1 staircase(s) (z37: stairs down to z37: already designated for digging at x54 y154 z37)"


def levels(tick, n, adults=20):
    s = fort(tick)
    s["projects"] = {"open": [], "decorating": [], "finished": [], "done_total": n, "max_open": 2}
    s["dwarves"] = dict(s["dwarves"], adults=adults)
    return s


def refused(p, why, s, times=9):
    m = Memory()
    for _i in range(times):
        R.note_refusal(m, p, {"ok": False, "rejected": True, "error": why}, NOW, "v", state=s)
    return m


SMELTER = Proposal("industry", {"type": "start_project", "kind": "workshops", "shops": ["Smelter"]}, "r", 3)


@test("a level refused for 84 days is asked again once another level was dug, two weeks after the refusal at the soonest")
def _():
    m = refused(SMELTER, WHY, levels(NOW, 5))

    def left(days, n):
        t = NOW + days * DAY
        return R._refused_wait(m, SMELTER, t, "v", levels(t, n))
    assert left(20, 5) == 64                 # nothing changed: the wait stands
    assert left(5, 6) == 79                  # changed, but asked only just now
    assert left(20, 6) is None
    assert R._refused_wait(m, SMELTER, NOW + 20 * DAY, "v") == 64        # no report given: as before


@test("a report whose levels could not be read is no change; a refusal booked before 0.118y waits its time")
def _():
    m, t = refused(SMELTER, WHY, levels(NOW, 5)), NOW + 20 * DAY
    s = levels(t, 0)
    s["_errors"] = dict(s["_errors"], projects="timeout")
    assert R._refused_wait(m, SMELTER, t, "v", s) == 64
    for v in m.refusals.values():
        v.pop("f")
    assert R._refused_wait(m, SMELTER, t, "v", levels(t, 9)) == 64


@test("want of people: asked again when there are more of them; a well's search and a goal met wait their time")
def _():
    t = NOW + 20 * DAY
    p = Proposal("training_squad", {"type": "training_squad"}, "r", 5)
    m = refused(p, "no dwarf fit to lead a squad", levels(NOW, 5))
    assert R._refused_wait(m, p, t, "v", levels(t, 8)) == 64
    assert R._refused_wait(m, p, t, "v", levels(t, 5, adults=27)) is None
    w = Proposal("well", {"type": "place_well"}, "r", 3)
    m = refused(w, "no open drop from a free floor inside the fort to clean water", levels(NOW, 5))
    assert R._refused_wait(m, w, t, "v", levels(t, 8, adults=27)) == 64
    m = Memory()
    R.note_refusal(m, p, {"ok": False, "error": "no dwarf waits", "nothing_to_do": True}, NOW, "v", state=levels(NOW, 5))
    assert R._refused_wait(m, p, t, "v", levels(t, 5, adults=27)) == 316


# --- the stuck sweep's clock ---------------------------------------------------------------

CISTERN = {"kind": "cistern", "id": "cistern", "key": "cistern:cistern", "state": "link", "since": NOW - 60 * DAY, "moved": NOW - 60 * DAY}


def sweep(m, days, danger=False):
    s = fort(NOW + days * DAY, stuck={"list": [dict(CISTERN)], "total": 1, "tick": NOW})
    s["others_on_map"] = {"threats_that_can_reach_dwarves": 1 if danger else 0}
    s["disposal"] = {}
    props, notes = [], []
    PS._stuck_rule(s, m, dict(PLANNER_CONFIG), props, notes)
    return props


@test("a thief for a day stops the clock of a cistern that stands still for that day, and does not set it back to nothing")
def _():
    m = Memory()
    assert not sweep(m, 0)                              # 60 days still
    assert not sweep(m, 10)
    assert not sweep(m, 11, danger=True)
    assert not sweep(m, 20)                             # 79 of its 84
    assert sweep(m, 26), m.stuck_seen                   # 85


@test("in a long siege nothing is nudged or given up, and its days don't count after it")
def _():
    m = Memory()
    sweep(m, 23)                                        # 83 still
    for d in range(24, 120, 3):
        assert not sweep(m, d, danger=True), d
    assert not sweep(m, 117)
    assert sweep(m, 120), m.stuck_seen


# --- an order at a magma smelter ---------------------------------------------------------------

@test("an order sent to the magma smelter is held under the key it is looked up by; its material is another key as ever")
def _():
    a = {"type": "work_order", "recipe": "smelt_ore", "material": "HEMATITE"}
    assert A.attempt_key(dict(a, magma="MagmaSmelter", share=True, approve=True)) == A.attempt_key(a)
    assert A.attempt_key(dict(a, material="LIMONITE")) != A.attempt_key(a)
    m, sent = Memory(), Proposal("smelt", dict(a, magma="MagmaSmelter"), "r", 4, True)
    for _i in range(3):
        A.record_no_effect(m, sent, NOW, fort())
    assert A.ledger_wait(m, Proposal("smelt", dict(a), "r", 4, True), fort(NOW + DAY), NOW + DAY)


# --- the crisis's brewing --------------------------------------------------------------------

@test("a crisis above the usual drink target, all plants kept for the kitchen: the fruit is brewed")
def _():
    def drinks(plants, fruit, drink):
        s = fort()
        n = s["dwarves"]["total"]
        s["stocks"] = dict(s["stocks"], drink=drink(n), prepared_meals=n * 50, plants=plants(n))
        s["supplies"] = dict(s.get("supplies") or {}, brewable_plants=plants(n), brewable_fruit=fruit(n), brewable_growths=fruit(n),
                             empty_barrels=500, empty_pots=0)
        s["orders"] = []
        m = Memory()
        m.crisis = {"since": abs_tick(s) - DAY, "why": "stress"}
        props, notes = plan(s, m, dict(PLANNER_CONFIG))
        return [p.action["recipe"] for p in props if p.rule == "drink"], [x for x in notes if "drink" in x]
    per = PLANNER_CONFIG["drink_per_dwarf"]
    got = drinks(lambda n: 4 * n, lambda n: 3 * n, lambda n: int(n * per * 1.3))
    assert got[0] == ["brew_drink_from_fruit"], got
    got = drinks(lambda n: 30 * n, lambda n: 3 * n, lambda n: int(n * per * 1.3))
    assert got[0] == ["brew_drink"], got                # plants to spare: as before


finish()
