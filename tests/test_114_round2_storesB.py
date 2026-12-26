"""(0.114, the second review) A second wave answers the dead once it is out; the cure comes before the draft, friends there
before scholars; bolts by squad; meals and a barony's goods in trade.

    python3 tests/test_114_round2_storesB.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, make_test, test  # noqa: E402
import test_114_armycap_workforce as AW  # noqa: E402
import test_114_bolts_supply as BS  # noqa: E402
import test_114_onebeast_enough as OB  # noqa: E402
import planner_trade_terms as TT  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

CFG = dict(PLANNER_CONFIG)
try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None
lua_test = make_test(before=lambda: LuaRuntime is not None)


@test("enough squads: a second wave whose orders were refused, or that gathers still, is asked for till it is out; then no third")
def _():
    m = Memory()
    rows = OB.B257[1:] + ((220, 10, 120.0), (221, 10, 110.0))

    def cycle(out, men):
        m.holdfast = {"kill": {str(i): {"ids": [19725], "since": 0, "members": 10} for i in out}}
        q = [dict(x, ai_orders=1, orders=1, kill_ids=[19725], members=men.get(x["id"], 10)) if x["id"] in out else x for x in OB.qs(rows)]
        return OB.sent(OB.go(q, [OB.beast()], m)[0])
    one = cycle((), {})
    two = cycle(one, {203: 8})
    assert len(two) == 2, two
    for _i in range(3):
        assert cycle(one, {203: 8}) == two, "nobody of the wave is out"
    out = one + two
    assert cycle(out, {203: 8}) == [] == cycle(out, {203: 8, 206: 9})
    assert cycle(out, {203: 8, 206: 8}) != [], "two more dead"


REC = {"type": "recreation", "max": 8, "days": 28}
STUDY = {"type": "study_term", "max": 2, "days": 14}


def low(n):
    return {"needs": {"needs": {}, "stressed": [{"id": 900 + i, "stress": "miserable"} for i in range(n)]}}


@test("the draft leaves room for those about to go in for the cure; an alarm does not wait; a held killer goes in nowhere")
def _():
    fill = {"type": "squad_fill", "squad_id": 1, "count": 4}
    # 95 adults, 48 soldiers, a floor of 43: four over it, three miserable
    a, _n = AW.settle(AW.fort(95, 48, {}, **low(3)), fill, REC)
    assert a["squad_fill"]["count"] == 1 and a["recreation"]["max"] == 8, a
    a, notes = AW.settle(AW.fort(95, 48, {}, **low(4)), fill, REC)
    assert "squad_fill" not in a and any("4 more go in for the cure" in n for n in notes), (a, notes)
    assert AW.settle(AW.fort(95, 48, {}, **low(3)), fill)[0]["squad_fill"]["count"] == 4, "no cure asked for"
    assert AW.settle(AW.fort(95, 48, {"burrow": 3}, **low(3)), fill, REC)[0]["squad_fill"]["count"] == 1, "in it: counted once"
    assert AW.settle(AW.fort(95, 48, {}, civ_alert=True, **low(3)), fill, REC)[0]["squad_fill"]["count"] == 4
    killers = {"cells": [{"unit_id": 900 + i} for i in range(3)]}
    assert AW.settle(AW.fort(95, 48, {}, killers=killers, **low(3)), fill, REC)[0]["squad_fill"]["count"] == 4


@test("scholars take no place of friends still there, no friend is sent back for them, no new one comes in, and the term follows")
def _():
    ask = dict(REC, friends=4, friend_days=7)
    s = AW.fort(95, 50, {"burrow": 2}, friends=2)
    s["society"]["recreation"]["members"] = 2
    a, notes = AW.settle(s, STUDY, ask)
    assert "study_term" not in a and "friends_most" not in a["recreation"], (a, notes)
    assert any("with friends till their week is over" in n for n in notes) and not a["recreation"].get("friends"), (a, notes)
    a, _n = AW.settle(AW.fort(95, 50, {"burrow": 1}, friends=1), STUDY, ask)
    assert a["study_term"]["max"] == 1, a
    a, _n = AW.settle(AW.fort(95, 50, {}), STUDY, ask)
    assert a["study_term"]["max"] == 2 and "recreation" not in a, "nobody there: both places are the scholars'"


@test("bolts: one squad's bolts beyond its share do not hide that another has none; what is not handed out counts once")
def _():
    def two(first, second, stock):
        s, g = BS.fort_b(units=first["units"], kept=first["reserve_units"], kept_metal=first["reserve_units"], train_metal=first["train_metal"])
        sq = s["military"]["squads"]
        q = dict(sq[1], id=300, ammo=dict(sq[1]["ammo"], reserve_metal=second["reserve_units"], **second))
        sq.append(q)
        g["bolts"] = stock
        p = []
        BS.PB.bolts_order(s, g, {**BS.CFG, "gear_metal_on": False}, p, Memory(), 20, 1000, True, s["stocks"]["wood"])
        return [(x.action["recipe"], x.action["amount"], x.action.get("practice", False)) for x in p if x.action["type"] == "work_order"]
    full = {"units": 500, "reserve_units": 250, "train_metal": 250}
    bare = {"units": 0, "reserve_units": 0, "train_metal": 0}
    assert two(full, bare, 500) == [("metal_bolts", 10, False)], two(full, bare, 500)
    assert two(full, bare, 750)[:1] != [("metal_bolts", 10, False)], "250 lie in the store for it"
    assert all(x[0] != "metal_bolts" for x in two(full, dict(full), 1000))


@test("barony: from no such goods to a few, and back, the terms are sent; between two amounts a hundred is close enough")
def _():
    base = {"retries": 2, "cap": 2.0, "keep_gems": 0, "must": [], "meals": 0, "helms": 0, "armor": 0, "shields": 0}
    w = lambda n: {**base, **({"export_lack": n} if n else {})}      # noqa: E731
    assert not TT._same(w(0), w(53)) and not TT._same(w(53), w(0)) and TT._same(w(0), w(0))
    assert TT._same(w(53), w(150)) and not TT._same(w(53), w(200))


@lua_test("trade: when the refuge's and the cells' stores cannot be read no meal is sold; a meal whose place is unknown stays")
def _():
    src = lambda n: (ROOT / "lua" / n).read_text(encoding="utf-8")      # noqa: E731
    got = LuaRuntime(unpack_returned_tuples=True).execute(r"""
        local trade, watch = ...
        local function sold(mode)
            local env = setmetatable({}, {__index = _G})
            local one, two = {id = 1, x = 5}, {id = 2, x = 50}
            for _, it in ipairs({one, two}) do it.getStackSize = function() return 10 end it.getType = function() return 1 end end
            local pile = {id = 7, name = 'AI refuge food', x1 = 4, x2 = 6, y1 = 1, y2 = 1, z = 1}
            env.df = {global = {world = {items = {other = {FOOD = {one, two}}}, buildings = {other = {STOCKPILE = {pile}}}}}}
            env.dfhack = {items = {getValue = function() return 5 end, getPosition = function(it)
                if mode == 'throws' and it.id == 2 then error('x') end
                if mode == 'nowhere' and it.id == 2 then return nil end
                return it.x, 1, 1 end}}
            if mode == 'piles' then env.df.global.world.buildings = nil end
            if mode == 'none' then env.df.global.world.buildings.other.STOCKPILE = {} end
            local kw = setmetatable({}, {__index = _G})
            kw.df, kw.dfhack, kw.reqscript = env.df, env.dfhack, function() return setmetatable({}, {__index = function() return function() end end}) end
            assert(load(watch, 'watch', 't', kw))()
            env.reqscript = function(n)
                if n == 'ai-store-watch' then if mode == 'load' then error('no such script') end return kw end
                return kw.reqscript(n)
            end
            assert(load(trade, 'trade', 't', env))()
            env.TERMS = {meals = 50}
            local ids = {}
            for _, it in ipairs((env.extra_goods({contained_items = {}}, function() return true end, false))) do ids[#ids + 1] = it.id end
            table.sort(ids)
            return table.concat(ids, ',')
        end
        local o = {}
        for i, m in ipairs({'well', 'none', 'load', 'piles', 'throws', 'nowhere'}) do o[i] = m .. ':' .. sold(m) end
        return table.concat(o, ' ')""", src("ai-feat-trade.lua"), src("ai-store-watch.lua"))
    assert got == "well:2 none:1,2 load: piles: throws: nowhere:", got


if __name__ == "__main__":
    raise SystemExit(finish())
