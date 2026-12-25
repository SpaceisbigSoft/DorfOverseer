"""(0.109) Clothes from the cloth DFHack's tailor leaves alone, quivers from the moods' leather,
the archers' leatherworks, copper for boots and gauntlets (brain/planner_clothes.py). The states
are the 5 Dec reports of forts A, B (winter 252) and C (summer 254).

    python tests/test_109_clothes.py
"""

from __future__ import annotations

import copy
import gzip
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402
import planner_clothes as C  # noqa: E402
from order_check import CLOTH_KIND, order_needs  # noqa: E402
from planner import Memory, PLANNER_CONFIG, note_cycle, plan, select  # noqa: E402
from planner_core import abs_tick  # noqa: E402
from planner_moods import MOOD_CLOTH_BLOCKS, mood_blocked  # noqa: E402

FIX = ROOT / "tests/fixtures/f109"
A, B, C254 = (json.loads(gzip.decompress((FIX / f"clothes-{n}.json.gz").read_bytes()))
              for n in ("a-y252-winter", "b-y252-winter", "c-y254-summer"))
PLAIN = dict(PLANNER_CONFIG, stores_spare_on=False)      # (0.110) without the few pieces sewn ahead of arrivals
OFF = dict(PLANNER_CONFIG, homes_sew=False, gear_quivers_leather=False, gear_leather_shop=False, gear_copper_limbs=False)


def cycle(s, cfg=PLANNER_CONFIG):
    s, m = copy.deepcopy(s), Memory()
    note_cycle(s, m, cfg)
    ps = plan(s, m, cfg)[0]
    return ps, select(ps, s, m, cfg)


def sewn(s, cfg=PLANNER_CONFIG):
    return [(p.action["recipe"], p.action["amount"]) for p in cycle(s, cfg)[1][0]
            if re.match("(cloth|silk|yarn)_(shoes|trousers|shirt)", str(p.action.get("recipe")))]


@test("sew 1: B, 36 without trousers, 37 barefoot: the piece most lack, over the moods' reserve, never over the tailor's ten")
def _():
    s = copy.deepcopy(B)
    s["supplies"]["cloth_kinds"] = {"plant": 3, "silk": 0, "yarn": 8}     # plant at its reserve of 3: 0.108 sewed nothing
    assert sewn(s, OFF) == [], sewn(s, OFF)
    (recipe, n), = sewn(s)
    assert recipe == "yarn_trousers" and n == 5, (recipe, n)
    s["supplies"]["cloth_kinds"]["yarn"] = 40
    assert sewn(s)[0][1] == 7, "the tailor sews from the other thirty"
    s["tools"]["tailor"] = False
    assert sewn(s)[0][1] == 10
    s["needs"]["clothing"]["without"] = {"shoes": 5, "legs": 2, "body": 30}
    assert sewn(s)[0][0] == "yarn_shirt"


@test("sew 2: enough lying ready, on order or in the tailor's hands: none; unread: as before; the reserve and a mood's cloth are kept")
def _():
    s = copy.deepcopy(B)
    s["supplies"]["cloth_kinds"] = {"plant": 0, "silk": 0, "yarn": 9}
    s["needs"]["clothing"]["without"] = {"shoes": 0, "legs": 9, "body": 0}
    assert sewn(s, PLAIN) == [("yarn_trousers", 6)]
    s["needs"]["clothing"]["free_clothes"] = {"legs": {"ITEM_PANTS_PANTS": 7, "ITEM_PANTS_GREAVES": 30}, "body": []}
    assert sewn(s, PLAIN) == [("yarn_trousers", 2)]
    s["needs"]["clothing"]["free_clothes"]["legs"]["ITEM_PANTS_PANTS"] = 9
    assert sewn(s, PLAIN) == []
    del s["needs"]["clothing"]["free_clothes"]
    s["orders"].append({"id": 9001, "recipe": "yarn_trousers", "by_ai": True, "amount_left": 9, "amount_total": 9})
    assert sewn(s, PLAIN) == []
    s["orders"].pop()
    s["supplies"]["cloth_kinds"]["silk"] = 19                             # nine of them are the tailor's
    assert sewn(s, PLAIN) == []
    s["supplies"]["cloth_kinds"] = {"plant": 3, "silk": 3, "yarn": 3}
    assert sewn(s, PLAIN) == []
    for r in ("cloth_trousers", "silk_shirt", "yarn_shoes"):
        assert r in MOOD_CLOTH_BLOCKS[CLOTH_KIND[r]] and order_needs(r)["shop"] == "Clothiers"
    lua = (ROOT / "lua/ai-bridge-orders.lua").read_text(encoding="utf-8")
    for k in C.KINDS.values():
        for _part, word in C.PIECES:
            assert re.search(rf"^    {k}_{word} = \{{job = '\w+', item_subtype = 'ITEM_\w+', material_category = \{{'{k}'\}}\}},",
                             lua, re.M), (k, word)


