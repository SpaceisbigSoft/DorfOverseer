"""(0.109) The ruler's catalogue on real reports of the 5 Dec run: menu, measures, stop signs, decrees, push.

    python tests/test_109_ruler_catalog.py
"""

from __future__ import annotations

import copy
import gzip
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402

import digest  # noqa: E402
import planner  # noqa: E402
import ruler_catalog as C  # noqa: E402
import ruler_facts as F  # noqa: E402
import ruler_lease as L  # noqa: E402
import ruler_push as P  # noqa: E402
import ruler_turn as T  # noqa: E402
import ruler_works as W  # noqa: E402
from planner_core import Memory, Proposal, abs_tick  # noqa: E402

FOLDER = ROOT / "tests" / "fixtures" / "f106" / "states"
CFG = {**planner.PLANNER_CONFIG, **C.RULER_CONFIG, "ruler_mode": "scripted"}
D = 1200


def raw(name="b-y252-winter") -> dict:
    return json.loads(gzip.open(FOLDER / f"{name}.json.gz").read())


def fort(name="b-y252-winter") -> dict:
    return digest.normalize(raw(name))


def every():
    for f in sorted(FOLDER.glob("*.json.gz")):
        yield f.name[:-8], digest.normalize(json.loads(gzip.open(f).read()))


def lease_of(s, kind, m=None, **answer):
    b = L.book({})
    row = next(r for r in C.menu(s, m or Memory(), b, CFG) if r["kind"] == kind)
    return b, L.open_lease(b, row, {"name": "The Work", "why": "wanted", **answer}, abs_tick(s), "scripted", CFG)


@test("menu: every row of 30 real reports fits the lease book's rules, and the kinds are those of the first menu")
def _():
    kinds, real, cfg = set(), 0, {**CFG, "ruler_stores_on": True, "ruler_arms_on": True}
    for name, s in every():
        rows = C.menu(s, Memory(), {}, cfg)
        assert [r for r in rows if r["kind"] not in ("stores", "bolts", "suits")] == C.menu(s, Memory(), {}, CFG), name      # (0.109.2, 0.118) off as shipped
        assert len({r["id"] for r in rows}) == len(rows), name
        for r in rows:
            kinds.add(r["kind"])
            assert set(r) == {"id", "kind", "title", "cost", "blockers", "levers", "measure", "now_value", "target",
                              "deadline_days", "stop_if", "repeat", "past", "why_now", "params"}, set(r)
            assert 0 < len(r["title"]) <= 40 and 0 < len(r["why_now"]) <= 100 and r["measure"]
            assert set(r["stop_if"]) <= L.STOP_CODES and 5 <= r["deadline_days"] <= 700 and 1 <= r["cost"]["labour"] <= 5
            assert all(isinstance(v, list) and v for v in r["params"].values())
            assert F.value(s, r["measure"], Memory()) == r["now_value"], r
            ok, why = L.can_open(L.book({}), r, abs_tick(s), CFG)
            assert ok or (why == "blocked" and r["blockers"]), (name, r["id"], why)
            real += ok
    # (no report of before 0.109 has a `renewal` section or a great work's: test_109_s15_renewal, test_109_ruler_works; missions want one that came home: test_110_ruler_menu)
    assert kinds == set(C.ROW_KINDS) - {"renewal"} - (set(W.KINDS) - {"landmark"}) - {"missions"}, set(C.ROW_KINDS) ^ kinds
    assert real > 60, real


@test("menu: the whole of it and the state fit one council message")
def _():
    s = fort()
    m = Memory()
    msg = T.council_message({}, L.book({}), C.slice_(s, m, {}, CFG), C.menu(s, m, {}, CFG),
                            C.decrees(s, m, CFG, ("name_hall", "name_squad")), CFG)
    assert len(msg.encode()) <= 4000 and "[Some data was cut to fit.]" not in msg, len(msg)


