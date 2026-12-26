"""(0.110, 7.3) Character that goes on (brain/character.py): quirks, ages and names after year one.

    python tests/test_110_story_character.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import character as C  # noqa: E402
import culture  # noqa: E402
import fort_seed  # noqa: E402
import masterplan  # noqa: E402
import planner  # noqa: E402,F401
import planner_design  # noqa: E402
import planner_core  # noqa: E402
import quirks  # noqa: E402

Y = 403200
WAR = {"spacing": -60, "grandeur": -40, "engineering": 60, "fortification": 120, "militarism": 140, "welfare": -40, "greed": 30,
       "deference": 30, "piety": 10}
# fort A as the night of 24 December left it (its memory.json): full since 251, five more waiting
A_HELD = {"warren": {"year": 250, "why": "Spacing -60, Grandeur -40"}, "trapsmiths": {"year": 250, "why": "Engineering +60, Fortification +120"},
          "goblin_haunted": {"year": 251, "why": "at war with 1 goblin civilisation(s)"},
          "nobles_pride": {"year": 251, "why": "9 noble offices held"}}
A_FACTS = {"goblin_wars": 1, "nobles": 9, "trades": 12, "library_years": 4, "libraries": 1, "legendary": 40, "drink_pd_season": 13,
           "freezes": 1, "children": 3}


def date(t):
    return {"year": t // Y, "month_index": t % Y // 33600, "day": t % 33600 // 1200 + 1, "tick": t % Y}


def live(history, years, goes_on, facts=None, start=253):
    """The years pass, a look each four weeks. Returns [(year, what changed)]."""
    out = []
    for t in range(start * Y, (start + years) * Y, 28 * 1200):
        for c in quirks.update(history, WAR, {}, date(t), dict(facts or A_FACTS), goes_on=goes_on):
            out.append((t // Y, c))
    return out


def fort_a():
    return {"quirks": copy.deepcopy(A_HELD), "quirk_last": 251 * Y, "eras": [{"year": 250, "title": "x", "style": {}}], "sieges": 1,
            "citizen_deaths": 3, "beasts_slain": []}


@test("fort A: nothing changed in six years; now something does in every two")
def _():
    assert live(fort_a(), 6, False) == []
    h = fort_a()
    got = live(h, 6, True)
    years = {y for y, _c in got}
    assert all({y, y + 1} & years for y in range(253, 258)), got
    assert {"warren", "trapsmiths"} <= set(h["quirks"]), "the sliders' own stay"
    assert "goblin_haunted" in h["quirks"], "a quirk that guards the fort never makes room"
    assert len(C.lived(h["quirks"])) <= 4, h["quirks"]


@test("one a year makes room, it rests four years, and no quirk comes only to go again (A's Mead Hall in 251)")
def _():
    h = fort_a()
    got = live(h, 12, True)
    gone = [(y, c) for y, c in got if "no longer" in c]
    assert gone and len(gone) == len({y for y, _c in gone}), gone
    assert not any("Mead Hall" in c for _y, c in got), "Welfare -40 would end it"
    back = {}
    for x in h["quirk_log"]:
        if x["change"] == "faded":
            back[x["quirk"]] = x["year"]
        elif x["change"] == "earned" and x["quirk"] in back:
            assert x["year"] - back[x["quirk"]] >= C.REST_YEARS, h["quirk_log"]


@test("by the sliders alone, or by what happened: told by its reason, old saves too")
def _():
    assert C.by_sliders(A_HELD["warren"]) and C.by_sliders(A_HELD["trapsmiths"])
    assert not C.by_sliders(A_HELD["nobles_pride"]) and not C.by_sliders({"why": "Militarism +70, 1 sieges survived"})
    assert not C.by_sliders({}) and not C.by_sliders(None)


def report(t, pop=60, arts=0, **kw):
    return {"date": date(t), "dwarves": {"total": pop}, "artifacts": {"artifacts": [{"mine": True}] * arts},
            "noble_demands": {"capital": False}, **kw}


def style():
    return {"year": 250, "title": "Dark Rough Plain era", "style": {"hall": "plain"}}


@test("ages: great events begin one, a year apart, the greatest first; what was before the first look begins none")
def _():
    h = {"eras": [style()], "beasts_slain": ["Old One"], "sieges": 4, "citizen_deaths": 30}
    t = 253 * Y
    assert C.age(h, report(t, 120, 25), t) is None and len(h["eras"]) == 1
    h["beasts_slain"].append("Shulmik the Jackalowls")
    h["sieges"] = 5
    assert C.age(h, report(t + Y // 2, 120, 25), t + Y // 2) is None, "a year apart"
    assert C.age(h, report(t + Y, 120, 25), t + Y) == "The Age after Shulmik the Jackalowls"
    assert h["eras"][-1]["event"] == "beast" and h["eras"][-1]["style"] == {"hall": "plain"}
    for i in range(1, 12):
        assert C.age(h, report(t + Y + i * Y // 12, 160, 25), t + Y + i * Y // 12) is None
    assert C.age(h, report(t + 2 * Y, 160, 25), t + 2 * Y) == "The Age of 150 Dwarves"
    assert C.age(h, report(t + 3 * Y, 90, 31), t + 3 * Y) == "The Age of the 30 Treasures"
    assert "Age of" not in str(C.age(h, report(t + 4 * Y, 160, 31), t + 4 * Y)), "a crowd that shrank and grew again"


@test("five graves in a year are an age, five in five years are not; a jubilee; two years of nothing")
def _():
    h = {"eras": [style()], "citizen_deaths": 0}
    t = 250 * Y
    names = []
    for w in range(12 * 13):
        now = t + w * Y // 13
        h["citizen_deaths"] = w // 13 + (5 if w >= 13 * 7 else 0)
        a = C.age(h, report(now), now)
        if a:
            names.append((now // Y, a))
    ages = dict(names)
    assert ages.get(255) == "The Age of the Fifth Year" and "Graves" in ages.get(257, ages.get(258, "")), names
    assert not any("Graves" in a for y, a in names if y < 257), names
    assert ages.get(252) == "The Quiet Age", names
    ys = [250] + [y for y, _a in names]
    assert all(b - a <= 3 for a, b in zip(ys, ys[1:])) and len(ys) == len(set(ys)), names


@test("a report half read, a section missing: no age and no error; an age is no change of style to a quirk")
def _():
    h = {"eras": [style()]}
    for s in ({}, {"date": date(250 * Y)}, {"date": date(251 * Y), "_errors": {"dwarves": "x", "artifacts": "y"}}):
        C.age(h, s, 251 * Y)
    assert len(h["eras"]) == 1
    h["eras"] += [{"year": 251 + i, "title": "a", "style": {}, "event": "siege"} for i in range(4)]
    f = quirks.facts(h, None, 255)
    assert f["eras_last_2_years"] == 0 and f["years_since_new_era"] == 5, f
    p = dict(culture.profile_from({}))
    h2 = {"eras": []}
    culture.update_eras(h2, p, 250)
    h2["eras"].append({**h2["eras"][0], "year": 251, "event": "siege"})
    assert culture.update_eras(h2, p, 252) is None, "the same style after an age is no new era"


@test("sixty years of ages: the founding and the last changes of style stay on record; a save's odd shapes break nothing")
def _():
    eras = [style()] + [{"year": 251 + i, "title": f"a{i}", "style": {}, **({} if i in (1, 5) else {"event": "siege"})} for i in range(60)]
    kept = C.trimmed(eras)
    assert len(kept) == C.AGE_ERAS and kept[0] is eras[0] and kept[-1] is eras[-1] and eras[6] in kept
    assert [e["year"] for e in kept] == sorted({e["year"] for e in kept})
    assert quirks.facts({"eras": kept}, None, 310) == quirks.facts({"eras": eras}, None, 310)
    for odd in ({"eras": [[], None]}, {"eras": {}}, {}):
        quirks.facts(odd, None, 310)
    h = {"eras": [style()], "beasts_slain": []}
    C.age(h, report(253 * Y), 253 * Y)
    h["beasts_slain"].append("Shulmik the Immeasurable Jackalowls of the Everlasting Night of Woe")
    assert C.age(h, report(254 * Y), 254 * Y) == "The Age after Shulmik the Immeasurable Jackalowls"


@test("an age turns the plan's wings, once")
def _():
    m = SimpleNamespace(atlas={"plan": {"districts": [{"id": "homes", "kind": "homes", "name": "the Hearths", "lo": 1, "hi": 3, "dirs": ["north"],
                                                      "wings": [{"era": 1, "dir": "north"}]}], "era": 1, "axis": "south", "range": [0, 9]}}, culture={})
    assert masterplan.new_era(m, 2) and len(m.atlas["plan"]["districts"][0]["wings"]) == 2
    assert masterplan.new_era(m, 2) == []


SEEDS = [fort_seed.make("Usnuspbuzong#1430", f"2026-{i}", {}, folder=f"DF-AI-{x}", port=5000 + i) for i, x in enumerate("ABCDEF")]


@test("six forts, no two with a district's or a library hall's name alike; an old seed keeps its names")
def _():
    lang = {"tone": "martial", "words": ["Shield", "Iron"], "pattern": "of"}
    for naming in (None, lang):
        for kind in C.NOUNS:
            names = [masterplan.district_name(kind, "dark", s, naming) for s in SEEDS]
            assert len(set(names)) == 6, names
    halls = [C.hall_name("The Shield Hall", s, 1) for s in SEEDS]
    assert len(set(halls)) == 6 and all(h.endswith("Shield Hall") for h in halls), halls
    assert all(len(v) == len(set(v)) == 12 for v in C.NOUNS.values()) and len(set(C.HALL_WORDS)) == 36
    assert C.hall_name("The Shield Hall", "Usnuspbuzong#1430", 1) == "The Shield Hall"
    old = masterplan.district_name("homes", "dark", "Usnuspbuzong#1430")
    with patch.dict(planner_core.PLANNER_CONFIG, {"saga_character_on": False}):
        assert masterplan.district_name("homes", "dark", "Usnuspbuzong#1430") == old
        assert C.hall_name("The Shield Hall", SEEDS[0], 1) == "The Shield Hall"
        assert masterplan.district_name("homes", "dark", SEEDS[0]).split(" ", 2)[2] in masterplan.NOUNS["homes"]


@test("a long name ends with a whole word (A had 'The Hall of the Chronicle of Liyi the Ch')")
def _():
    assert planner_design.clean_name("The Hall of the Chronicle of Liyi the Chatterer of Dusk") == "The Hall of the Chronicle of Liyi"
    assert culture.beast_name('Shulmik Sosh "The Immeasurable Jackalowls of Everlasting Night", Forgotten Beast') == "Shulmik the Immeasurable Jackalowls"
    assert C.whole("x" * 50, 40) == "x" * 40 and C.whole("The Deep Tombs", 40) == "The Deep Tombs"


@test("one whole cycle's culture: the age is journalled, told and its wing opened; off, as before")
def _():
    import overseer  # noqa: F401
    import overseer_world as W
    for on in (True, False):
        m = SimpleNamespace(culture={**culture.new_history(), "seed": "W#1"}, atlas={}, ext={}, chronicle={}, timeline={}, tree_year={}, fort_run="r1")
        said, lines = [], []
        s = report(253 * Y)
        s["settings"] = {"traits": {}}
        with patch.object(W, "say", said.append), patch.object(W, "journal", lines.append), \
                patch.object(W.phases, "take_new_sieges", lambda m_: 0), patch.object(W.learning, "engine_bonuses", lambda m_: {}), \
                patch.object(W.defence, "engine_bonuses", lambda m_: {}), patch.object(W, "world_facts", lambda *_a: {}), \
                patch.dict(planner_core.PLANNER_CONFIG, {"saga_character_on": on}):
            W.culture_update(s, m, [], "W#1")
            m.culture["beasts_slain"].append("Shulmik the Jackalowls")
            s2 = report(254 * Y + 5)
            s2["settings"] = {"traits": {}}
            W.culture_update(s2, m, [], "W#1")
        ages = [x for x in lines if x.get("event") == "beast"]
        assert (len(ages) == 1 and ages[0]["era"] == "The Age after Shulmik the Jackalowls") is on, (on, lines, said)
        assert len(m.culture["eras"]) == (2 if on else 1) and ("ages" in m.culture) is on


if __name__ == "__main__":
    finish()
