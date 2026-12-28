"""(0.118 q1, 6.3) A hall in a fort of 11 to 19 workers gets one dwarf (brain/features/f_showhalls.py crew_wanted).

The day games of 27 Dec, two years each: under 20 workers there was no finishing crew at all. The Merchant city (163825) had its
tavern in hand on day 302 with 71 tiles marked, jobs 71, taken 0, and let it rest on day 330 with none done; four turns more went the same way.

    python tests/test_118q_halls_small.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402
from features import f_showhalls as F  # noqa: E402
from test_110_halls_show import hall, mem, rules, state, world  # noqa: E402

TRAITS = {      # as the six forts' states have them
    "Monastery": {"industriousness": -20, "militarism": -60, "outsiders": 60, "piety": 150, "welfare": 80},
    "Merchant city": {"militarism": 25, "outsiders": 100, "trade": 120},
    "Garden fort": {"agriculture": 120, "militarism": -30, "piety": 20, "welfare": 40},
    "Hermit hold": {"outsiders": -150},
    "Deep mine": {"agriculture": -20, "industriousness": 60, "militarism": 45},
    "War-hold": {"militarism": 124, "outsiders": -80, "piety": -30, "welfare": -40},
}


def fort(day, adults=12, drink=17.8, meals=4.4, bare=4, kind="Merchant city", crew=0, total=21, **kw):
    """The Merchant city's report of day 336 (251-spring), its tavern all marked."""
    s = state(day, [hall(94, "tavern", 327, tiles=71, to_engrave=71, rough=0, waiting=71)], dwarves={"total": total},
              labor={"adults": adults}, stocks={"drink": round(drink * total), "prepared_meals": round(meals * total)},
              homes={"adults": total, "adults_roomless": bare}, settings={"traits": TRAITS[kind]}, **kw)
    s["show_halls"]["crew"] = [{"id": i} for i in range(crew)]
    return s


def begun(**kw):
    m = mem()
    F.note(fort(100, **kw), m, PLANNER_CONFIG)
    assert m.ext["showhalls"]["zone"] == 94
    return m


def want(m, s, **kw):
    F.note(s, m, PLANNER_CONFIG)
    return (rules(s, m, **kw).get("showhalls_crew") or {}).get("want")


@test("the Merchant city's tavern, 12 workers: nobody in the first week, then one dwarf, first at the hall; off: nobody")
def _():
    m = begun()
    assert want(m, fort(106)) is None, "others may come to it by themselves, as in the War-hold"
    s = fort(107)
    assert want(m, s) == 1
    assert rules(s, m)["showhalls_crew"]["first"] is True
    assert want(m, s, showhalls_small_on=False) is None


@test("he stays while the hall moves on, and down to a line below the one that called him")
def _():
    m = begun()
    s = fort(107, crew=1)
    s["show_halls"]["halls"][0].update(smooth=20, waiting=51)
    assert want(m, s) == 1, "it moved today: he is not sent home for it"
    assert want(m, fort(108, adults=11, crew=1)) == 1
    assert want(m, fort(108, adults=10, crew=1)) is None and rules(fort(108, adults=10, crew=1), m)["showhalls_release"]["want"] == 0


@test("a hall others work on by themselves takes nobody")
def _():
    m = begun(kind="War-hold", adults=15)
    for day in range(103, 130, 3):
        s = fort(day, kind="War-hold", adults=15)
        s["show_halls"]["halls"][0].update(smooth=day - 100, waiting=171 - day)
        assert want(m, s) is None, day


@test("food, drink, beds and an alarm come first; one report without the homes takes nobody and sends nobody home")
def _():
    for kw in ({"drink": 3.5}, {"meals": 3.5}, {"bare": 5}, {"civ_alert": True}):
        m = begun()
        assert want(m, fort(107, **kw)) is None, kw
    m = begun()
    assert want(m, fort(107, crew=1, meals=3.5, bare=7)) == 1, "between the two lines he stays"
    for kw in ({"drink": 2.9}, {"meals": 2.9}, {"bare": 8}, {"civ_alert": True}):
        s = fort(107, crew=1, **kw)
        assert want(m, s) is None and rules(s, m)["showhalls_release"]["want"] == 0, kw
    m = begun()
    for n, is_ in ((0, None), (1, 1)):
        s = fort(107, crew=n)
        s["homes"] = {"error": "x"}
        assert want(m, s) == is_


@test("the types differ: from 11 workers in a Monastery to 15 in a War-hold; from 20 on as before")
def _():
    lines = {k: F.small_line({"settings": {"traits": t}}) for k, t in TRAITS.items()}
    assert lines == {"Monastery": 11, "Merchant city": 12, "Garden fort": 13, "Hermit hold": 14, "Deep mine": 14, "War-hold": 15}, lines
    for n, is_ in ((19, 1), (20, 2), (45, 3)):
        assert want(begun(), fort(107, adults=n)) == is_, n


@test("the last carpenter is never taken: the beds are his")
def _():
    from harness import need_lua
    need_lua()
    lua, g = world()
    g.W.unit(1, lua.eval("{'CARPENTER', 'HAUL_STONE'}"), lua.eval("{skill = 9}"))
    g.W.unit(2, lua.eval("{'HAUL_STONE'}"), lua.eval("{skill = 1}"))
    r = g.H.hall_crew(lua.eval("{want = 1, days = 7, zone_id = 933}"))
    assert r.ok and r.crew == 1
    assert g.W.units[2].flags4.only_do_assigned_jobs and not g.W.units[1].flags4.only_do_assigned_jobs


if __name__ == "__main__":
    finish()
