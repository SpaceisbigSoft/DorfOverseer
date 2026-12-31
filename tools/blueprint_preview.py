"""Read one saved landmark blueprint and prepare a standalone preview."""

import argparse
from dataclasses import dataclass
from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
from unicodedata import category


CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE / "brain"))
_write_cache = sys.dont_write_bytecode
try:
    sys.dont_write_bytecode = True
    import blueprint
    import blueprint_halls  # noqa: F401 (the checker imports this on its tall-hall path)
finally:
    sys.dont_write_bytecode = _write_cache
    sys.path.pop(0)


Point = tuple[int, int, int]


class InputError(ValueError):
    pass


class FormatRefusal(InputError):
    def __init__(self, reasons):
        self.reasons = reasons


def unique_object(items):
    out = {}
    for key, value in items:
        if key in out:
            raise InputError("Duplicate JSON key")
        out[key] = value
    return out


def reject_constant(_value):
    raise InputError("Non-finite JSON value")


def read_saved(path):
    try:
        raw = path.read_bytes()
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_object, parse_constant=reject_constant)
        # The checker measures UTF-8 bytes. JSON can escape a lone surrogate.
        json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except UnicodeError as err:
        raise InputError("Invalid UTF-8 or Unicode escape") from err
    except json.JSONDecodeError as err:
        raise InputError(f"Invalid JSON at line {err.lineno}, column {err.colno}") from err
    except InputError:
        raise
    except (ValueError, RecursionError) as err:
        raise InputError("Unsupported JSON value or nesting") from err
    except OSError as err:
        raise InputError(f"Cannot read {path.name}") from err
    return data, sha256(raw).hexdigest()


@dataclass(frozen=True)
class Tile:
    level: int
    x: int
    y: int
    relative: Point
    glyph: str


@dataclass(frozen=True)
class Drawing:
    name: str
    ground: str
    grids: list[list[str]]
    tiles: list[Tile]
    estimate: dict[str, int]
    legend: dict[str, str]


def drawing(bp):
    ok, reasons = blueprint.check_format(bp)
    if not ok:
        raise FormatRefusal(reasons)
    grids = [level["grid"] for level in bp["levels"]]
    join_x = grids[0][0].index("@")
    sign = 1 if bp["ground"] == "surface" else -1
    # Unrotated L.footprint from ai-blueprints-translate.lua. '#' is retained rock.
    tiles = [
        Tile(level, x, y, (x - join_x, y, sign * (level - 1)), glyph)
        for level, grid in enumerate(grids, 1)
        for y, row in enumerate(grid)
        for x, glyph in enumerate(row)
        if glyph != "_"
    ]
    return Drawing(bp.get("name") or "Saved blueprint", bp["ground"], grids, tiles, blueprint.cost(bp), bp.get("legend") or {})


@dataclass(frozen=True)
class SiteCheck:
    join: Point
    fort: str
    save_epoch: str
    source: str
    observed_at: str
    covered: set[Point] | None
    overlap: set[Point] | None


def point(value, label):
    if not isinstance(value, list) or len(value) != 3 or not all(type(v) is int and -(2**31) <= v < 2**31 for v in value):
        raise InputError(f"{label} must be an [x, y, z] tile with signed 32-bit integer coordinates")
    return tuple(value)


def absolute(relative, join):
    dx, dy, dz = relative
    x, y, z = join
    return x + dx, y + dy, z + dz


def intersection(data, key, footprint):
    if key not in data:
        return None
    entries = data[key]
    if not isinstance(entries, list):
        raise InputError(f"{key} must be an array of tiles or rectangles")
    hits = set()
    rectangles = []
    for entry in entries:
        if isinstance(entry, dict):
            if set(entry) != {"x", "y", "z", "w", "h"}:
                raise InputError(f"{key} rectangles need x, y, z, w and h")
            x, y, z = point([entry["x"], entry["y"], entry["z"]], key)
            w, h = entry["w"], entry["h"]
            if type(w) is not int or type(h) is not int or min(w, h) < 1:
                raise InputError(f"{key} rectangle w and h must be positive integers")
            rectangles.append((x, y, z, x + w, y + h))
        else:
            hits.add(point(entry, key))
    # Intersect against the bounded drawing; large saved rectangles need no materialized expansion.
    hits.intersection_update(footprint)
    for x, y, z, end_x, end_y in rectangles:
        hits.update(p for p in footprint if p[2] == z and x <= p[0] < end_x and y <= p[1] < end_y)
    return hits


def site_check(data, digest, plan):
    if not isinstance(data, dict) or type(data.get("v")) is not int or data["v"] != 1:
        raise InputError("Saved site must be a v1 object")
    if data.get("blueprint_sha256") != digest:
        raise InputError("Saved site refers to a different blueprint revision")
    for field in ("fort", "save_epoch", "source", "observed_at"):
        if not isinstance(data.get(field), str) or not safe(data[field]).strip():
            raise InputError(f"Saved site requires {field} text")
    join = point(data.get("join"), "join")
    footprint = {absolute(tile.relative, join) for tile in plan.tiles}
    return SiteCheck(join, data["fort"], data["save_epoch"], data["source"], data["observed_at"],
                     intersection(data, "covered", footprint), intersection(data, "egress", footprint))


