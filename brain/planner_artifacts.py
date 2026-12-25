"""(item 12) The fort's artifacts shown and kept safe.

The coverage audit (12 Nov, "should"): the artifacts the moods make lay in
the stockpiles for good. DF 50+ shows them on display furniture (a pedestal
or a display case) in a temple, library, tavern, guildhall or hall, where
they add to the place's value. Thieves come for them (the heist lockout,
planner_visitors, 0.105.24) and other civs claim them (the missions report,
0.105.39).

The `artifacts` report (lua/ai-artifacts.lua) lists the artifacts on the map
(where each is, whether it is the AI's to move: made or brought home since
the AI first looked; which other civs claim it), the display furniture (its
kind, items, whether the AI placed it, its room), the AI's own rooms that
could hold one (a location's or hall's zone in a level the AI dug: its doors,
its open ways out, whether visitors may come in) and the free pedestals and
display cases.

Showing them is the feature artifacts' (brain/features/f_artifacts.py: artifact_show, artifact_furniture,
artifact_pedestals), which uses the rooms, names and item holds here. This rule says which artifacts other civs
claim (they may send someone for them; one on display behind doors stays) and keeps the secrets.
(0.111) The older way, a put-on-display job of the AI's own (0.105 to 0.106, artifacts_on False), is gone: 27
artifacts in six forts, all in bins, and not one ever shown. artifacts_on False: they stay in store.

Never sold, melted, dumped or destroyed: lua/ai-trade.lua, ai-disposal.lua
and ai-cleanup.lua refuse an artifact themselves. The player's artifacts (in
the world before the AI first looked) and the player's rooms are never
touched. The Rules switch display_artifacts (on) turns it off.

Without an `artifacts` section (an older bridge, a failed one) nothing here
proposes or says anything.

(fix148 X6) An item may be held in a record of its own (Memory.repeat_book["artifact_items"], or the caller's
book): the longer of its game days and its real minutes, a "streak" doubling per hold to the caps, a side cause flat."""

from __future__ import annotations

from digest import _d, _l, game_text
from planner_core import abs_tick

__all__ = ["artifact_rooms", "display_room", "_artifact_rule", "artifacts_line", "ARTIFACT_LOCATIONS",
           "item_held", "hold_item", "ITEM_BOOK"]

# (fix148 X6) the item's own hold (the rule's record, not the ledger)
ITEM_BOOK = "artifact_items"
ITEM_SIDE_DAYS, ITEM_SIDE_MINUTES = 1, 60          # an item-side cause: a game day and an hour, at least
ITEM_STREAK_DAYS, ITEM_STREAK_MINUTES = 7, 360     # the streak on two displays: a week and 6 hours, at least
ITEM_MAX_DAYS, ITEM_MAX_MINUTES = 84, 48 * 60      # the doubling's caps
ITEM_KEEP = 30

ARTIFACT_LOCATIONS = ("TEMPLE", "LIBRARY", "INN_TAVERN", "GUILDHALL")
ROOM_WORDS = {"TEMPLE": "temple", "LIBRARY": "library", "INN_TAVERN": "tavern", "GUILDHALL": "guildhall",
              "DiningHall": "dining hall", "MeetingHall": "meeting hall"}


from util import int_or_none as _id  # noqa: E402  (r6 c2) was a copy here
from util import paced_age  # noqa: E402


def artifact_rooms(a: dict, cfg: dict) -> list:
    """The AI's rooms fit to show artifacts, safest first: shut in by doors
    (when artifact_display_need_doors), closed to visitors before open ones
    (open ones only while artifact_display_open_rooms), under a roof, a
    location before a hall, the fewest displays, then by zone id."""
    out = []
    for r in _l(a.get("rooms")):
        if not isinstance(r, dict) or _id(r.get("zone_id")) is None:
            continue
        if cfg["artifact_display_need_doors"] and not r.get("secure"):
            continue
        if r.get("visitors") and not cfg["artifact_display_open_rooms"]:
            continue
        out.append(r)
    out.sort(key=lambda r: (bool(r.get("visitors")), bool(r.get("outside")),
                            r.get("type") not in ARTIFACT_LOCATIONS, int(r.get("displays") or 0), r["zone_id"]))
    return out


def display_room(r: dict) -> str:
    return ROOM_WORDS.get(str(r.get("type")), "hall")


def _holds(d: dict, cfg: dict) -> int:
    return int(cfg["artifact_case_holds"] if d.get("kind") == "case" else cfg["artifact_pedestal_holds"])


def _claimed_words(r: dict) -> str:
    who = [game_text(w, 30) for w in _l(r.get("claimed_by")) if isinstance(w, str)]
    return ", ".join(who[:2])


def _item_book(memory) -> dict:
    if memory is None:
        return {}
    from planner_backoff import repeat_book
    return repeat_book(memory, ITEM_BOOK)


def item_held(memory, s: dict, item_id, book=None):
    """(fix148 X6) The item's own hold record while it runs (both its game tick
    and its real time not yet past), else None. (0.106) book: another rule's own."""
    rec = (_item_book(memory) if book is None else book).get(str(item_id))
    if not isinstance(rec, dict):
        return None
    from planner_switch import wall_now
    now = abs_tick(s)
    tu, wu = rec.get("tu"), rec.get("wu")
    if (isinstance(now, int) and isinstance(tu, int) and now < tu) or \
            (isinstance(wu, (int, float)) and _until(rec, wall_now(s)) < wu):
        return rec
    return None


