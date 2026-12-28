"""(0.118q, 3.2) From ore to a dressed soldier in new forts: three waits of our own, out of the two-year games of 26 and 27 Dec.

1. The forge's level: the shops waited for its last tile (35 to 212 days from the ask; Deep mine, 163719: 172 of 198 tiles by day 154, all on day 268).
2. A young fort without a farm burned no charcoal beside a standing forge (Deep mine, 004431: days 244 to 461).
3. A squad in leather waited for a second set of metal shirts and helms (War-hold, 231311: 16 and 15 made for 7, days 171 to 298).

    python tests/test_118q_ore.py
"""
from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, have_lua, make_test, need_lua, test  # noqa: E402

harness.finish = lambda *a: None
import test_1072_army as TA  # noqa: E402
import test_118_army_whole as TW  # noqa: E402
harness.finish = finish
import planner  # noqa: E402
import planner_gear_arms as GA  # noqa: E402
from planner_core_fort import ALL_FOOD  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG as CFG, _traits, player_rules  # noqa: E402

LUA = B = W = TB = None
if have_lua():
    import test_builder as TB  # noqa: E402
    LUA, B, W = TB.LUA, TB.B, TB.W


def _before():
    need_lua()
    TB._reset(False)


lua_test = make_test(before=_before)
TRIO = ["WoodFurnace", "Smelter", "MetalsmithsForge"]


# ---- 1. each shop once its own room is dug ----------------------------------------------------

def level():
    r = TB.start(kind="workshops", shops=LUA.table_from(TRIO))
    assert r.ok, r.error
    p = W.persist["ai-overseer/projects"].list[1]
    cells = {c.text: (p.anchor.x + c.x, p.anchor.y + c.y) for c in p.cells.build.values()}
    return p, {k: cells[k] for k in ("ew", "es", "wf")}


def dig_all_but(z, rock):
    for (k, t) in list(W.tiles.items()):
        if t.designated:
            t.shape, t.designated = "FLOOR", False
    for x, y in rock:
        LUA.execute("local W, x, y, z = ...; W.set(x, y, z, {shape = 'WALL', designated = true})", W, x, y, z)


@lua_test("a shop goes up once its own room is dug, the level still being dug; the others wait; furnishing goes on as before")
def _():
    p, at = level()
    assert not B.furnish_early(p.id, True).ok, "nothing dug"
    x, y = at["wf"]
    dig_all_but(p.z, [(x + 1, y)])
    r = B.projects_report().open[1]
    assert r.phase == "dig" and sorted(r.early.ready.values()) == ["Smelter", "WoodFurnace"], dict(r.early or {})
    assert not B.furnish_project(p.id, True).ok, "the level itself is not done"
    assert B.furnish_early(p.id, True, True).ok and not [c for c in W.placed.values() if c.mode == "build"], "a dry run"
    got = B.furnish_early(p.id, True)
    assert got.ok and sorted(got.early.values()) == ["Smelter", "WoodFurnace"], dict(got)
    assert sorted(c.text for c in W.placed.values()) == ["es", "ew"] and p.phase == "dig"
    dig_all_but(p.z, [])
    assert B.furnish_project(p.id, True).ok and p.phase == "furnish"


@lua_test("no shop where the miners still have to come through, where something stands, or where nobody can walk")
def _():
    p, at = level()
    x, y = at["wf"]
    own = {(p.anchor.x + int(cx), p.anchor.y + int(cy)) for cx, col in B.layouts.tiles_from_dig(p.cells.dig).items() for cy in col}
    ring = next((x + dx, y + dy) for dx in (-2, 2, 0) for dy in (-2, 2, 0)
                if max(abs(dx), abs(dy)) == 2 and (x + dx, y + dy) in own)
    dig_all_but(p.z, [ring, at["es"]])
    LUA.execute("local W, x, y, z = ...; W.set(x, y, z, {building = true})", W, *at["ew"], p.z)
    assert B.projects_report().open[1].early.ready is None and not B.furnish_early(p.id, True).ok
    dig_all_but(p.z, [at["es"]])
    names = [x.name for x in B.early_shops(p).values()]
    assert names == ["MetalsmithsForge"], names
    real = B.walk_group
    try:
        B.walk_group = LUA.eval("function(z) return function(x, y, zz) return zz == z and 2 or 1 end end")(p.z)
        assert len(B.early_shops(p)) == 0
    finally:
        B.walk_group = real


@lua_test("a shop the game would not take is asked for twice, not for good")
def _():
    p, at = level()
    dig_all_but(p.z, [at["es"], at["ew"]])
    assert B.furnish_early(p.id, True).ok and B.furnish_early(p.id, True).ok       # (the fake fort keeps no building)
    assert not B.furnish_early(p.id, True).ok


