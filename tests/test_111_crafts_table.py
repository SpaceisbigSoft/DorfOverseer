"""(0.111 crafts) The farms and the table on the first game 0.110 played (fort B's copy, summer 257:
tests/fixtures/f111/crafts-game1.json): 2,805 plump helmets read as none, 13 asks for other
brews and 99% of the drink one wine, 46 meals ordered with nothing worthy to cook.

    python tests/test_111_crafts_table.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner  # noqa: E402,F401
import features  # noqa: E402
import planner_booze as B  # noqa: E402
import planner_farms as PF  # noqa: E402
import planner_farms_supply as F  # noqa: E402
import planner_stores as S  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402

features.load()
FIX = json.loads((ROOT / "tests/fixtures/f111/crafts-game1.json").read_text(encoding="utf-8"))
DAY = 1200


def rep(**kw):
    s = copy.deepcopy(FIX)
    s.update(kw)
    return s


def mem():
    m = Memory()
    m.farm_steer = "crops"
    m.ext = {"stores": {"table": "good"}, "farms": {}}
    return m


def ctx(m, **kw):
    return NS(memory=m, cfg={**PLANNER_CONFIG, **kw}, citizens=99, traits={}, rules={}, now=0)


def run(fn, s, c):
    p, notes = [], []
    fn(s, c, p, notes)
    return p, notes


def later(s, days):
    s = copy.deepcopy(s)
    s["date"]["tick"] += days * DAY
    return s


def full(s):
    """The report as the mended bridge gives it: the plants of a crop counted with every seed of it sown."""
    s["farms"]["crops"]["MUSHROOM_HELMET_PLUMP"]["stock"] = 2700
    return s


@test("fields: plump helmets counted with every seed sown: at rest, and none of the season's plan (81 of 100 tiles before)")
def _():
    m, cfg = mem(), PLANNER_CONFIG
    plots = PF.farm_plots_live(rep(), cfg)
    before = S.fields_plan(rep(), m, cfg, 99, plots, 100)["summer"]
    after = S.fields_plan(full(rep()), m, cfg, 99, plots, 100)["summer"]
    assert dict(before)["MUSHROOM_HELMET_PLUMP"] > 60, before
    assert "MUSHROOM_HELMET_PLUMP" not in dict(after) and dict(after).get("GRASS_TAIL_PIG"), after


@test("seed brew: none of a crop at rest whose wine fills the store; as before with the switch off, or a store in balance")
def _():
    s = full(rep(orders=[]))
    s["farms"]["crops"]["MUSHROOM_HELMET_PLUMP"]["seeds"] = 7

    def brews(s, **kw):
        p = []
        PF._seed_reserve_rule(s, mem(), {**PLANNER_CONFIG, **kw}, p, [])
        return [x.rule for x in p if x.rule == "seed_brew"]
    assert brews(s, farms_seed_rest_on=False) == ["seed_brew"]
    assert brews(s) == []
    s["supplies"]["drink_by_kind"] = {"PLANT:MUSHROOM_HELMET_PLUMP:DRINK": 300, "PLANT:GRASS_TAIL_PIG:DRINK": 300}
    assert brews(s) == ["seed_brew"]
    s = full(rep(orders=[]))
    s["farms"]["crops"]["GRASS_TAIL_PIG"].update(seeds=2, stock=59)        # another crop short of seed: brewed
    p = []
    PF._seed_reserve_rule(s, mem(), PLANNER_CONFIG, p, [])
    assert any(x.rule == "seed_brew" and "pig tail" in x.reason for x in p), [x.reason for x in p]


@test("table: the fine and lavish meals left standing are taken off, one a day; never short of meals, a player's, or with the switch off")
def _():
    s = rep()
    p, _n = run(F.table_trim, s, ctx(mem()))
    fine = next(o for o in s["orders"] if o["recipe"] == "prepare_fine_meal")
    assert [x.action for x in p] == [{"type": "cancel_work_order", "order_id": fine["id"]}], p
    assert not run(F.table_trim, s, ctx(mem(), farms_table_trim_on=False))[0]
    for o in s["orders"]:
        o["by_ai"] = False
    assert not run(F.table_trim, s, ctx(mem()))[0]
    s = rep()
    s["stocks"]["prepared_meals"] = s["supplies"]["meal_servings"] = 60
    assert not run(F.table_trim, s, ctx(mem()))[0]
    s = rep()
    s["supplies"]["flour"] = 40                                  # food for good meals: the lavish stay, the plain go
    s["orders"] = [o for o in s["orders"] if o["recipe"] != "prepare_fine_meal"]
    assert not run(F.table_trim, s, ctx(mem()))[0]


@test("other drinks: every waiting brew is named while one drink fills the store; four asks for nothing, then a rest with the reason")
def _():
    m, cfg = mem(), PLANNER_CONFIG
    s = rep()
    s["farms_watch"].update(brew_waiting=2, barrels_free=0, barrels_away=21)
    for day in range(4):
        t = later(s, day * 2)
        F.note_cycle(t, m, cfg)
        p, notes = run(B.kinds_rule, t, ctx(m))
        assert p and p[0].action == {"type": "farms_brew_kinds", "all": True}, (day, notes)
        F.record(p[0].action, {"ok": True, "named": 1}, m, planner.abs_tick(t))
    t = later(s, 8)
    F.note_cycle(t, m, cfg)
    p, notes = run(B.kinds_rule, t, ctx(m))
    assert not p and "0 empty barrels and pots in reach, 21 out of it" in notes[0], (p, notes)
    assert run(B.kinds_rule, t, ctx(m, farms_kinds_follow_on=False))[0][0].action == {"type": "farms_brew_kinds"}
    assert run(B.kinds_rule, later(s, 21), ctx(m))[0]                       # tried again after the rest
    t["supplies"]["drink_by_kind"]["PLANT:GRASS_TAIL_PIG:DRINK"] = 30       # it came: goes on
    F.note_cycle(t, m, cfg)
    assert m.ext["farms"]["kinds"]["n"] == 0 and run(B.kinds_rule, t, ctx(m))[0]


@test("other drinks: a small brew order when none is open, once a week, never without barrels, thin drink or an alarm")
def _():
    m = mem()
    s = rep(orders=[], civ_alert=False)
    s["farms_watch"]["barrels_free"] = 21
    p, _n = run(F.other_brew_rule, s, ctx(m))
    assert len(p) == 1 and p[0].action["recipe"] == "brew_drink" and p[0].action["amount"] == 4, p
    F.record(p[0].action, {"ok": True}, m, planner.abs_tick(s))
    assert not run(F.other_brew_rule, later(s, 3), ctx(m))[0] and run(F.other_brew_rule, later(s, 8), ctx(m))[0]
    for change in ({"civ_alert": True}, {"stocks": dict(s["stocks"], drink=200)},
                   {"farms_watch": dict(s["farms_watch"], barrels_free=2)}, {"farms_kitchen": {"brew_kinds": {}}},
                   {"orders": rep()["orders"]}):
        assert not run(F.other_brew_rule, dict(copy.deepcopy(s), **change), ctx(mem()))[0], change
    assert not run(F.other_brew_rule, s, ctx(mem(), farms_kinds_follow_on=False))[0]


@test("kitchen: the ban for spare meals has two lines: a meal eaten does not lift it (it came and went each cycle)")
def _():
    s = rep()
    m = mem()
    line = 99 * PLANNER_CONFIG["meals_per_dwarf"] * PLANNER_CONFIG.get("kitchen_ban_meals_factor", 3)
    s["stocks"].update(prepared_meals=int(line) - 5, drink=int(99 * PLANNER_CONFIG["drink_recovered_per_dwarf"]) + 5)

    def asked(banned):
        m.kitchen_ban, p = banned, []
        PF._kitchen_rule(s, m, PLANNER_CONFIG, p)
        return [x.action["ban"] for x in p if x.action["type"] == "kitchen_brewables"]
    assert asked(False) == [] and asked(True) == []
    s["stocks"]["prepared_meals"] = int(line * 0.8)
    assert asked(True) == [False]


# --- the bridge ----------------------------------------------------------------------------

import harness  # noqa: E402


def world_of(name):
    """Another test file's made-up fort, without its own tests in this file's count."""
    import importlib
    keep, end = list(harness.RESULTS), harness.finish
    harness.finish = lambda: None
    try:
        return importlib.import_module(name)
    finally:
        harness.finish = end
        harness.RESULTS[:] = keep


T106 = world_of("test_106_farms")

if T106.LuaRuntime is not None:
    @test("bridge: a crop's plants are counted when every seed of it is in the ground")
    def _():
        lua, W = T106.world()
        W.plot(1)
        W.seeds[1] = 0
        W.set_seeds()
        W.env.df["global"].world["items"].other.PLANT = lua.eval(
            "{{flags = {rotten = false}, getMaterialIndex = function() return 1 end, getStackSize = function() return 2800 end}}")
        crops = W.env.farms_report().crops
        got = [(c.seeds, c.stock) for c in crops.values()]
        assert (0, 2800) in got, got

    @test("bridge: empty barrels in reach and out of it; full, forbidden and taken ones are neither")
    def _():
        lua, W = T106.world()
        lua.execute("""local W = ...
          local env = W.env
          env.citizen_groups = function() return {[1] = true} end
          env.walk_group = function(x) return x == 999 and 2 or 1 end
          env.dfhack.items.getContainedItems = function(it) return it.has or {} end
          local function b(x, t) t = t or {}; t.flags = t.flags or {}; t.pos = {x = x, y = 1, z = 1}; t.id = x; return t end
          env.df.global.world.items.other.BARREL = {b(1), b(2), b(999), b(3, {has = {1}}), b(4, {flags = {forbid = true}}),
            b(5, {flags = {in_job = true}})}
          env.df.global.world.items.other.TOOL = {b(6, {subtype = {id = 'ITEM_TOOL_LARGE_POT'}}), b(7, {subtype = {id = 'ITEM_TOOL_JUG'}})}""", W)
        free, away, spots, _held = W.feat.barrels_free()       # (0.112: and those a pile claimed)
        assert (free, away) == (3, 1) and spots[1][1] == 999, (free, away)

    @test("bridge: a still under the open sky is not asked into the shelter all alarm long")
    def _():
        _lua, W = T106.world()
        W.still(1)
        assert W.feat.report().stills_outside == 1
        W.sky["120,144,169"] = True
        assert W.feat.report().stills_outside is None

    T1091 = world_of("test_1091_society")

    @test("bridge: with all, every waiting brew is named while stacks last; without it, half of them as before")
    def _():
        for all_, want in ((None, 2), (True, 4)):
            lua, w = T1091.farm_world()
            b = w.still(4)
            for i in range(1, 5):
                b.jobs[i].items, b.jobs[i].flags = lua.table(), lua.table()
                b.jobs[i].job_items = lua.eval("{elements = {{has_material_reaction_product = 'DRINK_MAT', mat_type = -1, mat_index = -1}}}")
            mk = lua.eval("function(k, n) return {mat_type = 419, mat_index = k, flags = {}, pos = {x = 113, y = 143, z = 169}, "
                          "id = 1, getStackSize = function() return n end} end")
            w.env.df["global"].world["items"].other.PLANT = lua.table_from([mk(1, 500)] + [mk(4, 5) for _ in range(6)])
            T1091.links(lua, w, b)
            assert w.feat.brew_kinds(lua.table_from({"all": all_} if all_ else {})).named == want

    T37 = world_of("test_item37_meals")

    @test("bridge: plants the seed reserve keeps from the cooks are no worthy food left for them (2,792 of 2,852 on 25 Dec)")
    def _():
        L, H = T37.LUA, T37.H
        H.scripts = L.table()
        env = H.module()
        got = L.execute("""local env, H = ...
          local store = {}
          H.dfhack.kitchen = {addExclusion = function() return true end, removeExclusion = function() return true end,
                              findExclusion = function(j, t, s, mt) return mt == 103 and 4 or -1 end}
          H.dfhack.persistent = H.dfhack.persistent or {}
          H.dfhack.persistent.getSiteData = function(k, d) return store[k] or d end
          H.dfhack.persistent.saveSiteData = function(k, v) store[k] = v end
          H.dfhack.matinfo = {decode = function() return {material = {flags = {EDIBLE_COOKED = true}}} end}
          H.dfhack.items = H.dfhack.items or {}
          H.dfhack.items.getValue = function(it) return it:getStackSize() * 4 end
          local function plant(n, mt) return {flags = {}, getStackSize = function() return n end, getSubtype = function() return -1 end,
            getActualMaterial = function() return mt end, getActualMaterialIndex = function() return 7 end} end
          H.df.item_type = {PLANT = 1, PLANT_GROWTH = 2, SEEDS = 3, EGG = 4, FISH = 5, LIQUID_MISC = 6, GLOB = 7,
                            MEAT = 8, CHEESE = 9, POWDER_MISC = 10}
          H.df.global.world.items = {other = {PLANT = {plant(2792, 101), plant(9, 102), plant(50, 103)}, PLANT_GROWTH = {},
            SEEDS = {}, EGG = {}, FISH = {}, LIQUID_MISC = {}, GLOB = {}, MEAT = {}, CHEESE = {}, POWDER_MISC = {}}}
          local holds = env.kitchen_holds_load(false)
          env.kitchen_hold(holds, {t = 1, s = -1, mt = 101, mi = 7}, 'seed:PLUMP')
          env.kitchen_hold(holds, {t = 1, s = -1, mt = 102, mi = 7}, 'cheap')
          env.kitchen_holds_save(holds)
          local _, kept = env.cheap_cook_kinds(3)
          return kept""", env, H)
        assert got == 9, got

finish()