@test("menu: the owner's switches, a young or slow fort, hunger, and a level under way")
def _():
    s = fort()
    s["settings"]["levels"].update(temple=False, library=False)
    assert not {"temple", "library"} & {r["kind"] for r in C.menu(s, Memory(), {}, CFG)}

    def blocked(change, kind="library"):
        s = fort()
        change(s)
        return [r["blockers"] for r in C.menu(s, Memory(), {}, CFG) if r["kind"] == kind][0]
    assert not blocked(lambda s: None)
    assert blocked(lambda s: s.update(fps_low=20))
    assert blocked(lambda s: s["dwarves"].update(total=19))
    assert blocked(lambda s: s["stocks"].update(drink=5))
    assert blocked(lambda s: s["projects"]["open"].append({"id": 9, "kind": "library", "phase": "dig"}))
    assert blocked(lambda s: s["projects"]["open"].append({"id": 9, "kind": "jail", "phase": "dig", "ruler": True}))
    assert blocked(lambda s: s["projects"].pop("open"))


@test("menu (0.109.2): suits up to a few more than the soldiers, a second forge once an anvil lies ready")
def _():
    def rows(kind, change, cfg=None):
        s = fort()
        change(s)
        return [r for r in C.menu(s, Memory(), {}, {**CFG, "ruler_arms_on": True, **(cfg or {})}) if r["kind"] == kind]

    def clad(worn, soldiers):
        def change(s):
            s["dwarves"]["total"] = 100
            g = s["military"].setdefault("gear", {})
            g.update(soldiers=soldiers, forges=1, spare={"body": 0})
            g["kit"] = {**(g.get("kit") or {}), "body": {"given": worn, "entries": worn}}
        return change
    assert [r["target"] for r in rows("suits", clad(30, 60))] == [50]
    row = rows("suits", clad(64, 69))[0]
    assert row["target"] == 74 and row["title"] == "10 more suits of armour"
    assert not rows("suits", clad(73, 66)) and not rows("suits", clad(71, 70))
    assert rows("suits", clad(73, 66), {"ruler_suits_spare": 99})[0]["target"] == 93            # as before

    def forge(have, anvils, people=60):
        def change(s):
            s["dwarves"]["total"] = people
            s["buildings"]["workshops"]["MetalsmithsForge"] = have
            s["buildings"]["furnaces"].pop("MetalsmithsForge", None) if isinstance(s["buildings"].get("furnaces"), dict) else None
            if anvils is None:
                s["supplies"] = {"error": "lua"}
            else:
                s["supplies"]["anvils"] = anvils
        return change

    def second(change):
        return [r for r in rows("craft", change) if r["id"] == "craft:MetalsmithsForge"]
    r = second(forge(1, 2))[0]
    assert (r["now_value"], r["target"], r["measure"]) == (1, 2, "shop:MetalsmithsForge") and not r["blockers"]
    assert not any(second(forge(*x)) for x in ((1, 0), (1, None), (2, 2), (0, 2), (1, 2, 40)))
    s = fort()
    forge(1, 2)(s)
    book = L.book({})
    e = L.open_lease(book, r, {"name": "x", "params": {}}, abs_tick(s), "scripted", CFG)
    assert P.push(s, Memory(), e, CFG, [])[0].action["shops"] == ["MetalsmithsForge"]


@test("stores (0.109.2): a thing DF counts while it still waits to be carried is not in the hospital")
def _():
    def short(inside, **have):
        s = fort()
        want = {"thread": 30000, "cloth": 20000, "soap": 750, "splints": 5, "crutches": 5, "buckets": 2}
        s["locations"]["list"] = [{"id": 1, "type": "HOSPITAL", "want": want, "have": {**want, **have}}]
        s["supplies"]["hospital"] = inside
        return F.hospital_short(s)
    assert short({"thread": 2, "cloth": 2, "soap": 5}) == {}
    assert short({"thread": 2, "cloth": 1, "soap": 0}) == {"cloth": (1, 2), "soap": (0, 5)}         # fort A, winter 257
    assert short({"thread": 2, "cloth": 2, "soap": 5}, soap=300) == {"soap": (2, 5)}                # part used
    assert short({"thread": 2, "cloth": 2}) == {} and short(None) == {}                            # an old bridge: DF's count
    assert short({"thread": 9, "cloth": 9, "soap": 9}, splints=3) == {"splints": (3, 5)}


