from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

# Test hall form rules and stair-relative geometry with Lua 5.3.
from lupa.lua53 import LuaRuntime  # noqa: E402

LUA = LuaRuntime()
LUA_TYPE = LUA.eval("type")
HALL = LUA.eval("setmetatable({}, {__index = _G})")
LUA.execute(
    "local src, env = ...; assert(load(src, 'ai-hallforms', 't', env))()",
    (ROOT / "lua" / "ai-hallforms.lua").read_text(encoding="utf-8"),
    HALL,
)


def to_lua(value):
    if isinstance(value, dict):
        return LUA.table_from({key: to_lua(item) for key, item in value.items()})
    if isinstance(value, list):
        return LUA.table_from([to_lua(item) for item in value])
    return value


def to_python(value):
    if LUA_TYPE(value) != "table":
        return value
    entries = dict(value.items())
    indices = range(1, len(entries) + 1)
    if all(index in entries for index in indices):
        return [to_python(entries[index]) for index in indices]
    return {key: to_python(item) for key, item in entries.items()}


def run(run_id=1, **fields):
    return dict(id=run_id, parent=0, ox=0, oy=0, dx=1, dy=0, len=10, node=3) | fields


def wide_floor(**fields):
    return to_lua({"runs": [run(**({"half": 2, "shoulder": True} | fields))], "slots": []})


def cloister_runs():
    return [
        run(1),
        run(2, parent=1, ox=12, dx=0, dy=1),
        run(3, parent=2, ox=12, oy=12, dx=-1, len=5),
        run(4, parent=3, ox=5, oy=12, dx=0, dy=-1, len=6),
    ]


def points(pairs):
    return [{"x": x, "y": y} for x, y in pairs]


@test("guarded cross uses the run limit for sight and returns fresh rules")
def guarded_cross():
    form = to_lua({"name": "guarded_cross", "wide": True})
    expected = {"name": "guarded_cross", "halves": [1], "landing_gap": 1, "courts": [3], "sight": 37}
    result = HALL.rules(form, 37)
    assert to_python(result) == expected
    result.halves[1] = 2
    result.courts[1] = 7
    assert to_python(HALL.rules(form, 37)) == expected
    assert to_python(form) == {"name": "guarded_cross", "wide": True}


@test("cloister asks for twelve lanes and a walk landing")
def cloister():
    assert to_python(HALL.rules(to_lua({"name": "cloister"}), 37)) == {
        "name": "cloister", "halves": [1], "landing_gap": 1, "courts": [3], "lanes": 12, "landing": "walk",
    }


@test("street tries a five-wide hall first and keeps landing pillars")
def street():
    assert to_python(HALL.rules(to_lua({"name": "street", "wide": False}), 37)) == {
        "name": "street", "halves": [2, 1], "landing_gap": 1, "courts": [5], "landing": "pillars",
    }


@test("bends adds a four-bedroom spur when spur is one")
def bends():
    expected = {"name": "bends", "halves": [1], "landing_gap": 1, "courts": [3]}
    for spur in (None, "1", 0, True):
        assert to_python(HALL.rules(to_lua({"name": "bends", "spur": spur}), 37)) == expected
    assert to_python(HALL.rules(to_lua({"name": "bends", "spur": 1}), 37)) == (
        expected | {"spur": {"rooms": 4, "kinds": {"bedrooms": True}}}
    )


@test("crosscuts asks for twelve lanes")
def crosscuts():
    assert to_python(HALL.rules(to_lua({"name": "crosscuts"}), 37)) == {
        "name": "crosscuts", "halves": [1], "landing_gap": 1, "courts": [3], "lanes": 12,
    }


@test("courts tries a seven-wide court before a five-wide court")
def courts():
    assert to_python(HALL.rules(to_lua({"name": "courts"}), 37)) == {
        "name": "courts", "halves": [1], "landing_gap": 1, "courts": [7, 5],
    }


@test("junk and unknown forms have no rules")
def junk_forms():
    for form in (None, False, 1, "street", {}, {"name": 3}, {"name": []}, {"name": "unknown"}):
        assert HALL.rules(to_lua(form), 30) is None


@test("half and core use the default width for junk and narrow pending shoulders")
def halves_and_cores():
    for bad_run in (None, True, 0, "run"):
        assert HALL.half_of(bad_run) == HALL.core_of(bad_run) == 1
    for half, expected in ((None, 1), (0, 0), (1, 1), (2, 2), ("2", 1), (7, 1), (1.5, 1)):
        record = to_lua({"half": half})
        assert HALL.half_of(record) == HALL.core_of(record) == expected
        record.shoulder = True
        assert HALL.core_of(record) == (1 if expected == 2 else expected)
    assert HALL.core_of(to_lua({"half": 2, "shoulder": 1})) == 2


