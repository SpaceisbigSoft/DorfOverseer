"""(0.110, 3.1) Orders that end: brain/planner_order_life.py. The night of 24 Dec: 66 gem setting orders "never moved".

    python tests/test_110_orders_end.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import planner  # noqa: E402
import planner_order_life as L  # noqa: E402
from order_check import drink_fruit_rule  # noqa: E402
from planner import note_cycle, record, select  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG, Proposal  # noqa: E402
from planner_core_base import abs_tick  # noqa: E402

DAY = 1200
OFF = {**PLANNER_CONFIG, "orders_end_on": False}
SARD = "INORGANIC:SARDONYX"


def fort(day=100, orders=(), cut=None, cut_all=None, **more):
    s = {"date": {"year": 251, "tick": day * DAY}, "bridge_version": "0.110.0", "supplies": {"fuel": 9}, "stocks": {"wood": 90},
         "buildings": {"workshops": {"Jewelers": 1, "Kitchen": 1, "Carpenters": 1}}, "dwarves": {"total": 80}, "tools": {"autogems": None},
         "trade": {"goods": 100}, "orders": [dict(by_ai=True, active=True, validated=True, **o) for o in orders]}
    if cut is not None:
        s["stock_word"] = {"cut": {SARD: {"n": cut, "reach": cut}, "INORGANIC:ONYX": {"n": 4, "reach": 4}},
                           "cut_all": {SARD: cut, "INORGANIC:ONYX": 4} if cut_all is None else cut_all}
    s.update(more)
    return s


def rules(s, m, cfg=PLANNER_CONFIG, out=None):
    out, ctx, notes = out if out is not None else [], NS(memory=m, cfg=cfg), []
    for fn in (L.end_rule, L.gate_rule, L.cause_filter):
        fn(s, ctx, out, notes)
    return out, notes


def encrust(left=2):
    return {"id": 11, "recipe": "encrust_goods", "material": SARD, "amount_left": left, "amount_total": 2,
            "jobs": {"n": 1, "working": 0, "holders": 20}}


@test("gem setting ends when its gems are set, though DF counts nothing down; it is no stuck order and its recipe not held")
def _():
    m = Memory()
    note_cycle(fort(100, [encrust()], 9), m)
    assert not rules(fort(100, [encrust()], 9), m)[0]
    s = fort(130, [encrust()], 8)
    note_cycle(s, m)
    assert not rules(s, m)[0] and m.order_watch["11"]["since"] == abs_tick(s), "one set after 30 days: it moves"
    s = fort(133, [encrust()], 7)
    note_cycle(s, m)
    out, _n = rules(s, m)
    assert [p.action for p in out] == [{"type": "cancel_work_order", "order_id": 11}] and "2 set of 2" in out[0].reason, out
    record([(out[0], {"ok": True})], s, m)
    s = fort(134, [], 7)
    note_cycle(s, m)
    assert s["order_life"]["gems_set"] == 2 and s["order_life"]["stuck"] == 0 and not m.stuck_cancelled, s["order_life"]


@test("the last gem of a kind set, a bridge that counts no gems by kind, gems cut meanwhile, nothing set at all")
def _():
    m = Memory()
    note_cycle(fort(100, [encrust()], 1), m)
    s = fort(103, [encrust()], 0)
    note_cycle(s, m)
    assert "no gem of the kind is left" in rules(s, m)[0][0].reason
    m = Memory()
    note_cycle(fort(100, [encrust()]), m)
    s = fort(110, [encrust()])
    note_cycle(s, m)
    assert not rules(s, m)[0]
    s = fort(128, [encrust()])
    note_cycle(s, m)
    out = rules(s, m)[0]
    assert len(out) == 1 and "stuck" not in out[0].action
    m = Memory()
    for day, n in ((100, 5), (101, 9), (102, 8)):
        s = fort(day, [encrust()], n)
        note_cycle(s, m)
    assert m.ext["order_life"]["open"]["11"]["set"] == 1 and not rules(s, m)[0]
    s = fort(160, [encrust()], 8)
    note_cycle(s, m)
    assert m.order_watch["11"]["since"] == abs_tick(fort(102)), "nothing set for 28 days: the stuck rules have it"


def stuck(s, m, oid, recipe, cfg=PLANNER_CONFIG):
    p = Proposal("stuck_order", {"type": "cancel_work_order", "order_id": oid, "stuck": recipe}, "it hasn't moved in 28 days", 6)
    L.cause_filter(s, NS(memory=m, cfg=cfg), [p], [])
    record([(p, {"ok": True})], s, m, cfg)
    return p.reason


@test("none of three ever: said, held for 112 days with the cause, then one piece is tried; a piece made ends it")
def _():
    m = Memory()
    for i in range(3):
        o = {"id": 20 + i, "recipe": "wooden_splint", "amount_left": 5, "amount_total": 5, "jobs": {"n": 1, "working": 0, "holders": 12}}
        s = fort(100 + 30 * i, [o])
        note_cycle(s, m)
        why = stuck(s, m, 20 + i, "wooden_splint")
        assert "for want of hands: its job waited at the bench, 12 dwarves" in why, why
        s = fort(101 + 30 * i)
        notes = note_cycle(s, m)
        assert s["order_life"]["never"] == (["wooden_splint"] if i == 2 else []), s["order_life"]
    assert any("never made: wooden splint" in n for n in notes) and s["order_life"]["causes"] == {"hands": 3}

    def ask(day, cfg=PLANNER_CONFIG, rule="mandates_like"):          # (the wounded's own waits a week: test_110_orders_r3)
        s = fort(day)
        p = Proposal(rule, {"type": "work_order", "recipe": "wooden_splint", "amount": 5}, "x", 2, True)
        return planner.order_gate(p, s, m, cfg, abs_tick(s)), p.action["amount"]
    assert "none of the 3" in (ask(240)[0] or "")
    assert "none of the 3" not in (ask(240, OFF)[0] or "")
    assert ask(275) == (None, 1)
    o = {"id": 30, "recipe": "wooden_splint", "amount_left": 1, "amount_total": 1, "jobs": {"n": 1, "working": 1}}
    note_cycle(fort(275, [o]), m)
    s = fort(277)
    note_cycle(s, m)
    assert s["order_life"]["never"] == [] and ask(278) == (None, 5)


@test("drink, meals and the waiting dead's slabs are never held by it; an order taken off for another cause is no failure")
def _():
    m = Memory()
    m.ext["order_tally"] = {"by": {r: [4, 0, 4, abs_tick(fort(99)), "hands"] for r in ("brew_drink", "stone_slab", "mechanisms")}, "recent": ""}
    s = fort(100, dead={"ghosts": 1})

    def held(r):
        return L.never_held(Proposal("x", {"type": "work_order", "recipe": r, "amount": 1}, "", 3, True), s, m, PLANNER_CONFIG, abs_tick(s))
    assert held("brew_drink") is None and held("stone_slab") is None and held("mechanisms")
    m = Memory()
    for i in range(4):
        o = {"id": 40 + i, "recipe": "stone_crafts", "amount_left": 5, "amount_total": 5}
        s = fort(100 + i, [o])
        note_cycle(s, m)
        record([(Proposal("sale_yields", {"type": "cancel_work_order", "order_id": 40 + i}, "", 3), {"ok": True})], s, m)
    s = fort(110)
    note_cycle(s, m)
    assert s["order_life"]["never"] == [] and s["order_life"]["ended"] == 0, s["order_life"]


@test("a meal that stood five days at a kitchen for skilled cooks only: any cook again, and the gate stays down eight weeks")
def _():
    o = {"id": 50, "recipe": "prepare_fine_meal", "amount_left": 28, "amount_total": 39,
         "jobs": {"n": 1, "working": 0, "holders": 26, "min_skill": 7}}
    sup = {"cooks": {"kitchen_min": 7, "best": 9}}
    m = Memory()
    note_cycle(fort(100, [o], supplies=sup), m)
    s = fort(104, [o], supplies=sup)
    note_cycle(s, m)
    assert not rules(s, m)[0]
    s = fort(105, [o], supplies=sup)
    note_cycle(s, m)
    out, _n = rules(s, m)
    assert [p.action for p in out] == [{"type": "kitchen_skill", "min_level": 0}], out
    record([(out[0], {"ok": True, "min_level": 0})], s, m)

    def raised(day, low=0):
        s = fort(day, [o], supplies={"cooks": {"kitchen_min": low, "best": 9}})
        note_cycle(s, m)
        return [p.action["min_level"] for p in rules(s, m, out=[Proposal("good_cooks", {"type": "kitchen_skill", "min_level": 7}, "", 4)])[0]]
    assert raised(106) == [] and raised(110) == [] and raised(163) == [7]
    # "ok" and the kitchen still shut (the merged review): asked again after a day, then two; a rest cut short likewise
    m = Memory()
    for day, want in ((100, []), (105, [0]), (105.5, []), (106, [0]), (107, []), (108, [0])):
        s = fort(day, [o], supplies=sup)
        s["date"]["tick"] = int(day * DAY)
        note_cycle(s, m)
        out = rules(s, m)[0]
        assert [p.action["min_level"] for p in out] == want, (day, out, m.ext["order_life"])
        record([(p, {"ok": True}) for p in out], s, m)
    assert raised(109) == [], "open now: the rest begins"
    assert rules(fort(112, [o], supplies=sup), m)[0][0].action == {"type": "kitchen_skill", "min_level": 0}


@test("a fruit brew that used up what fruit there was is done; one that never began holds its recipe as before")
def _():
    for left, stuck_ in ((2, False), (5, True)):
        out = []
        o = {"id": 60, "recipe": "brew_drink_from_fruit", "amount_left": left, "amount_total": 5}
        drink_fruit_rule(fort(100, [o], supplies={"brewable_growths": 0}), Memory(), out)
        assert ("stuck" in out[0].action) is stuck_, out[0].action
    out = []
    drink_fruit_rule(fort(100, [dict(o, amount_left=2)], supplies={"brewable_growths": 0}), Memory(), out, OFF)
    assert "stuck" in out[0].action, "switched off: as before"


@test("the switch off: no book, no word; and the books stay small")
def _():
    m = Memory()
    s = fort(100, [encrust()], 9)
    note_cycle(s, m)
    note_cycle(s, m, OFF)
    assert "order_life" not in m.ext and "order_tally" not in m.ext and not rules(s, m, OFF)[0]
    import json
    m = Memory()
    for day in range(300):
        os_ = [{"id": day * 20 + i, "recipe": f"some_recipe_{(day + i) % 90}", "amount_left": 5, "amount_total": 5} for i in range(20)]
        note_cycle(fort(day, os_), m)
    assert len(json.dumps(m.ext["order_life"])) < 4096 and len(json.dumps(m.ext["order_tally"])) < 4096, \
        [len(json.dumps(m.ext[k])) for k in ("order_life", "order_tally")]


if __name__ == "__main__":
    finish()
