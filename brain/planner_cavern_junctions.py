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

(0.105.140 G5) A through stair (it goes on to fort levels past the cavern, or
fort levels open off it on the cavern's side) takes no hatch: its CAVERN side
is gated instead - the junction's `gates` list, a constructed wall on each
cavern floor tile beside the stair (blocks or stone boulders; none free:
blocks ordered from the mason) or a door. One spot a cycle; a spot built,
planned, blocked or refused within the day is passed over.
"""

from __future__ import annotations

from digest import _d, _l, game_text
from planner_core import Proposal, queued

__all__ = ["open_junctions", "junction_gates", "citizens_below", "wall_notes", "unclosed_notes"]

PARTS = {"hatch": ("hatch_covers", "stone_hatch_cover", "hatch cover"), "door": ("doors", "stone_door", "door"),
         "wall": ("blocks", "stone_blocks", "wall")}


def _spot(g) -> bool:
    return all(isinstance(g.get(k), int) for k in ("x", "y", "z")) and g.get("build") in PARTS


def open_junctions(s: dict) -> list:
    """[(cavern name, junction, gate spot)] the deep report lists with a gate
    spot and nothing standing on it yet (not refused within the day): a
    junction's own `gate`, or each spot of a through stair's `gates`."""
    out = []
    for c in _l(_d(s.get("deep")).get("caverns")):
        if not isinstance(c, dict) or not c.get("open"):
            continue
        for j in _l(c.get("junctions")):
            if not isinstance(j, dict) or j.get("closed"):
                continue
            g = _d(j.get("gate"))
            if not j.get("refused") and _spot(g):
                out.append((str(c.get("name")), j, g))
            for g in _l(j.get("gates")):
                g = _d(g)
                # (r140 verifier) a door that waits for its supporting wall: after it
                if (_spot(g) and not g.get("done") and not g.get("planned") and not g.get("blocked")
                        and not g.get("refused") and not g.get("waits")):
                    out.append((str(c.get("name")), j, g))
    return out


def _free(s: dict, field: str, parts: dict) -> int | None:
    """Free parts for a build: hatch covers and doors from the gates scan's
    parts; a wall's blocks or stone boulders from the stocks."""
    if field != "blocks":
        v = parts.get(field)
        return v if isinstance(v, int) else None
    from planner_core_base import free_stock
    if not isinstance(s.get("stocks"), dict):
        return None
    usable = _d(s.get("stone_use")).get("usable")
    stone = usable if isinstance(usable, int) else free_stock(s, "boulders")
    return free_stock(s, "blocks") + max(0, stone)


def _queued(s: dict, recipe: str) -> int:
    try:
        return queued(s, {recipe})
    except (KeyError, TypeError):
        return 0


def citizens_below(s: dict) -> int:
    """(r140 verifier) How many citizens the report says are in the caverns."""
    cc = _d(_d(s.get("threats")).get("cavern_citizens"))
    n = cc.get("n")
    n = n if isinstance(n, int) and not isinstance(n, bool) else 0
    return max(n, len([x for x in _l(cc.get("list")) if isinstance(x, dict)]))


def wall_notes(s: dict, notes: list) -> None:
    """(fixway) What the bridge holds back so its cavern-side walls never shut a
    dwarf out: a wall's job held (someone on the cavern floor, or its builder
    behind it), a citizen walled out after all (the wall marked for removal, or
    why it stays)."""
    off = _d(s.get("map")).get("elevation_offset")
    off = off if isinstance(off, int) else 0
    held = 0
    for c in _l(_d(s.get("deep")).get("caverns")):
        if not isinstance(c, dict):
            continue
        for j in _l(c.get("junctions")):
            if not isinstance(j, dict):
                continue
            wo = _d(j.get("walled_out"))
            if wo:
                notes.append(f"{game_text(wo.get('name'), 40) or 'a citizen'} is walled out on {c.get('name')}'s "
                             f"floor at elevation {(wo.get('z') or 0) + off}: {game_text(wo.get('why'), 100)}")
            held += sum(1 for g in _l(j.get("gates")) if isinstance(g, dict) and g.get("held"))
    if held:
        notes.append(f"{held} cavern-side wall(s) held back so nobody is walled out (someone on the cavern floor, "
                     "or a builder working from its cavern side); they go on once nobody is below")


def unclosed_notes(s: dict, notes: list) -> None:
    """(item3, C 30 Nov) A junction of an open cavern with no closer at all
    (no gate spot, no cavern-side walls), said with the search's reason: C's
    two stairs down under Cavern1 sat open for days with only the seal's bare
    "nothing on them to lock"."""
    off = _d(s.get("map")).get("elevation_offset")
    off = off if isinstance(off, int) else 0
    told = []
    for c in _l(_d(s.get("deep")).get("caverns")):
        if not isinstance(c, dict) or not c.get("open"):
            continue
        for j in _l(c.get("junctions")):
            if (not isinstance(j, dict) or j.get("closed") or _spot(_d(j.get("gate")))
                    or _l(j.get("gates")) or not j.get("why")):
                continue
            told.append(f"{c.get('name')}'s {j.get('kind') or 'way'} at x{j.get('x')} y{j.get('y')} elevation "
                        f"{(j.get('z') or 0) + off}: {game_text(j.get('why'), 160)}")
    if told:
        notes.append(f"{len(told)} way(s) into the caverns with nothing to shut them: " + "; ".join(told[:2]))


def junction_gates(s: dict, proposals: list, notes: list) -> bool:
    """The first open junction's hatch or door asked for (or its part
    ordered). True when something was proposed. (r140 verifier) No wall,
    door or hatch is built while citizens are in the caverns (a wall could
    shut them out): the parts may still be ordered."""
    try:
        wall_notes(s, notes)
        unclosed_notes(s, notes)
    except (KeyError, TypeError, ValueError):
        pass
    js = open_junctions(s)
    if not js:
        return False
    down = citizens_below(s)
    off = _d(s.get("map")).get("elevation_offset")
    off = off if isinstance(off, int) else 0
    parts = _d(_d(s.get("entrances")).get("parts"))
    waiting = set()
    for name, j, g in js:
        field, recipe, word = PARTS[g["build"]]
        where = (f"{name}'s {j.get('kind') or 'way'} at x{j.get('x')} y{j.get('y')} elevation "
                 f"{(j.get('z') or 0) + off}")
        if field in waiting:
            continue
        if _free(s, field, parts) == 0:
            waiting.add(field)
            if not _queued(s, recipe):
                proposals.append(Proposal("gate_parts", {"type": "work_order", "recipe": recipe, "amount": 1},
                                          f"{where} meets the fort with nothing to shut it: a mason makes "
                                          + ("blocks for its wall" if field == "blocks" else f"a {word} for it"),
                                          3, is_order=True))
                return True
            notes.append(f"{where} meets the fort with nothing to shut it: its {word} waits for the mason")
            continue
        if down:
            notes.append(f"{where} meets the fort with nothing to shut it: no {word} built while {down} "
                         "citizen(s) are in the caverns (it could shut them out); built once they are up")
            return False
        if j.get("closer") == "cavern_column":
            # (item3) the cavern's own stair over the fort's takes no hatch: walls round it instead
            why = (f"{where} is under the cavern's own stair, which takes no hatch "
                   f"({game_text(str(j.get('why') or '').split(';')[0], 100)}): a wall on the cavern floor round "
                   f"that stair at x{g['x']} y{g['y']} elevation {g['z'] + off}"
                   + (", for the seal to lock whenever a forgotten beast is about" if g["build"] != "wall" else ""))
        elif j.get("through"):
            why = (f"{where} goes on to fort levels past the cavern (no hatch: it would shut them in): a {word} "
                   f"on the cavern floor beside it at x{g['x']} y{g['y']} elevation {g['z'] + off}"
                   + (", for the seal to lock whenever a forgotten beast is about" if g["build"] != "wall" else ""))
        else:
            why = (f"{where} meets the fort with no door or hatch: a {word} on its fort-side end "
                   f"(elevation {g['z'] + off}), for the seal to lock whenever a forgotten beast is about")
        proposals.append(Proposal("cavern_openings",
                                  {"type": "build_gate_doors", "x": g["x"], "y": g["y"], "z": g["z"],
                                   "build": g["build"], "layer": name}, why, 2))
        return True
    return False
