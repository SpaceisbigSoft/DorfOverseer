"""(0.117 types2) What a type is for goes on after its first level: the herd's work, a closed fort's cloth, a devout fort's library, metal and its fuel.

    python tests/test_117_types2_work.py
"""
from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402
import planner  # noqa: E402,F401
import features  # noqa: E402

features.load()
import design_rules  # noqa: E402
import planner_type_first as F  # noqa: E402
import planner_type_work as W  # noqa: E402
from planner import Memory, plan  # noqa: E402
from planner_building_stores import BASIC_STOCKPILES  # noqa: E402
from planner_core import PLANNER_CONFIG as C, young_fort  # noqa: E402

FOUND = ROOT / "tests" / "fixtures" / "f115" / "found-y251-spring.json.gz"
OFF = {**C, "type_work_on": False, "type_fuel_on": False}


def fort(name: str) -> dict:
    """The real first year's end as a young fort of nine that has what it needs to live, and its hospital."""
    s = json.loads(gzip.decompress(FOUND.read_bytes()))
    s["settings"]["traits"] = dict(design_rules.PRESET_SLIDERS[name])
    s["projects"].update(open=[], max_open=2)
    s["dwarves"].update(total=9, adults=9, needs_medical_care=0)
    s["stocks"].update(drink=99, prepared_meals=99, plants=40, plant_growths=0, meat=0, fish=0, cheese=0, eggs=0, cloth=5, thread=5, rough_gems=0)
    s["dead"].update(free_tombs=0, unburied=0, ghosts=0, why={})
    s["orders"] = []
    s["buildings"]["other"]["Bed"] = 20
    assert young_fort(s, C)
    return s


def stand(s: dict, *shops) -> dict:
    s["buildings"]["workshops"].update({w: 1 for w in shops})
    return s


def orders(s: dict, cfg=None) -> dict:
    keep = {k: C[k] for k in cfg or {}}
    C.update(cfg or {})
    try:
        return {p.action["recipe"]: p.action for p in plan(copy.deepcopy(s), Memory())[0] if p.action.get("type") == "work_order"}
    finally:
        C.update(keep)


def level(s: dict, cfg=C):
    got = F.level(s, s["settings"]["traits"], cfg, Memory(), {}, [])
    return got and got[0]


def herd(name: str) -> dict:
    s = stand(fort(name), "Farmers", "Loom")
    s["herd"] = {**(s.get("herd") or {}), "tame": 14, "milk_now": 3, "wool_now": 2}
    s["supplies"].update(milkable=3, milk=2, shearable=2)
    s["stocks"]["thread"] = 6
    return s


@test("a young Garden fort milks, makes cheese, shears and weaves at the benches it dug early; other young forts wait as before")
def _():
    got = orders(herd("Garden fort"))
    assert {"milk_creature", "make_cheese", "shear_creature"} <= set(got), sorted(got)
    assert W.cloth_early(herd("Garden fort"), C) and not W.herd_early(herd("Merchant city"), C)
    for s, cfg in ((herd("Garden fort"), {"type_work_on": False}), (herd("Merchant city"), None)):
        assert not {"milk_creature", "make_cheese", "shear_creature"} & set(orders(s, cfg)), s["settings"]["traits"]


@test("...not while drink is short, somebody lies dead, or a bench is missing")
def _():
    dry, dead, bench = herd("Garden fort"), herd("Garden fort"), herd("Garden fort")
    dry["stocks"]["drink"], dead["dead"]["unburied"] = 5, 1
    del bench["buildings"]["workshops"]["Loom"]
    assert not W.herd_early(dry, C) and not W.herd_early(dead, C) and not W.cloth_early(bench, C)


def stores(s: dict, there: bool) -> dict:
    s["logistics"]["storage"] = {k: {"tiles": 20 if there else 0, "used": 1, "loose": 0} for k in BASIC_STOCKPILES + F.MORE_PILES}
    return s


@test("a Hermit hold's stores first, then a farmer's and a loom; nothing more once they stand; before, never")
def _():
    s = fort("Hermit hold")
    assert level(stores(s, False))["kind"] == "storage"
    s = stores(s, True)
    s["buildings"]["workshops"].pop("Loom", None)
    assert level(s) == {"type": "start_project", "kind": "workshops", "shops": ["Farmers", "Loom"]}, level(s)
    assert level(s, OFF) is None and level(stand(copy.deepcopy(s), "Farmers", "Loom")) is None
    assert W.cloth_early(stand(s, "Farmers", "Loom"), C)


def temples(s: dict, *rows, library: bool = False) -> dict:
    keep = [e for e in s["locations"]["list"] if e["type"] not in ("TEMPLE", "LIBRARY")] + list(rows) + [{"type": "LIBRARY", "id": 9}] * library
    s["locations"].update(list=keep, count={k: sum(e["type"] == k for e in keep) for k in {e["type"] for e in keep}})
    return s


