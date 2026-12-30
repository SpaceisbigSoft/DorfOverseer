"""(0.120, wave 3) The nearest soil field for a first farm and the hall to it (lua/ai-farmfield.lua), on made-up maps.

    python tests/test_120_farmfield.py
"""
from __future__ import annotations

import sys
from pathlib import Path

from harness import finish, need_lua, test

need_lua()
from lupa.lua53 import LuaRuntime  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

lua = LuaRuntime(unpack_returned_tuples=True)
farmfield = lua.execute(
    """
    local src = ...
    local env = setmetatable({}, {__index=_G})
    assert(load(src,'ai-farmfield','t',env))()
    return env
    """,
    (ROOT / "lua" / "ai-farmfield.lua").read_text(encoding="utf-8"),
)
as_lua_function = lua.eval(
    "function(callback) return function(...) return callback(...) end end"
)


def rectangle(x, y, w, h):
    return {(nx, ny) for ny in range(y, y + h) for nx in range(x, x + w)}


def map_rows(width, height, stair, fields=(), openings=()):
    rows = [["#"] * width for _ in range(height)]
    for field in fields:
        for x, y in rectangle(*field):
            rows[y][x] = "S"
    for x, y in openings:
        rows[y][x] = "."
    sx, sy = stair
    rows[sy][sx] = "X"
    return ["".join(row) for row in rows]


def check_found(result, stair, tile):
    hall = [
        (result.hall[index].x, result.hall[index].y)
        for index in range(1, len(result.hall) + 1)
    ]
    assert 0 < len(hall) == result.len
    assert len(set(hall)) == len(hall)

    sx, sy = stair
    for (px, py), (x, y) in zip([stair, *hall[:-1]], hall):
        assert abs(x - px) + abs(y - py) == 1
        assert (x, y) != stair and tile(x, y) in "#S"
        for nx, ny in rectangle(x - 1, y - 1, 3, 3) - {(x, y)}:
            if max(abs(nx - sx), abs(ny - sy)) > 1:
                assert tile(nx, ny) in "#S"

    x, y, w, h = result.x, result.y, result.w, result.h
    field = rectangle(x, y, w, h)
    ring = rectangle(x - 1, y - 1, w + 2, h + 2) - field
    assert result.tiles == w * h
    assert all(tile(nx, ny) == "S" for nx, ny in field)
    assert field.isdisjoint(rectangle(sx - 1, sy - 1, 3, 3))
    assert field.isdisjoint(hall)
    assert ring.isdisjoint(hall[:-1])
    assert all(tile(nx, ny) in "#S" or (nx, ny) == hall[-1] for nx, ny in ring)
    hx, hy = hall[-1]
    assert any(abs(nx - hx) + abs(ny - hy) == 1 for nx, ny in field)


def search(rows, **options):
    (stair,) = [
        (x, y)
        for y, row in enumerate(rows)
        for x, symbol in enumerate(row)
        if symbol == "X"
    ]
    calls = {"dig": {}, "rim": {}, "soil": {}}

    def tile(x, y):
        if 0 <= y < len(rows) and 0 <= x < len(rows[y]):
            return rows[y][x]
        return "."

    def predicate(name, allowed):
        counts = calls[name]

        def lookup(x, y):
            point = (x, y)
            assert point != stair
            counts[point] = counts.get(point, 0) + 1
            return tile(x, y) in allowed

        return as_lua_function(lookup)

    if "late" in options:
        options["late"] = as_lua_function(options["late"])

    ask = lua.table_from(
        {
            "sx": stair[0],
            "sy": stair[1],
            "dig": predicate("dig", "#S"),
            "rim": predicate("rim", "#S"),
            "soil": predicate("soil", "S"),
            **options,
        }
    )
    value = farmfield.search(ask)
    result, reason = value if isinstance(value, tuple) else (value, None)
    if result is not None:
        check_found(result, stair, tile)
    return result, reason, calls


@test("The nearest legal field beside the stair needs one hall tile")
def _():
    rows = map_rows(18, 14, (3, 7), fields=((5, 4, 10, 6),))
    result, reason, _ = search(rows)
    assert reason is None and result is not None
    assert (result.x, result.y, result.w, result.h, result.len) == (5, 4, 10, 6, 1)