@test("only the four corners of a five-wide pillar landing are kept")
def kept_landing():
    floor = to_lua({"landing": "pillars", "steps": [[0, 0]]})
    assert not HALL.kept(floor, 2, 2)
    floor.steps[2] = to_lua({"x": 1, "y": 0})
    for x in range(-3, 4):
        for y in range(-3, 4):
            assert HALL.kept(floor, x, y) == (abs(x) == abs(y) == 2)
    assert not HALL.kept(floor, "2", 2)
    floor.landing = "walk"
    assert not HALL.kept(floor, 2, 2)
    assert not HALL.kept(None, 2, 2)


@test("east shoulders keep landing corners and leave room beside a dead slot's gate")
def east_shoulders():
    floor = wide_floor()
    piece = to_python(HALL.work(floor))
    assert piece["pillars"] == points([(2, -2), (2, 2), (5, -2), (5, 2), (9, -2), (9, 2)])
    floor.slots[1] = to_lua({"run": 1, "side": 1, "u": 6, "w": 1, "d": 2, "dead": True, "gate": {"a": 6, "b": 6}})
    assert to_python(HALL.work(floor)) == {
        "run": 1, "what": "shoulder", "from": 2, "to": 11,
        "tiles": points([
            (3, -2), (3, 2), (4, -2), (4, 2), (5, 2), (6, -2), (6, 2), (7, -2), (7, 2),
            (8, -2), (8, 2), (10, -2), (10, 2), (11, -2), (11, 2),
        ]),
        "pillars": points([(2, -2), (2, 2), (5, -2), (9, -2), (9, 2)]),
    }
    floor.steps = to_lua([[0, 0], [1, 0]])
    piece = to_python(HALL.work(floor))
    assert all(tile["x"] > 2 for tile in piece["tiles"] + piece["pillars"])


@test("two five-column pieces finish the shoulders")
def shoulder_pieces():
    floor = wide_floor()
    opts = to_lua({"most": 5, "pillar": 3})
    first = HALL.work(floor, opts)
    assert (first["from"], first.to) == (2, 6)
    assert to_python(first.pillars) == points([(2, -2), (2, 2), (4, -2), (4, 2)])
    assert HALL.widened(floor, first) is True
    assert floor.runs[1].shoulder is True
    second = HALL.work(floor, opts)
    assert (second["from"], second.to) == (7, 11)
    assert to_python(second.pillars) == points([(7, -2), (7, 2), (10, -2), (10, 2)])
    assert HALL.widened(floor, second) is True
    assert floor.runs[1].wide_to == 11
    assert floor.runs[1].shoulder is None
    assert HALL.work(floor, opts) is None


@test("north shoulders turn the east tiles and keep their order")
def north_shoulders():
    east = to_python(HALL.work(wide_floor()))
    north = to_python(HALL.work(wide_floor(dx=0, dy=-1)))
    for key in ("tiles", "pillars"):
        assert north[key] == points([(tile["y"], -tile["x"]) for tile in east[key]])
    for key in ("run", "what", "from", "to"):
        assert north[key] == east[key]


@test("court widening comes first and divides the rim from its corner pillars")
def court_work():
    floor = wide_floor(ox=14, oy=4, len=2, node=5, court=7)
    piece = HALL.work(floor)
    assert to_python(piece) == {
        "run": 1, "what": "court",
        "tiles": points([
            (14 + u, 4 + v) for u in range(-3, 4) for v in range(-3, 4)
            if max(abs(u), abs(v)) == 3 and min(abs(u), abs(v)) < 3
        ]),
        "pillars": points([(11, 1), (11, 7), (17, 1), (17, 7)]),
    }
    assert HALL.widened(floor, piece) is True
    assert floor.runs[1].court_dug is True
    shoulders = HALL.work(floor)
    assert shoulders.what == "shoulder"
    assert (shoulders["from"], shoulders.to) == (3, 4)


@test("widening keeps its high-water mark")
def width_changes():
    floor = wide_floor(node=5, len=5, wide_to=5)
    record = floor.runs[1]
    for piece in (None, {}, {"run": 2, "what": "court"}, {"run": 1, "what": "shoulder", "to": "7"}):
        assert HALL.widened(floor, to_lua(piece)) is False
    assert record.wide_to == 5 and record.court_dug is None and record.shoulder is True
    assert HALL.widened(floor, to_lua({"run": 1, "what": "shoulder", "to": 4})) is True
    assert record.wide_to == 5
    assert HALL.widened(floor, to_lua({"run": 1, "what": "shoulder", "to": 7})) is True
    assert record.wide_to == 7 and record.shoulder is None


