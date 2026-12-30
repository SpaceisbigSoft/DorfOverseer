from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from lupa.lua53 import LuaRuntime  # noqa: E402


LUA = LuaRuntime()
LUA_TABLE = type(LUA.table())
SOURCE = ROOT / "lua" / "ai-core-plan.lua"
ENV = LUA.eval("""
    function(src, name)
        local env = setmetatable({}, {__index = _G})
        assert(load(src, name, 't', env))()
        return env
    end
""")(SOURCE.read_text(encoding="utf-8"), f"@{SOURCE}")

PARTS = ["beds", "seats", "prayer", "food", "drink", "field", "water", "hospital"]


def to_lua(value):
    if isinstance(value, dict):
        return LUA.table_from({key: to_lua(item) for key, item in value.items()})
    if isinstance(value, list):
        return LUA.table_from([to_lua(item) for item in value])
    return value


def from_lua(value):
    if isinstance(value, LUA_TABLE):
        items = {key: from_lua(item) for key, item in value.items()}
        if items.keys() == set(range(1, len(items) + 1)):
            return [items[i] for i in range(1, len(items) + 1)]
        return items
    return value


def call(name, *args):
    return from_lua(ENV[name](*(to_lua(arg) for arg in args)))


def tile(x, y, z=0):
    return {"x": x, "y": y, "z": z}


@test("each part appears in has and in the ordered missing list")
def _():
    empty = call("judge", {})
    assert empty["has"] == dict.fromkeys(PARTS, False)
    assert empty["missing"] == PARTS
    for part in PARTS:
        supplies = {"wells": 1, "water_safe": True} if part == "water" else {part: 1}
        result = call("judge", supplies)
        assert result["has"] == {key: key == part for key in PARTS}
        assert result["missing"] == [key for key in PARTS if key != part]
        assert result["unknown"] == []


@test("wells distinguish safe, unsafe, and unknown water")
def _():
    for safe, expected, flood in [(True, True, False), (False, False, True), (None, "unknown", False)]:
        result = call("judge", {"wells": 1, "water_safe": safe})
        assert result["has"]["water"] == expected
        assert result["flood"] is flood
        assert ("water" in result["missing"]) is (expected is False)
        assert result["unknown"] == (["water"] if safe is None else [])
    result = call("judge", {"water_safe": False})
    assert result["has"]["water"] is False
    assert result["flood"] is False


@test("beds set holds and supplies set whole days capped at 999")
def _():
    supplies = {"folk": 5, "beds": 4.9, "seats": 2, "food": 2, "drink": 3}
    result = call("judge", supplies)
    assert (result["holds"], result["beds"], result["seats"], result["folk"]) == (4, 4, 2, 5)
    assert (result["food"], result["drink"], result["wells"]) == (2, 3, 0)
    assert (result["food_days"], result["drink_days"], result["days"]) == (16, 12, 12)
    safe = call("judge", {**supplies, "wells": 1, "water_safe": True})
    assert (safe["food_days"], safe["drink_days"], safe["days"]) == (16, 12, 16)
    capped = call("judge", {"folk": 1, "food": 1000, "drink": 1000})
    assert (capped["food_days"], capped["drink_days"], capped["days"]) == (999, 999, 999)
    empty = call("judge", {"food": 1000, "drink": 1000})
    assert (empty["food_days"], empty["drink_days"], empty["days"]) == (0, 0, 0)
    large = 2**63 - 1
    result = call("judge", {"folk": large, "food": large - 1, "drink": large - 1})
    assert (result["food_days"], result["drink_days"], result["days"]) == (41, 20, 20)


