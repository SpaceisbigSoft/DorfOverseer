"""Measure halls, walking distances, and cut sections in offline fort drawings.

A blind end is a hall up to five tiles wide with rock across its end, seven full rows of hall, and side walls along the last four.
"""

from __future__ import annotations

import argparse
import json
import sys
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from itertools import chain
from operator import itemgetter
from pathlib import Path

WALK = frozenset(".BX<>/")
STAIRS = frozenset("X<>")
FURNITURE = {"Bed", "Table", "Chair", "Workshop", "Furnace", "Stockpile", "FarmPlot", "Coffin"}

COUNTS = ("levels", "hall", "blind", "beds", "one_way", "detours")
FIELDS = ("name", "levels", "hall", "blind", "behind", "behind_share", "beds", "far", "one_way", "two_ways", "wide", "slim", "detours")
SHARES = {"behind_share", "two_ways"}
DELTAS = ("blind", "behind", "far", "two_ways", "detours")


def _runs(tiles, step):
    for tile in tiles:
        if tile - step not in tiles:
            run = [tile]
            following = tile + step
            while following in tiles:
                run.append(following)
                following += step
            yield run


def _parts(tiles, offsets):
    remaining = tiles.copy()
    while remaining:
        start = remaining.pop()
        part = {start}
        pending = [start]
        for tile in pending:
            for step in offsets:
                other = tile + step
                if other in remaining:
                    remaining.remove(other)
                    part.add(other)
                    pending.append(other)
        yield part


def _ground(walk, sources, stride):
    cardinal = (-1, 1, -stride, stride)
    diagonals = tuple((dx, dy) for dx in (-1, 1) for dy in (-stride, stride))
    distances = dict.fromkeys(sources, 0)
    adjacent = {}
    cut_graph = {}
    pending = list(sources)
    for tile in pending:
        sides = [tile + step for step in cardinal if tile + step in walk]
        neighbours = sides.copy()
        for dx, dy in diagonals:
            other = tile + dx + dy
            if other in walk:
                neighbours.append(other)
                if tile + dx in walk or tile + dy in walk:
                    sides.append(other)
        adjacent[tile] = tuple(neighbours)
        cut_graph[tile] = tuple(sides)

        distance = distances[tile] + 1
        for other in neighbours:
            if other not in distances:
                distances[other] = distance
                pending.append(other)
    return distances, adjacent, cut_graph


def _marked_tiles(ground, marks, level, stride):
    rows = defaultdict(list)
    for tile in ground:
        y, x = divmod(tile, stride)
        rows[y].append(x)
    ys = sorted(rows)
    for xs in rows.values():
        xs.sort()

    marked = defaultdict(set)
    x_offset, y_offset = 1 - level["x"], 1 - level["y"]
    for mark in marks:
        kind = mark["kind"]
        if mark["z"] != level["z"] or (kind != "Door" and kind not in FURNITURE):
            continue
        y_start = bisect_left(ys, mark["y1"] + y_offset)
        y_stop = bisect_right(ys, mark["y2"] + y_offset)
        for y in ys[y_start:y_stop]:
            xs = rows[y]
            left = bisect_left(xs, mark["x1"] + x_offset)
            right = bisect_right(xs, mark["x2"] + x_offset)
            marked[kind].update(y * stride + x for x in xs[left:right])
    furniture = set().union(*(marked[kind] for kind in FURNITURE - {"Stockpile"}))
    return marked["Bed"], marked["Door"], furniture, marked["Stockpile"]


def _doorways(ground, walk, marked, stride):
    horizontal, vertical = set(), set()
    for tile in ground:
        west_east = tile - 1 in walk, tile + 1 in walk
        north_south = tile - stride in walk, tile + stride in walk
        if west_east == (True, True) and north_south == (False, False):
            horizontal.add(tile)
        elif north_south == (True, True) and west_east == (False, False):
            vertical.add(tile)
    doors = marked.copy()
    for tiles, step in ((horizontal, 1), (vertical, stride)):
        for run in _runs(tiles, step):
            if len(run) < 3:
                doors.update(run)
    return doors


def _big_tiles(tiles, stride):
    # Find starts of seven-wide spans, then cover the vertical runs of those starts.
    starts = {tile for run in _runs(tiles, 1) for tile in run[:-6]}
    left_edges = {tile for run in _runs(starts, stride) if len(run) >= 7 for tile in run}
    return {tile for run in _runs(left_edges, 1) for tile in range(run[0], run[-1] + 7)}


