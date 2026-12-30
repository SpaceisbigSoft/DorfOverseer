"""Check that fort types dig distinct plans by their second spring (day 440).

(Before that a main level is one hall and one room: at day 200 the Monastery and the Garden fort on flat ground shared 0.55 to 0.61 of a
17-tile hall with a dining hall on one and a hospital on the other. At day 440 the most alike pair shares about 0.39. The limit stays 0.5
for every pair and both seeds; a main level of one hall and one room (under 300 tiles) is no layout yet and is left out, four types of six must
be judged; five-year forts: tools/plan_likeness.py over tools/plan_years.py's drawings.)"""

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


DAYS, YOUNG = 440, 200
MOST = 0.5
LANDS = {"flat": "flat", "goblins1": str(ROOT / "tests/fixtures/f120/goblins1.embark.json.gz")}
KINDS = ("War-hold", "Monastery", "Merchant city", "Hermit hold", "Deep mine", "Garden fort")
at_once = max(2, min(12, os.cpu_count() or 2))
SEEDS = (1, 2)
ONE_ROOM, JUDGED = 300, 6          # dug tiles of one hall and one hall-sized room (the Monastery's dining level: 254); four types of six


def tail(value):
    return "\n".join(str(value).splitlines()[-12:])


@cache
def forts(land, seed=1, off="", days=DAYS):
    jobs = [job_of(LANDS[land], kind=kind, seed=seed, days=days) for kind in KINDS]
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


def table(drawings, what, grown=False):
    levels = {kind: level_tiles(drawing, what, kind) for kind, drawing in drawings.items()}
    if what == "main" and grown:
        levels = {kind: level for kind, level in levels.items() if len(level) >= ONE_ROOM}
    pairs = [(likeness(levels[a], levels[b]), a, b) for a, b in combinations(levels, 2)]
    return sorted(pairs, key=lambda pair: pair[0], reverse=True)


def pair_text(pair):
    score, a, b = pair
    return f"{a} / {b} = {score:.6f}"


def check(land, what):
    over = []
    for seed in SEEDS:
        pairs = table(forts(land, seed=seed), what, grown=True)
        assert len(pairs) >= JUDGED, f"{land} {what} seed {seed}: only {len(pairs)} pairs to judge"
        print(f"{land} {what} seed {seed} largest likeness {pair_text(pairs[0])}", flush=True)
        over += [f"seed {seed} {pair_text(pair)}" for pair in pairs if pair[0] > MOST]
    assert not over, f"{land} {what} pairs over {MOST}\n" + "\n".join(over)


def check_for(land, what):
    def check_level():
        check(land, what)

    return check_level


for land in LANDS:
    for what in ("bedroom", "main"):
        test(f"{land} {what} plans differ across fort types")(check_for(land, what))


@test("Bedroom plans vary by seed and keep similar arm counts")
def check_seeds():
    first = forts("flat", days=YOUNG)
    second = forts("flat", seed=2, days=YOUNG)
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
    pairs = table(forts("flat", off="habits_on,wonder_on", days=YOUNG), "main")
    count = sum(score > MOST for score, _, _ in pairs)
    assert count >= 2, f"Flat main levels with habits and wonder off had {count} pairs over {MOST}, expected at least 2\n" + "\n".join(
        pair_text(pair) for pair in pairs
    )


if __name__ == "__main__":
    sys.exit(finish())
