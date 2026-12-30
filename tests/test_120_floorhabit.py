from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import json  # noqa: E402

from lupa.lua53 import LuaRuntime, lua_type  # noqa: E402

__doc__ = "Exercise floor habit selection, merging, and persistence in Lua 5.3."

LUA = LuaRuntime(unpack_returned_tuples=True)
LOAD = LUA.eval("""
function(src)
    local env = setmetatable({}, {__index = _G})
    assert(load(src, 'ai-floorhabit', 't', env))()
    return env
end
""")
MOD = LOAD((ROOT / "lua" / "ai-floorhabit.lua").read_text(encoding="utf-8"))
ECHO = LUA.eval("function(hint) return hint end")
SAME = LUA.eval("rawequal")


def to_lua(value):
    if isinstance(value, dict):
        return LUA.table_from({key: to_lua(item) for key, item in value.items()})
    if isinstance(value, list):
        return LUA.table_from([to_lua(item) for item in value])
    return value


def from_lua(value):
    if lua_type(value) != "table":
        return value
    items = dict(value.items())
    if items and all(type(key) is int for key in items) and set(items) == set(range(1, len(items) + 1)):
        return [from_lua(items[index]) for index in range(1, len(items) + 1)]
    return {key: from_lua(item) for key, item in items.items()}


@test("parse sends only grammar keys to the checker and uses its result")
def parse_delegates():
    data = {
        "run_max": 12,
        "grow": ["east"],
        "balance": False,
        "who": "stone_kin",
        "form": {"name": "cross", "wide": 5, "spur": 1, "extra": True},
        "tag": "workshops",
    }
    habit = to_lua(data)
    check = LUA.eval("""
    function(t)
        assert(t.who == nil and t.form == nil and t.tag == nil)
        assert(t.run_max == 12 and t.balance == false and t.grow[1] == 'east')
        t.grow[1] = 'west'
        return {run_max = 9, grow = t.grow, balance = t.balance, extra = true}
    end
    """)

    parsed = MOD.parse(habit, check)
    assert from_lua(parsed) == {
        "run_max": 9,
        "grow": ["west"],
        "balance": False,
        "who": "stone_kin",
        "form": {"name": "cross", "wide": 5, "spur": 1},
    }
    parsed["form"]["wide"] = 1
    assert from_lua(habit) == data


@test("parse handles absent, non-object, and empty grammar input")
def parse_empty_and_junk():
    assert MOD.parse(None, ECHO) is None
    for value in (3, "east", False):
        assert MOD.parse(value, ECHO) == (None, "floor.habit must be an object")

    assert MOD.parse(to_lua({"who": "stone", "form": {"name": "cross"}}), ECHO) is None
    assert MOD.parse(to_lua({"unknown": {"run_max": 3}}), ECHO) is None
    empty = LUA.eval("function(t) return {} end")
    assert MOD.parse(to_lua({"run_max": 3}), empty) is None
    assert MOD.parse(to_lua({"run_max": 3}), None) is None


@test("parse validates who and drops malformed form fields")
def parse_metadata():
    for who in ("", "Stone", "a b", "a1", "a" * 25, False, {"name": "stone"}):
        assert MOD.parse(to_lua({"run_max": 3, "who": who}), ECHO) == (
            None,
            "floor.habit.who must be 1-24 of the letters a-z and _",
        )

    result = MOD.parse(to_lua({"run_max": 3, "who": "a" * 24, "form": {"name": "cross", "wide": 6, "spur": "2"}}), ECHO)
    assert from_lua(result) == {"run_max": 3, "who": "a" * 24, "form": {"name": "cross"}}
    for form in (5, "cross", {"name": {"word": "cross"}}, {"name": "cross!"}):
        assert from_lua(MOD.parse(to_lua({"run_max": 3, "form": form}), ECHO)) == {"run_max": 3}


@test("parse passes on the checker message with habit context")
def parse_checker_error():
    data = {"turns": {"bad": ["nested"]}, "who": "stone"}
    habit = to_lua(data)
    check = LUA.eval("function(t) return nil, 'turns must be a word' end")
    assert MOD.parse(habit, check) == (None, "floor.habit: turns must be a word")
    assert from_lua(habit) == data

    raises = LUA.eval("function(t) error('invalid hint', 0) end")
    assert MOD.parse(habit, raises) == (None, "floor.habit: invalid hint")


