import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brain"))

import json

import war_events as war


def event(kind, tick, n=1, spot="", **extra):
    return {"k": kind, "t": tick, "spot": spot, "n": n, "why": "The fort took note", **extra}


def gate(x, **extra):
    return {"x": x, "y": -2, "z": 3, **extra}


def siege(rows=None, tick=100, **extra):
    return war.from_siege(rows, {"what": "siege_summary", **extra}, tick)


def test_siege_requires_army_summary_and_uses_end_tick():
    rows = [event("quiet", 30), event("thief", 10)]
    unchanged = siege(rows, what="ambush", days=21)
    assert unchanged == rows and unchanged is not rows
    assert siege(until=100, days=21)[0]["t"] == 100
    assert siege(until=80, days=21)[0]["t"] == 80
    for until in (None, {}, True, 99.5, 101):
        assert siege(until=until, days=21)[0]["t"] == 100
    assert siege(days=21)[0]["t"] == 100


def test_breach_open_uses_first_open_gate_with_most_threats():
    gates = [
        gate(1, closed=True, threats=20),
        gate(2, closed=False, threats=5),
        gate(3, threats=8),
        gate(4, closed=False, threats=8),
    ]
    rows = siege(breach={"n": 9, "most": 4, "shut": False}, gates=gates)
    assert rows == [dict(event("breach_open", 100, 4, "3,-2,3"), why="4 got in by a way that stood open")]
    assert siege(breach={"most": 4, "shut": 1}, gates=[gates[0]])[0]["spot"] == ""
    assert siege(breach={"most": 4}, gates=[gate(1, threats=False)])[0]["spot"] == ""


def test_breach_dug_has_no_spot():
    rows = siege(breach={"n": 9, "most": 4, "shut": True}, gates=[gate(2, threats=20)])
    assert rows == [dict(event("breach_dug", 100, 4), why="4 got in though every gate was shut")]


def test_gate_deaths_require_three_and_keep_worst_two():
    rows = siege(gates=[gate(1, deaths=2), gate(2, deaths=3)])
    assert rows == [dict(event("gate_dead", 100, 3, "2,-2,3"), why="3 of ours fell at the gate at x2 y-2")]
    gates = [
        gate(1, deaths=3),
        gate(2, deaths=4),
        gate(3, deaths=7),
        gate(4, deaths=4),
        {"x": True, "y": 0, "z": 0, "deaths": 99},
    ]
    assert [(row["spot"], row["n"]) for row in siege(gates=gates)] == [("3,-2,3", 7), ("2,-2,3", 4)]


def test_long_siege_requires_twenty_one_days_and_counts_whole_days():
    for days in (20, 20.99, True, float("inf"), float("nan")):
        assert siege(days=days) == []
    for days in (21, 21.75):
        assert siege(days=days) == [dict(event("long_siege", 100, 21), why="shut in with an army outside for 21 days")]


def test_victory_requires_enough_invaders_and_kills_few_losses_and_no_breach():
    assert siege(invaders=20, kills=14, deaths=2) == [
        dict(event("victory", 100, 14), why="14 of 20 invaders killed and 2 of ours lost")
    ]
    assert siege(invaders=19, kills=19, deaths=0) == []
    assert siege(invaders=20, kills=13, deaths=0) == []
    assert siege(invaders=20, kills=14, deaths=3) == []
    assert siege(invaders=20, kills=14, deaths=True) == []
    assert siege(invaders=20, kills=14) == []
    rows = siege(invaders=20, kills=14, deaths=0, breach={"most": 1, "shut": True})
    assert [row["k"] for row in rows] == ["breach_dug"]


