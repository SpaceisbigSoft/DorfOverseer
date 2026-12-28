"""(0.119 night meals) Three forts of four years, 28 Dec 2026: War-hold, Garden fort, Monastery.

1 Whole stacks rotted in the kitchens: 36 season reports with 2 to 56 stacks in the workshops, not one with a haul job for them; the
  kitchen's own pile stood empty two steps off. What 0.118e took away before it smelled is set in a food pile now.
2 A Garden fort was promised three times the drink and got everybody's: half as much again is brewed once it is grown and fed.
3 The Monastery asked for 376 food with 624 in store for 100 dwarves.
4 tools/type_played.py read the newest journal alone: a fourth year under the heading of the first.
5 tools/read_game.py blamed the machine from the day the Monastery's 58 people were 68.

    python tests/test_119_nmeals_kitchen.py
"""
from __future__ import annotations

import copy
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, need_lua, test  # noqa: E402
import planner  # noqa: E402
import features  # noqa: E402

features.load()
import planner_trade_terms as T  # noqa: E402
import planner_type_work as TW  # noqa: E402
import read_game as R  # noqa: E402
import type_played as TP  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG as CFG  # noqa: E402

BASE = json.loads((ROOT / "tests/fixtures/f116/found-250-summer.json").read_text(encoding="utf-8"))

# ai-bodies' own fake world with ai-meal-stacks beside it. Piles: {x1, x2, meals, name}, one row at y 1; W.full[x]: a tile with a thing on it
STACKS = r"""
local env, W, src = ...
local E = env.dfhack
local flags, piles = E.maps.getTileFlags, {}
W.full, W.refuse = {}, false
function W.pile(x1, x2, meals, name)
  piles[#piles + 1] = {x1 = x1, x2 = x2, y1 = 1, y2 = 1, z = 1, name = name or '', settings = {flags = {food = true}, food = {prepared_meals = meals}},
                       stockpile_flag = {use_links_only = false}}
end
env.df.global.world.buildings.other.STOCKPILE = piles
E.maps.getTileFlags = function(x, y, z)
  local f, occ = flags(x), {item = W.full[x] == true}
  for _, p in ipairs(piles) do if x >= p.x1 and x <= p.x2 then f.pile = true end end
  return f, occ
end
E.items.getPosition = function(it) return it.x, 1, 1 end
E.items.moveToGround = function(it, p)
  if W.refuse then return false end
  it.x, it.flags.on_ground, it.shop, W.full[p.x] = p.x, true, nil, true
  return true
end
local U = env.reqscript('ai-util')
U.STORE_JOBS = {StoreItemInStockpile = true}
local old, M = env.reqscript, setmetatable({}, {__index = env})
env.reqscript = function(n) if n == 'ai-meal-stacks' then return M end return old(n) end
assert(load(src, 'ai-meal-stacks', 't', M))()
"""


def kitchen(*meals, citizens=2):
    need_lua()
    from test_118e_mood_spoil import kitchen as old
    env, w, clear, items = old(*meals, citizens=citizens)
    from lupa.lua53 import LuaRuntime  # noqa: F401
    run = env.load
    run("return function(...) " + STACKS + " end")()(env, w, (ROOT / "lua/ai-meal-stacks.lua").read_text(encoding="utf-8"))
    return env, w, clear, items


@test("lua: the War-hold's stack at 170 is set in the free tile of the kitchen's pile next door, not taken away")
def _():
    env, w, clear, m = kitchen((1, 14, 170, {}), (2, 20, 40, {}))
    w.pile(8, 10, True)
    w.full[8] = True
    assert env.report().spoil == 1
    r = clear(spoil=True)
    assert r.ok and r.set_down == 1 and r.spoiled == 0 and not w.gone[1] and m[1].x == 9 and m[1].flags.on_ground, dict(r)
    assert env.report().spoil == 0 and m[2].x == 5