@test("junk inputs count as zero or absent")
def _():
    nan = float("nan")
    for junk in (None, "9", 9, nan):
        assert call("judge", junk)["missing"] == PARTS
        assert call("levels", junk, junk) == []
        assert call("alarm", junk)["ok"] is True
        assert call("spots", junk, None, 1, 1) is None

    result = call("judge", {"folk": nan, "beds": -1, "seats": "9", "food": [], "drink": float("inf")})
    assert result["missing"] == PARTS
    assert (result["folk"], result["food_days"], result["drink_days"]) == (0, 0, 0)
    report = call("alarm", {"folk": ["bad", 9, {"id": 3, "name": {}, "steps": nan}], "bridges": "bad"})
    assert report["left"] == [{"id": 3, "why": "no way"}]
    assert report["n_out"] == 1
    assert call("spots", [tile(nan, 0)], lambda *_: True, 1, 1) is None
    assert call("spots", [tile(0, 0)], lambda *_: True, nan, 1) is None


@test("inside levels meet both thresholds and come highest first")
def _():
    core = {0: 30, 2: 29, 6: 30, 10: 31, 12: 31, -1: 32, 5: float("nan"), "bad": 80}
    all_tiles = {0: 60, 2: 2, 6: 61, 10: 61, 12: 63}
    assert call("levels", core, all_tiles) == [10, 0, -1]
    assert call("levels", {3: 30}, "bad") == [3]


@test("dwarves within the lead get in and an inside lever can be reached")
def _():
    folk = [
        {"id": 1, "inside": True},
        {"id": 2, "steps": 48},
        {"id": 3, "steps": 25, "last": "inner"},
    ]
    bridges = [{"id": 4, "what": "gate", "levers": [{"id": 5, "inside": True}]}]
    report = call("alarm", {"folk": folk, "bridges": bridges})
    assert report["ok"] is True
    assert (report["n_in"], report["n_out"], report["n_left"], report["n_late"]) == (1, 2, 0, 0)
    assert report["left"] == report["bad"] == []
    assert report["line"] == "alarm test: all 3 get in, every lever can be reached from the inside"


@test("alarm reasons follow stays, no way, and the last bridge lead")
def _():
    folk = [
        {"id": 8, "name": "Still", "steps": 3, "stays": True},
        {"id": 4, "name": "Lost"},
        {"id": 7, "name": "Far", "steps": 49, "last": "other"},
        {"id": 2, "name": "Stuck", "stays": True},
        {"id": 6, "name": "Late", "steps": 26, "last": "inner"},
        {"id": 5, "steps": 48, "last": "other"},
    ]
    report = call("alarm", {"folk": folk})
    assert report["ok"] is False
    assert (report["n_in"], report["n_out"], report["n_left"], report["n_late"]) == (0, 6, 5, 2)
    assert report["left"] == [
        {"id": 2, "name": "Stuck", "why": "cannot walk"},
        {"id": 4, "name": "Lost", "why": "no way"},
        {"id": 7, "name": "Far", "steps": 49, "why": "too far"},
        {"id": 6, "name": "Late", "steps": 26, "why": "too far"},
        {"id": 8, "name": "Still", "steps": 3, "why": "cannot walk"},
    ]
    assert report["line"] == "alarm test: 5 of 6 would be left out (Stuck: cannot walk, Lost: no way, Far: too far)"


