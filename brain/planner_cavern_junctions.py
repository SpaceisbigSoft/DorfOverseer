"""(0.105.138 G3) Every way from the fort into a cavern gets its hatch or door.

Fort A's main stair (x124 y152) ran from Cavern1's floor (z132-138) up to
z164 with no door or hatch and was never an opening on record: the deep
section looked for junctions only round the cavern's ceiling. Now the deep
report's cavern rows list every junction of the fort's walk with the cavern
(lua/ai-cavern-junctions.lua), stairs and ramps first, each with its
fort-side end (`gate`: a hatch on the first step clear of the cavern, a door
on a dug tunnel's narrow floor) and whether a door, hatch or bridge stands
on it (`closed`). ai-threats puts each on its openings record, so the seal
locks them; here an open one with a gate spot gets its hatch or door
(`build_gate_doors` with x, y, z, build), one a cycle, before any beast is
seen - as the gates scan's cavern openings do (planner_threats._cavern_doors).
No free hatch cover or door: one is ordered from the mason.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, queued

__all__ = ["open_junctions", "junction_gates"]

PARTS = {"hatch": ("hatch_covers", "stone_hatch_cover", "hatch cover"), "door": ("doors", "stone_door", "door")}


def open_junctions(s: dict) -> list:
    """[(cavern name, junction)] the deep report lists with a gate spot and
    nothing standing on it yet (not refused within the day)."""
    out = []
    for c in _l(_d(s.get("deep")).get("caverns")):
        if not isinstance(c, dict) or not c.get("open"):
            continue
        for j in _l(c.get("junctions")):
            g = _d(j.get("gate")) if isinstance(j, dict) else {}
            if (isinstance(j, dict) and not j.get("closed") and not j.get("refused")
                    and all(isinstance(g.get(k), int) for k in ("x", "y", "z")) and g.get("build") in PARTS):
                out.append((str(c.get("name")), j))
    return out


def _queued(s: dict, recipe: str) -> int:
    try:
        return queued(s, {recipe})
    except (KeyError, TypeError):
        return 0


def junction_gates(s: dict, proposals: list, notes: list) -> bool:
    """The first open junction's hatch or door asked for (or its part
    ordered). True when something was proposed."""
    js = open_junctions(s)
    if not js:
        return False
    off = _d(s.get("map")).get("elevation_offset")
    off = off if isinstance(off, int) else 0
    parts = _d(_d(s.get("entrances")).get("parts"))
    for name, j in js:
        g = j["gate"]
        field, recipe, word = PARTS[g["build"]]
        where = (f"{name}'s {j.get('kind') or 'way'} at x{j.get('x')} y{j.get('y')} elevation "
                 f"{(j.get('z') or 0) + off}")
        if parts.get(field) == 0:
            if not _queued(s, recipe):
                proposals.append(Proposal("gate_parts", {"type": "work_order", "recipe": recipe, "amount": 1},
                                          f"{where} meets the fort with nothing to shut it: a mason makes a "
                                          f"{word} for it", 3, is_order=True))
                return True
            notes.append(f"{where} meets the fort with nothing to shut it: its {word} waits for the mason")
            continue
        proposals.append(Proposal("cavern_openings",
                                  {"type": "build_gate_doors", "x": g["x"], "y": g["y"], "z": g["z"],
                                   "build": g["build"], "layer": name},
                                  f"{where} meets the fort with no door or hatch: a {word} on its fort-side end "
                                  f"(elevation {g['z'] + off}), for the seal to lock whenever a forgotten beast "
                                  "is about", 2))
        return True
    return False
