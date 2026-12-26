"""(0.115 types) The six fort types stay six: what they build, whom they arm, how they live; and none stands without its temple or guard.

    python tests/test_115_types_apart.py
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
import levels_stand as LS  # noqa: E402
import type_years as TY  # noqa: E402
from planner import Memory, piety_slot, plan  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402

NEAR, HALLS = 0.30, 0.35      # a pair needs two of the three parts this far apart; what they build is always this far apart


def alike(types: dict) -> list:
    out = []
    for a, b in combinations(types, 2):
        q = TY.apart(types[a], types[b])
        if q["builds"] < HALLS or sorted(q.values())[1] < NEAR:
            out.append((a, b, q))
    return out


TYPES = TY.look()


@test("no two of the six types come out nearly alike in what they build, whom they arm and how they live")
def _():
    assert len(TYPES) == 6 and not alike(TYPES), alike(TYPES)
    # each has something to see that no other has, in what it was asked to do or in the numbers
    only = {n: set().union(*q["seen"].values()) - set().union(*(x for m, o in TYPES.items() if m != n for x in o["seen"].values())) for n, q in TYPES.items()}
    assert {"a temple", "doors open to everybody"} <= only["Monastery"] and "a market hall above ground" in only["Merchant city"], only
    assert "ore veins" in only["Deep mine"] and {"a garden court above ground", "herds bred"} <= only["Garden fort"] and "maces" in only["War-hold"], only


@test("the check sees it when one type is given another's sliders and halls")
def _():
    twin = dict(TYPES, **{"Hermit hold": copy.deepcopy(TYPES["Merchant city"])})
    assert [x[:2] for x in alike(twin)] == [("Merchant city", "Hermit hold")], alike(twin)
    was, base = design_rules.PRESET_SLIDERS["Deep mine"], design_rules.PRESET_BASE["Deep mine"]
    try:                                                     # the sliders and the hall alone, what it was seen to do left as it was
        design_rules.PRESET_SLIDERS["Deep mine"], design_rules.PRESET_BASE["Deep mine"] = design_rules.PRESET_SLIDERS["War-hold"], design_rules.PRESET_BASE["War-hold"]
        near = dict(TYPES, **{"Deep mine": dict(TYPES["Deep mine"], nature=TY.nature("Deep mine"))})
        assert ("War-hold", "Deep mine") in [x[:2] for x in alike(near)], TY.apart(near["War-hold"], near["Deep mine"])
    finally:
        design_rules.PRESET_SLIDERS["Deep mine"], design_rules.PRESET_BASE["Deep mine"] = was, base


def found(**kw) -> dict:
    """The real first year's end (25 Dec 2026): 18 dwarves, a fort of no type."""
    s = json.loads(gzip.decompress(TY.FOUND.read_bytes()))
    s["settings"]["traits"] = kw
    return s


@test("a devout young fort raises its first temple once beds, hall, benches, food and drink are there; the next ones wait until it is grown")
def _():
    s = found(piety=150)
    s["projects"].update(open=[{"id": 90, "kind": "storage", "phase": "dig", "dig": {"total": 50, "dug": 9}}], max_open=2)
    s["dwarves"].update(total=9, adults=9)
    s["stocks"].update(drink=99, prepared_meals=99, plants=40, plant_growths=0, meat=0, fish=0, cheese=0, eggs=0)
    for k in ("list", "count"):
        s["locations"][k] = [e for e in s["locations"]["list"] if e["type"] != "TEMPLE"] if k == "list" else {x: n for x, n in s["locations"]["count"].items() if x != "TEMPLE"}
    from planner_core_fort import young_fort
    assert young_fort(s, PLANNER_CONFIG)
    open_ = s["projects"]["open"]
    assert piety_slot(s, {"piety": 150}, PLANNER_CONFIG, Memory(), open_)
    assert piety_slot(dict(s, locations={"count": {"TEMPLE": 1}, "list": []}), {"piety": 150}, PLANNER_CONFIG, Memory(), open_) is None
    s["dead"].update(free_tombs=0, unburied=0)               # spare tombs with nobody to bury don't go ahead of it...

    def next_level(s):
        return [p.action["kind"] for p in plan(copy.deepcopy(s), Memory())[0] if p.rule == "build" and not p.action.get("urgent")]
    assert next_level(s) == ["temple"], next_level(s)
    s["dead"].update(unburied=2, why={"free": 2})            # ...the dead do
    assert "temple" not in next_level(s), next_level(s)


