"""(0.109.5) Did the ruler's dig slow the fort's? Like days against like days.

The bench of 24 Dec: 0.109.4 failed for "0.8 tiles a day beside the ruler's, 1.7 without". In 43 of the 71 days
beside it the fort had only a well's shaft open (one tile at a time, the rest held); in the other 28, beside his
tavern, of which no tile was dug, its dining hall got 58. fixtures/ruler_pace_runs.json: both runs' watch files.

    python tests/test_1095_ruler_pace.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "brain"), str(HERE)]
from harness import finish, test  # noqa: E402

import scenario_ruler as SRU  # noqa: E402

RUNS = json.loads((HERE / "fixtures" / "ruler_pace_runs.json").read_text(encoding="utf-8"))


def rows(run):
    return [{"tick": t, "open": [dict(zip(("id", "kind", "phase", "dug", "total", "ruler"), p)) for p in open_]} for t, open_ in run]


def made(beside, alone, kind="dining", days=20):
    """`days` with the ruler's hall open and `days` without; the fort's own dug at so many tiles a day."""
    out, dug = [], 0
    for day in range(2 * days + 1):
        his = [[2, "tavern", "dig", day, 900, True]] if day < days else []
        out.append([day * SRU.DAY, [[1, kind, "dig", dug, 900, False], *his]])
        dug += beside if day < days else alone
    return SRU.dig_words(SRU.pace(rows(out)))


@test("0.109.4's run: the fort's levels 2.1 tiles a day beside his, 3.6 without: not under half; the shaft is told, not judged")
def _():
    d = SRU.pace(rows(RUNS["0.109.4"]))
    assert (d["with"], d["without"], d["days_with"]) == (0.8, 1.7, 71.4), d         # as the bench said
    kept, words = SRU.dig_words(d)
    assert (d["levels"]["tiles_with"], d["levels"]["tiles_without"]) == (58, 221), d
    assert kept is True and "2.1 and 3.6 a day" in words and "too little to judge" in words, words


@test("0.109.3's run: 4.8 beside his, 4.2 without")
def _():
    kept, words = SRU.dig_words(SRU.pace(rows(RUNS["0.109.3"])))
    assert kept is True and "4.8 and 4.2 a day" in words, words


@test("a real slowdown is caught: a hall's, a shaft's, and a hall's that quick shaft days used to hide")
def _():
    for kind in ("dining", "well"):
        assert made(2, 6, kind)[0] is False and made(4, 6, kind)[0] is True, kind
    assert made(0, 1, "well")[0] is False
    hidden = []
    for day in range(121):                      # 0-20 his hall beside theirs, 20-40 theirs alone, 40-120 only a shaft
        hall = [1, "dining", "dig", min(day, 20) + 5 * max(0, day - 20), 101 + 19, False]
        his = [[2, "tavern", "dig", day, 900, True]] if day < 20 else []
        shaft = [[3, "well", "dig", 0, 59, False]] if day >= 40 else []
        hidden.append([day * SRU.DAY, [*([hall] if day < 40 else []), *his, *shaft]])
    d = SRU.pace(rows(hidden))
    assert d["with"] >= SRU.SLOWED * d["without"], d                   # (all days in one heap: passed)
    assert d["levels"]["with"] == 1.0 and SRU.dig_words(d)[0] is False, d


@test("a shaft of a few tiles in months is no measure; only that beside his: can't be told")
def _():
    d = SRU.pace(rows([[i * SRU.DAY, [[1, "well", "dig", i // 30, 59, False], *([[2, "tavern", "dig", i, 900, True]] if i < 25 else [])]]
                       for i in range(120)]))
    kept, words = SRU.dig_words(d)
    assert kept is None and "can't be told from this run alone" in words, words


if __name__ == "__main__":
    finish()
