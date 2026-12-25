import json
import math
import random
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brain"))

import ruler_lease as ruler

D = ruler.DAY
Y = ruler.YEAR
CFG = {"ruler_max_open": 4}


def row(row_id="hall:great", **changes):
    value = {
        "id": row_id, "kind": "hall", "title": "A great hall",
        "cost": {"labour": 3, "stone": 120, "wood": 1, "days": 120},
        "blockers": [], "levers": ["build:" + row_id], "measure": row_id, "now_value": 0,
        "target": 10, "deadline_days": 120, "stop_if": [], "repeat": False,
        "past": {"tries": 0, "met": 0}, "why_now": "The dwarves need a hall.",
        "params": {"stone": ["granite"], "depth": [1, 2], "layout": [{"side": "east"}]},
    }
    value.update(changes)
    return value


def open_at(state, offer=None, at=0, **config):
    return ruler.open_lease(
        state, row() if offer is None else offer,
        {"name": "The Granite Hall", "why": "Room for the fort", "params": {"stone": "granite"}},
        at, "scripted", config,
    )


def observe(state, reading, tick, flags=None, cfg=None):
    return ruler.step(state, {"hall:great": reading}, flags, tick, cfg)


def closed(events):
    return [event["row"] for event in events if event["event"] == "closed"]


def check_days(events):
    return [event["day"] for event in events if event["event"] == "check"]


