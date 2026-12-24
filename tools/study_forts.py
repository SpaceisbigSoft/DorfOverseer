r"""(0.109 s16) What study_save.py read, looked at: pictures of the levels, cut-away side views, the works
found by following links and flow, and the layout in numbers. Plain Python, no game and nothing to install.

    python study_forts.py fort.json.gz [more...] --out-dir D:\study
        <out-dir>/<fort>/index.html + z*.png + side-*.png, report.md and study.json; --no-pictures: words only

The works are told as they look from the map: "looks like" is a guess by rule, not known intent. The rules:
a body of water or magma is every tile joined to the next; where it is dry, the way is followed as a liquid
would go (down when it can, else sideways) until a closed gate, door or wall.
"""

from __future__ import annotations

import argparse
import gzip
import html
import json
import struct
import sys
import zlib
from array import array
from collections import Counter, defaultdict, deque
from pathlib import Path

HIDDEN, LIGHT, SUBT, OUTSIDE, AQUIFER = 1 << 9, 1 << 14, 1 << 15, 1 << 16, 1 << 22
FEAT_LOCAL, FEAT_GLOBAL = 1 << 28, 1 << 29
MAGMA = 1 << 21
NONE, OPEN, WALL, FLOOR, UP, DOWN, UPDOWN, RAMP, RTOP, FORT, TREE = range(11)
KIND = {"EMPTY": OPEN, "ENDLESS_PIT": OPEN, "FLOOR": FLOOR, "BOULDER": FLOOR, "PEBBLES": FLOOR, "WALL": WALL,
        "FORTIFICATION": FORT, "STAIR_UP": UP, "STAIR_DOWN": DOWN, "STAIR_UPDOWN": UPDOWN, "RAMP": RAMP,
        "RAMP_TOP": RTOP, "BROOK_BED": WALL, "BROOK_TOP": OPEN, "BRANCH": TREE, "TRUNK_BRANCH": TREE, "TWIG": TREE,
        "SAPLING": FLOOR, "SHRUB": FLOOR}
THROUGH = frozenset((OPEN, RTOP, DOWN, UPDOWN))          # a liquid (or a bucket) falls through it
STAIRS = frozenset((UP, DOWN, UPDOWN))
WALKABLE = frozenset((FLOOR, UP, DOWN, UPDOWN, RAMP))
NATURAL_WET = {"RIVER", "BROOK", "POOL"}
ROCK = {"SOIL", "STONE", "MINERAL", "LAVA_STONE", "FEATURE", "HFS"}
SOLID_BUILDINGS = {"Statue", "WindowGlass", "WindowGem", "GrateWall", "BarsVertical", "Support", "WaterWheel",
                   "Windmill", "ScrewPump", "GearAssembly", "AxleVertical"}
MACHINES = {"GearAssembly", "AxleHorizontal", "AxleVertical", "WaterWheel", "Windmill", "ScrewPump", "Rollers"}
GATES = {"Floodgate", "Door", "Hatch", "Bridge", "GrateWall", "GrateFloor", "BarsVertical", "BarsFloor"}
MAGMA_SHOPS = {"MagmaForge", "MagmaSmelter", "MagmaGlassFurnace", "MagmaKiln"}
SIDE4 = ((0, -1), (1, 0), (0, 1), (-1, 0))
SIDE8 = SIDE4 + ((1, -1), (1, 1), (-1, 1), (-1, -1))
FROM = {"FromNorth": (0, -1), "FromEast": (1, 0), "FromSouth": (0, 1), "FromWest": (-1, 0)}
# what a workshop mostly takes from a pile
FEEDS = {"Carpenters": "wood", "Bowyers": "wood", "Masons": "stone", "Craftsdwarfs": "stone", "Mechanics": "stone",
         "MetalsmithsForge": "bars_blocks", "MagmaForge": "bars_blocks", "Smelter": "stone", "MagmaSmelter": "stone",
         "WoodFurnace": "wood", "Kitchen": "food", "Still": "food", "Farmers": "food", "Butchers": "food",
         "Fishery": "food", "Loom": "cloth", "Clothiers": "cloth", "Dyers": "cloth", "Leatherworks": "leather",
         "Tanners": "refuse", "Jewelers": "gems", "Quern": "food", "Millstone": "food", "Siege": "wood",
         "Ashery": "bars_blocks", "GlassFurnace": "stone", "Kiln": "stone"}


def unroll(v) -> list:
    if not isinstance(v, list):
        return [v] * 256
    out = []
    for i in range(0, len(v), 2):
        out += [v[i]] * v[i + 1]
    if len(out) != 256:
        raise ValueError(f"a block's layer has {len(out)} tiles, not 256")
    return out


