from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from lupa.lua53 import LuaRuntime, lua_type  # noqa: E402

__doc__ = "Exercise the fortress give-way ladder and its search helpers in Lua 5.3."

LUA = LuaRuntime(unpack_returned_tuples=True)
load_module = LUA.eval("""
function(src)
    local env = setmetatable({}, {__index = _G})
    local chunk = assert(load(src, 'ai-giveway', 't', env))
    chunk()
    return env
end
""")
GW = load_module((ROOT / "lua" / "ai-giveway.lua").read_text(encoding="utf-8"))
same_table = LUA.eval("rawequal")


def to_lua(value):
    if isinstance(value, dict):
        return LUA.table_from({key: to_lua(item) for key, item in value.items()})
    if isinstance(value, list):
        return LUA.table_from([to_lua(item) for item in value])
    return value


def to_python(value):
    if lua_type(value) != "table":
        return value
    entries = {key: to_python(item) for key, item in value.items()}
    if all(type(key) is int and 1 <= key <= len(entries) for key in entries):
        return [entries[index] for index in range(1, len(entries) + 1)]
    return entries


@test("needful recognizes essential kinds, shops, and explicit needs")
def needful_kinds():
    for kind in ("bedrooms", "dining", "hospital"):
        assert GW.needful(to_lua({"kind": kind})) is True
    for shop in ("Still", "Kitchen"):
        source = {"kind": "workshops", "shops": ["Forge", shop]}
        params = to_lua(source)
        assert GW.needful(params) is True
        assert to_python(params) == source
    assert GW.needful(to_lua({"kind": "workshops", "shops": ["Forge"]})) is False
    assert GW.needful(to_lua({"kind": "library", "urgent": True})) is True
    assert GW.needful(to_lua({"kind": "library", "need": ""})) is True
    assert GW.needful(to_lua({"kind": "library", "urgent": 1, "need": False})) is False


@test("number reductions follow the halves, quarters, and minimum for each kind")
def numeric_sizes():
    cases = [
        ("bedrooms", "rooms", 23, [11, 5, 2]),
        ("bedrooms", "rooms", 5, [2]),
        ("bedrooms", "rooms", 2, []),
        ("dining", "tables", 14, [7, 4]),
        ("tavern", "tables", 20, [10, 5, 4]),
        ("hospital", "beds", 12, [6, 4]),
        ("barracks", "beds", 9, [4]),
        ("tombs", "coffins", 18, [9, 4]),
        ("library", "bookcases", 8, [4]),
    ]
    for kind, field, amount, expected in cases:
        source = {"kind": kind, field: amount, "labels": ["west"]}
        params = to_lua(source)
        copies = GW.smaller(params)
        assert to_python(copies) == [dict(source, **{field: size}) for size in expected]
        for index in range(1, len(expected) + 1):
            assert not same_table(copies[index], params)
            assert not same_table(copies[index].labels, params.labels)
        assert to_python(params) == source


@test("fixed-size requests are exempt and dormitory bedrooms stop at four")
def size_limits():
    for flag in ("ruler", "royal", "grand", "mood", "crossbows"):
        source = {"kind": "bedrooms", "rooms": 23, flag: True}
        params = to_lua(source)
        assert to_python(GW.smaller(params)) == []
        assert to_python(params) == source
    params = to_lua({"kind": "bedrooms", "rooms": 23, "dormitory": True})
    assert [copy["rooms"] for copy in to_python(GW.smaller(params))] == [11, 5, 4]
    assert to_python(GW.smaller(to_lua({"kind": "bedrooms", "rooms": 4, "dormitory": True}))) == []
    for source in ({"kind": "bedrooms"}, {"kind": "bedrooms", "rooms": "23"}, {"kind": "office", "rooms": 23}):
        assert to_python(GW.smaller(to_lua(source))) == []


