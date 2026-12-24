r"""(0.109 u4) The ground as it was before a fort: the digging, building and water taken off a study export
(tools/study_save.py), to have varied REAL ground to try lua/ai-builder-stairsite.lua on: does it offer several
good and different sites, and turn none away for a bad reason? It is not there to compare with where the player
dug: his forts show what is possible, not what is right (his words, 23 Dec). Plain Python, no game.

    python study_ground.py fort.json.gz out.ground.json.gz

A map becomes seven numbers a tile column (Ground.PLANES), which is all the survey reads:
  h      the ground's level (its floor; for water and magma the surface)
  k      0 grass, 1 bare rock, 2 slope (ramp), 3 tree, 4 brook, 5 river, 6 pool, 7 magma, 8 other
  soil   levels of soil under the floor
  dry    solid dry levels under the floor (60: no end seen)      end  what ends them (ENDS)
  group  walking area (0: nobody can stand there)
  sure   1 read as it stands, 0 guessed (dug or built there: filled in from round about)

What is a guess: the height under the works (the mean of the untouched ground round them, spread inwards),
trees felled (gone), and where the wagon stood (nobody saved it: `middle`, the middle of the map). Rock dug
out is put back as rock.
"""

from __future__ import annotations

import base64
import gzip
import json
import sys
import zlib
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import study_forts as SF  # noqa: E402

GRASS, BARE, SLOPE, TREE, BROOK, RIVER, POOL, MAGMA, OTHER = range(9)
ENDS = ("", "aquifer", "liquid", "cavern", "warm", "end")
DEEPEST = 60
PIT, HOLE = 23, 5


class Ground:
    PLANES = ("h", "k", "soil", "dry", "end", "group", "sure")

    def __init__(self, X, Y, planes, info=None):
        self.X, self.Y, self.info = X, Y, info or {}
        for k in self.PLANES:
            setattr(self, k, planes[k])

    def save(self, path) -> None:
        d = {"x": self.X, "y": self.Y, "info": self.info,
             **{k: base64.b64encode(zlib.compress(bytes(getattr(self, k)), 9)).decode() for k in self.PLANES}}
        Path(path).write_bytes(gzip.compress(json.dumps(d).encode(), 9, mtime=0))

    @classmethod
    def load(cls, path) -> "Ground":
        d = json.loads(gzip.decompress(Path(path).read_bytes()))
        return cls(d["x"], d["y"], {k: zlib.decompress(base64.b64decode(d[k])) for k in cls.PLANES}, d["info"])


