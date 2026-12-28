"""(0.118, 4.2) A caravan's visit read whole: a trade screen always left, a visit never used up for nothing, only what is
carried counted, no other people's goods taken out.

    python tests/test_118_openfort_trade.py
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
from planner import Memory  # noqa: E402
from planner_trade import _trade_rules  # noqa: E402
from test_112_trade_more import CFG, fort  # noqa: E402

HERE = [{"civ": "The Moral Wire", "state": "AtDepot", "civ_id": 300}]


def asked(s, m=None, traits=None, kind=None):
    props = []
    _trade_rules(s, CFG, 100, props, [], traits, m or Memory())
    return [p.action for p in props if kind is None or p.action["type"] == kind]


@test("the AI's trade screen with nobody to trade with, or an offer still up: closed, and tried again; the player's is left")
def _():
    screen = {"open": True, "ready": False, "unloading": False, "by_ai": True}
    s = fort(caravans=HERE, screen=screen)
    assert asked(s, kind="close_trade") == [{"type": "close_trade", "unloading": True}]
    assert not asked(fort(caravans=HERE, screen=dict(screen, by_ai=False)), kind="close_trade")
    shut = fort(caravans=HERE, screen=dict(screen, ready=True))         # a fort that trades no more: its mood is over
    assert asked(shut, traits={"trade": -100}, kind="close_trade") == [{"type": "close_trade"}]


@test("never more than the bridge takes at a time (120), the wider trade's half more and full piles included")
def _():
    s = fort(caravans=HERE, goods=400)
    s.setdefault("logistics", {})["storage"] = {"finished_goods": {"tiles": 100, "used": 100}}
    assert asked(s, kind="bring_goods")[0]["count"] == 120


@test("a load called off by an alarm: none there, none coming, so the hauling begins again; on the way it does not")
def _():
    m = Memory()
    M._ext(m)["now"]["The Moral Wire"] = {"came": 1, "hauled": 100, "hauled_value": 10 ** 5}
    assert M.hauled_enough(m, CFG)
    assert asked(fort(caravans=HERE, at_depot=0, goods_coming=0), m, kind="bring_goods")
    assert not asked(fort(caravans=HERE, at_depot=0, goods_coming=5), m, kind="bring_goods")
    assert not asked(fort(caravans=HERE, at_depot=50, goods_coming=0), m, kind="bring_goods")


@test("the screen stays shut while nothing at all to pay with has come, however long; with some there the wait has its end")
def _():
    m, s = Memory(), fort()
    for day in range(12):
        s = fort(day=day)
        assert "none is there yet" in T.goods_wait(s, {"at_depot": 0, "goods_coming": 9}, CFG, m), day
    assert T.goods_wait(s, {"at_depot": 3, "goods_coming": 9}, dict(CFG, trademore_city_on=False), m) == ""


@test("carts too full to carry it: no word on the price, the margin stays; a price refused before that still counts")
def _():
    m, a = Memory(), {"type": "trade_deal", "civ": 300}
    r = {"civ": 300, "margin": 1.2, "answer": "Weight1", "refused": True, "too_heavy": True, "traded": False}
    T.record_trade(a, r, m, 1, CFG)
    assert T.civ_margin(m, 300, 1.2, CFG) == 1.2
    T.record_trade(a, dict(r, tries=[{"margin": 1.2}]), m, 2, CFG)
    assert T.civ_margin(m, 300, 1.2, CFG) == 1.5


BRIDGE = r"""
local src, T = ...
local env = setmetatable({BRIDGE_VERSION = '1', reqscript = function() return T end,
    reject = function(w) return {ok = false, rejected = true, error = w} end,
    int_in = function(v, lo, hi) v = math.tointeger(v); return v and v >= lo and v <= hi and v or nil end}, {__index = _G})
