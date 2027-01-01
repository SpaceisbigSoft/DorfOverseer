"""Pictures of the building spec (brain/building_spec.py): each type of fort and some mixtures, grown by the builder's own code.

    python tools/draw_specs.py <out.png> [seed, 11]        a row a fort, a column a level
    python tools/draw_specs.py --alike [seeds, 4]          how alike two forts of one type are, and two of different types
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

import building_spec as BS  # noqa: E402
import design_rules  # noqa: E402
import draw_grandplans as DG  # noqa: E402
import planner_grandplan as PG  # noqa: E402

T, TYPES = DG.T, design_rules.PRESET_SLIDERS


def mix(a: str, b: str) -> dict:
    return {k: (TYPES[a].get(k, 0) + TYPES[b].get(k, 0)) * 0.65 for k in {*TYPES[a], *TYPES[b]}}


FORTS = {**TYPES, "War-hold + Monastery": mix("War-hold", "Monastery"), "Deep mine + Garden fort": mix("Deep mine", "Garden fort")}


def font(n):
    try:
        return ImageFont.truetype("DejaVuSans.ttf", n)
    except OSError:
        return ImageFont.load_default()


def plan_of(g, traits, seed):
    for ease in range(3):
        g.S.begin("open")
        r = T.py(g.S.compose(g.t({"seed": seed, "n": 90, "room": 3, "wide": {"works": 2 if ease < 2 else 1, "commons": 2 if ease < 1 else 1}, "lean": BS.lean(traits, PG.GENES, None, ease)})))
        if r.get("ok"):
            return T.py(g.W.persist["ai-overseer/grandplan"])
        print("   eased:", r.get("error"), flush=True)
    raise SystemExit("no plan")


def row(g, traits, seed):
    d = plan_of(g, traits, seed)
    got = T.grow(g, 4)
    plan, pics = d["plan"], []
    b = T.py(g.B.grand_boxes())
    box = (min(v["x1"] for v in b) - 1, min(v["y1"] for v in b) - 1, max(v["x2"] for v in b) + 1, max(v["y2"] for v in b) + 1)
    ps = [p for p in T.py(g.B.load_projects()["list"]) if p.get("grand")]
    for k, lv in enumerate(plan["levels"]):
        build, place = [], []
        for p in (p for p in ps if p["z"] == d["z"] - k):
            ax, ay = p["anchor"]["x"], p["anchor"]["y"]
            build += [(c["x"] + ax, c["y"] + ay, c["text"]) for c in T.rows(p["cells"].get("build"))]
            for c in T.rows(p["cells"].get("place")):
                w, h = map(int, re.search(r"\((\d+)x(\d+)\)", c["text"]).groups())
                place.append((c["x"] + ax, c["y"] + ay, w, h))
        pics.append((lv["family"], DG.level(g, d["z"] - k, box, build, place)))
    return plan, pics, got


def sheet(path, seed):
    g, big, small, rows = T.boot(), font(26), font(17), []
    for name, traits in FORTS.items():
        plan, pics, got = row(g, traits, seed)
        rows.append((name, BS.words(traits)[:6], pics))
        print(name, {k: plan["genes"][k] for k in PG.GENES}, got["in"], got["out"], flush=True)
    W, H = 300, 300
    wide = max(len(r[2]) for r in rows)
    im = Image.new("RGB", (380 + wide * (W + 10), 10 + len(rows) * (H + 40)), (24, 24, 28))
    dr = ImageDraw.Draw(im)
    for i, (name, say, pics) in enumerate(rows):
        y = 10 + i * (H + 40)
        dr.text((14, y + 24), name, fill=(250, 212, 70), font=big)
        for j, line in enumerate(say):
            part, _, by = line.partition(" (")
            dr.text((14, y + 66 + j * 38), part[:42], fill=(235, 235, 235), font=small)
            dr.text((14, y + 84 + j * 38), by.rstrip(")")[:44], fill=(150, 150, 160), font=font(13))
        for j, (fam, pic) in enumerate(pics):
            f = min(W / pic.width, H / pic.height)
            pic = pic.resize((int(pic.width * f), int(pic.height * f)), Image.LANCZOS)
            x = 380 + j * (W + 10)
            dr.text((x, y), {"homes": "homes", "works": "workshops and stores", "commons": "common halls"}[fam], fill=(200, 200, 200), font=small)
            im.paste(pic, (x + (W - pic.width) // 2, y + 26 + (H - pic.height) // 2))
    im.save(path)


def alike(seeds):
    g = T.boot()
    G = g.S.G
    for kind in ("old", "spec"):
        marks = {}
        for name, traits in TYPES.items():
            for s in range(seeds):
                d = plan_of(g, traits, 40 + s) if kind == "spec" else T.composed(g, "open", 40 + s, 90, PG.lean(traits))
                marks[name, s] = [(lv["family"], G.mark_of(G.level_tiles(lv))) for lv in g.t(d["plan"]).levels.values()]
        same, other, ks = [], [], list(marks)
        for i, a in enumerate(ks):
            for b in ks[:i]:
                v = [max(G.alike(x, y) for f2, y in marks[b] if f2 == f) for f, x in marks[a]]
                (same if a[0] == b[0] else other).append(sum(v) / len(v))
        print(kind, "one type:", round(sum(same) / len(same), 3), " different types:", round(sum(other) / len(other), 3), flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "--alike":
        alike(int(sys.argv[2]) if len(sys.argv) > 2 else 4)
    else:
        sheet(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 11)