def _widths(hall, stride):
    """Each hall tile's width: the side of the largest square of hall it lies in (a crossing of two halls is no wider than they are)."""
    side, best = {}, dict.fromkeys(hall, 1)
    for tile in sorted(hall):
        n = side[tile] = 1 + min(side.get(tile - 1, 0), side.get(tile - stride, 0), side.get(tile - stride - 1, 0))
        if n > 1:
            for dy in range(n):
                for other in range(tile - dy * stride - n + 1, tile - dy * stride + 1):
                    if best[other] < n:
                        best[other] = n
    return best


def _hall_tiles(ground, doors, big, stairs, furniture, stockpiles, adjacent, cardinal):
    def opens_into_hall(part):
        touches = {other for tile in part for other in adjacent[tile]}
        return not touches.isdisjoint(big) or len(touches & doors) >= 2

    hall, passages = set(), set()
    for part in _parts(ground - doors - big, cardinal):
        if not part.isdisjoint(stairs):
            hall.update(part)
        elif part.isdisjoint(furniture):
            if part.isdisjoint(stockpiles):
                if opens_into_hall(part):
                    hall.update(part)
            else:
                # A stockpile may share open ground with a passage to other rooms.
                # Sample cuts only in the passage outside its marked footprint.
                for passage in _parts(part - stockpiles, cardinal):
                    if opens_into_hall(passage):
                        passages.update(passage)
    return hall, passages


def _blind(horizontal, vertical, hall, big, stairs, walk, stride):
    ahead = walk | hall | big | stairs
    count = 0
    for runs, directions, side in ((horizontal, (-stride, stride), 1), (vertical, (-1, 1), stride)):
        for run in runs:
            if len(run) > 5:
                continue
            beside = run[0] - side, run[-1] + side
            for step in directions:
                if any(tile + step in ahead for tile in run):
                    continue
                if any(tile - k * step in walk for k in range(4) for tile in beside):
                    continue
                if all(tile - k * step in hall for k in range(1, 7) for tile in run):
                    count += 1
    return count


