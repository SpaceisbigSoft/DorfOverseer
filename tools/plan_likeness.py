"""Compare fort plans around their stairs."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from itertools import combinations

DUG = frozenset(".<>X*B/,")
FAR = 40

_LEVEL_TYPES = ("bedroom", "main")
_NEIGHBORS = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))
_DIRECTIONS = (("north", 0, -1), ("east", 1, 0), ("south", 0, 1), ("west", -1, 0))

try:
    _count_bits = int.bit_count
except AttributeError:
    def _count_bits(bits):
        return bin(bits).count("1")


def tiles(drawing, z, far=FAR, joined=True):
    """Return dug tile offsets on the requested level."""
    level = next((level for level in drawing["levels"] if level["z"] == z), None)
    if level is None:
        return frozenset()

    sx, sy = drawing["stair"]
    x0 = level["x"] - sx
    y0 = level["y"] - sy
    dug = {
        (dx, dy)
        for dy, row in enumerate(level["rows"], y0)
        if -far <= dy <= far
        for dx, cell in enumerate(row, x0)
        if -far <= dx <= far and cell in DUG
    }
    if not joined:
        return frozenset(dug)

    start = min(
        ((dx, dy) for dx, dy in dug if abs(dx) <= 2 and abs(dy) <= 2),
        key=lambda point: (point[0] ** 2 + point[1] ** 2, point),
        default=None,
    )
    if start is None:
        return frozenset(dug)

    dug.remove(start)
    connected = {start}
    pending = [start]
    while pending:
        x, y = pending.pop()
        for dx, dy in _NEIGHBORS:
            neighbor = (x + dx, y + dy)
            if neighbor in dug:
                dug.remove(neighbor)
                connected.add(neighbor)
                pending.append(neighbor)
    return frozenset(connected)


def level_of(drawing, what):
    """Find an indoor level by its furniture and other marks."""
    if what not in _LEVEL_TYPES:
        raise ValueError(f"unknown level type {what!r}")

    marks_by_level = {
        level["z"]: Counter() for level in drawing["levels"] if not level["outside"]
    }
    for mark in drawing["marks"]:
        counts = marks_by_level.get(mark["z"])
        if counts is not None:
            kind = mark["kind"]
            counts["JailBed" if kind == "Bed" and mark.get("use") == "jail" else kind] += 1

    bedroom = max(
        (z for z, counts in marks_by_level.items() if counts["Bed"]),
        key=lambda z: (marks_by_level[z]["Bed"], z),
        default=None,
    )
    if what == "bedroom":
        return bedroom

    ranks = {}
    for z, counts in marks_by_level.items():
        non_doors = sum(counts.values()) - counts["Door"]
        if non_doors:
            dining = counts["Table"] + counts["Chair"]
            ranks[z] = (dining, 0 if dining else non_doors, z)

    # A shared dining and bedroom floor can be the main level.
    if len(ranks) > 1 and bedroom in ranks:
        counts = marks_by_level[bedroom]
        if not counts["Table"] or not counts["Chair"]:
            ranks.pop(bedroom)
    return max(ranks, key=ranks.__getitem__, default=None)


def overlap(a, b):
    """Return the fraction of occupied tiles shared by both sets."""
    union = a | b
    return len(a & b) / len(union) if union else 1.0


def _bit_rows(points):
    origin = min(x for x, _ in points)
    rows = {}
    for x, y in points:
        rows[y] = rows.get(y, 0) | (1 << (x - origin))
    return origin, rows


def likeness(a, b, shift=3, mirrors=True, quarter=False):
    """Return the largest overlap over the permitted alignments."""
    if shift < 0:
        raise ValueError("shift must be nonnegative")
    if not a or not b:
        return overlap(a, b)

    a_origin, a_rows = _bit_rows(a)
    forms = (b, [(-y, x) for x, y in b]) if quarter else (b,)
    signs = ((1, 1), (-1, 1), (1, -1), (-1, -1)) if mirrors else ((1, 1),)
    shifts = range(-shift, shift + 1)
    total = len(a) + len(b)
    limit = min(len(a), len(b))
    best = 0

    for form in forms:
        for sx, sy in signs:
            b_origin, b_rows = _bit_rows([(sx * x, sy * y) for x, y in form])
            for dx in shifts:
                offset = b_origin + dx - a_origin
                left, right = a_rows, b_rows
                # Align at the later origin, where both rows can have bits.
                if offset > 0:
                    left = {y: bits >> offset for y, bits in a_rows.items()}
                elif offset < 0:
                    right = {y: bits >> -offset for y, bits in b_rows.items()}
                for dy in shifts:
                    shared = sum(_count_bits(left.get(y + dy, 0) & bits) for y, bits in right.items())
                    if shared > best:
                        best = shared
                        if best == limit:
                            return best / (total - best)

    return best / (total - best)


def _pair_scores(drawings, what, same_land=False, **kw):
    plans = []
    for drawing in drawings:
        z = level_of(drawing, what)
        if z is not None:
            plans.append((drawing["name"], tiles(drawing, z)))

    for (name_a, a), (name_b, b) in combinations(plans, 2):
        if same_land and name_a.partition("-")[0] != name_b.partition("-")[0]:
            continue
        yield (name_a, name_b), likeness(a, b, **kw)


def compare(drawings, what=("bedroom", "main"), **kw):
    """Score each pair with the requested levels, in drawing order."""
    drawings = tuple(drawings)
    return {
        level_type: {names: round(score, 3) for names, score in _pair_scores(drawings, level_type, **kw)}
        for level_type in what
    }


def _hall_row(dug, dx, dy, distance):
    x, y = dx * distance, dy * distance
    return all((x - side * dy, y + side * dx) in dug for side in (-1, 0, 1))


def habit_marks(tiles):
    """Measure the plan's bounds and straight halls around the stair."""
    wide = high = 0
    if tiles:
        xs, ys = zip(*tiles)
        wide = max(xs) - min(xs) + 1
        high = max(ys) - min(ys) + 1

    reach = {}
    arms = 0
    for name, dx, dy in _DIRECTIONS:
        distance = 2
        while _hall_row(tiles, dx, dy, distance):
            distance += 1
        reach[name] = distance - 1 if distance > 2 else 0
        arms += all(_hall_row(tiles, dx, dy, d) for d in range(3, 6))

    return {"tiles": len(tiles), "wide": wide, "high": high, "arms": arms, "reach": reach}