@test("every type keeps a guard from ten adults on; only a fort set to the lowest Militarism has none")
def _():
    from planner_draft_guard import small_guard
    for name, t in design_rules.PRESET_SLIDERS.items():
        s = found(**t)
        s["dwarves"].update(total=13, adults=13)
        assert small_guard(s, Memory(), PLANNER_CONFIG, 13) == 2, name
    s = found(militarism=-100)
    s["dwarves"].update(total=13, adults=13)
    assert small_guard(s, Memory(), PLANNER_CONFIG, 13) == 0


@test("a peaceful fort's guard, sent home by ones and twos out of a War-hold's squads, comes together again")
def _():
    import test_111_soldiers_life as T
    men = {192: 2, 200: 1, 203: 2, 206: 2, 214: 2, 215: 1}   # a Garden fort's ten on the model, a year after it was a War-hold
    m, steps = Memory(), []
    m.squads_made = list(men)
    for day in range(0, 60, 6):
        p = T.run(T.L.merge_rule, T.fort(day, men), m)[0]
        if not p:
            continue
        a = p[0].action
        n = men.pop(a["disband"])
        assert n == a["count"] and men[a["into"][0]] + n <= 10, (a, men)
        men[a["into"][0]] += n
        steps.append(a["disband"])
    assert sorted(men.values()) == [1, 9] and 200 in men, (men, steps)      # (the crossbow man has no other shooters to join)


@test("the model: a level that is finished stands in the report, so it is not asked for again")
def _():
    w = {"buildings": {}, "locations": {}, "homes": {"rooms_wanted": 3, "free_bedrooms": 0}, "needs": {"craft_shops": 1}}
    for kind, a in (("temple", {"deity_hf": 7, "size": "grand"}), ("hospital", {}), ("dining", {"tables": 12}), ("jail", {"cells": 8}), ("bedrooms", {"rooms": 5}),
                    ("workshops", {"shops": ["Craftsdwarfs"]}), ("tombs", {"coffins": 4}), ("barracks", {})):
        LS.level(w, kind, a)
    assert w["locations"]["count"] == {"TEMPLE": 1, "HOSPITAL": 1} and w["locations"]["list"][0]["deity_hf"] == 7
    assert w["buildings"]["dining"]["hall"] == 12 and w["buildings"]["zones"] == {"MeetingHall": 1, "DiningHall": 1, "Dungeon": 8, "Barracks": 1}
    assert w["homes"] == {"rooms_wanted": 0, "free_bedrooms": 2} and w["needs"]["craft_shops"] == 2 and w["dead"]["free_tombs"] == 4
    import replay_answers as RA
    ids, ok = [0], {"squad_trim": {"ok": {"ok": True, "removed": [{"unit_id": 5}, {"unit_id": 6}]}}}
    gone = [x["unit_id"] for _i in range(3) for x in RA.answer({"type": "squad_trim", "count": 2}, "works", ok, ids)["removed"]]
    assert len(set(gone)) == 6, gone


@test("the bench plays a scene as the fort type named in DFAI_BENCH_PRESET, else as the save has it")
def _():
    import os
    import keeper
    import scenario_bench as SB
    got, was, note = [], (keeper.main, keeper.command), SB.pid_note
    keeper.main, SB.pid_note = lambda argv: got.append((argv, keeper.command(False, (argv + [None, None])[1]))) or 0, lambda who: None
    old = os.environ.pop("DFAI_BENCH_PRESET", None)
    try:
        SB._keeper()
        keeper.command = was[1]
        os.environ["DFAI_BENCH_PRESET"] = "Garden fort"
        SB._keeper()
    finally:
        os.environ.pop("DFAI_BENCH_PRESET", None)
        if old is not None:
            os.environ["DFAI_BENCH_PRESET"] = old
        (keeper.main, keeper.command), SB.pid_note = was, note
    assert got[0][0] == [] and "--preset" not in got[0][1] and got[1][0] == ["--preset", "Garden fort"], got
    assert got[1][1][-2:] == ["--preset", "Garden fort"] and "_overseer" in got[1][1], got


@test("the bench keeps a vampire where DFAI_BENCH_KEEP_VAMPIRE says so: the plan reads the Rules tab's switch as off, the report once or twice")
def _():
    import digest
    import scenario_bench as SB
    from planner_core_rules import player_rules
    real = digest._normalize
    try:
        assert player_rules(digest.normalize({"settings": {}}))["expel_vampires"] is True
        SB.keep_vampire()
        s = digest.normalize({"settings": {"expel_vampires": True}})
        assert player_rules(s)["expel_vampires"] is False and player_rules(digest.normalize(s))["expel_vampires"] is False
    finally:
        digest._normalize = real


if __name__ == "__main__":
    raise SystemExit(finish())
