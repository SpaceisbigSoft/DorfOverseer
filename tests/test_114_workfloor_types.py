"""(0.114 workfloor) The floor of workers and their leisure by the fort's type (brain/planner_fort_type.py), no two types alike.

    python tests/test_114_workfloor_types.py
"""
from __future__ import annotations

import copy
import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402
import planner  # noqa: E402,F401
import features  # noqa: E402

features.load()
import fort_types as FT  # noqa: E402
import planner_army_size as AS  # noqa: E402
import planner_fort_type as F  # noqa: E402
import planner_workforce as W  # noqa: E402
from design_rules import PRESET_SLIDERS  # noqa: E402
from planner import Memory, plan  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402
from planner_military_squads import civilian_cap, soldiers_wanted  # noqa: E402
from planner_record import record  # noqa: E402
import test_110_army_size as T  # noqa: E402

CFG = dict(PLANNER_CONFIG, gear_afford_on=True)          # (test_1091_drafts, imported by T, turns it off)
NEAR = 0.05         # soldiers, workers and leisure together: types nearer than this share of the adults are one type


def with_traits(**traits):
    return {"settings": {"traits": traits}}


def alike(before=False):
    out = []
    for n in FT.SIZES:
        rows = {p: FT.row(p, n, before) for p in PRESET_SLIDERS}
        for a, b in combinations(rows, 2):
            if sum(abs(rows[a][k] - rows[b][k]) for k in ("soldiers", "workers", "leisure")) < NEAR * n:
                out.append((n, a, b))
    return out


@test("no two fort types come out nearly the same in soldiers, workers and leisure, at 40, 80, 120 and 200 adults")
def _():
    assert not alike(), alike()
    # as it was, three of the six were one: the check sees it
    assert {("Merchant city", "Hermit hold"), ("Merchant city", "Deep mine"), ("Hermit hold", "Deep mine")} <= {x[1:] for x in alike(True)}


@test("each type keeps its character: War-hold most soldiers, Monastery most leisure, Garden fort the highest floor")
def _():
    for n in FT.SIZES:
        rows = {p: FT.row(p, n) for p in PRESET_SLIDERS}
        army = sorted(rows, key=lambda p: -rows[p]["soldiers"])
        assert army[:3] == ["War-hold", "Deep mine", "Merchant city"] and army[-1] in ("Monastery", "Garden fort"), (n, army)
        assert max(rows, key=lambda p: rows[p]["leisure"]) == "Monastery" and max(rows, key=lambda p: rows[p]["floor"]) == "Garden fort"
        assert min(rows, key=lambda p: rows[p]["floor"]) == "War-hold" and rows["War-hold"]["floor"] == 36
        assert all(r["workers"] * 100 >= r["floor"] * n - 50 for r in rows.values()), (n, rows)


@test("the floor has no jumps, never leaves 30 to 60%, and falls as Militarism rises")
def _():
    for name in F.FLOOR:
        got = [F.workers_share(with_traits(**{name: v}), CFG) for v in range(-200, 201)]
        assert max(abs(a - b) for a, b in zip(got, got[1:])) < 0.0012 and F.LOW <= min(got) and max(got) <= F.HIGH, name
    war = [F.workers_share(with_traits(militarism=v), CFG) for v in (-60, 0, 100, 124, 150, 200)]
    assert war == sorted(war, reverse=True) and war[1] == 0.5 and round(war[3], 3) == 0.364 and war[-1] == F.LOW, war
    worst = with_traits(militarism=200, trade=-200, industriousness=-200, agriculture=-200)
    assert F.workers_share(worst, CFG) == F.LOW and F.workers_share({}, CFG) == F.workers_share(with_traits(trade=None), CFG) == 0.5
    assert F.workers_share(worst, {**CFG, "gear_floor_by_type_on": False}) == 0.45


