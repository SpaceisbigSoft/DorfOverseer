"""(0.116c barracks) The played War-hold (the seventh game, run 062648): two soldiers armed on day 105, trained from day 196 on, a
barracks asked for on day 327.

    python tests/test_116c_barracks_drill.py
"""
from __future__ import annotations

import copy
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
import type_years as TY  # noqa: E402
from planner import Memory, plan  # noqa: E402
from planner_core import PLANNER_CONFIG as C, abs_tick  # noqa: E402
from replay_states import read_state  # noqa: E402

SID = 182


def fort(name="War-hold", people=13, men=2, routine="Ready", room=True, **traits):
    s = read_state(TY.FOUND)
    s["settings"]["traits"] = dict(design_rules.PRESET_SLIDERS[name], **traits)
    s["projects"].update(open=[], max_open=3)
    s["dwarves"].update(total=people, adults=people, idle_adults=0, idle_free=0, in_squads=men, needs_medical_care=0)
    s["stocks"].update(drink=11 * people, prepared_meals=3 * people, plants=4 * people)
    s["dead"].update(free_tombs=0, unburied=0, ghosts=0, why={})
    s["buildings"]["other"]["Bed"] = 7
    s["buildings"]["zones"].update(DiningHall=1, Barracks=0, Bedroom=7)
    m = s["military"]
    m.update(soldiers=men, soldiers_all=men, routines=["Off duty", "Staggered training", "Constant training", "Ready"],
             barracks=[{"id": 149, "drill": True, "squads": [SID]}] if room else [],
             squads=[{"id": SID, "members": men, "size": 10, "leader": True, "name": "The Burning Ironhands", "orders": 0, "ai_orders": 0,
                      "routine": routine, "uniform": True, "power": {"armed": men, "in_hand": men, "weapons": {"copper": men}}}])
    mem = Memory()
    mem.squads_made = [SID]
    g = mem.ext.setdefault("gear", {})
    g["small"], g["rested_at"] = [SID], {str(SID): abs_tick(s) - 1200}
    if routine != "Ready":
        mem.squads_trained, g["rested_at"] = [SID], {}
    return s, mem


def orders(s, mem, *kinds):
    return [p.action for p in plan(copy.deepcopy(s), mem)[0] if p.action.get("type") in kinds]


def drills(s, mem):
    return [a["routine"] for a in orders(s, mem, "squad_routine")]


@test("a War-hold of 13 has its two armed soldiers train; before, they stood on Ready until the fort had 15")
def _():
    assert drills(*fort()) == ["Constant training"], drills(*fort())
    try:
        C["war_drill_on"] = False
        assert drills(*fort()) == []
    finally:
        C["war_drill_on"] = True


@test("the room comes first: a training ground in the hall is asked for, and nobody leaves his work before it is there")
def _():
    s, m = fort(room=False)
    assert orders(s, m, "gear_drill_zone") == [{"type": "gear_drill_zone", "squad_id": SID}] and drills(s, m) == []


@test("a fort of ten keeps eight at work; of nine, a hungry or a thirsty one, one with its hurt waiting, or another type trains nobody")
def _():
    assert drills(*fort(people=10)) == ["Constant training"]
    for s, m in (fort(people=9), fort(people=11, men=4), fort("Garden fort"), fort(militarism=90)):
        assert drills(s, m) == [], s["dwarves"]
    for k, v in (("drink", 30), ("plants", 0)):
        s, m = fort()
        s["stocks"].update({k: v}, **({"prepared_meals": 13} if k == "plants" else {}))
        for x in ("plant_growths", "meat", "fish", "cheese", "eggs"):
            s["stocks"][x] = 0
        assert drills(s, m) == [], k
    s, m = fort()
    s["health"]["waiting"] = 1
    assert drills(s, m) == []


@test("two lines: it goes on through a thin month, ends in want, and then rests its month")
def _():
    s, m = fort(routine="Constant training")
    s["stocks"].update(drink=30)
    assert drills(s, m) == []
    s["stocks"].update(drink=15)
    assert drills(s, m) == ["Ready"]
    s, m = fort()
    m.squads_trained = [SID]
    assert drills(s, m) == []                                # (one day on Ready)
    m.ext["gear"]["rested_at"][str(SID)] -= 40 * 1200
    assert drills(s, m) == ["Constant training"]
    s, m = fort("Garden fort", routine="Constant training")
    assert drills(s, m) == ["Ready"]


@test("the barracks comes with beds for the rest under way, and in a fort of 20; not without soldiers, nor with no bed coming")
def _():
    beds = {"id": 12, "kind": "bedrooms", "phase": "dig", "summary": {"beds": 12}}

    def level(s, open_):
        got = F.level(s, s["settings"]["traits"], C, Memory(), {}, open_)
        return got and got[0]
    want = {"type": "start_project", "kind": "barracks", "beds": 4}
    s, _m = fort()
    assert level(s, [beds]) == want and level(s, []) is None and level(s, [dict(beds, phase="furnish")]) is None
    big, _m = fort(people=20, men=7)
    big["buildings"]["other"]["Bed"] = 13
    assert level(big, [beds]) == want
    big["buildings"]["zones"]["Barracks"] = 1
    assert level(big, [beds]) is None
    none, _m = fort(men=0)
    none["military"]["squads"] = []
    assert level(none, [beds]) is None


if __name__ == "__main__":
    raise SystemExit(finish())