def level_rule(early, cfg=CFG, tools=True):
    s = TA.fort()
    s["projects"] = {"open": [{"id": 6, "kind": "workshops", "phase": "dig", "next": False, "early": early,
                               "dig": {"dug": 182, "total": 198, "marked": 0, "queued": 9, "stuck": 0},
                               "furniture": {k: 1 for k in TRIO}}], "decorating": [], "max_open": 2}
    s["tools"] = {"buildingplan": tools}
    out = []
    planner._project_rules(s, _traits(s), cfg, out, [], lambda *a: True, Memory())
    return [p.action for p in out if p.action.get("early")]


@test("the brain asks for them, only with buildingplan and the switch on")
def _():
    ready = {"ready": ["Smelter", "WoodFurnace"], "placed": 0, "done": 0}
    assert level_rule(ready) == [{"type": "furnish_project", "project_id": 6, "early": True}], level_rule(ready)
    assert level_rule({"placed": 2, "done": 0}) == [] and level_rule(None) == []
    assert level_rule(ready, {**CFG, "shops_early_on": False}) == [] and level_rule(ready, tools=False) == []


# ---- 2. the forge without a farm --------------------------------------------------------------

def mine(cfg=CFG, **change):
    s = json.loads(gzip.open(ROOT / "tests" / "fixtures" / "f118" / "farmless_mine_winter250.json.gz", "rt").read())
    for k, v in change.items():
        s[k] = {**s[k], **v} if isinstance(v, dict) else v
    out = []
    planner._industry_rules(s, Memory(), cfg, s["dwarves"]["total"], out, [])
    return {p.rule: p.action for p in out}


@test("the Deep mine without soil: its furnaces stand, it is fed: charcoal, then coke and bars; nothing dug for it")
def _():
    assert mine()["fuel"]["recipe"] == "make_charcoal", mine()
    p = mine(supplies={"fuel": 6})
    assert p["fuel"]["recipe"].startswith("coke_") and p["smelt"]["recipe"] == "smelt_ore", p
    assert set(p) <= {"fuel", "smelt", "steel"}, p
    bare = mine(industry={"ore_stock": 0, "ore_stock_by": {}}, supplies={"fuel": 6})
    assert not {"ore", "industry"} & set(bare), bare


@test("...not while drink or food is short, nor before the smelter stands, nor with the switch off")
def _():
    assert mine(stocks={"drink": 40}) == {}, "3 a head"
    assert mine(stocks={k: 0 for k in ALL_FOOD}) == {}
    assert mine(buildings={"furnaces": {"WoodFurnace": 1}}) == {}
    assert mine({**CFG, "industry_farmless_on": False}) == {}


# ---- 3. leather to metal ----------------------------------------------------------------------

def squad(n, worn=None, bars=3, spare=(0, 0), cfg=CFG):
    """n men in leather, `worn` (shirts, helms) of metal given to them; -> (the uniform asked for, shirts and helms still missing)"""
    q = TA.squad(n, n, ai_uniform="Melee, leather armor", uniform=True)
    kit = {k: {"entries": n, "given": (worn or (0, 0))[i], "no_entry": 0} for i, k in enumerate(("body", "helms"))}
    s = TA.fort(sq=[q], bars=bars, kit=kit, forges=1, spare={"body": spare[0], "helms": spare[1], "weapons": 0},
                core_metal=None if worn is None else {str(q["id"]): {"body": worn[0], "helms": worn[1]}})
    uniform = [p.action["kind"] for p in TA.run(s, cfg)[0] if p.action["type"] == "set_uniform"]
    t = GA.arms_truth(s, Memory(), cfg, player_rules(s), _traits(s), 11, s["military"]["squads"], False)
    return uniform, (t["rows"]["body"]["missing"], t["rows"]["helms"]["missing"])


@test("the mail and helms the men in leather wear count: no second set for them, and the metal uniform at once")
def _():
    assert squad(7, (7, 7)) == (["metal"], (0, 0)), squad(7, (7, 7))
    assert squad(7, (5, 6), spare=(2, 1))[0] == ["metal"]
    got = squad(7, (4, 5))
    assert got == ([], (3, 2)), got
    assert squad(7, (6, 6))[0] == ["metal"], "three bars make the last shirt and helm"


@test("...an older bridge, or the switch off: as before; bare men in leather get metal by the bars alone")
def _():
    assert squad(7)[0] == [] and squad(7)[1] == (7, 7)
    assert squad(7, (7, 7), cfg={**CFG, "gear_metal_on": False}) == ([], (7, 7))
    assert squad(3, bars=14)[0] == ["metal"] and squad(3, bars=5)[0] == []


@test("lua: the metal shirt on a leather place is counted by its squad; a leather one is not")
def _():
    need_lua()
    lua, _n, env, _eq, _sq7 = TW.world()
    env.metal_token = lua.eval("function(it) return it.id == 71 and 'IRON' or nil end")
    g = env.reqscript("ai-military-gear")
    g.metal_token = env.metal_token
    lua.execute("local df = ...; df.uniform_category.head = 1", env.df)
    row = g.core_metal()["7"]
    assert (row.body, row.helms) == (1, 0), dict(row)
    g.metal_token = lua.eval("function() return nil end")
    assert g.core_metal() is None


if __name__ == "__main__":
    finish()
