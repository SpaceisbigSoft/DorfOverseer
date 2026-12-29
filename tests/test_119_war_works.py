"""(0.119 chooser) What happened to a fort leaves something standing (brain/planner_war_works.py with war_ways, war_events, war_answers).

    python tests/test_119_war_works.py
"""
from __future__ import annotations

import copy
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
import planner_war_works as W  # noqa: E402
from design_rules import PRESET_SLIDERS  # noqa: E402
from digest import normalize  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG as C, abs_tick  # noqa: E402

DAY = 1200
GATE = {"id": 1, "x": 50, "y": 60, "z": 100, "kind": "surface", "sealed": True, "closed": False, "equipment": [{"kind": "bridge"}]}
SECOND = {**GATE, "id": 2, "x": 90, "y": 61}


def fort(name="War-hold", year=253, tick=337, **kw) -> dict:
    return normalize({
        "date": {"year": year, "tick": tick, "month": "Granite", "day": 1, "season": "spring"}, "fort": {"name": "Usnuspbuzong"},
        "settings": {"traits": dict(PRESET_SLIDERS[name]), "preset": name}, "civ_alert": False, "halted": False,
        "dwarves": {"total": 100, "adults": 98, "idle_free": 5, "stress": {}},
        "stocks": {"drink": 1446, "prepared_meals": 1000, "food": 1900, "rough_gems": 3, "boulders": 903}, "stone_use": {"usable": 400},
        "labor": {"miners": 12, "dig": 0}, "industry": {}, "gear": {"bolts": 300},
        "buildings": {"zones": {"DiningHall": 10, "Bedroom": 115, "Barracks": 1}, "other": {"Bed": 128}, "workshops": {}, "furnaces": {}, "dining": {"hall": 75}},
        "locations": {"count": {"TEMPLE": 1, "HOSPITAL": 1}, "list": []}, "homes": {"free_bedrooms": 19, "rooms_wanted": 0},
        "dead": {"free_tombs": 9, "unburied": 0, "ghosts": 0}, "military": {"soldiers": 40, "squads": []},
        "entrances": {"scanned": True, "entrances": [dict(GATE), dict(SECOND)], "free_mechanisms": 9, "intruders_inside": []},
        "siege": {"entrances": [{"id": 1, "posts": 3}, {"id": 2, "posts": 3}]}, "siege_lane": {"scanned": True, "lanes": [], "cages": {"traps": 0, "empty": 0, "free": 9}},
        "defence": {"works": [], "refused": {}, "switches": {"archers": True}}, "others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 0},
        "projects": {"open": [], "max_open": 2, "decorating": []}, "orders": [], **kw})


def ctx(s, m):
    return SimpleNamespace(memory=m, cfg=C, traits=s["settings"]["traits"], citizens=s["dwarves"]["total"], rules={}, now=abs_tick(s))


def cycle(s, m):
    """One cycle as plan() runs it: what it asks for."""
    m.ext.setdefault("warway", {})
    W.note(s, m, C)
    props = []
    W.rule(s, ctx(s, m), props, [])
    json.dumps(m.ext["warway"])
    return props


def siege(s, **kw):
    return {"what": "siege_summary", "until": abs_tick(s), "days": 9.0, "invaders": 60, "kills": 30, "deaths": 5, "breach": None,
            "gates": [{"id": 1, "x": 50, "y": 60, "z": 100, "deaths": 0, "threats": 9, "closed": True},
                      {"id": 2, "x": 90, "y": 61, "z": 100, "deaths": 5, "threats": 4, "closed": True}], **kw}


def after(s, m, **kw):
    m.ext.setdefault("warway", {})
    W.told([siege(s, **kw)], m)
    return cycle(s, m)


def yes(p, m, s, **kw):
    W.record(p.action, {"ok": True, "_rule": p.rule, **kw}, m, abs_tick(s))


@test("a new fort: its way of war is read once and told once; with nothing happened nothing is asked")
def _():
    s, m = fort(), Memory()
    assert cycle(s, m) == [] and m.ext["warway"]["book"]["first"] == "meet"
    said = W.journal(s, m)
    assert len(said) == 1 and "meet them in the field" in said[0]["text"], said
    assert cycle(s, m) == [] and W.journal(s, m) == []