@test("The only 3x3 soil pocket starts 16 tiles from the stair")
def _():
    rows = map_rows(25, 13, (3, 6), fields=((19, 5, 3, 3),))
    result, reason, _ = search(rows)
    assert reason is None and result is not None
    assert (result.x, result.y, result.w, result.h, result.len) == (19, 5, 3, 3, 15)

    result, reason, _ = search(rows, max_hall=14)
    assert result is None and reason == "no soil in reach"


@test("The larger field wins at eight extra hall tiles and loses at nine")
def _():
    for big_x, expected_tiles, expected_len in ((5, 60, 9), (4, 9, 1)):
        rows = map_rows(
            34, 19, (24, 9), fields=((26, 8, 3, 3), (big_x, 6, 10, 6))
        )
        result, reason, _ = search(rows)
        assert reason is None and result is not None
        assert (result.tiles, result.len) == (expected_tiles, expected_len)


@test("A request for 15 tiles selects a 15-tile field when 60 also fit")
def _():
    rows = map_rows(18, 14, (3, 7), fields=((5, 4, 10, 6),))
    result, reason, _ = search(rows, want=15)
    assert reason is None and result is not None
    assert (result.w, result.h, result.tiles, result.len) == (5, 3, 15, 1)


@test("An open tile beside the straight route forces a detour")
def _():
    rows = map_rows(
        19, 15, (3, 7), fields=((13, 6, 3, 3),), openings=((8, 6),)
    )
    result, reason, _ = search(rows)
    assert reason is None and result is not None
    assert (result.x, result.y, result.tiles, result.len) == (13, 6, 9, 10)
    assert any(
        (result.hall[index].x, result.hall[index].y) == (8, 8)
        for index in range(1, result.len + 1)
    )


@test("A map without soil reports no soil in reach")
def _():
    rows = map_rows(12, 12, (5, 5))
    result, reason, _ = search(rows)
    assert result is None and reason == "no soil in reach"


@test("An immediate timeout returns time before checking the first hall tile for fields")
def _():
    rows = map_rows(18, 14, (3, 7), fields=((5, 4, 10, 6),))
    checks = 0

    def late():
        nonlocal checks
        checks += 1
        return True

    result, reason, calls = search(rows, late=late)
    assert result is None and reason == "time"
    assert checks == 1
    assert not calls["soil"]


@test("A timeout after finding a field returns the best field already found")
def _():
    rows = map_rows(18, 14, (3, 7), fields=((5, 4, 10, 6),))
    checks = 0

    def late():
        nonlocal checks
        checks += 1
        return checks == 3

    result, reason, _ = search(rows, late=late)
    assert reason is None and result is not None
    assert (result.tiles, result.len, checks) == (60, 1, 3)


@test("Plots cover every field size exactly with the specified piece dimensions")
def _():
    for index in range(1, len(farmfield.SIZES) + 1):
        size = farmfield.SIZES[index]
        w, h = size[1], size[2]
        pieces = farmfield.plots(w, h)
        if w % 5 == 0 and h % 3 == 0:
            dimensions = (5, 3)
        elif w % 3 == 0 and h % 5 == 0:
            dimensions = (3, 5)
        else:
            dimensions = (w, h)

        field = rectangle(0, 0, w, h)
        covered = set()
        for piece_index in range(1, len(pieces) + 1):
            piece = pieces[piece_index]
            assert (piece.w, piece.h) == dimensions
            cells = rectangle(piece.x, piece.y, piece.w, piece.h)
            assert cells <= field
            assert covered.isdisjoint(cells)
            covered.update(cells)
        assert covered == field


@test("Dig, rim and soil are each queried at most once per tile")
def _():
    rows = map_rows(34, 19, (24, 9), fields=((26, 8, 3, 3), (5, 6, 10, 6)))
    result, reason, calls = search(rows)
    assert reason is None and result is not None
    for counts in calls.values():
        assert counts and set(counts.values()) == {1}


if __name__ == "__main__":
    sys.exit(finish())
