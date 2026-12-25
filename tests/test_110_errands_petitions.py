"""(0.110 4.4) The guild that keeps asking gets one modest hall; the fort's no is remembered; the
open fort is the one whose Rules line says so.

    python tests/test_110_errands_petitions.py
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import effects  # noqa: E402
import planner_petitions as PT  # noqa: E402
from digest import normalize  # noqa: E402
from planner import Memory, PLANNER_CONFIG as CFG, TICKS_PER_DAY as DAY, TICKS_PER_YEAR, abs_tick, note_cycle, plan  # noqa: E402
from planner_locations import _location_petition_rules  # noqa: E402
from planner_visitors import _location_access_rule  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
WAR = {"militarism": 150, "piety": -30, "welfare": -40}      # the four forts of 24 Dec: -60 against -35
OFF = {**CFG, "homes_guildhalls_on": False}


def ask(i, prof="FARMER", tier=1, days=0):
    return {"type": "Location", "id": i, "loc": "GUILDHALL", "profession": prof, "tier": tier, "days": days}


def fort(pending=(), agreed=(), day=0, traits=WAR, halls=()):
    s = copy.deepcopy(BASE)
    s["settings"]["traits"] = dict(traits)
    t = 250 * TICKS_PER_YEAR + day * DAY
    s["date"].update(year=t // TICKS_PER_YEAR, tick=t % TICKS_PER_YEAR)
    s["petitions"] = {"pending": list(pending), "agreed": list(agreed), "orders": {}}
    s["locations"] = {"list": [{"id": 50 + i, "type": "GUILDHALL", "profession": p, "tier": 1, "value": 2100, "flags": [],
                                "zones": [i]} for i, p in enumerate(halls)], "count": {}}
    return normalize(s)


def says(s, m, cfg=CFG):
    props, notes = [], []
    _location_petition_rules(s, cfg, props, notes, {}, m)
    return props


@test("fort A's farmers: no, no, then one modest hall; the no names how often they asked; switched off it is no for ever")
def _():
    m, got = Memory(), []
    for n in range(3):
        s = fort([ask(100 + n)], day=20 * n)
        for _again in range(3):                       # the same petition read over several cycles counts once
            note_cycle(copy.deepcopy(s), m)
        p = says(s, m)
        got.append(p[0].action["accept"])
        assert says(s, m, OFF)[0].action["accept"] is False
        if n == 1:
            assert "the fort's no stands: asked 2 time(s) this year" in p[0].reason, p[0].reason
    assert got == [False, False, True] and "one modest hall" in p[0].reason, (got, p[0].reason)
    s = fort(agreed=[{**ask(102), "days": 1}], day=45)
    b = [p for p in says(s, m) if p.rule == "petition_build"]
    assert b[0].action == {"type": "start_project", "kind": "temple", "size": "shrine", "profession": "FARMER"}, b
    b = [p for p in says(fort(agreed=[{**ask(102), "days": 1}], traits={}), m) if p.rule == "petition_build"]
    assert b[0].action["size"] == "grand", "a fort that likes halls builds as before"
    b = [p for p in says(fort(agreed=[{**ask(102, tier=2), "days": 1}]), m) if p.rule == "petition_build"]
    assert b[0].action["size"] == "grand", "a grand guildhall somebody promised is no small hall"
    assert len(json.dumps(m.ext["homes"]["asked"])) < 300


@test("asked again while it is dug, or once it stands: yes at once, and no second hall")
def _():
    m = Memory()
    s = fort([ask(9)], agreed=[{**ask(8), "days": 30}])
    a = [p for p in says(s, m) if p.rule == "petition_answer"]
    assert a[0].action["accept"] is True and "already promised" in a[0].reason
    s = fort([ask(9)], halls=["FARMER"])
    p = says(s, m)
    assert [x.rule for x in p] == ["petition_answer"] and p[0].action["accept"] is True


@test("three asks of last year don't count; another trade counts for itself; the grand tier stays a no")
def _():
    m = Memory()
    for n in range(2):
        note_cycle(fort([ask(100 + n)], day=10 * n), m)
    s = fort([ask(110)], day=400)
    note_cycle(copy.deepcopy(s), m)
    assert says(s, m)[0].action["accept"] is False
    for n in range(3):
        s = fort([ask(200 + n, "MINER")], day=401 + n)
        note_cycle(copy.deepcopy(s), m)
    assert says(s, m)[0].action["accept"] is True
    assert says(fort([ask(300, "MINER", tier=2)], day=405, halls=["MINER"]), m)[0].action["accept"] is False


@test("never two promised at once, never in a crisis, never a fifth hall")
def _():
    m = Memory()
    for n in range(4):
        s = fort([ask(100 + n)], day=n)
        note_cycle(copy.deepcopy(s), m)
    assert says(s, m)[0].action["accept"] is True
    other = fort([ask(103)], agreed=[{**ask(90, "MINER"), "days": 3}], day=3)
    assert [p.action["accept"] for p in says(other, m) if p.rule == "petition_answer"] == [False]
    assert says(fort([ask(103)], day=3, halls=["MINER", "MASON", "WOODCUTTER", "SMITH"]), m)[0].action["accept"] is False
    m.crisis = {"since": 1}
    assert says(s, m)[0].action["accept"] is False


@test("the owner's citizens only stands in every fort but one whose Rules line \"Taverns\" says open (25 Dec), whatever "
      "Outsiders says; with the switch off, or in a fort that keeps to itself, not there either")
def _():
    assert CFG["homes_open_fort_on"] is True and CFG["homes_citizens_only"] is True

    def shut(outsiders, cfg, line="private"):
        s = fort(traits={"outsiders": outsiders})
        s["settings"]["taverns"] = line
        s["locations"]["list"] = [{"id": 1, "type": "INN_TAVERN", "flags": ["VISITORS_ALLOWED", "NON_CITIZENS_ALLOWED"], "zones": [1]}]
        props = []
        _location_access_rule(s, Memory(), cfg, props, [])
        return [p.action for p in props if p.action.get("visitors") is False]
    off = {**CFG, "homes_open_fort_on": False}
    for o in (-150, 0, 100):
        assert shut(o, CFG) and shut(o, off, "open") and shut(o, CFG, "public"), o
    assert not shut(100, CFG, "open") and not shut(0, CFG, "open") and shut(-150, CFG, "open")


@test("the whole planner says it too, and the effects file reads a petition answered and a hall that stands")
def _():
    m = Memory()
    for n in range(3):
        s = fort([ask(100 + n)], day=n)
        note_cycle(copy.deepcopy(s), m)
    a = [p for p in plan(s, m)[0] if p.action.get("type") == "answer_petition"]
    assert len(a) == 1 and a[0].action["accept"] is True, a
    q = next(p for p in effects.load() if "homes_guildhalls_on" in p["switches"])
    yes, hall = q["effects"]
    assert yes["check"](s, s, a[0].action, {}) is False and yes["check"](s, fort(), a[0].action, {}) is True
    build = {"type": "start_project", "kind": "temple", "size": "shrine", "profession": "FARMER"}
    assert hall["when"](build, {}) and not hall["when"]({"type": "start_project", "kind": "tombs"}, {})
    assert hall["check"](s, s, build, {}) is False and hall["check"](s, fort(halls=["FARMER"]), build, {}) is True


if __name__ == "__main__":
    finish()
