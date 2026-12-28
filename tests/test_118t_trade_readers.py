"""(0.118t) What the outside readers found in the trade read whole: terms that never matched, a deal struck at half the load,
a refused press told as done, wooden goods that counted as none, and whose screen, whose load, whose order it was.

    python tests/test_118t_trade_readers.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import planner_trade_more as M  # noqa: E402
import planner_trade_terms as T  # noqa: E402
import planner_trade_wide as W  # noqa: E402
from planner import Memory  # noqa: E402
from test_112_trade_more import CFG, fort  # noqa: E402

DAY = 1200


@test("a generous fort whose own people think the worst: no more goodwill asked than the bridge gives (0.3), or the terms are sent every cycle")
def _():
    m = Memory()
    m.ext["tradewide"] = {"feel": {"300": ["terrible", 250]}, "log": []}
    s = fort()
    s["trade"]["home_civ"] = 300
    s.setdefault("world", {})["caravans"] = [{"civ_id": 300}]
    got = W.good_terms(s, dict(CFG, tradewide_on=True, tradefeel_on=True), m, {"greed": -60, "trade": 100})
    assert got["good_profit"] == 0.3, got
    assert W.good_terms(s, dict(CFG, tradewide_on=True, tradefeel_on=True), m, {"greed": 40})["good_profit"] == 0.24


@test("23 loads there and 29 on the way (26 Dec, 41 left over after the deal): waited for, three days at most; nine in ten is enough")
def _():
    def waits(here, coming, days=0):
        m, s = Memory(), fort(day=10)
        T.goods_wait(s, {"at_depot": 0, "goods_coming": 9}, CFG, m)
        s["date"]["tick"] += days * DAY
        return bool(T.goods_wait(s, {"at_depot": here, "goods_coming": coming}, CFG, m))
    assert waits(30, 22) and waits(30, 22, 2) and not waits(30, 22, 3) and not waits(47, 5)


@test("two caravans on their way, none at the depot: the load called out is written down, or the hauling never has its end")
def _():
    m = Memory()
    now = M._ext(m)["now"]
    now.update(A={"came": 1, "id": 1, "traded": True}, B={"came": 1, "id": 2}, C={"came": 2, "id": 3})
    M.record({"type": "bring_goods"}, {"ok": True, "items": 50, "value": 20000}, m, 5)
    assert now["B"].get("hauled_value") == 20000 and M.hauled_enough(m, CFG), now
    M.record({"type": "trade_deal"}, {"ok": True, "traded": True, "buy_value": 5}, m, 5)
    assert not now["B"].get("traded") and not now["C"].get("traded"), "a deal is still never guessed at"


@test("only an order of goods for sale starts their month: a tavern's mugs do not")
def _():
    a = {"type": "work_order", "recipe": "stone_mugs", "amount": 10}
    for rule, set_ in (("tavern", False), ("trinket_orders", False), ("export_stock", True)):
        m = Memory()
        W.record(a, {"ok": True, "_rule": rule}, m, 77)
        assert (W._ext(m).get("export") == 77) is set_, rule


@test("a press that made no deal, or no button to press: closed and told as no, with what the merchants said")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    from test_118_openfort_trade import BRIDGE
    src = (ROOT / "lua" / "ai-bridge-actions-trade.lua").read_text(encoding="utf-8")
    for press, ok, says in (("ok = true, traded = false, closed = true, answer = 'AnimalReject'", False, "AnimalReject"),
                            ("ok = false, rejected = true, error = 'no button'", False, "no button"),
                            ("ok = true, traded = true, closed = true, answer = 'Trade'", True, None)):
        lua = LuaRuntime(unpack_returned_tuples=True)
        t = lua.execute("""return {opened_by_ai = function() return true end, close_screen = function() return {closed = true} end,
            deal = function() return {ok = true, calibrated = true} end, press = function() return {%s} end}""" % press)
        r = lua.execute(BRIDGE, src, t)
        assert r.ok is ok and r.closed is True and (says in r.error if says else r.error is None), (press, dict(r))
    m = Memory()
    M._ext(m)["now"]["Elves"] = {"came": 1, "id": 1, "depot": 2, "there": 28, "trader": True}
    M.record({"type": "trade_deal", "civ": 1}, {"ok": False, "error": "nothing traded (AnimalReject)"}, m, 5)
    assert "AnimalReject" in M.why_not(M._ext(m)["now"]["Elves"])


@test("with no caravan about, wooden crafts count among the goods to sell (0/855 on 27 Dec, twenty there three minutes later)")
def _():
    need_lua()
    from test_118_openfort_trade import world
    lua, env, _m = world("""env.df.global.plotinfo.caravans = {}
        FEAT = {TERMS = {any_craft = true}, objections = function() return ABOUT end, feelings = function() return {} end,
                other_craft = function(it, bad) return bad ~= nil and not bad.wood end}
        local old = env.reqscript
        env.reqscript = function(n) if n == 'ai-feat-trade' then return FEAT end return old(n) end""")
    n = env.survey().goods
    lua.execute("ABOUT = {wood = true, animal = true}")
    with_elves = env.survey().goods
    assert n > with_elves, (n, with_elves)


@test("the caravan just picked, its goods being listed: not taken for one still unloading, or the brain shuts the screen on it")
def _():
    need_lua()
    from test_118h_crash_two_caravans import screen
    lua, env, _ff, _c = screen("t.mer = b; t.stillunloading = 1; env.FILLING = {}")
    s = env.survey().screen
    assert (s.no_caravan, s.unloading, s.ready) == ("filling", False, False), dict(s)
    lua.execute("E.FILLING = nil; E.dfhack.items.getValue = function() return 1 end")
    assert env.survey().screen.unloading is True


@test("an opening given up before its click claims no screen: the one the player opens then is the player's")
def _():
    need_lua()
    import test_trade as TT
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, _mf, _ff, _clicks = lua.execute(TT.SCREEN, TT.SRC)
    lua.execute("""local env = ...
        local t = env.df.global.game.main_interface.trade
        t.open = false
        local mer = {entity = 7, import_value = 1000, trade_state = 2}
        t.mer = mer
        env.df.global.plotinfo.caravans = {mer}
        local broker = {x = 5, y = 5, z = 1}
        local dep = {id = 3, x1 = 4, x2 = 6, y1 = 4, y2 = 6, z = 1, centerx = 5, centery = 5, jobs = {{job_type = 99}},
                     trade_flags = {}, contained_items = {}, getBuildStage = function() return 1 end, getMaxBuildStage = function() return 1 end}
        env.df.global.world.buildings.other.TRADE_DEPOT = {dep}
        env.df.job_type = {TradeAtDepot = 99}
        env.df.view_sheet_type = {BUILDING = 2, NONE = -1}
        env.df.global.game.main_interface.view_sheets = {open = false}
        env.dfhack.job = {getWorker = function() return broker end}
        env.dfhack.units = {getPosition = function(u) return u.x, u.y, u.z end}
        env.dfhack.gui.matchFocusString = function(f) return f == (FOCUS or 'dwarfmode/Default') end
        env.dfhack.timeout = function(n, unit, fn) PENDING = fn end
        env.unloading = function() return false end
        env.trade_now = function() return 5000 end
        env.click_tile = nil""", env)
    r = env.open_screen(False, None)
    assert r.ok and r.clicking, dict(r)
    lua.execute("FOCUS = 'dwarfmode/Stocks'; PENDING()")                 # the player opened a menu
    assert env.LAST_OPEN.clicked is False, dict(env.LAST_OPEN)
    env.df["global"].game.main_interface.trade.open = True
    assert not env.opened_by_ai()


if __name__ == "__main__":
    finish()
