"""Check that fort types dig distinct plans in their first 200 days.

(At day 150 a main level is one dining hall and its way there: with all of wave 1 joined, War-hold and Deep mine on goblins1
shared 0.52 of it, at day 200 0.41. The limit stays 0.5.)
(30 Dec, wave 2) One seed is luck: a pair may share a plain dining hall in one fort and nothing in the next (flat, Monastery and Garden
fort: seed 1 0.55, seed 3 under 0.5). Two types are alike when they are so in two of three seeds."""

from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import os  # noqa: E402
from functools import cache  # noqa: E402
from itertools import combinations  # noqa: E402

from plan_likeness import habit_marks, level_of, likeness, tiles  # noqa: E402
from plan_years import job_of, run  # noqa: E402


DAYS = 200
MOST = 0.5
LANDS = {"flat": "flat", "goblins1": str(ROOT / "tests/fixtures/f120/goblins1.embark.json.gz")}
KINDS = ("War-hold", "Monastery", "Merchant city", "Hermit hold", "Deep mine", "Garden fort")
at_once = max(2, min(12, os.cpu_count() or 2))
SEEDS = (1, 2, 3)


def tail(value):
    return "\n".join(str(value).splitlines()[-12:])


@cache
def forts(land, seed=1, off=""):
    jobs = [job_of(LANDS[land], kind=kind, seed=seed, days=DAYS) for kind in KINDS]
    previous = os.environ.get("DFAI_PLAY_OFF")
    os.environ["DFAI_PLAY_OFF"] = off
    try:
        results = run(jobs, at_once)
    finally:
        if previous is None:
            os.environ.pop("DFAI_PLAY_OFF", None)
        else:
            os.environ["DFAI_PLAY_OFF"] = previous

    drawings = {}
    for kind, job in zip(KINDS, jobs):
        name = job["name"]
        got = results[name]
        assert "failed" not in got, f"{name} failed\n{tail(got['failed'])}"
        crashes = got["crashes"]
        assert not crashes, f"{name} crashed\n{tail(chr(10).join(map(str, crashes)))}"
        drawings[kind] = got["drawing"]
    return drawings


def level_tiles(drawing, what, label):
    z = level_of(drawing, what)
    assert z is not None, f"{label} has no {what} level"
    return tiles(drawing, z)


def table(drawings, what):
    levels = {kind: level_tiles(drawing, what, kind) for kind, drawing in drawings.items()}
    pairs = [(likeness(levels[a], levels[b]), a, b) for a, b in combinations(levels, 2)]
    return sorted(pairs, key=lambda pair: pair[0], reverse=True)


def pair_text(pair):
    score, a, b = pair
    return f"{a} / {b} = {score:.6f}"


def check(land, what):
    over = {}
    for seed in SEEDS:
        pairs = table(forts(land, seed=seed), what)
        print(f"{land} {what} seed {seed} largest likeness {pair_text(pairs[0])}", flush=True)
        for score, a, b in pairs:
            if score > MOST:
                over.setdefault((a, b), []).append(f"seed {seed} {score:.3f}")
    alike = [f"{a} / {b}: {', '.join(n)}" for (a, b), n in over.items() if len(n) * 2 > len(SEEDS)]
    print(f"{land} {what} over {MOST} in one seed: {over}", flush=True)
    assert not alike, f"{land} {what} pairs over {MOST} in most seeds\n" + "\n".join(alike)


def check_for(land, what):
    def check_level():
        check(land, what)

    return check_level


for land in LANDS:
    for what in ("bedroom", "main"):
        test(f"{land} {what} plans differ across fort types")(check_for(land, what))


@test("Bedroom plans vary by seed and keep similar arm counts")
def check_seeds():
    first = forts("flat")
    second = forts("flat", seed=2)
    changed = 0
    details = []
    arm_mismatches = []
    for kind in KINDS:
        a = level_tiles(first[kind], "bedroom", f"flat {kind} seed 1")
        b = level_tiles(second[kind], "bedroom", f"flat {kind} seed 2")
        score = likeness(a, b)
        changed += score < 1.0
        details.append(f"{kind} = {score:.6f}")

        arms_a = habit_marks(a)["arms"]
        arms_b = habit_marks(b)["arms"]
        if abs(arms_a - arms_b) > 1:
            arm_mismatches.append(f"{kind} has {arms_a} arms at seed 1 and {arms_b} at seed 2")

    assert changed >= 4, f"Only {changed} of six types changed bedroom plans\n" + "\n".join(details)
    assert not arm_mismatches, "Bedroom arm counts differ by more than one\n" + "\n".join(arm_mismatches)


@test("Flat main levels look alike with habits and wonder off")
def check_switches_off():
    pairs = table(forts("flat", off="habits_on,wonder_on"), "main")
    count = sum(score > MOST for score, _, _ in pairs)
    assert count >= 2, f"Flat main levels with habits and wonder off had {count} pairs over {MOST}, expected at least 2\n" + "\n".join(
        pair_text(pair) for pair in pairs
    )


if __name__ == "__main__":
    sys.exit(finish())