def safe(text):
    return escape("".join(ch for ch in text if category(ch) not in {"Cc", "Cf"} or ch in "\t\n"))


def coord(point):
    return f"({point[0]}, {point[1]}, {point[2]})"


def site_summary(site, count):
    if site is None:
        return "<p>Coverage unknown. Declared egress unknown.</p>"
    if site.covered is None:
        coverage = "Coverage unknown"
    else:
        coverage = f"{len(site.covered)} of {count} footprint tiles covered · {count - len(site.covered)} unsurveyed"
    if site.overlap is None:
        egress = "Declared egress unknown"
    elif site.overlap:
        locations = ", ".join(coord(p) for p in sorted(site.overlap))
        egress = f"<strong>Refused: footprint overlaps declared egress</strong> at {locations}"
    else:
        egress = "No overlap with declared egress"
    return (
        f"<p>{coverage}. {egress}.</p>"
        f"<p>Saved site for {safe(site.fort)} · Save epoch {safe(site.save_epoch)} · "
        f"{safe(site.source)} · Observed {safe(site.observed_at)} · Raw map join {coord(site.join)}</p>"
    )


def tile_status(tile, site):
    relative = coord(tile.relative)
    if site is None:
        return relative, "—", "Coverage unknown", False
    raw = absolute(tile.relative, site.join)
    if site.covered is None:
        coverage = "Coverage unknown"
    else:
        coverage = "Covered" if raw in site.covered else "Unsurveyed"
    return relative, coord(raw), coverage, site.overlap is not None and raw in site.overlap


def render_level(level, grid, tiles, site):
    positions = {(tile.x, tile.y): tile for tile in tiles if tile.level == level}
    width = len(grid[0])
    cells = ["<table class='map'><caption>Drawing columns and rows</caption><thead><tr><td></td>"]
    cells.extend(f"<th scope='col'>{x}</th>" for x in range(width))
    cells.append("</tr></thead><tbody>")
    details = []
    for y, row in enumerate(grid):
        cells.append(f"<tr><th scope='row'>{y}</th>")
        for x, glyph in enumerate(row):
            tile = positions.get((x, y))
            if tile is None:
                cells.append("<td class='outside' title='Outside footprint'>_</td>")
                continue
            relative, raw, coverage, overlap = tile_status(tile, site)
            marker = "!" if overlap else ("?" if coverage != "Covered" else "")
            egress = " · Declared egress overlap" if overlap else ""
            title = f"Join offset {relative} · Map {raw} · {coverage}{egress}"
            cells.append(f"<td title='{title}'>{escape(glyph)}<sup>{marker}</sup></td>")
            details.append(
                f"<tr><td>{x}, {y}</td><td>{escape(glyph)}</td><td>{relative}</td>"
                f"<td>{raw}</td><td>{coverage}{egress}</td></tr>"
            )
        cells.append("</tr>")
    cells.append("</tbody></table>")
    return (
        f"<h3>Level {level}</h3><div class='scroll'>{''.join(cells)}</div>"
        f"<details><summary>Tile coordinates ({len(details)})</summary><div class='scroll'><table>"
        "<thead><tr><th>Column, row</th><th>Glyph</th><th>Join offset (dx, dy, dz)</th>"
        "<th>Raw map (x, y, z)</th><th>Saved observations</th></tr></thead>"
        f"<tbody>{''.join(details)}</tbody></table></div></details>"
    )


def render_plan(plan, site=None):
    estimate = "".join(f"<dt>{name}</dt><dd>{n}</dd>" for name, n in plan.estimate.items())
    ground_symbols = (
        {"#": "Retained rock", ".": "Dug floor", ",": "Engraved floor", "<": "Up stair", ">": "Down stair",
         "X": "Up/down stair", "^": "Ramp", "*": "Opening below"}
        if plan.ground == "rock"
        else {".": "Walkable surface", "W": "Wall", "F": "Built floor", "R": "Ramp", "U": "Up stair",
              "D": "Down stair", "I": "Up/down stair"}
    )
    symbols = {"O": "Fortification", "+": "Door", **ground_symbols, **plan.legend}
    used = {tile.glyph for tile in plan.tiles}
    legend = "".join(f"<dt>{escape(glyph)}</dt><dd>{safe(symbols[glyph])}</dd>" for glyph in sorted(used & symbols.keys()))
    levels = "".join(render_level(level, grid, plan.tiles, site) for level, grid in enumerate(plan.grids, 1))
    w, h, n = len(plan.grids[0][0]), len(plan.grids[0]), len(plan.grids)
    return (
        f"<h2>{safe(plan.name)}</h2><p><strong>Format valid · Site unchecked</strong></p>"
        f"<p>Drawing assumes {plan.ground} · Site ground unknown</p>"
        f"<p>{w} × {h} · {n} {'level' if n == 1 else 'levels'} · {len(plan.tiles)} footprint tiles</p>"
        f"{site_summary(site, len(plan.tiles))}"
        "<h2>Drawing work estimate</h2><p>Jobs combines the drawing's excavation, openings, construction and items into a score.</p>"
        f"<dl>{estimate}</dl><h2>Footprint</h2><p><code>@</code> Join · <code>_</code> Outside footprint · "
        "<code>?</code> Unsurveyed or coverage unknown · <code>!</code> Declared egress overlap</p>"
        f"{f'<dl>{legend}</dl>' if legend else ''}{levels}"
    )


