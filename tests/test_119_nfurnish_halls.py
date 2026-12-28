"""(0.119) Halls furnished sooner, asked for sooner, and a War-hold's show halls finished: the night of 28 Dec.

Monastery (scn-20261228005907-bb17): dining halls stood 55 to 105 days without tables and chairs, 68 of 99 upset at it on day 873.
War-hold (scn-20261228005700-7bb2): 10 to 13 workers for two years, the finishing crew's line at 15: ten halls rested untouched.

    python tests/test_119_nfurnish_halls.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
from planner import Memory, PLANNER_CONFIG as CFG  # noqa: E402
from features import f_orders as O, f_showhalls as F  # noqa: E402
from planner_building_rooms import dining_shortfall  # noqa: E402
from test_110_halls_show import ctx, hall, mem, rules, state  # noqa: E402
from test_118q_halls_small import TRAITS  # noqa: E402

DAY = 1200


def order(i, recipe, left, **jobs):
    return {"id": i, "by_ai": True, "recipe": recipe, "amount_left": left, "active": True, "validated": True, "jobs": jobs}


# --- 1: the pieces ordered with the digging ---------------------------------------------------------

def dug(kind="dining", tiles=1, orders=(), waiting=None, **furniture):
    """Day 563 of the Monastery: hall 44 (8 tables, 8 chairs) just begun, 3 masons' shops with full lists."""
    rows = [{"id": 44, "kind": kind, "phase": "dig", "dig": {"dug": tiles, "total": 150}, "furniture": furniture or {"Table": 8, "Chair": 8}}]
    if waiting:
        rows.append({"id": 43, "kind": "suites", "phase": "furnish", "furnish": {"waiting": waiting}})
    return {"date": {"year": 251, "tick": 200 * DAY}, "dwarves": {"total": 49}, "projects": {"open": rows}, "orders": list(orders),
            "supplies": {"tables": 0, "chairs": 0, "doors": 0, "wood_reach": 0}, "stocks": {"wood": 0, "boulders": 400},
            "stone_use": {"usable": 400}, "buildings": {"workshops": {"Masons": 3, "Carpenters": 1}}, "_errors": {}}


FULL = [order(1, "stone_blocks", 20), order(2, "stone_statue", 8), order(3, "stone_door", 4)]      # 32 jobs, 10 a bench


def early(s, m=None):
    from planner_build_time import pieces
    ps: list = []
    pieces(s, m or Memory(), CFG, ps)
    return {p.action["recipe"]: (p.action["amount"], p.priority) for p in ps}


@test("a dining hall's tables and chairs are ordered at its first tile, beside full benches")
def _():
    assert early(dug(orders=FULL)) == {"stone_table": (8, 3), "stone_chair": (8, 3)}
    assert early(dug(orders=FULL, tiles=0)) == {}, "no miner has come yet"


@test("other levels wait for a bench nearly free and a quarter dug, as before; so do a hall's lesser pieces")
def _():
    assert early(dug("barracks", 100, FULL, Armorstand=4)) == {}
    assert early(dug("tavern", 1, Table=4)) == {}
    assert early(dug(tiles=1, Table=8, Box=2)) == {"stone_table": (8, 3)}


@test("once a level: what was made ahead for it is not asked for again")
def _():
    from planner_build_time import record_early
    m, s = Memory(), dug(orders=FULL)
    m.ext["buildtime"] = {}
    for k in ("Table", "Chair"):
        record_early({"early": {"kind": k, "made": {"44": 8}}}, {"ok": True}, m)
    assert early(s, m) == {}


def hurried(rows, waiting, kind="dining", days=3):
    s = {"date": {"year": 251, "tick": 200 * DAY}, "dwarves": {"total": 49}, "orders": rows, "_errors": {}, "civ_alert": False, "settings": {}, "others_on_map": {},
         "stone_use": {"usable": 400}, "stocks": {"boulders": 400},
         "projects": {"open": [{"id": 44, "kind": kind, "phase": "furnish", "furnish": {"waiting": waiting}}]}}
    m = Memory()
    from planner_core import abs_tick
    for o in rows:
        m.order_watch[str(o["id"])] = {"left": o["amount_left"], "since": abs_tick(s) - days * DAY}
    ps: list = []
    O.first_rule(s, ctx(m), ps, [])
    return [i for p in ps if p.rule == O.RULE for i in p.action["orders"]]


@test("the hall's chair job goes first after two days, not five; one such order at a time; none for a level that lacks none")
def _():
    rows = [order(1, "stone_large_pot", 12, n=1, at_id=7), order(2, "stone_chair", 12, n=1, at_id=8), order(3, "stone_table", 8, n=1, at_id=9)]
    assert hurried(rows, {"Chair": 8, "Table": 8}) == [2]
    assert hurried(rows, {"Chair": 8, "Table": 8}, days=1) == []
    assert hurried(rows, {"Chair": 8}, kind="tavern") == [] and hurried(rows, {"Statue": 2}) == []
    assert hurried(rows, {"Table": 8}, days=6)[0] == 3, "before the pots, which have waited as long"
    rows[1]["jobs"]["first"] = 1
    assert hurried(rows, {"Chair": 8, "Table": 8}) == []


# --- 2: tables for those who come next ----------------------------------------------------------------