class Fort:
    """The export as levels: tt, st, lq, mat, fl (arrays, row by row) and kind (NONE..TREE), all [z][y * X + x]."""

    @classmethod
    def load(cls, path) -> "Fort":
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return cls(json.load(f))

    def __init__(self, d: dict):
        self.d, self.meta = d, d.get("meta") or {}
        blocks = d["blocks"]
        size = self.meta.get("size") or {}
        self.X = size.get("x") or max(b[0] for b in blocks) + 16
        self.Y = size.get("y") or max(b[1] for b in blocks) + 16
        self.Z = size.get("z") or max(b[2] for b in blocks) + 1
        X, A, Z = self.X, self.X * self.Y, self.Z
        self.A = A
        self.legend = [""] + list(d.get("legend") or [])
        types = {int(k): v for k, v in (self.meta.get("tiletypes") or {}).items()}
        n = max(types, default=0) + 2
        self.nothing = n - 1                       # (a tile no block holds: open air)
        self.shape = [""] * n
        self.tmat = [""] * n
        self.special = [""] * n
        self.tname = [""] * n
        self.kinds = [NONE] * n
        for t, row in types.items():
            self.tname[t], self.shape[t], self.tmat[t], self.special[t] = (list(row) + [""] * 4)[:4]
            self.kinds[t] = KIND.get(row[1], NONE)
            if row[2] == "TREE" and self.kinds[t] != OPEN:
                self.kinds[t] = TREE
        self.kinds[self.nothing] = OPEN
        self.tt = [array("H", [self.nothing]) * A for _ in range(Z)]
        self.st = [array("I", [OUTSIDE | LIGHT]) * A for _ in range(Z)]
        self.lq = [array("I", [0]) * A for _ in range(Z)]
        self.mat = [array("H", [0]) * A for _ in range(Z)]
        self.fl = [array("H", [0]) * A for _ in range(Z)]
        self.block_feature = {}
        for b in blocks:
            bx, by, bz = b[:3]
            if not (0 <= bz < Z and bx + 16 <= X and by + 16 <= self.Y):
                raise ValueError(f"a block at {bx},{by},{bz} lies outside the map")
            for layer, v, code in ((self.tt, b[3], "H"), (self.st, b[4], "I"), (self.lq, b[5], "I"),
                                   (self.mat, b[6], "H"), (self.fl, b[7], "H")):
                if v == 0 and layer is not self.tt and layer is not self.st:
                    continue
                row, lev = array(code, unroll(v)), layer[bz]
                for y in range(16):
                    at = (by + y) * X + bx
                    lev[at:at + 16] = row[y * 16:y * 16 + 16]
            if b[9] >= 0 or b[10] >= 0:
                self.block_feature[bx // 16, by // 16, bz] = (b[9], b[10])
        self.kind = [bytes(map(self.kinds.__getitem__, lev)) for lev in self.tt]
        self.b = {}
        for r in d.get("buildings") or []:
            if isinstance(r, dict) and "id" in r and 0 <= r.get("z", -1) < Z:
                self.b[r["id"]] = r
        self.at = defaultdict(list)                # tile -> the buildings on it (zones and piles apart)
        self.areas = defaultdict(list)             # tile -> its zones and piles
        for r in self.b.values():
            into = self.areas if r["type"] in ("Civzone", "Stockpile") else self.at
            for t in self.tiles(r):
                into[t].append(r)
        self.levers = defaultdict(list)            # building id -> the levers and plates that work it
        for r in self.b.values():
            for t in r.get("targets") or []:
                self.levers[t].append(r["id"])
        self._made()

    # a tile's number, and back
    def n(self, x, y, z) -> int:
        return z * self.A + y * self.X + x

    def xyz(self, n) -> tuple[int, int, int]:
        z, i = divmod(n, self.A)
        y, x = divmod(i, self.X)
        return x, y, z

    def ok(self, x, y, z) -> bool:
        return 0 <= x < self.X and 0 <= y < self.Y and 0 <= z < self.Z

    def tiles(self, r) -> list[int]:
        s = r.get("shape")
        if isinstance(s, dict) and s.get("rows"):
            return [self.n(s["x"] + dx, s["y"] + dy, r["z"]) for dy, row in enumerate(s["rows"])
                    for dx, c in enumerate(row) if c == "1" and self.ok(s["x"] + dx, s["y"] + dy, r["z"])]
        return [self.n(x, y, r["z"]) for y in range(r["y1"], r["y2"] + 1) for x in range(r["x1"], r["x2"] + 1)
                if self.ok(x, y, r["z"])]

    def _made(self) -> None:
        """made[z]: 1 dug out (or smoothed) by hand, 2 built. A guess from the tiles: open or floor of rock, under
        the ground, not part of a cavern, a river or a magma pipe, and not hidden."""
        n = len(self.tmat)
        built = [1 if self.tmat[t] == "CONSTRUCTION" else 0 for t in range(n)]
        worked = [1 if (self.special[t] in ("SMOOTH", "TRACK") and self.tmat[t] not in ("TREE", "MUSHROOM"))   # (a trunk is
                  or self.shape[t] == "FORTIFICATION" else 0 for t in range(n)]                        # "smooth" too)
        dug = [1 if (self.kinds[t] in (FLOOR, UP, DOWN, UPDOWN, RAMP, FORT) and self.tmat[t] in ROCK)
               or (self.kinds[t] in (OPEN, RTOP) and self.tmat[t] in ("AIR", "NONE", "")) else 0 for t in range(n)]
        dug[self.nothing] = 0
        feature = FEAT_LOCAL | FEAT_GLOBAL
        self.made = []
        for z in range(self.Z):
            out = bytearray(self.A)
            for i, (t, s) in enumerate(zip(self.tt[z], self.st[z])):
                if built[t]:
                    out[i] = 2
                elif s & HIDDEN:
                    continue
                elif worked[t] or (dug[t] and s & SUBT and not s & (feature | OUTSIDE)):
                    out[i] = 1
            self.made.append(out)

    def material(self, n) -> str:
        z, i = divmod(n, self.A)
        return self.legend[self.mat[z][i]] if self.mat[z][i] < len(self.legend) else ""


# --- the pictures ------------------------------------------------------------------------

S = 6                                    # pixels a tile
COLOURS = {                              # name: (r, g, b); the first 80 also darkened, for what is still hidden
    "nothing": (18, 18, 24), "open air": (196, 220, 236), "open space inside": (40, 40, 52),
    "rock": (104, 104, 110), "ore or gem": (150, 118, 60), "soil": (122, 92, 62), "built wall": (46, 74, 120),
    "smoothed wall": (134, 134, 146), "dug floor": (204, 196, 180), "smooth floor": (228, 224, 214),
    "built floor": (168, 190, 222), "natural floor": (166, 176, 140), "grass": (132, 170, 96), "tree": (52, 104, 52),
    "ice": (206, 236, 246), "fortification": (86, 86, 130), "stairs": (250, 214, 90), "ramp": (190, 160, 110),
    "track": (150, 110, 150), "aquifer": (84, 112, 128),
    **{f"water {k}": (150 - 18 * k, 196 - 17 * k, 250 - 9 * k) for k in range(1, 8)},
    **{f"magma {k}": (255, 200 - 20 * k, 70 - 9 * k) for k in range(1, 8)},
    "mark": (16, 16, 16), "machine": (196, 60, 170), "pump": (150, 20, 150), "gate or door": (150, 70, 20),
    "lever or plate": (230, 20, 40), "trap": (120, 20, 30), "workshop": (222, 142, 60), "furnace": (210, 96, 50),
    "furniture": (150, 112, 82), "bed": (110, 150, 210), "well": (20, 90, 220), "bridge": (120, 88, 50),
    "farm": (90, 140, 40), "depot": (240, 90, 140), "stockpile": (120, 170, 60), "zone": (60, 150, 190),
    "other building": (128, 128, 90), "engraved": (184, 150, 214)}
INK = {k: i for i, k in enumerate(COLOURS)}
DARK = 80
assert len(COLOURS) <= DARK
PALETTE = b"".join(bytes(c) for c in COLOURS.values()).ljust(DARK * 3, b"\0") + b"".join(
    bytes(int(v * 0.42) for v in c) for c in COLOURS.values()).ljust(DARK * 3, b"\0")
LOOKS = {"Workshop": "workshop", "Furnace": "furnace", "ScrewPump": "pump", "Trap": "trap", "Well": "well",
         "Bridge": "bridge", "FarmPlot": "farm", "TradeDepot": "depot", "Bed": "bed", "Chair": "furniture",
         "Table": "furniture", "Cabinet": "furniture", "Box": "furniture", "Coffin": "furniture",
         "Statue": "furniture", "Weaponrack": "furniture", "Armorstand": "furniture", "Bookcase": "furniture",
         "DisplayFurniture": "furniture", "OfferingPlace": "furniture", "Slab": "furniture",
         **{k: "machine" for k in MACHINES - {"ScrewPump"}}, **{k: "gate or door" for k in GATES - {"Bridge"}}}
MARKS = {                                # 5x5, drawn in the middle of a tile
    "lever": ".#....#....#...#.#.###", "gear": "#.#.#.###.##.##.###.#.#.#", "ns": "..#....#....#....#....#..",
    "ew": "..........#####..........", "vert": ".###.#...##.#.##...#.###.", "up": "..#...###.#.#.#..#....#..",
    "down": "..#....#..#.#.#.###...#..", "left": "..#...#...#####.#.....#..", "right": "..#.....#.#####...#...#..",
    "both": "..#...###.......###...#..", "x": "#...#.#.#...#...#.#.#...#", "ring": ".###.#...##...##...#.###.",
    "grid": "#.#.#.....#.#.#.....#.#.#", "bar": "#####................####", "dot": "............#............",
    "slant": "....#...#...#...#...#...."}
MARKS["lever"] = ".#....#.....#...#.#..###."


def mark_of(r: dict) -> str | None:
    t = r["type"]
    if t == "ScrewPump":                 # where it pumps to
        return {"FromNorth": "down", "FromSouth": "up", "FromEast": "left", "FromWest": "right"}.get(r.get("dir"))
    if t in ("AxleHorizontal", "WaterWheel"):
        return "ns" if r.get("dir") == "NS" else "ew"
    if t == "Trap":
        return {"Lever": "lever", "PressurePlate": "grid", "TrackStop": "bar"}.get(r.get("sub"), "x")
    if t == "Bridge":
        return {"Left": "left", "Right": "right", "Up": "up", "Down": "down"}.get(r.get("dir"), "both")
    return {"GearAssembly": "gear", "AxleVertical": "vert", "Windmill": "x", "Rollers": "bar", "Floodgate": "x",
            "Hatch": "ring", "GrateFloor": "grid", "GrateWall": "grid", "BarsFloor": "ew", "BarsVertical": "ns",
            "Well": "ring"}.get(t)


def looks(r: dict) -> int:
    if r["type"] == "Trap" and r.get("sub") in ("Lever", "PressurePlate"):
        return INK["lever or plate"]
    return INK[LOOKS.get(r["type"], "other building")]


def tile_inks(f: Fort) -> list[int]:
    """The colour of each tile type, without its liquid."""
    out = []
    for t, k in enumerate(f.kinds):
        m, sp = f.tmat[t], f.special[t]
        if k in (OPEN, RTOP):
            name = "open air"
        elif k == TREE:
            name = "tree"
        elif k == FORT:
            name = "fortification"
        elif sp == "TRACK":
            name = "track"
        elif k in STAIRS:
            name = "stairs"
        elif k == RAMP:
            name = "ramp"
        elif m == "FROZEN_LIQUID":
            name = "ice"
        elif k == WALL:
            name = ("built wall" if m == "CONSTRUCTION" else "smoothed wall" if sp == "SMOOTH" else
                    "ore or gem" if m == "MINERAL" else "soil" if m in ("SOIL", "ROOT") else "rock")
        elif k == FLOOR:
            name = ("built floor" if m == "CONSTRUCTION" else "smooth floor" if sp == "SMOOTH" else
                    "grass" if m.startswith("GRASS") or m == "PLANT" else "dug floor" if m in ROCK else "natural floor")
        else:
            name = "nothing"
        out.append(INK[name])
    return out


def png(path: Path, rows: list[bytes]) -> None:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    raw = b"".join(b"\0" + r for r in rows)
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", len(rows[0]), len(rows), 8, 3, 0, 0, 0))
                           + chunk(b"PLTE", PALETTE) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def ink_at(f: Fort, inks: list[int], z: int, i: int) -> int:
    s, l = f.st[z][i], f.lq[z][i]
    c = inks[f.tt[z][i]]
    if l & 7:
        c = INK[f"{'magma' if l & MAGMA else 'water'} {l & 7}"]
    elif c == INK["open air"] and not s & OUTSIDE:
        c = INK["open space inside"]
    elif s & AQUIFER and c in (INK["rock"], INK["soil"]):
        c = INK["aquifer"]
    return c + DARK if s & HIDDEN else c


def draw_level(f: Fort, z: int, path: Path, inks=None) -> None:
    inks = inks or tile_inks(f)
    X, Y = f.X, f.Y
    base = [ink_at(f, inks, z, i) for i in range(f.A)]
    px = []
    for y in range(Y):
        row = b"".join(bytes((c,)) * S for c in base[y * X:y * X + X])
        px += [bytearray(row) for _ in range(S)]

    def stamp(x, y, mark, ink):
        for k, c in enumerate(MARKS[mark]):
            if c == "#":
                px[y * S + k // 5][x * S + k % 5] = ink
    dark = INK["mark"]
    for i, k in enumerate(f.kind[z]):
        if k in STAIRS and not f.st[z][i] & HIDDEN:
            stamp(i % X, i // X, {UP: "up", DOWN: "down", UPDOWN: "both"}[k], dark)
        elif k == RAMP and not f.st[z][i] & HIDDEN:
            stamp(i % X, i // X, "slant", dark)
    for e in f.d.get("engravings") or []:
        if e[2] == z and e[3] and f.ok(*e[:3]):
            stamp(e[0], e[1], "dot", INK["engraved"])
    order = sorted((r for r in f.b.values() if r["z"] == z), key=lambda r: r["type"] not in ("Civzone", "Stockpile"))
    for r in order:
        area = r["type"] in ("Civzone", "Stockpile")
        ink = INK["zone" if r["type"] == "Civzone" else "stockpile"] if area else looks(r)
        cells = set(f.tiles(r))
        for n in cells:
            x, y, _ = f.xyz(n)
            # areas: only their edge; buildings: filled, with a rim
            for dy in range(S):
                line = px[y * S + dy]
                for dx in range(S):
                    rim = ((dx == 0 and n - 1 not in cells) or (dx == S - 1 and n + 1 not in cells)
                           or (dy == 0 and n - X not in cells) or (dy == S - 1 and n + X not in cells))
                    if rim or not area:
                        line[x * S + dx] = (ink if area else dark) if rim else ink
        m = None if area else mark_of(r)
        if m:
            for n in cells if r["type"] in ("Bridge", "ScrewPump", "AxleHorizontal", "Rollers") else [f.n(r["cx"], r["cy"], z)]:
                x, y, z2 = f.xyz(n)
                if f.ok(x, y, z2):
                    stamp(x, y, m, dark)
    png(path, [bytes(r) for r in px])


def side_view(f: Fort, axis: str, at: int, path: Path, inks=None) -> None:
    """A cut straight down: axis 'we' along x at y = at, 'ns' along y at x = at; the top level above."""
    inks = inks or tile_inks(f)
    rows = []
    for z in range(f.Z - 1, -1, -1):
        idx = range(at * f.X, at * f.X + f.X) if axis == "we" else range(at, f.A, f.X)
        row = []
        for i in idx:
            c = ink_at(f, inks, z, i)
            here = f.at.get(z * f.A + i)
            row.append(looks(here[0]) if here else c)
        line = b"".join(bytes((c,)) * S for c in row)
        rows += [line] * S
    png(path, rows)


def xray(f: Fort, axis: str, path: Path) -> None:
    """All levels from the side at once: what was dug or built anywhere behind each spot, its liquids and works before it."""
    W = f.X if axis == "we" else f.Y
    rank = [INK["nothing"], INK["rock"], INK["natural floor"], INK["dug floor"], INK["built wall"], INK["stairs"]]
    rows = []
    for z in range(f.Z - 1, -1, -1):
        best = [0] * W
        wet = {}
        for i in range(f.A):
            u = i % f.X if axis == "we" else i // f.X
            m, k = f.made[z][i], f.kind[z][i]
            v = 5 if m and k in STAIRS else 4 if m == 2 else 3 if m else 1 if k == WALL else 2 if k in (FLOOR, RAMP) else 0
            if v > best[u]:
                best[u] = v
            l = f.lq[z][i]
            if l & 7 and m:
                wet[u] = max(wet.get(u, 0), INK["magma 7"] if l & MAGMA else INK["water 7"])
        inks = [wet.get(u, rank[v]) for u, v in enumerate(best)]
        for r in f.b.values():
            if r["z"] == z and (r["type"] in MACHINES or r["type"] in ("Floodgate", "Well")):
                for u in range(r["x1" if axis == "we" else "y1"], r["x2" if axis == "we" else "y2"] + 1):
                    if 0 <= u < W:
                        inks[u] = looks(r)
        rows += [b"".join(bytes((c,)) * S for c in inks)] * S
    png(path, rows)


def levels_worth(f: Fort) -> list[int]:
    busy = {r["z"] for r in f.b.values()}
    return [z for z in range(f.Z) if z in busy or any(f.made[z])]


def draw_all(f: Fort, folder: Path) -> Path:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    inks, pics = tile_inks(f), []
    main = main_stair(shafts(f))
    x, y = (main["x"], main["y"]) if main else (f.X // 2, f.Y // 2)
    for axis, at, what in (("we", y, f"cut west-east at y={y} (through the main stair)"),
                           ("ns", x, f"cut north-south at x={x} (through the main stair)")):
        side_view(f, axis, at, folder / f"side-{axis}.png", inks)
        pics.append((f"side-{axis}.png", what))
    for axis, what in (("we", "everything dug or built, seen from the south"),
                       ("ns", "everything dug or built, seen from the west (north at the left)")):
        xray(f, axis, folder / f"side-all-{axis}.png")
        pics.append((f"side-all-{axis}.png", what))
    zs = levels_worth(f)
    for z in reversed(zs):
        draw_level(f, z, folder / f"z{z:03d}.png", inks)
        kinds = Counter(r.get("sub") or r["type"] for r in f.b.values() if r["z"] == z)
        pics.append((f"z{z:03d}.png", f"level {z}: " + (", ".join(f"{n} {k}" for k, n in kinds.most_common(9)) or "no buildings")))
    name = html.escape(str(f.meta.get("fort_english") or f.meta.get("fort") or folder.name))
    sw = "".join(f'<span><i style="background:rgb{c}"></i>{html.escape(k)}</span>' for k, c in COLOURS.items())
    (folder / "index.html").write_text(
        "<!doctype html><meta charset=utf-8><title>" + name + "</title><style>body{font:14px sans-serif;margin:16px}"
        "img{max-width:100%;image-rendering:pixelated;border:1px solid #888}span{display:inline-block;margin:2px 10px 2px 0}"
        "i{display:inline-block;width:14px;height:14px;margin-right:4px;border:1px solid #555;vertical-align:middle}</style>"
        f"<h1>{name}</h1><p>Darkened: not yet discovered. Levels with nothing dug, built or placed are left out "
        f"({f.Z - len(zs)} of {f.Z}).</p><p>{sw}</p>"
        + "".join(f"<h3>{html.escape(t)}</h3><img loading=lazy src={p}>" for p, t in pics), encoding="utf-8")
    return folder / "index.html"


# --- walking ------------------------------------------------------------------------------------

class Walk:
    """Where dwarves can go, step by step; closed doors count as open, raised bridges and closed gates do not."""

    def __init__(self, f: Fort):
        self.f = f
        A = f.A
        self.w = []
        for z in range(f.Z):
            lq = f.lq[z]
            self.w.append(bytearray(1 if k in WALKABLE and (not (q := lq[i]) & 7 or (q & 7 < 4 and not q & MAGMA)) else 0
                                    for i, k in enumerate(f.kind[z])))
        for r in f.b.values():
            t, state = r["type"], r.get("state") or []
            if t in SOLID_BUILDINGS or (t == "Floodgate" and "closed" in state):
                v = 0
            elif t in ("GrateFloor", "BarsFloor", "Hatch") or (t == "Bridge" and "raised" not in state):
                v = 1
            else:
                continue
            for n in f.tiles(r):
                z, i = divmod(n, A)
                if v == 0 or f.kind[z][i] in THROUGH:
                    self.w[z][i] = v

    def steps(self, n):
        f = self.f
        A, X = f.A, f.X
        z, i = divmod(n, A)
        y, x = divmod(i, X)
        w, k = self.w[z], f.kind[z][i]
        for dx, dy in SIDE8:
            a, b = x + dx, y + dy
            if 0 <= a < X and 0 <= b < f.Y:
                j = b * X + a
                if w[j]:
                    yield z * A + j
                elif f.kind[z][j] == RTOP and z > 0 and f.kind[z - 1][j] == RAMP and self.w[z - 1][j]:
                    yield (z - 1) * A + j
                if k == RAMP and z + 1 < f.Z and f.kind[z + 1][i] in (RTOP, OPEN) and self.w[z + 1][j]:
                    yield (z + 1) * A + j
        if k in (UP, UPDOWN) and z + 1 < f.Z and f.kind[z + 1][i] in (DOWN, UPDOWN) and self.w[z + 1][i]:
            yield n + A
        if k in (DOWN, UPDOWN) and z > 0 and f.kind[z - 1][i] in (UP, UPDOWN) and self.w[z - 1][i]:
            yield n - A

    def from_edge(self) -> dict[int, int]:
        """tile -> steps from the map's edge under the open sky, everywhere a stranger could walk today."""
        f = self.f
        dist, q = {}, deque()
        for z in range(f.Z):
            for i in [*range(f.X), *range(f.A - f.X, f.A), *range(0, f.A, f.X), *range(f.X - 1, f.A, f.X)]:
                if self.w[z][i] and f.st[z][i] & OUTSIDE and not f.st[z][i] & HIDDEN:
                    n = z * f.A + i
                    if n not in dist:
                        dist[n] = 0
                        q.append(n)
        while q:
            n = q.popleft()
            d = dist[n] + 1
            for m in self.steps(n):
                if m not in dist:
                    dist[m] = d
                    q.append(m)
        return dist

    def nearest(self, starts, wanted, limit=60000):
        """(steps, tile) of the nearest tile for which wanted(n), or None."""
        q = deque((n, 0) for n in starts)
        seen = set(starts)
        while q and len(seen) < limit:
            n, d = q.popleft()
            if wanted(n):
                return d, n
            for m in self.steps(n):
                if m not in seen:
                    seen.add(m)
                    q.append((m, d + 1))
        return None


# --- the works --------------------------------------------------------------------------------------

class Works:
    """Bodies of liquid, the dry ways behind gates, what joins them, and what they serve."""

    LIMIT = 20000

    def __init__(self, f: Fort, outside: dict | None = None):
        self.f = f
        self.outside = outside or {}
        self.body_of: dict[int, int] = {}
        self.bodies: list[dict] = []
        self.shut, self.lid = self._shut()
        self._bodies()
        self.falls = self._falls()
        self.nodes: dict[str, dict] = {}
        self.dry_of: dict[int, set[str]] = defaultdict(set)
        self.edges: list[dict] = []
        self.users: dict[str, list[dict]] = defaultdict(list)
        self.machines = self._machines()
        self._controls()
        self._pumps()
        self._users()
        self.systems = self._systems()

    def _shut(self):
        """Tiles a liquid can't enter (closed gates, doors, raised bridges), and those it can't fall through."""
        f, shut, lid = self.f, {}, {}
        for r in f.b.values():
            t, state = r["type"], r.get("state") or []
            cells = f.tiles(r)
            if t in ("Floodgate",) and "closed" in state or t == "Door" or t in ("WindowGlass", "WindowGem"):
                shut.update((n, r["id"]) for n in cells)
            elif t == "Hatch" and ("closed" in state or "operated_by_mechanisms" not in state):
                lid.update((n, r["id"]) for n in cells)
            elif t == "Bridge":
                if "raised" in state:
                    edge = {"Left": ("x1", 0), "Right": ("x2", 0), "Up": ("y1", 1), "Down": ("y2", 1)}.get(r.get("dir"))
                    if edge:
                        shut.update((n, r["id"]) for n in cells if f.xyz(n)[edge[1]] == r[edge[0]])
                else:
                    lid.update((n, r["id"]) for n in cells)
        return shut, lid

    def opens(self, n) -> bool:
        z, i = divmod(n, self.f.A)
        return self.f.kind[z][i] not in (WALL, NONE) and n not in self.shut

    def drops(self, n) -> bool:
        z, i = divmod(n, self.f.A)
        return z > 0 and self.f.kind[z][i] in THROUGH and n not in self.lid and self.f.kind[z - 1][i] not in (WALL, NONE)

    def beside(self, n):
        x, y, z = self.f.xyz(n)
        for dx, dy in SIDE4:
            if self.f.ok(x + dx, y + dy, z):
                yield self.f.n(x + dx, y + dy, z)

    def _bodies(self) -> None:
        f, A = self.f, self.f.A
        feats = {}
        for x in f.d.get("features") or []:
            if (x.get("glob") if x.get("glob") is not None else -1) >= 0:
                feats["g", x["glob"]] = x.get("layer") or x.get("kind")
            else:
                feats["l", x.get("loc")] = x.get("kind")
        for z in range(f.Z):
            for i, q in enumerate(f.lq[z]):
                if not q & 7 or z * A + i in self.body_of:
                    continue
                magma, me = q & MAGMA, len(self.bodies)
                stack, cells = [z * A + i], []
                self.body_of[z * A + i] = me
                while stack:
                    n = stack.pop()
                    cells.append(n)
                    near = list(self.beside(n))
                    if self.drops(n):
                        near.append(n - A)
                    if n + A < A * f.Z and self.drops(n + A):
                        near.append(n + A)
                    for m in near:
                        if m not in self.body_of:
                            q2 = f.lq[m // A][m % A]
                            if q2 & 7 and q2 & MAGMA == magma and self.opens(m):
                                self.body_of[m] = me
                                stack.append(m)
                self.bodies.append(self._body(me, bool(magma), cells, feats))

    def _body(self, me, magma, cells, feats) -> dict:
        f, A = self.f, self.f.A
        made = depth = hidden = 0
        what = Counter()
        zs = Counter()
        lo, hi = [f.X, f.Y], [0, 0]
        for n in cells:
            z, i = divmod(n, A)
            y, x = divmod(i, f.X)
            zs[z] += 1
            depth += f.lq[z][i] & 7
            made += 1 if f.made[z][i] else 0
            lo, hi = [min(lo[0], x), min(lo[1], y)], [max(hi[0], x), max(hi[1], y)]
            s = f.st[z][i]
            hidden += 1 if s & HIDDEN else 0
            m = f.tmat[f.tt[z][i]]
            if m in NATURAL_WET:
                what[m.lower()] += 1
            loc, glob = f.block_feature.get((x // 16, y // 16, z), (-1, -1))
            if s & FEAT_GLOBAL:
                what[str(feats.get(("g", glob)) or "cavern")] += 1
            elif s & FEAT_LOCAL:
                what[str(feats.get(("l", loc)) or "feature")] += 1
        natural = what.most_common(1)[0][0] if what else None
        return {"id": me, "liquid": "magma" if magma else "water", "tiles": len(cells), "depth": depth, "made": made,
                "natural": natural, "hidden": hidden, "z": [min(zs), max(zs)], "box": lo + hi, "cells": cells,
                "edge": lo[0] == 0 or lo[1] == 0 or hi[0] == f.X - 1 or hi[1] == f.Y - 1}

    def _falls(self) -> list[dict]:
        """Liquid in the air: open tiles with some of it over a drop, side by side as one fall."""
        f, A = self.f, self.f.A
        air = {}
        for b in self.bodies:
            for n in b["cells"]:
                z, i = divmod(n, A)
                if f.kind[z][i] in (OPEN, RTOP) and f.lq[z][i] & 7 < 7 and self.drops(n) and not f.st[z][i] & HIDDEN \
                        and f.lq[z - 1][i] & 7 < 7:
                    air[n] = b["id"]
        out, seen = [], set()
        for n in sorted(air):
            if n in seen:
                continue
            stack, group = [n], []
            seen.add(n)
            while stack:
                m = stack.pop()
                group.append(m)
                for k in [*self.beside(m), m + A, m - A]:
                    if k in air and k not in seen:
                        seen.add(k)
                        stack.append(k)
            pts = [f.xyz(m) for m in group]
            cols = {(x, y) for x, y, _ in pts}
            low = min(pts, key=lambda p: p[2])
            foot = f.n(low[0], low[1], low[2] - 1)
            made = sum(1 for m in group if f.made[m // A][m % A])
            out.append({"liquid": self.bodies[air[n]]["liquid"], "body": air[n], "x": low[0], "y": low[1],
                        "z": [low[2] - 1, max(p[2] for p in pts)], "wide": len(cols), "made": made * 2 > len(group),
                        "near": self._places(foot, 5)})
        return out

    def _places(self, n, reach) -> list[str]:
        """The zones, and a room's furniture, within `reach` tiles on that level."""
        f = self.f
        x, y, z = f.xyz(n)
        c = Counter()
        for b in range(max(0, y - reach), min(f.Y, y + reach + 1)):
            for a in range(max(0, x - reach), min(f.X, x + reach + 1)):
                m = f.n(a, b, z)
                for r in f.areas.get(m, ()):
                    if r["type"] == "Civzone" and r.get("sub"):
                        c[r["sub"]] += 1
                for r in f.at.get(m, ()):
                    if r["type"] in ("Table", "Statue", "Bed"):
                        c[r["type"] + "s"] += 1
        return [k for k, _ in c.most_common(4)]

    def _machines(self) -> dict[int, dict]:
        f, out = self.f, {}
        group = defaultdict(list)
        for r in f.b.values():
            if r.get("machine") is not None:
                group[r["machine"]].append(r)
        facts = {m["id"]: m for m in f.d.get("machines") or [] if isinstance(m, dict)}
        for i, rs in group.items():
            m, c = facts.get(i, {}), Counter(r.get("sub") or r["type"] for r in rs)
            out[i] = {"id": i, "parts": dict(c), "power": m.get("power"), "need": m.get("need"),
                      "running": "active" in (m.get("state") or []), "z": [min(r["z"] for r in rs), max(r["z"] for r in rs)],
                      "gears_off": sum(1 for r in rs if r["type"] == "GearAssembly" and "disengaged" in (r.get("state") or [])),
                      "levers": sorted({v for r in rs for v in f.levers.get(r["id"], ())}),
                      "pumps": [r["id"] for r in rs if r["type"] == "ScrewPump"]}
        return out

    # the tile's node: its body, or the dry way a liquid would take from it
    def node(self, n, liquid) -> str | None:
        if not self.opens(n):
            return None
        if n in self.body_of:
            b = self.bodies[self.body_of[n]]
            key = f"B{b['id']}"
            self.nodes.setdefault(key, {"key": key, "body": b, "liquid": b["liquid"]})
            return key
        for key in self.dry_of.get(n, ()):
            if self.nodes[key]["liquid"] == liquid:
                return key
        return self._follow(n, liquid)

    def _follow(self, start, liquid) -> str:
        f, A = self.f, self.f.A
        key = f"D{len(self.nodes)}"
        way, stack, into, notes, falls = {start}, [start], set(), Counter(), 0
        while stack and len(way) < self.LIMIT:
            n = stack.pop()
            z, i = divmod(n, A)
            x, y = i % f.X, i // f.X
            if n in self.body_of:                     # it runs into something wet
                into.add(self.body_of[n])
                continue
            if f.st[z][i] & OUTSIDE:
                notes["outside"] += 1
            if f.st[z][i] & (FEAT_GLOBAL | FEAT_LOCAL) and not f.made[z][i]:
                notes["cavern"] += 1
                continue
            if x in (0, f.X - 1) or y in (0, f.Y - 1):
                notes["map edge"] += 1
            if self.drops(n):
                near = [n - A]
                falls += 1
            else:
                near = [m for m in self.beside(n) if self.opens(m)]
            for m in near:
                if m not in way:
                    way.add(m)
                    stack.append(m)
        node = {"key": key, "liquid": liquid, "way": way, "into": into, "notes": dict(notes), "falls": falls,
                "big": len(way) >= self.LIMIT, "z": [min(way) // A, max(way) // A], "start": f.xyz(start)}
        self.nodes[key] = node
        for n in way:
            self.dry_of[n].add(key)
        for b in into:
            k = self.node(next(iter(self.bodies[b]["cells"])), liquid)
            if k:
                self.edges.append({"from": key, "to": k, "by": None})
        return key

    def _liquid_near(self, tiles) -> set[str]:
        return {self.bodies[self.body_of[n]]["liquid"] for n in tiles if n in self.body_of}

    def _controls(self) -> None:
        f, A = self.f, self.f.A
        for r in f.b.values():
            if r["type"] not in GATES:
                continue
            cells = set(f.tiles(r))
            around = {m for n in cells for m in self.beside(n)} - cells
            if r["type"] in ("Hatch", "GrateFloor", "BarsFloor", "Bridge"):
                around |= {n - A for n in cells if n >= A and f.kind[n // A][n % A] in THROUGH}
                if r["type"] == "Bridge":
                    around |= {n + A for n in cells if n + A < A * f.Z and f.kind[n // A + 1][n % A] in THROUGH}
            around = {n for n in around if self.opens(n)}
            wet = self._liquid_near(around | cells)
            if not wet:
                continue
            for liquid in wet:
                sides = []
                for n in sorted(around):
                    k = self.node(n, liquid)
                    if k and self.nodes[k]["liquid"] == liquid and k not in sides:
                        sides.append(k)
                src = [k for k in sides if k[0] == "B"]
                dry = [k for k in sides if k[0] == "D"]
                # downstream: the dry side; between two wet ones, from the natural or the larger
                src.sort(key=lambda k: (not self.nodes[k]["body"]["natural"], -self.nodes[k]["body"]["tiles"]))
                for a in src[:1]:
                    for b in src[1:] + dry:
                        self.edges.append({"from": a, "to": b, "by": r["id"]})
                for k in src[:1]:
                    self.users[k].append({"what": "gate", "id": r["id"]})

    def _pumps(self) -> None:
        f, A = self.f, self.f.A
        self.pump = {}
        for r in f.b.values():
            d = FROM.get(r.get("dir")) if r["type"] == "ScrewPump" else None
            if not d:
                continue
            x, y = (r["x1"], r["y1"]) if d in ((0, -1), (-1, 0)) else (r["x2"], r["y2"])
            u, v = (r["x2"], r["y2"]) if d in ((0, -1), (-1, 0)) else (r["x1"], r["y1"])
            i, o = (x + d[0], y + d[1], r["z"] - 1), (u - d[0], v - d[1], r["z"])
            if f.ok(*i) and f.ok(*o):
                self.pump[r["id"]] = {"id": r["id"], "in": f.n(*i), "out": f.n(*o), "z": r["z"], "machine": r.get("machine")}
        # one pump's outflow is the next one's intake: a stack
        by_in = defaultdict(list)
        for p in self.pump.values():
            by_in[p["in"]].append(p["id"])
        above = {p["id"]: [q for q in by_in.get(p["out"], ()) if q != p["id"]] for p in self.pump.values()}
        fed = {q for qs in above.values() for q in qs}
        self.stacks = []
        for p in sorted(self.pump.values(), key=lambda p: p["z"]):
            if p["id"] in fed:
                continue
            chain, now = [p["id"]], p["id"]
            while above[now] and above[now][0] not in chain:
                now = above[now][0]
                chain.append(now)
            self.stacks.append(chain)
        lone = {i for c in self.stacks for i in c}
        self.stacks += [[i] for i in self.pump if i not in lone]
        for chain in self.stacks:
            a, b = self.pump[chain[0]], self.pump[chain[-1]]
            wet = [self.bodies[self.body_of[self.pump[i][e]]]["liquid"] for i in chain for e in ("in", "out")
                   if self.pump[i][e] in self.body_of]
            liquid = wet[0] if wet else "water"
            src, dst = self.node(a["in"], liquid), self.node(b["out"], liquid)
            if src and dst:
                self.edges.append({"from": src, "to": dst, "by": chain[0], "stack": chain})

    def _users(self) -> None:
        f, A = self.f, self.f.A

        def serve(n, what, r):
            keys = [f"B{self.body_of[n]}"] if n in self.body_of else list(self.dry_of.get(n, ()))
            for k in keys:
                if k[0] == "B":
                    self.node(n, None)
                if all(u.get("id") != r["id"] for u in self.users[k]):
                    self.users[k].append({"what": what, "id": r["id"], "wet": k[0] == "B"})
            return keys
        self.wells = []
        for r in f.b.values():
            if r["type"] == "Well":
                n, z = f.n(r["cx"], r["cy"], r["z"]) - A, r["z"] - 1
                while n >= 0 and n not in self.body_of and not self.dry_of.get(n) and self.drops(n):
                    n -= A
                if n >= 0:
                    serve(n, "well", r)
                    self.wells.append({"id": r["id"], "wet": n in self.body_of, "rope": r["z"] - n // A})
            elif r.get("sub") in MAGMA_SHOPS or r["type"] == "WaterWheel":
                for n in f.tiles(r):
                    if n >= A and serve(n - A, "forge" if r["type"] != "WaterWheel" else "water wheel", r):
                        break
        for r in f.b.values():
            if r["type"] == "FarmPlot":
                for n in f.tiles(r):
                    if self.dry_of.get(n):
                        serve(n, "farm (watered)", r)
                        break

    def _systems(self) -> list[dict]:
        """Everything joined by gates, pumps and flow, as one system each."""
        up = {}

        def root(k):
            while up.setdefault(k, k) != k:
                up[k] = up[up[k]]
                k = up[k]
            return k
        for e in self.edges:
            up[root(e["from"])] = root(e["to"])
        for k, us in self.users.items():
            if us and k in self.nodes:
                root(k)
        for x in self.falls:
            if x["made"]:
                k = self.node(self.bodies[x["body"]]["cells"][0], x["liquid"])
                if k:
                    root(k)
        groups = defaultdict(list)
        for k in list(up):
            groups[root(k)].append(k)
        out = []
        for keys in groups.values():
            s = self._system(keys)
            if s:
                out.append(s)
        out.sort(key=lambda s: -s["weight"])
        for i, s in enumerate(out, 1):
            s["n"] = i
        return out

    def _lever_words(self, ids) -> str:
        words = []
        for i in ids:
            r = self.f.b[i]
            words.append(f"{'lever' if r.get('sub') == 'Lever' else 'pressure plate'} {r.get('name') or '#' + str(i)} at "
                         f"{r['cx']},{r['cy']},{r['z']}")
        return ", ".join(words)

    def _name(self, k) -> str:
        n = self.nodes[k]
        if k[0] == "B":
            b = n["body"]
            z = f"z {b['z'][0]}" + (f"-{b['z'][1]}" if b["z"][1] != b["z"][0] else "")
            if b["natural"]:
                extra = f", {b['made']} tiles of it dug or built" if b["made"] else ""
                return f"{b['liquid']} of the {b['natural']} ({b['tiles']} tiles, {z}{extra})"
            return f"{b['liquid']} held in {'a made basin or channel' if b['made'] * 2 > b['tiles'] else 'a hollow'} " \
                   f"({b['tiles']} tiles, {b['depth']}/{b['tiles'] * 7} full, {z})"
        z = f"z {n['z'][0]}" + (f"-{n['z'][1]}" if n["z"][1] != n["z"][0] else "")
        notes = [w for c, w in (("map edge", "drains over the map's edge"), ("cavern", "ends in a cavern"),
                                ("outside", "comes out under the sky")) if n["notes"].get(c)]
        return f"a dry way for {n['liquid']} ({'over ' if n['big'] else ''}{len(n['way'])} tiles, {z}" \
               + ("; " + ", ".join(notes) if notes else "") + ")"

    def _by(self, e) -> str:
        f = self.f
        if e.get("stack"):
            c = e["stack"]
            zs = [self.pump[i]["z"] for i in c]
            m = self.machines.get(self.pump[c[0]]["machine"])
            hand = any(f.b[i].get("by_hand") for i in c)
            power = self._power_words(m) if m else "pumped by hand" if hand else "no power read"
            return (f"a stack of {len(c)} pumps (z {zs[0]}-{zs[-1]})" if len(c) > 1 else f"a pump at z {zs[0]}") + f" [{power}]"
        if e["by"] is None:
            return "straight on"
        r = f.b[e["by"]]
        lv = f.levers.get(r["id"])
        state = "/".join(r.get("state") or []) or ("open" if r["type"] in ("Floodgate", "Bridge", "Hatch") else "")
        return f"{r['type'].lower()} at {r['cx']},{r['cy']},{r['z']}" + (f" ({state})" if state else "") \
               + (f" by {self._lever_words(lv)}" if lv else "")

    def _power_words(self, m) -> str:
        src = [f"{n} {k}" for k, n in m["parts"].items() if k in ("WaterWheel", "Windmill")]
        carry = sum(n for k, n in m["parts"].items() if k in ("GearAssembly", "AxleHorizontal", "AxleVertical"))
        return (" + ".join(src) or "no power source") + (f" over {carry} axles and gears" if carry else "") \
            + (f", power {m['power']} of {m['need']} needed" if m["power"] is not None else "") \
            + ("" if m["running"] else ", standing still") \
            + (f", switched by {self._lever_words(m['levers'])}" if m["levers"] else "")

    def _system(self, keys) -> dict | None:
        f = self.f
        inside = set(keys)
        edges = []
        for e in self.edges:
            if e["from"] in inside and e not in edges and e["from"] != e["to"]:
                edges.append(e)
        users = {k: [u for u in self.users.get(k, ()) if u["what"] != "gate"] for k in keys}
        bodies = [self.nodes[k]["body"] for k in keys if k[0] == "B"]
        falls = [x for x in self.falls if any(b["id"] == x["body"] for b in bodies)]
        works = [e for e in edges if e["by"] is not None]
        if not (works or any(users.values()) or any(x["made"] for x in falls)):
            return None
        liquids = {b["liquid"] for b in bodies} | {self.nodes[k]["liquid"] for k in keys}
        looks_like = []
        for k in keys:
            for u in users[k]:
                r = f.b[u["id"]]
                looks_like.append({"well": "well supply", "forge": "magma for forges and smelters", "water wheel": "water power",
                                   "farm (watered)": "watering a farm"}[u["what"]] + ("" if u.get("wet") else " (dry now)"))
                u["name"] = r.get("sub") or r["type"]
                u["at"] = [r["cx"], r["cy"], r["z"]]
        for x in falls:
            if x["made"]:
                looks_like.append(f"{x['liquid']}fall" if x["liquid"] == "water" else "magma fall")
        if any(self.nodes[k]["notes"].get("map edge") or self.nodes[k]["notes"].get("cavern") for k in keys if k[0] == "D"):
            looks_like.append("a drain")
        for e in works:
            if e.get("stack") and len(e["stack"]) > 1:
                looks_like.append("pump stack")
            d = self.nodes[e["to"]]
            # a levered gate that would let it out over a way strangers walk
            if e["to"][0] == "D" and not e.get("stack") and f.levers.get(e["by"]) and not d["big"]:
                walked = [n for n in d["way"] if n in self.outside and f.kind[n // f.A][n % f.A] == FLOOR]
                if len(walked) >= 12:
                    looks_like.append(f"a {d['liquid']} trap on the way in ({len(walked)} walked tiles)")
        ways = {q: set().union(*[self.nodes[k]["way"] for k in keys if k[0] == "D" and self.nodes[k]["liquid"] == q] or [set()])
                for q in ("water", "magma")}
        text = self._tell(keys, edges, users)
        weight = 3 * len(works) + 2 * sum(map(len, users.values())) + 4 * len([x for x in falls if x["made"]]) \
            + sum(len(e.get("stack") or ()) for e in works)
        return {"liquids": sorted(liquids), "looks_like": [k if n == 1 else f"{n}x {k}" for k, n in Counter(looks_like).most_common()],
                "text": text, "weight": weight, "ways": ways, "falls": falls,
                "gates": sorted({e["by"] for e in works if not e.get("stack")}),
                "stacks": [e["stack"] for e in works if e.get("stack")],
                "users": [u for us in users.values() for u in us]}

    def _tell(self, keys, edges, users) -> list[str]:
        """The way from the sources on, one line a step (steps alike told once)."""
        to = {e["to"] for e in edges}
        order = sorted(keys, key=lambda k: (k in to, k[0] != "B", not (k[0] == "B" and self.nodes[k]["body"]["natural"]),
                                            -(self.nodes[k]["body"]["tiles"] if k[0] == "B" else 0)))
        lines, told = [], set()

        def walk(k, deep):
            if k in told or deep > 12:
                return
            told.add(k)
            what = Counter(("" if u.get("wet") else "(dry) ") + u["name"] for u in users[k])
            serves = "; serves " + ", ".join(f"{n} {w}" for w, n in what.items()) if what else ""
            fall = [f"; falls {x['z'][1] - x['z'][0]} levels at {x['x']},{x['y']} (z {x['z'][1]} to {x['z'][0]}, {x['wide']} wide"
                    + (f", by {', '.join(x['near'])}" if x["near"] else "") + ")"
                    for x in self.falls if k == f"B{x['body']}" and x["made"]]
            lines.append("  " * deep + self._name(k) + serves + "".join(fall[:6]))
            on = defaultdict(list)
            for e in edges:
                if e["from"] == k:
                    on[e["to"]].append(self._by(e))
            for t, by in on.items():
                more = f" (and {len(by) - 2} more such)" if len(by) > 2 else ""
                lines.append("  " * deep + "  -> through " + "; ".join(by[:2]) + more + (": back into the same system" if t in told else ""))
                walk(t, deep + 1)
        for k in order:
            walk(k, 0)
        return lines

    def casting(self) -> list[dict]:
        """Where a water gate and a magma gate would let both out over the same tiles."""
        ways = {q: set() for q in ("water", "magma")}
        for k, d in self.nodes.items():
            if k[0] == "D":
                ways[d["liquid"]] |= d["way"]
        both, out = ways["water"] & ways["magma"], []
        while both:
            stack = [both.pop()]
            group = list(stack)
            while stack:
                n = stack.pop()
                for m in [*self.beside(n), n + self.f.A, n - self.f.A]:
                    if m in both:
                        both.discard(m)
                        group.append(m)
                        stack.append(m)
            x, y, z = self.f.xyz(min(group))
            out.append({"tiles": len(group), "at": [x, y, z]})
        return out


# --- the layout ----------------------------------------------------------------------------------------

def groups(cells: set, near) -> list[list]:
    left, out = set(cells), []
    while left:
        stack = [left.pop()]
        g = list(stack)
        while stack:
            for m in near(stack.pop()):
                if m in left:
                    left.discard(m)
                    g.append(m)
                    stack.append(m)
        out.append(g)
    return out


def shafts(f: Fort) -> list[dict]:
    """Stairs one over another: each shaft with its levels and its usual footprint."""
    A, X = f.A, f.X
    cells = {z * A + i for z in range(f.Z) for i, k in enumerate(f.kind[z]) if k in STAIRS and f.made[z][i]}

    def near(n):
        z, i = divmod(n, A)
        y, x = divmod(i, X)
        for dx, dy in SIDE8:
            if 0 <= x + dx < X and 0 <= y + dy < f.Y:
                yield n + dy * X + dx
        k = f.kind[z][i]
        if k in (UP, UPDOWN) and z + 1 < f.Z and f.kind[z + 1][i] in (DOWN, UPDOWN):
            yield n + A
        if k in (DOWN, UPDOWN) and z and f.kind[z - 1][i] in (UP, UPDOWN):
            yield n - A
    out = []
    for g in groups(cells, near):
        lev = defaultdict(list)
        for n in g:
            x, y, z = f.xyz(n)
            lev[z].append((x, y))
        if len(lev) < 2:
            continue
        foot = Counter()
        for ps in lev.values():
            xs, ys = [p[0] for p in ps], [p[1] for p in ps]
            foot[max(xs) - min(xs) + 1, max(ys) - min(ys) + 1, len(ps)] += 1
        (w, h, n), _ = foot.most_common(1)[0]
        xs, ys = sorted(f.xyz(m)[0] for m in g), sorted(f.xyz(m)[1] for m in g)
        out.append({"levels": len(lev), "z": [min(lev), max(lev)], "foot": f"{w}x{h}" + ("" if n == w * h else f", {n} of its tiles stairs"),
                    "tiles": len(g), "x": xs[len(xs) // 2], "y": ys[len(ys) // 2]})
    out.sort(key=lambda s: -s["levels"] * min(9, s["tiles"] / s["levels"]))
    return out


def main_stair(s: list[dict]) -> dict | None:
    return s[0] if s else None


def spread(v: list) -> dict | None:
    if not v:
        return None
    v = sorted(v)
    return {"n": len(v), "least": v[0], "middle": v[len(v) // 2], "most": v[-1]}


def rooms_and_ways(f: Fort) -> tuple[list[dict], Counter]:
    """Level by level: the dug and built floors under a roof, split at doors into ways (long and at most 5 wide)
    and rooms. -> (rooms, corridor width -> tiles)."""
    X, A = f.X, f.A
    rooms, widths = [], Counter()
    split = {n for r in f.b.values() if r["type"] in ("Door", "Floodgate", "Hatch") for n in f.tiles(r)}
    for z in range(f.Z):
        mz, kz, sz = f.made[z], f.kind[z], f.st[z]
        cells = {i for i in range(A) if mz[i] and kz[i] in WALKABLE and not sz[i] & OUTSIDE and z * A + i not in split}
        if not cells:
            continue
        run_h, run_v = {}, {}
        for i in sorted(cells):
            if i % X == 0 or i - 1 not in cells:
                j = i
                while j in cells and (j == i or j % X):
                    j += 1
                for k in range(i, j):
                    run_h[k] = j - i
            if i - X not in cells:
                j = i
                while j in cells:
                    j += X
                for k in range(i, j, X):
                    run_v[k] = (j - i) // X
        way = {i for i in cells if (m := min(run_h[i], run_v[i])) <= 5 and max(run_h[i], run_v[i]) >= max(8, 4 * m)}
        for i in way:
            widths[min(run_h[i], run_v[i])] += 1

        def near(i):
            if i % X:
                yield i - 1
            if (i + 1) % X:
                yield i + 1
            yield i - X
            yield i + X
        for g in groups({i for i in cells - way if kz[i] not in STAIRS}, near):
            if len(g) < 4:
                continue
            xs, ys = [i % X for i in g], [i // X for i in g]
            w, h = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
            c = Counter()
            for i in g:
                for r in f.areas.get(z * A + i, ()):
                    c[r.get("sub") or "Stockpile"] += 1
                for r in f.at.get(z * A + i, ()):
                    c[r["type"]] += 1
            rooms.append({"z": z, "x": min(xs), "y": min(ys), "w": w, "h": h, "tiles": len(g), "use": [k for k, _ in c.most_common(3)],
                          "shape": "rectangle" if len(g) >= 0.97 * w * h else
                          "round or cut corners" if 0.7 * w * h <= len(g) and abs(w - h) <= 2 else "other",
                          "smooth": round(sum(1 for i in g if f.special[f.tt[z][i]] == "SMOOTH") / len(g), 2)})
    return rooms, widths


def symmetry(f: Fort) -> list[dict]:
    """Levels whose dug floor is its own mirror image: the share that fits about the best axis."""
    out = []
    for z in range(f.Z):
        cells = {(i % f.X, i // f.X) for i in range(f.A) if f.made[z][i] and f.kind[z][i] != WALL and not f.st[z][i] & OUTSIDE}
        if len(cells) < 80:
            continue
        row = {"z": z, "tiles": len(cells)}
        for name, a in (("mirrored left-right", 0), ("mirrored top-bottom", 1)):
            mid = sum(c[a] for c in cells) * 2 // len(cells)
            best = 0.0
            for s in range(mid - 6, mid + 7):
                same = sum(1 for x, y in cells if ((s - x, y) if a == 0 else (x, s - y)) in cells)
                best = max(best, same / len(cells))
            row[name] = round(best, 2)
        out.append(row)
    return sorted(out, key=lambda r: -max(r["mirrored left-right"], r["mirrored top-bottom"]))


def ground(f: Fort) -> list[int]:
    """For each column the level of the natural ground's top (-1: none)."""
    out = [-1] * f.A
    left = set(range(f.A))
    for z in range(f.Z - 1, -1, -1):
        for i in list(left):
            if f.kind[z][i] in (WALL, FLOOR, RAMP, FORT, UP, DOWN, UPDOWN) and f.tmat[f.tt[z][i]] != "CONSTRUCTION" \
                    or f.lq[z][i] & 7:
                out[i] = z
                left.discard(i)
        if not left:
            break
    return out


def gates_in(f: Fort, w: Walk, edge: dict) -> list[dict]:
    """Where the way goes from under the sky into what was dug or built."""
    cells = {n for n in edge if not f.st[n // f.A][n % f.A] & OUTSIDE
             and any(f.st[m // f.A][m % f.A] & OUTSIDE and m in edge for m in w.steps(n))
             and any(f.made[k // f.A][k % f.A] for k in [n, *w.steps(n)])}

    def near(n):
        x, y, z = f.xyz(n)
        return [f.n(x + dx, y + dy, z + dz) for dz in (-1, 0, 1) for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                if f.ok(x + dx, y + dy, z + dz)]
    out = []
    for g in groups(cells, near):
        x, y, z = f.xyz(g[len(g) // 2])
        c = Counter(r.get("sub") or r["type"] for r in f.b.values() if abs(r["z"] - z) <= 1 and abs(r["cx"] - x) <= 12
                    and abs(r["cy"] - y) <= 12 and (r["type"] in ("Bridge", "Door", "Hatch", "Floodgate")
                                                    or r.get("sub") in ("CageTrap", "WeaponTrap", "StoneFallTrap")))
        out.append({"at": [x, y, z], "tiles": len(g), "steps_from_edge": min(edge[n] for n in g), "guards": dict(c)})
    return sorted(out, key=lambda e: e["steps_from_edge"])


def depots(f: Fort, w: Walk) -> list[dict]:
    out = []
    for r in f.b.values():
        if r["type"] != "TradeDepot":
            continue
        s = f.st[r["z"]][r["cy"] * f.X + r["cx"]]

        def clear(x, y, z):
            """Three wide about x, y."""
            return all(f.ok(a, b, z) and (w.w[z][b * f.X + a] or f.kind[z][b * f.X + a] == RTOP)
                       for a in range(x - 1, x + 2) for b in range(y - 1, y + 2))
        start, seen, q, way = (r["cx"], r["cy"], r["z"]), set(), deque(), None
        q.append((start, 0))
        seen.add(start)
        while q:
            (x, y, z), d = q.popleft()
            if x in (1, f.X - 2) or y in (1, f.Y - 2):
                way = d
                break
            k = f.kind[z][y * f.X + x]
            for dx, dy in SIDE4:
                for dz in (0, 1) if k == RAMP else (0, -1) if k == RTOP else (0,):
                    p = (x + dx, y + dy, z + dz)
                    if p not in seen and clear(*p):
                        seen.add(p)
                        q.append((p, d + 1))
        out.append({"at": [r["cx"], r["cy"], r["z"]], "under_a_roof": not s & OUTSIDE, "wagon_way_to_the_edge": way})
    return out


def study(f: Fort) -> dict:
    A = f.A
    w = Walk(f)
    edge = w.from_edge()
    works = Works(f, edge)
    sh = shafts(f)
    rooms, widths = rooms_and_ways(f)
    g = ground(f)
    heights = sorted(v for v in g if v >= 0)
    made = Counter()
    by_mat, high, in_cavern = Counter(), Counter(), 0
    for c in f.d.get("constructions") or []:
        x, y, z = c[:3]
        if f.ok(x, y, z):
            by_mat[f.legend[c[3]] if c[3] < len(f.legend) else ""] += 1
            in_cavern += 1 if f.st[z][y * f.X + x] & FEAT_GLOBAL else 0
            if g[y * f.X + x] >= 0 and z > g[y * f.X + x]:
                high[z] += 1
    for z in range(f.Z):
        for i, m in enumerate(f.made[z]):
            if m and f.kind[z][i] != WALL:
                made["levels below the ground: " + ("0-4" if (d := g[i] - z) < 5 else "5-19" if d < 20 else "20-49" if d < 50 else "50 or more")] += 1
    piles = [r for r in f.b.values() if r["type"] == "Stockpile"]
    pile_at = defaultdict(set)
    for r in piles:
        for n in f.tiles(r):
            pile_at[n] |= set(r.get("groups") or ["?"])
    far, fit = defaultdict(list), defaultdict(list)
    shops = [r for r in f.b.values() if r["type"] in ("Workshop", "Furnace")]
    for r in shops:
        starts = [n for n in f.tiles(r) if w.w[n // A][n % A]]
        kind = r.get("sub") or r["type"]
        hit = w.nearest(starts, lambda n: n in pile_at) if starts else None
        if hit:
            far[kind].append(hit[0])
        want = FEEDS.get(kind)
        hit = w.nearest(starts, lambda n: want in pile_at.get(n, ())) if starts and want else None
        if hit:
            fit[kind].append(hit[0])
    near_magma = set()
    for b in works.bodies:
        if b["liquid"] == "magma" and b["natural"]:
            for n in b["cells"]:
                x, y, z = f.xyz(n)
                near_magma.add((x // 8, y // 8, z))
    beside_magma = sum(1 for z in range(f.Z) for i, m in enumerate(f.made[z]) if m
                       and any((i % f.X // 8 + a, i // f.X // 8 + b, z) in near_magma for a in (-1, 0, 1) for b in (-1, 0, 1)))
    main = main_stair(sh)
    big = sorted(rooms, key=lambda r: -r["tiles"])
    named = defaultdict(list)
    for r in f.b.values():
        if r["type"] == "Civzone":
            named[r.get("sub") or "?"].append(f"{r['x2'] - r['x1'] + 1}x{r['y2'] - r['y1'] + 1}")
    pos = {}
    if main:
        pos = {"from_the_middle_of_the_map": [main["x"] - f.X // 2, main["y"] - f.Y // 2],
               "ground_there": g[main["y"] * f.X + main["x"]]}
    return {
        "fort": {k: f.meta.get(k) for k in ("save_dir", "fort", "fort_english", "world", "date", "citizens", "adults", "age",
                                            "wealth", "excavated", "artifacts", "saved_by", "size")},
        "not_read": f.d.get("errors") or {}, "bits_wrong": f.meta.get("bits_wrong"),
        "ground": {"lowest": heights[0], "middle": heights[len(heights) // 2], "highest": heights[-1]} if heights else None,
        "systems": [{k: v for k, v in s.items() if k != "ways"} for s in works.systems],
        "obsidian_casting": works.casting(),
        "machines": sorted(works.machines.values(), key=lambda m: -sum(m["parts"].values())),
        "pump_stacks": [{"pumps": len(c), "z": [works.pump[c[0]]["z"], works.pump[c[-1]]["z"]]} for c in works.stacks],
        "levers": [{"id": r["id"], "name": r.get("name"), "at": [r["cx"], r["cy"], r["z"]], "kind": r.get("sub"),
                    "works": dict(Counter((f.b[t].get("sub") or f.b[t]["type"]) if t in f.b else "gone" for t in r.get("targets") or []))}
                   for r in f.b.values() if r["type"] == "Trap" and r.get("sub") in ("Lever", "PressurePlate")],
        "stairs": {"main": dict(main, **pos) if main else None, "shafts": len(sh), "others": sh[1:9]},
        "entrances": gates_in(f, w, edge)[:20], "depots": depots(f, w),
        "rooms": {"n": len(rooms), "tiles": spread([r["tiles"] for r in rooms]), "shapes": dict(Counter(r["shape"] for r in rooms)),
                  "sizes": [[k, n] for k, n in Counter(f"{min(r['w'], r['h'])}x{max(r['w'], r['h'])}" for r in rooms).most_common(12)],
                  "largest": big[:12]},
        "zones": {k: [len(v), [s for s, _ in Counter(v).most_common(4)]] for k, v in sorted(named.items(), key=lambda kv: -len(kv[1]))},
        "corridor_width_tiles": {str(k): v for k, v in sorted(widths.items())},
        "shop_to_nearest_pile": {k: spread(v) for k, v in far.items()},
        "shop_to_fitting_pile": {k: spread(v) for k, v in fit.items()},
        "buildings": dict(Counter(r.get("sub") if r["type"] in ("Workshop", "Furnace", "Trap") else r["type"] for r in f.b.values()).most_common()),
        "symmetry": symmetry(f)[:8], "dug": dict(made),
        "built": {"tiles": sum(by_mat.values()), "materials": by_mat.most_common(8), "above_the_ground": sum(high.values()),
                  "levels_above": [min(high), max(high)] if high else None, "in_caverns": in_cavern},
        "dug_beside_natural_magma": beside_magma,
        "tracks": sum(1 for z in range(f.Z) for t in f.tt[z] if f.special[t] == "TRACK"),
        "routes": f.d.get("routes") or [], "engraved": len(f.d.get("engravings") or []),
        "squads": f.d.get("squads") or [], "locations": f.d.get("locations") or [],
        "burrows": [{"name": b.get("name"), "blocks": len(b.get("blocks") or [])} for b in f.d.get("burrows") or []],
    }


def report(s: dict) -> str:
    m = s["fort"]
    d = m.get("date") or {}
    out = [f"# {m.get('fort_english') or m.get('fort') or m.get('save_dir')}", "",
           f"Save {m.get('save_dir')}, year {d.get('year')}; {m.get('citizens')} citizens; wealth "
           f"{(m.get('wealth') or {}).get('total')}; map {(m.get('size') or {}).get('x')}x{(m.get('size') or {}).get('y')}, "
           f"{(m.get('size') or {}).get('z')} levels; ground {s['ground']}", "", "## The works (as they look from the map)", ""]
    for x in s["systems"][:25]:
        out += [f"### {x['n']}. {' and '.join(x['liquids'])}: {', '.join(x['looks_like']) or 'gates or pumps'}", "", "```", *x["text"][:40], "```", ""]
    if len(s["systems"]) > 25:
        out += [f"({len(s['systems']) - 25} smaller ones in study.json)", ""]
    if not s["systems"]:
        out += ["None found.", ""]
    if s["obsidian_casting"]:
        out += ["Water and magma can both be let out over the same tiles (looks like obsidian casting): "
                + "; ".join(f"{c['tiles']} tiles at {c['at']}" for c in s["obsidian_casting"][:6]), ""]
    out += ["## Machines", ""]
    out += [f"- {x['parts']}, z {x['z'][0]}-{x['z'][1]}, power {x['power']} of {x['need']}, {'running' if x['running'] else 'standing'}"
            for x in s["machines"][:15]] or ["None."]
    out += ["", "## Layout", ""]
    for title, key in (("Stairs", "stairs"), ("Entrances", "entrances"), ("Trade depots", "depots"), ("Rooms", "rooms"), ("Zones", "zones"),
                       ("Corridor widths (width: tiles)", "corridor_width_tiles"), ("Workshop to the nearest pile, steps", "shop_to_nearest_pile"),
                       ("Workshop to a pile of what it takes, steps", "shop_to_fitting_pile"), ("Symmetry (share that fits, by level)", "symmetry"),
                       ("Dug floor by depth", "dug"), ("Built", "built"), ("Tiles dug or built within some 8-16 tiles of natural magma", "dug_beside_natural_magma"),
                       ("Minecart track tiles", "tracks"), ("Levers and plates", "levers"), ("Buildings", "buildings"), ("Locations", "locations"),
                       ("Could not be read", "not_read")):
        v = s[key]
        if isinstance(v, list):
            out += [f"**{title}** ({len(v)}):", *[f"- {json.dumps(x, ensure_ascii=False)}" for x in v[:20]], ""]
        elif key in ("stairs", "rooms"):
            out += [f"**{title}:**", *[f"- {k}: {json.dumps(x, ensure_ascii=False)}" for k, x in v.items()], ""]
        else:
            out += [f"**{title}:** {json.dumps(v, ensure_ascii=False)}", ""]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="study_forts.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--no-pictures", action="store_true")
    a = ap.parse_args(argv)
    for p in map(Path, a.files):
        f = Fort.load(p)
        folder = Path(a.out_dir) / p.name.removesuffix(".json.gz")
        folder.mkdir(parents=True, exist_ok=True)
        s = study(f)
        (folder / "study.json").write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
        (folder / "report.md").write_text(report(s), encoding="utf-8")
        if not a.no_pictures:
            draw_all(f, folder)
        print(f"{p.name}: {len(s['systems'])} works, {s['rooms']['n']} rooms -> {folder}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