@test("menu: what was not read is left out, never read as nothing there")
def _():
    s = raw()
    for k in ("locations", "homes", "military", "buildings", "waterworks"):
        s[k] = {"error": "lua"}
    s = digest.normalize(s)
    assert C.menu(s, Memory(), {}, CFG) == []
    for m in [*(set(F.MEASURES) - {"nature_halls", "landmarks"}), "shop:Loom", "nothing", None, 3]:
        assert F.value(s, m, Memory()) is None, m
    s = raw()
    for k in ("locations", "homes", "military"):
        del s[k]
    s = digest.normalize(s)
    for m in ("temples", "taverns", "libraries", "adults_roomless", "bolts", "body_armour", "hospital_short"):
        assert F.value(s, m, Memory()) is None, m


@test("nothing here breaks on junk, or changes the report")
def _():
    rnd = random.Random(4)
    junk = (None, True, -1, math.nan, "x", [], {}, [None, 3], {"list": "x"}, 10 ** 15)
    for name in ("b-y252-winter", "f-y254-autumn"):
        base = raw(name)
        for _ in range(60):
            s = copy.deepcopy(base)
            for _ in range(6):
                at = s
                while isinstance(at, dict) and at:
                    k = rnd.choice(sorted(at))
                    if not isinstance(at[k], dict) or not at[k] or rnd.random() < 0.4:
                        if at is not s or k not in ("date", "dwarves"):
                            at[k] = rnd.choice(junk)
                        break
                    at = at[k]
            m, s = Memory(), digest.normalize(s)
            before = json.dumps(s, sort_keys=True, default=str)
            rows = C.menu(s, m, rnd.choice(junk), CFG)
            json.dumps([rows, C.decrees(s, m, CFG, ("name_hall",)), C.slice_(s, m, {}, CFG),
                        F.flags(s, m, CFG, {"leases": [{"id": 1, "kind": "temple"}, None]}, 5)])
            for r in rows:
                P.push(s, m, {**r, "id": 1, "state": "open", "params": {}}, CFG, [], None)
            assert json.dumps(s, sort_keys=True, default=str) == before
    assert C.menu(None, None, None, None) == [] and P.push(None, None, None, None) == []


def clothed(s=None) -> dict:
    s = s or fort()
    s["needs"]["clothing"] = {"without": {"body": 0}, "tattered_wearers": 0}     # (that fort lacks clothes too)
    return s


@test("flags: a shortage counts after ten days of it, a dip does not; an unread section neither starts nor ends one")
def _():
    m, s, b = Memory(), clothed(), {"leases": []}
    now = abs_tick(s)
    s["stocks"]["drink"] = 5
    assert F.flags(s, m, CFG, b, now) == {}
    assert F.flags(s, m, CFG, b, now + 9 * D) == {}
    assert F.flags(s, m, CFG, b, now + 10 * D) == {"drink_low": True}
    blind = raw()
    blind["stocks"] = {"error": "x"}
    assert F.flags(clothed(digest.normalize(blind)), m, CFG, b, now + 11 * D) == {"drink_low": True}
    assert F.flags(clothed(), m, CFG, b, now + 12 * D) == {}
    assert F.flags(s, m, CFG, b, now + 13 * D) == {}                       # begins again
    assert F.flags(s, m, CFG, b, now - 40 * D) == {}                       # an older save: nothing stays stuck
    assert F.flags(s, m, CFG, b, now - 30 * D) == {"drink_low": True}


