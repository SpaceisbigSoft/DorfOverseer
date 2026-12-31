"""Tests for lua/ai-joins.lua (0.104.108): joining areas on one level.

Maps are drawn in text:  '#' rock, '.' passage floor, 'r' room floor (a zone
or building on it), '~' water, 'X' rock that can't be dug (a cavern wall).
"""
from __future__ import annotations

import sys
from pathlib import Path

try:
    from lupa.lua53 import LuaRuntime  # noqa: E402
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)

ROOT = Path(__file__).resolve().parent.parent
from lua_modules_util import module_src  # (13c lua-modules) the modules' sources, with lua/ai-util.lua
LUA = LuaRuntime(unpack_returned_tuples=True)
M = LUA.execute("local src = ...; local env = setmetatable({}, {__index = _G}); "
                "assert(load(src, 'ai-joins', 't', env))(); return env",
                module_src("ai-joins.lua"))

from harness import test, finish  # noqa: E402


def reader(rows):
    def T(x, y):
        if y < 0 or y >= len(rows) or x < 0 or x >= len(rows[y]):
            return None
        c = rows[y][x]
        return LUA.table_from({"open": c in ".r", "passage": c == ".", "rock": c == "#",
                               "danger": c == "~"})
    return T


def seeds(*pts):
    return LUA.table_from({i + 1: LUA.table_from({"x": x, "y": y}) for i, (x, y) in enumerate(pts)})


def dug(r):
    return {(r.tiles[i].x, r.tiles[i].y) for i in range(1, len(r.tiles) + 1)}


# Two halls on one level, 6 tiles of rock apart; each ends in a corridor stub.
TWO = [
    "##############################",   # 0
    "#.......########.......#######",   # 1
    "#.......########.......#######",   # 2
    "#.......########.......#######",   # 3
    "##############################",   # 4
]


@test("two areas on one level: joined, 2 wide but 1 wide at each end, only through rock")
def _():
    r, why, stats = M.plan_join(reader(TWO), seeds((1, 1), (20, 2)))
    assert r, why
    assert stats.areas == 2
    t = dug(r)
    assert all(TWO[y][x] == "#" for x, y in t), t
    assert (r["from"].x, r["to"].x) == (7, 16), (r["from"].x, r["to"].x)
    assert r.length == 8 and len(t) == 8 + 6, (r.length, len(t))   # 2 wide inside, doorways 1 wide


@test("one area: nothing to join")
def _():
    rows = ["#####", "#...#", "#####"]
    r, why, stats = M.plan_join(reader(rows), seeds((1, 1)))
    assert r is None and why == "one area"


@test("too far apart (over 20 tiles of rock): left alone")
def _():
    rows = ["#" * 40, "#..#" + "#" * 30 + "#..#", "#" * 40]
    r, why, _ = M.plan_join(reader(rows), seeds((1, 1), (36, 1)))
    assert r is None and "none within" in why, why