@test("clean restores saved grammar and makes independent copies")
def clean_saved_grammar():
    data = {
        "run_max": "17",
        "run_min": "-4",
        "arms_max": 0,
        "stagger": "3.0",
        "bay": 2,
        "node": "1e2",
        "sides": "both",
        "turns": "square",
        "grow": ["east", False, {"bad": True}, "west"],
        "dirs": ["north", 7, "south"],
        "balance": False,
        "who": "stone_kin",
        "form": {"name": "cross", "wide": 1, "spur": 3},
        "zone": "trade",
    }
    habit = to_lua(data)
    result = MOD.clean(habit)
    assert from_lua(result) == {
        "run_max": 17,
        "run_min": -4,
        "arms_max": 0,
        "stagger": 3,
        "bay": 2,
        "node": 100,
        "sides": "both",
        "turns": "square",
        "grow": ["east", "west"],
        "dirs": ["north", "south"],
        "balance": False,
        "who": "stone_kin",
        "form": {"name": "cross", "wide": 1, "spur": 3},
    }
    result["grow"][1] = "north"
    result["dirs"][1] = "east"
    result["form"]["wide"] = 2
    assert from_lua(habit) == data


@test("clean drops malformed values and requires a grammar key")
def clean_junk():
    junk = {
        "run_max": float("nan"),
        "run_min": float("inf"),
        "arms_max": float("-inf"),
        "stagger": "1.5",
        "bay": True,
        "node": {"bad": 3},
        "sides": 3,
        "turns": ["square"],
        "grow": [False, 2, {"word": "east"}],
        "dirs": "north",
        "balance": "false",
        "who": "Stone",
        "form": {"name": "cross", "wide": 1.5, "spur": 4},
    }
    for value in (None, 3, "stone", to_lua(junk), to_lua({"who": "stone"})):
        assert MOD.clean(value) is None

    junk["dirs"] = {1: "north", 3: False, 5: "south", "extra": "west"}
    assert from_lua(MOD.clean(to_lua(junk))) == {
        "dirs": ["north", "south"],
        "form": {"name": "cross"},
    }


@test("begun recognizes usable runs, live slots, and a dug hub")
def begun_signals():
    for floor in (
        {"runs": [False, {"len": 3}]},
        {"runs": [{"len": 1, "closed": "blocked"}]},
        {"slots": [{"dead": True}, {"dead": False}]},
        {"slots": [{}]},
        {"hub": "dug"},
    ):
        assert MOD.begun(to_lua(floor)) is True

    for floor in (
        None,
        4,
        "dug",
        {},
        {"runs": "bad", "slots": 2, "hub": True},
        {
            "runs": [False, {"len": {}}, {"len": "2"}, {"len": 0}, {"len": 0, "closed": "released"}],
            "slots": ["bad", {"dead": True}],
        },
    ):
        assert MOD.begun(to_lua(floor)) is False


@test("a begun floor keeps its saved habit when the next hint brings another")
def of_kept():
    data = {"runs": [{"len": 3}], "habit": {"run_max": "8", "who": "stone", "grow": ["west"]}}
    floor = to_lua(data)
    hint = to_lua({"run_max": 12, "habit": {"run_max": 18, "who": "river", "grow": ["north"]}})

    habit, how = MOD.of(floor, hint)
    assert how == "kept"
    assert from_lua(habit) == {"run_max": 8, "who": "stone", "grow": ["west"]}
    assert from_lua(MOD.merge(hint, habit)) == {"run_max": 8, "grow": ["west"]}
    habit["grow"][1] = "east"
    assert from_lua(floor) == data


@test("an old floor uses the plain hint grammar")
def of_old():
    hint = to_lua({"run_max": 12, "turns": "square", "habit": {"run_max": 18}})
    for floor in ({"hub": "dug"}, {"hub": "dug", "habit": {"run_max": []}}):
        habit, how = MOD.of(to_lua(floor), hint)
        assert (habit, how) == (None, "old")
        assert from_lua(MOD.merge(hint, habit)) == {"run_max": 12, "turns": "square"}