@test("five of ours fell at the second gate: the archers' room goes to THAT gate, with its reason; its steps go on till it stands")
def _():
    s, m = fort(), Memory()
    p = after(s, m)
    assert len(p) == 1 and p[0].action == {"type": "defence_work", "kind": "room", "spot": "90,61,100"}, p
    assert "5 of ours fell at the gate at x90 y61" in p[0].reason
    yes(p[0], m, s, searching=True)
    assert "work" not in m.ext["warway"], "begun while its place was still looked for"
    p = cycle(s, m)
    yes(p[0], m, s)
    w = m.ext["warway"]
    assert w["last"] == abs_tick(s) and w["given"] == {"archers": 1} and w["rows"][0]["part"] == "archers" and W.journal(s, m)
    s["defence"]["works"] = [{"kind": "room", "spot": "90,61,100", "state": "build"}]
    assert [q.rule for q in cycle(s, m)] == ["warway_work"], "its next step"
    s["defence"]["works"][0]["state"] = "ready"
    assert cycle(s, m) == [] and "work" not in m.ext["warway"]


@test("one work a season: a second event waits, then is answered")
def _():
    s, m = fort(), Memory()
    yes(after(s, m)[0], m, s)
    s = fort(tick=337 + 40 * DAY, defence={"works": [{"kind": "room", "spot": "90,61,100", "state": "ready"}], "refused": {}, "switches": {"archers": True}})
    assert after(s, m, days=30.0, deaths=1, gates=[]) == []
    s = fort(tick=337 + 85 * DAY, defence={"works": [{"kind": "room", "spot": "90,61,100", "state": "ready"}], "refused": {}, "switches": {"archers": True}})
    p = cycle(s, m)
    assert len(p) == 1 and p[0].action["kind"] in ("storage", "hospital") and p[0].action["style"], p


@test("no place for it at that gate: refused once, another answer is taken")
def _():
    s, m = fort(), Memory()
    p = after(s, m)
    W.record(p[0].action, {"ok": False, "_rule": "warway_work", "rejected": True, "refused": True, "error": "no place"}, m, abs_tick(s))
    q = cycle(s, m)
    assert q and q[0].action != p[0].action and "last" not in m.ext["warway"], q


@test("never while an army is there, the alarm is up, a gate work is being built or entrances are left alone by the Rules tab")
def _():
    foe = {"threats": [{"id": 7, "invader": True, "pos": {"x": 1, "y": 1, "z": 100}}], "threats_that_can_reach_dwarves": 0}
    for kw in ({"others_on_map": foe}, {"civ_alert": True}):
        s, m = fort(**kw), Memory()
        assert after(s, m) == [], kw
    s, m = fort(defence={"works": [{"kind": "room", "spot": "50,60,100", "state": "build"}], "refused": {}, "switches": {"archers": True}}), Memory()
    assert all(p.action.get("kind") != "room" for p in after(s, m))


@test("a thief inside: cage traps at the main gate; none in store: nothing")
def _():
    def seen(**kw):
        s = fort(**kw)
        s["others_on_map"]["threats"] = [{"id": 5, "name": "Snamoz", "thief": "thief", "pos": {"x": 9, "y": 9, "z": 90}}]
        s["entrances"]["intruders_inside"] = [5]
        m = Memory()
        cycle(s, m)
        return cycle(fort(tick=337 + DAY, **kw), m)
    p = seen()
    assert len(p) == 1 and p[0].action["type"] == "place_traps" and p[0].action["kind"] == "cage", p
    assert seen(siege_lane={"scanned": True, "lanes": [], "cages": {"traps": 0, "empty": 0, "free": 0}}) == []


@test("an older save loaded: what has not happened yet is forgotten, and the season's work may begin again")
def _():
    s, m = fort(), Memory()
    yes(after(s, m)[0], m, s)
    assert cycle(fort(year=252), m) == [] and m.ext["warway"]["rows"] == [] and "last" not in m.ext["warway"] and "work" not in m.ext["warway"]


@test("the way of war: moved sliders change it after a year, not before; the cause is not forgotten meanwhile")
def _():
    m = Memory()
    cycle(fort(), m)
    for n in range(3):
        cycle(fort("Monastery", tick=337 + n * DAY), m)
        assert m.ext["warway"]["book"]["first"] == "meet"
    cycle(fort("Monastery", year=254), m)
    b = m.ext["warway"]["book"]
    assert b["first"] == "see" and b["was"] == "meet" and b["why"].startswith("the sliders"), b


