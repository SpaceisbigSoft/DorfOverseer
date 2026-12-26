"""(0.114 barony) What a barony asks, the goods sold that reach it, and the wagons' way to the depot in use.
The sums are those of the night of 23-24 Dec (tools/caravan_rows.py): B was offered the title at 10,442 sold, not at 7,794;
A, C and F never passed 9,280 and were never asked.

    python tests/test_114_barony_goods.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from planner import Memory, PLANNER_CONFIG  # noqa: E402
import planner_barony as B  # noqa: E402
import planner_trade_more as M  # noqa: E402
import planner_trade_terms as T  # noqa: E402
import report  # noqa: E402
from effects import barony_goods as E  # noqa: E402
from planner_wagon_right import held  # noqa: E402

CFG = dict(PLANNER_CONFIG)
assert CFG["mandates_barony_goods_on"] is True and CFG["mandates_on"] is True      # (the feature loaded)
AT = {"pop": 20, "wealth": 100000, "exports": 10000}


def fort(sold=8851, pop=104, made=436117, at=AT, capital=False, holders=(), **trade):
    return {"date": {"year": 257, "tick": 23000, "month": "Granite", "day": 20, "season": "spring"},
            "dwarves": {"total": pop},
            "noble_demands": {"nobles": [], "capital": capital, "land_holders": list(holders),
                              "barony": {"at": at, "now": {"wealth": made, "exports": sold}}},
            "trade": {"depot": True, "terms": {}, "goods_value": 1385, "caravans": [{"civ": "x", "state": "AtDepot"}], **trade}}


@test("the four forts: C lacks 1,149 of goods sold, F 2,747; B in 255 nothing, in 254 it did")
def _():
    assert B.lacks(fort()) == {"exports": 1149} and B.lacks(fort(7253, 99, 431157)) == {"exports": 2747}
    assert B.lacks(fort(10442)) == {} and B.lacks(fort(7794)) == {"exports": 2206}
    assert B.export_lack(fort(), CFG) == 1207 and B.export_lack(fort(10442), CFG) == 0


@test("no wish: a title or the queen here, more than goods lacking, a grasping fort, the title left alone, off, unread")
def _():
    for s in (fort(capital=True), fort(holders=[{"title": "baron"}]), fort(pop=12), fort(made=60000), dict(fort(), noble_demands={}),
              dict(fort(), settings={"traits": {"greed": 80}})):
        assert B.export_lack(s, CFG) == 0, s
    assert B.export_lack(fort(), dict(CFG, mandates_on=False)) == 0 == B.export_lack(fort(), dict(CFG, mandates_barony_goods_on=False))
    s = fort()
    s["noble_demands"]["barony"]["now"] = {}
    assert B.lacks(s) is None and B.export_lack(s, CFG) == 0
    s["siege_odds"] = {"levels": {"wealth": {"now": 467353}, "exports": {"now": 8193}}}       # the older bridge's sums, the wiki's line
    s["noble_demands"]["barony"].pop("at")
    assert B.lacks(s) == {"exports": 1807} and "wiki" in B.barony_words(s, CFG)


@test("the terms carry it, are sent again when it changes, and it is gone with the switch")
def _():
    m, s = Memory(), fort()
    want = T.terms_for(s, CFG, m)
    assert want["export_lack"] == 1207 and "export_lack" not in T.terms_for(s, dict(CFG, mandates_barony_goods_on=False), m)
    assert T._same(want, want) and not T._same({k: v for k, v in want.items() if k != "export_lack"}, want)
    done = T.terms_for(fort(10100), CFG, m)
    assert "export_lack" not in done and not T._same(want, done) and T._same(dict(done), done)

    class Ctx:
        cfg, memory = CFG, m
    out = []
    T.trade_terms_rule(s, Ctx, out, [])
    assert out[0].action["export_lack"] == 1207 and "barony" in out[0].reason, out


@test("a small fort keeps crafts for it in store: 1,350 before, 3,001 now, never over the store's own line")
def _():
    s = fort(8000, pop=30)
    assert M.short_of(dict(s, trade=dict(s["trade"], goods_value=1000)), dict(CFG, mandates_barony_goods_on=False)) == (1000, 1350)
    assert M.short_of(s, CFG) == (1385, 3001), M.short_of(s, CFG)
    assert M.short_of(fort(0, pop=30), CFG)[1] == M.CONFIG["trademore_stock"]


@test("the season's report says what lacks, and how far a wagon gets")
def _():
    way = {"game": False, "plugin": False, "depots": 1, "day": 5,
           "stop": {"n": 14, "round": {"a built wall": 9, "a tree": 2}, "near": {"x": 110, "y": 151, "elevation": 41, "what": "a built wall"}}}
    lines = "\n".join(B.season_lines(fort(wagon_way=way), CFG))
    assert "8,851 of 10,000 sold" in lines and "worth 1,149 to be sold" in lines and "14 places" in lines and "x110 y151" in lines, lines
    queen = B.season_lines(fort(capital=True, wagon_way=dict(way, plugin=True, stop=None)), CFG)
    assert "monarch lives here" in queen[0] and "can reach the depot" in queen[1] and "before a baron" not in queen[1], queen
    assert B.season_lines({}, CFG) == [] and "autumn" in B.barony_words(fort(10442), CFG)
    assert "**A barony:**" in report.text_for(fort(), Memory(), [], None)


@test("the way: the game's yes, else DFHack's word, but no 'no' while the gates were shut")
def _():
    look = lambda **w: B.way(fort(wagon_way=w))      # noqa: E731
    assert look(game=True, plugin=False) is True and look(game=False, plugin=True) is True and look(game=False, plugin=False) is False
    assert look(game=False, plugin=False, armed=True) is None and look(game=False) is None and B.way({}) is None
    assert [E.reach(fort(wagon_way=w)) for w in ({"plugin": True}, {"plugin": False}, {"plugin": False, "armed": True}, {})] == [1, 0, None, None]


@test("the effect: the goods given stand in DF's sum")
def _():
    r = {"traded": True, "give_value": 1300}
    assert E.counted(fort(8851), fort(10149), {}, r) is True and E.counted(fort(8851), fort(8900), {}, r) is False
    assert E.counted(fort(), fort(), {}, {"traded": False}) is None and E.left(fort()) == 1149 and E.left({}) is None


@test("the note on wagons names the goods that lack")
def _():
    dd = {"wagon_check": "clear"}
    assert "1,149 more" in held(fort(), Memory(), CFG, dd) and "more" not in held(fort(10442), Memory(), CFG, dd)


LUA = r"""
local barony_src, trade_src, depot_src = ...
local function vec(...) local t, n = {}, select('#', ...); for i = 1, n do t[i - 1] = (select(i, ...)) end
    return setmetatable({}, {__len = function() return n end, __index = t}) end
