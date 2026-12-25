"""(0.110, 4.5) Quiet notes (brain/quiet_notes.py): the 34 Needs you and fort A's note
lines of the night of 24 December.

    python tests/test_110_story_notes.py
"""

from __future__ import annotations

import gzip
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import quiet_notes as Q  # noqa: E402

LOG = json.loads(gzip.decompress((ROOT / "tests/fixtures/f110/night-notes.json.gz").read_bytes()))


@test("fort A, three years: under 300 lines a year, 1,800 to 2,500 before")
def _():
    seen: dict = {}
    n: dict = {}
    for day, note in LOG["notes"]["A"]:
        if Q.fresh("A", [note], day, seen):
            n[day // 336] = n.get(day // 336, 0) + 1
    assert all(v < 300 for v in n.values()) and len(n) == 3, n


@test("two raving dwarves: one line each a year, wherever they wander")
def _():
    lines = [x for x in LOG["notes"]["A"] if "stark raving mad" in x[1]]
    assert len(lines) > 300
    seen: dict = {}
    said = [x for x in lines if Q.fresh("A", [x[1]], x[0], seen)]
    assert len(said) <= 6 and len({x[1].split(" ")[0] for x in said}) == 2, said


@test("standing: once; gone half a year and back: new; an older save: new; a failing rule is not quiet's to hold")
def _():
    seen: dict = {}
    a, b = "miasma on 4 tile(s) indoors, 4 where the dwarves live", "miasma on 9 tile(s) indoors, 2 where the dwarves live"
    assert Q.fresh("k", [a], 1000, seen) == [a]
    assert not Q.fresh("k", [b], 1001, seen)
    assert Q.fresh("other", [a], 1001, seen) == [a]
    for d in range(1002, 1330):
        assert not Q.fresh("k", [a], d, seen), d
    assert Q.fresh("k", [b], 1000 + Q.REMIND_DAYS, seen) == [b]
    assert Q.fresh("k", [a], 1000 + Q.REMIND_DAYS + Q.AGAIN_DAYS, seen) == [a]
    assert Q.fresh("k", [a], 900, seen) == [a]
    assert Q.loud("rule homes failed (KeyError: 'x')") and not Q.fresh("k", ["rule homes failed (KeyError: 'x')"], 901, seen)


@test("different matters stay apart: two dwarves dying, two raids, two hunts")
def _():
    for a, b in (('Urist Ab "X", Miner has gone stark raving mad: insane', 'Kib Ab "Y", Miner has gone stark raving mad: insane'),
                 ("raids: Hatchetblood (fortress): too strong", "raids: Tonedbraided (town): too strong"),
                 ("soldiers lack greaves: waiting for 3 bars", "soldiers lack helms: waiting for 3 bars")):
        assert Q.matter(a) != Q.matter(b), a
    assert Q.matter('Urist Ab "X", Miner has gone stark raving mad (in the hall): insane for good') == Q.matter(
        'Urist Ab "X", Miner has gone stark raving mad: insane for good')


@test("Needs you: of the night's 34, the five he can do something about")
def _():
    todo, own = Q.his(LOG["needs_you"])
    assert len(LOG["needs_you"]) == 34 and len(todo) == 5 and len(own) == 29, (len(todo), todo)
    assert all("mood waits for" in t or "meeting screen" in t or "up a tree" in t for t in todo)


@test("every change of words still goes to the fort's notes.log, once")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / "f"
        Q.SEEN.clear(), Q._FULL.clear()
        assert Q.printed(d, "k", ["the alarm is up: 3 near"], 5, "5 Granite") == ["the alarm is up: 3 near"]
        assert Q.printed(d, "k", ["the alarm is up: 4 near"], 6, "6 Granite") == []
        assert Q.printed(d, "k", ["the alarm is up: 4 near, one inside"], 7, "7 Granite") == []
        assert (d / "notes.log").read_text(encoding="utf-8").count("\n") == 2
        assert Q.printed(None, "k", ["x y z of no folder"], 7, "7 Granite")


if __name__ == "__main__":
    finish()
