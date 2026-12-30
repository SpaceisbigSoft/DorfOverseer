"""Measure hall access losses and find cross-links in finished fort drawings."""

from __future__ import annotations

import argparse
import gzip
import json
from collections import Counter, defaultdict, deque
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from math import inf
from pathlib import Path
from time import perf_counter

from lupa.lua53 import LuaRuntime


Point = tuple[int, int]
CARDINAL = ((1, 0), (0, 1), (-1, 0), (0, -1))
COMPASS = "ESWN"
EIGHT = tuple((dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy)
SQUARE = tuple((dx, dy) for dx in range(3) for dy in range(3))
SOLID_OR_UNKNOWN = (None, "#", "a", " ")
MIN_SECOND_WALK = 12  # The floor-link finder's default minimum walk around a second way.


@dataclass(frozen=True)
class Drawing:
    x: int
    y: int
    rows: list[str]

    def at(self, point: Point) -> str | None:
        x, y = point
        i, j = x - self.x, y - self.y
        if 0 <= j < len(self.rows) and 0 <= i < len(self.rows[j]):
            return self.rows[j][i]
        return None


@dataclass(frozen=True)
class Cut:
    gone: frozenset[Point]
    reach: dict[Point, int]
    lost: frozenset[int]


def shift(point, direction):
    return point[0] + direction[0], point[1] + direction[1]


def neighbors(point, directions=CARDINAL):
    x, y = point
    return ((x + dx, y + dy) for dx, dy in directions)


def stair_distance(point, stair):
    return max(abs(point[0] - stair[0]), abs(point[1] - stair[1]))


def flood(seeds, allowed, directions=CARDINAL):
    seen = set(seeds)
    queue = deque(seen)
    while queue:
        for point in neighbors(queue.popleft(), directions):
            if point in allowed and point not in seen:
                seen.add(point)
                queue.append(point)
    return seen


def find_hall(dug, stair, links):
    opened = set()
    for anchor in dug:
        square = set(neighbors(anchor, SQUARE))
        if square <= dug:
            opened.update(square)

    opened.update(links & dug)
    approach = {point for point in dug if stair_distance(point, stair) <= 3}
    seeds = opened & flood((stair,), approach, EIGHT)
    return flood(seeds, opened, EIGHT)


def find_room_fronts(dug, hall):
    remaining = dug - hall
    doors = {}
    for point in remaining:
        front = {neighbor for neighbor in neighbors(point) if neighbor in hall}
        if front:
            doors[point] = front
    remaining.difference_update(doors)

    fronts = []
    while remaining:
        room = flood((next(iter(remaining)),), remaining)
        remaining.difference_update(room)
        if len(room) < 4:
            continue
        front = set()
        for point in room:
            for neighbor in neighbors(point):
                if neighbor in doors:
                    front.update(doors[neighbor])
        if front:
            fronts.append(front)
    return fronts


def hall_distances(adjacency, starts, gone=frozenset(), max_walk=None):
    distances = {point: 0 for point in starts if point not in gone}
    queue = deque(distances)
    while queue:
        point = queue.popleft()
        distance = distances[point] + 1
        if max_walk is not None and distance > max_walk:
            continue
        for neighbor in adjacency[point]:
            if neighbor not in distances and neighbor not in gone:
                distances[neighbor] = distance
                queue.append(neighbor)
    return distances


def sampled_strips(hall, stair):
    for x, y in hall:
        for dx, dy in ((1, 0), (0, 1)):
            along = y if dx else x
            if along % 3 or (x - dx, y - dy) in hall:
                continue
            strip = []
            point = (x, y)
            while len(strip) < 6 and point in hall:
                strip.append(point)
                point = (point[0] + dx, point[1] + dy)
            if 3 <= len(strip) <= 5 and all(stair_distance(point, stair) > 3 for point in strip):
                yield tuple(strip)


def find_cuts(hall, stair, room_fronts):
    if len(room_fronts) < 4:
        return [], {}

    adjacency = {point: tuple(neighbor for neighbor in neighbors(point, EIGHT) if neighbor in hall) for point in hall}
    starts = [point for point in hall if stair_distance(point, stair) <= 1]
    before = hall_distances(adjacency, starts)
    best = {}
    for strip in sampled_strips(hall, stair):
        reached = set(hall_distances(adjacency, starts, frozenset(strip)))
        lost = frozenset(index for index, front in enumerate(room_fronts) if front.isdisjoint(reached))
        if len(lost) < 4:
            continue
        rank = (min(before.get(point, inf) for point in strip), strip)
        if lost not in best or rank < best[lost]:
            best[lost] = rank

    ranked = sorted(best.items(), key=lambda entry: (-len(entry[0]), entry[1]))
    cuts = []
    for lost, (_, strip) in ranked[:12]:
        gone = frozenset(strip)
        cuts.append(Cut(gone, hall_distances(adjacency, starts, gone), lost))
    return cuts, before


def relative_cells(entries, stair):
    sx, sy = stair
    cells = {}
    for (x, y), value in entries:
        cells.setdefault(x - sx, {})[y - sy] = value
    return cells


class Finder:
    def __init__(self, scripts):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        load = self.lua.eval(
            """
            function(base_source, base_name, finder_source, finder_name)
                local base = setmetatable({}, {__index = _G})
                assert(load(base_source, base_name, 't', base))()
                local finder = setmetatable({}, {__index = _G})
                finder.reqscript = function(name)
                    if name == 'ai-floorlinks' then return base end
                    error('unknown script: ' .. tostring(name))
                end
                assert(load(finder_source, finder_name, 't', finder))()
                return finder
            end
            """
        )
        (base_source, base_name), (finder_source, finder_name) = scripts
        module = load(base_source, base_name, finder_source, finder_name)
        self.begin = module["begin"]
        self.step = module["step"]
        self.lua_function = self.lua.eval("function(callback) return function(x, y) return callback(x, y) end end")

    def to_lua(self, value):
        if isinstance(value, dict):
            entries = value.items()
        elif isinstance(value, (list, tuple)):
            entries = enumerate(value, 1)
        else:
            return value

        table = self.lua.table()
        for key, item in entries:
            table[key] = self.to_lua(item)
        return table

    def search_level(self, drawing, hall, stair, cuts, reach):
        sx, sy = stair
        bounds = []
        if hall:
            xs, ys = zip(*hall)
            bounds = [[min(xs) - sx, min(ys) - sy], [max(xs) - sx, max(ys) - sy]]
        floor = self.to_lua({"runs": [], "slots": [], "steps": [], "links": [{"id": 1, "tiles": bounds}]})
        extra = [
            {
                "gone": relative_cells(((point, True) for point in cut.gone), stair),
                "reach": relative_cells(cut.reach.items(), stair),
                "n": len(cut.lost),
            }
            for cut in cuts
        ]
        opts = self.to_lua({"kinds": {"second": True}, "ring_reach": 0, "most": 12, "extra": extra})

        def look(x, y):
            point = x + sx, y + sy
            tile = drawing.at(point)
            if tile is None:
                return "bad"
            if point in hall:
                return "open"
            return "rock" if tile == "#" else "bad"

        callback = self.lua_function(look)
        return self.search(floor, callback, opts, 12), self.search(floor, callback, opts, reach)

    def search(self, floor, look, opts, reach):
        opts["reach"] = reach
        started = perf_counter()
        state = self.begin(floor, look, opts)
        steps = 0
        while True:
            answer = self.step(state, 20)
            steps += 1
            if answer is not None:
                break
        seconds = perf_counter() - started
        candidates = [candidate_row(answer[index]) for index in range(1, len(answer) + 1)]
        return {"reach": reach, "seconds": seconds, "steps": steps, "candidates": candidates}


def candidate_row(candidate):
    tiles = candidate["tiles"]
    xs, ys = zip(*((tiles[index][1], tiles[index][2]) for index in range(1, len(tiles) + 1)))
    ends = candidate["ends"]
    return {
        "length": candidate["length"],
        "lost": candidate["lost"],
        "tiles": len(tiles),
        "bends": int(min(max(xs) - min(xs), max(ys) - min(ys)) > 1),
        "walk": candidate["walk"],
        "ends": [[ends[index][1], ends[index][2]] for index in (1, 2)],
    }


def find_narrow(drawing, dug, hall, cuts, reach, served=None):
    if not cuts or reach < 1:
        return None

    nonhall_dug = dug - hall
    ends = hall if served is None else served
    adjacency = {point: tuple(neighbor for neighbor in neighbors(point, EIGHT) if neighbor in hall) for point in hall}
    best = None

    @lru_cache(maxsize=128)
    def nearby(start):
        return hall_distances(adjacency, (start,), max_walk=MIN_SECOND_WALK - 1)

    @lru_cache(maxsize=None)
    def hall_contacts(point):
        if point in hall or drawing.at(point) != "#":
            return None
        adjacent = tuple(neighbors(point))
        if any(neighbor in nonhall_dug for neighbor in adjacent):
            return None
        return frozenset(neighbor for neighbor in adjacent if neighbor in hall)

    def offer(start, end, length, bends):
        nonlocal best
        if end not in ends or end in nearby(start):
            return
        for cut in cuts:
            if start in cut.gone or end in cut.gone:
                continue
            if (start in cut.reach) != (end in cut.reach):
                rank = (-len(cut.lost), length, bends)
                if best is None or rank < best:
                    best = rank
                return

    def walk(start, point, heading, length, bends):
        headings = (heading,) if bends else (heading, (heading - 1) % 4, (heading + 1) % 4)
        while length <= reach:
            contacts = hall_contacts(point)
            if contacts is None:
                return

            # Hall contact is allowed at the first and last rock tiles.
            can_extend = length < reach and (length == 1 or not contacts)
            for outgoing in headings:
                next_point = shift(point, CARDINAL[outgoing])
                turned = outgoing != heading
                if next_point in contacts:
                    if next_point != start:
                        offer(start, next_point, length, bends + turned)
                elif turned and can_extend:
                    walk(start, next_point, outgoing, length + 1, 1)

            if not can_extend:
                return
            point = shift(point, CARDINAL[heading])
            length += 1

    for start in ends:
        for heading, direction in enumerate(CARDINAL):
            walk(start, shift(start, direction), heading, 1, 0)

    if best is None:
        return None
    lost, length, bends = best
    return {"length": length, "lost": -lost, "bends": bends}


def find_end_gap(drawing, hall, cuts, before):
    if not cuts:
        return None
    reach = cuts[0].reach
    lost = (point for point in before if point not in reach)
    origin = max(lost, key=lambda point: (before[point], point), default=None)
    if origin is None:
        return None

    gaps = dict.fromkeys(COMPASS)
    for name, direction in zip(COMPASS, CARDINAL):
        rock = bad = dug = 0
        point = origin
        for _ in range(60):
            point = shift(point, direction)
            if point in reach:
                gaps[name] = [rock + bad + dug, rock, bad, dug]
                break
            if point in hall:
                continue
            tile = drawing.at(point)
            if tile == "#":
                rock += 1
            elif tile in (None, "a", " "):
                bad += 1
            else:
                dug += 1
    return gaps


finder: Finder


def init_finder(scripts):
    global finder
    finder = Finder(scripts)


def analyze_fort(task):
    fort, data, reach = task
    stair = tuple(data["stair"])
    links_by_z = defaultdict(set)
    for link in data["links"]:
        links_by_z[link["z"]].update(map(tuple, link["tiles"]))

    results = []
    for level in data["levels"]:
        if level["outside"]:
            continue
        drawing = Drawing(level["x"], level["y"], level["rows"])
        dug = {
            (drawing.x + i, drawing.y + j)
            for j, row in enumerate(drawing.rows)
            for i, tile in enumerate(row)
            if tile not in SOLID_OR_UNKNOWN
        }
        if len(dug) > 7000 or not any(stair_distance(point, stair) <= 3 for point in dug):
            continue

        hall = find_hall(dug, stair, links_by_z[level["z"]])
        rooms = find_room_fronts(dug, hall)
        cuts, before = find_cuts(hall, stair, rooms)
        behind = len(set().union(*(cut.lost for cut in cuts)))
        at_12, at_reach = finder.search_level(drawing, hall, stair, cuts, reach)
        results.append(
            {
                "fort": fort,
                "z": level["z"],
                "elev": level["elev"],
                "hall": len(hall),
                "rooms": len(rooms),
                "behind": behind,
                "cuts": len(cuts),
                "at_12": at_12,
                "at_reach": at_reach,
                "narrow": find_narrow(drawing, dug, hall, cuts, reach, before),
                "end_gap": find_end_gap(drawing, hall, cuts, before),
            }
        )
    return results


def read_script(root, name):
    path = root / "lua" / (name + ".lua")
    try:
        source = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        path = path.with_suffix(".lua.txt")
        source = path.read_text(encoding="utf-8-sig")
    return source, f"@{path}"


def print_level(row):
    at_12, at_reach = row["at_12"], row["at_reach"]
    short, far = at_12["candidates"], at_reach["candidates"]
    short_lost = max((candidate["lost"] for candidate in short), default=0)
    best = min(far, key=lambda candidate: (-candidate["lost"], candidate["length"], candidate["bends"]), default=None)
    far_fields = "-" if best is None else f"{best['lost']}/{best['length']}/{best['bends']}"
    narrow = row["narrow"]
    narrow_fields = "-" if narrow is None else f"{narrow['length']}/{narrow['lost']}/{narrow['bends']}"
    gaps = row["end_gap"]
    gap_fields = "-"
    if gaps is not None:
        gap_fields = " ".join(f"{name}={'/'.join(map(str, counts)) if counts is not None else '-'}" for name, counts in gaps.items())

    print(
        f"{row['fort']}\t{row['elev']}\thall={row['hall']}\trooms={row['rooms']}\tbehind={row['behind']}\tcuts={row['cuts']}"
        f"\tat12={len(short)}/{short_lost}\tatR({at_reach['reach']})={len(far)}/{far_fields}\tnarrow={narrow_fields}"
        f"\tseconds={at_12['seconds']:.3f}/{at_reach['seconds']:.3f}\tsteps={at_12['steps']}/{at_reach['steps']}"
        f"\tend_gap={gap_fields}"
    )


def fort_type(name):
    return name.partition("-")[2].rpartition("-")[0]


def print_summary(tasks, rows):
    forts = Counter(fort_type(name) for name, _, _ in tasks)
    levels = defaultdict(list)
    for row in rows:
        levels[fort_type(row["fort"])].append(row)

    print()
    print("Type\tForts\tLevels\tBehind (levels/rooms)\tAt 12 (levels/rooms)\tAt R (levels/rooms)\tNarrow (levels/rooms)")
    for kind in sorted(forts):
        all_levels = levels[kind]
        behind = [row for row in all_levels if row["behind"] > 0]
        groups = (
            behind,
            [row for row in behind if row["at_12"]["candidates"]],
            [row for row in behind if row["at_reach"]["candidates"]],
            [row for row in behind if row["narrow"] is not None],
        )
        totals = [f"{len(group)}/{sum(row['behind'] for row in group)}" for group in groups]
        print(kind, forts[kind], len(all_levels), *totals, sep="\t")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("drawings", type=Path)
    parser.add_argument("--only", action="append", default=[], metavar="TEXT")
    parser.add_argument("--reach", type=int, default=24, metavar="N")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1], metavar="DIR")
    parser.add_argument("--json", dest="json_path", type=Path, metavar="FILE")
    parser.add_argument("--jobs", type=int, default=1, metavar="N")
    args = parser.parse_args(argv)
    if args.jobs < 1:
        parser.error("--jobs must be at least 1")

    with gzip.open(args.drawings, "rt", encoding="utf-8") as stream:
        forts = json.load(stream)
    tasks = [
        (name, forts[name]["drawing"], args.reach)
        for name in sorted(forts)
        if not args.only or any(text in name for text in args.only)
    ]

    rows = []
    if tasks:
        scripts = tuple(read_script(args.root, name) for name in ("ai-floorlinks", "ai-floorlinks-find"))
        if args.jobs == 1:
            init_finder(scripts)
            for task in tasks:
                rows.extend(analyze_fort(task))
        else:
            with ProcessPoolExecutor(
                max_workers=min(args.jobs, len(tasks)), initializer=init_finder, initargs=(scripts,)
            ) as pool:
                for fort_rows in pool.map(analyze_fort, tasks, chunksize=1):
                    rows.extend(fort_rows)

    for row in rows:
        print_level(row)
    print_summary(tasks, rows)
    if args.json_path is not None:
        with args.json_path.open("w", encoding="utf-8") as stream:
            json.dump(rows, stream, ensure_ascii=False, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    main()
