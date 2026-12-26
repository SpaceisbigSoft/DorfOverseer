"""(0.113 firstyears) A fort of seven on 0.112's planner: the founders stay home, the bridge's switches take no slot of the
first cycles, two years played on a model, and the bench's scene `found`.

    python tests/test_113_firstyears_found.py
"""
from __future__ import annotations

import copy
import gzip
import json
import sys

from harness import ROOT, finish, test

sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]
import planner  # noqa: E402
import planner_contact as PC  # noqa: E402
import planner_slot_order as SO  # noqa: E402
import scenario_fake  # noqa: E402
import scenario_firsts as SF  # noqa: E402
import scenario_found as FO  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG, TICKS_PER_DAY, abs_tick  # noqa: E402

STATES = ROOT / "tests" / "fixtures"
FIRST = STATES / "f106/states/e-y250-spring.json.gz"          # 15 Granite 250, seven dwarves, nothing dug


def report(path) -> dict:
    return json.loads(gzip.decompress(path.read_bytes()))


@test("no messenger leaves a fort of under 10 in its first year; ten may send him, and a small fort after a year; 0: as before")
def _():
    s, m = report(FIRST), Memory()
    assert "7 dwarves" in PC.contact_hold(s, m)
    assert PC.contact_hold(s, m, dict(PLANNER_CONFIG, contact_from_dwarves=0)) == ""
    ten = copy.deepcopy(s)
    ten["dwarves"].update(total=10, adults=10)
    assert PC.contact_hold(ten, m) == ""
    PC.contact_book(m, create=True)["first_look"] = abs_tick(s) - 335 * TICKS_PER_DAY
    assert PC.contact_hold(s, m)
    PC.contact_book(m)["first_look"] -= TICKS_PER_DAY
    assert PC.contact_hold(s, m) == ""
    s["dwarves"].pop("total")
    assert PC.few_hands(s, Memory()) == "", "unread: nothing held on a guess"


@test("the first cycle of a new fort: the bridge's new switches go beside the pasture, the fields and the stairs, not in their place")
def _():
    s, late = report(FIRST), report(STATES / "f110/states/g-y257-summer.json.gz")
    for k in ("arrivals", "caverns", "defence", "finished", "works_finish"):
        s[k] = copy.deepcopy(late[k])
    s["arrivals"].update(on=False)
    s["caverns"]["switches"] = {k: False for k in s["caverns"]["switches"]}
    s["defence"]["switches"] = {k: False for k in s["defence"]["switches"]}
    m = Memory()
    planner.note_cycle(s, m)
    allowed = {p.rule for p in planner.select(planner.plan(s, m)[0], s, m)[0]}
    assert {"found", "new_pasture"} <= allowed, allowed
    # (0.115) its seeds grow only below: no field before there is a staircase; then, or with seeds for the sky, at once
    assert "farms" not in allowed, allowed
    s["farms"]["crops"]["BERRIES_PRICKLE"] = {"name": "prickle berry", "seeds": 12, "underground": False, "seasons": ["spring"]}
    assert "farms" in {p.rule for p in planner.select(planner.plan(s, m)[0], s, m)[0]}
    assert {"arrivals_set", "caverns_switches", "defence_switch"} <= allowed, allowed
    assert not SO.FREE_ACTIONS & {"arrivals_leash", "defence_work", "pieces_first", "send_mission", "dig_crew"}


@test("two years on the model: no crash; stairs, shops, homes and the dining hall in that order; nobody sent away by fewer than ten")
def _():
    import first_years as FY
    got = FY.run(ROOT, FIRST, days=300)
    assert not got["crashes"], got["crashes"]
    b = got["built"]
    assert b["workshops"] < b["bedrooms"] < b["dining"] < 200, b      # (0.116: at the pace of the five played on 26 Dec 2026, whose halls stood on day 148 to 307)
    q = got["rows"]
    assert q["found/found_fort"]["went"] == 15 and q["depot/place_surface/depot"]["went"] < 180
    assert q["squad_make/make_squad"]["pop"] >= 10
    assert q["contact/send_mission"]["pop"] >= 10, q["contact/send_mission"]


@test("the scene `found`: pass, fail and void against the made-up game; asked for by name only")
def _():
    for how in ("pass", "fail", "void"):
        got = scenario_fake.play("found", how, log=lambda *_: None)
        assert got["outcome"] == how, got
    assert "found" not in SF.GROUP and SF.saves_for(["found"], "early", None) == {"found": "early"}


def row(day, pop=7, **kw):
    f = {"stairs": False, "shops": False, "beds": False, "bed_n": 0, "depot": False, "goods": False, "goods_n": 0, "drink": 8.0, "food": 5.0,
         "away": [], "well": 0, "soldiers": 0, "levels": []}
    return {"tick": day * FO.DAY, "pop": pop, "f": {**f, **kw}}


def seen(rows):
    """The same fort looked at each ten days."""
    out = []
    for a, b in zip(rows, rows[1:]):
        out += [a] + [{**a, "tick": t, "f": {**a["f"], "food": 5.0, "drink": 8.0}} for t in range(a["tick"] + 10 * FO.DAY, b["tick"], 10 * FO.DAY)]
    return out + [rows[-1]]


@test("its goals: a late depot, a dry week, a founder sent away and missing beds are each named; the wagon's last days are no hunger")
def _():
    all_ = dict(stairs=True, shops=True, beds=True, depot=True, goods=True)
    good = [row(0), row(3, stairs=True), row(20, stairs=True, food=0.5), row(60, stairs=True, shops=True), row(110, 9, **all_), row(340, 12, **all_)]
    good = seen(good)
    assert FO.verdict(good, False) is None and FO.verdict(good, True)[0] == "pass", FO.verdict(good, True)
    bad = [row(0), row(12, 6, stairs=True, away=["Pantswordy"]), row(50, stairs=True, shops=True, drink=0.4),
           row(170, 11, stairs=True, shops=True, depot=True, goods=True), row(340, 12, stairs=True, shops=True, depot=True, goods=True)]
    out, words = FO.verdict(seen(bad), True)
    words = " | ".join(words)
    assert out == "fail" and "a trade depot: after 170 days" in words and "four beds for five dwarves: never" in words
    assert "least drink a head 0.4 on day 50" in words and "one of 7 dwarves sent away on day 12" in words
    assert FO.lacks(row(0, 21)) and FO.lacks(row(0, stairs=True)) and FO.lacks(row(0)) is None


@test("its row is read from a real report: the first day, and fort B's first autumn")
def _():
    a = FO.read(report(FIRST))
    assert a["stairs"] is False and a["drink"] > 8 and a["food"] > 6 and not a["shops"] and FO.lacks({"pop": 7, "f": a}) is None
    b = FO.read(report(STATES / "f1073/b-y250-autumn.json.gz"))
    assert b["stairs"] and b["shops"] and b["beds"], b
    try:
        FO.read({"dwarves": {"total": 7}})
        raise AssertionError("unread sections gave a row")
    except ValueError:
        pass


if __name__ == "__main__":
    finish()
