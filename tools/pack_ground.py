"""Pack the tiles and surface of a study_save export for the offline bench."""

from __future__ import annotations

import argparse
import base64
import gzip
import json
import lzma
import zlib
from collections import Counter
from pathlib import Path

import study_forts as SF

CODES = (
    "air branch trunk grass sand bare ice ramp ramptop brook brookbed frozen water poolbed sea seabed "
    "pipe soil stone icewall ore lava warm wetsoil wetstone hvsoil hvstone cavefloor cave lake lakebed msea "
    "dugfloor dugsoil dugup dugdown dugupdown dugramp dugramptop dugopen "
    "cwall cfloor cstairs cramp cfort cwallo cflooro cstairso crampo cforto "
    "smoothwall fort seenstone seensoil shade caveramp"
).split()
CODE = {name: i for i, name in enumerate(CODES)}
FLAGS = SF.HIDDEN | SF.LIGHT | SF.SUBT | SF.OUTSIDE | SF.AQUIFER | SF.FEAT_LOCAL | SF.FEAT_GLOBAL
STAIRS = {SF.UP: "dugup", SF.DOWN: "dugdown", SF.UPDOWN: "dugupdown"}
BUILT = {SF.WALL: "cwall", SF.FORT: "cfort", SF.RAMP: "cramp", SF.RTOP: "cramp"}
GROUND_SKIP = {CODE[name] for name in (
    "air", "branch", "ramptop", "water", "cwallo", "cflooro", "cstairso", "crampo", "cforto",
)}
WAGON_TILES = {CODE[name] for name in ("grass", "bare", "sand")}
LAYERS = {"cavern1": 0, "cavern2": 1, "cavern3": 2, "magmasea": 3, "underworld": 3}


def _record(fort, tile, flags, liquid, sand):
    shape, material = fort.shape[tile], fort.tmat[tile]
    kind = fort.kinds[tile]
    outside = bool(flags & SF.OUTSIDE)
    feature = bool(flags & SF.FEAT_GLOBAL)
    hidden = bool(flags & SF.HIDDEN)

    if liquid == 2:
        return "msea" if feature else "pipe"
    if liquid == 1:
        if feature:
            return "lakebed" if kind == SF.FLOOR else "lake"
        if material == "BROOK":
            return "brook" if shape == "BROOK_TOP" else "brookbed"
        return "poolbed" if material == "POOL" and kind == SF.FLOOR else "water"
    if flags & SF.AQUIFER and kind == SF.WALL:
        return "wetsoil" if material == "SOIL" else "wetstone"
    if material == "TREE":
        return "trunk" if shape == "WALL" else "branch"
    if feature and kind != SF.WALL:
        if kind == SF.FLOOR:
            return "cavefloor"
        return "caveramp" if kind == SF.RAMP else "cave"
    if material == "CONSTRUCTION":
        name = "cstairs" if kind in STAIRS else BUILT.get(kind, "cfloor")
        return name + "o" if outside else name
    if kind in STAIRS:
        return STAIRS[kind]
    if kind == SF.RAMP:
        return "ramp" if outside else "dugramp"
    if kind == SF.RTOP:
        return "ramptop" if outside else "dugramptop"
    if shape == "BROOK_TOP" and material == "BROOK":
        return "brook"
    if kind == SF.OPEN:
        return "air" if outside else "dugopen"
    if kind == SF.FLOOR:
        if outside and material == "SOIL":
            return "sand" if sand else "grass"
        if outside and material == "STONE":
            return "bare"
        if outside or material.startswith("GRASS_") or material == "PLANT":
            return "grass"
        if not flags & SF.SUBT:
            return "shade"
        return "dugsoil" if material == "SOIL" else "dugfloor"
    if kind == SF.FORT:
        return "fort"
    if kind == SF.WALL:
        if material == "FROZEN_LIQUID":
            return "icewall"
        if material == "MINERAL":
            return "ore"
        if material == "LAVA_STONE":
            return "lava"
        if fort.special[tile] == "SMOOTH":
            return "smoothwall"
        if material == "SOIL":
            return "soil" if hidden else "seensoil"
        return "stone" if hidden else "seenstone"
    return "dugfloor" if kind in SF.WALKABLE else "air"


def _mark_warm(planes, x, y):
    stone = {CODE["stone"], CODE["seenstone"]}
    warm = CODE["warm"]
    magma = (bytes([CODE["pipe"]]), bytes([CODE["msea"]]))
    for z, plane in enumerate(planes):
        vertical = planes[max(0, z - 1):z] + planes[z + 1:z + 2]
        for token in magma:
            i = plane.find(token)
            while i >= 0:
                for other in vertical:
                    if other[i] in stone:
                        other[i] = warm
                row, col = divmod(i, x)
                left, right = max(0, col - 1), min(x, col + 2)
                for j in range(max(0, row - 1), min(y, row + 2)):
                    for k in range(j * x + left, j * x + right):
                        if plane[k] in stone:
                            plane[k] = warm
                i = plane.find(token, i + 1)


