"""(0.109 u2) The test bed of lua/ai-watersim.lua: the levels it foretells against those of a real fort.

    python tools/water_bed.py [folder of the forts' *.json.gz]

The forts were read out of saves by study_save.py; they stay outside the repo. Each case takes a box of a
fort, lets the water in where it comes in there, begins DRY (or as said), and compares the depth where it
comes to rest with the depth on the map. Then the same with its drain stopped, which must flood.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import study_forts as F  # noqa: E402

MAGMA = F.MAGMA
SHUT = {"Floodgate", "Door"}
BLOCK = {"WindowGlass", "WindowGem", "Support"}


def tiles(f, box):
    """{(x, y, z): (kind, depth on the map, sink)} of the box; kind as ai-watersim's (0 solid, 1 floor, 2 falls)."""
    x1, y1, z1, x2, y2, z2 = box
    out = {}
    for z in range(z1, z2 + 1):
        for y in range(y1, y2 + 1):
            for x in range(x1, x2 + 1):
                i = y * f.X + x
                k = f.kind[z][i]
                c = 2 if k in F.THROUGH else 1 if k in (F.FLOOR, F.UP, F.RAMP, F.FORT) else 0
                lq = f.lq[z][i]
                depth = 0 if lq & MAGMA else lq & 7
                for b in f.at.get(f.n(x, y, z), ()):
                    shut = "closed" in (b.get("state") or [])
                    if b["type"] in SHUT and shut or b["type"] in BLOCK:
                        c = 0
                    elif b["type"] == "ScrewPump":
                        c = 0
                    elif b["type"] == "Hatch" and shut and c == 2:
                        c = 1
                if c:
                    out[x, y, z] = (c, depth, x in (0, f.X - 1) or y in (0, f.Y - 1))
    return out


BED = r"""
local src, cells, o = ...
local env = setmetatable({}, {__index = _G})
assert(load(src, 'ai-watersim', 't', env))()
local T = {}
for i = 1, #cells, 6 do
    T[env.key(cells[i], cells[i + 1], cells[i + 2])] = {cells[i + 3], cells[i + 4], cells[i + 5] == 1}
end
local s = env.new{tile = function(x, y, z)
    local t = T[env.key(x, y, z)]
    if not t then return 0 end
    return t[1], t[2], t[3]
end, sources = o.sources, sinks = o.sinks, seed = o.seed}
for k, t in pairs(T) do if t[2] > 0 then s:kind(k) end end
s:run(o.steps)
local r = s:settle(o.look)
local out = {}
for k, v in pairs(r.mean) do local x, y, z = env.at(k); out[#out + 1] = {x, y, z, v, r.most[k]} end
return out, r.inflow, r.outflow
"""


def run(cells: dict, sources, sinks=(), steps=1500, look=200, seed=1, start=lambda c, d: 0, src=None):
    """{(x, y, z): (mean depth, most)}, in a step, out a step."""
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    flat = []
    for c, (k, d, sink) in cells.items():
        flat += [*c, k, start(c, d), 1 if sink else 0]
    tab = lambda l: lua.table_from([lua.table_from(dict(zip(("x", "y", "z", "top", "rate"), c))) for c in l])  # noqa: E731
    o = lua.table_from({"sources": tab(sources), "sinks": tab(sinks), "steps": steps, "look": look, "seed": seed})
    src = src or (ROOT / "lua" / "ai-watersim.lua").read_text(encoding="utf-8")
    rows, inflow, outflow = lua.execute(BED, src, lua.table_from(flat), o)
    return {(r[1], r[2], r[3]): (r[4], r[5]) for r in rows.values()}, inflow, outflow


def compare(cells: dict, got: dict, zs) -> dict:
    """By level: tiles open there, mean depth on the map and foretold, share of tiles within 1 of the map, and the
    share the two agree on: wet or dry (a film under half a unit counts as dry)."""
    out = {}
    for z in zs:
        rows = [(d, got.get(c, (0, 0))[0]) for c, (k, d, _s) in cells.items() if c[2] == z]
        if not rows:
            continue
        n = len(rows)
        out[z] = {"tiles": n, "map": round(sum(a for a, _ in rows) / n, 2), "sim": round(sum(b for _, b in rows) / n, 2),
                  "within1": round(sum(abs(a - b) <= 1.0 for a, b in rows) / n, 3),
                  "full_map": sum(a == 7 for a, _ in rows), "full_sim": sum(b >= 6.5 for _, b in rows)}
    return out


