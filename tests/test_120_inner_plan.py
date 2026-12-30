from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

# Exercise inner bridge planning on tile maps and timed danger reports.
from collections import deque  # noqa: E402

from lupa.lua53 import LuaRuntime  # noqa: E402


LUA = LuaRuntime(unpack_returned_tuples=True)
LOAD = LUA.eval("""function(src, name)
    local env = setmetatable({}, {__index = _G})
    assert(load(src, name, 't', env))()
    return env
end""")
PLAN = LOAD((ROOT / "lua" / "ai-inner-plan.lua").read_text(encoding="utf-8"), "@lua/ai-inner-plan.lua")

NEIGHBORS = [(dx, dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy]
CAN_REACH = "one of the fort's own can still reach it"
NO_DANGER = "no danger is on its far side"


def tbl(data):
    return LUA.table_from(data, recursive=True)


def site(x=4, y=1, dx=1, dy=0, half=0, **extra):
    data = dict(x=x, y=y, z=0, dx=dx, dy=dy, half=half)
    data.update(extra)
    return tbl(data)


def xyz(tile):
    return tile.x, tile.y, tile.z


def row(tiles):
    return [xyz(tiles[i]) for i in range(1, len(tiles) + 1)]


class Grid:
    def __init__(self, *rows):
        self.tiles = {
            (x, y, 0): dict(shape="WALL" if mark == "#" else "FLOOR", walk=mark != "#", liquid=0)
            for y, line in enumerate(rows)
            for x, mark in enumerate(line)
            if mark != " "
        }
        self.stock = {}
        self.openings = {}

    def read(self, x, y, z):
        tile = self.tiles.get((x, y, z))
        return tbl(tile) if tile is not None else None

    def flood(self, starts, blocked):
        closed = {xyz(tile) for tile in blocked.values()}

        def passable(p):
            return p not in closed and self.tiles.get(p, {}).get("walk") is True

        seen = {p for p in map(xyz, starts.values()) if passable(p)}
        pending = deque(seen)
        while pending:
            x, y, z = pending.popleft()
            for dx, dy in NEIGHBORS:
                p = (x + dx, y + dy, z)
                if p not in seen and passable(p):
                    seen.add(p)
                    pending.append(p)

        return tbl({
            "has": lambda x, y, z: (x, y, z) in seen,
            "n": len(seen),
            "openings": [
                dict(x=x, y=y, z=z, kind=kind)
                for (x, y, z), kind in self.openings.items()
                if (x, y, z) in seen
            ],
        })

    def count(self, side):
        totals = dict.fromkeys(("beds", "food", "drink", "folk"), 0)
        for p, stock in self.stock.items():
            if side.has(*p):
                for key, amount in stock.items():
                    totals[key] += amount
        return tbl(totals)

    def context(self):
        return tbl(dict(flood=self.flood, count=self.count))


def hall(length=7):
    wall = "#" * (length + 2)
    return Grid(wall, "#" + "." * length + "#", wall)


def loop_hall():
    return Grid("#########", "#.......#", "#.#####.#", "#.......#", "#########")


def lever_grid():
    return Grid("#####", "##..#", "##..#", "###.#", "#####")


def run(run_id, **extra):
    data = dict(id=run_id, ox=0, oy=0, dx=1, dy=0, len=7)
    data.update(extra)
    return data


def floor_record(floor_id, x, y, z, *runs):
    return dict(id=floor_id, z=z, stair=dict(x=x, y=y), runs=list(runs))


def link_at(points, wide=1):
    floor = tbl(floor_record(8, 20, 30, 5))
    link = tbl(dict(id=9, wide=wide, tiles=[dict(x=x, y=y) for x, y in points]))
    return PLAN.link_site(floor, link)


def intent(**facts):
    return PLAN.wants(tbl(facts))


def danger(dist, side="far"):
    return dict(side=side, dist=dist)


@test("clean_site makes a fresh record of the supported fields")
def _():
    source = tbl(dict(x="4", y="-2", z="0", dx="0", dy="-1", half="2", home="far",
                      floor="6", run=8, u="3", pid=0, neck=True, tag="hall"))
    clean = PLAN.clean_site(source)
    assert dict(clean.items()) == dict(x=4, y=-2, z=0, dx=0, dy=-1, half=2, home="far",
                                       floor=6, run=8, u=3, pid=0, neck=True)
    clean.x = 9
    assert source.x == "4"
    defaults = PLAN.clean_site(site(half=4, home="elsewhere", pid=1.5, neck=1))
    assert defaults.half == 1 and defaults.home is None and defaults.pid is None and defaults.neck is None


@test("span covers all four axes and every width and raises away from home")
def _():
    keys = {(1, 0): "gd", (-1, 0): "ga", (0, 1): "gx", (0, -1): "gw"}
    for (dx, dy), key in keys.items():
        for half in range(3):
            width = 2 * half + 1
            p = site(10, 12, dx, dy, half, z=3, home="near")
            bridge = PLAN.span(p)
            tiles = [(10 - v * dy, 12 + v * dx, 3) for v in range(-half, half + 1)]
            assert row(bridge.tiles) == tiles
            assert row(bridge.near) == [(x - dx, y - dy, z) for x, y, z in tiles]
            assert row(bridge.far) == [(x + dx, y + dy, z) for x, y, z in tiles]
            assert row(bridge.ends) == [(10 - v * dy, 12 + v * dx, 3) for v in (-half - 1, half + 1)]
            assert (bridge.x, bridge.y) == (min(x for x, _, _ in tiles), min(y for _, y, _ in tiles))
            w, h = (1, width) if dx else (width, 1)
            assert (bridge.w, bridge.h, bridge.text) == (w, h, f"{key}({w}x{h})")
            for home in ("far", None):
                p.home = home
                assert PLAN.span(p).text == f"{keys[-dx, -dy]}({w}x{h})"


@test("fault checks the surface and obstructions on every bridge tile")
def _():
    grid = Grid("#########", "#.......#", "#.......#", "#.......#", "#########")
    bridge = site(y=2, half=1)
    p = (4, 3, 0)
    for shape in ("FLOOR", "BOULDER", "PEBBLES"):
        grid.tiles[p]["shape"] = shape
        assert PLAN.fault(grid.read, bridge) is None
    original = dict(grid.tiles[p])
    for change, why in [
        (dict(shape="RAMP"), "no plain floor"),
        (dict(liquid=1), "water or magma"),
        (dict(magma=True), "water or magma"),
        (dict(building=True), "a building stands there"),
        (dict(occupied=True), "a building stands there"),
        (dict(designated=True), "a dig is ordered there"),
    ]:
        grid.tiles[p] = original | change
        assert PLAN.fault(grid.read, bridge) == why
    del grid.tiles[p]
    assert PLAN.fault(grid.read, bridge) == "off the map"


@test("fault needs intact wall ends and walkable row centers")
def _():
    grid = Grid("#########", "#.......#", "#.......#", "#.......#", "#########")
    bridge = site(y=2, half=1)
    grid.tiles[3, 2, 0]["building"] = "door"
    grid.tiles[5, 2, 0]["building"] = "statue"
    grid.tiles[3, 1, 0]["walk"] = False
    grid.tiles[5, 3, 0]["walk"] = False
    assert PLAN.fault(grid.read, bridge) is None
    grid.tiles[4, 0, 0]["designated"] = True
    assert PLAN.fault(grid.read, bridge) == "its ends are no wall"
    grid.tiles[4, 0, 0]["designated"] = False
    grid.tiles[4, 4, 0]["shape"] = "FLOOR"
    assert PLAN.fault(grid.read, bridge) == "its ends are no wall"
    grid.tiles[4, 4, 0]["shape"] = "WALL"
    grid.tiles[5, 2, 0]["walk"] = False
    assert PLAN.fault(grid.read, bridge) == "the hall does not go through"


@test("judge finds a second way around the bridge")
def _():
    grid = loop_hall()
    result = PLAN.judge(grid.context(), site())
    assert result.closes is False
    assert result.why == "there is another way round"


@test("judge blocks the second hall when its bridge rises too")
def _():
    grid = loop_hall()
    grid.stock[6, 1, 0] = dict(beds=2, food=3, drink=4, folk=2)
    grid.stock[2, 1, 0] = dict(food=1, folk=1)
    result = PLAN.judge(grid.context(), site(home="near"), LUA.table(site(y=3)))
    assert result.closes is True and result.home == "far"
    assert result.near.n == result.far.n == 7
    assert result.near.folk == 1 and result.far.folk == 2


@test("judge reports beds parted from food")
def _():
    grid = hall()
    grid.stock[2, 1, 0] = dict(beds=2)
    grid.stock[6, 1, 0] = dict(food=3, drink=4)
    result = PLAN.judge(grid.context(), site())
    assert result.closes is True and result.parted is True
    assert result.why == "it would part the beds from the food"


@test("judge ranks whole sides and scores the outer side and its openings")
def _():
    grid = hall(25)
    grid.stock[2, 1, 0] = dict(beds=2, food=1, drink=1, folk=5)
    grid.stock[24, 1, 0] = dict(beds=3, food=1, drink=1, folk=1)
    grid.openings.update({(1, 1, 0): "surface", (2, 1, 0): "cavern", (25, 1, 0): "cavern"})
    ctx = grid.context()
    result = PLAN.judge(ctx, site(x=13))
    assert (result.home, result.ways, result.score) == ("far", 2, 131)
    assert dict(result.near.items()) == dict(n=12, beds=2, food=1, drink=1, folk=5)
    grid.stock[24, 1, 0]["beds"] = 2
    assert PLAN.judge(ctx, site(x=13)).home == "near"
    grid.stock[24, 1, 0]["folk"] = 6
    assert PLAN.judge(ctx, site(x=13)).home == "far"
    grid.stock[24, 1, 0]["folk"] = 5
    assert PLAN.judge(ctx, site(x=13)).home == "near"
    assert PLAN.judge(ctx, site(x=13, home="far")).home == "far"
    result = PLAN.judge(ctx, site(x=13, home="near"))
    assert (result.home, result.ways, result.score) == ("near", 1, 101)


@test("judge accepts the only side with any stores in a young fort")
def _():
    grid = hall()
    grid.stock[2, 1, 0] = dict(drink=1)
    grid.stock[6, 1, 0] = dict(folk=2)
    assert PLAN.judge(grid.context(), site(home="near")).home == "near"
    assert PLAN.judge(grid.context(), site(home="far")).home == "near"
    grid.stock[2, 1, 0] = dict(folk=1)
    assert PLAN.judge(grid.context(), site()).parted is True


@test("judge reports an unreadable flood or count")
def _():
    grid = hall()
    broken = LUA.eval("function() error('unreadable') end")
    for ctx in (
        tbl(dict(flood=lambda *_: None, count=grid.count)),
        tbl(dict(flood=grid.flood, count=broken)),
    ):
        result = PLAN.judge(ctx, site())
        assert result.closes is None and result.why == "the ways could not be read"


@test("spots orders floors, runs, and columns and handles necks and node five")
def _():
    floors = tbl([
        floor_record(10, 100, 200, 7,
                     run(9, parent=0, ox=3, oy=4, dx=0, dy=1, len=8, node=5, half=0, pid=12),
                     run(2, neck=True, half=2, pid="17")),
        floor_record(1, 12, 13, 5, run(3, dx=-1, len=2)),
    ])
    sites = PLAN.spots(floors)
    ordered = [sites[i] for i in range(1, len(sites) + 1)]
    assert [(p.floor, p.run, p.u) for p in ordered] == (
        [(10, 2, u) for u in range(3, 7)] + [(10, 9, u) for u in range(3, 7)] + [(1, 3, 2)]
    )
    for p in ordered[:4]:
        assert xyz(p) == (100 + p.u, 200, 7)
        assert (p.half, p.neck, p.pid) == (2, True, 17)
    for p in ordered[4:8]:
        assert xyz(p) == (103, 204 + p.u, 7)
        assert (p.half, p.neck, p.pid) == (0, None, 12)
    assert xyz(ordered[-1]) == (10, 13, 5)


@test("spots reserves a far row and skips released, child, and malformed runs")
def _():
    floors = tbl([
        False,
        floor_record(2, 10, 20, 0,
                     run(1, len=1), run(2, len=2, neck=True), run(3, closed="released"), run(4, parent=1),
                     run(5, dx=1, dy=1), "junk", run(6, len=3, neck=True, pid=2.5)),
    ])
    sites = PLAN.spots(floors)
    assert len(sites) == 1
    assert (sites[1].run, sites[1].u, sites[1].half, sites[1].pid) == (6, 3, 1, None)


@test("link_site locates straight links from their actual rows")
def _():
    p = link_at([(x, y) for x in range(5, 0, -1) for y in (-1, 0, 1)], wide=3)
    assert (xyz(p), p.dx, p.dy, p.half, p.floor) == ((23, 30, 5), -1, 0, 1, 8)
    p = link_at([(x, y) for y in range(7) for x in range(-2, 3)], wide=5)
    assert (xyz(p), p.dx, p.dy, p.half) == ((20, 33, 5), 0, 1, 2)
    p = link_at([(0, 0), (0, 1), (0, 2)])
    assert (xyz(p), p.dx, p.dy, p.half) == ((20, 31, 5), 0, 1, 0)


@test("link_site chooses a straight part of a bend and breaks ties in walking order")
def _():
    points = [(0, 0), (1, 0), (2, 0), (3, 0), (3, 1), (4, 1), (5, 1), (6, 1)]
    p = link_at(points)
    assert (xyz(p), p.dx, p.dy, p.half) == ((21, 30, 5), 1, 0, 0)
    p = link_at(reversed(points))
    assert (xyz(p), p.dx, p.dy, p.half) == ((25, 31, 5), -1, 0, 0)


@test("link_site takes the two-tile rows of the links' own record, a row at an end when there is no other, and never a corner")
def _():
    assert link_at([(0, 0)]) is None
    p = link_at([(0, 0), (1, 0), (1, 1)])              # (the corner itself has no rock at one end)
    assert (p.x, p.y) != (21, 30)
    pairs = [(x, y) for y in range(6) for x in (3, 4)]
    floor, link = tbl(floor_record(8, 20, 30, 5)), tbl(dict(id=9, wide=2, tiles=[list(q) for q in pairs]))
    s = PLAN.link_site(floor, link)
    b = PLAN.span(s)
    assert (s.dx, s.dy) == (0, 1) and sorted(xyz(t) for t in b.tiles.values()) == [(23, s.y, 5), (24, s.y, 5)], (s.x, s.y)
    assert 31 <= s.y <= 34 and sorted(xyz(t) for t in b.ends.values()) == [(22, s.y, 5), (25, s.y, 5)] and b.text.endswith("(2x1)")
    back = PLAN.span(PLAN.link_site(floor, tbl(dict(id=9, wide=2, tiles=[list(q) for q in reversed(pairs)]))))
    assert sorted(xyz(t)[0] for t in back.tiles.values()) == [23, 24] and len(back.near) == len(back.far) == 2
    bend = [(x, y) for x in range(5) for y in (0, 1)] + [(x, y) for y in range(2, 7) for x in (3, 4)]
    b = PLAN.span(PLAN.link_site(floor, tbl(dict(id=9, wide=2, tiles=[list(q) for q in bend]))))
    cells = {(20 + x, 30 + y, 5) for x, y in bend}
    assert all(xyz(t) in cells for t in b.tiles.values()) and not any(xyz(t) in cells for t in b.ends.values())
    assert link_at([(x, y) for x in range(7) for y in (0, 2, 4)], wide=3) is None


@test("lever_ok needs a wall and a connected ring, including diagonal steps")
def _():
    p = site(2, 2)
    assert PLAN.lever_ok(lever_grid().read, p, None, None) is True
    diagonal = Grid("#####", "##.##", "##..#", "#####", "#####")
    assert PLAN.lever_ok(diagonal.read, p, None, None) is True
    pinch = Grid("#####", "##.##", "##.##", "##.##", "#####")
    assert PLAN.lever_ok(pinch.read, p, None, None) == (False, "in the walkway")
    open_room = Grid("#####", "#...#", "#...#", "#...#", "#####")
    assert PLAN.lever_ok(open_room.read, p, None, None) == (False, "in the walkway")


@test("lever_ok clears bridge approaches and stair columns on their levels")
def _():
    grid, p = lever_grid(), site(2, 2)
    for bridge_x in (0, 4):
        bridges = LUA.table(site(bridge_x, 2))
        assert PLAN.lever_ok(grid.read, p, bridges, None) == (False, "at the bridge")
    stairs = tbl([dict(x=3, y=3, z_top=4, z_bottom=0, steps=[dict(dx=1, dy=0)])])
    assert PLAN.lever_ok(grid.read, p, None, stairs) == (False, "at the stair")
    stairs[1].z_bottom = 1
    assert PLAN.lever_ok(grid.read, p, LUA.table(site(4, 2, z=1)), stairs) is True


@test("lever_ok checks the floor, its occupancy and liquid, and orthogonal buildings")
def _():
    grid, p = lever_grid(), site(2, 2)
    at = (2, 2, 0)
    original = dict(grid.tiles[at])
    for change, why in [
        (dict(shape="BOULDER"), "no plain floor"),
        (dict(occupied=True), "a building stands there"),
        (dict(building=True), "a building stands there"),
        (dict(liquid=2), "water or magma"),
    ]:
        grid.tiles[at] = original | change
        assert PLAN.lever_ok(grid.read, p, None, None) == (False, why)
    grid.tiles[at] = original
    grid.tiles[3, 1, 0]["building"] = True
    assert PLAN.lever_ok(grid.read, p, None, None) is True
    grid.tiles[2, 1, 0]["building"] = True
    assert PLAN.lever_ok(grid.read, p, None, None) == (False, "beside a door")


@test("wants raises within range and allows someone who can beat the danger to the bridge")
def _():
    assert intent(home_folk=1, dangers=[danger(15)]) == (True, "a danger is on its far side")
    assert intent(home_folk=1, dangers=[danger(30)]) == (None, None)
    folk = [dict(dist=5, stays=False)]
    assert intent(home_folk=1, dangers=[danger(12)], folk=folk) == (None, CAN_REACH)
    assert intent(home_folk=1, dangers=[danger(6)], folk=folk)[0] is True
    assert intent(home_folk=1, dangers=[danger(11, None)]) == (False, NO_DANGER)
    assert intent(home_folk=1, dangers=[danger(10, None)])[0] is True


@test("wants lets someone in when there is time for them to reach a raised bridge")
def _():
    assert intent(up=True, age=10, dangers=[danger(40)], folk=[dict(dist=3, stays=False)]) == (False, CAN_REACH)
    assert intent(up=True, dangers=[danger(23)], folk=[dict(dist=3)]) == (None, None)
    assert intent(up=True, dangers=[danger(40)], folk=[dict(dist=3, stays=True), dict(stays=False)]) == (None, None)


@test("wants gives a danger at home priority over orders and honors a lower order")
def _():
    assert intent(up=True, order=dict(up=True), dangers=[danger(3, "home")]) == (
        False, "a danger is on the safe side itself"
    )
    assert intent(up=True, dangers=[danger(1)], order=dict(up=False, why="open now")) == (False, "open now")
    assert intent(up=True, order=dict(up=False)) == (False, "told to")
    assert intent(home_folk=1, order=dict(up=True, why="close now")) == (True, "close now")


@test("an unread court falls back to the usual quiet wait")
def _():
    court = {"outer_shut": True, "folk": [{"dist": 1}]}
    assert intent(up=True, age=PLAN.HOLD_UP - 1, court=court) == (None, None)
    assert intent(up=True, age=PLAN.HOLD_UP, court=court) == (False, NO_DANGER)


@test("a starving dwarf still gets the usual emergency release at the court")
def _():
    court = {"outer_shut": True, "folk": [{"dist": 1}], "enemy": True}
    assert intent(up=True, age=PLAN.HOLD_UP, court=court, starving=True, dangers=[danger(18)]) == (
        False, "somebody shut in is dying of thirst or hunger"
    )


@test("wants handles breaches, starvation, hold times, and the move limit")
def _():
    assert intent(home_folk=1, breach=True) == (True, "a cavern lies open on its far side")
    assert intent(breach=True, home_folk=0) == (None, None)
    assert intent(up=True, breach=True) == (None, None)
    assert intent(up=True, breach=True, starving=True) == (False, "somebody shut in is dying of thirst or hunger")
    assert intent(up=True, starving=True, dangers=[danger(PLAN.CLOSE)]) == (None, None)
    assert intent(up=True, age=PLAN.HOLD_UP - 1, dangers=[danger(60)]) == (None, None)
    assert intent(up=True, age=PLAN.HOLD_UP, dangers=[danger(60)]) == (False, NO_DANGER)
    assert intent(home_folk=1, age=PLAN.HOLD_DOWN - 1, dangers=[danger(15)]) == (None, None)
    assert intent(home_folk=1, age=PLAN.HOLD_DOWN, moves=PLAN.MOVES_DAY, dangers=[danger(15)]) == (
        None, "it moved too often today"
    )
    assert intent(home_folk=1, starving=True, dangers=[danger(15)]) == (None, None)
    assert intent(home_folk=1, age=0, moves=PLAN.MOVES_DAY, starving=True, dangers=[danger(PLAN.CLOSE)])[0] is True


def movement_ticks(farthest):
    up, moved = False, []
    for tick in range(0, 5001, 50):
        phase = (tick // 50) % 8
        dist = 15 + (farthest - 15) * min(phase, 8 - phase) / 4
        age = tick - moved[-1] if moved else None
        moves = sum(tick - when < 1200 for when in moved)
        want, _ = intent(up=up, age=age, moves=moves, home_folk=1, dangers=[danger(dist)])
        if want is not None and want != up:
            up = want
            moved.append(tick)
    return moved


@test("wants moves at most twice as danger shuttles between 15 and 30 for 5000 ticks")
def _():
    moved = movement_ticks(30)
    assert 1 <= len(moved) <= 2


@test("wants limits daily moves as danger shuttles between 15 and 60")
def _():
    moved = movement_ticks(60)
    assert len(moved) > 1
    assert max(sum(0 <= tick - when < 1200 for when in moved) for tick in moved) <= PLAN.MOVES_DAY + 1


@test("all public functions handle junk from a save")
def _():
    bad_site = tbl(dict(x="west", y=1, z=0, dx=1, dy=0))
    for junk in (None, False, 8, "junk", tbl({}), bad_site):
        assert PLAN.clean_site(junk) is None
        assert PLAN.span(junk) is None
        assert PLAN.fault(junk, junk) == "off the map"
        assert len(PLAN.spots(junk)) == 0
        assert PLAN.link_site(junk, junk) is None
        assert PLAN.judge(junk, junk, junk).why == "the ways could not be read"
        assert PLAN.lever_ok(junk, junk, junk, junk) == (False, "no plain floor")
        assert PLAN.wants(junk) == (False, NO_DANGER)
    assert PLAN.clean_site(site(x=float("inf"))) is None
    assert PLAN.clean_site(site(dx=0, dy=0)) is None
    assert PLAN.fault("junk", site()) == "off the map"
    assert PLAN.judge(False, site(), "junk").closes is None
    assert PLAN.link_site(tbl(floor_record(1, 0, 0, 0)), tbl(dict(tiles=[False]))) is None
    assert intent(up="yes", age={}, moves="many", order=1, dangers=[False, danger("close")], folk=[42]) == (False, NO_DANGER)


if __name__ == "__main__":
    sys.exit(finish())
