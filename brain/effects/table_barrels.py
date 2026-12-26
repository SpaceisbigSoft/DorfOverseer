"""(0.112) What the barrels kept for the stills promise (read by the effect ledger)."""

from __future__ import annotations


def _at(r, *keys):
    for k in keys:
        r = r.get(k) if isinstance(r, dict) else None
    return r if isinstance(r, (int, float)) and not isinstance(r, bool) else None


def loose(r):
    """Empty barrels and pots a brewer may take: in reach and claimed by no pile."""
    a, b = _at(r, "farms_watch", "barrels_free"), _at(r, "farms_watch", "barrels_held")
    return None if None in (a, b) else a - b


def kept(before, now, action, result):
    n, free = action.get("n"), loose(now)
    if not n:
        return _at(now, "farms_watch", "barrels_reserved") == 0
    return None if free is None else free >= max(2, n // 2)


def no_barrel(r):
    """Brews cancelled for want of a barrel, of the announcements the report holds."""
    rows = r.get("recent_announcements") if isinstance(r, dict) else None
    return str(rows).count("empty food storage item") if isinstance(rows, list) else None


def _brews(r, k):
    w = r.get("farms_watch") if isinstance(r, dict) else None
    return _at(w, "no_vessel", k)


def refused_open(r):
    """(0.113) Brews cancelled for want of a barrel while one stood empty that no pile held, in the brewer's reach and
    burrows. Any: the piles' claims are not (all of) the cause."""
    return _brews(r, "open")


def refused_claimed(r):
    """... while the only ones empty and in reach were claimed by piles."""
    return _brews(r, "claimed_only")


def took_claimed(r):
    """Brews that did take a barrel a pile held. Many: a claim does not keep a brewer off."""
    return _brews(r, "took_claimed")


PACKAGE = "3.7"
SWITCH = "farms_barrels_on"
TITLE = "Empty barrels for the stills"
EFFECTS = [{"action": "farms_reserve", "what": "empty barrels no pile has claimed", "within_days": 28, "check": kept}]
MEASURES = [{"name": "empty barrels and pots no pile has claimed", "read": loose, "good": ">= 5"},
            {"name": "brews without a barrel, of the last announcements", "read": no_barrel, "good": "<= 0"},
            {"name": "brews refused with an open barrel in reach", "read": refused_open, "good": "<= 0"},
            {"name": "brews refused with only piles' barrels in reach", "read": refused_claimed, "good": "<= 0"},
            {"name": "brews that took a pile's barrel", "read": took_claimed, "good": ">= 0"}]
DONE = "no brew cancelled for want of a barrel in a month with twenty empty"
