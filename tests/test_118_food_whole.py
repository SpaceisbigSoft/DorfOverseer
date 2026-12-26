"""(0.118 food) Farms, animals, kitchen, stores and the hunt read whole by Codex and Gemini.

    python tests/test_118_food_whole.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import harness  # noqa: E402
from harness import test, finish, need_lua, have_lua  # noqa: E402
harness.finish = lambda *a: None              # (test_hunt_planner ends itself when it is imported)
import test_hunt_planner as P  # noqa: E402
harness.finish = finish
import test_r2_h6 as S  # noqa: E402
import planner_farms as PF  # noqa: E402
import planner_hunt as PH  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402

if have_lua():
    import test_106_farms as FA  # noqa: E402
    import test_builder as BT  # noqa: E402
    import test_hunt as HT  # noqa: E402
    import test_society as ST  # noqa: E402


@test("seed reserve: a crop gone from the report (every seed sown, no plant left) keeps its ban; the lift is for 60 seeds")
def _():
    crops = copy.deepcopy(S.A_CROPS)
    held = list(crops)
    del crops["GRASS_TAIL_PIG"]                              # as the War-hold's sweet pods, 1 Hematite 250
    crops["MUSHROOM_HELMET_PLUMP"]["seeds"] = 70
    got = [p for p in S.seed_rule(S.farm_fort(crops, held=held))[0] if p.rule == "seed_reserve"]
    assert got and "GRASS_TAIL_PIG" not in got[0].action["lift"] and "MUSHROOM_HELMET_PLUMP" in got[0].action["lift"], got


def eggs(built, free, loose, lack):
    s = S.farm_fort({})
    s["supplies"].update(egg_layers=3, nest_boxes=built, nest_box_items=free, egg_layers_penned=3 - loose)
    s["herd"] = {"egg_layers_loose": loose, "hens_without_box": lack}
    out = []
    PF._eggs_rule(s, dict(PLANNER_CONFIG), out)
    return [p.rule for p in out]


@test("eggs: boxes enough somewhere, but a hen loose or without one in her pen: she is seen to, and no box is made")
def _():
    assert eggs(3, 0, 0, 0) == [] and eggs(3, 0, 0, 2) == [] and eggs(3, 2, 0, 0) == []
    assert eggs(3, 0, 1, 0) == ["eggs"] and eggs(3, 2, 0, 2) == ["eggs"]


# --- the hunt -------------------------------------------------------------------------------

def row(squad, start, lost, outcome="won", tick=5000, tid=9):
    return {"squad_id": squad, "target_id": tid, "outcome": outcome, "end_tick": tick, "since_tick": 10,
            "soldiers_at_start": start, "soldiers_lost": lost, "kinds": ["Titan"]}


def learn(*rows):
    m = Memory()
    notes = PH.note_hunt_cycle(P.state(history=list(rows)), m, P.CFG)
    return m.fight_factor.get("Titan"), notes


@test("learning: four of six dead is a dear win; a party's rows are one fight, the second squad's dead counted")
def _():
    f, notes = learn(row(1, 6, 4))
    assert f == 1.5 and "(4 of 6 lost)" in notes[0], (f, notes)
    assert learn(row(1, 6, 0), row(2, 6, 5))[0] == 1.5
    assert learn(row(1, 6, 0), row(2, 6, 1))[0] == 0.9
    assert learn(row(1, 6, 6, "dropped"))[0] == 1.5 and learn(row(1, 6, 0, "dropped"))[0] is None


@test("a squad on the player's orders is no party; one another rule sends out this cycle is no guard at home")
def _():
    beast = [P.target(thief=True)]
    p, _n = P.run(P.state(beast, [P.squad(1, 5, 900, players=True), P.squad(2, 5, 800), P.squad(3, 5, 800)]))
    assert P.sends(p) and 1 not in P.sends(p)[0].action["squad_ids"], p
    two = P.state(beast, [P.squad(1, 5, 900), P.squad(2, 5, 900)])
    assert P.sends(P.run(two)[0])
    for a in ({"type": "squad_orders", "squad_id": 1, "kill": [9]}, {"type": "send_mission", "squad_ids": [1]}):
        assert not P.sends(P.run(two, proposals=[Proposal("x", a, "x", 0)])[0]), a
    assert P.sends(P.run(two, proposals=[Proposal("x", {"type": "set_uniform", "squad_id": 1}, "x", 0)])[0])


@test("a time-out whose recall was not carried out counts once, not once a cycle")
def _():
    sq = [P.squad(1, 6, 900, at_home=False, hunting=500), P.squad(2, 5, 900)]
    s = P.state([P.target()], sq, [P._hunting(since_tick=abs_tick(P.state()) - 3 * P.DAY - 1)])
    m = Memory()
    for _i in range(3):
        assert len(P.recalls(P.run(s, m)[0])) == 1
    assert m.hunt_seen["off"]["500"]["why"] == "time" and m.hunt_seen["off"]["500"]["tries"] == 1, m.hunt_seen


@test("bridge: a recall that fails leaves the hunt open and says so; the other squad's is closed")
def _():
    need_lua()
    lua, env, w = HT.world()
    HT.fort(lua, w)
    HT.two_squads(lua, w)
    env.send(HT.T(lua, {"squad_ids": [1, 4], "target_id": 100}), False)
    M = env.reqscript("ai-military")
    lua.execute("local M = ... ; local f = M.orders ; M.orders = function(id, k, c) if id == 4 then error('stuck') end return f(id, k, c) end", M)
    r = HT.py(env.recall(HT.T(lua, {"target_id": 100}), False))
    d = HT.py(w.site["ai-overseer/hunts"])
    assert r["ok"] is False and r["recalled"] == [1] and "stuck" in r["error"], r
    assert set(d["active"]) == {"4"} and [h["squad_id"] for h in d["history"]] == [1], d


# --- the fields, the sand, the hens' pens ---------------------------------------------------

@test("bridge: a field for surface crops takes no soil indoors on the surface's level")
def _():
    need_lua()
    L, W, B = BT.LUA, BT.W, BT.B
    W.reset()
    for x in range(30, 91):
        for y in range(40, 70):
            sky = y >= 50                                     # up to y 49 a roofed hall of soil on the same level
            for z in range(81, 100):
                W.set(x, y, z, L.table_from({"shape": "EMPTY" if sky else "WALL", "outside": sky}))
            W.set(x, y, 80, L.table_from({"shape": "FLOOR", "material": "SOIL", "outside": sky, "subterranean": not sky}))
    B.farm_plots(BT.params(tiles=400, dig=False, outside=True, surface=True), L.table_from({"year": 148, "tick": 100}), False)
    ys = [c.y for c in W.placed.values() if c.mode == "build" and str(c.text).startswith("p(")]
    assert ys and min(ys) >= 50, sorted(ys)[:5]


@test("bridge: drink short and a fibre crop wanted: a brewable crop gives way to no crop that can't be brewed")
def _():
    need_lua()
    def crop(**ask):
        lua, W = FA.world()
        lua.execute("local W = ... ; table.insert(W.raws[3].material, {id = 'THREAD', reaction_product = {id = {}}})", W)
        b = W.plot(6)
        W.seeds[1] = 9                                        # the AI's own berries, brewable
        W.set_seeds()
        W.env.set_farm_crops(lua.table(), False)
        assert b.plant_id[0] == 1
        W.seeds[3] = 9                                        # seeds of a fibre crop come in
        W.set_seeds()
        W.env.set_farm_crops(lua.table_from(ask), False)
        return b.plant_id[0]

    assert crop(drink=False, thread=True) == 3
    assert crop(drink=True, thread=True) == 1


@test("bridge: a sand zone taken away is forgotten and another laid; one that stands is still the only one")
def _():
    need_lua()
    L, W, B = BT.LUA, BT.W, BT.B
    W.reset()
    L.execute("""local W, B = ...
      W.citizens = {}
      for i = 1, 5 do table.insert(W.citizens, {x = 60 + i, y = 60, z = 80}) end
      dfhack.buildings, df = dfhack.buildings or {}, df or {}
      SAND_WAS = {dfhack.buildings.findCivzonesAt, df.civzone_type, B.sand_tile, B.surface_levels}
      SAND_ON = true
      df.civzone_type = {[7] = 'SandCollection'}
      dfhack.buildings.findCivzonesAt = function(pos) return SAND_ON and {{type = 7}} or nil end
      B.surface_levels = function() return {} end
      B.sand_tile = function(x, y, z) return x == 70 and y == 54 and z == 80 end
    """, W, B)
    try:
        W.set(70, 54, 80, L.table_from({"shape": "WALL"}))
        assert B.sand_zone(False).ok
        r = B.sand_zone(False)
        assert not r.ok and "already" in r.error
        L.globals().SAND_ON = False
        assert B.sand_zone(False).ok and len(W.persist["ai-overseer/sand_zones"]) == 1
    finally:
        L.execute("""local B = ... ; dfhack.buildings.findCivzonesAt, df.civzone_type, B.sand_tile, B.surface_levels =
          SAND_WAS[1], SAND_WAS[2], SAND_WAS[3], SAND_WAS[4]""", B)


@test("bridge: hens moved to another pasture get their boxes there, once the fullest pen has its own")
def _():
    need_lua()
    lua = ST.LuaRuntime(unpack_returned_tuples=True)
    env, pen1, pen2, placed, active = lua.execute(ST.NEST_FAKE, ST.module_src("ai-society.lua"))
    # two hens and two boxes in one pen, one hen and no box in the other
    lua.execute("""local env, pen1, active = ...
      active[2].ref = {building_id = pen1.id}
      active[3].female = false
      local all = env.df.global.world.buildings.all
      for i = 1, 2 do all:insert('#', {x1 = 20 + i, y1 = 1, z = 10, getType = function() return 'NestBox' end}) end
    """, env, pen1, active)
    r = env.nest_boxes(3, True)
    assert r.ok and r.zone_id == 60 and r.hens == 3 and r.boxes == 0, dict(r)


# --- the kitchen and the milk ---------------------------------------------------------------

@test("bridge: a caravan's meat and cheese at the depot are no food the cooks have left")
def _():
    need_lua()
    import test_item37_meals as T37
    L, H = T37.LUA, T37.H
    H.scripts = L.table()
    env = H.module()
    kept = L.execute("""local env, H = ...
      H.dfhack.kitchen = {findExclusion = function() return -1 end}
      H.dfhack.persistent = H.dfhack.persistent or {}
      H.dfhack.persistent.getSiteData = function(k, d) return d end
      H.dfhack.matinfo = {decode = function() return {material = {flags = {EDIBLE_COOKED = true}}} end}
      H.dfhack.items = H.dfhack.items or {}
      H.dfhack.items.getValue = function(it) return it:getStackSize() * 2 end
      local function it(n, flags) return {flags = flags or {}, getStackSize = function() return n end,
        getSubtype = function() return -1 end, getActualMaterial = function() return 1 end, getActualMaterialIndex = function() return 7 end} end
      H.df.item_type = {PLANT = 1, PLANT_GROWTH = 2, SEEDS = 3, EGG = 4, FISH = 5, LIQUID_MISC = 6, GLOB = 7,
                        MEAT = 8, CHEESE = 9, POWDER_MISC = 10}
      H.df.global.world.items = {other = {PLANT = {it(50)}, PLANT_GROWTH = {}, SEEDS = {}, EGG = {}, FISH = {}, LIQUID_MISC = {},
        GLOB = {}, MEAT = {it(5), it(60, {trader = true})}, CHEESE = {it(40, {trader = true})}, POWDER_MISC = {}}}
      local _, k = env.cheap_cook_kinds(3)
      return k""", env, H)
    assert kept == 5, kept


if __name__ == "__main__":
    finish()