@test("a floor let go before anything of it was dug takes a new habit when the hint has one")
def of_new_or_none():
    floor = to_lua({
        "runs": [{"len": 0, "closed": "released"}],
        "slots": [{"dead": True}],
        "habit": {"run_max": 8, "who": "stone"},
    })
    hint = to_lua({"habit": {"run_max": "14", "who": "river"}})
    for candidate in (floor, None, "floor"):
        habit, how = MOD.of(candidate, hint)
        assert how == "new"
        assert from_lua(habit) == {"run_max": 14, "who": "river"}

    for missing in (None, 4, "habit", to_lua({"habit": {"grow": [False]}})):
        assert MOD.of(floor, missing) == (None, "none")


@test("merge overlays grammar and copies lists while preserving other hint fields")
def merge_copies():
    hint_data = {
        "run_max": 4,
        "run_need": 9,
        "balance": True,
        "grow": ["west"],
        "dirs": ["north"],
        "habit": {"who": "hint"},
        "tag": "trade",
        "elevs": [2, 3],
        "zone": {"name": "market"},
    }
    habit_data = {
        "run_max": 7,
        "balance": False,
        "grow": ["east"],
        "who": "stone",
        "form": {"name": "cross"},
        "tag": "ignored",
    }
    hint = to_lua(hint_data)
    habit = to_lua(habit_data)

    merged = MOD.merge(hint, habit)
    assert from_lua(merged) == {
        "run_max": 9,
        "run_need": 9,
        "balance": False,
        "grow": ["east"],
        "dirs": ["north"],
        "tag": "trade",
        "elevs": [2, 3],
        "zone": {"name": "market"},
    }
    assert SAME(merged["zone"], hint["zone"])
    merged["grow"][1] = "south"
    merged["dirs"][1] = "south"
    merged["elevs"][1] = 4
    assert from_lua(hint) == hint_data
    assert from_lua(habit) == habit_data


@test("merge applies a whole run need even without a habit")
def merge_run_need():
    for original, expected in (
        ({"run_need": 7}, {"run_need": 7, "run_max": 7}),
        ({"run_need": 7, "run_max": 3}, {"run_need": 7, "run_max": 7}),
        ({"run_need": 7, "run_max": 10}, {"run_need": 7, "run_max": 10}),
        ({"run_need": 7, "run_max": ["bad"]}, {"run_need": 7, "run_max": 7}),
        ({"run_need": 7.5, "run_max": 3}, {"run_need": 7.5, "run_max": 3}),
        ({"run_need": "7", "run_max": 3}, {"run_need": "7", "run_max": 3}),
    ):
        hint = to_lua(original)
        assert from_lua(MOD.merge(hint, None)) == expected
        assert from_lua(hint) == original
    assert from_lua(MOD.merge(None, None)) == {}
    assert from_lua(MOD.merge("bad", 3)) == {}


@test("keep makes a plain save copy that survives JSON text")
def keep_round_trip():
    data = {
        "run_min": "6",
        "grow": ["east", False, "west"],
        "dirs": ["north"],
        "balance": False,
        "who": "stone",
        "form": {"name": "cross", "wide": 4, "spur": 2},
        "tag": "ignored",
    }
    habit = to_lua(data)
    saved = MOD.keep(habit)
    assert from_lua(saved) == {
        "run_min": 6,
        "grow": ["east", "west"],
        "dirs": ["north"],
        "balance": False,
        "who": "stone",
        "form": {"name": "cross", "wide": 4, "spur": 2},
    }
    restored = to_lua(json.loads(json.dumps(from_lua(saved), allow_nan=False)))
    assert from_lua(MOD.clean(restored)) == from_lua(MOD.clean(habit))
    saved["grow"][1] = "south"
    saved["form"]["wide"] = 2
    assert from_lua(habit) == data

    for value in (None, 5, "stone", to_lua({"who": "stone", "grow": [{"bad": True}]})):
        assert MOD.keep(value) is None


@test("name returns a valid who and handles junk")
def name_reads_who():
    assert MOD.name(to_lua({"who": "stone_kin"})) == "stone_kin"
    for value in (None, 5, "stone", to_lua({"who": "Stone"}), to_lua({"who": ["stone"]}), to_lua({"run_max": 5})):
        assert MOD.name(value) is None


if __name__ == "__main__":
    sys.exit(finish())