@test("the alarm keeps eight sorted rows and counts everyone left out")
def _():
    folk = [{"id": i, "name": f"D{i}", "steps": 50 + i // 2} for i in range(1, 13)]
    folk.append({"id": 13, "name": "Lost"})
    report = call("alarm", {"folk": folk})
    assert report["n_left"] == 13
    assert report["n_late"] == 12
    assert [row["id"] for row in report["left"]] == [13, 12, 10, 11, 8, 9, 6, 7]


@test("outside levers are bad unless players pull them, and empty links are counted")
def _():
    bad = {"id": 10, "what": "inner", **tile(3, 4, 5), "up": True, "levers": [{"id": 1, "inside": False}]}
    player = {**bad, "id": 30, "players": True}
    linked = {**bad, "id": 31, "levers": [{"inside": False}, {"inside": True}]}
    folk = [{"inside": True}]
    bridges = [bad, player, linked, {"id": 32, "what": "gate"}, {"id": 33, "players": True, "levers": []}]
    report = call("alarm", {"folk": folk, "bridges": bridges})
    assert (report["n_bad"], report["unlinked"], report["hands"], report["ok"]) == (1, 2, True, False)
    assert report["bad"] == [{"id": 10, "what": "inner", **tile(3, 4, 5)}]
    assert report["line"] == "alarm test: the lever of 1 gate can't be reached from the inside"

    report = call("alarm", {"folk": folk, "bridges": [{**bad, "id": i} for i in range(10, 20)]})
    assert report["n_bad"] == 10
    assert [bridge["id"] for bridge in report["bad"]] == list(range(10, 18))


@test("no hands and bad levers stay visible when names make the line long")
def _():
    no_hands = call("alarm", {"folk": [{"steps": 1}], "bridges": [{"players": True}]})
    assert (no_hands["hands"], no_hands["ok"], no_hands["n_left"]) == (False, False, 0)
    assert no_hands["line"] == "alarm test: nobody inside to pull a lever"
    assert call("alarm", {})["hands"] is True

    folk = [{"id": i, "name": char * 30, "stays": True} for i, char in enumerate("ABC")]
    bridges = [{"what": "gate", "levers": [{"inside": False}]} for _ in range(2)]
    report = call("alarm", {"folk": folk, "bridges": bridges})
    line = report["line"]
    assert line.startswith("alarm test: 3 of 3 would be left out (" + "A" * 24 + ": cannot walk")
    assert "A" * 25 not in line
    assert line.endswith("; the lever of 2 gates can't be reached from the inside; nobody inside to pull a lever")
    assert len(line) < 200


@test("a pile lies along the hall wall and skips the middle row")
def _():
    floor = {(x, y, 0) for x in range(6) for y in range(3)}
    probes = []

    def ok(x, y, z):
        probes.append((x, y, z))
        return (x, y, z) in floor

    center, upper, lower = tile(1, 1), tile(1, 0), tile(1, 2)
    answer = call("spots", [center, lower, upper], ok, 3, 1, center)
    assert answer == {**lower, "w": 3, "h": 1}
    assert len(probes) == len(set(probes))
    assert call("spots", [center], ok, 3, 1) is None


@test("spots turns boxes, keeps the first orientation on ties, and weighs z")
def _():
    origin = tile(0, 0)
    tall = {(x, y, 0) for x in range(2) for y in range(3)}
    assert call("spots", [origin], lambda *p: p in tall, 3, 2) == {**origin, "w": 2, "h": 3}
    assert call("spots", [origin], lambda *p: p in tall, 2, 1) == {**origin, "w": 2, "h": 1}

    high, same = tile(0, 0, 1), tile(8, 0)
    floor = {(0, 0, 1), (8, 0, 0)}
    assert call("spots", [high, same], lambda *p: p in floor, 1, 1) == {**high, "w": 1, "h": 1}
    assert call("spots", [high, same], lambda *p: p in floor, 1, 1, origin) == {**same, "w": 1, "h": 1}


@test("spots treats errors as blocked and never uses an unprobed tile as a wall")
def _():
    broken = LUA.eval("function() error('blocked') end")
    assert call("spots", [tile(0, 0)], broken, 1, 1) is None
    wall = LUA.eval("function(x, y) if y < 0 then error('blocked') end return y == 0 and x < 2 end")
    assert call("spots", [tile(0, 0)], wall, 2, 1) == {**tile(0, 0), "w": 2, "h": 1}

    probes = []

    def ok(x, y, z):
        probes.append((x, y, z))
        return x >= 12000 and y == 0

    assert call("spots", [tile(x, 0) for x in range(2, 12004, 2)], ok, 1, 1) is None
    assert len(probes) == len(set(probes)) == 6000


if __name__ == "__main__":
    sys.exit(finish())
