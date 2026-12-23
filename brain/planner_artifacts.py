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

  * artifact_display: an artifact of the AI's lying loose goes on display in
    the AI's display furniture with room left (artifact_pedestal_holds,
    artifact_case_holds), one a cycle.
  * artifact_furniture: with none with room, a free pedestal (or display
    case) is built in the safest of the AI's rooms: shut in by doors (no open
    way out: artifact_display_need_doors), closed to visitors before open
    ones (open ones only while artifact_display_open_rooms), under a roof, a
    location before a hall, the fewest displays.
  * artifact_pedestals: with none free, stone pedestals are ordered (not
    while stone is short).
  * notes: no safe room (the artifacts stay in store), and artifacts other
    civs claim (they may send someone for them; one on display behind doors
    stays).

Never sold, melted, dumped or destroyed: lua/ai-trade.lua, ai-disposal.lua
and ai-cleanup.lua refuse an artifact themselves. The player's artifacts (in
the world before the AI first looked) and the player's rooms are never
touched. The Rules switch display_artifacts (on) turns it off.

Without an `artifacts` section (an older bridge, a failed one) nothing here
proposes or says anything.

(item5) An ok is not an effect. Fort C (30 Nov) gave one artifact a new
put-on-display job about 44 times an hour, each answered ok, each gone by the
next report. note_display_tries (called from note_cycle) reads each later
report: an artifact of the AI's the attempt ledger (planner_attempts) last saw
answered ok, still loose and with no job waiting, is booked "done, nothing
changed" (record_no_effect). DISPLAY_STREAK (the ledger's LEDGER_STREAK) in a
row hold that item onto that display a game day (and an hour of real time, the
ledger's floor), each more a season, doubling to the ledger's cap; said once
with the bridge's reasons (why_not). The rule skips a held pair and an
artifact whose job waits, and goes on to the next.

(fix148 X6) The ledger keeps LEDGER_KEEP (24) records and prunes the holds
ending first, so M artifacts on N displays pushed each other's pair holds out
and the rule went round them again. The ITEM is held in the rule's own record
(Memory.repeat_book["artifact_items"], ITEM_KEEP items at most), not the
ledger: while the report's why_not names a cause on the item's own side
(ITEM_SIDE_WHY: in a container, out of the citizens' reach, near a danger:
no display helps), and once its no-effect streak held it on ITEM_STREAK_DISPLAYS
different displays. Each hold lasts the longer of its game days and its real
minutes (a game day passes in 15-40 real seconds), doubling per hold to the caps;
it ends at its time, never on a toggle (a side cause's hold is flat: the
report says it each cycle; the streak's doubles). An artifact the report marks so is
skipped the same cycle, before any hold.

(0.106) With the feature artifacts on (artifacts_on, brain/features/f_artifacts.py)
the display part of the rule is the feature's: the artifact is assigned to the
display as the game's menu does, from a bin too. Only the secrets and the claims
are this rule's then. Everything above about jobs and holds is the switch off."""

from __future__ import annotations

from digest import _d, _l, game_text
from planner_core import Proposal, abs_tick, queued, stone_short

__all__ = ["artifact_rooms", "display_room", "_artifact_rule", "artifacts_line", "ARTIFACT_LOCATIONS",
           "note_display_tries", "display_held", "DISPLAY_NO_EFFECT_WHY", "DISPLAY_FIRST_HOLD_DAYS",
           "DISPLAY_LONG_HOLD_DAYS", "ITEM_SIDE_WHY", "item_held", "hold_item", "ITEM_BOOK",
           "note_display_result", "streak_displays", "RESULT_TRIES"]

# (item5) the no-effect back-off (module constants: PLANNER_CONFIG's keys are pinned)
DISPLAY_NO_EFFECT_WHY = "still not on display after its put-on-display job"
DISPLAY_FIRST_HOLD_DAYS = 1       # the streak's first hold: a game day (the ledger's real-minute floor beside it)
DISPLAY_LONG_HOLD_DAYS = 84       # each one after: a season, doubling to the ledger's cap
# (fix148 X6) the item's own hold (the rule's record, not the ledger)
ITEM_BOOK = "artifact_items"
ITEM_SIDE_WHY = ("in_container", "unreachable", "near_danger")   # the report's why_not codes on the item's side
ITEM_STREAK_DISPLAYS = 2          # the no-effect streak held it on this many displays: the item held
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


def _display_action(item_id, building_id) -> dict:
    return {"type": "display_artifact", "item_id": item_id, "building_id": building_id}


def display_held(memory, s: dict, item_id, building_id, cfg=None):
    """(item5) (days left, record) while the attempt ledger holds this item onto
    this display, else None (no memory, the ledger unreadable: not held)."""
    if memory is None:
        return None
    try:
        from planner_attempts import ledger_wait
        p = Proposal("artifact_display", _display_action(item_id, building_id), "", 7)
        return ledger_wait(memory, p, s, abs_tick(s), cfg)
    except Exception:  # noqa: BLE001
        return None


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


def _side_why(r: dict) -> str:
    return next((c for c in _l(r.get("why_not")) if c in ITEM_SIDE_WHY), "")


def _note_streak_display(memory, s, iid, bid, n_displays=None) -> bool:
    """(fix148 X6) The displays the no-effect streak held this item on (the
    rule's record); True once ITEM_STREAK_DISPLAYS different ones, (item16)
    or every display the fort has where it has fewer (A: one display)."""
    book = _item_book(memory)
    k = str(iid)
    rec = book.get(k) if isinstance(book.get(k), dict) else {}
    ds = [d for d in _l(rec.get("d")) if isinstance(d, int)]
    if bid not in ds:
        ds = (ds + [bid])[-4:]
    rec = dict(rec, d=ds)
    rec.setdefault("at", abs_tick(s))
    book[k] = rec
    return len(ds) >= streak_displays(n_displays)


def streak_displays(n_displays=None) -> int:
    """(item16) The displays the streak must hold the item on before the item
    itself is held: ITEM_STREAK_DISPLAYS, or all of them where fewer (at least 1)."""
    n = _id(n_displays)
    return ITEM_STREAK_DISPLAYS if n is None else max(1, min(ITEM_STREAK_DISPLAYS, n))


# (item16) Fort A 0.105.150: item 24192 given 18 put-on-display jobs on building 532 in ten
# minutes, item 39219 19, each answered ok with the bridge's `tries` going up; the report never
# showed the try settled (a job waiting), so no no-effect was booked. The answers count here.
RESULT_TRIES = 3
RESULT_BOOK = "artifact_results"     # {item: {b: the display, n: ok answers on it in a row}}


def note_display_result(a: dict, r: dict, s: dict, memory, now=None):
    """(item16) A display_artifact answer: ok with the bridge's tries at
    RESULT_TRIES or more, the same (item, display) this many answers in a row
    here: the item held ("streak"). Returns the hold's record when one began."""
    a, r = _d(a), _d(r)
    if a.get("type") != "display_artifact" or a.get("dry_run") or memory is None or r.get("ok") is not True:
        return None
    iid = _id(r.get("item_id")) if _id(r.get("item_id")) is not None else _id(a.get("item_id"))
    bid = _id(r.get("building_id")) if _id(r.get("building_id")) is not None else _id(a.get("building_id"))
    if iid is None or bid is None:
        return None
    from planner_backoff import repeat_book
    book = repeat_book(memory, RESULT_BOOK)
    k = str(iid)
    rec = _d(book.get(k))
    n = int(rec.get("n") or 0) + 1 if rec.get("b") == bid else 1
    book[k] = {"b": bid, "n": n}
    while len(book) > ITEM_KEEP:
        del book[next(iter(book))]
    tries = _id(r.get("tries"))
    if n < RESULT_TRIES or tries is None or tries < RESULT_TRIES:      # an older bridge: no tries, the ledger alone
        return None
    got = hold_item(memory, s, iid, "streak", f"{n} put-on-display jobs on building {bid}, none shown"[:60])
    if got is not None:
        book.pop(k, None)
    return got


def _pending(r: dict) -> bool:
    return _d(r.get("display")).get("pending") is True or "job_pending" in _l(r.get("why_not"))


def note_display_tries(s: dict, memory, cfg=None) -> list:
    """(item5) Bookkeeping from a fresh report: each artifact of the AI's still
    loose, no job waiting, whose last display attempt the ledger saw answered ok
    before this report was read: "done, nothing changed". Returns the notes (the
    streak's hold, said once with the bridge's reasons)."""
    a = _d(_d(s).get("artifacts"))
    if not a or memory is None:
        return []
    now = abs_tick(s)
    if not isinstance(now, int):
        return []
    from planner_attempts import LEDGER_STREAK, attempt_key, ledger_book, record_no_effect
    read_at = _id(a.get("read_at"))
    book = ledger_book(memory)
    bids = [_id(d.get("id")) for d in _l(a.get("displays")) if isinstance(d, dict) and _id(d.get("id")) is not None]
    out = []
    for r in _l(a.get("artifacts")):
        if not isinstance(r, dict) or not r.get("mine") or r.get("state") != "loose" or _pending(r):
            continue
        iid = _id(r.get("item_id"))
        if iid is None:
            continue
        info_b = _id(_d(r.get("display")).get("building_id"))
        for bid in ([info_b] if info_b is not None else []) + [b for b in bids if b != info_b]:
            action = _display_action(iid, bid)
            key = attempt_key(action)
            rec = _d(book.get(key))
            at = rec.get("at")
            if rec.get("o") != "ok" or not isinstance(at, int) or at > now:
                continue
            if read_at is not None and read_at < at:
                continue                     # this section was read before the attempt (a cached one)
            s_next = int(rec.get("ns") or 0) + 1
            base = DISPLAY_FIRST_HOLD_DAYS if s_next <= LEDGER_STREAK else DISPLAY_LONG_HOLD_DAYS / 2
            p = Proposal("artifact_display", action, "", 7)
            got = record_no_effect(memory, key, now, s, {"ledger_backstop_days": base}, DISPLAY_NO_EFFECT_WHY, p)
            if (isinstance(got, dict) and isinstance(got.get("u"), int) and got["u"] > now
                    and _note_streak_display(memory, s, iid, bid, len(bids))
                    and hold_item(memory, s, iid, "streak", DISPLAY_NO_EFFECT_WHY)):
                name = game_text(r.get("name") or "an artifact", 40)
                need = streak_displays(len(bids))
                out.append(f"artifact_display: {name} stayed off display on "
                           f"{f'{need}+ displays' if need > 1 else 'the only display'}: the "
                           "artifact itself is held (a week of game time and 6 real hours at least), whatever display")
                got["say"] = False
                break
            if isinstance(got, dict) and got.get("say"):
                got["say"] = False           # said here, with the bridge's reasons, instead of the ledger's line
                name = game_text(r.get("name") or "an artifact", 40)
                why = game_text(r.get("why"), 160) if isinstance(r.get("why"), str) and r.get("why") else ""
                out.append(f"artifact_display: {name} was given a put-on-display job {got.get('x') or s_next} "
                           f"times and is still not on display ({why or 'the job was gone by the next report: look in the game'}); "
                           f"held: asked again in a game day, then a season, unless it goes on display")
    return out


def _artifact_rule(s: dict, cfg: dict, proposals: list, notes: list, rules_: dict, memory=None) -> None:
    """(item 12) An artifact of the AI's put on display in the AI's safest
    room: on furniture with room, else furniture built there, else pedestals
    ordered. Notes for artifacts claimed by other civs and for no safe room."""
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
    if not rules_.get("display_artifacts", True):
        return
    if cfg.get("artifacts_on"):
        return                                          # (0.106) f_artifacts shows them
    loose = [r for r in arts if r.get("mine") and r.get("state") == "loose" and _id(r.get("item_id")) is not None]
    waiting = [r for r in loose if _pending(r)]       # (item5) its job waits: not asked again
    loose = [r for r in loose if not _pending(r)]
    if not loose and waiting:
        return
    if not loose:
        return
    # (fix148 X6) the item's own side: a cause no display helps (held a while,
    # in the rule's record), and an item held by its streak on two displays
    free_ = []
    for r in loose:
        side = _side_why(r)
        if side:
            hold_item(memory, s, r["item_id"], "side", side)
            continue
        if item_held(memory, s, r["item_id"]) is not None:
            continue
        free_.append(r)
    if not free_:
        return
    loose = free_
    loose.sort(key=lambda r: (not r.get("claimed_by"), _id(r.get("id")) or 0))     # the claimed ones first
    rooms = artifact_rooms(a, cfg)
    if not rooms:
        notes.append(f"{len(loose)} of the fort's artifacts wait in store: none of the AI's temples, libraries, "
                     "taverns or halls is shut in by doors to show them in")
        return
    ok_zones = {r["zone_id"]: r for r in rooms}
    mine = [d for d in _l(a.get("displays")) if isinstance(d, dict) and d.get("ai") and _id(d.get("id")) is not None
            and d.get("zone_id") in ok_zones]
    room_left = [d for d in mine if d.get("built") and int(d.get("items") or 0) < _holds(d, cfg)]
    art = loose[0]
    if room_left:
        if not _d(a.get("api")).get("display_job", True):
            notes.append("this DF has no put-on-display job: the artifacts stay in store")
            return
        room_left.sort(key=lambda d: (rooms.index(ok_zones[d["zone_id"]]), int(d.get("items") or 0), d["id"]))
        # (item5) the first pair (artifact, display) the attempt ledger doesn't hold
        pair = next(((r, d) for r in loose for d in room_left
                     if display_held(memory, s, r["item_id"], d["id"], cfg) is None), None)
        if pair is None:
            return                                      # every one held: said once when the hold began
        art, d = pair
        name = game_text(art.get("name") or "an artifact", 40)
        room = ok_zones[d["zone_id"]]
        why = (f"{name} goes on display in the {display_room(room)} (behind doors"
               + ("" if room.get("visitors") else ", no visitors") + ")")
        if art.get("claimed_by"):
            why += f"; {_claimed_words(art)} claim it"
        proposals.append(Proposal("artifact_display", {"type": "display_artifact", "item_id": art["item_id"],
                                                       "building_id": d["id"]}, why, 7))
        return
    if any(not d.get("built") for d in mine):
        return                                          # one is being built: wait for it
    free = _d(a.get("free"))
    kind = "case" if int(free.get("case") or 0) > 0 else ("pedestal" if int(free.get("pedestal") or 0) > 0 else None)
    room = rooms[0]
    if kind:
        proposals.append(Proposal("artifact_furniture", {"type": "place_display", "zone_id": room["zone_id"],
                                                         "kind": kind},
                                  f"{len(loose)} of the fort's artifacts wait in store: a "
                                  f"{'display case' if kind == 'case' else 'pedestal'} in the "
                                  f"{display_room(room)} to show them", 7))
        return
    if queued(s, {"stone_pedestal"}) or stone_short(s, cfg["artifact_pedestal_stone_min"]):
        return
    proposals.append(Proposal("artifact_pedestals", {"type": "work_order", "recipe": "stone_pedestal",
                                                     "amount": max(1, min(cfg["artifact_pedestals_max"], len(loose)))},
                              f"{len(loose)} of the fort's artifacts wait in store and no pedestal is free: "
                              "make stone pedestals to show them on", 8, True))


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