def main(argv):
    """Print sorted pair scores and return whether any exceeds the cutoff."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("drawings", nargs="+", metavar="drawings.json")
    parser.add_argument("--shift", type=int, default=3)
    parser.add_argument("--quarter", action="store_true")
    parser.add_argument("--most", type=float, default=0.5)
    parser.add_argument("--same-land", action="store_true")
    args = parser.parse_args(argv)
    if args.shift < 0:
        parser.error("--shift must be nonnegative")

    drawings = []
    for filename in args.drawings:
        with open(filename, encoding="utf-8") as source:
            drawings.extend(json.load(source))

    summaries = []
    for what in _LEVEL_TYPES:
        scores = _pair_scores(drawings, what, same_land=args.same_land, shift=args.shift, quarter=args.quarter)
        pairs = sorted(scores, key=lambda pair: pair[1], reverse=True)
        print(what)
        over = 0
        for (name_a, name_b), score in pairs:
            exceeds = score > args.most
            over += exceeds
            flag = "!" if exceeds else " "
            print(f"{flag} {name_a}  {name_b}  {score:.3f}")
        largest = pairs[0][1] if pairs else 0.0
        summaries.append((what, len(pairs), over, largest))

    for what, count, over, largest in summaries:
        print(f"{what}: {count} pairs, {over} over, largest {largest:.3f}")
    return int(any(over for _, _, over, _ in summaries))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