@test("flags: the owner's switch, a danger too long, hauling worse than at the opening, a level given up")
def _():
    s, m = clothed(), Memory()
    now = abs_tick(s)
    b, e = lease_of(s, "temple")
    assert F.flags(s, m, CFG, b, now) == {}
    s["settings"]["levels"]["temple"] = False
    assert F.flags(s, m, CFG, b, now) == {"owner_off": True}
    s["settings"]["levels"]["temple"] = True
    e.update(state="suspended", since=now)
    assert F.flags(s, m, CFG, b, now + 59 * D) == {} and F.flags(s, m, CFG, b, now + 60 * D) == {"danger_long": True}
    e.update(state="open", since=None)
    s["hauling"]["backlog"]["old"] = 10
    m = Memory()
    F.flags(s, m, CFG, b, now)
    s["hauling"]["backlog"]["old"] = 61
    assert F.flags(s, m, CFG, b, now + D) == {} and F.flags(s, m, CFG, b, now + 11 * D) == {"haul_worse": True}
    # the level begun, seen, then gone and no temple more
    s, m = clothed(), Memory()
    P.dispatched({"type": "start_project", "kind": "temple", "ruler": True}, {"ok": True, "project_id": 77}, m, now, b)
    e["last"] = e["start"]
    assert F.flags(s, m, CFG, b, now + D) == {}                             # not in the report yet
    s["projects"]["open"].append({"id": 77, "kind": "temple", "phase": "dig", "ruler": True})
    F.flags(s, m, CFG, b, now + 2 * D)
    s["projects"]["open"].pop()
    assert F.flags(s, m, CFG, b, now + 3 * D) == {} and F.flags(s, m, CFG, b, now + 13 * D) == {"site_lost": True}


@test("push: each kind's step on a real report is one the bridge knows, the council's own numbers in it")
def _():
    want = {"temple": ("temple", "size", {"size": "grand", "god": "any"}), "jail": ("jail", "cells", {"cells": 4}),
            "archery": ("archery", "lanes", {"lanes": 1}), "library": ("library", "bookcases", {"bookcases": 10}),
            "tavern": ("tavern", "tables", {"tables": 16}), "dining": ("dining", "tables", {"tables": 40}),
            "bedrooms": ("bedrooms", "rooms", {})}
    s = fort()
    for kind, (level, key, params) in want.items():
        _, e = lease_of(s, kind, params=params)
        got = P.push(s, Memory(), e, CFG, [])
        assert len(got) == 1 and got[0].rule == "ruler" and not got[0].is_order, (kind, got)
        a = got[0].action
        assert a["type"] == "start_project" and a["kind"] == level and a["ruler"] is True and "urgent" not in a
        if params:
            assert a[key] == params[key], a
        else:
            assert 4 <= a["rooms"] <= 24 and 2 <= a["room_size"] <= 4
    _, e = lease_of(fort("b-y252-summer"), "craft")
    a = P.push(fort("b-y252-summer"), Memory(), e, CFG, [])[0].action
    assert a["kind"] == "workshops" and a["shops"] == [e["measure"][5:]]
    god = next(iter(s["needs"]["deity_ids"]))
    _, e = lease_of(s, "temple", params={"god": god})
    if e["params"].get("god") == god:
        assert P.push(s, Memory(), e, CFG, [])[0].action["deity_hf"] == s["needs"]["deity_ids"][god]


@test("push: the new hall wears the fort's own style, as the ladder's levels do")
def _():
    s, m = fort(), Memory()
    planner.note_cycle(s, m)
    _, e = lease_of(s, "library", m)
    assert P.push(s, m, e, CFG, [])[0].action.get("style"), "no style"


@test("push: nothing when off, in danger, suspended, under way, just begun, or with the game slow")
def _():
    s, m = fort(), Memory()
    _, e = lease_of(s, "library")
    assert P.push(s, m, e, CFG, [])
    assert not P.push(s, m, e, dict(CFG, ruler_mode="off"), []) and not P.push(s, m, dict(e, state="suspended"), CFG, [])
    for change in ({"civ_alert": True}, {"fps_low": 12}, {"others_on_map": {"error": "x"}}):
        assert not P.push({**fort(), **change}, m, e, CFG, []), change
    for row in ({"id": 5, "kind": "library", "phase": "dig"}, {"id": 5, "kind": "jail", "phase": "dig", "ruler": True}):
        t = fort()
        t["projects"]["open"].append(row)
        assert not P.push(t, m, e, CFG, []), row
    b = {"leases": [e]}
    assert P.dispatched({"type": "start_project", "kind": "library", "ruler": True}, {"ok": True, "project_id": 9}, m,
                        abs_tick(s), b)
    assert e["did"] == 1 and not P.push(s, m, e, CFG, [])
    s["date"]["tick"] += 14 * D
    assert P.push(s, m, e, CFG, [])


