"""(0.116c late) Three leftovers of the seventh game, 26 Dec 2026.

1 Whole stacks of meals gone after 31 and 35 days: what each was at the look before is told now (lua/ai-meal-stacks.lua).
2 The refuge's drink: the pile has 22 tiles; ten arrivals from linked piles brought 86 drink, 4 to 17 each. Such barrels hold
  some 180 on 21 tiles, never the 208 wanted. The piles with the fullest barrels are linked; a new hall has room for part-empty ones.
3 Five new forts made 244 to 305 meals, ate 20 to 57, and 39 to 134 rotted: 345 were wanted for 15 people. Five a head now, more
  only where raw food is short of ten a head in all.

    python tests/test_116c_late_food.py
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import planner  # noqa: E402
import planner_food as FO  # noqa: E402
import planner_newfields as NF  # noqa: E402
import planner_stores as ST  # noqa: E402
from digest import normalize  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG  # noqa: E402

CFG = dict(PLANNER_CONFIG)
BASE = json.loads((ROOT / "tests/fixtures/f116/found-250-summer.json").read_text(encoding="utf-8"))
DAY = 1200

GAME = r"""
local src = ...
local env = setmetatable({}, {__index = _G})
local W = {t = 5000, food = {}, all = {}, pile = {}}
local function enum(t) local e = {}; for i, k in ipairs(t) do e[k], e[i] = i, k end; return e end
env.df = {building_type = enum{'Workshop', 'Stockpile'}, workshop_type = enum{'Kitchen', 'Still'}, item_type = enum{'FOOD', 'BARREL'},
          item = {find = function(id) return W.all[id] end}, global = {world = {items = {other = {FOOD = W.food}}}}}
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
local kitchen, pile = {type = 1, getType = function() return 1 end}, {getType = function() return 2 end}
env.dfhack = {items = {getContainer = function(it) return it.box end, getHolderUnit = function(it) return it.who end,
    getHolderBuilding = function(it) return it.shop and kitchen or nil end, getPosition = function(it) return it.x, 7, 167 end},
  buildings = {findAtTile = function(p) return p.x < 10 and pile or nil end},
  maps = {getTileFlags = function(x) return {outside = x > 90} end}}
