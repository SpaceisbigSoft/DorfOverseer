"""(0.116 types) The six fort types are six in their first year too, and none of them lives a day later for it.

    python tests/test_116_types_first_year.py          (plays six first years on the model: about a minute)
"""
from __future__ import annotations

import copy
import gzip
import json
import sys
from itertools import combinations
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
from planner_core import PLANNER_CONFIG as C, TICKS_PER_DAY, young_fort  # noqa: E402

PLAYS = TY.play(1, list(TY.PR.presets()), 2)
# (0.119) the five first years really played had the metal level on day 57 to 104: their pace is the model's with `metal_later_on` out
AS_PLAYED = TY.play(1, list(TY.PR.presets()), 2, off=("metal_later_on",))
ENDS = {k: d for k, d in TY.SEASONS.items() if k != "spring"}      # (in spring all six dig benches and beds, and shall)
# (0.118y: winter 6 -> 5. With no second dining hall dug in the first year the War-hold's stores stand ten days before its end, as the
# Monastery's do; what is each type's own is still its own, checked by name below)
APART = {"summer": 2, "autumn": 3, "winter": 5}                    # things a player could check; 0.115: 1, 2 and 2; before `type_first_rooms` 2, 3 and 5
# 0.115's days on the same model (tools/type_years.py --seasons --tree <0.115>): no later than these. The model's pace is that of the
# five first years really played (26 Dec 2026); before, everything stood in a third of the time
LIVES = {"still and kitchen": 57, "farms": 19, "brewing": 57, "meals": 57, "a bed for each": 263, "hall": 173, "gate and traps": 21, "first guard": 111,
         "guard of 3": 195, "hospital": 229}
OF_TYPE = {"Monastery": {"a bed for each": 245, "hall": 155, "hospital": 211,
                         "guard of 3": 197}, "Merchant city": {"a bed for each": 261, "hall": 199, "hospital": 223}}      # (small rooms, large rooms; 0.118y: its
# hospital opens 16 days sooner, the day the migrants come, and its first bucket takes that cycle's step: the third soldier one step later, two days)
LEAST = {"War-hold": (5.3, 7.4), "Monastery": (5.3, 7.4), "Merchant city": (5.3, 11.3), "Hermit hold": (5.3, 13.5), "Deep mine": (5.3, 6.4),
         "Garden fort": (5.3, 18.8)}      # (0.116c: fewer meals cooked than rot would take, and what is over is sold: 9.9, 9.2, 11.3, 13.6, 8.5, 21.4 before)
# (0.116c: the model counts what the goods are worth, so three more types make 44 to sell; "many" is 60 since, was 40)
# (the Merchant city: 12.4 until 0.116c, when the model learned to sell meals: it sells 100 of them, seven a dwarf stay home)
# what the five forts did (tools/type_played.py): the first and the last of them
PLAYED = {"still and kitchen": (36, 57), "a bed for each": (214, 339), "hall": (148, 307), "first guard": (84, 122), "guard of 3": (193, 217)}


def alike(plays: dict) -> list:
    out = []
    for k, day in ENDS.items():
        at = {n: TY.season(o, day) for n, o in plays.items()}
        out += [(k, a, b, sorted(TY.differ(at[a], at[b]))) for a, b in combinations(at, 2) if len(TY.differ(at[a], at[b])) < APART[k]]
    return out


@test("no two types come out alike at the end of the first summer, autumn or winter")
def _():
    assert len(PLAYS) == 6 and not alike(PLAYS), alike(PLAYS)
    winter = {n: TY.season(o, TY.SEASONS["winter"]) for n, o in PLAYS.items()}
    for name, thing in (("War-hold", "barracks"), ("Merchant city", "a jeweller's"), ("Hermit hold", "stores with rooms to spare"),
                        ("Deep mine", "a second smelter"), ("Monastery", "nave hall")):
        assert [n for n, q in winter.items() if thing in q["stands"]] == [name], (thing, winter)
    # (0.118y: the Hermit hold's own loom, which 0.117 gave it after its stores, is there on day 331 now; the Garden fort's by autumn, alone)
    assert {n for n, q in winter.items() if "a loom" in q["stands"]} == {"Garden fort", "Hermit hold"}, winter
    assert [n for n, o in PLAYS.items() if "a loom" in TY.season(o, TY.SEASONS["autumn"])["stands"]] == ["Garden fort"]
    assert [n for n, q in winter.items() if "war animals" in q["does"]] == ["War-hold"] and [n for n, q in winter.items() if "many goods to sell" in q["does"]] == ["Merchant city"]


@test("the model's first year goes at the pace of the five that were played")
def _():
    for n, o in AS_PLAYED.items():
        got = TY.lives_by(o)
        assert all(lo <= got[k] <= hi for k, (lo, hi) in PLAYED.items()), (n, got)
        assert 4 <= got["least drink"] <= 7, (n, got)


@test("the check sees it when one type lives another's first year")
def _():
    twin = {**PLAYS, "Hermit hold": PLAYS["War-hold"]}
    assert ("winter", "War-hold", "Hermit hold", []) in alike(twin), alike(twin)