@test("the cloister's last run has a three-column gap unless a room blocks it")
def cloister_gap():
    floor = to_lua({"runs": cloister_runs(), "slots": []})
    expected = {
        "a": 4, "b": 1, "gap": 3,
        "tiles": points([(4, 4), (5, 4), (6, 4), (4, 3), (5, 3), (6, 3), (4, 2), (5, 2), (6, 2)]),
    }
    assert to_python(HALL.ring_gap(floor, 4)) == expected
    assert to_python(HALL.ring_gaps(floor)) == [expected]
    assert HALL.ring_gap(floor, 4, 3) == (None, "nothing ahead")
    assert HALL.ring_gap(floor, 1) == (None, "joined")
    floor.slots[1] = to_lua({"run": 1, "side": 1, "u": 4, "w": 1, "d": 1, "dead": True})
    assert HALL.ring_gap(floor, 4) == (None, "a room stands in it")
    floor.slots[1] = to_lua({"side": 0, "axial": True, "rect": {"x1": 6, "y1": 4, "x2": 6, "y2": 4}})
    assert HALL.ring_gap(floor, 4) == (None, "a room stands in it")
    assert to_python(HALL.ring_gaps(floor)) == []


@test("gaps can reach the hub and are sorted by distance and source id")
def hub_gaps():
    floor = to_lua({"runs": [
        run(9, ox=8, dx=-1, len=2), run(2, ox=-8, len=2), run(7, oy=6, dx=0, dy=-1, len=2),
    ]})
    gaps = to_python(HALL.ring_gaps(floor))
    assert [(gap["a"], gap["b"], gap["gap"]) for gap in gaps] == [(7, 0, 1), (2, 0, 3), (9, 0, 3)]
    assert gaps[0]["tiles"] == points([(-1, 2), (0, 2), (1, 2)])
    floor.steps = to_lua([[0, 0], [0, 1]])
    floor.landing = "pillars"
    assert HALL.ring_gap(floor, 7) == (None, "joined")

    floor = to_lua({"runs": [run(1, ox=8)]})
    assert HALL.ring_gap(floor, 1) == (None, "nothing ahead")
    for closed in ("released", "terminus"):
        floor.runs[1].closed = closed
        assert HALL.ring_gap(floor, 1) == (None, "no open end")
    floor.runs[1].closed = None
    floor.runs[1].len = 0
    assert HALL.ring_gap(floor, 1) == (None, "no open end")


@test("a gap can meet a finished shoulder or an opened court")
def dug_targets():
    floor = to_lua({"runs": [run(1, oy=3, len=2), run(2, ox=6, oy=1, half=2, shoulder=True, wide_to=9)]})
    assert HALL.ring_gap(floor, 1) == (None, "nothing ahead")
    floor.runs[2].shoulder = None
    gap = HALL.ring_gap(floor, 1)
    assert (gap.b, gap.gap) == (2, 4)

    floor = to_lua({"runs": [run(1, oy=5, len=2), run(2, ox=8, oy=5, node=5, court=7)]})
    assert HALL.ring_gap(floor, 1).gap == 2
    floor.runs[2].court_dug = True
    assert HALL.ring_gap(floor, 1).gap == 1


@test("queries leave records untouched and tolerate junk entries")
def read_only_queries():
    original = {
        "runs": [False, run(5, closed="released", half=2, shoulder=True), run(6, len=0, half=2, shoulder=True)]
        + cloister_runs() + [run(8, ox=20, oy=20, half=2, shoulder=True)],
        "slots": ["junk", {"run": 8, "side": 1, "gate": True}],
        "steps": [True, {"x": "junk"}, [0, 0]],
        "landing": "pillars",
    }
    floor = to_lua(original)
    opts = to_lua({"most": "junk", "pillar": 0})
    assert HALL.work(floor, opts).run == 8
    assert not HALL.kept(floor, 2, 2)
    assert HALL.half_of(floor.runs[8]) == 2
    assert HALL.core_of(floor.runs[8]) == 1
    assert HALL.ring_gap(floor, 4).gap == 3
    assert len(to_python(HALL.ring_gaps(floor))) == 1
    assert to_python(floor) == original
    assert to_python(opts) == {"most": "junk", "pillar": 0}
    assert HALL.work(False, True) is None
    assert to_python(HALL.ring_gaps("junk")) == []


if __name__ == "__main__":
    sys.exit(finish())
