"""Render one copied format-1 saga as an offline HTML event atlas."""

import argparse
from collections import defaultdict
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import tempfile


STYLE = """
:root { color-scheme: light; background: #eee5d5; color: #2e231c; font: 100%/1.55 Georgia, serif; }
body { max-width: 84rem; margin: auto; padding: clamp(1rem, 3vw, 3rem); }
header { border-bottom: 2px solid #70543c; padding-bottom: 1.25rem; margin-bottom: 1.5rem; }
h1, h2, h3, p { margin: 0; }
h1 { font-size: clamp(2.25rem, 6vw, 4rem); line-height: 1.05; margin-bottom: .8rem; }
header p + p { margin-top: .4rem; }
a { color: #22555e; text-underline-offset: .16em; }
a:focus-visible { outline: 2px solid #22555e; outline-offset: 3px; }
code { font-size: .82rem; overflow-wrap: anywhere; }
.source, .plot-caption, .event-meta, .event-people { color: #584638; }
.layout { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); gap: clamp(1rem, 3vw, 3rem); }
section > h2 { font-size: 1.5rem; margin-bottom: .5rem; }
.levels { display: flex; flex-wrap: wrap; gap: .4rem 1rem; margin: .75rem 0; }
.events { margin: 0; padding: 0; list-style: none; }
.event, .plate { background: #faf4e8; border: 1px solid #ab987f; border-radius: .2rem; margin-bottom: .6rem; }
.event { padding: .7rem .85rem; overflow-wrap: anywhere; }
.event:target { outline: 2px solid #865225; background: #fff1c9; }
.event-meta, .event-people, .event-place { font-size: .9rem; }
.event-caption { font-size: 1.08rem; }
.plate { margin: 0 0 .8rem; padding: .7rem .85rem; }
.plot { display: block; width: 100%; height: auto; }
.grid { stroke: #c8b79e; stroke-width: 1; }
.frame { stroke: #70543c; stroke-width: 1.5; fill: none; }
.plot text { fill: #2e231c; font: 13px system-ui, sans-serif; }
.pin circle { fill: #285c64; stroke: #fff7e9; stroke-width: 1.1; }
.pin:hover circle, .pin:focus circle, .pin:target circle { fill: #8b431c; stroke: #2e231c; stroke-width: 2.5; }
.pin:target { outline: 0; }
@media (max-width: 54rem) { .layout { grid-template-columns: 1fr; } }
@media print { body { padding: 0; } .plate, .event { break-inside: avoid; } }
"""

# Screen units for the square coordinate grid and the space for axis labels.
LEFT, TOP, SIDE = 63, 28, 350


def read_saga(data):
    """Apply the saga reader's row checks, ID replacement and stable time sort."""
    by_id = {}
    skipped = duplicates = 0
    for line in data.splitlines():
        try:
            row = json.loads(line.decode("utf-8", errors="replace"))
        except (ValueError, RecursionError):
            skipped += 1
            continue
        if not (isinstance(row, dict) and type(row.get("t")) is int
                and isinstance(row.get("id"), str) and isinstance(row.get("kind"), str)):
            skipped += 1
            continue
        duplicates += row["id"] in by_id
        by_id[row["id"]] = row
    return sorted(by_id.values(), key=lambda row: row["t"]), skipped, duplicates


def position(row):
    place = row.get("place")
    if isinstance(place, dict) and all(type(place.get(axis)) is int for axis in ("x", "y", "z")):
        return place["x"], place["y"], place["z"]
    return None


def esc(value):
    # Escaped JSON may contain an unpaired surrogate. Replace it before UTF-8 output.
    return escape(value.encode("utf-8", errors="replace").decode("utf-8"))


def field(row, key, fallback=""):
    value = row.get(key)
    return esc(value) if isinstance(value, str) and value else fallback


def event_html(number, row, xyz):
    source_id = esc(row["id"])
    date = field(row, "date", "Date unknown")
    caption = field(row, "what", "Description unavailable")
    location = "Location unknown"
    if xyz is not None:
        x, y, z = xyz
        location = f'<a href="#pin-{number}">x {x}, y {y}, raw z {z}</a>'
    people = row.get("people")
    if not isinstance(people, list):
        people = []
    names = [field(person, "name") or field(person, "call") for person in people if isinstance(person, dict)]
    names = ", ".join(filter(None, names))
    credits = f'<p class="event-people">{names}</p>' if names else ""
    return (
        f'<li class="event" id="event-{number}" data-event-id="{source_id}" data-tick="{row["t"]}">'
        f'<p class="event-meta">{date} · tick {row["t"]} · {esc(row["kind"])} · <code>{source_id}</code></p>'
        f'<p class="event-caption">{caption}</p>{credits}<p class="event-place">{location}</p></li>'
    )


