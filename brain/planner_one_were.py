"""planner_one_were (0.110, 2.2): the rock vault is the fort's one were system.

Four systems stood side by side: the vaults (lua/ai-feat-weres.lua: 209 stays, no breakout), a level of
drawbridge cells, rooms with a door made ready before the moon, and a squad posted at such a room. A's copy,
24 Dec 21:20: the first look after a load came before the watcher's first beat, so three free vaults "did not
answer" and a level of three drawbridge cells was dug, 36 tiles, three levers and bridges, six mechanisms.

While the watcher is in the game and `weres_one_system_on`:
- no level of drawbridge cells is begun, none of an old one's levers linked, no mechanisms kept for it;
- no room is reserved or changed before the moon, and no squad posted at one; rooms still held for later are let go;
- a cursed dwarf no vault took is still put in what locks by the watcher itself (its `fallback`, counted).
The old systems are the planner's again only when the vaults have failed for `weres_failed_days` without a break:
no rock for one, too few finished for the cursed, or the watcher's beats fail or have stopped. A moment's silence is no failure.
"""

from __future__ import annotations

from digest import _d, _l
from util import is_num

__all__ = ["one_system", "note", "failed", "let_rooms_go", "FAILED_DAYS"]

FAILED_DAYS = 14
DAY = 1200


def _trouble(s: dict) -> str:
    from planner_moon import vault_places, watch_alive, watch_of
    v = watch_of(s)
    if v.get("no_site") is True and not (is_num(v.get("free")) and v["free"] > 0):
        return "no rock for a walled cell"
    if v.get("halted"):
        return ""                          # (the AI halted: nothing is built then either)
    if not watch_alive(s):
        return "the watcher in the game does not answer"
    # (r2) alive, and yet a cursed dwarf with no place: walls ordered and never built, or too few
    rows = [x for x in _l(_d(_d(s.get("threats")).get("were")).get("list")) if isinstance(x, dict) and x.get("id") is not None]
    short = len(rows) - vault_places(s, rows)
    return f"{short} cursed dwarf(s) without a walled cell, none being finished" if short > 0 else ""


def note(s: dict, memory, cfg: dict) -> None:
    """Each cycle: since when the vaults fail (memory.ext["weres"]["trouble"])."""
    from planner_core_base import abs_tick
    from planner_moon import watch_of
    ext = getattr(memory, "ext", None)
    if not isinstance(ext, dict) or not watch_of(s):
        return
    b, now, why = ext.setdefault("weres", {}), abs_tick(s), _trouble(s)
    was = b.get("trouble")
    if not why:
        b.pop("trouble", None)
    elif not (isinstance(was, dict) and isinstance(was.get("since"), int) and was["since"] <= now):
        b["trouble"] = {"since": now, "why": why}
    else:
        was["why"] = why


def failed(s: dict, memory, cfg: dict) -> str:
    """Why the vaults can't be counted on, once it has lasted; "" otherwise."""
    from planner_core_base import abs_tick
    t = _d(_d(_d(getattr(memory, "ext", None)).get("weres")).get("trouble"))
    days = cfg.get("weres_failed_days", FAILED_DAYS)
    if isinstance(t.get("since"), int) and abs_tick(s) - t["since"] >= days * DAY:
        return str(t.get("why") or "the vaults fail")
    return ""


def one_system(s: dict, cfg: dict, memory=None) -> bool:
    """Only the vaults: the watcher's section is there, the switches are on, and no lasting failure."""
    from planner_moon import watch_of, weres_on
    return (cfg.get("weres_one_system_on", True) is not False and weres_on(cfg) and bool(watch_of(s))
            and _d(s.get("settings")).get("moon_cells") is not False and not failed(s, memory, cfg))


def let_rooms_go(s: dict, w: dict, due: bool, places: int, rows: list, proposals: list) -> None:
    """The rooms kept for a later moon by the retired systems, given back once each cursed one has a vault."""
    from planner_core import Proposal
    kept = [c for c in _l(w.get("cells")) if isinstance(c, dict) and c.get("reserved") and not c.get("locked")]
    if kept and not due and places >= len(rows) and not any(x.get("changed") or x.get("fighting") for x in rows):
        proposals.append(Proposal("moon_cell", {"type": "moon_cell", "ids": [], "release": True, "all": True},
                                  f"{len(kept)} room(s) kept for the cursed and a walled cell for each of them: "
                                  "the rooms are free again", 4))
