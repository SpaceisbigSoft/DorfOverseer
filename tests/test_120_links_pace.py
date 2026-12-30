from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from unittest.mock import patch  # noqa: E402

import test_120_links_brain as B  # noqa: E402
import planner_hall_links as L  # noqa: E402
from planner_core_base import TICKS_PER_DAY, abs_tick  # noqa: E402


@test("starting a link sets both clocks from the new standing count")
def _():
    for n, numerator, denominator in ((1, 1, 1), (3, 1, 1), (4, 4, 3), (6, 2, 1), (9, 3, 1), (30, 5, 1)):
        s, m = B._report(), B._memory()
        s["links"]["open"] = n - 1
        L.note(s, m, {})
        now, book = abs_tick(s), m.ext["links"]
        assert book["standing"] == n - 1
        L.record(B.LINK, {"ok": True}, m, now)
        assert book["standing"] == n
        assert book["rest_until"] == now + 56 * TICKS_PER_DAY
        assert book["round_until"] == now + 56 * TICKS_PER_DAY * numerator // denominator
        assert type(book["round_until"]) is int


@test("a prayer fort asks for a second way at day 56 and rings at day 112")
def _():
    s, m = B._report(), B._memory()
    s["links"]["open"] = 5
    L.note(s, m, {})
    L.record(B.LINK, {"ok": True}, m, abs_tick(s))
    book = m.ext["links"]
    assert book["standing"] == 6
    round_until = abs_tick(B._after(s, 112))
    assert book["round_until"] == round_until

    with patch("planner_habits.parts", return_value=[("prayer", 1)]):
        assert B._proposals(B._after(s, 55), m) == []
        paced, = B._proposals(B._after(s, 56), m)
        assert paced.action["kinds"] == ["second"]
        assert paced.action["least"] == 8 and "first" not in paced.action
        assert paced.reason == "a second way where rooms hang on one crossing"

        s["links"]["open"] = 2
        L.note(B._after(s, 57), m, {})
        assert book["standing"] == 2 and book["round_until"] == round_until
        paced, = B._proposals(B._after(s, 111), m)
        assert paced.action["kinds"] == ["second"]
        full, = B._proposals(B._after(s, 112), m)
        assert full.action["kinds"] == B.KINDS
        assert full.action["first"] == "ring" and "least" not in full.action


@test("bad link reports preserve the standing count and pacing settings have minima")
def _():
    s, m = B._report(), B._memory()
    s["links"]["open"] = 6
    L.note(s, m, {"links_rest_free": 2, "links_rest_step": 0, "links_rest_most": 0})
    book = m.ext["links"]
    assert (book["rest_free"], book["rest_step"], book["rest_most"]) == (2, 1, 1)
    for report in ({}, {"links": []}, {"links": {"error": "unavailable", "open": 0}}, {"links": {"open": "unknown"}}):
        L.note(report, m, {})
        assert book["standing"] == 6
    s["links"]["open"] = 0
    L.note(s, m, {})
    assert book["standing"] == 0


@test("a second none doubles the rest and success resets the count")
def _():
    s, m = B._report(), B._memory()
    now, book = abs_tick(s), m.ext["links"]
    for count, days in ((1, 84), (2, 168)):
        L.record(B.LINK, {"none": True}, m, now)
        assert book["nones"] == count
        assert book["rest_until"] == now + days * TICKS_PER_DAY
        now = book["rest_until"]

    L.record(B.LINK, {"ok": True}, m, now)
    assert book["nones"] == 0
    now = book["rest_until"]
    L.record(B.LINK, {"none": True}, m, now)
    assert book["nones"] == 1
    assert book["rest_until"] == now + 84 * TICKS_PER_DAY


@test("a none during pacing caps its rest at the later of the round and normal rest deadlines")
def _():
    for none_day, end_day in ((110, 168), (140, 196)):
        s, m = B._report(), B._memory()
        s["links"]["open"] = 8
        L.note(s, m, {})
        L.record(B.LINK, {"ok": True}, m, abs_tick(s))
        book = m.ext["links"]
        round_until = abs_tick(B._after(s, 168))
        with patch("planner_habits.parts", return_value=[("prayer", 1)]):
            paced, = B._proposals(B._after(s, none_day), m)
            assert paced.action["kinds"] == ["second"]
            L.record(paced.action, {"none": True}, m, abs_tick(B._after(s, none_day)))
            assert book["round_until"] == round_until
            assert book["rest_until"] == abs_tick(B._after(s, end_day))
            assert B._proposals(B._after(s, end_day - 1), m) == []
            full, = B._proposals(B._after(s, end_day), m)
            assert full.action["first"] == "ring"


@test("shoulders are offered to every character and long ways depend on character and guard")
def _():
    s, m = B._report(), B._memory()
    for who, fortification, long in (("life", 0, True), ("war", 40, True), ("war", 0, False), ("solitude", 40, False)):
        with patch("planner_habits.parts", return_value=[(who, 1)]):
            traits = {"fortification": fortification}
            action = L.ask(s, m, {}, traits)
            assert action["shoulders"] is True
            assert ("long" in action) is long
            assert action.get("long", False) is long
            assert action.get("guard", False) is (fortification >= 40)

            plain = L.ask(s, m, {"links_long_on": False}, traits)
            assert plain == {key: value for key, value in action.items() if key not in ("shoulders", "long")}


@test("an old book still rests and then asks for rings")
def _():
    s, m = B._report(), B._memory()
    m.ext["links"] = {"rest_until": abs_tick(B._after(s, 56))}
    with patch("planner_habits.parts", return_value=[("prayer", 1)]):
        assert B._proposals(B._after(s, 55), m) == []
        p, = B._proposals(B._after(s, 56), m)
        assert p.action["kinds"] == B.KINDS
        assert p.action["first"] == "ring" and "least" not in p.action


@test("only a readable round clock within 1400 days paces an ask")
def _():
    s, m = B._report(), B._memory()
    now, book = abs_tick(s), m.ext["links"]
    with patch("planner_habits.parts", return_value=[("prayer", 1)]):
        assert L.ask(s, None, {}, {})["first"] == "ring"
        for until in (None, "unknown", now + 0.5, now, now + 1400 * TICKS_PER_DAY + 1):
            book["round_until"] = until
            assert L.ask(s, m, {}, {})["first"] == "ring"

        book["round_until"] = now + 1400 * TICKS_PER_DAY
        action = L.ask(s, m, {"links_paced_least": 11}, {})
        assert action["kinds"] == ["second"] and action["least"] == 11
        with patch("planner_hall_links.abs_tick", side_effect=RuntimeError):
            assert L.ask(s, m, {}, {})["first"] == "ring"


@test("a second way dug in the paced time leaves the rings' own day where it was")
def _():
    s, m = B._report(), B._memory()
    now, book = abs_tick(s), m.ext["links"]
    book["standing"] = 8
    L.record(B.LINK, {"ok": True}, m, now)
    rings = book["round_until"]
    assert rings == now + 168 * TICKS_PER_DAY
    for day in (56, 112):
        L.record(B.LINK, {"ok": True}, m, now + day * TICKS_PER_DAY)
        assert book["round_until"] == rings and book["rest_until"] == now + (day + 56) * TICKS_PER_DAY
    L.record(B.LINK, {"ok": True}, m, rings)
    assert book["round_until"] > rings


if __name__ == "__main__":
    sys.exit(finish())