@test("no type has its drink, food, beds, gate, guard or hospital later than in 0.115, nor less in store; nothing crashed")
def _():
    for n, o in PLAYS.items():
        got = TY.lives_by(o)
        assert not o["crashes"] and all(got[k] <= d for k, d in {**LIVES, **OF_TYPE.get(n, {})}.items()), (n, got, o["crashes"][:2])
        assert (got["least drink"], got["least food"]) >= LEAST[n] and got["least food"] >= LEAST[n][1], (n, got)


def fort(name: str = "War-hold", **more) -> dict:
    """The real first year's end, made a young fort of nine: beds, hall, benches, food and drink there; no soldiers' hall, no hospital, no free tomb."""
    s = json.loads(gzip.decompress(TY.FOUND.read_bytes()))
    s["settings"]["traits"] = dict(design_rules.PRESET_SLIDERS[name], **more)
    s["projects"].update(open=[], max_open=2)
    s["dwarves"].update(total=9, adults=9, needs_medical_care=0)
    s["stocks"].update(drink=99, prepared_meals=99, plants=40, plant_growths=0, meat=0, fish=0, cheese=0, eggs=0)
    s["dead"].update(free_tombs=0, unburied=0, ghosts=0, why={})
    for k in ("list", "count"):
        s["locations"][k] = [e for e in s["locations"]["list"] if e["type"] != "HOSPITAL"] if k == "list" else {x: n for x, n in s["locations"]["count"].items() if x != "HOSPITAL"}
    assert young_fort(s, C)
    return s


def level(s: dict, m=None, cfg=C, open_=()) -> dict | None:
    got = F.level(s, s["settings"]["traits"], cfg, m or Memory(), {}, list(open_))
    return got and got[0]


def begun(s: dict) -> list:
    """The levels the whole plan would begin by its own rule."""
    return [p.action["kind"] for p in plan(copy.deepcopy(s), Memory())[0] if p.rule == "build" and p.action.get("type") == "start_project" and not p.action.get("urgent")]


@test("a War-hold's barracks go before spare tombs, never before the dead, the hurt, a bed, a drink; nothing of it once the switch is off")
def _():
    s = fort()
    assert level(s) == {"type": "start_project", "kind": "barracks", "beds": 4} and begun(s) == ["hospital", "barracks"], begun(s)
    for way, change in (("dead", {"unburied": 1}), ("dead", {"ghosts": 1}), ("stocks", {"drink": 9}), ("stocks", {"prepared_meals": 0, "plants": 0}),
                        ("health", {"waiting": 1})):
        t = copy.deepcopy(s)
        t[way].update(change)
        if way == "dead" and "unburied" in change:
            t["dead"]["why"] = {"free": 1}
        assert level(t) is None, (way, change)
    t = copy.deepcopy(s)
    t["buildings"]["other"]["Bed"], t["buildings"]["zones"]["Bedroom"] = 6, 7      # (rooms dug for fewer than four in five)
    assert level(t) is None
    t = copy.deepcopy(s)
    t["buildings"]["zones"]["Barracks"] = 1                  # it stands
    assert level(t) is None
    assert level(s, open_=[{"kind": "barracks"}]) is None and level(s, open_=[{"kind": "dining"}, {"kind": "storage"}]) is None
    assert level(s, cfg={**C, "type_first_on": False}) is None
    try:
        C["type_first_on"] = False
        assert begun(s) == ["hospital", "tombs"], begun(s)
    finally:
        C["type_first_on"] = True


@test("a fort of middling sliders, or a grown one, has no first level of its own; a devout one keeps its temple's place")
def _():
    s = fort()
    s["settings"]["traits"] = {"militarism": 60, "trade": 90, "mining": -100}
    assert F.own(s["settings"]["traits"], C)[0] in ("trade", "militarism")      # (0.119 mix, meant) between two types it is no fort of none: one of theirs comes first
    s["settings"]["traits"] = {"militarism": 30, "trade": 40}
    assert level(s) is None and not F.dogs_early(s, C, s["settings"]["traits"]) and not F.goods_early(s, C, s["settings"]["traits"])
    assert level(fort("Monastery")) is None and level(fort("Monastery", militarism=100)) is None
    s = fort()
    s["dwarves"].update(total=30, adults=30)
    s["military"] = {**s.get("military", {}), "soldiers": 0}
    assert level(s) is None                                  # (with soldiers a grown War-hold still gets its barracks: test_116c_barracks_drill)


@test("spare tombs wait for the hospital, not for the dead, and never longer than their days")
def _():
    s, m = fort(), Memory()
    t = s["settings"]["traits"]

    def wait(s):
        return F.tombs_wait(s, t, C, m, {})
    assert wait(s) and wait(s)
    dead = copy.deepcopy(s)
    dead["dead"].update(unburied=1)
    assert not wait(dead)
    healed = copy.deepcopy(s)
    healed["locations"]["count"]["HOSPITAL"] = 1
    assert not wait(healed) and not F.tombs_wait(s, t, C, m, {"hospital": False})
    m.ext["type_first"]["tombs"] -= C["type_first_tombs_days"] * TICKS_PER_DAY
    assert not wait(s) and not wait(s)                       # (and it does not begin again)


@test("(0.118y) a closed fort's stores wait for the first hospital: 300 tiles held the beds up a month beside it")
def _():
    s = fort("Hermit hold")
    assert level(s) is None
    s["locations"]["count"]["HOSPITAL"] = 1
    got = level(s)
    assert got and got["kind"] == "storage", got


if __name__ == "__main__":
    raise SystemExit(finish())
