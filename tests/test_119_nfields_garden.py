"""(0.119, night of 28 Dec, lane fields) The new Garden fort's four years (DFBench-3, scn-20261228005804-46ae): no field under the
sky with 498 surface seeds waiting, 180 tiles laid underground with no seeds for them, its garden court refused 35 of 35, its
main stair's way down cut by a suite, one grazer of 44 tiles refused a pasture 20 times.

    python tests/test_119_nfields_garden.py
"""

from __future__ import annotations

import ast
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import planner_garden as G  # noqa: E402
import planner_stores as S  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG  # noqa: E402
from planner_farms import _farm_rule, _surface_farm_rule, farm_target  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
YEAR = ["spring", "summer", "autumn", "winter"]
GARDEN = {"agriculture": 120, "grandeur": 40, "husbandry": 80, "militarism": -30, "mining": -60, "piety": 20, "surface": 80, "welfare": 40}
PLAIN = {"agriculture": 0, "surface": 0}


def fort(pop, drink, season, seeds, plots, stock=0):
    """seeds: {crop: (n, under, brews, seasons)}; plots: [(tiles, fallow, under)]."""
    s = copy.deepcopy(BASE)
    s["_errors"] = {}
    s["dwarves"]["total"] = pop
    s["stocks"].update(drink=drink, prepared_meals=pop * 8)
    s["projects"] = {"open": [], "max_open": 2, "done_total": 20}
    s["founding"] = {"stairs": True}
    s["others_on_map"] = {}
    rows = [{"tiles": t, "fallow": f, "sown": None if f else True, "options": 1, "underground": u, "dead": None,
             "crops": ["", "", "", ""]} for t, f, u in plots]
    s["farms"] = {"plots": len(rows), "tiles": sum(p["tiles"] for p in rows), "season": season, "plot_list": rows,
                  "plots_underground": sum(1 for p in rows if p["underground"]),
                  "plots_surface": sum(1 for p in rows if not p["underground"]),
                  "crops": {k: {"seeds": n, "underground": u, "brews": "plant" if b else None, "seasons": ss, "stock": stock}
                            for k, (n, u, b, ss) in seeds.items()}}
    return s


# the seeds of autumn 253 (states/253-autumn.json): the brewable surface crops, the rest of them, and what grows below
SKY = {k: (n, False, True, YEAR) for k, n in {"BERRIES_PRICKLE": 30, "BERRIES_STRAW": 14, "BLACKBERRY": 25, "BLUEBERRY": 16, "CASSAVA": 20,
       "GRAPE": 12, "POTATO": 17, "QUINOA": 14, "RADISH": 10, "ROOT_MUCK": 5, "TURNIP": 15, "WEED_RAT": 15, "WHITE_MILLET": 10,
       "WILD_CARROT": 14}.items()}
OTHER = {"ASPARAGUS": (29, False, False, YEAR), "PEAR": (60, False, True, [])}
AUTUMN_253 = {**SKY, **OTHER, "MUSHROOM_HELMET_PLUMP": (2, True, True, YEAR)}
FALLOW_28 = ([(t, True, True) for t in (15, 15, 15, 15, 6, 6, 8, 8, 15, 6, 6, 24, 6, 18, 8, 18, 12, 10, 6, 18, 12, 18, 4, 12, 6, 12, 8, 4)]
             + [(t, False, True) for t in (15, 15, 4, 4, 4, 6)])


def ask(s, traits, m=None):
    out = []
    _farm_rule(s, m or Memory(), traits, s["dwarves"]["total"], CFG, out, [])
    return {p.rule: p for p in out}