def test_one_siege_can_give_several_events_and_is_safe_to_repeat():
    summary = {"until": 60, "breach": {"most": 2}, "gates": [gate(1, deaths=4, threats=2)], "days": 21}
    before = json.loads(json.dumps(summary))
    rows = siege(**summary)
    assert [(row["k"], row["t"], row["spot"]) for row in rows] == [
        ("breach_open", 60, "1,-2,3"), ("gate_dead", 60, "1,-2,3"), ("long_siege", 60, "")
    ]
    repeated = siege(rows, **summary)
    assert repeated == rows and repeated is not rows
    assert summary == before


def test_inside_thief_and_flyer_use_names_and_flyer_position():
    threats = [
        {"id": 1, "thief": True, "name": "Outside"},
        {"id": 2, "thief": "snatcher", "name": "Urist", "pos": gate(8)},
        {"id": 3, "flier": 1, "pos": gate(9)},
        {"id": 4, "thief": True, "name": "Second thief"},
    ]
    before = json.loads(json.dumps(threats))
    inside = [2, 3, 4]
    assert war.from_rows([], threats, inside, 10) == [
        dict(event("flyer", 10), why="a flyer flew into the fort"),
        dict(event("thief", 10), why="Urist got into the fort"),
    ]
    assert threats == before and inside == [2, 3, 4]


def test_thief_and_flyer_cooldowns_use_newest_event_and_count_answers():
    day = war.DAY
    threats = [{"id": 1, "thief": True, "flier": True}]
    rows = [event("thief", 30 * day, done=30 * day, part="guard"), event("thief", 0), event("flyer", 29 * day)]
    before = json.loads(json.dumps(rows))
    assert war.from_rows(rows, threats, [1], 56 * day) == rows
    at_27 = war.from_rows(rows, threats, [1], 57 * day)
    assert at_27[-1] == dict(event("flyer", 57 * day), why="a flyer flew into the fort")
    assert sum(row["k"] == "thief" for row in at_27) == 2
    at_28 = war.from_rows(at_27, threats, [1], 58 * day)
    assert at_28[-1] == dict(event("thief", 58 * day), why="a thief got into the fort")
    assert sum(row["k"] == "flyer" for row in at_28) == 2
    assert rows == before


def test_quiet_uses_later_year_and_five_year_cooldown():
    year = war.YEAR
    assert war.from_peace([], 8, 6, 12, 12 * year) == []
    assert war.from_peace([], 6, 8, 12, 12 * year) == []
    assert war.from_peace([], None, 8, 12, 12 * year) == []
    for last in (None, 6, 8):
        assert war.from_peace([], last, 8, 13, 13 * year) == [
            dict(event("quiet", 13 * year, 5), why="5 years without a siege")
        ]
    rows = [event("quiet", 13 * year, done=13 * year, part="patrol")]
    assert war.from_peace(rows, 8, 6, 18, 18 * year - 1) == rows
    assert war.from_peace(rows, 8, 6, 18, 18 * year)[-1] == (
        dict(event("quiet", 18 * year, 10), why="10 years without a siege")
    )


def test_add_discards_broken_rows_and_keeps_first_copy_of_each_identity():
    saved = event("gate_dead", 20, 3, "1,2,3", done=21, part="gate")
    wrong = [None, [], {}, {"k": [], "t": 1}, {"k": "unknown", "t": 1}, {"k": "quiet", "t": True}]
    new = [event("gate_dead", 20, 8, "1,2,3"), event("gate_dead", 20, 4, "4,5,6"), event("thief", 19)]
    rows = [saved, *wrong]
    before = json.loads(json.dumps([rows, new]))
    assert war.add(rows, new) == [new[2], saved, new[1]]
    assert [rows, new] == before


def test_add_caps_rows_by_removing_oldest_answered_then_oldest_unanswered():
    rows = [event("thief", tick) for tick in range(war.MOST - 1)]
    rows += [event("thief", 40, done=60), event("thief", 41, done=50)]
    assert len(war.add(rows, [])) == war.MOST
    assert [row["t"] for row in war.add(rows, [])] == [*range(war.MOST - 1), 41]
    result = war.add(rows, [event("thief", 42), event("thief", 43)])
    assert len(result) == war.MOST
    assert [row["t"] for row in result] == [*range(1, war.MOST - 1), 42, 43]


