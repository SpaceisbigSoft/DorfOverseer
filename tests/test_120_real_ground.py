from __future__ import annotations
import sys
import tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from itertools import groupby

import study_forts as SF
from embark_world import Embark
from pack_ground import load, pack, save

X, Y, Z = 48, 48, 20
SURFACE = 18
SKY = SF.OUTSIDE | SF.LIGHT
ROCK = SF.SUBT | SF.HIDDEN
CAVERN = ROCK | SF.FEAT_GLOBAL
TILES = {
    "air": ("EMPTY", "AIR", SKY, 0, 0),
    "stone": ("WALL", "STONE", ROCK, 0, 2),
    "soil": ("WALL", "SOIL", ROCK, 0, 1),
    "grass": ("FLOOR", "GRASS_LIGHT", SKY, 0, 1),
    "sand": ("FLOOR", "SOIL", SKY, 0, 3),
    "trunk": ("WALL", "TREE", SF.LIGHT, 0, 0),
    "branch": ("BRANCH", "TREE", SKY, 0, 0),
    "brook": ("BROOK_TOP", "BROOK", SKY, 0, 0),
    "brookbed": ("BROOK_BED", "BROOK", 0, 7, 0),
    "cave": ("EMPTY", "AIR", CAVERN, 0, 0),
    "cavefloor": ("FLOOR", "STONE", CAVERN, 0, 2),
    "lake": ("EMPTY", "AIR", CAVERN, 7, 0),
    "lakebed": ("FLOOR", "STONE", CAVERN, 7, 2),
    "dugfloor": ("FLOOR", "STONE", SF.SUBT, 0, 2),
    "dugup": ("STAIR_UP", "STONE", SF.SUBT, 0, 2),
    "dugdown": ("STAIR_DOWN", "STONE", SF.SUBT, 0, 2),
    "cwall": ("WALL", "CONSTRUCTION", SF.SUBT, 0, 2),
}


def rle(values):
    runs = [(value, sum(1 for _ in group)) for value, group in groupby(values)]
    if len(runs) == 1:
        return runs[0][0]
    return [item for run in runs for item in run]


def small_fort():
    ids = {name: i for i, name in enumerate(TILES, 1)}
    tiletypes = {str(ids[k]): [k, shape, mat, "NORMAL", "--------"] for k, (shape, mat, _, _, _) in TILES.items()}
    cell = {k: (ids[k], flags, liquid, mat) for k, (_, _, flags, liquid, mat) in TILES.items()}

    changes = {}
    for y in range(3, 9):
        for x in range(3, 9):
            wet = 5 <= x <= 6 and 5 <= y <= 6
            changes[x, y, 3] = "lakebed" if wet else "cavefloor"
            changes[x, y, 4] = "lake" if wet else "cave"
    for y in range(24, 36):
        changes[5, y, SURFACE] = "brook"
        changes[5, y, SURFACE - 1] = "brookbed"
    for y in range(9, 13):
        for x in range(8, 12):
            changes[x, y, 11] = "dugfloor"
    changes.update({
        (7, 7, 18): "trunk", (7, 7, 19): "trunk", (8, 7, 19): "branch",
        (8, 9, 11): "dugup", (8, 9, 12): "dugdown", (11, 12, 11): "cwall",
        (6, 7, SURFACE): "sand",
    })

    blocks = []
    for z in range(Z):
        if z > SURFACE:
            default = "air"
        elif z == SURFACE:
            default = "grass"
        elif z >= SURFACE - 2:
            default = "soil"
        else:
            default = "stone"
        for by in range(0, Y, 16):
            for bx in range(0, X, 16):
                tiles = [cell[changes.get((x, y, z), default)]
                         for y in range(by, by + 16) for x in range(bx, bx + 16)]
                tt, st, lq, mat = map(rle, zip(*tiles))
                glob = 7 if (bx, by) == (0, 0) and z in (3, 4) else -1
                blocks.append([bx, by, z, tt, st, lq, mat, 0, 0, -1, glob])

    return SF.Fort({
        "format": 1, "meta": {"size": {"x": X, "y": Y, "z": Z}, "tiletypes": tiletypes},
        "legend": ["CLAY_LOAM", "DIORITE", "SAND_TAN"], "blocks": blocks,
        "buildings": [{"id": 1, "type": "Bed", "x1": 9, "y1": 10, "x2": 9, "y2": 10, "z": 11}],
        "features": [{"glob": 7, "layer": "Cavern2"}],
    })