@test("push: the fort's own waiting steps are copied for bolts, stores and a stance; never a gate, a squad or a level")
def _():
    s, CFG = fort(), dict(globals()["CFG"], ruler_stances_on=False)      # (0.110: a stance's own orders go first, test_110_ruler_stance)
    fort_steps = [Proposal("arms", {"type": "work_order", "recipe": "bone_bolts", "amount": 2}, "b", 4, True),
                  Proposal("arms", {"type": "work_order", "recipe": "metal_helm", "amount": 2}, "h", 4, True),
                  Proposal("gems", {"type": "start_project", "kind": "workshops", "shops": ["Jewelers"]}, "g", 6),
                  Proposal("gem_cutting", {"type": "work_order", "recipe": "cut_gems", "amount": 1}, "c", 6, True),
                  Proposal("gate", {"type": "link_lever", "id": 3}, "x", 1)]
    before = copy.deepcopy(fort_steps)
    row = {"id": 1, "kind": "bolts", "target": 250, "state": "open", "measure": "bolts"}
    got = P.push(s, Memory(), row, CFG, fort_steps)
    assert got[0].action["recipe"] == "bone_bolts" and got[0].copy_of == "arms" and got[0].action["ruler"] is True
    assert all(p.action.get("recipe") in P.BOLTS for p in got)
    craft = P.push(s, Memory(), None, CFG, fort_steps, "craft")
    assert [p.action["recipe"] for p in craft] == ["cut_gems"]
    assert P.push(s, Memory(), None, CFG, fort_steps, None) == [] and fort_steps == before
    assert all(set(x["rules"]) <= set(__import__("hold_classes").RULE_CLASS) for x in P.STANCE_BUNDLES.values())


@test("stances: the five of the contract; sliders only when switched on, no meals, drink or squad number in them")
def _():
    assert tuple(P.STANCE_BUNDLES) == T.STANCES
    s = fort()
    was = copy.deepcopy(s["settings"]["traits"])
    assert P.stance_traits(s, "arm", CFG) is None
    on = dict(CFG, ruler_stance_sliders=True)
    arm = P.stance_traits(s, {"name": "arm", "until": 5}, on)
    assert arm["militarism"] == min(200, was["militarism"] + 60) and s["settings"]["traits"] == was
    assert all(P.stance_traits(s, x, on) is None for x in ("build", "craft", "comfort", None, "x"))
    for b in P.STANCE_BUNDLES.values():
        assert set(b) == {"sliders", "rules"} and "welfare" not in b["sliders"]


@test("the build stance: a statue for the hall worth least, or three carved; two weeks apart; none beside the fort's own, "
      "under the statues' taboo, for another stance, with a lease, in danger, switched off or with the ruler off")