@test("lua: two stacks take two tiles; with no tile left, a pile that takes no meals, the refuge's or one out of reach the stack goes as before")
def _():
    _env, w, clear, m = kitchen((1, 14, 170, {}), (2, 15, 180, {}), (3, 20, 165, {}), (4, 30, 0, {}))
    w.pile(8, 9, True)
    r = clear(spoil=True)
    assert r.set_down == 2 and r.spoiled == 1 and {m[1].x, m[2].x} == {8, 9} and w.gone[3], dict(r)
    for pile in ((8, 9, False), (8, 9, True, "AI refuge meals"), (200, 201, True), (150, 151, True)):
        _env, w, clear, m = kitchen((1, 14, 170, {}), (2, 20, 40, {}))
        w.pile(*pile)
        r = clear(spoil=True)
        assert r.set_down == 0 and r.spoiled == 1 and w.gone[1], (pile, dict(r))
    _env, w, clear, m = kitchen((1, 14, 170, {}), (2, 20, 40, {}))
    w.pile(8, 9, True)
    w.refuse = True
    assert clear(spoil=True).spoiled == 1                                   # (DFHack would not move it)


@test("lua: a hungry fort's stack is saved too, and never taken away; a rotten one still goes; a dry run moves nothing")
def _():
    env, w, clear, m = kitchen((1, 14, 170, {}), (2, 3, 10, {}), citizens=17)
    assert env.report().spoil == 0
    w.pile(8, 9, True)
    assert env.report().spoil == 1
    assert clear(spoil=True, dry_run=True).set_down == 1 and m[1].x == 5
    assert clear(spoil=True).set_down == 1 and not w.gone[1] and m[1].x == 8
    _env, w, clear, _m = kitchen((1, 14, 5, {"rotten": True}), (2, 30, 10, {}))
    w.pile(8, 9, True)
    assert clear(spoil=True).spoiled == 1 and w.gone[1]


def fort(people, sliders, **stocks):
    s = copy.deepcopy(BASE)
    s["dwarves"]["total"] = people
    s["stocks"].update({"meat": 0, "fish": 0, "cheese": 0, "eggs": 0, "plants": 0}, **stocks)
    s["settings"]["traits"] = dict(sliders)
    return s


@test("a grown Garden fort brews for half as much drink again; a War-hold, a young or a hungry one, the switch off: as everybody")
def _():
    garden = fort(100, {"agriculture": 120}, prepared_meals=588, plants=252, drink=1360)      # (spring 254)
    assert TW.drink_share(garden, CFG) == 1.5
    assert TW.drink_share(garden, {**CFG, "type_work_on": False}) == 1.0
    assert TW.drink_share(fort(100, {"agriculture": 0}, prepared_meals=800, drink=1360), CFG) == 1.0
    assert TW.drink_share(fort(100, {"agriculture": 120}, prepared_meals=300, drink=1360), CFG) == 1.0
    assert TW.drink_share(fort(7, {"agriculture": 120}, prepared_meals=26, drink=30), CFG) == 1.0


@test("the plan's own brew order follows it")
def _():
    def said(slider):
        s = fort(100, {"agriculture": slider}, prepared_meals=900, plants=200, drink=1300)
        s["orders"], s["_errors"] = [], {}
        s["supplies"].update(brewable_plants=187, brewable_fruit=0, empty_barrels=30, empty_pots=0)
        s["date"] = {**s["date"], "season": "spring"}
        props, notes = planner.plan(s, Memory(), dict(CFG))[:2]
        return [p for p in props if p.rule == "drink"]
    assert said(120) and not said(0), (said(120), said(0))


def food_wants(people, food, memory=None, **cfg):
    wants = T.lacks(fort(people, {}, prepared_meals=food, drink=5000), {**CFG, **cfg}, people, {}, memory or Memory())
    return [w["count"] for w in wants if w["key"] == "FOOD"]


