from __future__ import annotations

import argparse
import gzip
import json
import random
import string
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


MIN_SPAN = 24
STAIRS = frozenset("<>X")
OPEN = frozenset(".~%<>XTB/,")
DUG = frozenset(".<>X*B")
NEIGHBOURS = tuple(
    (dx, dy)
    for dy in (-1, 0, 1)
    for dx in (-1, 0, 1)
    if dx or dy
)

PAPER = (35, 31, 29)
INK = (237, 226, 207)
AIR = (24, 23, 22)
ROCK = (58, 52, 47)
WALL = (99, 86, 73)
FLOOR = (211, 193, 157)
STAIR = (250, 195, 75)
WATER = (49, 111, 168)
MAGMA = (215, 76, 41)
GRASS = (108, 145, 78)
DIG = (158, 112, 66)
DOOR = (128, 78, 48)
BED = (85, 142, 193)
FURNITURE = (181, 137, 90)
STATUE = (151, 138, 166)
WORKSHOP = (217, 134, 67)
FARM = (129, 129, 76)
STOCKPILE = (178, 190, 105)
BURIAL = (128, 150, 165)
WELL = (83, 194, 201)
TRAP = (177, 64, 66)
BUILDING = (161, 115, 150)

TILE_COLOURS = {
    " ": AIR,
    ".": FLOOR,
    "~": WATER,
    "%": MAGMA,
    "<": STAIR,
    ">": STAIR,
    "X": STAIR,
    "T": FLOOR,
    "*": DIG,
    "B": BUILDING,
    "/": FLOOR,
    ",": FLOOR,
}
BUILDING_COLOURS = {
    "Door": DOOR,
    "Hatch": DOOR,
    "Bed": BED,
    "Table": FURNITURE,
    "Chair": FURNITURE,
    "Statue": STATUE,
    "Workshop": WORKSHOP,
    "Furnace": WORKSHOP,
    "FarmPlot": FARM,
    "Coffin": BURIAL,
    "Slab": BURIAL,
    "Well": WELL,
    "Trap": TRAP,
}
UNDERLAYS = {
    "Stockpile": (*STOCKPILE, 95),
    "Civzone": (*BUILDING, 72),
}