@test("quivers: B, 5 archers without and 2 leather: ordered, where the moods' reserve held it; a mood waiting for leather still does")
def _():
    def quivers(s, cfg=PLANNER_CONFIG):
        return [p.action["amount"] for p in cycle(s, cfg)[1][0] if p.action.get("recipe") == "leather_quiver"]
    assert quivers(B, OFF) == [] and quivers(B) == [2], (quivers(B, OFF), quivers(B))
    held = [h for h in cycle(B, OFF)[1][1] if "leather_quiver" in h]
    assert held and "kept for strange moods" in held[0], held
    s = copy.deepcopy(B)
    s["moods"] = {"list": [{"unit_id": 5, "name": "Urist", "craft": True, "mood": "Fey", "days": 9, "workshop": "Leatherworks",
                            "missing": [{"item": "SKIN_TANNED", "need": "leather", "text": "leather", "quantity": 1}]}]}
    if "leather_quiver" in mood_blocked(s)[0]:
        assert quivers(s) == []
    else:
        raise AssertionError("the mood isn't read as wanting leather")


@test("shop: A, ten leather and 7 archers without a quiver, no leatherworks nor tanner's: one placed; no leather: the tanner's first")
def _():
    def shops(s, cfg=PLANNER_CONFIG):
        return [p.action["kind"] for p in cycle(s, cfg)[1][0] if p.action.get("type") == "place_mood_shop"
                and p.rule == "gear_leather_shop"]
    assert A["civ_alert"] is True and shops(A) == [], "nothing is put up under the alarm"
    s = dict(copy.deepcopy(A), civ_alert=False)
    assert s["stocks"]["leather"] == 10 and shops(s, OFF) == [] and shops(s) == ["Leatherworks"], shops(s)
    s["stocks"].update(leather=0)
    s["stocks"].pop("leather_free", None)
    assert shops(s) == ["Tanners"]
    s["military"]["gear"]["quivers_assigned"] = s["military"]["gear"]["ranged_places"]
    assert shops(s) == ["Tanners"], "(0.110 3.2) for the soldiers' waterskins too"
    assert shops(s, dict(PLANNER_CONFIG, orders_armoury_on=False)) == []


@test("the report counts finished trousers and shirts nobody owns, by kind (lua/ai-society-needs.lua)")
def _():
    from lupa.lua53 import LuaRuntime
    from test_society import FAKE, module_src
    env = LuaRuntime(unpack_returned_tuples=True).execute(FAKE, module_src("ai-society.lua"))[0]
    env["load"]("""local function it(id, owned) return {flags = {owned = owned}, subtype = {id = id}, wear = 0} end
      df.global.world.items = {other = {PANTS = {[0] = it('ITEM_PANTS_PANTS'), [1] = it('ITEM_PANTS_PANTS', true),
        [2] = it('ITEM_PANTS_GREAVES')}, ARMOR = {[0] = it('ITEM_ARMOR_SHIRT')}, SHOES = {}, GOBLET = {}}}""",
                "t", "t", env)()
    kinds = {k: dict(env.free_items_count(k, True).kinds) for k in ("PANTS", "ARMOR")}
    assert kinds["PANTS"].get("ITEM_PANTS_PANTS") == 1 and kinds["ARMOR"] == {"ITEM_ARMOR_SHIRT": 1}, kinds
    src = (ROOT / "lua/ai-society-needs.lua").read_text(encoding="utf-8")
    assert "out.free_clothes = {legs = legs and legs.kinds or nil, body = body and body.kinds or nil}" in src


