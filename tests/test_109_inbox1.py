"""(0.109, inbox1) The suggestion inbox of 5 Dec: orders done and nothing changed.

  * the ledger's hold of an order booked with `approve` holds the one proposed
    without it (select() adds it after the hold was looked up);
  * furniture and mugs ordered again and again for what never gets them;
  * weaving for the mood reserve that adds no cloth to it.

    python tests/test_109_inbox1.py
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
from planner import PLANNER_CONFIG, Memory, record, select, abs_tick, note_cycle, TICKS_PER_DAY, TICKS_PER_YEAR  # noqa: E402
from planner_core import Proposal  # noqa: E402
from digest import normalize  # noqa: E402
import planner_attempts as A  # noqa: E402
import planner_moods as M  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
CFG = dict(PLANNER_CONFIG, max_actions_per_cycle=50, max_orders_per_game_day=50)


def fort(day=0):
    s = copy.deepcopy(BASE)
    t = 250 * TICKS_PER_YEAR + 200000 + int(day * TICKS_PER_DAY)
    s["date"] = dict(s["date"], year=t // TICKS_PER_YEAR, tick=t % TICKS_PER_YEAR)
    s["stone_use"] = {"usable": 300}
    s["orders"] = []
    s["planned"] = {"list": []}
    s["projects"] = {"open": []}
    return s


def racks(day, waiting):
    s = fort(day)
    s["projects"] = {"open": [{"id": i, "kind": "barracks", "phase": "furnish",
                               "furnish": {"placed": 5, "done": 2, "waiting": {"Weaponrack": n}}}
                              for i, n in waiting.items()]}
    return s


def rack_order(approve=False):
    a = {"type": "work_order", "recipe": "stone_weapon_rack", "amount": 3, "material": "INORGANIC:SILTSTONE"}
    return Proposal("furniture", dict(a, approve=True) if approve else a, "waiting for 3 weaponrack(s)", 3, True)


def held(p, s, m, cfg=CFG):
    m.last_fired.clear()
    m.refusals.clear()
    m.refusal_streaks.clear()
    allowed, h = select([p], s, m, cfg)
    return not allowed, h


def order_gone(m, make, day, oid, before, after, cfg=CFG):
    """Placed and approved, gone from the next report, and read again 3 days on."""
    record([(make(True), {"ok": True, "order_id": oid})], racks(day, before), m, cfg)
    note_cycle(racks(day + 0.5, before), m, cfg)
    note_cycle(racks(day + 3.5, after), m, cfg)
    return day + 4


@test("the ledger's key: an order approved as it is placed is the order proposed")
def _():
    assert A.attempt_key(rack_order(True)) == A.attempt_key(rack_order())
    other = {"type": "pit_prisoners", "approve": True}
    assert A.attempt_key(other) != A.attempt_key({"type": "pit_prisoners"}), "only a work order's"


@test("three orders of racks and the same three still wait: held; a piece taken or a new level lets it go")
def _():
    m, day = Memory(), 0
    for i in range(3):
        assert not held(rack_order(), racks(day, {7: 3}), m)[0], i
        day = order_gone(m, rack_order, day, 100 + i, {7: 3}, {7: 3})
    got, why = held(rack_order(), racks(day, {7: 3}), m)
    assert got and any("still waits" in w for w in why), why
    for change in ({7: 2}, {7: 3, 9: 1}):
        m2 = copy.deepcopy(m)
        note_cycle(racks(day, change), m2, CFG)
        assert not held(rack_order(), racks(day, change), m2)[0], change
    note_cycle(racks(day, {7: 3}), m, CFG)
    assert held(rack_order(), racks(day, {7: 3}), m)[0], "nothing changed: held on"


@test("racks that reach a level are never counted, nor before the settling days; the switch off: as before")
def _():
    m, day = Memory(), 0
    for i in range(4):
        day = order_gone(m, rack_order, day, 200 + i, {7: 3}, {7: 2})
    assert not held(rack_order(), racks(day, {7: 3}), m)[0]
    m = Memory()
    record([(rack_order(True), {"ok": True, "order_id": 1})], racks(0, {7: 3}), m, CFG)
    note_cycle(racks(0.5, {7: 3}), m, CFG)
    note_cycle(racks(1.5, {7: 3}), m, CFG)
    assert A.ledger_book(m)[A.attempt_key(rack_order())]["o"] == "ok", "a day after it left: not judged yet"
    off, m, day = dict(CFG, upkeep_order_waits_on=False), Memory(), 0
    for i in range(4):
        day = order_gone(m, rack_order, day, 300 + i, {7: 3}, {7: 3}, off)
    assert not held(rack_order(), racks(day, {7: 3}), m, off)[0]


@test("mugs ordered three times and the tavern still has none: held, until it gets one")
def _():
    def tav(day, have):
        s = fort(day)
        s["locations"] = {"count": {"INN_TAVERN": 1}, "list": [{"type": "INN_TAVERN", "have": {"goblets": have},
                                                                "want": {"goblets": 10}}]}
        return s
    p = Proposal("tavern", {"type": "work_order", "recipe": "stone_mugs", "amount": 10}, "0 of 10", 6, True)
    m, day = Memory(), 0
    for i in range(3):
        record([(p, {"ok": True, "order_id": 400 + i})], tav(day, 0), m, CFG)
        note_cycle(tav(day + 0.5, 0), m, CFG)
        note_cycle(tav(day + 3, 0), m, CFG)
        day += 4
    assert held(p, tav(day, 0), m)[0]
    note_cycle(tav(day, 1), m, CFG)
    assert not held(p, tav(day, 1), m)[0]


@test("mechanisms for a planned well are not judged by the well: the gates ask the same order")
def _():
    import order_effect as OE
    s = fort()
    s["planned"] = {"list": [{"id": 4, "kind": "Well", "items": [{"want": "1 Mechanism"}]}]}
    assert OE.waiting_for(s, "planned_parts", "mechanisms") is None
    s["planned"] = {"list": [{"id": 5, "kind": "Bed", "items": [{"want": "1 Bed"}]}]}
    assert OE.waiting_for(s, "planned_parts", "wooden_bed") == {"b5": 1}


def cloth(day, silk, thread=3, plant=9):
    s = fort(day)
    s["supplies"] = dict(s["supplies"], cloth_kinds={"plant": plant, "yarn": 9, "silk": silk},
                         thread_kinds={"plant": 0, "yarn": 0, "silk": thread}, cloth_part={})
    s["buildings"] = dict(s["buildings"], workshops=dict(s["buildings"].get("workshops") or {}, Loom=1))
    return s


@test("silk woven and used at once is no order that made nothing (the ledger); woven from no thread it is")
def _():
    p = Proposal("cloth", {"type": "work_order", "recipe": "weave_silk_cloth", "amount": 1}, "", 5, True)
    for after, want in ((2, "ok"), (3, "none")):
        m = Memory()
        record([(p, {"ok": True, "order_id": 9})], cloth(0, 2, 3, plant=5), m, CFG)
        note_cycle(cloth(1, 2, after, plant=20), m, CFG)       # other cloth came: not this order's
        assert A.ledger_book(m)[A.attempt_key(p)]["o"] == want, (after, A.ledger_book(m))


def silk_orders(s, m, cfg):
    props, notes = [], []
    M._mood_reserve_rule(normalize(s), m, cfg, props, notes)
    return [p for p in props if p.action.get("recipe") == "weave_silk_cloth"], notes


@test("the mood reserve's silk: three weaves that add none rest it 28 days, then 56; one added, or one used, ends it")
def _():
    m, day, placed, said = Memory(), 0, [], []
    for _i in range(400):                       # 200 days, two reports a day, each order done by the next
        got, notes = silk_orders(cloth(day, 2), m, CFG)
        said += [n for n in notes if "none is woven" in n]
        if got:
            placed.append(day)
            record([(got[0], {"ok": True, "order_id": 500 + _i})], cloth(day, 2), m, CFG)
        day += 0.5
    assert len(placed) == 9 and len(said) == 3, (placed, said)
    gaps = [b - a for a, b in zip(placed, placed[1:]) if b - a > 5]
    assert gaps == sorted(gaps) and 28 <= gaps[0] < 30 and 56 <= gaps[1] < 58, gaps
    assert not silk_orders(cloth(day, 2), m, CFG)[0]
    assert silk_orders(cloth(day, 1), m, CFG)[0], "one was used: replaced"
    # weaving that adds cloth is never rested, nor with the switch off
    for grows, cfg in ((True, CFG), (False, dict(CFG, upkeep_weave_rest_on=False))):
        m, day = Memory(), 0
        for i in range(8):
            got, _n = silk_orders(cloth(day, 0), m, cfg)
            assert got, (grows, i)
            record([(got[0], {"ok": True, "order_id": 700 + i})], cloth(day, 0), m, cfg)
            if grows:
                silk_orders(cloth(day + 0.2, 1), m, cfg)
            day += 0.5


@test("a rested weave does not hold back the reserve's other steps")
def _():
    m = Memory()
    s = cloth(0, 2)
    s["supplies"] = dict(s["supplies"], hides=3)
    s["buildings"]["workshops"]["Tanners"] = 1
    s["stocks"] = dict(s["stocks"], leather=0)
    m.reserve_process["weave_silk_cloth"] = {"until": abs_tick(s) + 9999, "have": 2, "fruitless": 3, "rests": 1}
    props = []
    M._mood_reserve_rule(normalize(s), m, CFG, props, [])
    assert props and not any("silk" in str(p.action.get("recipe")) or p.action.get("recipe") == "collect_webs"
                             for p in props), [p.action for p in props]


if __name__ == "__main__":
    finish()