@test("autumn 253: a field under the sky, up to half the fields, and no more plots under the ground for two seeds")
def _():
    s = fort(98, 1149, "autumn", AUTUMN_253, FALLOW_28)
    got = ask(s, GARDEN)
    assert "farms" not in got, got["farms"].reason
    a = got["surface_farm"].action
    assert a["outside"] is True and a["surface"] is True and a["dig"] is False, a
    assert 100 <= a["tiles"] <= max(60, farm_target(s, GARDEN, 98, CFG) // 2), a


@test("summer 251: 25 brewable seeds are enough for a Garden fort, not for another; with the field laid it isn't asked again")
def _():
    seeds = {"BERRIES_PRICKLE": (5, False, True, YEAR), "POTATO": (7, False, True, YEAR), "QUINOA": (7, False, True, YEAR),
             "RADISH": (6, False, True, YEAR), "HEMP": (12, False, False, YEAR), "GRASS_TAIL_PIG": (10, True, True, ["summer", "autumn"])}
    plots = [(15, False, True)] * 6
    got = ask(fort(21, 329, "summer", seeds, plots), GARDEN)
    assert got["surface_farm"].action["tiles"] == 25, got
    assert "surface_farm" not in ask(fort(21, 329, "summer", seeds, plots), PLAIN)
    assert "surface_farm" not in ask(fort(21, 329, "summer", seeds, plots + [(25, True, False)]), GARDEN)
    # sown: its seeds have left the store
    left = {**seeds, "POTATO": (0, False, True, YEAR), "QUINOA": (0, False, True, YEAR), "RADISH": (0, False, True, YEAR)}
    assert "surface_farm" not in ask(fort(21, 329, "summer", left, plots + [(25, False, False)]), GARDEN)


@test("another fort: under the sky only when its plots below have no seeds; never with plants in plenty, underground or in danger")
def _():
    s = fort(98, 300, "autumn", AUTUMN_253, FALLOW_28)
    assert ask(s, PLAIN)["surface_farm"].action["tiles"] == CFG["surface_farm_tiles"]
    assert "surface_farm" not in ask(fort(98, 300, "autumn", AUTUMN_253, FALLOW_28, stock=100), PLAIN)
    assert "surface_farm" not in ask(s, {"surface": -100})
    full = {**AUTUMN_253, "MUSHROOM_HELMET_PLUMP": (400, True, True, YEAR)}
    assert "surface_farm" not in ask(fort(98, 300, "autumn", full, FALLOW_28), PLAIN)
    s["civ_alert"] = True
    assert "surface_farm" not in ask(s, GARDEN)


@test("plots under the ground: as many tiles as there are seeds; the thirsty fort's own ask doesn't double the field")
def _():
    seeds = {"MUSHROOM_HELMET_PLUMP": (30, True, True, YEAR)}
    got = ask(fort(98, 2000, "autumn", seeds, [(45, False, True)]), PLAIN)
    assert got["farms"].action["tiles"] == 30, got["farms"].action
    out = []
    s = fort(98, 10, "autumn", AUTUMN_253, FALLOW_28)
    _farm_rule(s, Memory(), GARDEN, 98, CFG, out, [])
    _surface_farm_rule(s["farms"], s["farms"]["crops"], 10, 98, CFG, out)
    assert sum(p.rule == "surface_farm" for p in out) == 1, out


@test("the season's plan sows the field under the sky, though the bare plots below pass the target")
def _():
    s = fort(98, 1149, "autumn", AUTUMN_253, FALLOW_28 + [(60, True, False)])
    plan = S.fields_plan(s, Memory(), CFG, 98, s["farms"]["plot_list"], 230)
    sky = sum(n for k, n in plan["autumn"] if k in SKY)
    assert sky >= 50, plan["autumn"]


@test("the court's ground is asked for in the first year, once, before the first pasture; nothing in a fort that wants none")
def _():
    def rule(court, traits=GARDEN, stairs=True):
        s = fort(7, 60, "spring", {}, [])
        s["garden_court"], s["founding"] = court, {"stairs": stairs}
        out = []
        G._garden_court_rule(s, CFG, 7, traits, out, [], Memory(), {})
        return out
    got = rule(None)
    assert len(got) == 1 and got[0].action["reserve"] is True and got[0].priority < 3, got
    assert not rule({"reserved": True, "x": 72, "y": 160, "r": 5}) and not rule(None, PLAIN) and not rule(None, stairs=False)


# --- the builder ---------------------------------------------------------------------------------------------------

need_lua()
from lupa.lua53 import LuaRuntime  # noqa: E402

_tree = ast.parse((ROOT / "tests" / "test_builder.py").read_text(encoding="utf-8"))
HARNESS = next(n.value.value for n in _tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "HARNESS")
LUA = LuaRuntime(unpack_returned_tuples=True)
LUA.globals().LUA_DIR = str(ROOT / "lua")
B, W = LUA.execute(HARNESS, (ROOT / "lua" / "ai-layouts.lua").read_text(encoding="utf-8"),
                   (ROOT / "lua" / "ai-builder.lua").read_text(encoding="utf-8"))
T = LUA.table_from
LUA.execute("df = df or {}; df.global = df.global or {}; df.global.world = df.global.world or {}"
            " df.global.world.buildings = {other = {TRADE_DEPOT = {}, FARM_PLOT = {}}}")
SKY_TILE = {"shape": "FLOOR", "material": "SOIL", "outside": True}
ROSE = {"name": "Rose", "paths": True, "statues": 4}


def ground(x1, y1, x2, y2, **kw):
    for x in range(x1, x2 + 1):
        for y in range(y1, y2 + 1):
            if (x, y) != (60, 60):
                W.set(x, y, 80, T({**SKY_TILE, **kw}))
                W.set(x, y, 81, T({"shape": "EMPTY", "outside": True}))


def world(ways="{{x = 60, y = 60, z = 80}}"):
    W.reset()
    B.CACHE = None
    B.pasture_anchors = LUA.eval("function() return %s end" % ways)
    B.surface_farm_spots = LUA.eval("function() return {} end")
    B.hall_planned_at = LUA.eval("function() return false end")
    B.hall_free_items = LUA.eval("function() return 0 end")
    B.deep_depot_mouth = LUA.eval("function() return {} end")
    B.fell_tree = LUA.eval("function() return true end")


@test("court: two ways in and flat ground all round: the tiles too near them no longer use up the search")
def _():
    world("{{x = 60, y = 60, z = 80}, {x = 60, y = 78, z = 80}}")
    ground(30, 30, 90, 105)
    s = B.find_garden_court_site()
    assert s and not isinstance(s, tuple), s
    assert all(max(abs(s.x - 60), abs(s.y - y)) > s.r + 3 for y in (60, 78)), (s.x, s.y, s.r)


@test("court: flat ground 25 tiles off is found; with none the commonest reason is told, counted")
def _():
    world()
    ground(56, 56, 100, 66, shape="RAMP")
    ground(80, 50, 100, 70)
    s = B.find_garden_court_site()
    assert s and not isinstance(s, tuple) and s.x >= 84, s
    world()
    ground(40, 40, 80, 80)
    for x in range(40, 81, 4):
        for y in range(40, 81):
            W.set(x, y, 80, T({"taken": True}))
    W.set(41, 41, 80, T({"shape": "RAMP"}))
    s, why = B.find_garden_court_site()
    assert s is None and why.startswith("no site for the garden court: a stockpile, zone or building ("), why


@test("court: its ground is kept from the start, pastures and fields go elsewhere, and the court goes up on it")
def _():
    world()
    ground(30, 30, 90, 90, material="GRASS_LIGHT")
    r = B.place_garden_court(True, T({**ROSE, "reserve": True}))
    assert r.ok and r.reserved and not B.court_kept()                          # a dry run keeps nothing
    r = B.place_garden_court(False, T({**ROSE, "reserve": True}))
    assert r.ok and r.reserved and len(W.placed) == 0, dict(r)
    st = B.garden_court_status()
    assert st.reserved and st.stage is None and (st.x, st.y) == (r.x, r.y), dict(st)
    box = B.court_rects()[1]
    assert any(b.x1 == box.x1 and b.y1 == box.y1 for b in B.add_work_boxes(T([])).values())
    p = B.make_pasture(T({"tiles": 212}), False)
    assert p.ok, p.error
    for z in p.zones.values():
        assert z.x > box.x2 or z.x + z.w - 1 < box.x1 or z.y > box.y2 or z.y + z.h - 1 < box.y1, dict(z)
    c = B.place_garden_court(False, T(ROSE))
    assert c.ok and c.stage == "walls" and (c.x, c.y) == (r.x, r.y), dict(c)
    assert B.garden_court_status().stage == "walls"


@test("court: an empty pasture of the AI's gives way and is taken down; one with an animal in it, or another zone, does not")
def _():
    for name, animals, yields in (("AI pasture", 0, True), ("AI pasture", 1, False), ("Orchard", 0, False)):
        world()
        ground(40, 40, 80, 80)
        for x in range(40, 81):
            for y in range(40, 81):
                W.set(x, y, 80, T({"zones": T(["Pen"])}))
        LUA.execute("""GONE = {}
          ZONE = {id = 7, name = '%s', assigned_units = {%s}}
          dfhack.buildings = dfhack.buildings or {}
          OLD_AT, OLD_DECON, OLD_FIND = dfhack.buildings.findCivzonesAt, dfhack.buildings.deconstruct, df.building
          dfhack.buildings.findCivzonesAt = function() return {ZONE} end
          dfhack.buildings.deconstruct = function(b) table.insert(GONE, b.id) return true end
          df.building = {find = function() return ZONE end}""" % (name, "5" if animals else ""))
        try:
            r = B.place_garden_court(True, T(ROSE))
            assert bool(r.ok) is yields and len(LUA.eval("GONE")) == 0, (name, animals, dict(r))
            r = B.place_garden_court(False, T(ROSE))
            assert bool(r.ok) is yields and list(LUA.eval("GONE").values()) == ([7] if yields else []), (name, animals, dict(r))
        finally:
            LUA.execute("dfhack.buildings.findCivzonesAt, dfhack.buildings.deconstruct, df.building = OLD_AT, OLD_DECON, OLD_FIND")


@test("pasture: grass too narrow for a square feeds the one animal all the same; the refusal names what it needs")
def _():
    world()
    ground(66, 50, 69, 56, material="GRASS_LIGHT")                             # 4 by 7: 28 tiles, no square of 20
    r = B.make_pasture(T({"tiles": 123}), False)
    assert r.ok and r.tiles >= 20, dict(r)
    world()
    ground(66, 50, 68, 52, material="GRASS_LIGHT")
    r = B.make_pasture(T({"tiles": 123}), False)
    assert not r.ok and "with 20 tiles of grass the dwarves can reach" in r.error, r.error


@test("stair: a level off another staircase leaves the rock under the main one alone; the main stair's own level may go there")
def _():
    world()
    stair = B.find_stairs(1)[1]
    assert (stair.x, stair.y, stair.z_bottom) == (60, 60, 60)
    col = B.stair_column(stair)
    assert len(col) == B.MAX_LEVELS_BELOW and col[1].z == 59
    hall = B.layouts.make("dining", T({"tables": 8}))
    ok, why = B.check_site(hall, T({}), 62, 58, 59, col, T({"x": 0, "y": 0}), None)[:2]
    assert not ok and "way down" in why, why
    assert B.check_site(hall, T({}), 62, 58, 59, T([]), T({"x": 0, "y": 0}), None)[0]
    assert B.check_site(hall, T({}), 60, 60, 59, col, T({"x": 0, "y": 0}), None)[0]
    # start_project hands it to the search
    real = B.choose_site
    LUA.execute("SEEN = nil")
    B.choose_site = LUA.eval("function(L, stairs, reserved) SEEN = reserved return nil, 'none' end")
    try:
        B.start_project(T({"kind": "dining", "tables": 8}), T({"year": 250, "tick": 0}), True)
    finally:
        B.choose_site = real
    assert any(b.stair_x == 60 and b.z == 59 for b in LUA.eval("SEEN").values())
    W.set(60, 60, 57, T({"shape": "FLOOR"}))                                   # dug across already: kept to there only
    assert [b.z for b in B.stair_column(stair).values()] == [59, 58]


if __name__ == "__main__":
    finish()
