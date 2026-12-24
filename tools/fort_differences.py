"""(0.109 v3-sixforts) How do six forts differ? From their season reports and journals, reads only.

    python tools/fort_differences.py [--at 252-spring | --now] [--fort A=<DF-AI folder> ...] [--out <folder>]

Writes differences.md (halls, their order, layout, industries, army, wealth, moods, side by side) and
differences.png (one page: each fort from above and from the side). Default: the DF-AI folders beside this
one, at the newest season all of them have; --out defaults to logs/differences.

The figure under each part is the mean distance of two forts, 0 (the same) to 1 (nothing in common). Forts
with one preset and one seed differ too, by luck: the six twins of 5 Dec 2026 are TWINS, the line to beat.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))

import scorecard as SC  # noqa: E402
from digest import _d, _l  # noqa: E402

PARTS = ("halls", "order", "layout", "industries", "army", "wealth", "moods")
# what the six identical War-holds of 5 Dec 2026 score (0.105.150, winter 254): their luck alone
TWINS = {"halls": 0.08, "order": 0.46, "layout": 0.07, "industries": 0.32, "army": 0.25, "wealth": 0.27, "moods": 0.49}
SMALL = ("well", "way_in", "landmark")        # no hall of the ladder
HOMES, HALLS = ("bedrooms", "suites", "tombs", "hospital"), ("dining", "tavern", "temple", "library", "garden",
                                                             "memorial", "great hall", "guildhall")
GROUPS = (("homes", (37, 125, 224)), ("halls", (244, 114, 48)), ("work, stores and arms", (0, 184, 148)))


def group(kind) -> int:
    return 0 if kind in HOMES else 1 if kind in HALLS else 2


# --- what is read ------------------------------------------------------------------------------

def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def charter_of(fort, date: dict | None = None) -> dict | None:
    """The newest charter told in the ruler's log or the journal, up to the report's own `date`."""
    def then(r) -> bool:
        return not date or not _d(r.get("date")) or not SC.before({"date": date}, r["date"])
    rows = []
    try:
        text = (fort.fort_dir / "ruler-log.jsonl").read_text(encoding="utf-8", errors="replace")
    except OSError:
        text = ""
    for x in text.splitlines():
        try:
            r = json.loads(x) if '"founded"' in x else None
        except ValueError:                       # (one line cut short: the others stand)
            continue
        if isinstance(r, dict) and then(r) and not (fort.run and str(r.get("time") or "") < fort.run):
            rows.append(r)
    rows = rows or [e for e in fort.journal() if e.get("kind") == "ruler" and e.get("what") == "founded" and then(e)]
    return next((r["charter"] for r in reversed(rows) if isinstance(r.get("charter"), dict)), None)


def seed_of(fort) -> str | None:
    """The culture's own, out of the kinds brain/memstore.py keeps as text of their own."""
    try:
        kinds = _d(_d(json.loads((fort.fort_dir / "memory.json").read_text(encoding="utf-8", errors="replace"))).get("kinds"))
        for v in kinds.values():
            v = _d(json.loads(v) if isinstance(v, str) else v)
            seed = _d(_d(v.get("data")).get("culture")).get("seed")
            if seed:
                return str(seed)
    except (OSError, ValueError):
        pass
    return None


def boxes(fort, until: tuple) -> list[dict]:
    """Every level seen in a report up to `until` (a report lists the newest only): kind, bounds, z, year."""
    got = {}
    for k in sorted(x for x in fort.states if x <= until):
        for r in _l(_d(fort.state_at(k)).get("registry")):
            b = _d(_d(r).get("bounds"))
            if r.get("phase") == "cancelled":
                got.pop(r.get("id"), None)
            elif all(isinstance(b.get(c), int) for c in ("x1", "x2", "y1", "y2")):
                got[r.get("id")] = {"kind": r.get("kind"), **b, "z": r.get("z", b.get("z")), "style": _d(r.get("style"))}
    return list(got.values())


