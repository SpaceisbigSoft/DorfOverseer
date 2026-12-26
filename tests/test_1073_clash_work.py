"""(0.107.3) Work rules that fought each other over the same stone, benches, miners and
slots (brain/planner_work_clash.py and what it touches). The state is B's, 2 Limestone 250
(23 Dec): 9 dwarves, 9 boulders the masons may use, 7 of them claimed by crafts.

    python tests/test_1073_clash_work.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402
import planner_firstyear as FY  # noqa: E402
import planner_trade_terms as TT  # noqa: E402
from features import f_wood  # noqa: E402
from planner import Memory, PLANNER_CONFIG, note_cycle, plan, record, select  # noqa: E402
from planner_building_rooms import _dig_stall_rule  # noqa: E402
from planner_core import Proposal, TICKS_PER_DAY, _refused_wait, abs_tick, note_refusal  # noqa: E402

B250 = json.loads(gzip.decompress((ROOT / "tests/fixtures/f1073/b-y250-autumn.json.gz").read_bytes()))
CFG = PLANNER_CONFIG


def fort(day=0, **kw):
    s = copy.deepcopy(B250)
    s["date"]["tick"] += day * TICKS_PER_DAY
    s["wall_time"] = 1000.0 + day * 13
    s.update(kw)
    return s


def order(rule, recipe, n, pri=3, **kw):
    return Proposal(rule, {"type": "work_order", "recipe": recipe, "amount": n, **kw}, "why", pri, True)


def rich(**kw):
    """B with stone and every shop, nothing on order."""
    s = fort(orders=[], **kw)
    s["stone_use"] = dict(s["stone_use"], usable=200)
    s["buildings"]["workshops"]["Mechanics"] = 1
    s.pop("order_desk", None)
    return s


def went(props, s=None, cfg=CFG, m=None):
    ok, held = select(props, s or rich(), m or Memory(), cfg)
    return [(p.rule, p.action["recipe"], p.action["amount"]) for p in ok if p.action["type"] == "work_order"], held


@test("the same beds asked for by two rules in one cycle: one order (12 pairs in six forts)")
def _():
    pair = lambda: [order("planned_parts", "wooden_bed", 4), order("furniture", "wooden_bed", 6)]  # noqa: E731
    got, held = went(pair())
    assert got == [("planned_parts", "wooden_bed", 6)], (got, held)
    assert any("one order with planned_parts" in h for h in held), held
    assert len(went(pair(), cfg=dict(CFG, upkeep_one_order=False))[0]) == 2


@test("two different needs for one part are added up, a mood's own order is left alone")
def _():
    got, held = went([order("hospital", "wooden_bucket", 3), order("well_parts", "wooden_bucket", 1)])
    assert got == [("hospital", "wooden_bucket", 4)], (got, held)
    got, held = went([order("planned_parts", "stone_blocks", 2), order("mood_reserve", "stone_blocks", 3)])
    assert len(got) == 2, (got, held)


@test("wood beside stone: only what the first order leaves short; the fort's own stone is kept")
def _():
    got, held = went([order("planned_parts", "stone_door", 5), order("furniture", "wooden_door", 5)])
    assert got == [("planned_parts", "stone_door", 5)], (got, held)
    got, _h = went([order("planned_parts", "stone_door", 5), order("furniture", "wooden_door", 8)])
    assert got == [("planned_parts", "stone_door", 5), ("furniture", "wooden_door", 3)], got
    ps = [order("planned_parts", "stone_table", 4),
          order("furniture", "stone_table", 4, material="INORGANIC:SILTSTONE")]
    ok, _h = select(ps, rich(), Memory(), CFG)
    assert [p.action.get("material") for p in ok] == ["INORGANIC:SILTSTONE"], ok


@test("crafts to sell claim no stone from the mechanisms and tables the fort waits for (B's real state)")
def _():
    def parts(cfg):
        # (the slots by priority: with survival and defence first the well's and the gates' own
        # rules order the mechanisms, and this is about the stone)
        cfg, m, out, off = dict(cfg, upkeep_first_on=False), Memory(), set(), set()
        for day in range(4):
            s = fort(day)
            s["orders"] = [o for o in s["orders"] if o["id"] not in off]
            s["buildings"]["workshops"]["Mechanics"] = 1
            note_cycle(s, m)
            ps, _n = plan(s, m, cfg)
            ok, held = select(ps, s, m, cfg)
            record([(p, {"ok": True}) for p in ok], s, m)
            off |= {p.action["order_id"] for p in ok if p.action["type"] == "cancel_work_order"}
            out |= {p.action.get("recipe") for p in ok if p.rule in ("planned_parts", "furniture", "mechanisms")}
        return out
    # (0.114: up to three mechanisms for a gate wait for no claim at all: the yielding is seen with that switched off)
    old = dict(CFG, finished_guard_on=False)
    assert "mechanisms" in parts(old), parts(old)
    assert "mechanisms" not in parts(dict(old, upkeep_sale_yields=False))
    assert "mechanisms" in parts(CFG) and "mechanisms" in parts(dict(CFG, upkeep_sale_yields=False))


@test("...but crafts still wait for the stone the needed things claim")
def _():
    s = rich()
    s["stone_use"]["usable"] = 5
    s["orders"] = [{"id": 1, "by_ai": True, "recipe": "stone_table", "amount_left": 5, "validated": True}]
    assert went([order("trinket_orders", "stone_crafts", 20)], s)[0] == []
    s["orders"][0]["recipe"] = "stone_crafts"
    assert went([order("trinket_orders", "stone_ring", 20)], s)[0] == []
    # (0.107.4) a needed order: the crafts are taken off first, then it goes
    s["orders"] = [{"id": 1, "by_ai": True, "recipe": "stone_crafts", "amount_left": 5, "validated": True}]
    ok, _held = select([order("planned_parts", "stone_table", 2)], s, Memory(), CFG)
    assert [p.action["type"] for p in ok] == ["cancel_work_order"], ok
    s["orders"] = []
    assert went([order("planned_parts", "stone_table", 2)], s)[0]


def level(i, kind, dug, total, **kw):
    return dict({"id": i, "kind": kind, "phase": "dig", "dig": {"dug": dug, "total": total, "queued": 1}}, **kw)


def raises(days, levels, cfg=CFG, **state):
    """{project: [(day, priority)]} of the raises, each answered ok; levels(day) gives the open levels."""
    m, out = Memory(), {}
    for day in range(days):
        s, ps = fort(day, **state), []
        _dig_stall_rule(s, m, cfg, levels(day), ps, [])
        ps = [p for p in ps if p.action["type"] == "prioritize_dig"]
        record([(p, {"ok": True, "priority": p.action["priority"], "tiles": 5}) for p in ps], s, m)
        for p in ps:
            out.setdefault(p.action["project_id"], []).append((day, p.action["priority"]))
    return out


@test("a level left for an urgent one is not raised before it while the urgent one gets on")
def _():
    def busy(day):
        return [level(7, "dining", 98, 137), level(8, "workshops", day + 1, 90, urgent=True)]
    got = raises(27, busy)
    assert 7 not in got, got
    late = raises(60, busy)[7]
    assert late[0][0] >= 28 and {p for _d, p in late} == {2}, late        # (then beside it, never before it)
    old = raises(27, busy, dict(CFG, upkeep_dig_yield_days=0))[7]
    assert old[0] == (7, 2) and (14, 1) in old, old
    alone = raises(27, lambda day: [level(7, "dining", 98, 137)])[7]
    assert alone[:2] == [(7, 2), (14, 1)], alone


@test("an urgent level that stands still holds nobody back")
def _():
    got = raises(27, lambda day: [level(7, "dining", 98, 137), level(8, "workshops", 5, 90, urgent=True)])
    assert got[7][0][0] <= 8 and {p for _d, p in got[7]} == {2}, got


@test("tombs with nobody to bury are no miners' first work; with a body they are")
def _():
    lv = lambda day: [level(12, "tombs", 2, 106)]  # noqa: E731
    assert not raises(6, lv, dead={"unburied": 0, "ghosts": 0, "free_tombs": 0})
    assert raises(6, lv, dead={"unburied": 1, "ghosts": 0, "free_tombs": 0})[12][0][1] == 2
    assert raises(6, lv, dead={})[12]                       # unread: as before


@test("the month's 60 tiles over the water done says nothing of the ice's 120")
def _():
    s, m = fort(), Memory()
    now = abs_tick(s)
    act = {"type": "restrict_water", "levels": [170, 169], "x": 124, "y": 168, "radius": 60}
    month = Proposal("water_traffic", act, "why", 6)
    note_refusal(m, month, {"ok": True, "marked": 4}, now, "v")
    assert _refused_wait(m, month, now, "v")
    ice = Proposal("ice_traffic", dict(act, radius=120), "why", 2)
    assert _refused_wait(m, ice, now, "v") is None
    assert _refused_wait(m, Proposal("ice_traffic", dict(act), "why", 2), now, "v")


@test("the missing basic shops don't wait on another level the game refuses")
def _():
    def asked(refused):
        s, m = fort(), Memory()
        s["projects"] = dict(s["projects"], open=[])
        s["buildings"]["workshops"].pop("Craftsdwarfs", None)
        other = Proposal("industry", {"type": "start_project", "kind": "workshops", "shops": ["Fishery"]}, "why", 3)
        if refused:
            for _i in range(5):
                note_refusal(m, other, {"ok": False, "error": "no safe level found"}, abs_tick(s), s.get("bridge_version"))
        ps = [other]
        FY.basics_rule(s, m, CFG, ps)
        FY.order_filter(s, m, CFG, ps, [])
        return [(p.rule, "Craftsdwarfs" in p.action["shops"]) for p in ps]
    assert asked(False) == [("industry", True)], asked(False)
    assert asked(True) == [("industry", False), ("firstyear_basics", True)], asked(True)


def mugs(orders, crafts=1, day=0, had=None, props=()):
    s = rich(day=day)
    s["orders"], s["trade"] = orders, {"depot": True, "goods": 3, "at_depot": 0, "caravans": []}
    s["buildings"]["workshops"]["Craftsdwarfs"] = crafts
    m = Memory()
    m.ext["trade"] = {"first_goods": had or []}
    ctx, ps = SimpleNamespace(cfg=CFG, memory=m), list(props)
    TT.first_goods_rule(s, ctx, ps, [])
    ps.append(order("trinket_orders", "wood_crafts", 15, 5))
    TT.first_goods_filter(s, ctx, ps, [])
    return [p.rule for p in ps]


@test("the autumn caravan's mugs don't wait for the dwarves' trinkets, and no trinkets go in before them")
def _():
    own = [{"id": 3, "by_ai": True, "recipe": "stone_crafts", "amount_left": 7}]
    assert mugs(own) == ["first_goods"], mugs(own)
    assert mugs(own, crafts=2) == ["first_goods", "trinket_orders"]
    s0 = abs_tick(fort())
    cups = [{"id": 4, "by_ai": True, "recipe": "stone_mugs", "amount_left": 7}]
    assert mugs(cups, had=[s0 - TICKS_PER_DAY]) == []
    assert mugs(cups) == ["trinket_orders"]                 # a tavern's mugs: nothing to do with the caravan
    assert mugs([], had=[s0 - TICKS_PER_DAY]) == ["trinket_orders"]        # made: the trinkets again


@test("a dozen near trees nobody can cut don't end the felling for good")
def _():
    def near(days, near_open=0):
        s, m = fort(civ_alert=False), Memory()
        s["stocks"]["wood"] = 3
        s["supplies"]["wood_reach"] = 3
        s["wood"] = {"open": 14, "near_open": near_open, "near_all": 12, "near_trees": 9, "taken": 0, "trees_removed": 5,
                     "cutters": [{"id": 1, "axe": True}], "mode": "OnlySelectedDoesThis",
                     "axes": {"all": 2, "held": 1, "free": 1, "claimed": 0, "far": 0}}
        m.ext["wood"] = {"at": abs_tick(s) - days * TICKS_PER_DAY, "felled": 5, "calm": True}
        ps = []
        f_wood._wood_rule(s, SimpleNamespace(cfg=CFG, memory=m), ps, [])
        return [p.action["count"] for p in ps if p.rule == "fell_near"]
    assert near(3) == [] and near(20) == [3], (near(3), near(20))
    assert near(20, near_open=2) == []


if __name__ == "__main__":
    finish()