@test("copper: C, 2 iron ore left, 37 of copper ore by, 39 without boots: smelted beside the iron's order, which it never holds")
def _():
    def smelts(s, cfg=PLANNER_CONFIG):
        return {(p.rule, p.action["material"][10:]) for p in cycle(s, cfg)[0] if p.action.get("recipe") == "smelt_ore"}
    s = copy.deepcopy(C254)
    want = ("gear_copper_limbs", "TETRAHEDRITE")
    assert want not in smelts(s, OFF) and {r for r, _ in smelts(s, OFF)} == {"smelt"} and want in smelts(s), smelts(s)
    s["orders"].append({"id": 9001, "recipe": "smelt_ore", "material": "INORGANIC:TETRAHEDRITE", "by_ai": True,
                        "amount_left": 10, "amount_total": 10})
    assert {r for r, _ in smelts(s)} == {"smelt"} and {r for r, _ in smelts(s, OFF)} <= {"export_ore"}, "the iron's own order goes on"
    s["orders"].pop()
    for change in (lambda x: x["military"]["gear"]["kit"]["body"].update(given=40),          # shirts wait for iron
                   lambda x: x["industry"]["ore_stock_by"]["HEMATITE"].update(n=30),         # iron enough to smelt
                   lambda x: x["supplies"].update(fuel=5),
                   lambda x: x["military"]["gear"]["bars"].update(COPPER=25)):
        t = copy.deepcopy(s)
        change(t)
        assert want not in smelts(t)
    # the bars it brings go into boots and gauntlets
    s["military"]["gear"]["bars"]["COPPER"] = s["military"]["gear"]["all_bars"]["COPPER"] = 20
    made = {(p.action["recipe"], p.action.get("material")) for p in cycle(s)[0] if p.rule in ("arms", "arms_kit")}
    assert ("metal_gauntlets", "INORGANIC:COPPER") in made or ("metal_high_boots", "INORGANIC:COPPER") in made, made


@test("review: a claimed cloth isn't the tailor's; an unread tailor isn't counted on; a held recipe gives way to another")
def _():
    s = copy.deepcopy(B)
    s["needs"]["clothing"]["without"] = {"shoes": 0, "legs": 0, "body": 5}
    s["supplies"]["cloth_kinds"] = {"plant": 16, "silk": 0, "yarn": 8}
    s["orders"] = [{"id": 9001, "recipe": "cloth_bag", "by_ai": True, "amount_left": 6, "amount_total": 6}]
    assert sewn(s) == [("cloth_shirt", 5)], sewn(s)
    s["orders"], s["supplies"]["cloth_kinds"] = [], {"plant": 16, "silk": 0, "yarn": 0}
    assert sewn(s) == []                                # the tailor's six are enough
    s["tools"].pop("tailor")
    assert sewn(s) == [("cloth_shirt", 5)]
    s["supplies"]["cloth_kinds"] = {"plant": 10, "silk": 0, "yarn": 9}
    s["needs"]["clothing"]["without"] = {"shoes": 0, "legs": 9, "body": 5}
    now = abs_tick(s)
    for recipes, got in (((), "cloth_trousers"), (("cloth_trousers",), "cloth_shirt"),
                         (("cloth_trousers", "cloth_shirt"), "yarn_trousers")):
        for book in ("misses", "stuck"):
            m, ps = Memory(), []
            if book == "misses":
                m.order_loop = {"misses": {f"{r}|": {"tick": now, "n": 2, "missing": None, "snap": {}} for r in recipes}}
            else:
                m.stuck_cancelled = {r: {"tick": now, "n": 2} for r in recipes}
            C.sew(s, PLANNER_CONFIG, 60, ps, m)
            assert [p.action["recipe"] for p in ps] == [got], (book, recipes, ps)