# --- the cases ------------------------------------------------------------------------------
# Each: the box(es), where the water comes in, where it leaves the box, the levels to compare, what is stopped
# in the counter-trial. `only`: the works' own tiles (a lake beside them in the box is no part of them).

def shaft_case(folder):
    """A stream down a stairwell of 65 levels into a ring under the floor's bars, led off by a canal to a cavern."""
    f = F.Fort.load(Path(folder) / "Obsidian-Fortress.json.gz")
    cells = tiles(f, (24, 116, 129, 40, 136, 193))
    cells.update(tiles(f, (24, 20, 126, 60, 136, 128)))
    sinks = [c for c in cells if c[2] == 126]
    stopped = {c: v for c, v in cells.items() if c != (32, 44, 128)}
    return {"cells": cells, "sources": [(32, 116, 193, 193)], "sinks": sinks, "zs": [130, 129, 128], "steps": 5000,
            "stopped": (stopped, [])}


def cascade_case(folder):
    """A cascade over a stepped roof into a grated ring, four falling columns, and a ring canal under them."""
    f = F.Fort.load(Path(folder) / "waterfallpyramid.json.gz")
    cells = tiles(f, (76, 60, 97, 142, 122, 103))
    cells.update(tiles(f, (90, 72, 92, 128, 110, 96)))
    src = [(*c, 103) for c, (_k, d, _s) in cells.items() if c[2] == 103 and d == 7 and c[0] in (92, 126)]
    return {"cells": cells, "sources": src, "sinks": [(113, 91, 92)], "zs": [98, 97, 96, 95, 94, 93], "steps": 3000, "stopped": None}


def spill_case(folder):
    """A closed tank (begun full to its brim, as nothing says how fast it filled) that spills through bars over its lip."""
    f = F.Fort.load(Path(folder) / "waterfallpyramid.json.gz")
    cells = tiles(f, (140, 76, 86, 191, 106, 92))
    return {"cells": cells, "sources": [(157, 91, 91, 91, 0.4)], "sinks": [], "zs": [90, 89, 88], "steps": 1200, "stopped": None,
            "start": lambda c, d: d if c[2] <= 89 and c[0] < 169 and d == 7 else 0}


CASES = {"shaft": shaft_case, "cascade": cascade_case, "spill": spill_case}


def levels(cells, got, zs):
    """By level: tiles, then on the map and foretold: wet tiles, water in all, full tiles."""
    out = {}
    for z in zs:
        own = [c for c in cells if c[2] == z]
        m, s = [cells[c][1] for c in own], [got.get(c, (0, 0))[0] for c in own]
        out[z] = {"tiles": len(own), "map_wet": sum(v > 0 for v in m), "sim_wet": sum(v > .25 for v in s), "map_water": sum(m),
                  "sim_water": round(sum(s), 1), "map_full": sum(v == 7 for v in m), "sim_full": sum(v >= 6.5 for v in s)}
    return out


def play(case, stopped=False):
    cells, sinks = case["stopped"] if stopped else (case["cells"], case["sinks"])
    got, inflow, outflow = run(cells, case["sources"], sinks, steps=case["steps"], start=case.get("start", lambda c, d: 0))
    return levels(cells, got, case["zs"]), inflow, outflow


def main(argv=None) -> int:
    folder = (argv or sys.argv[1:] or ["/home/claude/evid/forts"])
    want = folder[1:] or list(CASES)
    for name in want:
        case = CASES[name](folder[0])
        for stopped in ([False, True] if case["stopped"] else [False]):
            rows, i, o = play(case, stopped)
            print(f"{name}{' (drain stopped)' if stopped else ''}: in {i:.2f}, out {o:.2f} a step", flush=True)
            for z, r in rows.items():
                print(f"  z{z}: {r}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