def stair_of(s: dict) -> tuple | None:
    site = _d(_d(s.get("founding")).get("site"))
    first = [_d(f.get("stair")) for f in _l(_d(s.get("floors")).get("list")) if isinstance(f, dict)]
    for p in (site, *first):
        if isinstance(p.get("x"), int) and isinstance(p.get("y"), int):
            return p["x"], p["y"]
    return None


def common(values) -> str | None:
    c = Counter(v for v in values if isinstance(v, str))
    return min(c, key=lambda k: (-c[k], k)) if c else None


def read(fort, key: tuple) -> dict:
    s = fort.state_at(key) or {}
    j = SC.journal_counts(fort.journal(), _d(s.get("date")), fort.timeline())
    m = SC.measures(s, j)
    lv = [x for x in j["levels"] if x["kind"] and x["kind"] not in SMALL]
    bx, stair, charter = boxes(fort, key), stair_of(s), charter_of(fort, _d(s.get("date")))
    big = [b for b in bx if b["kind"] not in SMALL]
    first = list(dict.fromkeys(x["kind"] for x in lv))
    orders = Counter()
    for e in fort.journal():
        a, r = _d(e.get("action")), _d(e.get("result"))
        if e.get("kind") == "decision" and a.get("type") == "work_order" and r.get("ok") and not r.get("dry_run") \
                and SC.before(e, _d(s.get("date"))):
            orders[str(a.get("recipe") or a.get("job"))] += _num(r.get("amount")) or _num(a.get("amount")) or 1
    b, dw, stocks = _d(s.get("buildings")), _d(s.get("dwarves")), _d(s.get("stocks"))
    known = isinstance(_d(s.get("military")).get("squads"), list)       # (a list not read is not an army of none)
    squads = [_d(q) for q in _l(_d(s.get("military")).get("squads"))]
    powers = [_num(_d(q.get("power")).get("power")) for q in squads]
    stress = _d(dw.get("stress"))
    gear = _d(_d(s.get("military")).get("gear"))
    wood = Counter()
    for q in squads:
        for k, n in _d(_d(q.get("power")).get("weapons")).items():
            wood[k] += _num(n) or 0
    side = Counter()
    for x in big:
        if stair:
            dx, dy = (x["x1"] + x["x2"]) / 2 - stair[0], (x["y1"] + x["y2"]) / 2 - stair[1]
            side[("east" if dx > 0 else "west") if abs(dx) >= abs(dy) else ("south" if dy > 0 else "north")] += 1
    zs = [x["z"] for x in big if isinstance(x["z"], int)]
    shares = lambda c: {k: v for k, v in sorted(c.items(), key=lambda kv: (-kv[1], str(kv[0]))) if v}  # noqa: E731
    return {"label": fort.label, "preset": fort.preset, "seed": seed_of(fort), "charter": charter, "boxes": bx, "stair": stair,
            "pop": dw.get("total"), "size": _l(_d(s.get("map")).get("size")),
            "halls": {"levels begun, by kind": shares(Counter(x["kind"] for x in lv)), "levels begun": len(lv),
                      "statues": m.get("statues"), "zones: temples and taverns":
                          shares(Counter(_d(_d(s.get("locations")).get("count"))))},
            "order": {"first of each kind": first[:10], "the first ten levels": [x["kind"] for x in lv[:10]]},
            "layout": {"first stair (x, y)": str(stair) if stair else None,
                       "shape of the halls": common(x["style"].get("hall") for x in big),
                       "motif": common(x["style"].get("motif") for x in big),
                       "turned": shares(Counter(str(x["style"]["orient"]) for x in big if "orient" in x["style"])),
                       "levels by side of the stair": shares(side), "z levels used": len(set(zs)) or None,
                       "top to bottom": max(zs) - min(zs) + 1 if zs else None, "tiles a level": m.get("level_tiles")},
            "industries": {"workshops": shares(Counter({k: v for k, v in {**_d(b.get("workshops")), **_d(b.get("furnaces"))}.items()
                                                       if _num(v)})),
                           "made to order (pieces)": shares(Counter(dict(orders.most_common(12)))),
                           "farm plots": m.get("plots"), "tame animals": m.get("animals"), "ore dug": m.get("ore_runs")},
            "army": {"in squads, % of adults": m.get("soldier_pct"), "squads": len(squads) if known else None, "traps": m.get("traps"),
                     "fighting power": round(sum(powers)) if known and None not in powers else None,
                     "armoured": gear.get("armored"), "weapons of": shares(wood) if known else None, "gate works": m.get("gate_works")},
            "wealth": {"wealth": s.get("wealth"), "wealth a dwarf": m.get("wealth_pd"), "sold to caravans": m.get("trade_value"),
                       "metal bars": stocks.get("metal_bars"), "cut gems": stocks.get("cut_gems"),
                       "meals": stocks.get("prepared_meals"), "drink": stocks.get("drink")},
            "moods": {"unhappy, %": m.get("unhappy_pct"),
                      "spirits": shares(Counter({k: v for k, v in stress.items() if _num(v)})),
                      "artifacts made in moods": j["reports"].get("artifact_made", 0),
                      "deaths": sum(j["deaths"].values()), "died of": shares(j["deaths"]),
                      "legendary crafters, %": m.get("legendary_pct"), "visitors": m.get("visitors")}}


