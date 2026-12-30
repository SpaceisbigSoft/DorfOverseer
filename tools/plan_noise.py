"""Measure digging noise and ore caves in fort drawings.
Use planned ground when supplied and recognize built shapes in older drawings.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from bisect import bisect_left, bisect_right
from collections import defaultdict
from itertools import groupby
from operator import itemgetter
from pathlib import Path

Point = tuple[int, int]
Position = tuple[int, int, int]
Box = tuple[int, int, int, int, int, int]

NOISE_RANGE = 8
CELL_SIZE = 8
WINDOW_RADIUS = 4
CORNER_MIN = 6
RAGGED = 0.30  # Guess for the minimum share of corner-bearing edges.
ROOM_FILL = 0.95
GROW_NEIGHBORS = 5
GROW_ROUNDS = 3
BODY_MIN = 25
FORM_RADIUS = 12
WIDE = 4                # halls are 3 wide: open ground this wide both ways is a room, a hall of tables or an ore body

OPEN_RUN = re.compile(r"[.BX<>]+")
CARDINAL = ((-1, 0), (1, 0), (0, -1), (0, 1))
ADJACENT = tuple((dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy)
HALO_KINDS = {"Bed", "Table", "Chair", "Workshop", "Furnace", "Stockpile", "FarmPlot", "Coffin"}
SHOP_KINDS = {"Workshop", "Furnace"}

COUNTS = ("dug", "ore", "bodies", "largest", "beds", "near_ore", "near_shops", "later_cuts")
SHARES = {
    "ore_share": ("ore", "dug"),
    "near_ore_share": ("near_ore", "beds"),
    "near_shops_share": ("near_shops", "beds"),
    "later_cuts_share": ("later_cuts", "beds"),
}
FIELDS = (
    "name", "dug", "ore", "ore_share", "bodies", "largest", "beds",
    "near_ore", "near_ore_share", "near_shops", "near_shops_share", "later_cuts", "later_cuts_share",
)
DELTAS = ("near_ore_share", "near_shops_share", "later_cuts_share", "ore_share")


def open_points(level: dict) -> set[Point]:
    """What the dwarves dug. (0.120, mends) `land`, the ground open before them, is left out where the drawing tells it (tools/plan_years.py):
    on region4 half of the "ore bodies" were hillside; on goblins1 92 of 100 were real vein."""
    x0, y0 = level["x"], level["y"]
    land = {(x, y) for y, x1, x2 in level.get("land") or () for x in range(x1, x2 + 1)}
    return {
        (x0 + x, y)
        for y, row in enumerate(level["rows"], y0)
        for run in OPEN_RUN.finditer(row)
        for x in range(run.start(), run.end())
    } - land


def outline(tiles: set[Point]) -> tuple[set[Point], set[Point], set[Point]]:
    edges, corners, doors = set(), set(), set()
    for x, y in tiles:
        west = (x - 1, y) not in tiles
        east = (x + 1, y) not in tiles
        north = (x, y - 1) not in tiles
        south = (x, y + 1) not in tiles
        if west or east or north or south:
            edges.add((x, y))
        if (west or east) and (north or south):
            corners.add((x, y))
        if (west and east and not north and not south) or (north and south and not west and not east):
            doors.add((x, y))
    return edges, corners, doors


def components(tiles: set[Point], offsets: tuple[Point, ...]):
    remaining = tiles.copy()
    while remaining:
        start = remaining.pop()
        pending = [start]
        group = [start]
        while pending:
            x, y = pending.pop()
            for dx, dy in offsets:
                other = (x + dx, y + dy)
                if other in remaining:
                    remaining.remove(other)
                    pending.append(other)
                    group.append(other)
        yield group


def rectangular_rooms(non_doors: set[Point]):
    for group in components(non_doors, CARDINAL):
        xs, ys = zip(*group)
        area = (max(xs) - min(xs) + 1) * (max(ys) - min(ys) + 1)
        if len(group) >= ROOM_FILL * area:
            yield group


def points_by_row(tiles: set[Point]) -> dict[int, list[int]]:
    rows = defaultdict(list)
    for x, y in tiles:
        rows[y].append(x)
    return rows


def protected_points(tiles: set[Point], marks: list[dict]) -> set[Point]:
    if not marks:
        return set()
    rows = points_by_row(tiles)
    ys = sorted(rows)
    for xs in rows.values():
        xs.sort()

    protected = set()
    for mark in marks:
        pad = int(mark["kind"] in HALO_KINDS)
        bottom = bisect_left(ys, mark["y1"] - pad)
        top = bisect_right(ys, mark["y2"] + pad)
        for y in ys[bottom:top]:
            xs = rows[y]
            left = bisect_left(xs, mark["x1"] - pad)
            right = bisect_right(xs, mark["x2"] + pad)
            protected.update((x, y) for x in xs[left:right])
    return protected


def ragged_points(tiles: set[Point], edges: set[Point], corners: set[Point]) -> set[Point]:
    changes = defaultdict(list)
    radius = WINDOW_RADIUS
    for x, y in edges:
        corner = int((x, y) in corners)
        changes[y - radius].append((x, 1, corner))
        changes[y + radius + 1].append((x, -1, -corner))

    events = iter(sorted(changes.items()))
    event = next(events, None)
    active = {}
    ragged = set()
    for y, row in sorted(points_by_row(tiles).items()):
        # Keep counts only for columns with edges in the current vertical window.
        while event is not None and event[0] <= y:
            for x, edge_change, corner_change in event[1]:
                edge_count, corner_count = active.get(x, (0, 0))
                edge_count += edge_change
                if edge_count:
                    active[x] = (edge_count, corner_count + corner_change)
                else:
                    del active[x]
            event = next(events, None)

        columns = sorted(active)
        edge_prefix = [0]
        corner_prefix = [0]
        for x in columns:
            edge_count, corner_count = active[x]
            edge_prefix.append(edge_prefix[-1] + edge_count)
            corner_prefix.append(corner_prefix[-1] + corner_count)
        if corner_prefix[-1] < CORNER_MIN:
            continue
        for x in row:
            left = bisect_left(columns, x - radius)
            right = bisect_right(columns, x + radius)
            corner_count = corner_prefix[right] - corner_prefix[left]
            edge_count = edge_prefix[right] - edge_prefix[left]
            if corner_count >= CORNER_MIN and corner_count >= RAGGED * edge_count:
                ragged.add((x, y))
    return ragged


def grow(ragged: set[Point], eligible: set[Point]) -> set[Point]:
    remaining = eligible - ragged
    hits = defaultdict(int)
    frontier = ragged
    for _ in range(GROW_ROUNDS):
        added = set()
        for x, y in frontier:
            for dx, dy in ADJACENT:
                other = (x + dx, y + dy)
                if other in remaining:
                    hits[other] += 1
                    if hits[other] == GROW_NEIGHBORS:
                        remaining.remove(other)
                        added.add(other)
        if not added:
            break
        # New tiles contribute neighbours starting with the next round.
        ragged.update(added)
        frontier = added
    return ragged


def wide_points(tiles: set[Point], marks: list[dict]) -> set[Point]:
    """Open ground at least WIDE both ways that is no room: neither a filled rectangle nor furnished."""
    square = [(dx, dy) for dx in range(WIDE) for dy in range(WIDE)]
    wide = set()
    for x, y in tiles:
        if all((x + dx, y + dy) in tiles for dx, dy in square):
            wide.update((x + dx, y + dy) for dx, dy in square)
    used = protected_points(tiles, marks)
    out = set()
    for group in components(wide, CARDINAL):
        xs, ys = zip(*group)
        area = (max(xs) - min(xs) + 1) * (max(ys) - min(ys) + 1)
        if len(group) < 0.9 * area and len(used.intersection(group)) < 0.25 * len(group):
            out.update(group)
    return out - used


def row_masks(tiles: set[Point], origin: int) -> dict[int, int]:
    rows = defaultdict(int)
    for x, y in tiles:
        rows[y] |= 1 << (x - origin)
    return rows


def form_neighborhood(focus: set[Point], origin: int) -> dict[int, int]:
    nearby = defaultdict(int)
    for y, row in row_masks(focus, origin).items():
        span = row
        for distance in range(1, FORM_RADIUS + 1):
            span |= (row << distance) | (row >> distance)
        for yy in range(y - FORM_RADIUS, y + FORM_RADIUS + 1):
            nearby[yy] |= span
    return nearby


def court_interior(width: int, height: int, cut: int) -> tuple[int, ...]:
    masks = []
    for y in range(height):
        notch = max(0, cut - min(y, height - 1 - y))
        masks.append(((1 << max(0, width - 2 * notch)) - 1) << notch)
    return tuple(masks)


def court_fits(rows: tuple[int, ...], x: int, width: int, interior: tuple[int, ...]) -> bool:
    holes = []
    hole_count = 0
    last_row = len(rows) - 1
    for y, (row, inside) in enumerate(zip(rows, interior)):
        missing = inside & ~(row >> x)
        if missing:
            count = missing.bit_count()
            hole_count += count
            if hole_count > 4 or (count > 2 and 2 * y != last_row):
                return False
            holes.append((y, missing))

    for y, missing in holes:
        opposite = rows[last_row - y]
        while missing:
            bit = missing & -missing
            if opposite & (1 << (x + width - bit.bit_length())):
                return False
            missing ^= bit
    return True


def mark_courts(rows: dict[int, int], nearby: dict[int, int], forms: dict[int, int]) -> None:
    for height in range(5, 12):
        shapes = [
            (width, tuple(court_interior(width, height, cut) for cut in (1, 2, 3)))
            for width in range(max(5, height - 2), min(11, height + 2) + 1)
        ]
        for y, search in nearby.items():
            middle = y + height // 2
            center = rows.get(middle, 0)
            # The central cross has five interior tiles, so at least one is dug.
            cross = center | (center << 1) | (center >> 1) | rows.get(middle - 1, 0) | rows.get(middle + 1, 0)
            if not cross:
                continue

            stripe = tuple(rows.get(y + dy, 0) for dy in range(height))
            rims = []
            left = right = 0
            for dy in range(3):
                rim = stripe[dy] | stripe[-1 - dy]
                left = rim | (left >> 1)
                right = rim | (right << 1)
                rims.append((left, right))

            for width, interiors in shapes:
                possible = search & (cross >> (width // 2))
                for (left, right), interior in zip(rims, interiors):
                    possible &= ~(left | (right >> (width - 1)))
                    if not possible:
                        break
                    candidates = possible
                    while candidates:
                        first = candidates & -candidates
                        candidates ^= first
                        x = first.bit_length() - 1
                        if court_fits(stripe, x, width, interior):
                            span = ((1 << width) - 1) << x
                            for yy in range(y, y + height):
                                forms[yy] |= span


def seven_starts(row: int) -> int:
    pairs = row & (row >> 1)
    return pairs & (pairs >> 2) & (pairs >> 4) & (row >> 6)


def bay_spans(bay: int, outer: int, search: int, length: int) -> int:
    full = (1 << length) - 1
    bay &= full
    dug_starts = bay & ~(bay << 1)
    if dug_starts.bit_count() < 2 or (full & ~outer).bit_count() < 6:
        return 0

    blocked = seven_starts(bay) | seven_starts(full ^ bay)
    spans = covered_end = 0
    for start in range(length - 8):
        first = 1 << start
        later = blocked >> start
        # Stop before the seventh tile of the first forbidden stretch.
        limit = min(length, start + (later & -later).bit_length() + 5) if later else length
        starts = dug_starts | (bay & first)
        for end in range(limit, max(start + 8, covered_end), -1):
            span = (1 << end) - first
            if not (span & search) or (starts & span).bit_count() < 2:
                break
            if 5 * (outer & span).bit_count() <= 2 * (end - start):
                spans |= span
                covered_end = end
                break
    return spans


def mark_halls(rows: dict[int, int], nearby: dict[int, int], forms: dict[int, int]) -> None:
    for y, search in nearby.items():
        bands = rows.get(y, 0) & rows.get(y + 1, 0) & rows.get(y + 2, 0)
        while bands & search:
            x = (bands & -bands).bit_length() - 1
            tail = bands >> x
            # Adding one flips the initial run of dug tiles and the rock after it.
            length = (tail ^ (tail + 1)).bit_length() - 1
            band = ((1 << length) - 1) << x
            bands ^= band
            within = (band & search) >> x
            if length < 9 or not within:
                continue

            found = []
            for side, outer in ((y - 1, y - 2), (y + 3, y + 4)):
                bays = bay_spans(rows.get(side, 0) >> x, rows.get(outer, 0) >> x, within, length) << x
                found.append((side, bays))
            # Where bays are on one side only the other must be mostly rock: a strip inside a wide cave is no hall.
            (north, above), (south, below) = found
            for side, only in ((south, above & ~below), (north, below & ~above)):
                if only and 5 * (rows.get(side, 0) & only).bit_count() > 2 * only.bit_count():
                    above, below = above & ~only, below & ~only
            found = [(north, above), (south, below)]
            spine = above | below
            if spine:
                for side, bays in found:
                    forms[side] |= bays
                for yy in range(y, y + 3):
                    forms[yy] |= spine


def built_forms(tiles: set[Point]) -> set[Point]:
    """Return the dug tiles of rounded courts and pillared halls."""
    return _built_forms(tiles, tiles)


def _built_forms(tiles: set[Point], focus: set[Point]) -> set[Point]:
    if not focus:
        return set()
    built = set()
    for turned in (False, True):
        scan = {(y, x) for x, y in tiles} if turned else tiles
        seeds = {(y, x) for x, y in focus} if turned else focus
        origin = min(x for x, _ in scan) - FORM_RADIUS
        rows = row_masks(scan, origin)
        nearby = form_neighborhood(seeds, origin)
        forms = defaultdict(int)
        if not turned:
            mark_courts(rows, nearby, forms)
        mark_halls(rows, nearby, forms)

        found = ((x, y) for x, y in scan if forms.get(y, 0) & (1 << (x - origin)))
        if turned:
            built.update((y, x) for x, y in found)
        else:
            built.update(found)
    return built


def mirrored_body(body: set[Point]) -> bool:
    xs, ys = zip(*body)
    left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
    if min(right - left, bottom - top) + 1 > 12:
        return False

    for overlap in (
        sum((left + right - x, y) in body for x, y in body),
        sum((x, top + bottom - y) in body for x, y in body),
    ):
        if 100 * overlap >= 88 * (2 * len(body) - overlap):
            return True
    return False


def large_diamond(body: set[Point], tiles: set[Point]) -> bool:
    # A large solid diamond can contain a complete cut-corner box.
    xs, ys = zip(*body)
    left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
    span = right - left
    if span < 14 or span % 2 or span != bottom - top:
        return False

    radius = span // 2
    cx, cy = left + radius, top + radius
    if any(abs(x - cx) + abs(y - cy) > radius for x, y in body):
        return False
    return all(
        (x, y) in tiles
        for y in range(top, bottom + 1)
        for reach in (radius - abs(y - cy),)
        for x in range(cx - reach, cx + reach + 1)
    )


def ore_bodies(tiles: set[Point], marks: list[dict], planned: set[Point] | None = None) -> list[list[Point]]:
    if len(tiles) < BODY_MIN:
        return []
    ragged = ragged_all(tiles, marks) | wide_points(tiles, marks)
    if planned is not None:
        ragged.difference_update(planned)
    bodies = [group for group in components(ragged, ADJACENT) if len(group) >= BODY_MIN]
    if planned is not None or not bodies:
        return bodies

    forms = _built_forms(tiles, {point for body in bodies for point in body})
    ore = []
    for body in bodies:
        points = set(body)
        if mirrored_body(points):
            continue
        built = points & forms
        if not built or large_diamond(points, tiles):
            ore.append(body)
        elif 5 * len(built) < 3 * len(body):
            ore.extend(group for group in components(points - built, ADJACENT) if len(group) >= BODY_MIN)
    return ore


def ragged_all(tiles: set[Point], marks: list[dict]) -> set[Point]:
    edges, corners, doors = outline(tiles)
    if len(corners) < CORNER_MIN:
        return set()

    non_doors = tiles - doors
    eligible = non_doors.copy()
    for x, y in doors:
        eligible.difference_update((x + dx, y + dy) for dx, dy in CARDINAL)
    if len(corners & eligible) < CORNER_MIN:
        return set()
    for room in rectangular_rooms(non_doors):
        eligible.difference_update(room)

    # The original outline avoids adding corners where rooms were excluded.
    edges.intersection_update(eligible)
    corners.intersection_update(eligible)
    if len(corners) < CORNER_MIN:
        return set()
    eligible.difference_update(protected_points(eligible, marks))
    return grow(ragged_points(eligible, edges, corners), eligible)


def near(a: Box, b: Box) -> bool:
    """Compare inclusive boxes in x1, y1, z1, x2, y2, z2 order."""
    return all(a[axis] <= b[axis + 3] + NOISE_RANGE and b[axis] <= a[axis + 3] + NOISE_RANGE for axis in range(3))


def contains(box: Box, point: Position) -> bool:
    return all(box[axis] <= value <= box[axis + 3] for axis, value in enumerate(point))


def mark_box(mark: dict) -> Box:
    return mark["x1"], mark["y1"], mark["z"], mark["x2"], mark["y2"], mark["z"]


def work_groups(marks: list[dict], inner: set[int]) -> tuple[list[Box], dict[Position, int]]:
    works = []
    beds = {}
    for z, run in groupby(marks, key=itemgetter("z")):
        if z not in inner:
            continue
        group = list(run)
        for mark in group:
            if mark["kind"] == "Bed":
                beds.setdefault((mark["x1"], mark["y1"], z), len(works))
        works.append((
            min(mark["x1"] for mark in group), min(mark["y1"] for mark in group), z,
            max(mark["x2"] for mark in group), max(mark["y2"] for mark in group), z,
        ))
    return works, beds


def ore_cells(bodies: list[list[Point]]) -> dict[Point, list[Point]]:
    cells = defaultdict(list)
    for body in bodies:
        for x, y in body:
            cells[x // CELL_SIZE, y // CELL_SIZE].append((x, y))
    return cells


def has_near_ore(bed: Position, index: dict[int, dict[Point, list[Point]]]) -> bool:
    x, y, z = bed
    x1, x2 = x - NOISE_RANGE, x + NOISE_RANGE
    y1, y2 = y - NOISE_RANGE, y + NOISE_RANGE
    for level in range(z - NOISE_RANGE, z + NOISE_RANGE + 1):
        cells = index.get(level)
        if cells:
            for cx in range(x1 // CELL_SIZE, x2 // CELL_SIZE + 1):
                for cy in range(y1 // CELL_SIZE, y2 // CELL_SIZE + 1):
                    if any(x1 <= ox <= x2 and y1 <= oy <= y2 for ox, oy in cells.get((cx, cy), ())):
                        return True
    return False


def add_shares(row: dict) -> dict:
    for name, (count, total) in SHARES.items():
        row[name] = round(row[count] / row[total], 3) if row[total] else 0.0
    return row


def measure(fort: dict) -> dict:
    levels = [level for level in fort["levels"] if not level["outside"]]
    inner = {level["z"] for level in levels}
    works, beds = work_groups(fort["marks"], inner)
    marks_by_z = defaultdict(list)
    shops_by_z = defaultdict(list)
    for mark in fort["marks"]:
        z = mark["z"]
        if z in inner:
            marks_by_z[z].append(mark)
            if mark["kind"] in SHOP_KINDS:
                shops_by_z[z].append(mark_box(mark))

    row = dict.fromkeys(COUNTS, 0)
    row["name"] = fort["name"]
    row["beds"] = len(beds)
    index = {}
    for level in levels:
        z = level["z"]
        tiles = open_points(level)
        runs = level.get("planned")
        planned = None if runs is None else {(x, y) for y, x1, x2 in runs for x in range(x1, x2 + 1)}
        bodies = ore_bodies(tiles, marks_by_z[z], planned)
        row["dug"] += len(tiles)
        row["bodies"] += len(bodies)
        for body in bodies:
            row["ore"] += len(body)
            row["largest"] = max(row["largest"], len(body))
        if beds and bodies:
            index[z] = ore_cells(bodies)

    for bed, first_work in beds.items():
        bed_box = (*bed, *bed)
        z = bed[2]
        row["near_ore"] += has_near_ore(bed, index)
        row["near_shops"] += any(
            near(bed_box, shop)
            for level in range(z - NOISE_RANGE, z + NOISE_RANGE + 1)
            for shop in shops_by_z.get(level, ())
        )
        row["later_cuts"] += any(
            near(bed_box, works[i]) and not contains(works[i], bed)
            for i in range(first_work + 1, len(works))
        )
    return add_shares(row)


def text_table(headers: tuple[str, ...], rows) -> str:
    lines = [headers, *rows]
    widths = [max(map(len, column)) for column in zip(*lines)]
    return "\n".join(
        "  ".join([line[0].ljust(widths[0]), *(value.rjust(width) for value, width in zip(line[1:], widths[1:]))])
        for line in lines
    )


def table(rows) -> str:
    ordered = sorted(rows, key=itemgetter("name"))
    total = {field: sum(row[field] for row in ordered) for field in COUNTS}
    total["name"] = "all"
    ordered.append(add_shares(total))
    return text_table(
        FIELDS,
        (tuple(f"{row[field]:.3f}" if field in SHARES else str(row[field]) for field in FIELDS) for row in ordered),
    )


def comparison(rows: list[dict], older: list[dict]) -> str:
    previous = {row["name"]: row for row in older}
    return text_table(
        ("name", *DELTAS),
        (
            (name, *(f"{row[field] - previous[name][field]:+.3f}" for field in DELTAS))
            for row in sorted(rows, key=itemgetter("name"))
            if (name := row["name"]) in previous
        ),
    )


def read_drawings(path: Path) -> list[dict]:
    try:
        with path.open(encoding="utf-8") as source:
            return json.load(source)
    except (OSError, ValueError) as error:
        raise ValueError(f"cannot read {path}: {error}") from error


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Measure digging noise and ore caves in fort drawings.")
    parser.add_argument("drawings", type=Path)
    parser.add_argument("--json", dest="output", type=Path)
    parser.add_argument("--against", type=Path)
    args = parser.parse_args(argv)

    try:
        drawings = read_drawings(args.drawings)
        older_drawings = read_drawings(args.against) if args.against is not None else None
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1

    rows = [measure(fort) for fort in drawings]
    older = [measure(fort) for fort in older_drawings] if older_drawings is not None else None
    if args.output is not None:
        try:
            args.output.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
        except OSError as error:
            print(f"cannot write {args.output}: {error}", file=sys.stderr)
            return 1

    print(table(rows))
    if older is not None:
        print()
        print(comparison(rows, older))
    return 0


if __name__ == "__main__":
    sys.exit(main())