@test("storage keeps fresh ordered prefixes and never repeats the original size")
def storage_prefixes():
    source = {"kind": "storage", "piles": ["wood", "stone", "food", "bars", "cloth"]}
    params = to_lua(source)
    copies = GW.smaller(params)
    assert [copy["piles"] for copy in to_python(copies)] == [["wood", "stone", "food"], ["wood"]]
    copies[1].piles[1] = "changed"
    assert copies[2].piles[1] == "wood"
    assert to_python(params) == source
    assert to_python(GW.smaller(to_lua({"kind": "storage", "piles": ["wood"]}))) == []


@test("workshop prefixes keep essential shops first in their original order")
def workshop_prefixes():
    source = {"kind": "workshops", "shops": ["Forge", "Bowyer", "Craft", "Quern", "Still"],
              "spare": 3, "spare_for": ["Forge"]}
    params = to_lua(source)
    copies = to_python(GW.smaller(params))
    assert copies == [
        {"kind": "workshops", "shops": ["Still", "Forge", "Bowyer"], "spare": 0},
        {"kind": "workshops", "shops": ["Still"], "spare": 0},
    ]
    assert to_python(params) == source
    params = to_lua({"kind": "workshops", "shops": ["Forge", "Kitchen", "Bowyer", "Craft", "Still", "Quern"]})
    assert [copy["shops"] for copy in to_python(GW.smaller(params))] == [
        ["Kitchen", "Still", "Forge"], ["Kitchen"],
    ]


@test("plain form retains the allowed style keys and clears customs")
def plain_form():
    kept = {"smooth": False, "statues": 2, "entry_door": "west", "spacing": 3, "orient": "north"}
    source = {"kind": "dining", "tables": 14, "style": dict(kept, hall="grand", pillars=True), "customs": ["crest"]}
    params = to_lua(source)
    copy = GW.plainer(params)
    assert to_python(copy) == {"kind": "dining", "tables": 14, "style": dict(kept, hall="plain")}
    assert not same_table(copy.style, params.style)
    assert GW.plainer(copy) is None
    assert GW.plainer(to_lua({"style": kept})) is None
    assert to_python(GW.plainer(to_lua({"style": kept, "customs": False}))) == {"style": dict(kept, hall="plain")}
    assert to_python(params) == source


@test("levels keep hint order, deduplicate whole elevations, and stop at twelve")
def level_order():
    hint_values = [172, 170, 172, 178, 170.5, "171"]
    own_values = [171, 172, 173, 174, 177, 178]
    hints, own = to_lua(hint_values), to_lua(own_values)
    assert to_python(GW.levels(hints, own, 177)) == [172, 170, 171, 173, 174, 177]
    assert to_python(hints) == hint_values
    assert to_python(own) == own_values
    assert to_python(GW.levels(to_lua([0, -1]), to_lua(list(range(1, 20))), None)) == [0, -1, *range(1, 11)]
    assert to_python(GW.levels(None, to_lua([8, 7]), "bad")) == [8, 7]


@test("bedroom rungs give way in order and keep independent floor hints")
def bedroom_ladder():
    source = {
        "kind": "bedrooms", "rooms": 23, "floor": {"elevs": [172, 170], "anchor": "west"},
        "style": {"hall": "wide", "smooth": True}, "customs": ["alcove"],
    }
    params, own = to_lua(source), to_lua([171, 172, 173, 174])
    ladder = GW.rungs(params, own, 177)
    plan = to_python(ladder)
    assert len(plan) == 11
    assert [rung["params"]["rooms"] for rung in plan] == [23, 11, 5, 2, 2, 23, 11, 5, 2, 2, 2]
    assert [rung["key"] for rung in plan] == [
        f"{index}:rooms={rung['params']['rooms']}" for index, rung in enumerate(plan, 1)
    ]
    assert [rung["gave"] for rung in plan] == [
        ["level"],
        *([["level", "size"]] * 3),
        ["level", "size", "form"],
        ["level", "second stair"],
        *([["level", "size", "second stair"]] * 3),
        ["level", "size", "second stair", "side steps"],
        ["level", "size", "form", "second stair", "side steps"],
    ]
    for index, rung in enumerate(plan, 1):
        assert rung["floor"] is True
        assert rung["kept"] is (index <= 5)
        assert rung["steps"] is (index <= 9)
        request = rung["params"]
        plain = {"forms": False} if index in (5, 11) else {}      # (the wide halls' own way down was tried before)
        assert request["floor"] == {"elevs": [172, 170, 171, 173, 174], "anchor": "west", **plain}
        if index in (5, 11):
            assert request["style"] == {"hall": "plain", "smooth": True}
            assert "customs" not in request
        else:
            assert request["style"] == source["style"]
            assert request["customs"] == source["customs"]
        assert not same_table(ladder[index].params.floor, params.floor)
        assert not same_table(ladder[index].params.floor.elevs, params.floor.elevs)
    ladder[1].params.floor.elevs[1] = 99
    assert ladder[2].params.floor.elevs[1] == 172
    assert to_python(params) == source
    assert to_python(own) == [171, 172, 173, 174]


