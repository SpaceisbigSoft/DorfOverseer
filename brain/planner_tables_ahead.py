"""(0.119) The next dining hall for those who eat there when it stands, not for today's.

The Monastery of 28 Dec asked for each hall when the tables were already short (35 for 68 dwarves on day 663) and for just as many as
those needed; it stood 105 days later, at 90 dwarves, and 58, then 68 of 99 were upset at eating without a table.

  wave          what the fort grew by in the last SPAN days (planner_build_time's book in memory.ext), at least MIN_WAVE or none,
                never past DF's cap: a fort that stands still, one under SMALL dwarves, or one at its cap is asked as before (on the
                model of a first year a Deep mine that went from 7 to 16 dug a second hall and had its beds 50 days later).
  short today   the hall is asked as before, with the wave's tables too, up to MOST.
  not short     but it would be with the wave: asked in the ordinary way, in a free building slot, not urgent, and only while the
                levels already dug wait for few pieces (the War-hold of the same night had 130 waiting) and every
                household has its room: beds go before tables nobody lacks yet."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, abs_tick
from util import int_or_none as _int

__all__ = ["note", "wave", "tables_ahead"]
SPAN, STEP = 112, 14          # days looked back, about a hall's making; days between two entries
MIN_WAVE = 6
SMALL = 25                    # dwarves
MOST = 20                     # tables of a hall that counts the wave (a grown fort's first hall has as many)
PIECES = 40                   # pieces that dug levels wait for: with as many, no hall ahead of need


def _pops(memory) -> list:
    return [r for r in _l(_d(_d(getattr(memory, "ext", None)).get("buildtime")).get("pops")) if isinstance(r, list) and len(r) == 2]


def note(s: dict, memory, cfg) -> list:
    """The dwarves counted every STEP days."""
    now, pop = abs_tick(s), _int(_d(s.get("dwarves")).get("total"))
    if not pop or not isinstance(now, int) or not isinstance(getattr(memory, "ext", None), dict) or "dwarves" in _d(s.get("_errors")):
        return []
    rows = [r for r in _pops(memory) if 0 <= now - r[0] <= SPAN * TICKS_PER_DAY]      # (an older save: what lies ahead goes)
    if not rows or now - rows[-1][0] >= STEP * TICKS_PER_DAY:
        rows.append([now, pop])
    memory.ext.setdefault("buildtime", {})["pops"] = rows
    return []


def wave(s: dict, memory) -> int:
    rows, now = _pops(memory), abs_tick(s)
    cap, pop = _int(_d(s.get("society")).get("pop_cap")), _int(_d(s.get("dwarves")).get("total"))
    if not rows or cap is None or not pop or pop < SMALL or now - rows[0][0] < SPAN // 2 * TICKS_PER_DAY:
        return 0
    n = min(pop - rows[0][1], cap - pop)
    return n if n >= MIN_WAVE else 0


def tables_ahead(s: dict, memory, cfg: dict, shortfall, room: bool = True) -> dict | None:
    """`shortfall` (planner_building_rooms.dining_shortfall) with the wave counted; "ahead": nobody lacks a table yet."""
    from planner_build_time import waiting_pieces
    today, n = shortfall(s, cfg), wave(s, memory)
    if not n:
        return today
    then = shortfall(dict(s, dwarves=dict(_d(s.get("dwarves")), total=s["dwarves"]["total"] + n)), cfg)
    if today:
        more = min(MOST, then["tables"]) if then else 0
        return dict(today, tables=more, wave=n) if more > today["tables"] else today
    if (not then or not room or then["want"] - then["have"] < cfg["dining_short_min"]
            or _int(_d(s.get("homes")).get("rooms_wanted")) != 0
            or sum(waiting_pieces(s).values()) >= PIECES):
        return None
    return dict(then, citizens=s["dwarves"]["total"], tables=min(MOST, then["tables"]), wave=n, ahead=True)