@test("never from or into a room, and never opening onto a room on the way")
def _():
    rows = [
        "##############",
        "#..###rr###..#",   # a room between them, right on the shortest line
        "#..########..#",
        "#..########..#",
        "#..########..#",
        "##############",
        "##############",
    ]
    r, why, _ = M.plan_join(reader(rows), seeds((1, 1), (12, 1), (6, 1)))
    assert r, why
    for x, y in dug(r):
        near = {rows[y + dy][x + dx] for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
        assert "r" not in near, (x, y)
    assert rows[r["from"].y][r["from"].x] == "." and rows[r["to"].y][r["to"].x] == "."


@test("water beside the only way: refused")
def _():
    rows = [
        "################",
        "#..#####~####..#",
        "################",
    ]
    r, why, _ = M.plan_join(reader(rows), seeds((1, 1), (14, 1)))
    assert r is None, "dug beside water"


@test("a dead-end corridor is preferred as an end over an equally near hall")
def _():
    rows = [
        "##############",
        "#....#########",   # 1  hall
        "#....#########",   # 2
        "#....#########",   # 3
        "#.############",   # 4  its corridor, ending in rock at (1,6)
        "#.############",   # 5
        "#.######...###",   # 6  the other area
        "########...###",   # 7
        "########...###",   # 8
        "##############",
    ]
    r, why, stats = M.plan_join(reader(rows), seeds((1, 1), (9, 7)))
    assert r, why
    assert stats.dead_ends == 1 and r.dead_end and (r["from"].x, r["from"].y) == (1, 6), \
        (r["from"].x, r["from"].y, stats.dead_ends)


# --- 0.104.109: widening 1-wide corridors -----------------------------------------------

LONG = [
    "####################",
    "#...##########...###",
    "#..............r.###",   # a 1-wide corridor from one hall to another (x4..13)
    "#...##########...###",
    "####################",
    "####################",
]


@test("widening: a 1-wide corridor gets a second row, its ends left as 1-wide doorways")
def _():
    r, why, n = M.plan_widen(reader(LONG), seeds((1, 1)))
    assert r, why
    t = dug(r)
    assert n == 1 and r.length == 10, (n, r.length)
    ys = {y for _, y in t}
    assert len(ys) == 1 and ys <= {1, 3}, t                    # one side only
    xs = sorted(x for x, _ in t)
    assert xs == list(range(5, 13)), xs                        # not beside the end tiles 4 and 13
    assert all(LONG[y][x] == "#" for x, y in t)


@test("widening: never beside other open space (it would breach a room) or water")
def _():
    rows = list(LONG)
    rows[0] = "#######rr###########"                            # a room beyond the north side's row
    rows[4] = "#########~##########"                           # water beyond the south side's row
    r, why, _ = M.plan_widen(reader(rows), seeds((1, 1)))
    assert r is None, dug(r)
    assert "open onto" in why or "water" in why, why


@test("0.104.116: a corridor whose new row is designated already is not asked again")
def _():
    base = reader(LONG)
    def T(x, y):
        t = base(x, y)
        if t is not None and y == 3 and x == 8:
            t.recent = True
        return t
    r, why, _ = M.plan_widen(T, seeds((1, 1)))
    assert r is None and "being widened" in why, why


@test("widening: short stretches (under 4) are left alone")
def _():
    rows = ["##########", "#...#.#..#", "#.......##", "#...#.#..#", "##########"]
    r, why, n = M.plan_widen(reader(rows), seeds((1, 1)))
    assert r is None and n == 0, (why, n)


@test("0.104.112: past the deadline nothing more is read and nothing is planned")
def _():
    reads = {"n": 0}
    base = reader(TWO)
    def T(x, y):
        reads["n"] += 1
        return base(x, y)
    LUA.execute("local M = ...; M.DEADLINE = os.clock() - 1", M)
    r, why, stats = M.plan_join(T, seeds((1, 1), (20, 2)))
    LUA.execute("local M = ...; M.DEADLINE = nil", M)
    assert r is None and reads["n"] < 20, (why, reads["n"])


@test("reserved ore is neither join rock nor open or planned space")
def _():
    reader = LUA.execute("""
        local M = ...
        local U, req, recent = M.reqscript('ai-util'), M.reqscript, M.recent_tiles
        local backup = U.ore_monument_lookup
        local B = {
            load_projects = function() return {list = {}} end,
            tile_info = function() return {shape = 'WALL'} end,
            natural_wall = function() return true end,
        }
        U.ore_monument_lookup = function()
            return function(x, y, z) return x == 5 and y == 5 and z == 11 end
        end
        M.reqscript = function(n) assert(n == 'ai-builder', n) return B end
        M.recent_tiles = function() return {} end
        local reader = M.game_reader(11)
        M.reqscript, M.recent_tiles, U.ore_monument_lookup = req, recent, backup
        return reader
    """, M)
    assert reader(1, 1).rock
    tile = reader(5, 5)
    assert not tile.rock and not tile.open and not tile.other


@test("held landmark rock is reserved and does not seed a join")
def _():
    read, step = LUA.execute("""
        local M = ...
        local p = {phase = 'landmark_wait', z = 11, anchor = {x = 5, y = 5}}
        local B = {
            load_projects = function() return {list = {p}} end,
            project_areas = function() return {{x1 = 3, y1 = 3, x2 = 8, y2 = 8, z = 11}} end,
            tile_info = function() return {shape = 'WALL'} end,
            natural_wall = function() return true end,
        }
        M.reqscript = function(n) assert(n == 'ai-builder', n) return B end
        M.recent_tiles = function() return {} end
        return M.game_reader(11), function() return M.join_levels(true) end
    """, M)
    assert read(5, 5).other and not read(1, 1).other
    result = step()
    assert result.ok and result.scanned == 0 and result.note == "no levels built yet", dict(result)


if __name__ == "__main__":
    finish()