def eats(day, total, hall_, upset=0, cap=100, open_=(), rooms=0):
    return {"date": {"year": 250 + day // 336, "tick": day % 336 * DAY}, "dwarves": {"total": total}, "society": {"pop_cap": cap},
            "buildings": {"zones": {"DiningHall": 2}, "dining": {"hall": hall_, "coming": 0}}, "_errors": {},
            "projects": {"open": list(open_)}, "homes": {"rooms_wanted": rooms},
            "needs": {"stress_causes": {"days": 28, "causes": [{"thought": "LackTables", "citizens": upset}]}}}


def asked(past, *a, room=True, **kw):
    from planner_tables_ahead import note, tables_ahead
    m = Memory()
    for day, total in past:
        note(eats(day, total, 0), m, CFG)
    s = eats(*a, **kw)
    note(s, m, CFG)
    return tables_ahead(s, m, CFG, dining_shortfall, room)


GROWS = [(560, 49), (592, 49), (622, 50), (653, 58)]          # the Monastery's timeline.csv


@test("the Monastery, day 663: 68 dwarves, 19 more than 100 days ago: 20 tables, not the 16 that were too few when they stood")
def _():
    dn = asked(GROWS, 663, 68, 35, upset=28)
    assert dining_shortfall(eats(663, 68, 35, 28), CFG)["tables"] == 16
    assert dn["tables"] == 20 and dn["wave"] == 19 and not dn.get("ahead"), dn


@test("the Monastery, day 345: 30 dwarves, 18 tables: none is short, the next hall is asked for in an ordinary slot")
def _():
    past = [(233, 21), (255, 22), (284, 22), (315, 30)]
    s = (345, 30, 18)
    assert dining_shortfall(eats(*s), CFG) is None and asked(past, *s) is None, "30 and 9 more want 20: two short is no reason"
    dn = asked([(233, 19)] + past[1:], 345, 30, 17)
    assert dn["ahead"] and dn["tables"] == 8 and dn["wave"] == 11 and dn["citizens"] == 30, dn
    assert asked([(233, 19)] + past[1:], 345, 30, 17, room=False) is None


@test("at the cap, in a fort that stands still, with levels that wait for 40 pieces, or with no past read: as before")
def _():
    assert asked([(800, 90), (850, 99)], 890, 100, 50) is None
    assert asked([(253, 16), (284, 20)], 345, 20, 10) is None, "the War-hold's 20 dwarves: four came"
    late = {"id": 3, "kind": "bedrooms", "phase": "furnish", "furnish": {"waiting": {"Cabinet": 40}}}
    assert asked([(233, 19)], 345, 30, 17, open_=[late]) is None
    assert asked([], 345, 30, 17) is None and asked([(233, 19)], 345, 30, 17, cap=None) is None


@test("beds first: no hall ahead of need while a household has no room, none in a first year's fort of 16 that was 7")
def _():
    past = [(233, 19)]
    assert asked(past, 345, 30, 17) and asked(past, 345, 30, 17, rooms=2) is None and asked(past, 345, 30, 17, rooms=None) is None
    first = [(141, 7), (197, 16)]
    assert asked(first, 253, 16, 10) is None and dining_shortfall(eats(253, 16, 10), CFG) is None


@test("once the hall stands the next is asked for only when three more tables are short again")
def _():
    past = [(233, 19)]
    assert asked(past, 345, 30, 17) and asked(past, 345, 30, 17 + 8) is None
    assert asked([(253, 19)], 360, 36, 25) is None


# --- 3: the War-hold's halls ----------------------------------------------------------------------------

def warhold(day, workers, crew=0, smooth=0):
    s = state(day, [hall(73, "tavern", 96, tiles=100, to_engrave=100, rough=0, smooth=smooth, waiting=100 - smooth),
                    hall(72, "temple", 274, tiles=100, to_engrave=100), hall(170, "dining", 323, tiles=115, to_engrave=115)], dwarves={"total": 20}, labor={"adults": workers},
              stocks={"drink": 334, "prepared_meals": 146}, homes={"adults": 20, "adults_roomless": 0},
              settings={"traits": TRAITS["War-hold"]})
    s["show_halls"]["crew"] = [{"id": i} for i in range(crew)]
    return s


def crew(m, s):
    F.note(s, m, CFG)
    return (rules(s, m).get("showhalls_crew") or {}).get("want")


@test("the War-hold's 12 workers: the third hall gets its one dwarf after two rested untouched, not in the second spring after")
def _():
    m, first = mem(), None
    for day in range(300, 700):
        if crew(m, warhold(day, 12)):
            first = day
            break
    assert first is not None and first <= 300 + 2 * 28 + 8, first
    assert m.ext["showhalls"]["untouched"] == 2
    assert crew(m, warhold(first + 1, 10, crew=1, smooth=5)) == 1, "he stays at one worker fewer"


@test("the line never goes under 11 workers, and a hall that rests with its crew there does not lower it")
def _():
    s = warhold(300, 10)
    assert [F.small_line(s, n) for n in (0, 1, 2, 9)] == [15, 13, 11, 11]
    assert F.small_line({"settings": {"traits": TRAITS["Monastery"]}}, 3) == 11
    m = mem()
    for day in range(300, 700, 2):
        assert crew(m, warhold(day, 10)) is None
    m = mem()
    for day in range(300, 330):
        F.note(warhold(day, 16, crew=1), m, CFG)
    assert not m.ext["showhalls"].get("untouched")


if __name__ == "__main__":
    finish()
