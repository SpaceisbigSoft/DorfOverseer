"""(0.111, 7.3) Quirks and ages of years 5 to 12 (brain/late_years.py), a fort's own names for them.

    python tests/test_111_sliders_late.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import character as C  # noqa: E402
import late_years as L  # noqa: E402
import planner  # noqa: E402,F401
import planner_core  # noqa: E402
import quirks  # noqa: E402

CFG = planner_core.PLANNER_CONFIG
Y = 403200
WAR = {"spacing": -60, "grandeur": -40, "engineering": 60, "fortification": 120, "militarism": 140, "welfare": -40, "greed": 30,
       "deference": 30, "piety": 10}
A_HELD = {"warren": {"year": 250, "why": "Spacing -60, Grandeur -40"}, "trapsmiths": {"year": 250, "why": "Engineering +60, Fortification +120"},
          "goblin_haunted": {"year": 251, "why": "at war with 1 goblin civilisation(s)"},
          "nobles_pride": {"year": 251, "why": "9 noble offices held"}}
LATE = [q for q, v in quirks.data()["quirks"].items() if v.get("late")]


def seed(i):
    s = f"Fort#1430.{5000 + i}~abc"
    assert C.share(s) == i, C.share(s)
    return s


def date(t):
    return {"year": t // Y, "month_index": t % Y // 33600, "day": t % 33600 // 1200 + 1, "tick": t % Y}


def grown(y):
    """Fort A, grown on: what its reports say of 256, and more of it each year."""
    n = y - 250
    return {"goblin_wars": 1, "nobles": 9, "trades": 2 * n, "library_years": n - 1, "libraries": 1, "legendary": 8 * n, "drink_pd_season": 13,
            "freezes": 1, "children": 3, "fort_years": n, "citizens": 90 + 2 * n, "crowned": 1 if y >= 254 else 0, "treasures": 5 * n,
            "marches": n // 2, "moons": n, "births": n}


def live(years, late, i=0, start=254):
    h = {"quirks": copy.deepcopy(A_HELD), "quirk_last": 251 * Y, "eras": [{"year": 250, "title": "x", "style": {}}], "sieges": 1,
         "citizen_deaths": 3, "beasts_slain": [], "last_trade_year": 256, "seed": seed(i)}
    out = []
    for t in range(start * Y, (start + years) * Y, 28 * 1200):
        for c in quirks.update(h, WAR, {}, date(t), grown(t // Y), goes_on=True, late=late):
            out.append((t // Y, c))
    return out, h


@test("fort A, years 254 to 262: 0.110 came round to the same four; now what only years give, none twice")
def _():
    old, _h = live(9, False)
    got = [c.split(" became ")[1].split(" (")[0] for _y, c in old if " became " in c]
    assert len(set(got)) < len(got), got
    new, h = live(9, True)
    got = [c.split(" became ")[1].split(" (")[0] for _y, c in new if " became " in c]
    assert len(set(got)) == len(got) >= 5, got
    years = {y for y, _c in new}
    assert all({y, y + 1} & years for y in range(254, 262)), new
    assert set(h["quirks"]) & set(LATE) and {"warren", "trapsmiths", "goblin_haunted"} <= set(h["quirks"])
    assert len(C.lived(h["quirks"])) <= 4


@test("six forts, six names; the panel says the fort's own; switched off no late quirk comes, and one held keeps its name")
def _():
    for q in LATE:
        names = quirks.data()["quirks"][q]["names"]
        assert len(set(names)) == 6 and names[0] == quirks.data()["quirks"][q]["name"], q
    said = set()
    for i in range(6):
        _o, h = live(9, True, i)
        mine = [d for d in quirks.describe(h) if d["id"] in LATE]
        assert mine and all(d["name"] == quirks.data()["quirks"][d["id"]]["names"][i] for d in mine), mine
        said |= {d["name"] for d in mine}
    assert len(said) >= 6
    old, h = live(9, False)
    assert not set(h["quirks"]) & set(LATE) and not any("name" in v for v in h["quirks"].values())


@test("each late quirk: earned, lost, by facts the reports give; its rules and weights are known ones")
def _():
    qs = quirks.data()["quirks"]
    rules = {r for q, v in qs.items() if not v.get("late") for r in v.get("rules") or []}
    known = {"fort_years", "citizens", "crowned", "treasures", "marches", "moons", "births", "sieges", "years_since_siege", "legendary",
             "children", "drink_pd_season"}
    for q in LATE:
        v = qs[q]
        assert set(v.get("rules") or []) <= rules and (v.get("rules") or v.get("weights")), q
        assert not {"more_soldiers", "no_trade"} & set(v.get("rules") or []), q
        for area, w in (v.get("weights") or {}).items():
            assert set(w) <= set(quirks.data()["areas"][area]["options"]), (q, area)
        cs = v["earn"]["all"] + v["lose"]["any"]
        assert {c["fact"] for c in cs if "fact" in c} <= known, q
        assert all(c["fact"] in quirks.FACT_TEXT for c in cs if "fact" in c) and quirks.fade_text(q), q


@test("a fort that traded is no Hermit Kingdom because no caravan came for five years; one that will not trade is")
def _():
    base = {"quirks": {}, "eras": [{"year": 240}], "trades": 2, "last_trade_year": 244}      # (from three on: Merchant Princes, which clashes)

    def after(traits, late, h=None):
        h = h or copy.deepcopy(base)
        for d in (0, 169, 338, 520):
            quirks.update(h, traits, None, date(250 * Y + d * 1200), {}, goes_on=True, late=late)
        return h
    assert "hermit_kingdom" in after({}, False)["quirks"]
    assert "hermit_kingdom" not in after({}, True)["quirks"]
    assert "hermit_kingdom" in after({"trade": -80, "outsiders": -60}, True)["quirks"]
    held = copy.deepcopy(base)
    held["quirks"] = {"hermit_kingdom": {"year": 249, "why": "5 years without a trade"}}
    assert "hermit_kingdom" not in after({}, True, held)["quirks"], "the caravans are traded with again"


def report(t, arts=(), **kw):
    return {"date": date(t), "dwarves": {"total": 60}, "artifacts": {"artifacts": [{"mine": True, "id": i, "name": n} for i, n in enumerate(arts)]},
            "noble_demands": {"capital": False}, "nobles": [{"position": "MAYOR", "name": 'Ast Nokgolrimtar "Riddlecastles", mayor'}], **kw}


def ages(i, late, years=12):
    h = {"eras": [{"year": 250, "title": "Dark Rough Plain era", "style": {}}], "seed": seed(i)}
    out = []
    with patch.dict(CFG, {"saga_late_on": late}):
        for w in range(years * 13):
            t = 250 * Y + w * Y // 13
            y = t // Y - 250
            a = C.age(h, report(t, [f"Thing {k}" for k in range(4 * y)]), t, {"saga": {"count": {"raid": y // 2, "site": "Findkiss"}}})
            if a:
                out.append((t // Y, a))
    return out


@test("ages bear the fort's own names: its treasure, its mayor, the site marched on; no two forts' quiet ages alike; none twice")
def _():
    all_ = [ages(i, True) for i in range(6)]
    for a in all_:
        names = [n for _y, n in a]
        assert len(set(names)) == len(names) and len(names) >= 5, a
        ys = [250] + [y for y, _n in a]
        assert all(y - x <= 3 for x, y in zip(ys, ys[1:])), a
        assert any(n.startswith("The Age of Thing ") for n in names), names
        assert "The Age after the March on Findkiss" in names, names
        assert all(len(n) <= 60 for n in names)
    quiet = [next((n for _y, n in a if n in L.QUIET), None) for a in all_]
    assert None not in quiet and len(set(quiet)) == 6, quiet
    assert not {n for a in all_ for _y, n in a} & {"The Quiet Age"} - {quiet[0]}
    assert L.title("jubilee", "The Age of the Fifth Year", {}, report(0), None) == "The Age of Ast Nokgolrimtar"
    assert L.title("jubilee", "The Age of the Fifth Year", {}, {}, None) == "The Age of the Fifth Year"
    assert L.title("treasure", "old", {}, {"artifacts": {"artifacts": [{"mine": True, "id": 1, "name": "x" * 80}]}}, None) == "old"


@test("switched off: the ages of 0.110, word for word")
def _():
    names = [n for _y, n in ages(3, False)]
    assert all("March" not in n and "Thing" not in n for n in names) and "The Quiet Age" in names, names


@test("the facts: from real reports of 254 and 256; a half-read report gives fewer, never wrong ones")
def _():
    s = json.loads(gzip.decompress((ROOT / "tests/fixtures/f110/states/a-y256-autumn.json.gz").read_bytes()))
    h = {"eras": [{"year": 250}]}
    f = L.facts(h, s, {"saga": {"count": {"raid": 4, "turned": 7, "birth": 2}}})
    assert f["fort_years"] == 6 and f["treasures"] == 36 and f["citizens"] >= 100 and f["marches"] == 4 and f["moons"] == 7, f
    assert f["crowned"] in (0, 1)
    assert L.facts({}, {"_errors": {"dwarves": "x", "artifacts": "x", "noble_demands": "x"}, **{k: s[k] for k in ("date", "dwarves", "artifacts")}}, None) == {}
    rows = [{"kind": "raid", "site": "A"}, {"kind": "raid", "site": "B"}, {"kind": "turned"}, {"kind": "story"}, {}]
    assert L.count(rows) == {"raid": 2, "turned": 1, "birth": 0, "wedding": 0, "curse": 0, "site": "B"}


if __name__ == "__main__":
    finish()
