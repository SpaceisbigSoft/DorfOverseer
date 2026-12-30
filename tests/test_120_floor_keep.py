"""(0.120) A floor keeps the hall grammar it began with, on the made-up land and the game's own Lua.

    python tests/test_120_floor_keep.py
"""
from __future__ import annotations

import sys

from harness import finish, need_lua, test

need_lua()
import embark_world as EW  # noqa: E402

KEY = "ai-overseer/floors"
DIRS = ["west", "east", "north", "south"]
HABIT_A = {
    "who": "war",
    "form": {"name": "guarded_cross", "wide": 3, "spur": 3},
    "run_max": 14,
    "run_min": 8,
    "arms_max": 4,
    "sides": "both",
    "stagger": 2,
    "bay": 0,
    "node": 3,
    "grow": ["arm", "turn"],
    "turns": "alternate",
    "balance": True,
    "dirs": DIRS,
}
HABIT_B = {
    "who": "trade",
    "run_max": 78,
    "run_min": 12,
    "arms_max": 2,
    "sides": "both",
    "stagger": 0,
    "bay": 4,
    "node": 5,
    "grow": ["arm", "turn"],
    "turns": "alternate",
    "balance": False,
    "dirs": DIRS,
}


def fort(land="flat", **how):
    E = EW.Embark(land)
    r = E.act("found_fort", **how)
    r = r[0] if isinstance(r, tuple) else r
    assert r["ok"], r
    return E, r


def start(E, kind, **a):
    for _ in range(300):
        r = E.act("start_project", kind=kind, **a)
        r = r[0] if isinstance(r, tuple) else r
        if not any(r.get(k) for k in ("searching", "looking", "again")):
            return r
        E.W.tick(30)
    return r


def finish_level(E):
    E.finish()
    E.work()
    E.inside(4)
    E.finish()


def homes_fort():
    E, _ = fort()
    E.work()
    E.inside(4)
    r = start(E, "workshops", shops=["Masons"])
    assert r["ok"], r
    finish_level(E)
    return E, {"elevs": [r["elevation"] - 1], "tag": "homes", "zone": "any", "run_max": 30, "dirs": DIRS}


def bedrooms(E, hint):
    r = start(E, "bedrooms", rooms=12, room_size=3, floor=hint)
    assert r["ok"], r
    floor = r["floor"]
    assert r["elevation"] == floor["elevation"] == hint["elevs"][0], r
    finish_level(E)
    return floor


def saved_floor(E, floor):
    saved = EW.plain(E.mod("ai-util").site_get(KEY, E.lua.table_from({})))
    matches = [row for row in saved["floors"] if row["id"] == floor["id"]]
    assert len(matches) == 1, (floor, saved)
    record = matches[0]
    assert record["z"] + E.mod("ai-builder").OFFSET == floor["elevation"], (floor, record)
    return record


def refusal(result):
    assert isinstance(result, tuple), result
    value, message = result
    assert value is None and isinstance(message, str) and message, result
    return message


@test("a floor keeps the hall grammar it was begun with")
def _():
    for followup in ({"habit": HABIT_B}, {}):
        E, hint = homes_fort()
        first = bedrooms(E, dict(hint, habit=HABIT_A))
        assert first["new_floor"] is True, first
        assert (first["habit"], first["run_max"]) == ("war", 14), first
        record = saved_floor(E, first)
        original_habit = record["habit"]
        assert (original_habit["who"], original_habit["run_max"]) == ("war", 14), record
        assert record["runs"] and all(run["len"] <= 14 + 7 for run in record["runs"]), record

        second = bedrooms(E, dict(hint, **followup))
        assert second["new_floor"] is False and second["id"] == first["id"], (first, second)
        assert (second["habit"], second["run_max"]) == ("war", 14), second
        record = saved_floor(E, second)
        assert record["habit"] == original_habit, (original_habit, record)

    E, hint = homes_fort()
    first = bedrooms(E, hint)
    assert first["new_floor"] is True, first
    assert "habit" not in first and first["run_max"] == 30, first
    record = saved_floor(E, first)
    assert "habit" not in record, record

    second = bedrooms(E, dict(hint, habit=HABIT_B))
    assert second["new_floor"] is False and second["id"] == first["id"], (first, second)
    assert "habit" not in second and second["run_max"] == 30, second
    record = saved_floor(E, second)
    assert "habit" not in record, record

    parse_floor = E.mod("ai-bridge").parse_floor
    parsed = EW.plain(parse_floor(E.table(dict(hint, habit=HABIT_A))))
    parsed_habit = parsed["habit"]
    for field, expected in HABIT_A.items():
        actual = parsed_habit[field]
        if field == "form":
            actual = {key: actual[key] for key in expected}
        assert actual == expected, (field, parsed_habit)

    result = parse_floor(E.table(dict(hint, habit=dict(HABIT_A, run_max=500))))
    message = refusal(result)
    assert message.startswith("floor.habit"), message

    refusal(parse_floor(E.table(dict(hint, habit=dict(HABIT_A, who="Bad Name!")))))

    parsed = EW.plain(parse_floor(E.table(dict(hint, run_need=40))))
    assert parsed["run_need"] == 40, parsed
    refusal(parse_floor(E.table(dict(hint, run_need=5))))


if __name__ == "__main__":
    sys.exit(finish())