@test("library rungs retain both stairs and omit the level rung without new elevations")
def library_ladder():
    params = to_lua({"kind": "library", "bookcases": 10, "floor": {"elevs": [6, 5, 6]}, "style": {"hall": "wide"}})
    plan = to_python(GW.rungs(params, to_lua([5, 6, 7]), 6))
    assert [rung["key"] for rung in plan] == ["1:bookcases=5", "2:bookcases=4", "3:bookcases=4"]
    assert [rung["gave"] for rung in plan] == [["size"], ["size"], ["size", "form"]]
    assert all(rung["floor"] and rung["kept"] and rung["steps"] for rung in plan)
    assert all(rung["params"]["floor"]["elevs"] == [6, 5] for rung in plan)
    assert to_python(params.floor.elevs) == [6, 5, 6]


@test("a needful project without a reduction uses full size for form and stair rungs")
def full_size_ladder():
    source = {"kind": "bedrooms", "rooms": 2, "style": {"hall": "wide"}}
    params = to_lua(source)
    plan = to_python(GW.rungs(params, to_lua([170]), 177))
    assert [rung["gave"] for rung in plan] == [
        ["form"], ["second stair"], ["second stair", "side steps"], ["form", "second stair", "side steps"],
    ]
    assert all(rung["params"]["rooms"] == 2 and not rung["floor"] for rung in plan)
    assert to_python(params) == source
    assert to_python(GW.rungs(to_lua({"kind": "library", "bookcases": 4}), None, None)) == []
    shops = to_lua({"kind": "workshops", "shops": ["Forge", "Bowyer", "Still"]})
    assert [rung["key"] for rung in to_python(GW.rungs(shops, None, None))][:2] == ["1:shops=2", "2:shops=1"]


@test("walk wraps from a remembered index and returns the successful place")
def walk_wraps():
    source = [{"key": key} for key in ("a", "b", "c", "d")]
    ladder = to_lua(source)
    destination = to_lua({"x": 12})
    calls = []

    def search(rung):
        calls.append(rung.key)
        return destination if rung.key == "a" else None

    GW.remember("bedrooms", 3, 1000)
    place, index, tried = GW.walk(ladder, search, lambda: 0, GW.recall("bedrooms", 1001), None)
    GW.forget()
    assert same_table(place, destination) and index == 1
    assert calls == ["c", "d", "a"]
    assert [failure["key"] for failure in to_python(tried)] == ["c", "d"]
    assert to_python(ladder) == source


@test("walk stops at the time limit and always tries the first rung")
def walk_budget():
    ladder = to_lua([{"key": "a"}, {"key": "b"}, {"key": "c"}])
    times = iter([10, 11, 12])
    place, index, tried = GW.walk(ladder, lambda rung: None, times.__next__, 3, None)
    assert place is None and index == 2
    assert [failure["key"] for failure in to_python(tried)] == ["c", "a"]
    place, index, tried = GW.walk(ladder, lambda rung: None, lambda: 7, 20, 0)
    assert place is None and index == 2
    assert [failure["key"] for failure in to_python(tried)] == ["a"]