def test_open_rows_filters_by_age_and_answer_and_orders_by_kind_count_and_tick():
    tick = 3 * war.YEAR
    first = tick - 2 * war.YEAR
    kinds = ("breach_open", "breach_dug", "gate_dead", "long_siege", "flyer", "thief", "victory", "quiet")
    ordered = [event(kind, first) for kind in kinds]
    big = event("gate_dead", first + 1, 4)
    bigger = event("gate_dead", first, 5)
    newer = event("gate_dead", tick, 4)
    bad_count = event("gate_dead", tick, True, "8,0,0", done=False)
    rows = ordered[::-1] + [
        big, bigger, newer, bad_count, event("thief", tick + 1), event("thief", first - 1),
        event("thief", tick, done=0), None,
    ]
    assert war.open_rows(rows, tick) == [*ordered[:2], bigger, newer, big, ordered[2], bad_count, *ordered[3:]]


def test_answer_and_rewind_after_json_round_trip():
    first = event("gate_dead", 10, 3, "1,2,3")
    other = event("gate_dead", 10, 4, "2,2,3")
    previous = event("victory", 9, 20, done=12, part="patrol")
    future = event("flyer", 13)
    rows = [first, other, previous, future]
    before = json.loads(json.dumps(rows))
    marked = war.answered(rows, {"k": "gate_dead", "t": 10, "spot": "1,2,3"}, "gate", 13)
    assert marked == [dict(first, done=13, part="gate"), other, previous, future]
    assert rows == before
    loaded = json.loads(json.dumps(marked))
    assert loaded == marked
    assert war.drop_future(loaded, 13) == marked
    assert war.drop_future(loaded, 12) == [first, other, previous]
    assert loaded == marked


def test_missing_and_wrong_types_count_as_absent():
    for rows in (None, {}, "rows", True):
        assert war.add(rows, rows) == []
        assert war.from_siege(rows, None, 0) == []
        assert war.from_rows(rows, {}, {}, 0) == []
        assert war.from_peace(rows, None, None, 0, 0) == []
        assert war.open_rows(rows, 0) == []
        assert war.answered(rows, {}, "gate", 0) == []
        assert war.drop_future(rows, 0) == []
    assert siege(days=[], gates=[None, {}, gate(1, deaths="3")], breach={"most": []}) == []
    rows = [event("quiet", 0)]
    for result in (
        war.from_siege(rows, {"what": "siege_summary", "days": 21}, True),
        war.from_rows(rows, [{"id": 1, "thief": True}], [1], None),
        war.from_peace(rows, None, 0, "5", 1),
        war.answered(rows, rows[0], [], 1),
        war.drop_future(rows, "0"),
    ):
        assert result == rows and result is not rows
    assert war.open_rows(rows, None) == []
    threats = [None, {}, {"id": [], "thief": True}, {"id": True, "thief": True}, {"id": 1, "thief": True}]
    assert war.from_rows([], threats, [[], True], 0) == []


def test_event_sentence_length_and_punctuation():
    threat = {"id": 1, "flier": True, "name": ("A. flyer!\n" * 30), "pos": {"x": 1, "y": True, "z": 3}}
    row = war.from_rows([], [threat], [1], 0)[0]
    assert row["spot"] == ""
    assert row["why"].startswith("A flyer ")
    assert row["why"].endswith(" flew into the fort")
    assert len(row["why"]) < 120 and not any(char in row["why"] for char in ".!?\n")
    assert len(siege(days=10**130)[0]["why"]) < 120


if __name__ == "__main__":
    fns = [fn for name, fn in sorted(globals().copy().items()) if name.startswith("test_") and callable(fn)]
    for fn in fns:
        fn()
    print(f"{len(fns)} passed, 0 failed")