function W.add(id, n, x, shop)
  local it = {id = id, n = n, x = x, shop = shop, rot_timer = 40, flags = {}}
  function it:getStackSize() return self.n end
  function it:getType() return 1 end
  W.all[id] = it
  W.food[#W.food + 1] = it
  return it
end
function W.drop(id) for i, it in ipairs(W.food) do if it.id == id then table.remove(W.food, i) break end end; W.all[id] = nil end
env.reqscript = function(n) return {abs_tick = function() return W.t end} end
assert(load(src, 'ai-meal-stacks', 't', env))()
env.W = W
return env
"""


def stacks():
    need_lua()
    from lupa.lua53 import LuaRuntime
    from defence_world import back
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(GAME, (ROOT / "lua/ai-meal-stacks.lua").read_text(encoding="utf-8"))

    def look(days=1):
        env.W.t += days * DAY
        return back(env.look()) or []
    return env.W, look


@test("lua: a stack that rots or vanishes is told with where it lay, its flags and rot the day before; sound ones, eaten ones are not")
def _():
    W, look = stacks()
    a, b, c = W.add(1, 51, 50, True), W.add(2, 26, 5), W.add(3, 30, 5)
    assert look() == [] and look(30) == []
    a.rot_timer, a.flags.in_job = 900, True
    b.box = W.add(9, 1, 5)
    b.box.getType = c.getType                                          # (a thing it lies in)
    assert look() == []
    a.flags.rotten, c.n = True, 4                                      # 30 eaten down to 4: still there
    W.drop(2)
    got = {g["id"]: g for g in look()}
    assert sorted(got) == [1, 2], got
    assert got[1]["n"] == 51 and got[1]["days"] == 32 and got[1]["ago"] == 1, got[1]
    was = got[1]["was"]
    assert (was["place"], was["x"], was["rot"], was["flags"]) == ("Kitchen", 50, 900, "in_job") and got[1]["now"]["flags"] == "rotten in_job", got[1]
    assert got[2]["was"]["place"] == "food, Stockpile" and "now" not in got[2], got[2]
    assert len(look()) == 2 and look(3) == []                          # told for three days
    W.t -= 90 * DAY                                                    # an older save: nothing is gone
    assert look() == []


@test("the log tells a stack once, with the day before and now; an older bridge: nothing")
def _():
    s, m = copy.deepcopy(BASE), Memory()
    row = {"id": 1, "n": 51, "days": 31, "ago": 1, "was": {"place": "Kitchen", "x": 1, "y": 2, "z": 3, "rot": 900, "flags": "in_job"},
           "now": {"place": "the floor", "rot": 0, "flags": "rotten"}}
    assert not [n for n in FO.note_food(s, m, CFG) if "whole stack" in n]
    s["food_store"]["stacks_gone"] = [row, {"id": 2, "n": 12, "days": 3, "ago": 1, "was": {"place": "barrel, Stockpile"}}]
    got = [n for n in FO.note_food(s, m, CFG) if "whole stack" in n]
    assert len(got) == 1 and "51 after 31 days (1 day(s) before: Kitchen at (1, 2, 3), rot 900, in_job; now: the floor" in got[0], got
    assert "12 after 3 days" in got[0] and "no such item" in got[0], got
    assert not [n for n in FO.note_food(s, m, CFG) if "whole stack" in n]


def young(pop, meals, orders=(), stock=0, **kw):
    s = normalize(copy.deepcopy(BASE))
    s["dwarves"]["total"], s["orders"] = pop, list(orders)
    s["stocks"].update(prepared_meals=meals, **kw)
    s["supplies"].update(meal_servings=meals, food_stacks=90)
    s["farms_kitchen"] = {"cook_stacks": 90}
    s["settings"] = {"traits": {"stockpile": stock}}
    m = Memory()
    return s, m


def ordered(s, m):
    ps, _n = planner.plan(s, m)
    return [p.action["amount"] for p in ps if p.rule == "food"]


@test("a young fort keeps five meals a head, by a few jobs; under them it cooks, whatever else lies in store")
def _():
    assert ordered(*young(7, 0)) == [4]                                # (was 10 jobs: 150 meals)
    assert ordered(*young(15, 121)) == [] and ordered(*young(7, 36)) == []
    assert ordered(*young(15, 30)) == [5]                              # eight newcomers: more is cooked at once
    assert ordered(*young(7, 10, plant_growths=300))
    bare = dict(plants=2, plant_growths=0, meat=0, fish=0, cheese=0, eggs=0)
    s, m = young(10, 60, **bare)                                       # little raw food: the table is the store, as before
    assert ST.table_target(s, m, CFG) == 80 and ordered(s, m) == [2]
    s, m = young(10, 60, **{**bare, "plants": 40})                     # 100 in all: enough
    assert ST.table_target(s, m, CFG) == 60 and ordered(s, m) == []


@test("the food rule and the kitchen's plan have one line; the slider keeps its say, half again at most; a grown fort is as before")
def _():
    for stock, line in ((0, 50), (100, 75), (30, 75)):
        s, m = young(10, 0, stock=stock)
        assert ST.table_target(s, m, CFG) == line, (stock, ST.table_target(s, m, CFG))
        s["stocks"]["prepared_meals"] = s["supplies"]["meal_servings"] = line
        assert ST.table_mode(s, m, CFG) == "good" and ordered(s, m) == []
    s, m = young(CFG["young_fort"], 0)
    assert ST.table_target(s, m, CFG) >= CFG["young_fort"] * CFG["meals_per_dwarf"] and ordered(s, m)[0] >= CFG["min_order"]
    assert NF.meals_line({"dwarves": {}}, CFG, 99.0) == 99.0           # (unread: as before)
    assert NF.meals_line({"dwarves": {"total": 7}}, CFG, 20.0) == 20.0


@test("lua: the refuge is linked to the piles with the fullest barrels, not to those with most drink; two barrels are no feeder")
def _():
    import test_115_refloads_hands as TR
    f = TR.crew(drink=0, meals=0)
    W = f.W
    for id_, y, n, each in ((11, 20, 30, 5), (12, 21, 4, 20), (13, 22, 6, 12), (14, 23, 2, 25), (15, 24, 9, 8)):
        W.pile(id_, f"food {id_}", 1, 30, y, 100)
        for i in range(n):
            W.item("DRINK", each, 1 + i, y, 100, W.item("BARREL", 1, 1 + i, y, 100))
    order = f.lua.eval("""function(W) local got, was = {}, W.A.reqscript
        W.A.reqscript = function(n) local t = was(n); if n == 'ai-pile-links' then t.link_piles = function(a) got[#got + 1] = a.id; return true end end; return t end
        W.A.FILL.open(W.by[2], 'DRINK'); return table.concat(got, ' ') end""")
    assert order(W) == "12 13 15 11", order(W)


@test("lua: a hall for 52 has 33 tiles of drink, 208 at 6.3 a tile; where that is too long, the hall there was before")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.eval("setmetatable({}, {__index = _G})")
    lua.eval("function(s, e) assert(load(s, 'p', 't', e))() end")((ROOT / "lua/ai-defence-plans.lua").read_text(encoding="utf-8"), env)
    env.rock = lua.eval("function(x, y, z) return {shape = x < 1 and 'FLOOR' or 'WALL', material = 'STONE'} end")

    def site(n):
        return lua.eval("""function(e, n) return e.refuge_site({read = e.rock, forbid = function() end, anchors = {{x = 0, y = 0, z = 5}}}, n) end""")(env, n)
    s = site(52)
    assert (s.wid, s.drows, s.n) == (11, 3, 52) and s.wid * s.drows * 6.4 >= 208, (s.wid, s.drows, s.n)
    big = [n for n in range(60, 130) if env.refuge_size(n, 11, env.LINKED).len > env.LEN_MAX >= env.refuge_size(n, 11).len]
    assert big, "no size where only the smaller store fits"
    s = site(big[0])
    assert (s.wid, s.n, s.drows) == (11, big[0], env.refuge_size(big[0], 11).drows), (s.wid, s.n, s.drows)


if __name__ == "__main__":
    finish()
