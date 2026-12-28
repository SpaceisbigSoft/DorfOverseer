"""(0.119 yearfour) A fort at its cap of 100 goes on with the rooms of its own type (brain/planner_ownworks.py), and search tunnels
are rare while ore, gems and stone are in store (planner_prospect.stores_full).

    python tests/test_119_nyearfour_ownworks.py

The numbers are those of the three forts of 28 Dec 2026, at the first day of spring 253 and later: the Monastery (scn-20261228005907-bb17,
80 times `explore` that year), the Garden fort (005804-46ae: 32 boulders for the masons in summer, none in winter) and the War-hold
(005700-7bb2: 102 pieces of furniture waiting in autumn)."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import planner  # noqa: E402,F401
import features  # noqa: E402

features.load()
import planner_ownworks as OW  # noqa: E402
import planner_prospect as PP  # noqa: E402
from design_rules import PRESET_SLIDERS  # noqa: E402
from digest import normalize  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG as C, Proposal  # noqa: E402

DAY = 1200
GODS = {"Stodir the Stern Jewel": (8, 535), "útost": (8, 538), "Deg": (8, 534), "Rîsen": (7, 539), "Furgig": (7, 533), "Atêsh": (5, 541)}


def fort(name: str, **kw) -> dict:
    """A fort at its cap on 1 Granite 253: fed, calm, nothing open, 12 miners with nothing to dig."""
    k = {"cit": 100, "usable": 260, "ore": 356, "gems": 29, "dig": 0, "miners": 12, "free_tombs": 4, "open": [], "soldiers": 9, "barracks": 0,
         "tables": 75, "unhappy": 9, "temples": (None, 534, None, 537, 533), **kw}
    return normalize({
        "date": {"year": 253, "tick": 337, "month": "Granite", "day": 1, "season": "spring"}, "fort": {"name": "Usnuspbuzong"},
        "settings": {"traits": dict(PRESET_SLIDERS[name]), "preset": name}, "civ_alert": False,
        "dwarves": {"total": k["cit"], "adults": 98, "idle_free": 5, "stress": {"unhappy": k["unhappy"]}},
        "stocks": {"drink": 1446, "prepared_meals": 1000, "food": 1900, "rough_gems": k["gems"], "boulders": 903}, "stone_use": {"usable": k["usable"]},
        "industry": {"ore_stock": k["ore"], "ore_stock_by": {}, "ores": {}}, "labor": {"miners": k["miners"], "dig": k["dig"]},
        "buildings": {"zones": {"DiningHall": 10, "Bedroom": 115, "Barracks": k["barracks"], "Tomb": 5}, "other": {"Bed": 128}, "stockpiles": 30,
                      "workshops": {w: 2 for w in ("Still", "Kitchen", "Carpenters", "Masons", "Craftsdwarfs", "Butchers")}, "furnaces": {},
                      "dining": {"hall": k["tables"], "coming": 0}},
        "locations": {"count": {"TEMPLE": len(k["temples"]), "HOSPITAL": 1, "INN_TAVERN": 4, "LIBRARY": 1},
                      "list": [{"type": "TEMPLE", **({"deity_hf": h} if h else {})} for h in k["temples"]]},
        "needs": {"deities": {}, "worship": {g: n for g, (n, _) in GODS.items()}, "deity_ids": {g: h for g, (_, h) in GODS.items()}},
        "homes": {"free_bedrooms": 19, "rooms_wanted": 0, "upgrades_plain": 0, "upgrades_placed": 0},
        "dead": {"free_tombs": k["free_tombs"], "unburied": 0, "ghosts": 0}, "military": {"soldiers": k["soldiers"], "squads": []},
        "others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 0}, "society": {"pop_cap": 100},
        "projects": {"open": k["open"], "max_open": 2, "decorating": []}, "orders": []})


def later(s: dict, days: int) -> dict:
    s["date"]["tick"] += days * DAY
    return s


def ask(s: dict, m, others=()):
    """(what it asks for, its action, the notes)."""
    props, notes = list(others), []
    OW.rule(s, SimpleNamespace(memory=m, cfg=C, traits=s["settings"]["traits"], citizens=s["dwarves"]["total"]), props, notes)
    mine = [p for p in props if p.rule == "ownworks"]
    return (mine[0].action["own"], mine[0].action, notes) if mine else (None, None, notes)


def begin(a: dict, m, s: dict, n: int) -> None:
    OW.record(a, {"ok": True, "project_id": n}, m, s["date"]["year"] * 336 * DAY + s["date"]["tick"])


@test("the Monastery at its cap: a crypt, a temple for the god most follow, larger cells, then the next god's: one at a time")
def _():
    m, s, got = Memory(), fort("Monastery"), []
    for n in range(4):
        what, a, _ = ask(s, m)
        got.append((what, a["kind"], a.get("deity_hf")))
        assert a["style"], a
        begin(a, m, s, 90 + n)
        assert ask(later(s, 10), m)[0] is None, "the next came ten days after"
        later(s, C["ownworks_days"])
        s["projects"]["open"] = [{"id": 90 + n, "kind": a["kind"], "phase": "furnish", "furnish": {"waiting": {"Coffin": 1}}}]
        assert ask(s, m)[0] is None, "a second beside the first"
        s["projects"]["open"] = []
        if what == "crypt":
            assert a["coffins"] == 8, a
            s["dead"]["free_tombs"] += a["coffins"]
        elif what == "god":
            s["locations"]["list"].append({"type": "TEMPLE", "deity_hf": a["deity_hf"]})
        else:
            assert (a["rooms"], a["room_size"]) == (6, 3), a
            s["homes"]["upgrades_plain"] = 6
    assert [g[0] for g in got] == ["crypt", "god", "cells", "god"], got
    assert {got[1][2], got[3][2]} == {535, 538}, got           # (Stodir and útost, eight each; Deg has his)
    # (cross-check rooms) Rîsen, seven, is next, but four of its Piety's and these two are the six temples that stay open
    assert ask(s, m)[0] is None, "a temple more would be shut the day it stands"
    m.ext["ownworks"]["n"]["god"] = 1
    assert ask(s, m)[1]["deity_hf"] == 539, "Rîsen, seven; the cells once only, the crypt has graves enough"


@test("the three types ask for different rooms; a type nobody played that long for none")
def _():
    first = {n: ask(fort(n, soldiers=51, barracks=4), Memory())[0] for n in ("Monastery", "Garden fort", "War-hold", "Hermit hold", "Deep mine")}
    assert first == {"Monastery": "crypt", "Garden fort": "garden", "War-hold": "barracks", "Hermit hold": None, "Deep mine": None}, first
    m, s = Memory(), fort("Garden fort", tables=50)
    m.ext["ownworks"] = {"n": {"garden": 1}}
    what, a, _ = ask(s, m)
    assert what == "hall" and a["tables"] == 10, a
    assert ask(fort("War-hold", soldiers=51, barracks=5), Memory())[0] == "crypt"
    assert ask(fort("War-hold", soldiers=51, barracks=5, free_tombs=6), Memory())[0] is None, "a second crypt for a few graves"


@test("it waits: pieces to come, no stone (both said), digging, a level needed, no slot, the alarm, no room for all, a growing fort")
def _():
    autumn = [{"id": 1, "kind": "tavern", "phase": "furnish", "furnish": {"waiting": {"Box": 2, "Chair": 20, "Table": 19}}}]
    what, _, notes = ask(fort("War-hold", open=autumn, soldiers=51, barracks=4), Memory())
    assert what is None and "41 pieces" in " ".join(notes), notes
    what, _, notes = ask(fort("Garden fort", usable=32), Memory())
    assert what is None and "only 32 boulders" in " ".join(notes), notes
    assert ask(fort("Monastery", dig=40), Memory())[0] is None
    need = Proposal("build", {"type": "start_project", "kind": "storage", "piles": ["wood"]}, "", 6)
    assert ask(fort("Monastery"), Memory(), [need])[0] is None
    assert ask(fort("Monastery", open=[{"id": 1, "kind": "well"}, {"id": 2, "kind": "farms"}]), Memory())[0] is None
    s = fort("Monastery")
    s["civ_alert"] = True
    assert ask(s, Memory())[0] is None
    s = fort("Monastery")
    s["homes"]["rooms_wanted"] = 2
    assert ask(s, Memory())[0] is None
    assert ask(fort("War-hold", cit=68, soldiers=51, barracks=4), Memory())[0] is None


@test("a kind the Rules tab forbids is passed over; three of a kind are the most; a refused start books nothing")
def _():
    s = fort("Monastery")
    s["settings"]["levels"] = {"tombs": False}
    m = Memory()
    assert ask(s, m)[0] == "god", planner.player_rules(s)["levels"]
    m.ext["ownworks"] = {"n": {"crypt": 3, "god": 3, "cells": 3}}
    assert ask(fort("Monastery"), m)[0] is None
    m = Memory()
    OW.record({"type": "start_project", "kind": "tombs", "own": "crypt"}, {"ok": False, "error": "no safe level"}, m, 5)
    assert not m.ext.get("ownworks"), m.ext


def explored(s: dict, days: int = 336) -> int:
    m, n = Memory(), 0
    for _ in range(days):
        props = []
        PP._explore_rule(s, m, C, props, [])
        if props:
            n += 1
            m.last_fired["explore"] = s["date"]["year"] * 336 * DAY + s["date"]["tick"]
        later(s, 1)
    return n


@test("search tunnels: every fortnight with 356 ore, 29 gems and 260 boulders in store; as before when one is short, or in a mine")
def _():
    assert explored(fort("Monastery")) <= 24, "the Monastery dug on"
    assert explored(fort("Monastery", usable=99)) > 100
    assert explored(fort("Monastery", gems=3)) > 100
    s = fort("Monastery")
    s["stone_use"] = {}
    assert explored(s) > 100                      # (stone not told: no guess)
    assert explored(fort("Deep mine", gems=99, ore=400)) > 100


if __name__ == "__main__":
    finish()