# --- how far apart -------------------------------------------------------------------------------

def gap(a, b) -> float | None:
    """0 the same, 1 nothing in common; None: one of them isn't known."""
    if a is None or b is None:
        return None
    if isinstance(a, dict) and isinstance(b, dict):       # shares of the whole: a bigger fort is not another one
        ta, tb = sum(a.values()), sum(b.values())
        if not ta or not tb:
            return 0.0 if ta == tb else 1.0
        return sum(abs(a.get(k, 0) / ta - b.get(k, 0) / tb) for k in {*a, *b}) / 2
    if isinstance(a, list) and isinstance(b, list):
        n = max(len(a), len(b))
        return sum(x != y for x, y in zip(a, b)) / n + abs(len(a) - len(b)) / n if n else 0.0
    if _num(a) is not None and _num(b) is not None:
        return abs(a - b) / max(abs(a), abs(b)) if a != b else 0.0
    return float(a != b)


def distances(forts: list[dict]) -> dict:
    """{part: (mean gap or None, {row: mean gap or None})}"""
    out = {}
    for part in PARTS:
        rows = {}
        for row in forts[0][part]:
            g = [x for a, b in combinations(forts, 2) if (x := gap(a[part][row], b[part][row])) is not None]
            rows[row] = sum(g) / len(g) if g else None
        known = [v for v in rows.values() if v is not None]
        out[part] = (sum(known) / len(known) if known else None, rows)
    return out


def alike(forts: list[dict]) -> list[str]:
    """What makes them alike from the start, in words."""
    out = []
    for what, vals in (("preset", [f["preset"] for f in forts]), ("seed", [f["seed"] for f in forts]),
                       ("first stair", [f["stair"] for f in forts]),
                       ("charter", [json.dumps(f["charter"], sort_keys=True) if f["charter"] else None for f in forts])):
        same = Counter(str(v) for v in vals if v is not None)
        for v, n in same.items():
            if n > 1:
                who = " ".join(f["label"] for f, x in zip(forts, vals) if x is not None and str(x) == v)
                out.append(f"{who}: the same {what}" + (f" ({v})" if what != "charter" else ""))
        unknown = [f["label"] for f, v in zip(forts, vals) if v is None]
        if not same:
            out.append(f"no fort's {what} is known")
        elif unknown:
            out.append(f"{' '.join(unknown)}: {what} not known")
    return out


# --- the page --------------------------------------------------------------------------------------

def cell(v) -> str:
    if v is None or v == {} or v == []:
        return "-"
    if isinstance(v, dict):
        rest = f", +{len(v) - 5}" if len(v) > 5 else ""
        return ", ".join(f"{k} {n:g}" for k, n in list(v.items())[:5]) + rest
    if isinstance(v, list):
        return " > ".join(map(str, v))
    return f"{v:,.10g}" if _num(v) is not None else str(v).replace("|", "/")