def _pipe(f: SF.Fort) -> tuple[set, int]:
    """The volcano's pipe near its top: open to the sky before anything was built over it."""
    feats = {x.get("loc"): x.get("kind") for x in f.d.get("features") or [] if x.get("glob", -1) < 0}
    top, wide = {}, Counter()
    for z in range(f.Z):
        for i, q in enumerate(f.lq[z]):
            if q & 7 and q & SF.MAGMA and f.st[z][i] & SF.FEAT_LOCAL:
                loc = f.block_feature.get((i % f.X // 16, i // f.X // 16, z), (-1, -1))[0]
                if feats.get(loc) == "volcano":
                    top[i] = z
                    wide[z] += 1
    # (its surface: a few tiles pumped higher since don't count)
    level = max((z for z, n in wide.items() if 2 * n >= max(wide.values())), default=0)
    return {i for i, z in top.items() if z >= level - 6}, level


def original(f: SF.Fort) -> Ground:
    X, Y, A = f.X, f.Y, f.A

    def beside(i, sides=SF.SIDE4, far=1):
        for dx, dy in sides:
            if 0 <= i % X + dx * far < X and 0 <= i + dy * far * X < A:
                yield i + dx * far + dy * far * X
    h, k, sure = [0] * A, [OTHER] * A, bytearray(b"\1" * A)
    natural = {"SOIL": BARE, "STONE": BARE, "MINERAL": BARE, "LAVA_STONE": BARE, "ASHES": GRASS, "PLANT": GRASS,
               "FIRE": GRASS, "CAMPFIRE": GRASS}
    pipe, level = _pipe(f)
    for i in range(A):
        if i in pipe:
            h[i], k[i] = level, MAGMA
            continue
        z = f.Z - 1
        tree = touched = False
        while z > 0:
            t = f.tt[z][i]
            kind, m = f.kinds[t], f.tmat[t]
            if m == "CONSTRUCTION" or f.made[z][i]:
                touched = True
            if f.lq[z][i] & 7 or m in ("RIVER", "BROOK", "POOL"):
                break
            if kind == SF.TREE or m in ("TREE", "MUSHROOM"):
                tree = tree or f.shape[t] == "WALL"
            elif kind not in (SF.OPEN, SF.RTOP, SF.NONE) and m != "CONSTRUCTION":
                break
            z -= 1
        t = f.tt[z][i]
        kind, m, wet = f.kinds[t], f.tmat[t], f.lq[z][i] & 7
        if kind == SF.WALL and m not in ("BROOK", "RIVER", "POOL"):            # under a trunk, or a wall's bare top
            touched = touched or not tree
            z += 1
        if f.at.get(z * A + i) or (f.special[t] in ("SMOOTH", "TRACK") and not tree) or (f.st[z][i] & SF.SUBT and not tree):
            touched = True
        h[i] = z
        if m in ("BROOK", "RIVER", "POOL"):
            k[i] = {"BROOK": BROOK, "RIVER": RIVER, "POOL": POOL}[m]
        elif wet:
            touched, k[i] = True, POOL
        elif tree:
            k[i] = TREE
        elif kind == SF.RAMP:
            k[i] = SLOPE
        else:
            k[i] = GRASS if m.startswith("GRASS") else natural.get(m, OTHER)
        if touched:
            sure[i] = 0
    fixed = (MAGMA, BROOK, RIVER)
    # a pit no wider than PIT with a bare rock floor, HOLE levels under all the ground round it: channelled out
    lid = list(h)
    for pick in (max, min):
        for step, n, at in ((1, X, lambda a, b: b * X + a), (X, Y, lambda a, b: a * X + b)):
            old = lid[:]
            for b in range(A // n):
                for a in range(n):
                    lid[at(a, b)] = pick(old[at(c, b)] for c in range(max(0, a - PIT // 2), min(n, a + PIT // 2 + 1)))
    for i in range(A):
        if lid[i] - h[i] >= HOLE and k[i] in (BARE, SLOPE, OTHER):
            sure[i] = 0
    # the ground beside the works leans on them (ramps, channels): two tiles round are guessed too
    for _ in range(2):
        for i in [i for i in range(A) if sure[i] and k[i] not in fixed and any(not sure[n] for n in beside(i))]:
            sure[i] = 0
    # ... and a patch of up to 12 untouched tiles among them says nothing
    seen = bytearray(A)
    for i in range(A):
        if sure[i] and not seen[i]:
            patch, seen[i] = [i], 1
            for n in patch:
                for m in beside(n):
                    if sure[m] and not seen[m]:
                        seen[m] = 1
                        patch.append(m)
            if len(patch) <= 12:
                for n in patch:
                    if k[n] not in fixed:
                        sure[n] = 0
    # the nearest untouched ground of each tile
    near = [i if sure[i] and k[i] in (GRASS, BARE, SLOPE, TREE) else -1 for i in range(A)]
    q = [i for i in range(A) if near[i] >= 0]
    for i in q:
        for n in beside(i):
            if near[n] < 0:
                near[n] = near[i]
                q.append(n)
    # the height spread inwards from the edges (a soap film)
    holes = [i for i in range(A) if not sure[i]]
    hf = [float(v) for v in h]
    for i in holes:
        hf[i] = float(h[near[i]])
    sides = {i: [n for n in beside(i) if k[n] != MAGMA] or [i] for i in holes}
    for _ in range(150):
        new = [sum(hf[n] for n in sides[i]) / len(sides[i]) for i in holes]
        for i, v in zip(holes, new):
            hf[i] = v
    for i in holes:
        h[i], k[i] = round(hf[i]), GRASS
    for i in holes:
        if any(h[n] == h[i] + 1 and k[n] != MAGMA for n in beside(i)):
            k[i] = SLOPE
    # what lies under it
    soil, dry, end = [0] * A, [0] * A, [0] * A
    for i in range(A):
        src = i if sure[i] else near[i]
        z = h[src] - 1
        while z > 0 and f.tmat[f.tt[z][src]] in ("SOIL", "ROOT", "PLANT"):
            soil[i] += 1
            z -= 1
        why, n = "", 0
        hot = any(m in pipe for far in (1, 2) for m in beside(i, far=far))
        for z in range(h[i] - 1, h[i] - 1 - DEEPEST, -1):
            if z < 1:
                why = "end"
                break
            s, m = f.st[z][i], f.tmat[f.tt[z][i]]
            if s & SF.AQUIFER:
                why = "aquifer"
            elif s & (SF.FEAT_LOCAL | SF.FEAT_GLOBAL) and f.kind[z][i] != SF.WALL or i in pipe:
                why = "cavern"
            elif m in ("RIVER", "BROOK", "POOL"):
                why = "liquid"
            elif hot and z <= level:
                why = "warm"
            if why:
                break
            n += 1
        dry[i], end[i] = n, ENDS.index(why)
    # walking areas: floors joined over steps of one level
    stand = [v in (GRASS, BARE, SLOPE, BROOK) for v in k]
    group, n = bytearray(A), 0
    for i in range(A):
        if stand[i] and not group[i]:
            n = min(n + 1, 255)
            group[i], stack = n, [i]
            while stack:
                a = stack.pop()
                for b in beside(a, SF.SIDE8):
                    if stand[b] and not group[b] and abs(h[a] - h[b]) <= 1:
                        group[b] = n
                        stack.append(b)
    return Ground(X, Y, {"h": bytes(h), "k": bytes(k), "soil": bytes(soil), "dry": bytes(dry), "end": bytes(end),
                         "group": bytes(group), "sure": bytes(sure)},
                  {"guessed": round(100 * len(holes) / A), "middle": [X // 2, Y // 2], "levels": f.Z,
                   "lava": level if pipe else None, "from": f.meta.get("fort_english")})


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    ground = original(SF.Fort.load(sys.argv[1]))
    ground.save(sys.argv[2])
    print(ground.info, Path(sys.argv[2]).stat().st_size, "bytes")