local mods = {}
reqscript = function(n) return mods[n] or {} end
local function mod(src, name) local M = setmetatable({}, {__index = _G}); assert(load(src, name, 't', M))(); mods[name] = M; return M end
dfhack = {}
df = {global = {plotinfo = {tasks = {wealth = {total = 436117, exported = 8851}}, main = {custom_difficulty = {
      land_holder_pop_trigger = vec(0, 20, 20), land_holder_prod_trigger = vec(0, 100000, 200000),
      land_holder_trade_trigger = vec(0, 10000, 20000)}}},
      world = {buildings = {other = {TRADE_DEPOT = {1}}}}}}
local Y = mod(barony_src, 'ai-barony')
local a = Y.asked()
df.global.plotinfo.main.custom_difficulty = {}
local b = Y.asked()

local F = mod(trade_src, 'ai-feat-trade')
local function terms(t) F.set_terms(t) return F end
local base = {retries = 2, cap = 2, wide = true, good_share = 0.5, good_profit = 0.1}
local g0 = terms(base).give_target(40, 60, 3000, 5000)                 -- 540: goodwill alone
base.export_lack = 1207
local g1, c1, c2 = terms(base).give_target(40, 60, 3000, 5000), F.goodwill_covers(1250, 1800), F.goodwill_covers(2500, 3000)
local g2 = F.give_target(40, 60, 1000, 5000)                           -- never over 70% of what lies there
base.wide, base.export_lack = nil, nil
local g3, c3 = terms(base).give_target(40, 60, 3000, 5000), F.goodwill_covers(1250, 1800)

local D = mod(depot_src, 'ai-feat-depot')
local asked, floods, tick, titled, open = 0, 0, 0, true, false
mods['ai-gates'] = {GATES = {armed = false}}
mods['ai-builder'] = {
    depot_wagon_access = function(d) return d.accessible end,
    dfhack_wagon_access = function() asked = asked + 1 return open end,
    elevation_offset = function() return -100 end,
    wagon_lookup = function() return {group = function() return 7 end} end,
    wagon_reaches_edge = function(_, seeds, g) floods = floods + 1; assert(g == 7 and seeds[1].x == 50)
        return {reached = false, n = 14, blocks = {{x = 90, y = 50, z = 140, what = 'a tree'}, {x = 52, y = 50, z = 140, what = 'a built wall'}}} end}
D.now = function() return tick end
D.wagons_come = function() return titled end
local dep = {id = 3, centerx = 50, centery = 50, z = 140, accessible = false, times_wagon_completed_dropoff = 0}
local w = D.wagon_way(dep, false)
tick = 6 * 1200; D.wagon_way(dep, false)
local kept = asked
tick = 8 * 1200; titled = false
local w2 = D.wagon_way(dep, false)
tick = 9 * 1200; open = true; mods['ai-gates'].GATES.armed = true
local w3 = D.wagon_way(dep, true)
mods['ai-gates'].GATES.armed = false; tick = 10 * 1200
local w4 = D.wagon_way(dep, false)
return a.at.pop, a.at.wealth, a.at.exports, a.now.exports, tostring(b.at), g0, g1, g2, g3, c1, c2, c3,
    w.game, w.plugin, w.stop.n, w.stop.near.what, w.stop.near.elevation, w.stop.round['a tree'], kept, tostring(w2.stop), floods,
    w3.plugin, tostring(w3.armed), tostring(w4.armed), asked
"""


@test("(Lua) DF's numbers read; what lacks is given, within 70% of the goods; any depot's way read, kept a week")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = lambda n: (ROOT / "lua" / n).read_text(encoding="utf-8")      # noqa: E731
    got = LuaRuntime(unpack_returned_tuples=True).execute(LUA, src("ai-barony.lua"), src("ai-feat-trade.lua"), src("ai-feat-depot.lua"))
    assert got[:12] == (20, 100000, 10000, 8851, "nil", 540, 1207, 700, 60, True, False, False), got
    assert got[12:] == (False, False, 14, "a built wall", 40, 1, 1, "nil", 1, True, "true", "nil", 4), got


if __name__ == "__main__":
    finish()
