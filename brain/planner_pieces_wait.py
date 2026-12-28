"""(0.119) No new hall while the furniture of the halls that stand dug is owed.

War-hold, night of 28 Dec: planner_slots parks a level after 30 days on the same pieces, which frees its building slot, and
the next hall was dug at once: ten levels from Malachite 253 on, while 96 to 130 pieces stood unbuilt and one mason worked.

Counted are the pieces of levels in furnishing for OLD_DAYS and more: a hall just dug owes forty on its first day, and that
is no backlog. From HOLD_AT of them no new level of HELD is begun, until they are under FREE_AT, or after MOST_DAYS (pieces
that never come must not end a fort's growth). Never held: workshops, stores, wells, farms, hospitals, tombs, cells, temples,
gardens, libraries and landmarks; the first of its kind; bedrooms while a household has none; the manager's office; a dining
hall while under TABLES of the pieces owed are tables and chairs. Garden fort and Monastery of the same night never came to
HOLD_AT at a season's end.

Kept in memory.ext["pieces_wait"]: {"since": tick while it is on, "old": pieces it was let go with after MOST_DAYS, not counted since}.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY, stamp_tick
from util import int_or_none as _int

__all__ = ["owed", "held", "hold_pass"]

BOOK = "pieces_wait"
OLD_DAYS, HOLD_AT, FREE_AT, MOST_DAYS, TABLES = 28, 40, 20, 168, 8
HELD = ("bedrooms", "dining", "tavern", "barracks", "suites")


def owed(s: dict) -> dict | None:
    """{kind of piece: how many} the levels in furnishing since OLD_DAYS wait for; None: not read."""
    pr = _d(s.get("projects"))
    if "error" in pr or "projects" in _d(s.get("_errors")) or not isinstance(pr.get("open"), list):
        return None
    out: dict = {}
    for p in _l(pr["open"]):
        fur = _d(_d(p).get("furnish"))
        if _d(p).get("phase") == "furnish" and (_int(fur.get("days")) or 0) >= OLD_DAYS:
            for k, n in _d(fur.get("waiting")).items():
                out[k] = out.get(k, 0) + (_int(n) or 0)
    return out


def _on(s: dict, memory, pieces: dict | None) -> bool:
    ext = getattr(memory, "ext", None)
    now = stamp_tick(s.get("date"))
    if not isinstance(ext, dict) or now is None:
        return False
    b = ext.setdefault(BOOK, {})
    since, old = _int(b.get("since")), _int(b.get("old")) or 0
    if pieces is not None:
        n = sum(pieces.values())
        old = 0 if n < FREE_AT else min(old, n)
        if since is not None and 0 <= now - since and now - since >= MOST_DAYS * TICKS_PER_DAY:
            since, old = None, n                    # these may never come: only new debt beside them holds again
        elif since is None and n - old >= HOLD_AT or since is not None and since > now:
            since = now
        elif since is not None and n - old < FREE_AT:
            since = None
        b.update(since=since, old=old)
    return since is not None and now - since < MOST_DAYS * TICKS_PER_DAY


def held(s: dict, memory) -> set:
    """The kinds of level not begun now."""
    pieces = owed(s)
    if not _on(s, memory, pieces) or "buildings" in _d(s.get("_errors")):
        return set()
    zones = _d(_d(s.get("buildings")).get("zones"))
    out = {"suites"}
    if zones.get("Barracks"):
        out.add("barracks")
    if _d(_d(s.get("locations")).get("count")).get("INN_TAVERN"):
        out.add("tavern")
    if _int(_d(s.get("homes")).get("rooms_wanted")) == 0:
        out.add("bedrooms")
    if zones.get("DiningHall") and (pieces is None or pieces.get("Table", 0) + pieces.get("Chair", 0) >= TABLES):
        out.add("dining")
    return out


def hold_pass(s: dict, memory, proposals: list, notes: list) -> None:
    kinds = held(s, memory)
    if not kinds:
        return
    gone = []
    for p in list(proposals):
        a = _d(p.action)
        if p.rule == "build" and a.get("type") == "start_project" and a.get("kind") in kinds and not a.get("ruler") \
                and not (a["kind"] == "suites" and a.get("urgent")):
            proposals[:] = [q for q in proposals if q is not p]
            gone.append(a["kind"])
    notes.append(f"{sum((owed(s) or {}).values())} pieces of furniture are owed to halls dug a month ago and more: no new "
                 f"{', '.join(k for k in HELD if k in kinds)} level until under {FREE_AT} are"
                 + (f" (asked for: {', '.join(gone)})" if gone else ""))
