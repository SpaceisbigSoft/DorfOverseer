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
