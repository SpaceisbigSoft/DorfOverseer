"""(0.110, second round) What two reviews found in the order holds: planner_stock_word, planner_order_life, order_check.

    python tests/test_110_orders_review.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import planner  # noqa: E402
import planner_order_life as L  # noqa: E402
import planner_stock_word as W  # noqa: E402
import test_110_orders_end as E  # noqa: E402
import test_110_orders_stock_word as T  # noqa: E402
from planner import note_cycle, record  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG as CFG, Proposal  # noqa: E402
from planner_core_base import abs_tick  # noqa: E402

DAY, MAG, HEM = T.DAY, T.MAG, T.HEM
SMELT = {"id": 7, "recipe": "smelt_ore", "material": MAG, "amount_left": 10, "amount_total": 10, "jobs": {"n": 1, "working": 0, "holders": 27}}
IRON = "INORGANIC:IRON"


def off(s, m):
    out = []
    W.drop_rule(s, NS(memory=m, cfg=CFG), out, [])
    return [p.action.get("order_id") for p in out if p.rule == "stock_word"]


def dead(m, heap, s, n):
    m.ext.setdefault("stock_word", {}).setdefault("heaps", {})[heap] = {
        "dead": n, "at": abs_tick(s), "until": abs_tick(s) + 28 * DAY, "times": 1, "why": "x"}


@test("a mood's and a mandate's order on a heap written off stays on the list; any other of the AI's goes")
def _():
    for rule, want in (("mood", []), ("mandate", []), ("cloth", [5])):
        m, s = Memory(), T.fort()
        dead(m, "thread:plant", s, 12)
        note_cycle(s, m)
        p = Proposal(rule, {"type": "work_order", "recipe": "weave_plant_cloth", "amount": 1}, "x", 1, True)
        record([(p, {"ok": True, "order_id": 5})], s, m)
        s = T.fort(day=101, orders=[{"id": 5, "recipe": "weave_plant_cloth", "amount_left": 1, "amount_total": 1}])
        note_cycle(s, m)
        assert off(s, m) == want, (rule, off(s, m))


@test("no fuel is no word against the ore, no coke on the coal, no bone on the gem; the goods named in the reason are")
def _():
    row = lambda job, why: {"job": job, "why": why}
    assert not W.refused("ore:MAGNETITE", row("Smelt magnetite ore", "Needs refined coal"))
    assert W.refused("ore:MAGNETITE", row("Smelt magnetite ore", "Needs magnetite ore"))
    assert not W.refused("coal:COAL_BITUMINOUS", row("Make coke from bituminous coal", "Needs refined coal"))
    assert not W.refused("cut:INORGANIC:SARDONYX", row("Encrust finished goods with sardonyx", "Needs improvable finished goods"))
    assert W.refused("cut:INORGANIC:SARDONYX", row("Encrust finished goods with sardonyx", "Needs gem sardonyxes"))
    assert not W.refused("milk", row("Milk creature", "Needs empty bucket")) and W.refused("milk", row("Milk creature", "No creature"))
    assert W.refused("thread:plant", row("Weave cloth", "Needs plant thread")) and W.refused("wool", row("Shear animal", "No creature"))


@test("an order with no job, no known worker, no fuel or a bench for a few only writes nothing off")
def _():
    for jobs, more in (({}, {}), ({"n": 0}, {}), ({"n": 1, "working": 0}, {}), ({"n": 1, "holders": 9, "min_skill": 5}, {}),
                       ({"n": 1, "holders": 9}, {"supplies": {"fuel": 0}})):
        m, s = Memory(), T.fort(orders=[dict(SMELT, jobs=jobs)], **more)
        note_cycle(s, m)
        T.give_up(s, m, 7, "smelt_ore")
        assert not m.ext["stock_word"].get("heaps"), (jobs, more)


@test("thread nobody had time for is not written off while the benches wait for hands; an ore is, the next one takes its place")
def _():
    for o, heaps in (({"id": 5, "recipe": "weave_plant_cloth", "amount_left": 5, "amount_total": 5, "jobs": {"n": 1, "holders": 9}}, []),
                     (SMELT, ["ore:MAGNETITE"])):
        m, s = Memory(), T.fort(orders=[o])
        note_cycle(s, m)
        s["order_hands"] = {"luxury_waits": True}
        T.give_up(s, m, o["id"], o["recipe"])
        assert list(m.ext["stock_word"].get("heaps") or {}) == heaps, m.ext["stock_word"]


@test("new magnetite after a write-off is ordered, not only wished for; and again when its time is over, even stuck twice")
def _():
    m, s = Memory(), T.fort(orders=[SMELT])
    note_cycle(s, m)
    T.give_up(s, m, 7, "smelt_ore")
    s = T.fort(day=102)
    s["industry"]["ore_stock_by"]["MAGNETITE"]["n"] = 60
    note_cycle(s, m)
    ok, held = T.asked(s, m, T.smelt(s, m)[0])
    assert ok and ok[0].action["material"] == MAG, held
    for day in (129, 186):
        s = T.fort(day=day)
        note_cycle(s, m)
        ok, held = T.asked(s, m, T.smelt(s, m)[0])
        assert ok and ok[0].action["material"] == MAG, (day, held)
        s = T.fort(day=day, orders=[SMELT])
        note_cycle(s, m)
        T.give_up(s, m, 7, "smelt_ore")
        s = T.fort(day=day + 1)
        note_cycle(s, m)
        assert T.asked(s, m, T.smelt(s, m)[0])[0][0].action["material"] == HEM


@test("a refusal before a piece was made doesn't count with one after it")
def _():
    o, onyx = {"id": 9, "recipe": "cut_gems", "material": "INORGANIC:PICTURE JASPER", "amount_total": 7}, [dict(T.JASPER, n=1)]
    m = Memory()
    for day, left, c in ((97, 7, []), (99, 7, onyx), (101, 6, []), (103, 6, onyx)):
        note_cycle(T.fort(day=day, orders=[dict(o, amount_left=left)], cancels=c), m)
        assert not m.ext["stock_word"].get("heaps"), day
    note_cycle(T.fort(day=105, orders=[dict(o, amount_left=6)], cancels=onyx), m)
    assert list(m.ext["stock_word"]["heaps"]) == ["rough:INORGANIC:PICTURE JASPER"]


@test("bars written off: orders share what is left, by the bars each piece takes")
def _():
    def ask(bars, n, orders=(), amount=5):
        m = Memory()
        s = T.fort(orders=orders, military={"gear": {"bars": {"IRON": bars}, "all_bars": {"IRON": bars}}})
        dead(m, "bars:IRON", s, n)
        note_cycle(s, m)
        p = Proposal("military_gear", {"type": "work_order", "recipe": "metal_breastplate", "amount": amount, "material": IRON}, "x", 3, True)
        return planner.order_gate(p, s, m, CFG, abs_tick(s)), p.action["amount"]
    per = CFG["gear_bars"]["body"]
    assert per > 1
    assert ask(10 + per - 1, 10)[0] and ask(10 + per, 10) == (None, 1) and ask(10 + 3 * per, 10) == (None, 3)
    o = {"id": 3, "recipe": "metal_breastplate", "material": IRON, "amount_left": 2, "amount_total": 2}
    assert ask(10 + 3 * per, 10, [o]) == (None, 1) and ask(10 + 2 * per, 10, [o])[0]


@test("three smelting orders in magnetite came to nothing: hematite is smelted all the same; a gate's lever and bare soldiers' arms too")
def _():
    m, s = Memory(), T.fort()
    row = [3, 0, 3, abs_tick(T.fort(day=80)), "hands"]
    m.ext["order_tally"] = {"by": {r: list(row) for r in ("smelt_ore", "mechanisms", "metal_battle_axe", "wooden_splint")}, "recent": ""}

    def held(recipe, rule="x", **a):
        p = Proposal(rule, {"type": "work_order", "recipe": recipe, "amount": 5, **a}, "", 3, True)
        return L.never_held(p, s, m, CFG, abs_tick(s)), p.action["amount"]
    m.ext["order_tally"]["by"]["make_charcoal"] = list(row)
    assert held("make_charcoal")[0] is None
    assert held("smelt_ore", material=HEM) == (None, 5) and held("wooden_splint")[0] and held("mechanisms", "mechanisms")[0]
    import planner_built as B
    import planner_gear_now as G
    keep = B._links_short, G.bare_kinds
    try:
        B._links_short = lambda s: 2
        G.bare_kinds = lambda s, cfg: {"metal_battle_axe"}
        assert held("mechanisms", "mechanisms")[0] is None
        assert held("metal_battle_axe") == (None, 1)
    finally:
        B._links_short, G.bare_kinds = keep


@test("gems not free for a while are not set; one gem set counts for one order; the word 'never made' is said once a hold")
def _():
    m = Memory()
    two = [E.encrust(), dict(E.encrust(), id=12)]
    note_cycle(E.fort(100, two, 9), m)
    s = E.fort(101, two, 7, cut_all={E.SARD: 9})
    note_cycle(s, m)
    assert not E.rules(s, m)[0]
    s = E.fort(102, two, 7)
    note_cycle(s, m)
    open_ = m.ext["order_life"]["open"]
    assert (open_["11"].get("set"), open_["12"].get("set")) == (2, None), open_
    m = Memory()
    m.ext["order_tally"] = {"by": {"wooden_splint": [3, 0, 3, abs_tick(E.fort(99)), "hands"]}, "recent": ""}
    said = [any("never made" in n for n in note_cycle(E.fort(d), m)) for d in (100, 101, 220)]
    m.ext["order_tally"]["by"]["wooden_splint"][:3] = [4, 0, 4]
    assert said == [True, False, False] and any("never made" in n for n in note_cycle(E.fort(230), m))


@test("a look the bridge refused is not a look; lua: a gem forbidden or in a job is still there, a merchant's is not")
def _():
    m, s = Memory(), T.fort(stock_word={"ore": {"MAGNETITE": {"n": 24, "reach": 24}}})
    dead(m, "ore:MAGNETITE", s, 24)
    a = {"type": "stock_look", "list": "ore", "material": "MAGNETITE"}
    W.record(a, {"ok": False, "rejected": True}, m, 1)
    assert not m.ext["stock_word"].get("looked")
    W.record(a, {"ok": True}, m, 1)
    assert m.ext["stock_word"]["looked"]
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    game = T.GAME.replace("SMALLGEM = {}", "SMALLGEM = {item(8, 4, 5), item(9, 4, 5, {forbid = true}), item(10, 4, 5, {trader = true})}")
    r = lua.execute(game, (ROOT / "lua" / "ai-stock-word.lua").read_text(encoding="utf-8")).report()
    assert r.cut["INORGANIC:ONYX"].n == 1 or r.cut["INORGANIC:ONYX"].n == 2
    assert dict(r.cut_all) == {"INORGANIC:ONYX": 2}, dict(r.cut_all)


if __name__ == "__main__":
    finish()