def _():
    import customs
    s, m, CFG = fort(), Memory(), dict(globals()["CFG"], ruler_stances_on=False)
    s["supplies"]["statues"] = 1
    halls = {e["zones"][0]: e["value"] or 0 for e in s["locations"]["list"]
             if e["type"] in ("TEMPLE", "INN_TAVERN", "LIBRARY", "GUILDHALL") and e["zones"]}
    before = copy.deepcopy(s)
    got = P.push(s, m, None, CFG, [], {"name": "build", "until": 9})
    assert [p.action for p in got] == [{"type": "place_in_zone", "zone_id": min(halls, key=halls.get), "what": "statue",
                                        "ruler": True}] and s == before
    ok, _held = planner.select(got, s, m, CFG)
    assert [p.rule for p in ok] == ["ruler"], _held                    # the slot takes it
    placed = 0
    for _day in range(84):
        for p in P.push(s, m, None, CFG, [], "build"):
            placed += P.dispatched(p.action, {"ok": True}, m, abs_tick(s), {"leases": []})
        s["date"]["tick"] += D
    assert placed == 6, placed                                         # a season's
    s, m = fort(), Memory()
    s["supplies"]["statues"] = 0
    carve = P.push(s, m, None, CFG, [], "build")
    assert [(p.action["recipe"], p.action["amount"]) for p in carve] == [("stone_statue", 3)]
    assert P.dispatched(carve[0].action, {"ok": True}, m, abs_tick(s), {}) and not P.push(s, m, None, CFG, [], "build")
    s["supplies"]["statues"] = 3
    assert P.push(s, m, None, CFG, [], "build")[0].action["type"] == "place_in_zone"
    m, own = Memory(), Proposal("noble_value", {"type": "place_in_zone", "zone_id": 3, "what": "statue"}, "x", 5)
    assert [p.copy_of for p in P.push(s, m, None, CFG, [own], "build")] == ["noble_value"]
    kept = customs.TABOO
    try:
        customs.TABOO = customs.TABOO_STATUES
        assert P.push(s, m, None, CFG, [], "build") == []
    finally:
        customs.TABOO = kept
    for x in ("arm", "craft", "comfort", "grow", None):
        assert P.push(s, m, None, CFG, [], x) == []
    assert P.push(s, m, None, dict(CFG, ruler_dress_on=False), [], "build") == []
    assert P.push(s, m, None, dict(CFG, ruler_mode="off"), [], "build") == []
    assert P.push(s, m, {"kind": "bolts", "state": "suspended"}, CFG, [], "build") == []
    s["threats"] = {"error": "x"}
    assert P.push(s, m, None, CFG, [], "build") == []


@test("decrees: a room for an office holder and a slab for the dead now; names only when the bridge has the action")
def _():
    s, m, CFG = fort(), Memory(), dict(globals()["CFG"], ruler_honest_on=False)      # (0.110: on, no dining room: test_110_ruler_honest)
    kinds = {r["kind"] for r in C.decrees(s, m, CFG)}
    assert kinds and kinds <= {"room", "slab"}, kinds
    rows = C.decrees(s, m, CFG, ("name_hall", "name_squad"))
    assert {"name_hall", "name_squad"} <= {r["kind"] for r in rows}
    for r in rows:
        assert set(r) == {"id", "kind", "title", "params"} and len(r["title"]) <= 80 and r["params"]
        param = "The Long Watch" if r["params"] == "name" else r["params"][0]
        text = json.dumps({"agenda": [], "decrees": [{"id": r["id"], "param": param}]})
        answer, problems = T.check_council(text, [], rows, L.book({}), abs_tick(s), CFG)
        assert answer["decrees"], (r, problems)
        p = P.decree_step(answer["decrees"][0], s, CFG)
        assert p.rule == "ruler" and p.action["type"] in ("give_room", "name_hall", "name_squad"), p
        assert P.dispatched(p.action, {"ok": True}, m, abs_tick(s), {})
    left = {r["id"] for r in C.decrees(s, m, CFG, ("name_hall", "name_squad")) if r["kind"] != "room"}
    assert not left & {r["id"] for r in rows if r["kind"] != "room"}        # each thing named once
    assert P.decree_step({"id": "room:x", "param": "tomb"}, s, CFG) is None
    assert P.decree_step({"id": "room:5", "param": "tomb"}, s, dict(CFG, ruler_mode="off")) is None


@test("decrees: slabs are offered when one lies ready or a dead citizen lacks one; the last tombs stay the dead's")
def _():
    s = fort()
    s["supplies"]["memorial_slabs"], s["dead"]["memorials_wanted"] = 2, 1
    assert next(r for r in C.decrees(s, Memory(), CFG) if r["kind"] == "slab")["params"] == [1, 2]
    s["supplies"]["memorial_slabs"] = 0
    r = next(r for r in C.decrees(s, Memory(), CFG) if r["kind"] == "slab")
    assert P.decree_step({"id": r["id"], "param": 1}, s, CFG).action["type"] == "engrave_memorials"
    s["dead"]["memorial_orders"] = 1
    assert not [r for r in C.decrees(s, Memory(), CFG) if r["kind"] == "slab"]
    s["noble_rooms"]["free"] = {"tomb": 2, "bedroom": 0, "dining": 0}
    assert not [r for r in C.decrees(s, Memory(), CFG) if r["kind"] == "room"]