@test("walk records a search error and reports exhaustion after one circuit")
def walk_errors():
    ladder = to_lua([{"key": "a"}, {"key": "b"}, {"key": "c"}])
    search = LUA.eval("""
    function(rung)
        if rung.key == 'b' then error('bad search', 0) end
        if rung.key == 'c' then return false end
    end
    """)
    place, index, tried = GW.walk(ladder, search, lambda: 0, 2, 1)
    assert place is None and index is None
    assert to_python(tried) == [
        {"key": "b", "why": "bad search"}, {"key": "c", "why": "no place"}, {"key": "a", "why": "no place"},
    ]


@test("memory expires by kind and clears on rollback, nil index, or forget")
def memory_lifetime():
    GW.forget()
    GW.remember("bedrooms", 3, 100)
    GW.remember("dining", 2, 200)
    assert GW.recall("bedrooms", 100 + 33600 - 1) == 3
    assert GW.recall("bedrooms", 100 + 33600) is None
    assert GW.recall("bedrooms", 100) is None
    assert GW.recall("dining", 200) == 2
    assert GW.recall("dining", 199) is None
    assert GW.recall("dining", 200) is None
    GW.remember("dining", 4, 300)
    GW.remember("dining", None, None)
    GW.remember("hospital", 1, 300)
    assert GW.recall("dining", 301) is None
    assert GW.recall("hospital", 301) == 1
    GW.forget()
    assert GW.recall("hospital", 301) is None


@test("touches returns each hit box in input order with inclusive edges")
def touched_boxes():
    cell_values = [{"x": 3, "y": 4}, [4, 5], "bad", [50, 50]]
    box_values = [
        [3, 4, 4, 5, 9, "both"],
        [3, 4, 4, 5, 8, "other level"],
        {"x1": 4, "y1": 5, "x2": 4, "y2": 5, "z": 9, "label": "corner"},
        [6, 6, 7, 7, 9, "miss"],
        [3, "bad", 4, 5, 9],
    ]
    cells, boxes = to_lua(cell_values), to_lua(box_values)
    hits = GW.touches(cells, boxes, 9)
    assert to_python(hits) == [box_values[0], box_values[2]]
    assert same_table(hits[1], boxes[1]) and same_table(hits[2], boxes[3])
    assert to_python(cells) == cell_values
    assert to_python(boxes) == box_values


@test("words joins concessions in order and handles an empty list")
def concession_words():
    gave = to_lua(["level", "size"])
    assert GW.words(gave) == "gave way: level, size"
    assert to_python(gave) == ["level", "size"]
    assert GW.words(to_lua([])) == ""


@test("public functions tolerate nil, numbers, strings, and malformed fields")
def junk_inputs():
    for junk in (None, 17, "junk"):
        assert GW.needful(junk) is False
        assert to_python(GW.smaller(junk)) == []
        assert GW.plainer(junk) is None
        assert to_python(GW.levels(junk, junk, junk)) == []
        assert to_python(GW.rungs(junk, junk, junk)) == []
        place, index, tried = GW.walk(junk, junk, junk, junk, junk)
        assert place is None and index is None and to_python(tried) == []
        GW.remember(junk, junk, junk)
        assert GW.recall(junk, junk) is None
        assert to_python(GW.touches(junk, junk, junk)) == []
        assert GW.words(junk) == ""
    params = to_lua({"kind": "workshops", "shops": 12, "floor": "bad", "style": 17})
    assert GW.needful(params) is False
    assert GW.plainer(params) is None
    assert to_python(GW.rungs(params, None, None)) == []
    place, index, tried = GW.walk(to_lua([{"key": "a"}, {"key": "b"}]), "bad", "bad", "bad", "bad")
    assert place is None and index == 2
    assert [failure["key"] for failure in to_python(tried)] == ["a"]
    GW.forget()


if __name__ == "__main__":
    sys.exit(finish())