def make_page(blueprint_path, site_path=None):
    source = f"<p>Saved plan <code>{safe(blueprint_path.name)}</code></p>"
    try:
        data, digest = read_saved(blueprint_path)
        source += f"<p class='digest'>Blueprint SHA-256 <code>{digest}</code></p>"
        plan = drawing(data)
    except FormatRefusal as err:
        findings = "".join(f"<li><strong>{r['code']}</strong> {safe(r['words'])}</li>" for r in err.reasons)
        return document(source + f"<h2>Format refused</h2><ul>{findings}</ul>" + annotations(data)), False
    except InputError as err:
        return document(source + f"<h2>Blueprint unavailable</h2><p>{safe(str(err))}</p>"), False

    site = None
    unavailable = False
    if site_path is not None:
        source += f"<p>Saved site <code>{safe(site_path.name)}</code></p>"
        try:
            saved_site, site_digest = read_saved(site_path)
            source += f"<p class='digest'>Site SHA-256 <code>{site_digest}</code></p>"
            site = site_check(saved_site, digest, plan)
        except InputError as err:
            source += f"<p><strong>Saved site unavailable</strong> · {safe(str(err))}</p>"
            unavailable = True
    refused = site is not None and bool(site.overlap)
    return document(source + render_plan(plan, site) + annotations(data)), not (unavailable or refused)


def annotations(data):
    if not isinstance(data, dict):
        return ""
    notes = "".join(
        f"<p class='note'>{safe(data[key])}</p>" for key in ("annotation", "intent") if isinstance(data.get(key), str)
    )
    if not notes:
        return ""
    return f"<h2>Saved intent</h2><p>Intent unavailable in this preview</p>{notes}"


def document(body):
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; form-action 'none'; base-uri 'none'">
<title>Saved blueprint preview</title>
<style>
:root {{ color-scheme: light; background: #f5f3eb; color: #222b27; font: 1rem/1.5 system-ui, sans-serif; }}
main {{ max-width: 72rem; margin: 2rem auto; padding: 0 1rem 2rem; }}
h1 {{ font: bold 2.2rem/1.15 Georgia, serif; margin: 0 0 1.4rem; }}
h2 {{ margin-top: 1.5rem; border-bottom: 1px solid #a7ada3; }}
p {{ margin: .4rem 0; }} .digest, .note {{ overflow-wrap: anywhere; }} .note {{ white-space: pre-wrap; }}
table {{ border-collapse: collapse; background: #fffdf7; }}
td, th {{ border: 1px solid #9ea49a; padding: .25rem .45rem; }}
.scroll {{ overflow-x: auto; margin-bottom: .6rem; }}
.map {{ font-family: monospace; text-align: center; }}
.map caption {{ text-align: left; }} .map td {{ min-width: 1.4rem; }} .map .outside {{ background: #e4e6de; }}
.map sup {{ color: #823519; }} summary {{ cursor: pointer; width: fit-content; }}
dl {{ display: flex; gap: .2rem .6rem; flex-wrap: wrap; }} dt {{ font-weight: bold; }} dd {{ margin: 0 .6rem 0 0; }}
</style></head><body><main><h1>Saved blueprint preview</h1>{body}</main></body></html>
"""


def write_page(path, page):
    temp_path = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=".blueprint-", suffix=".tmp", delete=False) as output:
            temp_path = Path(output.name)
            output.write(page.encode("utf-8"))
        # Both publication operations fail if a destination already exists.
        if os.name == "nt":
            temp_path.rename(path)
        else:
            os.link(temp_path, path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blueprint", type=Path, help="saved landmark blueprint JSON")
    parser.add_argument("output", type=Path, help="new standalone HTML file")
    parser.add_argument("--site", type=Path, help="optional saved site evidence JSON")
    args = parser.parse_args(argv)
    page, ok = make_page(args.blueprint, args.site)
    try:
        write_page(args.output, page)
    except OSError as err:
        print(f"Cannot write preview: {err}", file=sys.stderr)
        return 2
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
