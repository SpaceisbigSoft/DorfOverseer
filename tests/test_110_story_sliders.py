"""(0.110, 7.2) Every slider shows (brain/planner_slider_shows.py, tools/slider_replay.py): saved reports planned
with each of the 23 sliders at -100, 0 and +100; Craft, Piety and Justice add and withhold something in a grown fort.

    python tests/test_110_story_sliders.py
"""

from __future__ import annotations

import copy
import gzip
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402

import planner  # noqa: E402
import planner_core  # noqa: E402
import planner_slider_shows as P  # noqa: E402
import slider_replay as R  # noqa: E402
from digest import normalize  # noqa: E402
from features import f_showhalls  # noqa: E402
from weights import TRAIT_NAMES  # noqa: E402

CFG = planner_core.PLANNER_CONFIG
PLAIN = {**CFG, "saga_deeds_on": False}       # (0.111: what more the upper ends do is test_111_sliders_deeds)
F = ROOT / "tests/fixtures"
GROWN = [F / "f110/states/a-y254-winter.json.gz", F / "f110/states/c-y254-winter.json.gz", F / "f106/states/c-y253-summer.json.gz",
         F / "f106/states/f-y254-winter.json.gz", F / "f106/states/b-y252-winter.json.gz", F / "f106/states/e-y251-summer.json.gz"]
DOC = (ROOT / "docs/sliders-hollow.md").read_text(encoding="utf-8")


def report(name="c-y254-winter", **kw):
    s = json.loads(gzip.decompress((F / f"f110/states/{name}.json.gz").read_bytes()))
    s["civ_alert"] = False
    s.update(kw)
    return normalize(s)


def asks(s, m=None, cfg=CFG, **traits):
    m = m or planner.Memory()
    out: list = []
    P.rule(s, SimpleNamespace(cfg=cfg, memory=m, citizens=s["dwarves"]["total"], traits=traits), out, [])
    return {p.rule: p for p in out}


@test("Craft: no statue kept, one, four; none while an order for them runs or stone is short")
def _():
    s = report()
    s["supplies"]["statues"], s["orders"] = 0, []
    assert "saga_statues" not in asks(s, craftsmanship=-100)
    assert asks(s)["saga_statues"].action["amount"] == 1
    s["supplies"]["statues"] = 1
    assert "saga_statues" not in asks(s) and asks(s, craftsmanship=100)["saga_statues"].action["amount"] == 2
    s["stone_use"]["usable"] = 3
    assert "saga_statues" not in asks(s, craftsmanship=100)


@test("Piety: the poorest temple gets a statue up to a worth that grows with it; a fort that ignores religion dresses none")
def _():
    s = report()
    s["supplies"]["statues"] = 2
    values = sorted(e["value"] for e in s["locations"]["list"] if e["type"] == "TEMPLE")
    assert values[0] < 400
    p = asks(s)["saga_shrine"]
    zone = next(e["zones"][0] for e in s["locations"]["list"] if e["type"] == "TEMPLE" and e["value"] == values[0])
    assert (p.action["type"], p.action["what"], p.action["zone_id"]) == ("place_in_zone", "statue", zone)
    assert "saga_shrine" not in asks(s, piety=-100) and "saga_shrine" not in asks(s, piety=-50)
    for e in s["locations"]["list"]:
        e["value"] = 900
    assert "saga_shrine" not in asks(s) and "saga_shrine" in asks(s, piety=100)
    m, put = planner.Memory(), []
    for _ in range(60):                                     # their worth never rises in the report: it ends all the same
        p = asks(s, m, piety=100).get("saga_shrine")
        if p is None:
            break
        put.append(p.action["zone_id"])
        P.record(p.action, {"ok": True}, m, 5)
    assert 0 < len(put) <= 6 * len(values) and max(map(put.count, put)) == 6, put
    assert P.temple_worth(200) <= 2000 and [P.temple_worth(v) for v in (-51, 0, 50, 100)] == [0, 400, 800, 1600]
    shown = {"show_halls": {"halls": [{"zone": 1, "kind": "temple"}, {"zone": 2, "kind": "tavern"}]}}
    for v, n in ((-100, 1), (0, 2)):
        assert len(f_showhalls.halls({**shown, "settings": {"traits": {"piety": v}}})) == n


@test("Justice: harsh leaves the chain alone in the cell, lenient gives a bed and a chair; each once, a used or full cell never")
def _():
    s, m = report(), planner.Memory()
    s["supplies"]["beds"] = s["supplies"]["chairs"] = 5
    assert "saga_cell" not in asks(s, justice=100) and "saga_cell" not in asks(s, justice=50)
    seen = []
    for _ in range(20):
        p = asks(s, m, justice=-100).get("saga_cell")
        if p is None:
            break
        seen.append((p.action["zone_id"], p.action["what"]))
        P.record(p.action, {"ok": True}, m, 5)
    cells = [j["id"] for j in s["justice"]["jails"]]
    assert sorted(seen) == sorted((c, w) for c in cells for w in ("bed", "chair")), seen
    assert "saga_cell" not in asks(s, m) and json.dumps(m.ext)
    odd = planner.Memory()
    odd.ext["saga"] = []
    P.record({"type": "place_in_zone", "zone_id": 1, "what": "bed", "cell": True}, {"ok": True}, odd, 5)
    assert odd.ext["saga"]["cells"] == {"1": ["bed"]}
    m2 = planner.Memory()
    p = asks(s, m2)["saga_cell"]
    assert p.action["what"] == "bed"
    P.record(p.action, {"ok": False, "error": "no free floor"}, m2, 5)
    P.record({"type": "place_in_zone", "zone_id": 1, "what": "statue", "shrine": True}, {"ok": True, "dry_run": True}, m2, 5)
    assert "saga" not in m2.ext, "only what was placed is remembered"
    for j in s["justice"]["jails"]:
        j["free"] = 2
    assert "saga_cell" not in asks(s, justice=-100), "a chain must still find its floor"
    lua = (ROOT / "lua/ai-builder-rooms.lua").read_text(encoding="utf-8")
    assert {"bed", "chair", "statue"} <= set(re.findall(r"(\w+) = \{key = ", lua[lua.index("ZONE_FURNITURE = {"):][:1200]))


