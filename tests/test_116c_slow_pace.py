"""(0.116) A slow run: the machine (every timer of the game's side alike), our code (a section alone) or DF itself.

The game of 0.115: the six dangers cost 1,181 AI seconds a game year against 622; every watch and section took twice its time
from the first report to the last (military 82 ms a report against 42, berserk 1.19 ms a look against 0.55), and the same save
under the same code was quick again two minutes later."""

from __future__ import annotations

import sys
from pathlib import Path

from harness import finish, test

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "brain")]
import perf  # noqa: E402
import read_game as R  # noqa: E402

SECTIONS = {"military": 42.0, "deep": 38.0, "env_hazards": 32.0, "missions": 75.0}
WATCHES = {"berserk": 0.55, "moon_cells": 2.5, "well_digs": 2.1, "arrivals": 0.95}


def played(n=8, pop=95, pace=lambda i: 1.0, fps=lambda i: 100, yard=None, **dearer):
    rows, ms = [], dict.fromkeys(WATCHES, 0.0)
    for i in range(n):
        f = pace(i)
        for k, v in WATCHES.items():
            ms[k] += 50 * v * f
        rows.append({"time": f"2026-12-26T03:{i:02d}:00", "days": 1.0, "ai_ms": 1500.0 * f, "pop": pop, "fps": fps(i), "cap": 100.0, "day": 1, "full": 0, "pulse": 0,
                     "sections": [[k, v * f * dearer.get(k, 1)] for k, v in SECTIONS.items()], **({"yard_ms": yard * f} if yard else {}),
                     "watches": {"top": [{"name": k, "ms": ms[k], "n": 50 * (i + 1)} for k in WATCHES]}})
    return rows


@test("every timer twice as slow is the machine: from when to when, and what the run costs at the usual pace")
def _():
    p = R.paces({"a": played(pace=lambda i: 2.0, yard=0.4), "b": played(yard=0.4), "c": played(yard=0.4)})
    a = p["a"]
    assert a["machine"] == [["03:00", "03:07", 8]] and a["machine_pace"] == 2.0 and a["yardstick"] == 2.0 and a["s_a_year_usual"] == 504, a
    assert not a["alone"] and not a["game"], a
    assert "THE MACHINE was slow 03:00-03:07" in R.pace_words(a) and R.pace_words(p["b"]) == "", p["b"]


@test("slow for some minutes alone: those minutes; a row or two is no stretch")
def _():
    p = R.paces({"a": played(12, pace=lambda i: 1.9 if 4 <= i < 9 else 1.0), "b": played(), "c": played(pace=lambda i: 2.0 if i == 3 else 1.0)})
    assert p["a"]["machine"] == [["03:04", "03:08", 5]] and p["c"]["machine"] == [], p


@test("one section four times dearer is ours: named, and the machine not blamed")
def _():
    p = R.paces({"a": played(missions=4), "b": played(), "c": played()})["a"]
    assert p["machine"] == [] and p["alone"] == [["missions", 225]], p
    assert R.pace_words(p) == "slower alone, ms a day over the usual: missions 225", p


@test("both at once: the machine's part is taken off before a section is named")
def _():
    p = R.paces({"a": played(pace=lambda i: 2.0, missions=4), "b": played(), "c": played()})["a"]
    assert p["machine_pace"] == 2.0 and p["alone"] == [["missions", 225]], p


@test("a low FPS with our timers as usual is the game's own time")
def _():
    p = R.paces({"a": played(fps=lambda i: 44 if i < 5 else 100), "b": played()})["a"]
    assert p["game"] == [["03:00", "03:04", 5]] and not p["machine"], p


@test("only forts of like size are set beside each other; with none, it says it doesn't know; old and broken rows do no harm")
def _():
    p = R.paces({"a": played(pop=95), "b": played(pop=7, pace=lambda i: 0.3)})
    assert p["a"]["compared"] == 0 and "not known" in R.pace_words(p["a"]), p
    p = R.paces({"old": [{"days": 1.0, "ai_ms": 5}], "odd": [{"days": 1.0, "ai_ms": 5, "watches": [], "sections": [["x"], None], "fps": None, "pop": None}], "none": []})
    assert all(R.pace_words(q) == "" for q in p.values()), p


@test("each perf row has the yardstick: fixed work, a few ms at most")
def _():
    m = perf.Meter(write=False, clock=iter(range(0, 100, 10)).__next__)
    m.note("k", 0, 0.0)
    row = m.note("k", 1200, 900.0, 2)
    assert isinstance(row["yard_ms"], float) and 0 < row["yard_ms"] < 100, row


if __name__ == "__main__":
    sys.exit(finish())