def page(forts: list[dict], how: str) -> str:
    d, out = distances(forts), [f"# How {len(forts)} forts differ ({how})", ""]
    head = "| | " + " | ".join(f["label"] for f in forts) + " | apart |"
    line = "|---" * (len(forts) + 2) + "|"
    out += ["Apart: 0 the same, 1 nothing in common (mean of all pairs). Twins: the six identical forts of 5 Dec 2026.", "",
            "| part | apart | twins | |", "|---|---|---|---|"]
    for part in PARTS:
        v, t = d[part][0], TWINS.get(part)
        word = "" if v is None or t is None else "more than luck" if v >= t + 0.1 else "no more than luck"
        out.append(f"| {part} | {'-' if v is None else f'{v:.2f}'} | {'-' if t is None else f'{t:.2f}'} | {word} |")
    said = alike(forts)
    out += ["", "**Alike from the start:** " + ("; ".join(said) if said else "nothing: preset, seed, charter and stair all differ") + "."]
    out += ["", "## who they are", "", head.replace("apart", ""), line,
            "| preset | " + " | ".join(cell(f["preset"]) for f in forts) + " | |",
            "| charter | " + " | ".join(cell(_d(f["charter"]).get("obsession")) for f in forts) + " | |",
            "| taboo | " + " | ".join(cell(_d(f["charter"]).get("taboo")) for f in forts) + " | |",
            "| seed | " + " | ".join(cell(f["seed"]) for f in forts) + " | |",
            "| dwarves | " + " | ".join(cell(f["pop"]) for f in forts) + " | |"]
    for part in PARTS:
        out += ["", f"## {part}", "", head, line]
        for row, v in d[part][1].items():
            out.append(f"| {row} | " + " | ".join(cell(f[part][row]) for f in forts) + f" | {'-' if v is None else f'{v:.2f}'} |")
    return "\n".join(out) + "\n"


# --- the picture ----------------------------------------------------------------------------------

INK, GREY, RULE, PAPER = (25, 25, 25), (102, 102, 102), (225, 225, 225), (255, 255, 255)