@test("Outsiders +: the tavern is dressed; Noble deference +: a noble's room beyond what the office asks; one statue goes to one of them")
def _():
    s = report()
    s["supplies"]["statues"] = 5
    s["noble_demands"] = {"nobles": [{"unit_id": 1, "rooms": [{"kind": "office", "need": 100, "value": 120, "zone_id": 77, "statues": 1},
                                                             {"kind": "bedroom", "need": 100, "value": 90, "zone_id": 78}]}]}
    assert not {"saga_tavern", "saga_court"} & set(asks(s, cfg=PLAIN)) and not {"saga_tavern", "saga_court"} & set(asks(s, cfg=PLAIN, outsiders=-100, deference=-100))
    got = asks(s, cfg=PLAIN, outsiders=100, deference=60)
    taverns = {e["zones"][0]: e["value"] for e in s["locations"]["list"] if e["type"] == "INN_TAVERN"}
    assert got["saga_tavern"].action["zone_id"] == min(taverns, key=taverns.get)
    assert got["saga_court"].action["zone_id"] == 77, "the one under its need is noble_value's"
    s["supplies"]["statues"] = 1
    assert set(asks(s, cfg=PLAIN, outsiders=100, deference=100, justice=100)) == {"saga_shrine"}
    m = planner.Memory()
    m.last_fired["saga_shrine"] = planner.abs_tick(s) - 1200
    assert set(asks(s, m, cfg=PLAIN, outsiders=100, deference=100, justice=100)) == {"saga_tavern"}, "the temple's turn is over: the next"
    s["supplies"]["statues"], s["noble_demands"]["nobles"][0]["rooms"][0]["value"] = 5, 150
    assert "saga_court" not in asks(s, cfg=PLAIN, deference=60) and "saga_court" in asks(s, cfg=PLAIN, deference=100)


@test("nothing in danger, thirst, a crisis, a small fort, a report half read, or switched off")
def _():
    base = report()
    base["supplies"].update(statues=0, beds=3)
    base["orders"] = []
    assert asks(base)
    for change in ({"civ_alert": True}, {"stocks": {**base["stocks"], "drink": 5}}, {"dwarves": {**base["dwarves"], "total": 20}},
                   {"others_on_map": {"threats_that_can_reach_dwarves": 1}}, {"_errors": {"supplies": "x"}}):
        assert not asks({**copy.deepcopy(base), **change}), change
    m = planner.Memory()
    m.crisis = {"since": 5, "why": ["x"]}
    assert not asks(base, m) and not asks(base, cfg={**CFG, "saga_sliders_on": False})
    with patch.dict(CFG, {"saga_sliders_on": False}):
        assert not P.no_temples({"settings": {"traits": {"piety": -100}}})


def merge_list() -> set:
    """The sliders docs/sliders-hollow.md puts to the owner, by their names in the window."""
    part = DOC[DOC.index("## The list for the owner"):].split("\n## ")[0]
    names = {v: k for k, v in TRAIT_NAMES.items()}
    return {names[x] for x in re.findall(r"^\| \*\*(.+?)\*\*", part, re.M)}


@test("six saved reports, the sliders at both ends: no crash, and each slider acts or changes a level's style, but those on the owner's list")
def _():
    rows = R.run(GROWN, list(TRAIT_NAMES), cycles=3, parallel=2)
    assert not [f for r in rows.values() for v in r.values() for f in v["failed"]]
    t = R.table(rows, list(TRAIT_NAMES))
    shows = {n: [t[n][e]["acts"] + t[n][e]["style"] for e in ("-100", "+100")] for n in TRAIT_NAMES}
    empty = {n for n, (a, b) in shows.items() if a < 2 or b < 2}
    # (0.120: Wonder acts in the floor hint, put on a level as it is sent, which no replay of reports sees: test_120_habits_join, test_120_wonder)
    assert empty - {"wonder"} <= merge_list(), (empty, shows)
    # (a temple here is under 400 at 0 already, and no statue is made in a report: Piety's upper end, and the chair a week later at Justice -100, are the tests above)
    for n, e in (("craftsmanship", "-100"), ("craftsmanship", "+100"), ("piety", "-100"), ("justice", "+100")):
        assert t[n][e]["acts"] >= 2, (n, e, t[n])
    assert t["piety"]["-100"]["withholds"] and t["craftsmanship"]["+100"]["adds"] \
        and t["craftsmanship"]["-100"]["withholds"] and t["justice"]["+100"]["withholds"]


if __name__ == "__main__":
    finish()