@test("review: quivers on order don't stand in for the shop they need; the tanner's holds no leatherworks up; gear_on off: neither rule")
def _():
    from types import SimpleNamespace
    s = dict(copy.deepcopy(A), civ_alert=False)
    s["orders"].append({"id": 9001, "recipe": "leather_quiver", "by_ai": True, "amount_left": 9, "amount_total": 9})

    def asked(fn, x, cfg):
        ps = []
        fn(x, SimpleNamespace(cfg=cfg, memory=Memory()), ps, [])
        return ps
    assert asked(C.leather_shop, s, PLANNER_CONFIG)
    off = dict(PLANNER_CONFIG, gear_on=False)
    assert asked(C.copper_limbs, C254, PLANNER_CONFIG)
    assert not asked(C.leather_shop, s, off) and not asked(C.copper_limbs, C254, off)
    assert PLANNER_CONFIG["gear_leather_shop_cooldown_ticks"] <= 2 * 1200
    # copper: sized in ore stones (four bars each), the iron's fuel left alone
    big = copy.deepcopy(C254)
    assert asked(C.copper_limbs, big, PLANNER_CONFIG)[0].action["amount"] == 5
    big["supplies"]["fuel"], iron = 20, sum(v["n"] for v in big["industry"]["ore_stock_by"].values() if "IRON" in v["metals"])
    big["industry"]["ore_stock_by"]["HEMATITE"]["n"] += 10 - iron
    tight = dict(PLANNER_CONFIG, gear_copper_fuel=12)
    big["supplies"]["fuel"] = 12
    assert asked(C.copper_limbs, big, tight)[0].action["amount"] == 2
    big["supplies"]["fuel"] = 10
    assert not asked(C.copper_limbs, big, dict(tight, gear_copper_fuel=1))


@test("review: an order for copper ore that has run out doesn't hold the iron's; one for iron ore, or any ore, still counts")
def _():
    def left(mat):
        s = copy.deepcopy(C254)
        s["orders"] = [{"id": 1, "recipe": "smelt_ore", "material": mat, "by_ai": True, "amount_left": 3}]
        return len(C.iron_view(s, PLANNER_CONFIG)["orders"])
    assert left("INORGANIC:MALACHITE") == 0 and left("INORGANIC:TETRAHEDRITE") == 0
    assert left("INORGANIC:LIMONITE") == 1 and left(None) == 1


@test("review: clothes in a sealed part are not free ones; socks are no shoes")
def _():
    from lupa.lua53 import LuaRuntime
    from test_society import FAKE, module_src
    env = LuaRuntime(unpack_returned_tuples=True).execute(FAKE, module_src("ai-society.lua"))[0]
    out = env["load"]("""
      local function worn(...) local t = {} for i, id in ipairs({...}) do
          t[i] = {mode = 2, item = {wear = 0, subtype = {id = id}, getType = function() return 7 end}} end return t end
      df.item_type = setmetatable({[7] = 'SHOES'}, {__index = df.item_type})
      dfhack.units.isBaby = function() return false end
      df.global.world.items = {other = {PANTS = {[0] = {flags = {}, subtype = {id = 'ITEM_PANTS_PANTS'}, wear = 0}}}}
      dfhack.items.getHolderBuilding = function() return nil end
      dfhack.items.getPosition = function() return 1, 1, 1 end
      dfhack.maps = {getWalkableGroup = function() return 5 end}
      xyz2pos = xyz2pos or function(x, y, z) return {x = x, y = y, z = z} end
      local c = clothing_census({{inventory = worn('ITEM_SHOES_SOCKS')}, {inventory = worn('ITEM_SHOES_SHOES')}})
      return {c.without.shoes, free_items_count('PANTS', true, {[5] = true}).n, free_items_count('PANTS', true, {[4] = true}).n}
    """, "t", "t", env)()
    assert [out[1], out[2], out[3]] == [1, 1, 0], [out[1], out[2], out[3]]


if __name__ == "__main__":
    sys.exit(finish())
