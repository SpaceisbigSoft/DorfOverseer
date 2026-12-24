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
from planner_moods import MOOD_CLOTH_BLOCKS, mood_blocked  # noqa: E402

FIX = ROOT / "tests/fixtures/f109"
A, B, C254 = (json.loads(gzip.decompress((FIX / f"clothes-{n}.json.gz").read_bytes()))
              for n in ("a-y252-winter", "b-y252-winter", "c-y254-summer"))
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
    assert sewn(s) == [("yarn_trousers", 6)]
    s["needs"]["clothing"]["free_clothes"] = {"legs": {"ITEM_PANTS_PANTS": 7, "ITEM_PANTS_GREAVES": 30}, "body": []}
    assert sewn(s) == [("yarn_trousers", 2)]
    s["needs"]["clothing"]["free_clothes"]["legs"]["ITEM_PANTS_PANTS"] = 9
    assert sewn(s) == []
    del s["needs"]["clothing"]["free_clothes"]
    s["orders"].append({"id": 9001, "recipe": "yarn_trousers", "by_ai": True, "amount_left": 9, "amount_total": 9})
    assert sewn(s) == []
    s["orders"].pop()
    s["supplies"]["cloth_kinds"]["silk"] = 19                             # nine of them are the tailor's
    assert sewn(s) == []
    s["supplies"]["cloth_kinds"] = {"plant": 3, "silk": 3, "yarn": 3}
    assert sewn(s) == []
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
    assert shops(s) == []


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
    assert {r for r, _ in smelts(s)} == {"smelt"} and smelts(s, OFF) == set(), "the iron's own order goes on"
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


if __name__ == "__main__":
    sys.exit(finish())