@test("a Monastery's library follows its temple: not before it, not for the corner of the dining hall, not twice")
def _():
    real, corner = {"type": "TEMPLE", "id": 5}, {"type": "TEMPLE", "id": 5, "over_dining": True}
    s = fort("Monastery")
    assert level(temples(s, real)) == {"type": "start_project", "kind": "library", "bookcases": 6}
    grown = temples(fort("Monastery"), real)
    grown["dwarves"].update(total=20, adults=20)
    grown["stocks"].update(drink=300, prepared_meals=300)
    assert level(grown)["kind"] == "library"
    for t in (temples(s, corner), temples(s), temples(s, real, library=True)):
        assert level(t) is None
    assert level(temples(s, real), OFF) is None and level(temples(fort("Garden fort"), real))["kind"] == "workshops"
    bare = temples(copy.deepcopy(s), real)
    bare["buildings"]["stockpiles"] = 0                                        # (not one pile yet: the stores first)
    assert level(bare) is None
    s["stocks"]["drink"] = 5
    assert level(temples(s, real)) is None


@test("full piles go before a library and a closed fort's loom, not before a type's first level")
def _():
    a, lib, shops = {"kind": "storage"}, ({"kind": "library"}, ""), ({"kind": "workshops"}, "")
    assert W.stores_first(a, lib, {}) and W.stores_first(a, shops, {"outsiders": -150}) and not W.stores_first(a, shops, {"agriculture": 120})
    assert not W.stores_first({"kind": "tombs"}, lib, {}) and not W.stores_first(None, lib, {}) and not W.stores_first(a, None, {})


@test("the type's level goes before bedrooms for dwarves still to come, never before a bed somebody there will want")
def _():
    a = {"kind": "bedrooms"}
    assert W.beds_to_spare(a, C, 16, 20) and W.beds_to_spare(a, C, 16, 18) and not W.beds_to_spare(a, C, 16, 17)
    assert not W.beds_to_spare({"kind": "hospital"}, C, 16, 20) and not W.beds_to_spare(a, OFF, 16, 20)
    s = fort("Garden fort")
    s["buildings"]["other"]["Bed"] = 11                                        # (nine dwarves; it wants five spare)
    def begun(cfg=None):
        keep = {k: C[k] for k in cfg or {}}
        C.update(cfg or {})
        try:
            return [p.action["kind"] for p in plan(copy.deepcopy(s), Memory())[0] if p.rule == "build" and p.action.get("type") == "start_project" and not p.action.get("urgent")]
        finally:
            C.update(keep)
    assert begun() == ["workshops"] and begun({"type_work_on": False}) == ["bedrooms"], (begun(), begun({"type_work_on": False}))


def metal(name: str, bars: int, fuel: int, coal: int = 0, wood: int = 60) -> dict:
    s = fort(name)
    s["buildings"]["furnaces"].update(Smelter=1, WoodFurnace=1)
    s["military"].setdefault("gear", {})["bars"] = {"IRON": bars}
    s["industry"].update(ore_stock=80, ore_stock_by={"MAGNETITE": {"metals": ["IRON"], "n": 80}}, flux_stock=0)
    s["supplies"].update(fuel=fuel, wood_reach=wood)
    s["stocks"]["wood"] = wood
    s["stone_use"]["economic"] = {"LIGNITE": {"n": coal}} if coal else {}
    return s


@test("a Deep mine smelts past fifty bars, up to the line it mines for, and leaves the forge its ten fuel; others stop at fifty")
def _():
    assert orders(metal("Deep mine", 60, 18))["smelt_ore"]["amount"] == 8 and "smelt_ore" not in orders(metal("Deep mine", 60, 10))
    assert orders(metal("Deep mine", 20, 8))["smelt_ore"]["amount"] == 8
    assert "smelt_ore" not in orders(metal("Deep mine", 145, 40)) and "smelt_ore" not in orders(metal("War-hold", 60, 40))
    assert "smelt_ore" not in orders(metal("Deep mine", 60, 18), {"type_work_on": False})


@test("no fuel and coal in store: charcoal from the few logs in reach; the last piece of fuel is the coke's")
def _():
    s = metal("Deep mine", 37, 0, coal=17, wood=9)                              # (its last report of the played year)
    assert orders(s)["make_charcoal"]["amount"] >= 1 and "make_charcoal" not in orders(s, {"type_fuel_on": False})
    assert "make_charcoal" not in orders(metal("Deep mine", 37, 0, wood=9)) and "make_charcoal" not in orders(metal("Deep mine", 37, 0, coal=17, wood=1))
    one = orders(metal("Deep mine", 37, 1, coal=17))
    assert one["coke_lignite"]["amount"] == 1 and "smelt_ore" not in one
    assert orders(metal("Deep mine", 37, 1))["smelt_ore"]["amount"] == 1        # (no coal: nothing to keep it for)
    q = metal("Deep mine", 37, 1, coal=17)
    q["orders"] = [{"id": 1, "recipe": "coke_lignite", "by_ai": True, "amount_left": 1, "amount_total": 1, "jobs": {"n": 0}}]
    assert "smelt_ore" not in orders(q)


@test("the charcoal burner of a fort of metal leaves the missing beds their logs and ten more; others keep thirty")
def _():
    for name, beds, keep in (("War-hold", 9, 10), ("War-hold", 4, 15), ("Deep mine", 9, 10), ("Garden fort", 9, 30)):
        s = fort(name)
        s["buildings"]["other"]["Bed"] = beds
        assert W.charcoal_keep(s, C, 30) == keep and W.charcoal_keep(s, OFF, 30) == 30, (name, beds)


if __name__ == "__main__":
    raise SystemExit(finish())