def play(vets=False, days=112, alarm=()):
    """Fort A of run200, 69 soldiers of 101 adults, answering each order: its soldiers day by day."""
    s0 = T.fort_a()
    alive = {q["id"]: [q["id"] * 100 + i for i in range(q["members"])] for q in s0["military"]["squads"]}
    m, line, first = Memory(), [], None
    for day in range(days):
        s = T.fort_a(day)
        for q in s["military"]["squads"]:
            q["members"], q["leader"] = len(alive[q["id"]]), bool(alive[q["id"]])
            if vets:
                q["power"] = dict(q["power"], skill=30.0)
        for r in s["army"]["squads"]:
            r["here"] = len(alive[r["id"]])
        have = s["military"]["soldiers"] = sum(map(len, alive.values()))
        s["military"]["skilled_ids"] = list(range(have if vets else 44))
        s["civ_alert"] = day in alarm
        m.squads_made = list(T.MADE)
        for x in T.D.by(plan(s, m)[0], "squad_trim"):
            assert day not in alarm, (day, x.action)
            a = x.action
            sid = a.get("disband") or a.get("first") or max(alive, key=lambda k: len(alive[k]))
            first = first or a
            gone = [{"unit_id": alive[sid].pop(), "squad_id": sid} for _i in range(min(a["count"], len(alive[sid])))]
            r = {"ok": True, "removed": gone}
            record([(x, r)], s, m)
            AS.book_disband(a, r, m, T.D.abs_tick(s))
        line.append(sum(map(len, alive.values())))
    return line, first


@test("an old fort over its number comes down by a squad's worth a week at most, the greenest first, never in an alarm")
def _():
    line, first = play()
    assert first["disband"] == 211 and line[-1] == 55 and line == sorted(line, reverse=True), (first, line)
    assert max(a - b for a, b in zip([69] * 7 + line, line)) <= 10, line
    held, _f = play(alarm=range(0, 40))
    assert held[39] == 69 and held[-1] == 55, held


@test("veterans go only while the workers are under the type's floor: a War-hold keeps 64 of 101, not 55")
def _():
    line, first = play(vets=True)
    assert first["vets_last"] and line[-1] == 64 == 101 - 37, (first, line)


@test("a remembered danger gets the soldiers it got before, whatever a peaceful type's floor")
def _():
    s = FT.fort("Garden fort", 100, 10)
    assert civilian_cap(s, CFG) == 43 and AS.danger_cap(s, CFG, 0) == 0
    assert soldiers_wanted(s, 104, CFG, floor={"soldiers": 60}) == 55 and soldiers_wanted(s, 104, CFG, floor={"soldiers": 0}) == 9
    war = FT.fort("War-hold", 100, 10)
    assert soldiers_wanted(war, 104, CFG, floor={"soldiers": 90}) == civilian_cap(war, CFG) == 63


@test("the notes and the season's report name the fort's own floor")
def _():
    s = FT.fort("War-hold", 100, 60)
    assert W.line(s, CFG).startswith("40 of 100 grown dwarves (40%; this fort's floor of 36% is kept); 60 soldiers"), W.line(s, CFG)
    s = FT.fort("War-hold", 100, 70)
    assert "30 of 100 grown dwarves (30%; 7 short of this fort's floor of 36%)" in W.line(s, CFG), W.line(s, CFG)
    assert "floor of 45%" in W.line(s, {**CFG, "gear_floor_by_type_on": False})
    from planner_core import Proposal
    notes, ps = [], [Proposal("s", {"type": "study_term", "max": 2}, "", 7), Proposal("r", {"type": "recreation", "max": 8, "friends": 9}, "", 4)]
    W.settle(copy.deepcopy(s), CFG, ps, notes)
    assert len(notes) == 2 and all("36%" in n and "45%" not in n for n in notes), notes


@test("the bridge takes the most the brain asks for; the presets of tools and bridge are the brain's")
def _():
    import re
    import ruler_levers
    most = max(F.friends_most(FT.fort(p, 200, 0), CFG, 200) for p in PRESET_SLIDERS)
    lua = (ROOT / "lua" / "ai-bridge-actions-works.lua").read_text(encoding="utf-8")
    assert most == int(re.search(r"int_in\(a\.friends or 0, 0, (\d+)\)", lua).group(1)) == 15
    study = (ROOT / "lua" / "ai-society-study.lua").read_text(encoding="utf-8")
    assert "max > 3" in study and max(F.study_most(FT.fort(p, 200, 0), CFG) for p in PRESET_SLIDERS) == 3
    assert {p: v[0] for p, v in ruler_levers.PRESETS.items()} == PRESET_SLIDERS


if __name__ == "__main__":
    raise SystemExit(finish())