@test("no food bought with six a head at home; under it up to ten a head, as before; where nothing grows, as before")
def _():
    assert food_wants(100, 624) == [] and food_wants(99, 773) == []           # (Monastery 253, 376 asked for; War-hold 253, 217)
    assert food_wants(17, 71) == [99]                                         # (War-hold, autumn 250)
    assert food_wants(100, 599) == [401] and food_wants(100, 600) == []
    assert food_wants(100, 624, trade_food_plenty_per_dwarf=99) == [376]
    few, many = T.fallback_wants(CFG, [], False), T.fallback_wants(CFG, [], True)
    assert {"key": "FOOD", "count": 20} in few and many[-1] == {"key": "FOOD", "count": 5}, many       # (a deal never fails for want of something to buy)
    import planner_barren as B
    real, B.barren = B.barren, lambda *a: True
    try:
        assert not T.food_plenty(fort(100, {}, prepared_meals=624), CFG, Memory(), 100)
    finally:
        B.barren = real


@test("type_played: the journals of a long game, the oldest first")
def _():
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "forts/run-1"
        (f / "states").mkdir(parents=True)
        row = lambda y, t: json.dumps({"kind": "decision", "date": {"year": y, "tick": t}, "action": {"type": "x", "y": y}, "result": {}}) + "\n"  # noqa: E731
        (f / "journal.10.jsonl").write_text(json.dumps({"kind": "preset", "preset": "Garden fort"}) + "\n" + row(250, 0), encoding="utf-8")
        (f / "journal.2.jsonl").write_text(row(251, 1200), encoding="utf-8")
        (f / "journal.jsonl").write_text(row(253, 0) + "{cut", encoding="utf-8")
        (f / "states/250-summer.json").write_text('{"n": 1}', encoding="utf-8")
        (f / "states/253-summer.json").write_text('{"n": 4}', encoding="utf-8")
        r = TP.read(d)
        assert r["type"] == "Garden fort" and [x[0] for x in r["asked"]] == [1, 338, 1009] and r["states"]["spring"] == {"n": 1}, r


def rows(plan, yard=None):
    """perf rows a minute apart from 03:00 on: (people, times the usual cost)"""
    from test_116c_slow_pace import SECTIONS
    return [{"time": f"2026-12-28T03:{i:02d}:00", "days": 1.0, "ai_ms": 1500.0 * f, "pop": pop, "fps": 95, "cap": 100.0, "day": 1, "full": 0, "pulse": 0,
             "sections": [[k, v * f] for k, v in SECTIONS.items()], **({"yard_ms": yard(i)} if yard else {})} for i, (pop, f) in enumerate(plan)]


@test("the Monastery at 03:14: 58 people, then 68 to 90 in the group of 64 to 127: it grew, the machine is not blamed")
def _():
    small = rows([(65, 0.6)] * 14)
    grew = rows([(58, 1.0)] * 14 + [(68, 1.15)] * 5 + [(90, 1.3)] * 25, yard=lambda i: 0.189)
    p = R.paces({"m": grew, "g": small, "h": small})["m"]
    assert p["machine"] == [] and p["grown"] == [["03:14", "03:43", 30]] and p["alone"] == [], p
    assert "MACHINE" not in R.pace_words(p) and "the fort, not the machine: 03:14-03:43" in R.pace_words(p), R.pace_words(p)


@test("a real slow spell is still the machine's; one with the yardstick as it was is not")
def _():
    small = rows([(65, 0.9)] * 14)
    plan = [(68, 1.0)] * 10 + [(68, 2.0)] * 8 + [(68, 1.0)] * 10
    p = R.paces({"m": rows(plan, yard=lambda i: 0.4 if 10 <= i < 18 else 0.2), "g": small, "h": small})["m"]
    assert p["machine"] == [["03:10", "03:17", 8]] and p["grown"] == [], p
    p = R.paces({"m": rows(plan, yard=lambda i: 0.2), "g": small, "h": small})["m"]
    assert p["machine"] == [] and p["grown"] == [["03:10", "03:17", 8]], p


if __name__ == "__main__":
    finish()