def _until(rec: dict, wall: float) -> float:
    """(0.106 fps) The clock its real-time end is held against: from its start by the
    game's pace at a raised speed cap (a hold booked before that: the plain clock)."""
    w0 = rec.get("w0")
    return w0 + paced_age(w0, wall) if isinstance(w0, (int, float)) else wall


def hold_item(memory, s: dict, item_id, kind: str, why: str = "", book=None, keep=ITEM_KEEP) -> dict | None:
    """(fix148 X6) Hold this artifact (every display) in the rule's own record:
    kind "side" (an item-side cause) or "streak" (held on two displays). The
    longer of game days and real minutes, doubling with each hold of the item;
    a running hold is left as it is. Returns the record when a hold began."""
    book = _item_book(memory) if book is None else book
    now = abs_tick(s)
    if memory is None or not isinstance(now, int):
        return None
    if item_held(memory, s, item_id, book) is not None:
        return None
    from planner_switch import wall_now
    k = str(item_id)
    old = book.get(k) if isinstance(book.get(k), dict) else {}
    n = int(old.get("n") or 0) + (1 if kind == "streak" else 0)     # streak holds counted (they double)
    days, mins = (ITEM_STREAK_DAYS, ITEM_STREAK_MINUTES) if kind == "streak" else (ITEM_SIDE_DAYS, ITEM_SIDE_MINUTES)
    f = 2 ** min(n - 1, 10) if kind == "streak" else 1     # a side cause: flat (the report says it each cycle)
    from planner_core import TICKS_PER_DAY
    from real_hold import hold_s
    rec = {"tu": now + int(min(days * f, ITEM_MAX_DAYS) * TICKS_PER_DAY),
           "wu": wall_now(s) + hold_s(60.0 * min(mins * f, ITEM_MAX_MINUTES), s,
                                      days=min(max(days * f, 10), ITEM_MAX_DAYS)).paced,
           "n": n, "k": kind, "why": str(why)[:60], "at": now, "w0": wall_now(s)}
    book[k] = rec
    if len(book) > keep:                             # the ones ended first go, then the oldest
        order = sorted(book, key=lambda x: (item_held(memory, s, x, book) is not None, _d(book[x]).get("at") or 0))
        for x in order[:len(book) - keep]:
            if x != k:
                del book[x]
    return rec


def _artifact_rule(s: dict, cfg: dict, proposals: list, notes: list, rules_: dict, memory=None) -> None:
    """(item 12) The secrets, and a note for an artifact another civ claims."""
    a = _d(s.get("artifacts"))
    if not a:
        return
    from planner_secrets import secrets_rule      # (0.105.95) the secrets of life and death
    secrets_rule(s, cfg, proposals, notes)
    arts = [r for r in _l(a.get("artifacts")) if isinstance(r, dict)]
    # claimed by other civs: said while one lies anywhere but behind doors on display
    rooms_all = {r.get("zone_id"): r for r in _l(a.get("rooms")) if isinstance(r, dict)}
    disp_all = {d.get("id"): d for d in _l(a.get("displays")) if isinstance(d, dict)}
    for r in arts:
        if not r.get("claimed_by"):
            continue
        d = disp_all.get(r.get("building_id")) if r.get("state") == "displayed" else None
        room = rooms_all.get(d.get("zone_id")) if d else None
        if room and room.get("secure"):
            continue
        notes.append(f"the artifact {game_text(r.get('name') or 'without a name', 40)} is claimed by "
                     f"{_claimed_words(r)}: they may send someone for it"
                     + ("; it goes on display behind doors when it can" if r.get("mine") else
                        " (the player's: left where it is)"))
        break
    # (0.111) showing them is brain/features/f_artifacts.py's alone


def artifacts_line(s: dict) -> str:
    """The artifacts in one line for the digest; "" without the section or any artifact."""
    a = _d(s.get("artifacts"))
    c = _d(a.get("counts"))
    if not a or not int(c.get("total") or 0):
        return ""
    disp = [d for d in _l(a.get("displays")) if isinstance(d, dict)]
    line = (f"ARTIFACTS {c.get('total', 0)} on the map ({c.get('mine', 0)} the AI's) | displayed "
            f"{c.get('displayed', 0)} (in rooms open to visitors {c.get('displayed_open', 0)}) | in store "
            f"{c.get('loose', 0)} | display furniture {len(disp)} (the AI's {sum(1 for d in disp if d.get('ai'))})"
            f" | free pedestals {_d(a.get('free')).get('pedestal', 0)} cases {_d(a.get('free')).get('case', 0)}")
    if int(c.get("claimed") or 0):
        who = sorted({game_text(w, 30) for r in _l(a.get("artifacts")) if isinstance(r, dict)
                      for w in _l(r.get("claimed_by")) if isinstance(w, str)})
        line += f" | claimed by others {c['claimed']}" + (f" ({', '.join(who[:3])})" if who else "")
    return line