def _axis(lo, hi, centre, pad, far):
    lower, upper = centre - far, centre + far + 1
    start = max(lower, lo - pad)
    stop = min(upper, hi + pad + 1)
    span = max(MIN_SPAN, stop - start)
    start = min(max(lower, start - (span - (stop - start)) // 2), upper - span)
    return start, start + span


def trim(drawing, pad=2, far=62):
    if pad < 0 or 2 * far + 1 < MIN_SPAN:
        raise ValueError("pad must be nonnegative and far must be at least 12")

    sx, sy = drawing["stair"]
    levels = sorted(drawing["levels"], key=lambda level: level["z"], reverse=True)
    x_min = x_max = sx
    y_min = y_max = sy
    for level in levels:
        if level.get("outside"):
            continue
        x, y = level["x"], level["y"]
        row_start = max(0, sy - far - y)
        row_stop = max(0, sy + far + 1 - y)
        col_start = max(0, sx - far - x)
        col_stop = max(0, sx + far + 1 - x)
        for dy, row in enumerate(level["rows"][row_start:row_stop], row_start):
            for dx, tile in enumerate(row[col_start:col_stop], col_start):
                if tile not in "#a ~%":
                    x_min = min(x_min, x + dx)
                    x_max = max(x_max, x + dx)
                    y_min = min(y_min, y + dy)
                    y_max = max(y_max, y + dy)

    left, right = _axis(x_min, x_max, sx, pad, far)
    top, bottom = _axis(y_min, y_max, sy, pad, far)
    width = right - left
    kept = []
    for index, level in enumerate(levels):
        source = level["rows"]
        start = max(0, left - level["x"])
        stop = max(0, right - level["x"])
        prefix = " " * min(width, max(0, level["x"] - left))
        rows = []
        for y in range(top, bottom):
            dy = y - level["y"]
            row = source[dy][start:stop] if 0 <= dy < len(source) else ""
            rows.append((prefix + row).ljust(width))
        if index == 0 or any(DUG.intersection(row) for row in rows):
            kept.append({**level, "x": left, "y": top, "rows": rows})
    return {**drawing, "levels": kept}


def connected(drawing):
    levels = {level["z"]: level for level in drawing["levels"]}

    def tile_at(z, x, y):
        level = levels.get(z)
        if level is None:
            return " "
        dx, dy = x - level["x"], y - level["y"]
        if 0 <= dy < len(level["rows"]):
            row = level["rows"][dy]
            if 0 <= dx < len(row):
                return row[dx]
        return " "

    sx, sy = drawing["stair"]
    top_down = sorted(levels, reverse=True)
    start = next(((z, sx, sy) for z in top_down if tile_at(z, sx, sy) in STAIRS), None)
    if start is None:
        start = next(((z, sx, sy) for z in top_down if tile_at(z, sx, sy) in OPEN), None)

    seen = set()
    pending = []
    if start is not None:
        seen.add(start)
        pending.append(start)
    while pending:
        z, x, y = pending.pop()
        for dx, dy in NEIGHBOURS:
            neighbour = (z, x + dx, y + dy)
            if neighbour not in seen and tile_at(*neighbour) in OPEN:
                seen.add(neighbour)
                pending.append(neighbour)
        if tile_at(z, x, y) in STAIRS:
            for nz in (z - 1, z + 1):
                neighbour = (nz, x, y)
                if neighbour not in seen and tile_at(*neighbour) in STAIRS:
                    seen.add(neighbour)
                    pending.append(neighbour)

    kept = []
    for level in drawing["levels"]:
        if level.get("outside"):
            kept.append(level)
            continue
        z, x, y = level["z"], level["x"], level["y"]
        rows = [
            "".join(
                "#" if tile in OPEN and (z, x + dx, y + dy) not in seen else tile
                for dx, tile in enumerate(row)
            )
            for dy, row in enumerate(level["rows"])
        ]
        kept.append({**level, "rows": rows})
    return {**drawing, "levels": kept}


def _paint_level(image, draw, level, marks, left, top, cell):
    rows = level["rows"]
    width, height = len(rows[0]), len(rows)
    outside = level.get("outside")
    draw.rectangle((left - 1, top - 1, left + width * cell, top + height * cell), fill=WALL)
    for y, row in enumerate(rows):
        for x, tile in enumerate(row):
            if tile in "#a":
                beside_open = any(
                    0 <= x + dx < width and 0 <= y + dy < height and rows[y + dy][x + dx] in OPEN
                    for dx, dy in NEIGHBOURS
                )
                colour = WALL if beside_open else ROCK
            elif outside and tile in ".T":
                colour = GRASS
            else:
                colour = TILE_COLOURS.get(tile, FLOOR)
            px, py = left + x * cell, top + y * cell
            draw.rectangle((px, py, px + cell - 1, py + cell - 1), fill=colour)

    tint = ImageDraw.Draw(image, "RGBA")
    gap = 1 if cell > 1 else 0
    for mark in sorted(marks, key=lambda mark: mark["kind"] not in UNDERLAYS):
        kind = mark["kind"]
        x1 = left + (mark["x1"] - level["x"]) * cell
        y1 = top + (mark["y1"] - level["y"]) * cell
        x2 = left + (mark["x2"] - level["x"] + 1) * cell - 1 - gap
        y2 = top + (mark["y2"] - level["y"] + 1) * cell - 1 - gap
        box = (
            max(left, x1), max(top, y1),
            min(left + width * cell - 1, x2), min(top + height * cell - 1, y2),
        )
        if box[0] > box[2] or box[1] > box[3]:
            continue
        if kind in UNDERLAYS:
            tint.rectangle(box, fill=UNDERLAYS[kind])
        else:
            draw.rectangle(box, fill=BUILDING_COLOURS.get(kind, BUILDING))


def _paint_side(draw, levels, stair_x, left, top, cell):
    rows = levels[0]["rows"]
    width, height = len(rows[0]), len(rows)
    shades = [
        tuple(round(a + (b - a) * count / height) for a, b in zip(ROCK, FLOOR))
        for count in range(height + 1)
    ]
    draw.rectangle((left - 1, top - 1, left + width * cell, top + len(levels) * cell), fill=WALL)
    for y, level in enumerate(levels):
        for x, column in enumerate(zip(*level["rows"])):
            count = sum(tile in OPEN for tile in column)
            px, py = left + x * cell, top + y * cell
            draw.rectangle((px, py, px + cell - 1, py + cell - 1), fill=shades[count])
    px = left + (stair_x - levels[0]["x"]) * cell + cell // 2
    draw.line((px, top, px, top + len(levels) * cell - 1), fill=STAIR)


def paint(drawing, letter, cell=7) -> Image.Image:
    if len(letter) != 1 or letter not in string.ascii_letters:
        raise ValueError("letter must be a single ASCII letter")
    if cell < 1:
        raise ValueError("cell must be positive")

    drawing = trim(connected(drawing))
    levels = drawing["levels"]
    marks_by_level = {}
    for mark in drawing["marks"]:
        marks_by_level.setdefault(mark["z"], []).append(mark)

    width = len(levels[0]["rows"][0]) if levels else MIN_SPAN
    height = len(levels[0]["rows"]) if levels else 1
    captions = [f"level {index}" for index in range(1, len(levels) + 1)] + ["side view"]
    caption_font = ImageFont.load_default(size=13)
    caption_height = 21
    panel_width = max(width * cell, max(caption_font.getbbox(text)[2] for text in captions))
    panel_height = caption_height + max(height, len(levels)) * cell
    margin, gap, header = 18, 17, 62

    layouts = []
    for columns in range(1, len(captions) + 1):
        rows = (len(captions) + columns - 1) // columns
        sheet_width = 2 * margin + columns * panel_width + (columns - 1) * gap
        sheet_height = header + rows * panel_height + (rows - 1) * gap + margin
        layouts.append((columns, sheet_width, sheet_height))
    columns, sheet_width, sheet_height = min(layouts, key=lambda layout: abs(layout[1] / layout[2] - 1.5))

    image = Image.new("RGB", (sheet_width, sheet_height), PAPER)
    draw = ImageDraw.Draw(image)
    draw.text((margin, 8), letter, font=ImageFont.load_default(size=36), fill=INK)
    for index, caption in enumerate(captions):
        row, column = divmod(index, columns)
        left = margin + column * (panel_width + gap)
        top = header + row * (panel_height + gap)
        draw.text((left, top), caption, font=caption_font, fill=INK)
        top += caption_height
        if index < len(levels):
            level = levels[index]
            _paint_level(image, draw, level, marks_by_level.get(level["z"], ()), left, top, cell)
        elif levels:
            _paint_side(draw, levels, drawing["stair"][0], left, top, cell)
    return image


def legend() -> Image.Image:
    entries = (
        ("Air", AIR), ("Rock", ROCK), ("Wall", WALL), ("Floor", FLOOR),
        ("Stairs", STAIR), ("Water", WATER), ("Magma", MAGMA), ("Grass", GRASS),
        ("Digging", DIG), ("Door", DOOR), ("Bed", BED), ("Furniture", FURNITURE),
        ("Statue", STATUE), ("Workshop", WORKSHOP), ("Farm", FARM), ("Stockpile", UNDERLAYS["Stockpile"]),
        ("Burial", BURIAL), ("Well", WELL), ("Trap", TRAP), ("Building", BUILDING),
        ("Zone", UNDERLAYS["Civzone"]),
    )
    columns, column_width, row_height, margin = 4, 113, 26, 12
    rows = (len(entries) + columns - 1) // columns
    image = Image.new("RGB", (2 * margin + columns * column_width, 2 * margin + rows * row_height), PAPER)
    draw = ImageDraw.Draw(image)
    tint = ImageDraw.Draw(image, "RGBA")
    font = ImageFont.load_default(size=14)
    for index, (label, colour) in enumerate(entries):
        row, column = divmod(index, columns)
        x, y = margin + column * column_width, margin + row * row_height
        swatch = (x, y + 3, x + 16, y + 19)
        if len(colour) == 4:
            draw.rectangle(swatch, fill=FLOOR)
            tint.rectangle(swatch, fill=colour)
        else:
            draw.rectangle(swatch, fill=colour)
        draw.text((x + 24, y + 2), label, font=font, fill=INK)
    return image


def sheet_set(drawings, out, seed=1):
    shuffled = list(drawings)
    if len(shuffled) > len(string.ascii_uppercase):
        raise ValueError("at most 26 drawings are supported")
    random.Random(seed).shuffle(shuffled)

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    key = {}
    panels = []
    for letter, drawing in zip(string.ascii_uppercase, shuffled):
        filename = f"plan-{letter}.png"
        paint(drawing, letter).save(out / filename)
        key[letter] = drawing["name"]
        panels.append(
            f'<section><h2>{letter}</h2><a href="{filename}">'
            f'<img src="{filename}" alt="Plan {letter}"></a></section>'
        )

    legend().save(out / "legend.png")
    page = [
        "<!doctype html>",
        '<html lang="en">',
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>Fort plans</title>",
        "<style>",
        "body { background: #231f1d; color: #ede2cf; font: 16px system-ui, sans-serif; margin: 24px; }",
        "img { display: block; max-width: 100%; height: auto; }",
        "section { margin-block: 28px; }",
        "h2 { font-size: 1.1rem; margin-block: 0 8px; }",
        "</style>",
        "<main>",
        "<p>Put these in order: the one you like best first. Only the letters matter.</p>",
        '<img src="legend.png" alt="Plan legend">',
        *panels,
        "</main>",
        "</html>",
    ]
    (out / "index.html").write_text("\n".join(page) + "\n", encoding="utf-8")
    (out / "key.json").write_text(json.dumps(key, indent=2) + "\n", encoding="utf-8")
    return key


def main():
    parser = argparse.ArgumentParser(description="Paint anonymous fort plans.")
    parser.add_argument("drawings", type=Path)
    parser.add_argument("out_folder", type=Path)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    opener = gzip.open if args.drawings.suffix.lower() == ".gz" else open
    with opener(args.drawings, "rt", encoding="utf-8") as source:
        drawings = json.load(source)
    sheet_set(drawings, args.out_folder, seed=args.seed)


if __name__ == "__main__":
    main()
