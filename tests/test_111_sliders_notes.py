"""(0.111, 4.5) Quiet notes over a restart (brain/quiet_notes.py): the first game of 0.110 said 47 of its 171 notes twice.

    python tests/test_111_sliders_notes.py
"""

from __future__ import annotations

import gzip
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import quiet_notes as Q  # noqa: E402

LOG = json.loads(gzip.decompress((ROOT / "tests/fixtures/f110/night-notes.json.gz").read_bytes()))


def again():
    """The overseer is started again: the process knows nothing."""
    for d in (Q.SEEN, Q._FULL, Q._SAVED):
        d.clear()


@test("started again: what stood is not said again, what is new is; a broken book is an empty one")
def _():
    a, b = "miasma on 4 tile(s) indoors, 4 where the dwarves live", "no soap for the hospital (wounds get infected)"
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / "f"
        again()
        assert Q.printed(d, "k", [a], 1000, "x") == [a]
        again()
        assert Q.printed(d, "k", [a, b], 1001, "x") == [b]
        for day in range(1002, 1100):
            assert Q.printed(d, "k", [a, b], day, "x") == []
        again()
        assert Q.printed(d, "k", [a], 1100, "x") == [], "seen lately though nothing new was said for 98 days"
        for bad in ("", "[]", '{"a": 1, "b": ["x", 2], "c": [true, 1]}'):
            (d / Q.BOOK).write_text(bad, encoding="utf-8")
            again()
            assert Q.printed(d, "k", [a], 1101, "x") == [a], bad


@test("a crash's autosave some days back makes nothing new; a save a year older does; the reminder still comes")
def _():
    a, seen = "miasma on 4 tile(s) indoors", {}
    assert Q.fresh("k", [a], 1000, seen) == [a]
    assert Q.fresh("k", [a], 1010, seen) == [] and Q.fresh("k", [a], 1004, seen) == []
    assert not any(Q.fresh("k", [a], d, seen) for d in range(1005, 1000 + Q.REMIND_DAYS))
    assert Q.fresh("k", [a], 1000 + Q.REMIND_DAYS, seen) == [a]
    assert Q.fresh("k", [a], 900, seen) == [a]


@test("the AI's own workings go to notes.log alone; a failing rule and a danger do not")
def _():
    own = ["held: mansion begin: no table and chair in store for it x3",
           "staff: staff location refused 3 times in a row for the same reason (nobody free to take the post): asked again in 1 day(s)",
           "the messenger is away to Bakerpaths (Make contact): one mission at a time",
           "a site waits for Make contact, but not while a threat is near",
           "floor 3 (elevation 41) has no more room for the defence: the next defence level goes to another floor"]
    told = ["no soap for the hospital (wounds get infected)", "held below by the seal alone (995 day(s))",
            "World screen: raid \"Findkiss\" stopped at intent (open ok)", "the mission to pillage \"Amusedtalk\" came back"]
    with tempfile.TemporaryDirectory() as tmp:
        again()
        assert Q.printed(Path(tmp), "k", own + told, 5, "x") == told
        assert (Path(tmp) / "notes.log").read_text(encoding="utf-8").count("\n") == len(own + told)
    assert Q.loud("rule homes failed (KeyError: 'x')") and Q.loud("quiet rule: x")


@test("one dwarf's thirst or madness is one matter, whichever of four rules speaks; two dwarves are two")
def _():
    kol = ['Kol Letmosisul "Cobaltfaith", Surgeon at x79 y166 z167 is dehydrated in bed, can\'t stand to walk to a drink',
           'Kol Letmosisul "Cobaltfaith", Surgeon thirsty (51540, dehydrated) at x130 y155 z169: a patient',
           '1 patient(s) unconscious in bed and close to dying: Kol Letmosisul "Cobaltfaith", Surgeon (thirst 51540, hunger 23032)',
           '0 dwarves are starving and 1 parched (Kol Letmosisul "Cobaltfaith", Surgeon): the AI\'s food and drink rules keep the stocks up']
    assert len({Q.matter(x) for x in kol}) == 1
    mad = ['Zasit Dolekònul "Cometmirrored", Planter has gone stark raving mad: insane for good',
           'Zasit Dolekònul "Cometmirrored", Planter thirsty (26161) at x93 y149 z169: insane: they don\'t drink']
    assert len({Q.matter(x) for x in mad}) == 1 and Q.matter(mad[0]) != Q.matter(kol[0])
    assert Q.matter(kol[1]) != Q.matter(kol[1].replace("Kol Letmosisul", "Kel Lunoslan"))


@test("Needs you: a lever's link the AI cancels and asks again itself is its own work")
def _():
    t = "lever 517's link job to the hatch 511 was suspended again for 14 days: the AI cancels the job (the lever is free again) and asks for the link again in 14 days; look at the way from the lever to that gate"
    assert Q.his([t]) == ([], [t])


@test("fort A's three years with a start every 40 days: under 300 lines a year")
def _():
    n: dict = {}
    with tempfile.TemporaryDirectory() as tmp:
        again()
        began = None
        for day, note in LOG["notes"]["A"]:
            if began is None or day - began >= 40:
                Q.SEEN.clear()
                Q._SAVED.clear()
                began = day
            Q.load(Path(tmp), "A")
            new = [x for x in Q.fresh("A", [note], day) if not Q.OWN_WORK.search(x)]
            Q.save(Path(tmp), "A", day, bool(new))
            n[day // 336] = n.get(day // 336, 0) + len(new)
    assert len(n) == 3 and all(v < 230 for v in n.values()), n


@test("switched off: 0.110's words, no book, a day back is an older save")
def _():
    from planner_core import PLANNER_CONFIG
    a = "held: mansion begin: no table and chair in store for it x3"
    with tempfile.TemporaryDirectory() as tmp, patch.dict(PLANNER_CONFIG, {"saga_notes_book_on": False}):
        again()
        assert Q.printed(Path(tmp), "k", [a], 5, "x") == [a] and not (Path(tmp) / Q.BOOK).exists()
        assert Q.printed(Path(tmp), "k", [a], 4, "x") == [a] and not Q.matter('Kol Let "X", Surgeon thirsty (5)').startswith("thirst ")


if __name__ == "__main__":
    finish()