assert(load(src, 'actions', 't', env))()
return env.act_trade_deal({wants = {{key = 'CLOTH', count = 1}}, press = true, close = true})
"""


@test("the bridge: no button known and the text unreadable, a press that did nothing, a seize's answer: closed and said, never ok")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-bridge-actions-trade.lua").read_text(encoding="utf-8")
    for deal, press, ok, closes in (
            ("calibrated = false, can_search = false", "", False, 1),
            ("calibrated = true, can_search = true", "ok = true, pressed = 'Trade', traded = false, answer = 'NONE'", False, 1),
            ("calibrated = true, can_search = true", "ok = false, pressed = 'Trade', closed = true, answer = 'Seize', error = 'x'", False, 0),
            ("calibrated = true, can_search = true", "ok = true, pressed = 'Trade', closed = true, traded = true", True, 0)):
        lua = LuaRuntime(unpack_returned_tuples=True)
        t = lua.execute("""return {shut = 0, opened_by_ai = function() return true end, deal = function() return {ok = true, %s} end,
            press = function() return {%s} end}""" % (deal, press))
        t.close_screen = lua.eval("function(t) return function() t.shut = t.shut + 1; return {closed = true} end end")(t)
        r = lua.execute(BRIDGE, src, t)
        assert (r.ok, t.shut, r.closed) == (ok, closes, True), (deal, press, dict(r))


def world(more=""):
    import test_trade as TT
    from lupa.lua53 import LuaRuntime
    from lua_modules_util import module_src
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, marked = lua.execute(TT.FAKE, module_src("ai-trade.lua"))
    lua.execute("""local env = ...
        SAVED = {}
        env.dfhack.persistent = {getSiteData = function(k, d) return SAVED[k] or d end, saveSiteData = function(k, v) SAVED[k] = v end}
        env.df.global.plotinfo.caravans = {{entity = 1, import_value = 500, trade_state = 1, time_remaining = 100, flags = {tribute = false}}}
        env.df.historical_entity = {find = function() return nil end}
    """ + more, env)
    return lua, env, marked


@test("bring: loads the game refuses are not counted; what one bring kept home is no longer missing from the next count")
def _():
    need_lua()
    lua, env, marked = world("env.dfhack.items.markForTrade = function(it) return it.id ~= 100 end")      # the bin of three refused
    r = env.bring(40, False)
    assert (r.loads, r["items"], r.value) == (1, 1, 10), dict(r)
    lua, env, marked = world()
    assert env.survey().goods == 4
    env.bring(40, False, None, False, True, 3)                       # trinkets and three cups kept home
    assert env.survey().goods == 4, "counted anew, not by the last bring's marks"


@test("a visit's mark goes with its caravan, in memory and in the save; another save's marks are forgotten")
def _():
    need_lua()
    lua, env, _m = world()
    c = env.df["global"].plotinfo.caravans[1]
    env.mark_done(c)
    env.survey()
    assert env.is_done(c), "still here: dealt with"
    env.df["global"].plotinfo.caravans = lua.table()
    env.survey()
    assert not env.is_done(c), "the next one may bring goods of the same worth"
    env.OPEN_AFTER, env.UNREADABLE = 10 ** 9, True
    env.forget()
    assert env.OPEN_AFTER is None and env.UNREADABLE is None


@test("two caravans leaving: only goods that are surely the late one's are cleared; alone, unmarked ones go as before")
def _():
    need_lua()
    from test_item3_caravan_goods import lua_env, removed
    for other, gone in ((False, True), (True, False)):
        lua, env = lua_env()
        lua.execute("""local env, other = ...
            local dep = env.df.global.world.buildings.other.TRADE_DEPOT[1]
            table.remove(dep.contained_items[1].item.general_refs, 1)                       -- item 1: nobody's name on it
            if other then table.insert(env.df.global.plotinfo.caravans, {entity = 77, trade_state = env.df.caravan_state.T_trade_state.Leaving,
                time_remaining = 0, flags = {tribute = false}}) end""", env, other)
        env.clear_caravan_goods(308, 200, False, None)
        assert (1 in removed(lua)) is gone and 2 in removed(lua), (other, removed(lua))


@test("the inside depot: something else on the door's tile is no door, the last rock stays; a lever not pulled is asked again at once")
def _():
    need_lua()
    import test_109_depot as D
    lua, B, W, P = D.world()
    D.until("raise")
    pull = P.G.pull_instant
    P.G.pull_instant = lua.eval("function() return false end")
    assert not D.act()["ok"] and D.sec()["step"] == "raise" and not D.sec().get("waiting"), D.sec()
    P.G.pull_instant = pull
    D.until("door")
    d = B.deep_depot_data()
    p = d.passage[2]
    P.add("Construction", p.x, p.y, p.x, p.y, p.z, True)
    place = P.G.place_piece
    P.G.place_piece = lua.eval("function() return false, 'something stands there' end")
    r = D.act()
    assert not r["ok"] and "door" in r["error"] and D.sec()["step"] == "door", (r, D.sec())
    P.G.place_piece = place


if __name__ == "__main__":
    finish()
