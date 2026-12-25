"""(0.110, 4.2) Trade that matters (brain/planner_trade_wide.py, lua/ai-feat-trade.lua's
goodwill, lua/ai-depot-spot.lua).

    python tests/test_110_world_trade.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402
import planner_trade_terms as T  # noqa: E402
import planner_trade_wide as W  # noqa: E402
from planner import Memory, PLANNER_CONFIG, note_cycle, plan  # noqa: E402
from planner_core import Proposal, TICKS_PER_DAY  # noqa: E402

CFG = dict(PLANNER_CONFIG, tradewide_on=True)
OFF = dict(PLANNER_CONFIG, tradewide_on=False, orders_armoury_on=False)      # (0.110 3.2 asks leather for flasks too)
A254 = json.loads(gzip.decompress((ROOT / "tests/fixtures/f1072/a-y254-autumn.json.gz").read_bytes()))
HOME, HUMANS = 300, 312


def fort(day=0, civ=HOME, words=None, **stocks):
    s = copy.deepcopy(A254)
    s["date"]["tick"] += int(day * TICKS_PER_DAY)
    s["mandates"], s["orders"] = [], []
    s["stocks"].update(stocks)
    s.setdefault("trade", {}).update(depot=True, terms={}, home_civ=HOME, caravans=[{"civ": "x", "state": "AtDepot"}],
                                     feelings={str(k): {"word": w, "year": y} for k, (w, y) in (words or {}).items()})
    s["world"] = {"civs": [{"id": HUMANS, "name": "The Saturnine Kingdom"}], "caravans": [{"civ_id": civ, "state": "AtDepot"}]}
    return s


def goods(ws):
    return {w["key"]: w["count"] for w in ws}


@test("a hundred dwarves at a caravan with 140 leather: 80 asked (15 before), and drinks, seeds and bars they haven't")
def _():
    s = fort(leather=0)
    s["military"]["gear"]["forges"] = 2
    a = goods(T.lacks(s, OFF, 100, {}, Memory()))
    b = goods(T.lacks(s, CFG, 100, {}, Memory()))
    old = sum(w["count"] for w in T.lacks(s, OFF, 100, {}, Memory()) if w["key"] == "SKIN_TANNED")
    new = sum(w["count"] for w in T.lacks(s, CFG, 100, {}, Memory()) if w["key"] == "SKIN_TANNED")
    assert old <= 20 and new == 80, (old, new)
    assert "DRINK:NEW" not in a and b["DRINK:NEW"] == 75 and b["SEEDS:NEW"] == 10 and b["BAR:METAL"] == 20
    first = T.lacks(s, CFG, 100, {}, Memory())
    assert [w["key"] for w in first][-1] in ("BAR:METAL", "THREAD", "ANVIL"), "the wider wants come last"
    s["mandates"] = [{"kind": "Make", "item": "SHOES", "subtype": "ITEM_SHOES_BOOTS_LOW", "remaining": 3, "days_left": 90}]
    s["military"]["gear"].update(bars={}, all_bars={})                      # (with bars there the boots are made of metal)
    asked = T.lacks(s, dict(CFG, mandates_on=True), 100, {}, Memory())
    assert asked[0] == {"key": "SKIN_TANNED", "count": 3} and sum(w["count"] for w in asked if w["key"] == "SKIN_TANNED") == 80
    # a fort without drink, or with a mood that waits for silk: a life before a noble's boots
    s["stocks"]["drink"] = 0
    asked = [w["key"] for w in T.lacks(s, dict(CFG, mandates_on=True), 100, {}, Memory())]
    assert asked[:2] == ["DRINK", "SKIN_TANNED"], asked


@test("the words of the night: each fall written once, and answered with more over the price")
def _():
    m, out = Memory(), []
    for year, w in ((251, "lukewarm"), (253, "tenuous at best"), (254, "tenuous at best"), (255, "terrible")):
        s = fort(words={HOME: (w, year)})
        note_cycle(s, m, CFG)
        note_cycle(s, m, CFG)
        out.append(T.terms_for(s, CFG, m)["good_share"])
    log = W.journal({}, m)
    assert [e["rank"] for e in log] == [2, 1, 1, 0] and "worse than before" in log[-1]["text"], log
    assert out[0] < out[1] == out[2] < out[3] <= 0.7, out
    assert W.rank("cautious") == 3 and W.rank("fantastic") == 4 and W.rank(None) is None
    s = fort(civ=HUMANS, words={HOME: ("terrible", 255), HUMANS: ("excellent", 255)})
    note_cycle(s, m, CFG)
    assert T.terms_for(s, CFG, m)["good_share"] < out[0], "the caravan that is here counts"
    assert "wide" not in T.terms_for(s, OFF, m)


@test("the terms are sent when the goodwill changes, and again when it is switched off")
def _():
    s, m = fort(words={HOME: ("terrible", 255)}), Memory()
    note_cycle(s, m, CFG)
    want = T.terms_for(s, CFG, m)
    assert T._same(dict(want), want) and not T._same(dict(want, good_share=0.1), want)
    assert not T._same(dict(want), T.terms_for(s, OFF, m)) and T._same(T.terms_for(s, OFF, m), T.terms_for(s, OFF, m))


@test("a people never dealt with is asked at 1.5; one it knows as learned")
def _():
    m = Memory()
    assert W.first_margin(m, HOME, 1.2, CFG) == 1.5 and W.first_margin(m, HOME, 1.2, OFF) == 1.2
    T.ext(m, True)["civs"] = {str(HOME): {"m": 1.2}}
    assert W.first_margin(m, HOME, 1.2, CFG) == 1.2


@test("agreements: idle hands' crafts become the kind paid for (C: rings at 215%), and ten a month all year")
def _():
    s, m = fort(), Memory()
    s["world"]["wanted"] = [{"item": "RING", "pct": 215, "civ": "The Moral Wire"}, {"item": "BLOCKS", "pct": 230, "civ": "x"},
                            {"item": "GOBLET", "pct": 204, "civ": "x"}]
    s["buildings"]["workshops"]["Craftsdwarfs"] = 1
    s["stone_use"] = {"usable": 300}
    s["civ_alert"] = False
    ctx = NS(cfg=dict(CFG, trademore_on=False), memory=m)      # (0.112: on, it smelts platinum too)
    ps = [Proposal("crafts", {"type": "work_order", "recipe": "stone_crafts", "amount": 10}, "idle", 6, True)]
    W.exports(s, ctx, ps, [])
    assert ps[0].action["recipe"] == "stone_ring" and "215%" in ps[0].reason
    ps = []
    W.export_rule(s, ctx, ps, [])
    assert [p.action["recipe"] for p in ps] == ["stone_ring"]
    W.record(ps[0].action, {"ok": True}, m, s["date"]["year"] * 403200 + s["date"]["tick"])
    ps = []
    W.export_rule(fort(5, **{}) | {"world": s["world"], "stone_use": s["stone_use"], "buildings": s["buildings"]}, ctx, ps, [])
    assert not ps
    W.export_rule(fort(29) | {"world": s["world"], "stone_use": s["stone_use"], "buildings": s["buildings"], "civ_alert": False}, ctx, ps, [])
    assert len(ps) == 1
    ps = [Proposal("crafts", {"type": "work_order", "recipe": "stone_crafts", "amount": 10}, "idle", 6, True)]
    W.exports(s, NS(cfg=OFF, memory=m), ps, [])
    assert ps[0].action["recipe"] == "stone_crafts"


@test("review: with too few hands no figurine, crown, toy or mug for sale either; a mandate's is made")
def _():
    import test_110_orders_hands as H
    m, s = Memory(), H.fort(101, 25)
    note_cycle(s, m)
    for r in W.EXPORTS.values():
        assert H.gate(s, m, r, rule="export_stock"), r
        assert H.gate(s, m, r, rule="crafts"), r
        assert H.gate(s, m, r, rule="mandate") is None, r
    assert H.gate(s, m, "stone_mugs", rule="cups") is None


@test("review: a mandate's bars are asked of the caravan with the wider trade off")
def _():
    s = fort()
    s["military"]["gear"].update(bars={}, all_bars={})
    s["mandates"] = [{"kind": "Make", "item": "ANVIL", "remaining": 1, "days_left": 90}]
    on, off = (T.lacks(s, dict(OFF, mandates_on=v), 100, {}, Memory()) for v in (True, False))
    assert on != off and "DRINK:NEW" not in goods(on) and sum(w["count"] for w in on if w["key"] == "BAR:IRON") >= 1, on


@test("the planner's own deal carries all of it, and a caravan is told to go after 14 days")
def _():
    from planner_outside import _told_after
    assert _told_after(CFG) == 14 and _told_after(OFF) == 28
    s, m = fort(leather=0), Memory()
    s["trade"].update(terms={}, screen={"open": True, "ready": True, "by_ai": True, "civ": HUMANS}, goods=100)
    deal = [p.action for p in plan(s, m, CFG)[0] if p.rule == "trade_deal"][0]
    assert deal["margin"] == 1.5 and any(w["key"] == "DRINK:NEW" for w in deal["wants"]), deal


# --- the bridge -----------------------------------------------------------------------------

def lua_deal(d, needs, wide, brought=5):
    need_lua()
    import test_106_trade as X
    from lua_modules_util import module_src
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    t = lambda x: lua.table_from([t(y) for y in x]) if isinstance(x, (list, tuple)) else x   # noqa: E731
    env, presses, feat, ff = lua.execute(X.WORLD, module_src("ai-trade.lua"), module_src("ai-feat-trade.lua"),
                                         t(d["bought"]), d["given"], d["give"], needs, lua.table())
    env.calibrate("Trade")
    env.df["global"].game.main_interface.trade.mer.import_value = brought
    terms = {"retries": 2, "cap": 2.0, "must": lua.table()} | ({"wide": True, "good_share": 0.5, "good_profit": 0.1} if wide else {})
    feat.set_terms(lua.table_from(terms))
    r = env.deal(lua.table_from([lua.table_from({"key": k, "count": n}) for k, n in d["wants"]]), 1.2, False, None, lua.table())
    p = env.press("Trade", None) if r.ok else None
    return r, p, presses, feat, lua


@test("goodwill: 10% of what the caravan brought goes over the price, never more than half the goods there")
def _():
    d = {"bought": [["SKIN_TANNED", 1, 6]] * 15, "given": 100, "give": 2000, "wants": [["SKIN_TANNED", 15]]}
    r, p, *_ = lua_deal(d, 1.2, False, 6000)
    assert p.traded and r.give_value <= 130 and r.goodwill is None, dict(r)
    r, p, *_ = lua_deal(d, 1.2, True, 6000)
    assert p.traded and 690 <= r.give_value <= 720 and r.goodwill > 500, dict(r)         # 90 + 600
    r, p, *_ = lua_deal(d, 1.2, True, 90000)
    assert p.traded and 1000 <= r.give_value <= 1020, dict(r)
    # three goods of 400: half of what is there is 600, two of them 800: the plain price then
    d = {"bought": [["SKIN_TANNED", 5, 60]] * 5, "given": 3, "give": 1200, "wants": [["SKIN_TANNED", 25]]}
    r, p, *_ = lua_deal(d, 1.2, True, 6000)
    assert p.traded and r.give_value == 400 and r.goodwill is None, dict(r)
    # B, 253: 4,470 of goods there, "too dear for what is on sale: 400 for 181" and nothing bought
    d = {"bought": [["SKIN_TANNED", 5, 60]] * 3, "given": 11, "give": 4400, "wants": [["SKIN_TANNED", 15]]}
    r, p, *_ = lua_deal(d, 1.2, False)
    assert not r.ok and "too dear" in r.error, dict(r)
    r, p, *_ = lua_deal(d, 1.2, True)
    assert r.ok and p.traded, dict(r)


@test("the first caravans of the night (offers of 363, 491 and 380 refused at 1.2): closed in the same visit")
def _():
    for buy, give, n in ((301, 363, 20), (404, 491, 21), (314, 380, 20)):
        d = {"bought": [["FOOD", 5, 10]] * (buy // 10), "given": n, "give": give, "wants": [["FOOD", 5 * (buy // 10)]]}
        r, p, *_ = lua_deal(d, 1.5, False)
        assert r.ok and p.traded, dict(r)


@test("the switch off: the announcements aren't scanned for the caravans' feelings")
def _():
    src = (ROOT / "lua/ai-trade.lua").read_text()
    assert "if F.TERMS and F.TERMS.wide then out.feelings = F.feelings() end" in src


@test("DF's line read; the drinks the fort has none of told apart")
def _():
    d = {"bought": [["DRINK", 25, 50]], "given": 10, "give": 500, "wants": [["DRINK:NEW", 75]]}
    r, p, _pr, feat, lua = lua_deal(d, 1.0, True)
    assert r.ok and p.traded, dict(r)
    r, p, _pr, feat, lua = lua_deal(d, 1.0, False)
    assert not r.ok, "only with the wider trade"
    line = "A elven caravan from Cadenithithu has arrived.  Overall trade sentiments are tenuous at best."
    assert feat.feeling_of(line) == ("Cadenithithu", "tenuous at best")
    assert feat.feeling_of("The outpost liaison has arrived.") in (None, (None, None))


SPOT = r"""
local src = ...
local env = setmetatable({}, {__index = _G})
assert(load(src, 'ai-depot-spot', 't', env))()
local T, B = {}, {}
local H = {removed = {}, dug = {}}
function H.info(x, y, z) return T[x .. ',' .. y] or {shape = 'FLOOR', building = B[x .. ',' .. y] ~= nil} end
function H.built(x, y, z) return B[x .. ',' .. y] end
H.try = function(x, y, z) return not H.no end
function H.box(id) return H.pile or {x1 = 84, y1 = 159, x2 = 85, y2 = 159} end
function H.remove(id) table.insert(H.removed, id) return true end
function H.dig(x, y, z, k) table.insert(H.dug, k) return true end
return env, T, B, H
"""


@test("fort A's hall: why the depot won't go in, another spot taken, a pile or a boulder cleared")
def _():
    need_lua()
    from lua_modules_util import module_src
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)

    def hall():
        env, t, b, h = lua.execute(SPOT, module_src("ai-depot-spot.lua"))
        d = lua.eval("{depot = {x = 84, y = 159, z = 10}, hall = {x1 = 80, y1 = 155, x2 = 88, y2 = 163, z = 10}}")
        return env, t, b, h, d
    env, t, b, h, d = hall()
    t["82,157"] = lua.table_from({"shape": "BOULDER"})             # one corner: a step aside is enough
    r = env.help(d, h, False)
    assert r.spot and (r.spot.x, r.spot.y) in ((85, 159), (84, 160)), dict(r)
    env, t, b, h, d = hall()
    b["84,159"] = lua.table_from({"kind": "Stockpile", "id": 7})
    b["85,159"] = lua.table_from({"kind": "Stockpile", "id": 7})
    r = env.help(d, h, False)
    assert r.ok and list(h.removed.values()) == [7] and "stockpile" in r.note, dict(r)
    # a pile that reaches out of the hall, or one beside a hole nothing mends, stays
    env, t, b, h, d = hall()
    b["84,159"] = lua.table_from({"kind": "Stockpile", "id": 7})
    h.pile = lua.table_from({"x1": 60, "y1": 150, "x2": 85, "y2": 170})
    r = env.help(d, h, False)
    assert not r.ok and "stays" in r.error and not len(h.removed), dict(r)
    env, t, b, h, d = hall()
    b["84,159"] = lua.table_from({"kind": "Stockpile", "id": 7})
    t["85,159"] = lua.table_from({"shape": "EMPTY"})
    r = env.help(d, h, False)
    assert not r.ok and not len(h.removed) and not len(h.dug), dict(r)
    env, t, b, h, d = hall()
    t["84,159"] = lua.table_from({"shape": "BOULDER"})
    r = env.help(d, h, False)
    assert r.ok and list(h.dug.values()) == ["s"], dict(r)
    env, t, b, h, d = hall()
    t["84,159"] = lua.table_from({"shape": "EMPTY"})
    r = env.help(d, h, False)
    assert not r.ok and r.error == "a hole on 1 tile(s)", dict(r)
    env, t, b, h, d = hall()
    h.no = True
    assert "no reason" in env.help(d, h, False).error


if __name__ == "__main__":
    finish()