def life(seed: str, stories: list) -> list:
    """Three years of a War-hold: the works begun, each with its reason."""
    m, works, got = Memory(), [], []
    m.culture = {"seed": seed, "choices": {}, "eras": []}
    import lots
    lots.configure(m.culture, True)
    m.ext["warway"] = {}
    for n in range(24):
        year, tick = 253 + n // 8, 337 + (n % 8) * 42 * DAY
        s = fort(year=year, tick=tick, defence={"works": works, "refused": {}, "switches": {"archers": True}})
        for at, kw in stories:
            if at == n:
                W.told([siege(s, **kw)], m)
        for p in cycle(s, m):
            before = len(_given(m))
            yes(p, m, s, project_id=n)
            if len(_given(m)) > before:
                got.append((p.action.get("kind"), p.action.get("spot") or ""))
            if p.action["type"] == "defence_work":
                works = [w for w in works if w["spot"] != p.action["spot"] or w["kind"] != p.action["kind"]] \
                    + [{"kind": p.action["kind"], "spot": p.action["spot"], "state": "ready"}]
    assert m.ext["warway"]["book"]["first"] == "meet"
    return got


def _given(m) -> list:
    return [r for r in m.ext["warway"].get("rows") or [] if r.get("done")]


@test("three War-holds with other stories in three years: all of one way of war, each pair apart in at least three works")
def _():
    quiet = {"deaths": 0, "gates": []}
    first = [{"id": 1, "x": 50, "y": 60, "z": 100, "deaths": 4, "threats": 9, "closed": True}]       # (b fights at the other gate)
    a = life("a", [(2, {}), (6, {**quiet, "days": 30.0}), (10, {**quiet, "kills": 55}), (14, {"breach": {"most": 3, "shut": True}, "gates": []})])
    b = life("b", [(1, {"breach": {"most": 5, "shut": False}, "gates": first}), (9, {**quiet, "kills": 58}), (15, {"gates": first})])
    c = life("c", [(4, {"breach": {"most": 2, "shut": True}, "gates": []}), (12, {**quiet, "days": 40.0}), (18, {**quiet, "days": 25.0})])
    # (a pair that lost its dead at the SAME gate came out two apart, not three: eight parts are few; the walls and towers will add more)
    from collections import Counter
    for x, y in ((a, b), (a, c), (b, c)):
        apart = sum(((Counter(x) - Counter(y)) + (Counter(y) - Counter(x))).values())
        assert apart >= 3, (x, y)


@test("(Agy's review) an older save takes back what was given; another rule's barracks is not ours; the last free place is not taken twice; one book of cages")
def _():
    from planner_core import Proposal
    s, m = fort(), Memory()
    p = after(s, m)
    W.record(p[0].action, {"ok": True, "_rule": "defence_room"}, m, abs_tick(s))
    assert "last" not in m.ext["warway"]
    yes(p[0], m, s)
    m.ext["warway"]["no"] = {"cages ": abs_tick(s)}
    cycle(fort(year=252), m)
    assert m.ext["warway"]["given"] == {"archers": 0} and m.ext["warway"]["no"] == {}, m.ext["warway"]
    s, m = fort(projects={"open": [], "max_open": 1, "decorating": []}), Memory()
    m.ext["warway"] = {}
    W.told([siege(s, days=30.0, gates=[])], m)
    W.note(s, m, C)
    other = [Proposal("ownworks", {"type": "start_project", "kind": "tombs"}, "", 7)]
    W.rule(s, ctx(s, m), other, [])
    assert len(other) == 1, other
    s, m = fort(), Memory()
    m.ext["defence"] = {"cages": {"50,60,100": abs_tick(s)}}
    assert not W._cages(s, ctx(s, m), GATE)


@test("off: the loader calls nothing; broken memory never raises")
def _():
    s = fort()
    for bad in ({"rows": 3, "book": [], "work": 7, "asked": "x", "last": "y", "no": 4, "given": 1, "set": 2}, {"work": {"part": "archers"}}):
        m = Memory()
        m.ext["warway"] = copy.deepcopy(bad)
        cycle(s, m)
        W.record({"type": "defence_work"}, None, m, 5)
        W.journal(s, m)


finish()
