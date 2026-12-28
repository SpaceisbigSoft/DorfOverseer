"""(0.118, 4.2) What the peoples hold against the fort's trade: DF's own record of the caravans read and told, the word read
behind "recent negotiations", more given to our own people's caravan while it thinks the worst, an envoy home (on trial).

    python tests/test_118p2_trade_feel.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import planner_peoples as P  # noqa: E402
import planner_trade_feel as F  # noqa: E402
import planner_trade_wide as W  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from test_110_world_trade import HOME, HUMANS, fort  # noqa: E402

CFG = dict(PLANNER_CONFIG, tradewide_on=True)
ENVOY = dict(CFG, tradefeel_home_envoy_on=True)

LUA = r"""
local src, feat = ...
local function vec(l) local t = setmetatable({}, {__len = function() return #l end}); for i, v in ipairs(l) do t[i - 1] = v end return t end
local EV, SAVE, SITES = {}, {}, {}
local function ent(e) return e end
local kinds = {[1] = 'Town', [2] = 'MountainHalls', [3] = 'Monument'}
local M = {site_landmass = function(s) return s.land end, site_owner = function(s) return s.owner, s.owner end}
local UU = {TICKS_PER_DAY = 1200, abs_tick = function() return NOW end,
            site_get = function(k, d) return SAVE[k] or d end, site_put = function(k, v) SAVE[k] = v return true end}
NOW = 1200
local world = {history = {}, world_data = {sites = SITES}}
local env = setmetatable({
    reqscript = function(n) return n == 'ai-util' and UU or M end,
    dfhack = {translation = {translateName = function(n) return n end}},
    df = {history_event_merchantst = {is_instance = function(_, e) return e.merchant == true end}, world_site_type = kinds,
          world_site = {find = function(id) for _, s in ipairs(SITES) do if s.id == id then return s end end end},
          global = {cur_year = 258, world = world, plotinfo = {site_id = 7, civ_id = 300, fortress_age = 8 * 40320}}}}, {__index = _G})
assert(load(src, 'ai-trade-feel', 't', env))()
local H = {}
function H.event(id, year) EV[#EV + 1] = {id = id, year = year} end
function H.visit(id, year, civ, from, to, flag, site)
    local f = {}
    for i = 0, 7 do f[i + 1] = i == flag end
    EV[#EV + 1] = {id = id, year = year, merchant = true, source = civ, site = site or 7, goods_value_initial = from, goods_value_end = to, flags2 = vec(f)}
end
function H.site(id, kind, owner, x, land) SITES[#SITES + 1] = {id = id, name = 's' .. id, type = kind, owner = owner, land = land, pos = {x = x, y = 0}, flag = {}} end
function H.report() world.history.events = vec(EV) return env.report() end
return env, H
"""


def bridge(step=None):
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, h = lua.execute(LUA, (ROOT / "lua/ai-trade-feel.lua").read_text(encoding="utf-8"), None)
    if step:
        env.STEP = step
    return env, h


@test("DF's record summed by people: lost, robbed, offended, home with less; another site's and a tribute's left out")
def _():
    _env, h = bridge()
    h.visit(1, 251, 300, 9000, 0, 0)
    h.visit(2, 252, 300, 9000, 8000, -1)
    h.visit(3, 253, 278, 5000, 5000, 3)
    h.visit(4, 254, 312, 4000, 0, 2)
    h.visit(5, 255, 300, 5000, 9000, -1, 8)
    h.visit(6, 256, 300, 5000, 9000, 5)
    h.visit(9, 257, 300, 10000, 11500, -1)
    r = h.report()
    home = r.civs["300"]
    assert (home.n, home.lost, home.less, home.seized) == (3, 1, 1, None), dict(home)
    assert (home.last.year, home.last["from"], home.last.to) == (257, 10000, 11500)
    assert r.civs["278"].offended == 1 and r.civs["312"].seized == 1 and r.done and r.since == 249


@test("the history walked a slice a look: each event once, what is new and what is old, and no farther than the fort's years")
def _():
    _env, h = bridge(step=3)
    h.visit(1, 200, 300, 100, 50, -1)                 # long before the fort
    for i in range(2, 30):
        if i % 5 == 0:
            h.visit(i, 252, 300, 100, 110, -1)
        else:
            h.event(i, 252)
    assert not h.report().done
    for i in range(30, 40):
        h.event(i, 258)
    h.visit(40, 258, 300, 100, 90, -1)
    for _ in range(12):
        r = h.report()
    c = r.civs["300"]
    assert r.done and c.n == 6 and c.less == 1 and c.last.year == 258, dict(c)
    assert h.report().civs["300"].n == 6


@test("our own halls on the fort's landmass, the nearest three, no monument and nobody else's")
def _():
    _env, h = bridge()
    h.event(1, 257)
    h.site(7, 1, 300, 50, 1)
    for sid, kind, owner, x, land in ((1, 2, 300, 90, 1), (2, 2, 300, 60, 2), (3, 3, 300, 51, 1), (4, 1, 312, 52, 1), (5, 2, 300, 55, 1),
                                      (6, 2, 300, 70, 1), (8, 2, 300, 80, 1)):
        h.site(sid, kind, owner, x, land)
    rows = h.report().home_sites
    assert [(rows[i].id, rows[i].dist) for i in (1, 2, 3)] == [(5, 5), (6, 20), (8, 30)] and rows[4] is None


@test("the word is read behind \"recent negotiations\" too (134249: the elves' \"lukewarm\" of 259 was never read)")
def _():
    need_lua()
    from test_110_world_trade import lua_deal
    d = {"bought": [["DRINK", 25, 50]], "given": 10, "give": 500, "wants": [["DRINK:NEW", 75]]}
    feat = lua_deal(d, 1.0, True)[3]
    a = "A elven caravan from Cadenithithu has arrived.  "
    neg = "Trade relations remain strengthened by recent negotiations.  "
    assert feat.feeling_of(a + "Overall trade sentiments are terrible.") == ("Cadenithithu", "terrible")
    assert feat.feeling_of(a + neg + "However, overall trade sentiments are lukewarm.") == ("Cadenithithu", "lukewarm")
    assert feat.feeling_of(a + neg + "Overall trade sentiments are great.") == ("Cadenithithu", "great")
    assert feat.feeling_of(a + "Your status as a minor land has attracted a bit more trade than usual.  " + neg
                           + "However, overall trade sentiments are lukewarm.") == ("Cadenithithu", "lukewarm")
    assert feat.feeling_of("The merchants from Cadenithithu have embarked on their journey.") in (None, (None, None))


@test("our own caravan is given twice as much over the price while its word is terrible or tenuous; no other people's, no better word")
def _():
    def profit(civ, word, cfg=CFG):
        s, m = fort(civ=civ, words={civ: (word, 258)}), Memory()
        W.note_feelings(s, m, cfg)
        return W.good_terms(s, cfg, m, {})["good_profit"]
    assert profit(HOME, "terrible") == 0.3 and profit(HOME, "tenuous at best") == 0.3
    assert profit(HOME, "lukewarm") == 0.1 and profit(HUMANS, "terrible") == 0.15
    assert profit(HOME, "terrible", dict(CFG, tradefeel_on=False)) == 0.15


@test("a people's record is told once in words, again when it changes, and not before the whole of it is read")
def _():
    s, m = fort(words={HOME: ("terrible", 258)}), Memory()
    W.note_feelings(s, m, CFG)
    s["trade"]["feel"] = {"done": False, "since": 249, "civs": {str(HOME): {"n": 8, "lost": 1, "less": 2, "last": {"year": 257, "from": 10000, "to": 11500}}}}
    F.note(s, m, CFG)
    assert F.journal(s, m) == []
    s["trade"]["feel"]["done"] = True
    F.note(s, m, CFG)
    F.note(s, m, CFG)
    rows = F.journal(s, m)
    assert [r["text"] for r in rows] == ["our own people (terrible): 8 caravans since 249: 1 never came home, 2 home with less than they brought; "
                                         "the last (257) went home with 15% more than it brought"], rows
    s["trade"]["feel"]["civs"][str(HOME)]["n"] = 9
    F.note(s, m, CFG)
    assert len(F.journal(s, m)) == 1
    s["trade"]["feel"]["civs"] = []                   # (an empty Lua table)
    F.note(s, m, CFG)
    assert F.journal(s, m) == []


@test("an envoy to our own halls only by its switch; sent once, our people is booked for the year")
def _():
    s, m = fort(), Memory()
    s["trade"]["feel"] = {"done": True, "civs": {}, "home_sites": [{"id": 5, "name": "Hall", "dist": 9, "type": "MountainHalls"}]}
    assert F.home_rows(s, CFG) == []
    rows = F.home_rows(s, ENVOY)
    assert [(r["id"], r["owner_civ"]) for r in rows] == [(5, HOME)]

    def ask():
        return P.errand(s, m, ENVOY, rows, lambda g: set(), False, {str(HOME): 1})
    e = ask()
    assert e and e["goal"] == "improve_trade" and e["site"]["id"] == 5
    from planner_core import abs_tick
    s["missions"] = {"send": {"last_by_goal": {"improve_trade": {"result": "sent", "tick": abs_tick(s) - 10, "site_id": 5}}}}
    P.note_errands(s, m, ENVOY)
    assert ask() is None


if __name__ == "__main__":
    finish()