def _font(size: int, bold: bool = False):
    from PIL import ImageFont
    for name in (("arialbd.ttf", "DejaVuSans-Bold.ttf") if bold else ("arial.ttf", "DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def _fit(dr, text: str, font, width: int) -> str:
    while text and dr.textlength(text, font=font) > width:
        text = text[:-2].rstrip() + "…" if not text.endswith("…") else text[:-2].rstrip() + "…"
    return text


def sheet(forts: list[dict], how: str, path: Path) -> None:
    """One page: each fort's levels from above and from the side, all at one scale around the first stair."""
    from PIL import Image, ImageDraw
    cols = min(3, len(forts))
    rows_n = -(-len(forts) // cols)
    W, H, top, pad = 520, 640, 120, 20
    img = Image.new("RGB", (cols * W, top + rows_n * H + 10), PAPER)
    dr = ImageDraw.Draw(img, "RGBA")
    big, bold, small = _font(26, True), _font(18, True), _font(14)
    dr.text((pad, 14), f"How {len(forts)} forts differ ({how})", INK, big)
    x = pad
    for name, colour in GROUPS:
        dr.rectangle((x, 60, x + 16, 76), (*colour, 110), colour, 2)
        dr.text((x + 24, 59), name, INK, small)
        x += 24 + int(dr.textlength(name, font=small)) + 28
    dr.ellipse((x, 60, x + 15, 75), PAPER, INK, 3)
    dr.text((x + 24, 59), "first stair", INK, small)
    dr.text((pad, 86), "Upper: from above, north up. Lower: from the side, west to east. One scale for all, around each "
                       "fort's own stair; under the name: where that stair is on the map.", GREY, small)
    shown = [[b for b in f["boxes"] if b["kind"] not in SMALL] for f in forts]
    mids = []
    for f, bs in zip(forts, shown):
        mids.append(f["stair"] or ((min(b["x1"] for b in bs), min(b["y1"] for b in bs)) if bs else (0, 0)))
    reach = max([12, *(max(abs(b[k] - m[i // 2]) for i, k in enumerate(("x1", "x2", "y1", "y2")))
                       for bs, m in zip(shown, mids) for b in bs)])
    plan_h, side_h, wide = 330, 130, W - 2 * pad
    px = min(wide, plan_h) / (2 * reach + 2)
    zs = [[b["z"] for b in bs if isinstance(b["z"], int)] for bs in shown]
    deep = max([4, *(max(z) - min(z) + 1 for z in zs if z)])
    pz = side_h / deep
    for i, (f, bs, (mx, my), z) in enumerate(zip(forts, shown, mids, zs)):
        X, Y = (i % cols) * W + pad, top + (i // cols) * H
        c = _d(f["charter"])
        dr.text((X, Y), _fit(dr, f"{f['label']}  {f['preset']}" + (f": {c['obsession']}" if c.get("obsession") else ""),
                             bold, wide), INK, bold)
        lay = f["layout"]
        facts = f"stair {f['stair'] or 'not known'}; halls {lay['shape of the halls'] or '-'}, motif {lay['motif'] or '-'}"
        dr.text((X, Y + 25), _fit(dr, facts, small, wide), GREY, small)
        cx, cy, y0 = X + wide / 2, Y + 50 + plan_h / 2, Y + 50 + plan_h + 14
        dr.rectangle((X, Y + 50, X + wide, Y + 50 + plan_h), None, RULE)
        dr.rectangle((X, y0, X + wide, y0 + side_h), None, RULE)
        for b in sorted(bs, key=lambda b: -(b["x2"] - b["x1"]) * (b["y2"] - b["y1"])):
            colour = GROUPS[group(b["kind"])][1]
            x1, x2 = cx + (b["x1"] - mx - .5) * px, cx + (b["x2"] - mx + .5) * px
            dr.rectangle((x1, cy + (b["y1"] - my - .5) * px, x2, cy + (b["y2"] - my + .5) * px), (*colour, 60), colour, 1)
            if isinstance(b["z"], int):
                a = y0 + (max(z) - b["z"]) * pz
                dr.rectangle((x1, a + 1, x2, a + max(3, pz - 2)), (*colour, 90), colour, 1)
        if f["stair"]:
            dr.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), PAPER, INK, 3)
        kinds = f["order"]["first of each kind"]
        army, w = f["army"], f["wealth"]["wealth"]
        for n, text in enumerate((
                "first: " + (", ".join(kinds[:6]) or "-"),
                "shops: " + (cell(dict(list(f["industries"]["workshops"].items())[:4])) or "-"),
                f"{cell(f['pop'])} dwarves, {cell(army['in squads, % of adults'])}% soldiers, wealth {cell(w)}, "
                f"{f['moods']['deaths']} deaths")):
            dr.text((X, y0 + side_h + 10 + n * 20), _fit(dr, text, small, wide), INK, small)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def report(forts, at: str | None = None, now: bool = False) -> tuple[list[dict], str]:
    forts = [f for f in forts if f.states]
    if len(forts) < 2:
        raise SystemExit("Needs at least two forts with season reports.")
    keys, how = SC.pick_keys(forts, at, now)
    forts = [f for f in forts if keys[f.label] in f.states]
    if len(forts) < 2:
        raise SystemExit(f"Fewer than two forts have a report {how}.")
    return [read(f, keys[f.label]) for f in forts], how


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fort", action="append", default=[], help="LABEL=DF-AI folder (repeatable)")
    ap.add_argument("--at", help="YEAR-SEASON")
    ap.add_argument("--now", action="store_true", help="each fort's newest season")
    main_fort = SC.docs_folder(ROOT) / "DF-AI"
    ap.add_argument("--out", type=Path, default=(main_fort if main_fort.is_dir() else ROOT) / "logs" / "differences")
    a = ap.parse_args(argv)
    given = [SC.Fort(*x.split("=", 1)) for x in a.fort] or SC.default_forts(main_fort)
    forts, how = report(given, a.at, a.now)
    a.out.mkdir(parents=True, exist_ok=True)
    text = page(forts, how)
    (a.out / "differences.md").write_text(text, encoding="utf-8")
    print(text)
    try:
        sheet(forts, how, a.out / "differences.png")
        print("Written:", a.out / "differences.md", "and differences.png")
    except ImportError:
        print("Written:", a.out / "differences.md", "(no picture: pip install pillow)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