def _ground(planes, area):
    trunk = CODE["trunk"]
    top = len(planes) - 1
    level = bytearray(area)
    for i in range(area):
        z = top
        while z > 0 and planes[z][i] in GROUND_SKIP:
            z -= 1
        if planes[z][i] == trunk:
            while z > 0 and planes[z - 1][i] == trunk:
                z -= 1
        level[i] = z
    return level


def _deep(fort):
    layers = {
        f["glob"]: LAYERS.get("".join(str(f.get("layer", "")).split()).casefold(), -1)
        for f in fort.d.get("features") or [] if f.get("glob", -1) >= 0
    }
    counts = [Counter() for _ in range(fort.Z)]
    for (_, _, z), (_, glob) in fort.block_feature.items():
        if glob >= 0:
            counts[z][glob] += 1
    return [layers.get(level.most_common(1)[0][0], -1) if level else -1 for level in counts]


def _wagon(buildings, planes, ground, x, y):
    for kind in ("Wagon", "TradeDepot"):
        for b in buildings:
            if b["kind"] == kind:
                return [(b["x1"] + b["x2"]) // 2, (b["y1"] + b["y2"]) // 2]

    cx, cy = x // 2, y // 2
    best, distance = [cx, cy], None
    for i, z in enumerate(ground):
        if planes[z][i] in WAGON_TILES:
            dy, dx = divmod(i, x)
            d = (dx - cx) ** 2 + (dy - cy) ** 2
            if distance is None or d < distance:
                best, distance = [dx, dy], d
    return best


def _encoded(raw):
    return base64.b64encode(zlib.compress(raw)).decode("ascii")


def pack(fort: SF.Fort, name) -> dict:
    x, y, z = fort.X, fort.Y, fort.Z
    if not 1 <= z <= 256:
        raise ValueError("packed ground heights require 1 to 256 levels")
    soil = [material == "SOIL" for material in fort.tmat]
    sand_ids = {i for i, token in enumerate(fort.legend) if "SAND" in token.upper()}

    cache = {}
    planes = []
    sandy = False
    for types, statics, liquids, materials in zip(fort.tt, fort.st, fort.lq, fort.mat):
        plane = bytearray(fort.A)
        for i, (tile, flags, q, material) in enumerate(zip(types, statics, liquids, materials)):
            liquid = (2 if q & SF.MAGMA else 1) if (q & 7) >= 4 else 0
            sand = soil[tile] and material in sand_ids
            sandy = sandy or sand
            key = (tile, flags & FLAGS, liquid, sand)
            code = cache.get(key)
            if code is None:
                code = cache[key] = CODE[_record(fort, *key)]
            plane[i] = code
        planes.append(plane)
    _mark_warm(planes, x, y)
    ground = _ground(planes, fort.A)
    buildings = []
    for b in fort.b.values():
        row = {"kind": b["type"], **{k: b[k] for k in ("x1", "y1", "x2", "y2", "z")}}
        if "sub" in b:
            row["sub"] = b["sub"]
        buildings.append(row)
    beds = Counter(b["z"] for b in buildings if b["kind"] == "Bed")
    home = None
    if sum(beds.values()) >= 7:                  # an old fort: its dwarves are where most of them sleep
        z_home = max(beds, key=lambda k: (beds[k], k))
        on = sorted((b["x1"], b["y1"]) for b in buildings if b["kind"] == "Bed" and b["z"] == z_home)
        hx, hy = on[len(on) // 2]
        steps = {CODE[k] for k in ("dugup", "dugdown", "dugupdown", "cstairs")}      # (the builder looks for stairs near the dwarves)

        def run(i):                              # (levels in one piece through this tile: the main stair, not a cellar's)
            up, down = z_home, z_home
            while up + 1 < z and planes[up + 1][i] in steps:
                up += 1
            while down > 0 and planes[down - 1][i] in steps:
                down -= 1
            return up - down
        near = [(-run(i), abs(i % x - hx) + abs(i // x - hy), i % x, i // x) for i, c in enumerate(planes[z_home]) if c in steps]
        home = [*(min(near)[2:] if near else (hx, hy)), z_home]
    return {
        "format": 1, "name": name, "x": x, "y": y, "z": z, "codes": list(CODES),
        "planes": "xz:" + base64.b64encode(lzma.compress(b"".join(planes), preset=6)).decode("ascii"), "deep": _deep(fort), "sand": sandy, "biome": None,
        "wagon": _wagon(buildings, planes, ground, x, y), "buildings": buildings,
        "home": home, "ground": _encoded(ground), "info": {},
    }


def save(d, path):
    raw = json.dumps(d, separators=(",", ":")).encode("utf-8")
    Path(path).write_bytes(gzip.compress(raw, mtime=0))


def load(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--name")
    args = parser.parse_args()
    fort = SF.Fort.load(args.export)
    name = args.name if args.name is not None else fort.meta.get("fort_english") or args.export.name.removesuffix(".json.gz")
    save(pack(fort, name), args.out)


if __name__ == "__main__":
    main()
