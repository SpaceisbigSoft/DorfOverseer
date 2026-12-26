"""(0.109.5) A door of the cavern seal found open is told (lua/ai-seal-doors.lua).

A, 24 Dec 2026, 09:20 to 11:11: door 1267 was found unlocked under the standing seal ten times, a
forgotten beast below; the seal locked it again and nobody was told. One journal line for each find, with
what tells who opened it: the AI's own last write to its lock, DF's marks, who stood near. The player is
asked only for a door that still reads unlocked after the seal locked it (twice, and again each beat).
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import PLANNER_CONFIG, ask_player
from planner_core_base import abs_tick
from util import is_num

__all__ = ["journal", "not_shut"]


def _rows(s: dict) -> list:
    return [r for r in _l(_d(_d(s.get("threats")).get("seal_doors")).get("list")) if isinstance(r, dict)]


def _where(s: dict, r: dict) -> str:
    if not all(is_num(r.get(k)) for k in "xyz"):
        return f"building {r.get('id')}"
    off = _d(s.get("map")).get("elevation_offset")
    return f"door {r.get('id')} at x{r['x']} y{r['y']} elevation {r['z'] + (off if is_num(off) else 0)}"


def opener(r: dict) -> str:
    """Who opened it, as far as it can be told."""
    last = _d(r.get("last"))
    if r.get("invaders"):
        out = "DF marks it as taken by invaders"
    elif r.get("intruder"):
        out = "DF marks it as used by an intruder"
    elif last.get("locked") is False:
        out = f"the AI's own '{last.get('why')}' unlocked it {last.get('ago')} ticks before"
    elif last.get("locked") is True:
        out = f"not the AI: its last write locked it ('{last.get('why')}', {last.get('ago')} ticks before)"
    else:
        out = "no write of the AI's to its lock since the game was loaded"
    if r.get("item"):
        out += f"; {r['item']} lies in the doorway"
    near = [f"{u.get('name') or u.get('id')}" + (" (a ghost: it goes through locked doors and leaves them open)" if u.get("ghost")
                                                 else f" ({u['job']})" if u.get("job") else "")
            for u in _l(r.get("near")) if isinstance(u, dict)]
    return out + (f"; near it: {', '.join(near)}" if near else "; nobody near it" if r.get("why") != "lost" else "")


def journal(s: dict, memory) -> list:
    if PLANNER_CONFIG.get("caverns_door_told_on") is False:
        return []
    now, rows = abs_tick(s), _rows(s)
    if not rows or not isinstance(now, int):
        return []
    ext = memory.ext.setdefault("caverns", {})
    told = ext.get("doors_told")
    told = told if isinstance(told, int) and told <= now else -1      # (an older save loaded: afresh)
    out = []
    for r in sorted((r for r in rows if isinstance(r.get("tick"), int)), key=lambda r: r["tick"]):
        if not told < r["tick"] <= now:
            continue
        ext["doors_told"] = r["tick"]
        end = {True: "; locked again", False: "; it would NOT lock"}.get(r.get("shut"), "") if r.get("why") != "lost" else ""
        what = {"lost": "gone", "would not lock": "not to be locked"}.get(r.get("why"), "found open")
        if r.get("built") is False:
            what = "open, for it is not built yet"
        out.append({"what": "seal_door_open", "door": r,
                    "text": f"the cavern seal's {_where(s, r)} {what}{end} ({opener(r)})"})
    return out


def not_shut(s: dict, ctx, proposals: list, notes: list) -> None:
    if ctx.cfg.get("caverns_door_told_on") is False:
        return
    parts_nothing = {r.get("door") for r in _l(_d(s.get("seal_walls")).get("rows")) 
                     if _d(r).get("state") == "round" and r.get("known") is True}      # (its lock on and the ground settled when it was read)
    for r in {r.get("id"): r for r in _rows(s) if r.get("shut") is False and r.get("why") != "lost"}.values():
        if r.get("built") is False:                  # (0.112) DF keeps no lock on what is not built: nobody opened it
            notes.append(f"the cavern seal's {_where(s, r)} is not built yet: no lock holds on it, its builder goes first")
            continue
        if r.get("id") in parts_nothing:             # (0.115, B 257: three times a warning, "a wall would hold", at a door with a way round it)
            notes.append(f"the cavern seal's {_where(s, r)} is found open: no harm, it parts nothing (the fort's own ground on both its sides)")
            continue
        ask_player(notes, f"the cavern seal's {_where(s, r)} stays unlocked though the AI locks it again and again: a great "
                          "beast below can come in by it. A wall in its place would hold")