@test("Packed ground round-trips through gzip and the Lua map")
def real_ground():
    packed = pack(small_fort(), "small")
    assert packed["wagon"] == [24, 24]
    assert packed["deep"][3:5] == [1, 1]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "small.embark.json.gz"
        save(packed, path)
        assert load(path) == packed
        e = Embark(path)
    w = e.W
    assert (w.X, w.Y, w.Z) == (X, Y, Z)
    assert w.sandy and w.BIOME == "FOREST_TEMPERATE_BROADLEAF"

    cases = [
        ((24, 24, 19), "EMPTY", "AIR", 0, False),
        ((24, 24, 18), "FLOOR", "GRASS_LIGHT", 0, False),
        ((6, 7, 18), "FLOOR", "SOIL", 0, False),
        ((24, 24, 17), "WALL", "SOIL", 0, True),
        ((24, 24, 16), "WALL", "SOIL", 0, True),
        ((24, 24, 15), "WALL", "STONE", 0, True),
        ((7, 7, 18), "WALL", "TREE", 0, False),
        ((8, 7, 19), "BRANCH", "TREE", 0, False),
        ((5, 25, 18), "BROOK_TOP", "BROOK", 0, False),
        ((5, 25, 17), "BROOK_BED", "BROOK", 7, False),
        ((3, 3, 3), "FLOOR", "STONE", 0, True),
        ((3, 3, 4), "EMPTY", "AIR", 0, True),
        ((5, 5, 3), "FLOOR", "STONE", 7, True),
        ((5, 5, 4), "EMPTY", "AIR", 7, True),
        ((9, 10, 11), "FLOOR", "STONE", 0, False),
        ((8, 9, 11), "STAIR_UP", "STONE", 0, False),
        ((8, 9, 12), "STAIR_DOWN", "STONE", 0, False),
        ((11, 12, 11), "WALL", "CONSTRUCTION", 0, False),
    ]
    for pos, shape, mat, water, hidden in cases:
        tile = w.peek(*pos)
        assert (tile.shape, tile.mat, tile.water or 0, bool(tile.hidden)) == (shape, mat, water, hidden), pos

    assert w.col(7, 7).h == SURFACE and w.col(7, 7).top == "tree"
    assert w.col(5, 25).top == "brook"
    assert w.trees == 1
    assert e.g.dfhack.maps.getTileBlock(5, 5, 3).layer_depth == 1
    bed, = [b for b in w.buildings.values() if b.kind_ == "Bed"]
    assert bed.built_ and (bed.x1, bed.y1, bed.z) == (9, 10, 11)
    assert w.peek(9, 10, 11).bocc == e.g.df.tile_building_occ.Passable

    spots = {(u.pos.x, u.pos.y, u.pos.z) for u in w.units.values()}
    assert len(spots) == 7
    for x, y, z in spots:
        assert z == w.col(x, y).h and w.group(x, y, z) != 0
    assert w.home() != 0


@test("The bridge founds and digs a safe stair on packed ground")
def real_found_fort():
    e = Embark(pack(small_fort(), "small"))
    r = e.act("found_fort", wide=True)
    assert r["ok"], r
    shapes = {"u": "STAIR_UP", "j": "STAIR_DOWN", "i": "STAIR_UPDOWN"}
    stairs = [(t.x, t.y, t.z, shapes[t.digkey]) for t in e.W.marked().values() if t.digkey in shapes]
    assert stairs
    assert e.danger() == []
    assert e.work() > 0
    assert any(e.W.peek(x, y, z).shape == shape for x, y, z, shape in stairs)


@test("The made-up flat embark still founds")
def flat_found_fort():
    r = Embark("flat").act("found_fort", wide=True)
    assert r["ok"], r


if __name__ == "__main__":
    sys.exit(finish())