@test("push: the hall under way gets just the pieces it still waits for, once, from what there is")
def _():
    s, m = fort(), Memory()
    b, e = lease_of(s, "library")
    now = abs_tick(s)
    P.dispatched({"type": "start_project", "kind": "library", "ruler": True}, {"ok": True, "project_id": 77}, m, now, b)
    p = {"id": 77, "kind": "library", "ruler": True, "phase": "furnish",
         "furnish": {"done": 12, "placed": 15, "waiting": {"Bookcase": 2, "Chair": 1, "Trap": 3}}}
    s["projects"]["open"] = [p]
    s["orders"], s["stocks"]["boulders"], s["stocks"]["wood"] = [], 300, 60
    s["buildings"]["workshops"].update(Masons=1, Carpenters=1)
    s["stone_use"] = {"usable": 300}
    steps = lambda: [(x.action["recipe"], x.action["amount"]) for x in P.push(s, m, e, CFG)]  # noqa: E731
    assert steps() == [("stone_chair", 1), ("stone_bookcase", 2)], steps()
    assert all(x.rule == "ruler" and x.action["ruler"] is True for x in P.push(s, m, e, CFG))
    s["orders"] = [{"id": 1, "recipe": "stone_bookcase", "amount_left": 1, "amount_total": 1}]
    assert steps() == [("stone_chair", 1), ("stone_bookcase", 1)], "what is on order is not ordered again"
    s["orders"] = []
    s["stone_use"] = {"usable": 0}
    assert steps() == [("wooden_chair", 1), ("wooden_bookcase", 2)]
    s["stocks"]["wood"] = 5
    assert steps() == []
    s["stocks"]["wood"], s["stone_use"] = 60, {"usable": 300}
    F.flags(s, m, CFG, b, now)
    text = F.lease_work(s, m, e, now + 70 * D)
    assert "2 bookcase (none on order)" in text["work"] and text["still_days"] == 70 and text["nearly"] is True, text
    p["furnish"].update(done=3)
    F.flags(s, m, CFG, b, now + 70 * D)
    assert F.lease_work(s, m, e, now + 80 * D)["nearly"] is False
    p.update(phase="dig")
    assert steps() == []
    p.update(phase="furnish", id=78)
    assert steps() == [], "another's building is not the lease's"


@test("decrees: no tomb for the living, but for the noble whose office demands one")
def _():
    s = fort()
    s["noble_rooms"] = {"free": {"tomb": 9, "bedroom": 0, "dining": 0}, "nobles": []}
    rooms = lambda: [r for r in C.decrees(s, Memory(), CFG) if r["kind"] == "room"]  # noqa: E731
    assert rooms() == []
    who = s["nobles"][0]["unit_id"]
    s["noble_rooms"]["nobles"] = [{"unit_id": who, "needs": ["tomb"]}]
    assert [(r["id"], r["params"]) for r in rooms()] == [(f"room:{who}", ["tomb"])]


@test("dispatched: only a step of the ruler's that the game took counts")
def _():
    s, m = fort(), Memory()
    b, e = lease_of(s, "library")
    now = abs_tick(s)
    start = {"type": "start_project", "kind": "library", "ruler": True}
    assert not P.dispatched(dict(start, ruler=None), {"ok": True}, m, now, b)
    assert not P.dispatched(start, {"ok": False}, m, now, b) and not P.dispatched(start, {"ok": None}, m, now, b)
    assert not P.dispatched(dict(start, dry_run=True), {"ok": True}, m, now, b) and e["did"] == 0
    assert P.dispatched(start, {"ok": True, "project_id": 4}, m, now, b) and e["did"] == 1
    assert len(json.dumps(m.ext["ruler_slot"])) < 400


@test("the config: off by default, every key starts with ruler_ and none is taken")
def _():
    assert C.RULER_CONFIG["ruler_mode"] == "off"
    assert all(k.startswith("ruler_") for k in C.RULER_CONFIG)


if __name__ == "__main__":
    finish()
