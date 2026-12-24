"""(0.109 u1) Pictures of forts the AI composes, as a growing fort digs them: a row a phase, a column a level.

    python tools/draw_grandplans.py <out folder> [seeds, 12] [first seed, 101]

The builder's own code over a drawn map (tests/test_109_grandplan.py): what is in the picture is what was dug,
furnished and cut open. Half the forts stand in whole rock, half beside a cavern and water.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]

from PIL import Image, ImageDraw  # noqa: E402

import planner_grandplan as PG  # noqa: E402
import test_109_grandplan as T  # noqa: E402

S = 6
INK = {"rock": (52, 53, 60), "wall": (96, 98, 110), "floor": (214, 205, 184), "void": (14, 14, 24), "stair": (250, 212, 70),
       "cavern": (70, 100, 74), "water": (52, 96, 190), "door": (150, 84, 36), "bed": (104, 146, 214), "table": (150, 108, 76),
       "statue": (120, 122, 150), "shop": (226, 144, 62), "store": (140, 180, 92), "other": (170, 90, 170)}
OF = {"d": "door", "b": "bed", "t": "table", "c": "table", "s": "statue", "f": "table", "h": "table"}
CHARTERS = [{"danger": d, "grammar": {"shape": s, "motif": m, "spacing": w}} for d, s, m, w in (
    ("duels", "pillared", "star", "wide"), ("hides", "round", "spiral", "close"), ("holds", "cruciform", "cross", "even"),
    ("baits", "octagonal", "wave", "even"), ("holds", "nave", "ring", "wide"), ("duels", "rounded", "wave", "wide"))]


def level(g, z, box, build, place):
    x1, y1, x2, y2 = box
    im = Image.new("RGB", ((x2 - x1 + 1) * S, (y2 - y1 + 1) * S), INK["rock"])
    d = ImageDraw.Draw(im)

    def tile(x, y, ink, pad=0):
        px, py = (x - x1) * S, (y - y1) * S
        d.rectangle([px + pad, py + pad, px + S - 1 - pad, py + S - 1 - pad], fill=INK[ink])
    kind = {}
    for x in range(x1, x2 + 1):
        for y in range(y1, y2 + 1):
            t = g.W.peek(x, y, z)
            kind[x, y] = ("water" if t.liquid else "cavern" if t.feature else None if t.shape == "WALL" else
                          "void" if t.shape == "EMPTY" else "stair" if str(t.shape).startswith("STAIR") else "floor")
    for (x, y), k in kind.items():
        if k:
            tile(x, y, k)
        elif any(kind.get((x + a, y + b)) in ("floor", "void", "stair") for a in (-1, 0, 1) for b in (-1, 0, 1)):
            tile(x, y, "wall")
    for x, y, w, h in place:
        for a in range(w):
            for b in range(h):
                tile(x + a, y + b, "store")
    for x, y, text in build:
        if len(text) == 2 and text[0] in "we":
            d.rectangle([(x - 1 - x1) * S + 1, (y - 1 - y1) * S + 1, (x + 2 - x1) * S - 2, (y + 2 - y1) * S - 2],
                        fill=INK["shop"], outline=(90, 50, 20))
        else:
            tile(x, y, OF.get(text, "other"), 1)
    return im


def draw(g, site, seed, charter, path: Path, n=70) -> dict:
    d = T.composed(g, site, seed, n, PG.lean({}, charter))
    plan = d["plan"]
    boxes = T.py(g.B.grand_boxes())
    box = (min(b["x1"] for b in boxes) - 1, min(b["y1"] for b in boxes) - 1, max(b["x2"] for b in boxes) + 1, max(b["y2"] for b in boxes) + 1)
    rows = []

    def each(_phase):
        ps = [p for p in T.py(g.B.load_projects()["list"]) if p.get("grand")]
        row = []
        for k in range(len(plan["levels"])):
            build, place = [], []
            for p in ps:
                if p["z"] != d["z"] - k:
                    continue
                ax, ay, cells = p["anchor"]["x"], p["anchor"]["y"], p["cells"]
                build += [(c["x"] + ax, c["y"] + ay, c["text"]) for c in T.rows(cells.get("build"))]
                for c in T.rows(cells.get("place")):
                    w, h = map(int, re.search(r"\((\d+)x(\d+)\)", c["text"]).groups())
                    place.append((c["x"] + ax, c["y"] + ay, w, h))
            row.append(level(g, d["z"] - k, box, build, place))
        rows.append(row)
    got = T.grow(g, 4, each)
    w, h = rows[0][0].size
    im = Image.new("RGB", (len(rows[0]) * (w + 6) + 6, len(rows) * (h + 20) + 22), (24, 24, 28))
    dr = ImageDraw.Draw(im)
    genes = plan["genes"]
    dr.text((8, 5), f"seed {seed}, {site} ground, {len(plan['levels'])} levels: " + ", ".join(
        f"{k} {genes[k]}" for k in ("heart", "heart_shape", "symmetry", "ways", "hall_shape", "relation", "order", "works", "width", "room"))
        + f"; grows {plan['dir']}; nearest mark {plan['like']}%", fill=(240, 240, 240))
    for r, row in enumerate(rows):
        for c, pic in enumerate(row):
            x, y = 6 + c * (w + 6), 22 + r * (h + 20)
            dr.text((x + 2, y), f"phase {r + 1}  level {c + 1}: {plan['levels'][c]['family']}", fill=(200, 200, 200))
            im.paste(pic, (x, y + 14))
    im.save(path)
    return {"seed": seed, "site": site, "heart": genes["heart"], "ways": genes["ways"], "like": plan["like"], **got}


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    n, first = int(sys.argv[2]) if len(sys.argv) > 2 else 12, int(sys.argv[3]) if len(sys.argv) > 3 else 101
    g = T.boot()
    for i in range(n):
        site = "open" if i % 2 == 0 else "edge"
        print(draw(g, site, first + i, CHARTERS[i % len(CHARTERS)], out / f"fort-{first + i}-{site}.png"), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
