"""(0.118 four) The bench's `found` over four years: played whole, told whole, and not void over a blink.

    python tests/test_118_four_long_run.py
"""
from __future__ import annotations

import os
import sys

os.environ["DFAI_BENCH_YEARS"] = "4"

from harness import ROOT, finish, test  # noqa: E402

sys.path[:0] = [str(ROOT / "brain")]
import scenario_bench as B  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_found as FO  # noqa: E402

DAY, ZERO = 1200, 250 * 403200 + 15000
SC = FO.SCENARIOS["found"]


def facts(day, folk):
    t = ZERO + int(day * DAY)
    return {"ok": True, "year": t // 403200, "tick": t % 403200, "halted": False, "paused": False, "citizens": list(folk),
            "soldiers": [], "dangers": [], "outside": []}


def track(day, folk, step=2):
    tr = SD.Track(SC, None, facts(0, folk))
    d = 0
    while d < day:
        d = min(day, d + step)
        tr.update(facts(d, folk))
    return tr


def evidence(day):
    good = FO.fake_rows(True, False, ZERO, ZERO + int(day * DAY))
    good[0]["f"].update(dict.fromkeys(("stairs", "shops", "beds", "depot", "goods"), False))
    return {"cycles": 900, "errors": 0, "restarts": 0, "first": {"start": good[0], "good": good, "blind": 0, "unread": None}}


def die(tr, ids):
    tr.fates([{"id": i, "dead": True, "name": f"d{i}", "cause": "OLD_AGE"} for i in ids])


@test("1,348 days; four years without trouble pass, and each year is told")
def _():
    assert SC["days"] == 1348 and SC["rule"]["deaths_max"] == 16
    out, words = SD.judge(track(1348, range(30)), evidence(1348), True)
    assert out == "pass", words
    assert [w[:7] for w in words if w.startswith("year ")] == ["year 1:", "year 2:", "year 3:", "year 4:", "year 5:"][:len([w for w in words if w.startswith("year ")])]
    assert sum(w.startswith("year ") for w in words) >= 4, words


@test("the 17th death on day 800 does not end the run; at the end it fails it, with what was reached")
def _():
    tr = track(800, range(60))
    die(tr, range(17))
    tr.last = facts(800, range(17, 60))
    assert SD.judge(tr, evidence(800), False) is None
    out, words = SD.judge(tr, evidence(1348), True)
    assert out == "fail" and words[0].startswith("17 citizens died") and "until day" in words[1], words


@test("a fort of ten that died out is a fail at once, not a game that stood still; one on a mission: not yet")
def _():
    tr = track(500, range(10))
    die(tr, range(10))
    tr.last = facts(500, [])
    out, words = SD.judge(tr, evidence(500), False)
    assert out == "fail" and "nobody is left" in words[0], words
    tr = track(500, range(10))
    die(tr, range(9))
    tr.fates([{"id": 9, "found": True, "away": True}])
    tr.last = facts(500, [])
    assert SD.judge(tr, evidence(500), False) is None


@test("one lost from sight, or five days without an answer in four years, voids nothing; twenty lost do")
def _():
    tr = track(1348, range(60), step=5)
    tr.unknown = {3}
    out, words = SD.judge(tr, evidence(1348), True)
    assert out == "pass" and any("vanished" in w for w in words), words
    tr.unknown = set(range(20))
    assert SD.judge(tr, evidence(1348), True)[0] == "void"


@test("a hung overseer is replaced by its keeper (600 s) before the bench gives the run up")
def _():
    import keeper
    assert SC["stand_s"] > keeper.STALE_S + 120 and SC["stand_s"] > B.STAND_S


@test("broken off in the third year: what was seen till then is told; an unreadable log costs nothing")
def _():
    words = FO.so_far(evidence(900)["first"])
    assert len(words) == 1 and words[0].startswith("until day 89") and "year 3:" in words[0], words
    assert FO.so_far(None) == [] and FO.so_far({"good": [{}, {}], "start": {}}) == []


finish()