def _sections(runs, cross_lengths, stairs, stride, origin, horizontal):
    for run in runs:
        length = len(run)
        if length > 5 or length > cross_lengths[run[length // 2]] or not stairs.isdisjoint(run):
            continue
        row, column = divmod(run[0], stride)
        moving = origin + (row if horizontal else column) - 1
        if moving % 2 == 0:
            yield run


def _cut_sections(horizontal, vertical, stairs, stride, level):
    lengths_h = {tile: len(run) for run in horizontal for tile in run}
    lengths_v = {tile: len(run) for run in vertical for tile in run}
    yield from _sections(horizontal, lengths_v, stairs, stride, level["y"], True)
    yield from _sections(vertical, lengths_h, stairs, stride, level["x"], False)


def _flood(graph, sources, blocked):
    pending = list(sources - blocked)
    # Keep blocked tiles in seen so they are neither visited nor counted as lost.
    seen = blocked.union(pending)
    for tile in pending:
        for other in graph[tile]:
            if other not in seen:
                seen.add(other)
                pending.append(other)
    return seen


def _joined_neighbours(graph, blocked):
    targets = {other for tile in blocked for other in graph[tile] if other not in blocked}
    if len(targets) < 2:
        return True
    start = targets.pop()
    seen = blocked | {start}
    pending = [start]
    for tile in pending:
        for other in graph[tile]:
            if other in seen:
                continue
            seen.add(other)
            targets.discard(other)
            if not targets:
                return True
            pending.append(other)
            if len(pending) == 60:
                return False
    return False


def _bed_doorways(ground, hall, doors, beds, adjacent, cardinal):
    room_beds = beds - hall - doors
    openings = {}
    if room_beds and doors:
        for part in _parts(ground - hall - doors, cardinal):
            in_room = part & room_beds
            if in_room:
                touching = doors.intersection(other for tile in part for other in adjacent[tile])
                openings.update(dict.fromkeys(in_room, touching))
    return openings


def _cuts(sections, graph, sources, hall, beds, adjacent, doors, bed_doors):
    baseline = _flood(graph, sources, set())
    baseline_hall = hall - baseline
    baseline_beds = beds - baseline
    worst = (0, 0)
    one_way = set()
    for section in sections:
        blocked = set(section)
        if sources.isdisjoint(blocked) and _joined_neighbours(graph, blocked):
            lost_hall = baseline_hall - blocked
            lost_beds = baseline_beds - blocked
        else:
            seen = _flood(graph, sources, blocked)
            lost_hall = hall - seen
            lost_beds = beds - seen
        worst = max(worst, (len(lost_hall), len(lost_beds)))

        exposed = lost_beds - one_way
        if exposed:
            at_cut = doors.intersection(other for tile in section for other in adjacent[tile])
            one_way.update(bed for bed in exposed if at_cut.isdisjoint(bed_doors.get(bed, ())))
    return *worst, len(one_way)


def _beyond_25(adjacent, start, targets):
    seen = {start}
    frontier = [start]
    for _ in range(25):
        following = []
        for tile in frontier:
            for other in adjacent[tile]:
                if other not in seen:
                    seen.add(other)
                    following.append(other)
        targets.difference_update(following)
        if not targets or not following:
            break
        frontier = following
    return targets


def _detours(walk, hall, adjacent, stride):
    starts = {1: set(), stride: set()}
    for tile in hall:
        targets = {}
        for step in starts:
            if tile + step in walk:
                continue
            for distance in range(2, 10):
                other = tile + distance * step
                if other in walk:
                    if other in hall:
                        targets[other] = step
                    break
        if targets:
            for other in _beyond_25(adjacent, tile, set(targets)):
                starts[targets[other]].add(tile)
    offsets = tuple(dx + dy for dx in (-1, 0, 1) for dy in (-stride, 0, stride) if dx or dy)
    return sum(1 for tiles in starts.values() for _ in _parts(tiles, offsets))


def _two_ways(beds, one_way):
    return round((beds - one_way) / beds, 3) if beds else None


def measure_level(level, marks, stair) -> dict | None:
    if level["outside"]:
        return None

    rows = level["rows"]
    width = max(map(len, rows), default=0)
    stride = width + 10  # Leave space for eastward detour probes.
    cardinal = (-1, 1, -stride, stride)
    walk, stairs = set(), set()
    for y, row in enumerate(rows, 1):
        for x, char in enumerate(row, 1):
            if char in WALK:
                tile = y * stride + x
                walk.add(tile)
                if char in STAIRS:
                    stairs.add(tile)
    sources = stairs
    if not sources:
        x, y = stair[0] - level["x"] + 1, stair[1] - level["y"] + 1
        source = y * stride + x
        if not (1 <= x <= width and 1 <= y <= len(rows) and source in walk):
            return None
        sources = {source}

    distances, adjacent, cut_graph = _ground(walk, sources, stride)
    ground = set(distances)
    beds, marked_doors, furniture, stockpiles = _marked_tiles(ground, marks, level, stride)
    doors = _doorways(ground, walk, marked_doors, stride) - stairs     # (a stair between two walls is no doorway)
    big = _big_tiles(ground - doors, stride)
    hall, passages = _hall_tiles(ground, doors, big, stairs, furniture, stockpiles, adjacent, cardinal)

    horizontal = list(_runs(hall, 1))
    vertical = list(_runs(hall, stride))
    widths = Counter(_widths(hall, stride).values())
    common_widths = [width for width, count in widths.items() if count >= 5]

    behind = beds_behind = one_way = 0
    if hall or passages:
        sections = _cut_sections(horizontal, vertical, stairs, stride, level)
        if passages:
            sections = chain(
                sections, _cut_sections(list(_runs(passages, 1)), list(_runs(passages, stride)), stairs, stride, level),
            )
        bed_doors = _bed_doorways(ground, hall, doors, beds, adjacent, cardinal)
        behind, beds_behind, one_way = _cuts(sections, cut_graph, sources, hall, beds, adjacent, doors, bed_doors)

    return {
        "hall": len(hall),
        "blind": _blind(horizontal, vertical, hall, big, stairs, walk, stride),
        "behind": behind,
        "behind_share": round(behind / len(hall), 3) if hall else 0.0,
        "beds_behind": beds_behind,
        "beds": len(beds),
        "far": max((distances[bed] for bed in beds), default=-1),
        "one_way": one_way,
        "two_ways": _two_ways(len(beds), one_way),
        "wide": max(common_widths, default=0),
        "slim": min(common_widths, default=0),
        "detours": _detours(walk, hall, adjacent, stride),
    }


def _level_rows(fort):
    marks = defaultdict(list)
    for mark in fort["marks"]:
        marks[mark["z"]].append(mark)
    rows = []
    for level in fort["levels"]:
        row = measure_level(level, marks[level["z"]], fort["stair"])
        if row is not None:
            rows.append({"name": f"{fort['name']} z{level['elev']}", "levels": int(bool(row["hall"])), **row})
    return rows


def _rollup(name, rows):
    row = {"name": name}
    row.update({field: sum(part[field] for part in rows) for field in COUNTS})
    for field, default in (("behind", 0), ("far", -1), ("wide", 0)):
        row[field] = max((part[field] for part in rows), default=default)
    row["slim"] = min((part["slim"] for part in rows if part["slim"] > 0), default=0)
    row["two_ways"] = _two_ways(row["beds"], row["one_way"])
    return row


def _fort_row(name, levels):
    row = _rollup(name, levels)
    worst = max(levels, key=itemgetter("behind"), default=None)
    row["behind_share"] = worst["behind_share"] if worst is not None else 0.0
    return row


def measure(fort) -> dict:
    return _fort_row(fort["name"], _level_rows(fort))


def _all_row(rows):
    row = _rollup("all", rows)
    row["behind_share"] = round(sum(part["behind_share"] for part in rows) / len(rows), 3) if rows else 0.0
    return row


def _text_table(headers, rows):
    lines = [headers, *rows]
    widths = [max(map(len, column)) for column in zip(*lines)]
    return "\n".join(
        "  ".join([line[0].ljust(widths[0]), *(value.rjust(width) for value, width in zip(line[1:], widths[1:]))])
        for line in lines
    )


def _cell(row, field):
    value = row.get(field)
    if value is None:
        return "-"
    return f"{value:.3f}" if field in SHARES else str(value)


def _format_rows(rows):
    fields = (*FIELDS, "beds_behind") if any("beds_behind" in row for row in rows) else FIELDS
    return _text_table(fields, (tuple(_cell(row, field) for field in fields) for row in rows))


def table(rows) -> str:
    ordered = sorted(rows, key=itemgetter("name"))
    return _format_rows([*ordered, _all_row(ordered)])


def comparison(rows, older) -> str:
    previous = {row["name"]: row for row in older}
    differences = defaultdict(list)
    lines = []
    for row in sorted(rows, key=itemgetter("name")):
        name = row["name"]
        if name not in previous:
            continue
        cells = [name]
        for field in DELTAS:
            before, after = previous[name][field], row[field]
            if before is None or after is None:
                cells.append("-")
                continue
            delta = after - before
            differences[field].append(delta)
            cells.append(f"{delta:+.3f}" if field in SHARES else f"{delta:+d}")
        lines.append(tuple(cells))

    means = []
    for field in DELTAS:
        values = differences[field]
        means.append(f"{sum(values) / len(values):+.3f}" if values else "-")
    lines.append(("all", *means))
    return _text_table(("name", *DELTAS), lines)


def _read_drawings(path):
    try:
        with path.open(encoding="utf-8") as source:
            drawings = json.load(source)
        if not isinstance(drawings, list):
            raise ValueError("expected a list of forts")
        return drawings
    except (OSError, ValueError) as error:
        raise ValueError(f"cannot read {path}: {error}") from error


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Measure walks and halls in fort drawings.")
    parser.add_argument("drawings", type=Path)
    parser.add_argument("--against", type=Path)
    parser.add_argument("--levels", action="store_true")
    parser.add_argument("--json", dest="output", type=Path)
    args = parser.parse_args(argv)

    try:
        drawings = _read_drawings(args.drawings)
        older = _read_drawings(args.against) if args.against is not None else None
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1

    forts, rows = [], []
    for drawing in sorted(drawings, key=itemgetter("name")):
        levels = _level_rows(drawing)
        row = _fort_row(drawing["name"], levels)
        forts.append(row)
        rows.append(row)
        if args.levels:
            rows.extend(levels)
    rows.append(_all_row(forts))

    if args.output is not None:
        try:
            args.output.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
        except OSError as error:
            print(f"cannot write {args.output}: {error}", file=sys.stderr)
            return 1

    print(_format_rows(rows))
    if older is not None:
        print()
        print(comparison(forts, [measure(fort) for fort in older]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