def encoded(state):
    return json.dumps(state, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def retained(row_id, lease_id=1, **changes):
    entry = {
        "id": lease_id, "row": row_id, "name": "Previous hall", "opened": 0, "closed": 10 * D,
        "from": 0, "to": 10, "got": 4, "result": "missed", "why": "Short of the target", "did": 2,
    }
    entry.update(changes)
    return entry


def agenda(row_id):
    return {"row": row_id, "name": "Next hall", "why": "More space", "params": {}}


def test_book_installs_v2_and_preserves_other_extension_data():
    ext = {"friend": ["kept"], "ruler": {"v": True, "ledger": None, "next": -3}}
    original = ext["ruler"]
    state = ruler.book(ext)
    assert state is original and ext["ruler"] is state
    assert ext["friend"] == ["kept"]
    assert state == {
        "v": 2, "next": 1, "leases": [], "agenda": [], "decrees": [], "stance": None, "ledger": [],
        "locked": {}, "streaks": {}, "done": [], "counts": {}, "charter": None, "plan": None,
        "scars": [], "turns": {}, "pending": None,
    }
    assert ruler.book(None) == state
    assert ruler.book({"ruler": []}) == state
    assert ruler.trim(state) == []


def test_junk_in_each_saved_field_is_dropped():
    bad = float("nan")
    raw = {
        "v": bad, "next": True, "leases": [bad, {}, {"id": True}],
        "agenda": [bad, {"row": False}, {"row": "valid", "name": 1, "why": False, "params": {"x": bad}}],
        "decrees": [2, {"id": False}, {"id": "d", "kind": "name", "at": 4, "seen": True, "what": bad}],
        "stance": {"name": [], "until": True},
        "ledger": [
            {"id": 1, "row": "bad", "opened": False},
            retained("old", 8, name=[], got=bad, why={}, did=True),
        ],
        "locked": {"wrong time": [True, 60], "wrong days": [4, bad], "right": [9, 60], "shape": 4},
        "streaks": {"wrong": True, "negative": -1, "right": 2},
        "done": [False, "\ud800", "done", "done"],
        "counts": {"short": [2], "right": [True, 3], "old": [4, bad]},
        "charter": {
            "ambition": [False, "Grow"], "obsession": bad, "taboo": [],
            "danger": {}, "grammar": {"shape": "square", "stone": False, "other": "x"},
            "voice": "\ud800Quiet", "stance": True, "plan": [False, "hall"],
        },
        "plan": ["valid", "valid", False],
        "scars": [None, " \ud800Old\nscar", "a" * 80],
        "turns": {"council": True, "founding": 0, "other": 4},
        "pending": {"ticket": {"bad": bad}, "kind": "council", "asked": 2, "run": "test", "rows": [True]},
        "_tick": bad, "_wait": {"valid": True}, "wish": False, "extra": "drop",
    }
    state = ruler.book({"ruler": raw})
    assert state["v"] == 2 and state["next"] == 9 and state["leases"] == []
    assert state["agenda"] == [{"row": "valid", "name": "", "why": "", "params": {}}]
    assert state["decrees"] == [{"id": "d", "kind": "name", "at": 4, "seen": None, "what": ""}]
    assert state["stance"] is None
    assert state["ledger"] == [retained("old", 8, name="", got=None, why="", did=0)]
    assert state["locked"] == {"right": [9, 60]} and state["streaks"] == {"right": 2}
    assert state["done"] == ["done"] and state["counts"] == {"right": [3, 3], "old": [4, 0]}
    assert state["charter"] == {
        "ambition": ["Grow"], "voice": "Quiet", "grammar": {"shape": "square"}, "plan": ["hall"],
    }
    assert state["plan"] == ["valid"] and state["scars"] == [" Oldscar", "a" * 60]
    assert state["turns"] == {"founding": 0} and state["pending"] is None
    assert not {"extra", "wish", "_tick", "_wait"}.intersection(state)
    assert json.loads(encoded(state)) == state


def test_junk_in_each_lease_and_ledger_field():
    state = ruler.book({})
    entry = open_at(state)
    raw = entry.copy()
    for key in ("id", "row", "kind", "measure", "start", "target", "opened", "deadline", "state"):
        candidate = dict(raw, **{key: True})
        assert ruler.book({"ruler": {"leases": [candidate]}})["leases"] == []
    for key in ("id", "row", "opened", "closed", "from", "to", "result"):
        candidate = retained("past", **{key: True}) if key != "row" else dict(retained("past"), row=True)
        assert ruler.book({"ruler": {"ledger": [candidate]}})["ledger"] == []

    entry.update(
        title=True, name=[], why={}, levers=[False, "build:a", "build:a"], stop_if=["bad", "food_low", []],
        params={"x": float("inf"), "y": [1, float("nan")], "z": "good"}, since=True, held_ticks=True,
        checks=[True, float("nan"), 4, 5], last=float("inf"), met_since=[], blind_since=True,
        repeat=1, by=1, did=True,
    )
    ruler.book({"ruler": state})
    assert state["leases"][0] is entry
    assert entry["title"] == entry["name"] == entry["why"] == ""
    assert entry["levers"] == ["build:a"] and entry["stop_if"] == ["food_low"]
    assert entry["params"] == {"z": "good"} and entry["checks"] == [None, None, 4]
    assert entry["held_ticks"] == 0 and entry["did"] == 0
    assert all(entry[key] is None for key in ("since", "last", "met_since", "blind_since"))
    assert entry["repeat"] is False and entry["by"] == "scripted"


def test_open_admission_and_no_mutation_on_queries():
    state = ruler.book({})
    original = encoded(state)
    for changes in (
        {"id": False}, {"kind": []}, {"measure": ""}, {"now_value": None}, {"now_value": True},
        {"now_value": float("nan")}, {"target": float("inf")}, {"target": 0}, {"blockers": ["No space"]},
        {"deadline_days": True}, {"deadline_days": 4}, {"deadline_days": 701}, {"stop_if": ["unknown"]},
        {"stop_if": ["food_low", None]}, {"stop_if": "food_low"},
    ):
        assert not ruler.can_open(state, row(**changes), 0, None)[0], changes
    assert encoded(state) == original
    assert ruler.can_open(state, row(deadline_days=5), 0, {})[0]
    assert ruler.can_open(state, row(deadline_days=700), 0, {})[0]
    assert not ruler.can_open(state, row(), 0, {"ruler_max_open": 0})[0]
    assert ruler.can_open(state, row(), 0, {"ruler_max_open": True})[0]
    first = open_at(state)
    assert not ruler.can_open(state, row("other"), 0, {})[0]
    assert not ruler.can_open(state, row("other", levers=first["levers"]), 0, CFG)[0]
    assert ruler.can_open(state, row("other"), 0, CFG)[0]
    second = open_at(state, row("other"), **CFG)
    assert ruler.held(state) == {"build:hall:great": first, "build:other": second}
    ruler.suspend(state, D)
    assert ruler.held(state) == {}
    assert ruler.can_open(state, row("third"), D, CFG) == (False, "suspended lease")
    try:
        open_at(state, row("third"), D, **CFG)
    except ValueError as exc:
        assert str(exc) == "suspended lease"
    else:
        assert False, "a suspended lease blocks opening"
    assert state["next"] == 3


def test_open_fields_caps_and_allowed_parameters():
    state = ruler.book({})
    offer = row(title="é" * 100, stop_if=["food_low", "food_low"], repeat=True)
    entry = ruler.open_lease(
        state, offer,
        {
            "name": "\x00" + "ê" * 60, "why": "𝄞" * 140,
            "params": {"stone": "wrong", "depth": True, "layout": {"side": "east"}, "extra": "x"},
        },
        7, "live", {},
    )
    assert entry == {
        "id": 1, "row": "hall:great", "kind": "hall", "title": "é" * 40, "name": "ê" * 39,
        "why": "𝄞" * 120, "levers": ["build:hall:great"], "measure": "hall:great", "start": 0,
        "target": 10, "opened": 7, "deadline": 7 + 120 * D, "stop_if": ["food_low"],
        "params": {"layout": {"side": "east"}}, "state": "open", "since": None, "held_ticks": 0,
        "checks": [None, None, None], "last": 0, "met_since": None, "blind_since": None,
        "repeat": True, "by": "live", "did": 0,
    }
    assert state["counts"] == {"hall": [1, 0]}
    entry["did"] = 4
    events = observe(state, 1, 8)
    assert len(events) == 1 and events[0]["event"] == "opened" and events[0]["lease"]["did"] == 0
    assert entry["did"] == 4 and len(encoded(state)) < 4000

    state = ruler.book({})
    entry = ruler.open_lease(state, row(), {"name": True, "why": [], "params": False}, 0, "frozen", {})
    assert (entry["name"], entry["why"], entry["params"], entry["by"]) == ("", "", {}, "frozen")


def test_suspension_idempotence_clock_back_and_active_checks():
    state = ruler.book({})
    lease = open_at(state, row(deadline_days=50), 400 * D)
    assert check_days(observe(state, 2, 410 * D)) == [10]
    ruler.suspend(state, 412 * D)
    ruler.suspend(state, 413 * D)
    assert lease["since"] == 412 * D and lease["deadline"] == 450 * D and lease["held_ticks"] == 0
    assert observe(state, 2, 430 * D) == [{"event": "suspended", "id": lease["id"]}]
    assert observe(state, 3, 390 * D) == []
    assert lease["since"] == 372 * D and lease["opened"] == 360 * D and lease["deadline"] == 410 * D
    ruler.resume(state, 393 * D)
    ruler.resume(state, 394 * D)
    assert (lease["state"], lease["since"], lease["held_ticks"]) == ("open", None, 21 * D)
    assert lease["deadline"] == 431 * D and ruler.held(state)["build:hall:great"] is lease
    assert observe(state, 4, 410 * D) == [{"event": "resumed", "id": lease["id"]}]
    assert check_days(observe(state, 4, 411 * D)) == [30]
    assert lease["checks"] == [2, 4, None]
    assert closed(observe(state, 4, 431 * D))[0]["result"] == "missed"


def test_danger_counts_total_suspension_and_uses_strict_limit():
    state = ruler.book({})
    lease = open_at(state)
    cfg = {"ruler_suspend_max_days": 5}
    ruler.suspend(state, D)
    assert not closed(observe(state, None, 3 * D, cfg=cfg))
    ruler.resume(state, 3 * D)
    ruler.suspend(state, 4 * D)
    assert not closed(observe(state, None, 7 * D, cfg=cfg))
    ruler.resume(state, 7 * D + 1)
    assert lease["held_ticks"] == 5 * D + 1
    assert closed(observe(state, None, 7 * D + 1, cfg=cfg))[0]["result"] == "danger"
    assert state["locked"] == {} and state["streaks"] == {}

    state = ruler.book({})
    open_at(state)
    ruler.suspend(state, 0)
    assert not closed(observe(state, None, 120 * D))
    assert closed(observe(state, None, 120 * D + 1))[0]["result"] == "danger"


def test_stop_codes_with_no_measurement_including_while_suspended():
    own = {"food_low", "drink_low", "clothes_low", "haul_worse", "site_lost"}
    assert ruler.STOP_CODES == own | {"danger_long", "owner_off", "deaths"}
    for code in ruler.STOP_CODES:
        state = ruler.book({})
        offer = row(stop_if=[code])
        open_at(state, offer)
        assert not closed(observe(state, None, D, {code: 1, "unknown": True}))
        ruler.suspend(state, 2 * D)
        result, = closed(observe(state, None, 3 * D, {code: True}))
        expected = "stopped" if code in own else {"danger_long": "danger", "deaths": "danger", "owner_off": "owner"}[code]
        assert (result["result"], result["why"], result["got"]) == (expected, code, None)
        assert ("hall:great" in state["locked"]) == (code in own)

    state = ruler.book({})
    open_at(state, row(stop_if=["food_low", "owner_off", "danger_long"]))
    assert not closed(observe(state, 1, D, {"drink_low"}))
    result, = closed(observe(state, None, 2 * D, ["owner_off", "food_low", "danger_long", []]))
    assert result["result"] == "danger"


def test_halfway_for_both_directions_and_large_floats():
    for start, target, got, expected in (
        (0, 10, 5, "part"), (0, 10, 4.99, "missed"), (10, 0, 5, "part"), (10, 0, 5.01, "missed"),
        (-1.7e308, 1.7e308, 0, "part"), (1.7e308, -1.7e308, 1, "missed"),
    ):
        state = ruler.book({})
        open_at(state, row(now_value=start, target=target, deadline_days=5))
        assert not closed(observe(state, got if got >= min(start, target) else start, 5 * D - 1))
        result, = closed(observe(state, got, 5 * D))
        assert (result["result"], result["from"], result["to"], result["got"]) == (expected, start, target, got)
        days = 28 if expected == "part" else 60
        assert state["locked"]["hall:great"] == [(5 + days) * D, days]


def test_a_target_reached_on_the_last_day_is_kept_not_kept_in_part():
    """(0.109.2) Fort A's jail in the rehearsal: "kept in part: 2 of 2"."""
    for start, target in ((0, 2), (10, 0)):
        state = ruler.book({})
        lease = open_at(state, row(now_value=start, target=target, deadline_days=5))
        lease["did"] = 1
        assert not closed(observe(state, start, 5 * D - 1))
        assert not closed(observe(state, target, 5 * D + 5))          # past its deadline: it has its day to hold
        result, = closed(observe(state, target, 6 * D + 5))
        assert result["result"] == "met"
        state = ruler.book({})
        open_at(state, row(now_value=start, target=target, deadline_days=5))
        assert not closed(observe(state, target, 5 * D))
        result, = closed(observe(state, start, 5 * D + 9))            # it did not hold
        assert result["result"] == "missed"


def test_what_stands_is_no_failure_when_danger_or_a_shortage_ends_the_lease():
    """(0.109.2) Fort C's bolts in the rehearsal: 346 of 250 and "called off for danger"."""
    for code, got, expected in (("danger_long", 9, "met"), ("danger_long", 3, "danger"), ("food_low", 9, "met"),
                                ("food_low", 3, "stopped"), ("owner_off", 9, "owner")):
        state = ruler.book({})
        lease = open_at(state, row(now_value=0, target=8, stop_if=["food_low", "owner_off", "danger_long"]))
        lease["did"] = 1
        ruler.suspend(state, D)
        result, = closed(observe(state, got, 70 * D, [code]))
        assert result["result"] == expected, (code, got, result)


def test_target_must_hold_and_rules_only_met_is_not_credited():
    state = ruler.book({})
    lease = open_at(state, row(now_value=10, target=2))
    assert not closed(observe(state, 2, D))
    assert lease["met_since"] == D
    assert not closed(observe(state, 3, 2 * D))
    assert lease["met_since"] is None
    assert not closed(observe(state, 1, 3 * D))
    assert not closed(observe(state, None, 4 * D))
    assert lease["met_since"] is None
    assert not closed(observe(state, 2, 5 * D))
    assert not closed(observe(state, 2, 6 * D - 1))
    result, = closed(observe(state, 2, 6 * D))
    assert result["result"] == "met" and result["why"] == "the rules did it" and result["did"] == 0
    assert state["counts"] == {"hall": [1, 0]} and state["done"] == ["hall:great"]
    assert not ruler.can_open(state, row(), 200 * D, {})[0]

    state = ruler.book({})
    lease = open_at(state, row(repeat=True))
    lease["did"] = 2
    assert not closed(observe(state, 11, D))
    ruler.suspend(state, D)
    ruler.resume(state, 10 * D)
    assert not closed(observe(state, 10, 10 * D))
    result, = closed(observe(state, 10, 11 * D))
    assert result["why"] == "target held" and result["did"] == 2
    assert state["counts"] == {"hall": [1, 1]} and state["done"] == []
    assert state["locked"] == {"hall:great": [39 * D, 28]}
    assert not ruler.can_open(state, row(), 39 * D - 1, {})[0]
    assert ruler.can_open(state, row(), 39 * D, {})[0]


def test_blind_for_months_and_deadline_grace():
    state = ruler.book({})
    lease = open_at(state, row(deadline_days=200))
    for day in range(1, 210):
        events = observe(state, None, day * D)
        assert not closed(events) and not check_days(events)
    assert lease["checks"] == [None, None, None] and lease["blind_since"] == 200 * D
    result, = closed(observe(state, None, 210 * D))
    assert result["result"] == "void" and result["got"] is None
    assert state["locked"] == {} and state["streaks"] == {}

    for read_day, value, expected in ((14, 6, "part"), (15, 0, "missed"), (16, 10, "void")):
        state = ruler.book({})
        open_at(state, row(deadline_days=5))
        assert not closed(observe(state, None, 5 * D))
        result, = closed(observe(state, value, read_day * D))
        assert result["result"] == expected
    state = ruler.book({})
    open_at(state, row(deadline_days=5))
    assert closed(observe(state, math.nan, 30 * D))[0]["result"] == "void"


def test_checks_backfill_only_from_a_reading_after_each_threshold():
    state = ruler.book({})
    lease = open_at(state, row(deadline_days=150))
    assert not check_days(observe(state, 1, 10 * D - 1))
    assert not check_days(observe(state, None, 100 * D))
    assert check_days(observe(state, 3, 101 * D)) == [10, 30, 100]
    assert not check_days(observe(state, 6, 102 * D))
    assert lease["checks"] == [3, 3, 3] and lease["last"] == 6


def test_streaks_locks_neutral_results_and_success_reset():
    state = ruler.book({})
    offer = row(repeat=True)
    day = 0
    lease_id = open_at(state, offer, day)["id"]
    record = ruler.close(state, lease_id, "missed", "x" * 90, day, {})
    assert record["why"] == "x" * 60 and record["id"] == lease_id
    assert ruler.close(state, lease_id, "missed", "", day, {}) is None
    assert state["streaks"] == {"hall:great": 1}
    assert state["locked"]["hall:great"] == [60 * D, 60]
    for day, neutral in ((60 * D, "danger"), (61 * D, "void"), (62 * D, "owner")):
        lease_id = open_at(state, offer, day)["id"]
        ruler.close(state, lease_id, neutral, neutral, day, {})
        assert state["streaks"] == {"hall:great": 1} and state["locked"] == {}
    lease_id = open_at(state, offer, day)["id"]
    ruler.close(state, lease_id, "stopped", "food_low", day, {})
    until = day + 3 * Y
    assert state["streaks"]["hall:great"] == 2
    assert state["locked"]["hall:great"] == [until, 3 * Y // D]
    assert not ruler.can_open(state, offer, until - 1, {})[0]
    assert ruler.can_open(state, offer, until, {})[0]
    lease_id = open_at(state, offer, until)["id"]
    ruler.close(state, lease_id, "part", "partial", until, {})
    assert not state["streaks"] and state["locked"]["hall:great"] == [until + 28 * D, 28]
    day = until + 28 * D
    lease_id = open_at(state, offer, day)["id"]
    ruler.close(state, lease_id, "missed", "short", day, {})
    assert state["streaks"]["hall:great"] == 1 and state["locked"]["hall:great"][1] == 60
    day += 60 * D
    lease = open_at(state, offer, day)
    lease["did"] = 1
    ruler.close(state, lease["id"], "met", "finished", day, {})
    assert not state["streaks"] and state["counts"] == {"hall": [8, 1]}


def test_clock_rebases_locks_agenda_and_outer_timers_after_json_reload():
    state = ruler.book({})
    entry = open_at(state, at=100 * D)
    ruler.close(state, entry["id"], "missed", "short", 100 * D, {})
    state["agenda"] = [agenda("blocked")]
    offer = row("blocked", blockers=["Later"])
    assert ruler.next_agenda(state, [offer], 110 * D, {}) is None
    state["turns"] = {"council": 107 * D, "founding": 100 * D}
    state["stance"] = {"name": "arm", "until": 137 * D}
    state["pending"] = {"ticket": "t", "kind": "council", "asked": 109 * D, "run": "r", "rows": ["blocked"]}
    state["decrees"] = [{"id": "name:1", "kind": "name", "what": "Beryl", "at": 104 * D, "seen": 106 * D}]
    state = ruler.book({"ruler": json.loads(encoded(state))})
    ruler.clock_back(state, 90 * D)
    assert state["locked"] == {"hall:great": [140 * D, 60]}
    assert state["turns"] == {"council": 87 * D, "founding": 80 * D}
    assert state["stance"]["until"] == 117 * D and state["pending"]["asked"] == 89 * D
    assert state["decrees"][0]["at"] == 84 * D and state["decrees"][0]["seen"] == 86 * D
    assert state["ledger"][0]["closed"] == 80 * D       # (council_due counts from it)
    assert not ruler.can_open(state, row(), 140 * D - 1, {})[0]
    assert ruler.can_open(state, row(), 140 * D, {})[0]
    assert ruler.next_agenda(state, [offer], 150 * D - 1, {}) is None
    assert len(state["agenda"]) == 1
    assert ruler.next_agenda(state, [offer], 150 * D, {}) is None and not state["agenda"]
    state = ruler.book({"ruler": {"locked": {"hall:great": [1_000_000_000, 60]}}})
    ruler.clock_back(state, 2 * D)
    assert state["locked"]["hall:great"] == [62 * D, 60]


def test_agenda_vanishing_rows_and_first_eligible_entry():
    state = ruler.book({})
    state["agenda"] = [agenda("gone"), agenda("blocked"), agenda("ready")]
    blocked = row("blocked", blockers=["Supply"])
    ready = row("ready")
    item, found = ruler.next_agenda(state, [blocked, ready], 0, {})
    assert item["row"] == "ready" and found is ready
    assert [item["row"] for item in state["agenda"]] == ["gone", "blocked", "ready"]      # (0.111) one report is not enough
    assert ruler.next_agenda(state, [blocked], 59 * D, {}) is None
    assert [item["row"] for item in state["agenda"]] == ["blocked", "ready"]
    assert ruler.next_agenda(state, [blocked], 60 * D, {}) is None
    assert [item["row"] for item in state["agenda"]] == ["ready"]
    assert ruler.next_agenda(state, [blocked], 62 * D, {}) is None and state["agenda"] == []

    # Waiting behind an open lease never ages an item, and a block that ends starts no old count.
    state = ruler.book({})
    open_at(state, row("farm", deadline_days=100), ruler_max_open=1)
    state["agenda"] = [agenda("ready")]
    for day in (0, 60, 90):
        assert ruler.next_agenda(state, [ready], day * D, {"ruler_max_open": 1}) is None
    assert [item["row"] for item in state["agenda"]] == ["ready"]
    state = ruler.book({})
    state["agenda"] = [agenda("blocked")]
    ruler.next_agenda(state, [blocked], 0, {})
    assert ruler.next_agenda(state, [row("blocked")], 60 * D, {})[0]["row"] == "blocked"

    state["agenda"] = [agenda("done"), agenda("target"), agenda("bad")]
    state["done"] = ["done"]
    offers = [row("done"), row("target", now_value=10), row("bad", stop_if=["bad"])]
    assert ruler.next_agenda(state, offers, 61 * D, {}) is None
    assert state["agenda"] == []
    state["agenda"] = [agenda("first"), agenda("second")]
    assert ruler.next_agenda(state, [row("second"), row("first")], 62 * D, {})[0]["row"] == "first"
    assert ruler.next_agenda(state, [], 63 * D, {}) is None and len(state["agenda"]) == 2
    assert ruler.next_agenda(state, [], 66 * D, {}) is None and not state["agenda"]


def test_record_caps_archive_order_and_trim_order():
    state = ruler.book({})
    for day in range(8):
        entry = open_at(state, row(f"old:{day}"), day * D)
        ruler.close(state, entry["id"], "owner", "the owner asked", day * D, {})
    assert [record["id"] for record in state["ledger"]] == list(range(3, 9))
    events = ruler.trim(state)
    assert [(event["event"], event["row"]["id"]) for event in events] == [("archived", 1), ("archived", 2)]
    assert ruler.trim(state) == []
    assert len(closed(ruler.step(state, {}, {}, 8 * D, {}))) == 8

    state["decrees"] = [
        {"id": f"name:{i}", "kind": "name", "what": "Name", "at": i, "seen": None} for i in range(6)
    ]
    state["done"] = [f"done:{i}" for i in range(25)]
    state["agenda"] = [agenda(f"next:{i}") for i in range(5)]
    state["scars"] = ["one", "two", "three", "four"]
    ruler.trim(state)
    assert [entry["id"] for entry in state["decrees"]] == [f"name:{i}" for i in range(2, 6)]
    assert state["done"] == [f"done:{i}" for i in range(5, 25)]
    assert len(state["agenda"]) == 3 and state["scars"] == ["two", "three", "four"]

    state["ledger"] = [retained(f"row:{i}", i, why="🪨" * 60) for i in range(1, 7)]
    lock_ids = [f"{i:03}:" + "é" * 34 for i in range(120)]
    state["locked"] = dict.fromkeys(lock_ids, [900 * D, 60])
    events = ruler.trim(state)
    assert [event["row"]["id"] for event in events] == [1, 2, 3, 4]
    assert all(event["row"]["why"] == "🪨" * 60 for event in events)
    assert [record["id"] for record in state["ledger"]] == [5, 6]
    assert all(record["why"] == "" for record in state["ledger"])
    assert state["scars"] == [] and 0 < len(state["locked"]) < len(lock_ids)
    assert list(state["locked"]) == lock_ids[-len(state["locked"]):]
    assert len(state["done"]) == 20 and len(state["agenda"]) == 3
    assert len(encoded(state)) < 4000

    state["plan"] = [f"{i:03}:" + "🪨" * 18 for i in range(100)]
    ruler.trim(state)
    assert not state["locked"] and not state["done"] and not state["agenda"]
    assert state["plan"] and len(state["plan"]) < 100 and len(encoded(state)) < 4000


def test_invalid_public_arguments_and_oversize_lease():
    assert ruler.can_open([], row(), 0, {})[0] is False
    assert ruler.can_open({}, row(), True, {})[0] is False
    assert ruler.trim(float("nan")) == [] and ruler.held(False) == {}
    assert ruler.close({}, True, "met", [], 0, None) is None
    assert ruler.close({}, 1, [], [], 0, None) is None
    assert ruler.step(False, [], [], 0, []) == []
    assert ruler.next_agenda(None, {}, 0, {}) is None
    ruler.clock_back([], 0)
    ruler.suspend({}, True)
    ruler.resume({}, math.nan)
    for state, offer, tick in ((False, row(), 0), ({}, row(), True), ({}, row(stop_if=["junk"]), 0)):
        try:
            ruler.open_lease(state, offer, [], tick, [], [])
        except ValueError:
            pass
        else:
            assert False, "bad admission should raise ValueError"

    state = ruler.book({})
    oversized = row(levers=[f"{i:02}:" + "é" * 38 for i in range(40)])
    assert ruler.can_open(state, oversized, 0, {}) == (False, "save space")
    state["agenda"] = [agenda("hall:great")]
    assert ruler.next_agenda(state, math.nan, 0, {}) is None


def test_ten_thousand_random_steps_preserve_save_invariants():
    rng = random.Random(109)
    ext = {}
    state = ruler.book(ext)
    now = 100 * D
    junk = [None, True, float("nan"), float("inf"), "\ud800", [], {}]
    ids = [f"{i}:" + "🪨" * 12 for i in range(60)]
    offers = [
        row(
            key, kind="build" if i % 2 else "haul", title="石" * 40, deadline_days=5 + i % 30,
            target=10 if i % 2 else -10, repeat=i % 3 != 0,
            stop_if=["danger_long", "owner_off", "haul_worse"],
        )
        for i, key in enumerate(ids)
    ]
    seen = set()
    for i in range(10_000):
        now += rng.choice([-11, -1, 0, 1, 3, 9, 30]) * D + rng.randrange(8)
        offer = rng.choice(offers)
        action = rng.randrange(9)
        if action <= 2 and ruler.can_open(state, offer, now, CFG)[0]:
            entry = ruler.open_lease(
                state, offer, {"name": "é" * 40, "why": "石" * 120, "params": {"depth": 1}},
                now, rng.choice(["live", "scripted", "frozen", True]), CFG,
            )
            entry["did"] = rng.choice([0, 1, 3, True])
        elif action == 3:
            ruler.suspend(state, now)
        elif action == 4:
            ruler.resume(state, now)
        elif action == 5 and state["leases"]:
            entry = rng.choice(state["leases"])
            ruler.close(
                state, entry["id"], rng.choice(["owner", "part", "missed", "met"]),
                rng.choice(["reason", "é" * 60, *junk]), now, CFG,
            )
        elif action == 6:
            state["agenda"] = [agenda(rng.choice(ids)), {"row": rng.choice(junk)}, agenda(offer["id"])]
            ruler.next_agenda(state, [offer], now, CFG)
        elif action == 7:
            state["scars"].append(rng.choice([*junk, "了" * 80]))
            seen.update(event["event"] for event in ruler.trim(state))
        else:
            ruler.clock_back(state, now)
        values = {
            entry["measure"]: rng.choice([-12, -5, 0, 4, 5, 12, *junk])
            for entry in state["leases"]
        }
        flags = rng.choice([None, {}, ["haul_worse"], {"danger_long": True}, {"owner_off": True}])
        events = ruler.step(state, values, flags, now, CFG)
        seen.update(event["event"] for event in events)
        saved = encoded(state)
        assert len(saved) < 4000 and json.loads(saved) == state, i
        assert len(state["ledger"]) <= 6 and len(state["agenda"]) <= 3 and len(state["done"]) <= 20, i
        assert len(state["scars"]) <= 3 and len(state["decrees"]) <= 4, i
        active = state["leases"]
        assert len({entry["id"] for entry in active}) == len(active) <= CFG["ruler_max_open"], i
        for entry in active:
            assert entry["deadline"] >= entry["opened"] and entry["held_ticks"] >= 0, i
            assert len(entry["checks"]) == 3 and type(entry["did"]) is int, i
            assert (entry["since"] is None) == (entry["state"] == "open"), i
        if i % 97 == 0:
            ext["ruler"] = json.loads(saved)
            state = ruler.book(ext)
            assert json.loads(encoded(state)) == state
    assert {"opened", "closed", "suspended", "resumed", "archived"} <= seen


def main():
    """Every test_*; the last line is the one tests/run_all.py reads."""
    names = [n for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    failed = 0
    for name in names:
        try:
            globals()[name]()
        except Exception:
            print(f"[FAIL] {name}")
            traceback.print_exc()
            failed += 1
    print(f"\n{len(names) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
