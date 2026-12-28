"""(0.110, 4.4) One modest guildhall for a trade that keeps asking, a "no" that is remembered, and
the open fort (off).

The night of 24 Dec: 107 petitions for a guildhall in four War-holds, 107 times "no", the farmers of
fort A alone 53 times: the guild asks again one to four weeks after every "no", each time as a new
petition. A fort whose leaning is against halls (planner_locations.petition_lean) says no and that
stands; when the same trade has asked homes_guild_asks times in a year, it gets ONE hall of the small
size. (0.119: it answers the wish, not the asking. 28 Dec: the Garden fort's farmers, their hall worth 16,641,
asked 33 times more, the Monastery's three trades 102 times; each yes costs nothing and none of the agreements was seen
concluded. Why DF asks on is not known: petitions.agreed[].by names the guild.) Never while the fort is young, in a crisis or a recovery, or while
another promised hall is unbuilt; at most homes_guild_halls halls against the fort's leaning.

The book: memory.ext["homes"]["asked"] = {wish: {at: [ticks of the last year], ids: [petitions counted]}}.

homes_open_fort_on: a fort whose Rules line "Taverns" says open to all visitors (the Monastery's preset brings it; every
other fort: private) lets them in, in spite of homes_citizens_only (the owner, 25 Dec: the peaceful fort is open; his order
of 26 Nov, citizens only, stands in the others). Its doors: planner_taverns. Off: citizens only in every fort.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_YEAR, abs_tick
from util import int_or_none as _int

__all__ = ["CONFIG", "guild_word", "hall_left", "halls_modest", "note_petitions", "open_fort"]

CONFIG = {
    "homes_guildhalls_on": True,       # (4.4) a trade that keeps asking gets one modest hall
    "homes_guild_asks": 3,             # so many times in a year
    "homes_guild_halls": 4,            # so many halls at most in a fort whose leaning is against them
    "homes_hall_left": 224,            # (0.111) an agreed hall goes past the building places from so many days left of its year on
    "homes_open_fort_on": True,        # (4.4) visitors welcome where the Rules line "Taverns" says open (the owner, 25 Dec)
}
WISHES_MAX, IDS_MAX = 12, 6


def _on(cfg, key: str) -> bool:
    return bool(_d(cfg).get("homes_on") and _d(cfg).get(key))


def open_fort(s: dict, cfg: dict, memory=None) -> bool:
    """The fort lets visitors in, whatever homes_citizens_only says."""
    if not _on(cfg, "homes_open_fort_on"):
        return False
    from planner_taverns import how
    return how(s, memory) == "open"


def _asked(memory) -> dict:
    return _d(_d(_d(getattr(memory, "ext", None)).get("homes")).get("asked"))


def note_petitions(s: dict, memory, cfg: dict) -> None:
    """Each petition for a guildhall counted once, by its own number (note_cycle)."""
    pt = _d(s.get("petitions"))
    if not _on(cfg, "homes_guildhalls_on") or "error" in pt or not isinstance(pt.get("pending"), list):
        return
    from planner_locations import wish_key
    now, home = abs_tick(s), memory.ext.setdefault("homes", {})
    if not isinstance(home.get("asked"), dict):
        home["asked"] = {}
    book = home["asked"]
    for w in pt["pending"]:
        w = _d(w)
        if w.get("type") != "Location" or w.get("loc") != "GUILDHALL" or not w.get("profession") or _int(w.get("id")) is None:
            continue
        e = book.setdefault(wish_key(w), {"at": [], "ids": []})
        if w["id"] not in e["ids"]:
            e["at"], e["ids"] = e["at"] + [now], (e["ids"] + [w["id"]])[-IDS_MAX:]
    for k in list(book):
        e = book[k]
        e["at"] = [t for t in e["at"] if 0 <= now - t < TICKS_PER_YEAR][-IDS_MAX:]
        if not e["at"]:
            del book[k]
    for k in sorted(book, key=lambda k: book[k]["at"][-1])[:max(0, len(book) - WISHES_MAX)]:
        del book[k]


def hall_left(cfg: dict) -> int:
    """(0.111) From how many days left of its year an agreed hall takes a place of its own. The night of 24 Dec: eight
    temple levels of grown forts stood 66, 87, 100, 116, 187, 218, 791 days after they were begun and three not at all;
    begun at 112 days left (as before; 112 in the config brings it back) half of the promises would have been broken."""
    v = _int(_d(cfg).get("homes_hall_left"))
    return v if v is not None and _on(cfg, "homes_guildhalls_on") else 112


def halls_modest(w: dict, traits: dict, cfg: dict) -> bool:
    """A guildhall this fort builds only to end the asking: the small one."""
    from planner_locations import petition_lean
    return (_on(cfg, "homes_guildhalls_on") and w.get("loc") == "GUILDHALL" and int(w.get("tier") or 1) < 2
            and petition_lean(w, traits)[0] <= cfg["petition_decline_lean"])


def guild_word(s: dict, w: dict, memory, cfg: dict, unbuilt: list, hold: bool, promised: bool):
    """What a fort that leans against halls answers a guild: (yes, why), or None (not this rule's)."""
    if not _on(cfg, "homes_guildhalls_on") or memory is None or w.get("loc") != "GUILDHALL" or int(w.get("tier") or 1) >= 2:
        return None
    from planner_locations import _wish_met, wish_key
    if _wish_met(s, w):
        return True, "the trade has its hall: agree"
    if promised:
        return True, "already promised: agree (the one hall answers both)"
    n, asks = len(_l(_d(_asked(memory).get(wish_key(w))).get("at"))), int(cfg.get("homes_guild_asks", 3))
    if n < asks:
        return False, f"the fort's no stands: asked {max(1, n)} time(s) this year, one modest hall from {asks} on"
    if hold:
        return False, "no new hall in a crisis"
    if unbuilt:
        return False, "another promised hall comes first"
    halls = [e for e in _l(_d(s.get("locations")).get("list")) if _d(e).get("type") == "GUILDHALL"]
    if len(halls) >= int(cfg.get("homes_guild_halls", 4)):
        return False, f"{len(halls)} guildhalls stand, as many as this fort builds"
    return True, f"asked {n} times this year: one modest hall ends it"