def axis_grid(x_min, y_min, span):
    ticks = sorted({0, span // 2, span})
    right, bottom = LEFT + SIDE, TOP + SIDE
    parts = [f'<rect class="frame" x="{LEFT}" y="{TOP}" width="{SIDE}" height="{SIDE}"/>']
    for tick in ticks:
        px = LEFT + tick * SIDE // span
        py = TOP + tick * SIDE // span
        parts.extend([
            f'<path class="grid" d="M{px} {TOP}V{bottom} M{LEFT} {py}H{right}"/>',
            f'<text x="{px}" y="{bottom + 22}" text-anchor="middle">{x_min + tick}</text>',
            f'<text x="{LEFT - 8}" y="{py + 5}" text-anchor="end">{y_min + tick}</text>',
        ])
    parts.extend([
        f'<text x="{LEFT + SIDE // 2}" y="{bottom + 44}" text-anchor="middle">x →</text>',
        f'<text x="{LEFT - 8}" y="{TOP - 10}" text-anchor="end">y ↓</text>',
    ])
    return "".join(parts)


def plot_html(z, entries, x_min, y_min, span, grid):
    # All plates share a scale. Integer arithmetic keeps large inputs renderable.
    pins = []
    for number, row, x, y in entries:
        cx = LEFT + (x - x_min) * SIDE // span
        cy = TOP + (y - y_min) * SIDE // span
        title = f'{field(row, "what", "Description unavailable")} · x {x}, y {y}, raw z {z}'
        pins.append(
            f'<a class="pin" id="pin-{number}" href="#event-{number}" '
            f'data-x="{x}" data-y="{y}" data-z="{z}" aria-label="{title}">'
            f'<title>{title}</title><circle cx="{cx}" cy="{cy}" r="4"/></a>'
        )
    return (
        f'<figure class="plate" id="level-{z}"><figcaption><h3 id="label-{z}">Raw z {z}</h3></figcaption>'
        f'<svg class="plot" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 460 438" '
        f'data-z="{z}" aria-labelledby="label-{z}">{grid}{"".join(pins)}</svg></figure>'
    )


def render(source_name, data):
    rows, skipped, duplicates = read_saga(data)
    levels = defaultdict(list)
    locations, timeline = [], []
    for number, row in enumerate(rows, 1):
        xyz = position(row)
        timeline.append(event_html(number, row, xyz))
        if xyz is not None:
            x, y, z = xyz
            levels[z].append((number, row, x, y))
            locations.append((x, y))

    plates = "<p>No events with recorded coordinates.</p>"
    if locations:
        xs, ys = zip(*locations)
        x_min, y_min = min(xs), min(ys)
        span = max(1, max(xs) - x_min, max(ys) - y_min)
        grid = axis_grid(x_min, y_min, span)
        levels_in_order = sorted(levels)
        links = "".join(f'<a href="#level-{z}">Raw z {z}</a>' for z in levels_in_order)
        plates = f'<nav class="levels" aria-label="Raw z levels">{links}</nav>' + "\n".join(
            plot_html(z, levels[z], x_min, y_min, span, grid) for z in levels_in_order
        )
    events = f'<ol class="events">{"\n".join(timeline)}</ol>' if timeline else "<p>No readable events.</p>"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'">
<title>Fortress Event Atlas</title>
<style>{STYLE}</style>
</head>
<body>
<header>
<h1>Fortress Event Atlas</h1>
<p class="source">Source <code>{esc(source_name)}</code> · SHA-256 <code>{sha256(data).hexdigest()}</code></p>
<p>{len(rows)} events · {len(locations)} with recorded coordinates · {len(rows) - len(locations)} with unknown locations</p>
<p><span>Malformed rows skipped: {skipped}</span> · <span>Duplicate rows replaced: {duplicates}</span></p>
<p><a href="#timeline">Timeline</a> · <a href="#locations">Locations</a></p>
</header>
<main class="layout">
<section aria-labelledby="timeline"><h2 id="timeline">Event timeline</h2>
{events}
</section>
<section aria-labelledby="locations"><h2 id="locations">Locations by raw z</h2>
<p class="plot-caption">Recorded event locations · map survey unavailable</p>
{plates}
</section>
</main>
</body>
</html>
"""


def write_atlas(source, destination):
    if source.resolve() == destination.resolve() or (destination.exists() and source.samefile(destination)):
        raise ValueError("Input and output must be different files.")
    page = render(source.name, source.read_bytes()).encode("utf-8")
    staging = tempfile.NamedTemporaryFile(dir=destination.parent, delete=False)
    staged = Path(staging.name)
    try:
        with staging:
            staging.write(page)
        staged.replace(destination)
    finally:
        staged.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="saga JSONL file or fort log folder")
    parser.add_argument("output", type=Path, help="destination HTML file")
    args = parser.parse_args()
    try:
        source = args.source
        if source.is_dir():
            source = source / "saga.jsonl"
            if not source.is_file():
                raise FileNotFoundError(f"Missing saga file: {source}")
        write_atlas(source, args.output)
    except (OSError, ValueError) as error:
        parser.exit(1, f"event_atlas: {error}\n")


if __name__ == "__main__":
    main()
