"""(fix148) Holds for actions answered ok that changed nothing, kept out of
planner_core_outcomes and planner_military (their names, code and sizes are
pinned: tests/test_r7_d3.py, test_r7_d5.py); planner_core_outcomes and
planner_cycle reach this module through a local import.

X1 moon_cell: a release that let nobody out (a drawbridge that stays up,
cells kept) held a game day and real minutes, doubling (moon_release_held,
read by planner_threats).
X5 assign_kit: a hand-out that assigned nothing, or after which as many
armour places stand empty, booked "done, nothing changed" on the attempt
ledger (record_no_effect): held from the ledger's streak on, in game days and
real minutes both."""

from __future__ import annotations

from digest import _d, _l
from planner_attempts import KIT_BACK, KIT_NONE
from planner_core_base import TICKS_PER_DAY


def note_outcome(a: dict, r: dict, state: dict, memory, now: int) -> None:
    """From planner_core_outcomes._record_any_outcome: a moon_cell release's
    effect, an assign_kit hand-out's count."""
    a = _d(a)
    if a.get("dry_run"):
        return
    if a.get("type") == "moon_cell" and a.get("release"):
        _moon_release_outcome(a, r, state, memory, now)
    elif a.get("type") == "assign_kit":
        _assign_kit_outcome(a, r, state, memory, now)


# (fix148 X1) a moon_cell release answered ok that let nobody out (only errors:
# "the drawbridge of X's cell stays up", or cells kept): held a game day and
# MOON_RELEASE_FIRST_MINUTES real minutes, doubling per one in a row (at most
# MOON_RELEASE_MAX_DAYS / _MAX_MINUTES). D, 30 Nov: re-asked every cycle for
# 395 min. Kept in Memory.repeat_book["moon_release"][variant]; a release that
# let anyone out (or a dead one's cell freed) clears it. Read by planner_threats.
MOON_RELEASE_BOOK = "moon_release"
MOON_RELEASE_FIRST_MINUTES = 15
MOON_RELEASE_MAX_DAYS = 8
MOON_RELEASE_MAX_MINUTES = 120


def moon_release_variant(a: dict) -> str:
    a = _d(a)
    return "all" if a.get("all") else "dead_only" if a.get("dead_only") else "plain"


def _moon_release_outcome(a: dict, r: dict, state: dict, memory, now: int) -> None:
    from planner_backoff import real_ticks, repeat_book
    r = _d(r)
    if r.get("ok") is not True or not isinstance(now, int):
        return
    book = repeat_book(memory, MOON_RELEASE_BOOK)
    key = moon_release_variant(a)
    released = _l(r.get("released"))
    dead = r.get("dead") if isinstance(r.get("dead"), int) else 0
    errors, kept = _l(r.get("errors")), _l(r.get("kept"))
    if released or dead > 0 or not (errors or kept or r.get("no_effect")):
        book.pop(key, None)
        return
    old = _d(book.get(key))
    n = min(int(old.get("n") or 0) + 1, 10)
    days = min(MOON_RELEASE_MAX_DAYS, 2 ** (n - 1))
    mins = min(MOON_RELEASE_MAX_MINUTES, MOON_RELEASE_FIRST_MINUTES * 2 ** (n - 1))
    why = str(errors[0] if errors else (f"kept: {kept[0]}" if kept else r.get("note") or "nothing let out"))[:160]
    book[key] = {"n": n, "at": now, "until": now + max(days * TICKS_PER_DAY, real_ticks(state, mins)), "why": why}


def moon_release_held(memory, a: dict, now: int) -> dict | None:
    """(fix148 X1) The no-effect hold on this release variant ({n, until, why}), or None."""
    rec = _d(_d(_d(getattr(memory, "repeat_book", None)).get(MOON_RELEASE_BOOK)).get(moon_release_variant(a)))
    until, at = rec.get("until"), rec.get("at")
    if not isinstance(until, int) or not isinstance(at, int) or not isinstance(now, int) or at > now or now >= until:
        return None
    return rec


# (fix148 X5, 90b43a49) assign_kit was asked once a game day for hours with no
# back-off: an ok hand-out (DF taking the armour back, or the places filling
# again) is judged on the next report (note_kit_tries, from planner_cycle.note_cycle).
ASSIGN_KIT_BOOK = "assign_kit"
KIT_STAYS_DAYS = 3


def _assign_kit_outcome(a: dict, r: dict, state: dict, memory, now: int) -> None:
    from planner_backoff import repeat_book
    r = _d(r)
    if r.get("ok") is not True or not isinstance(now, int):
        return
    kit = _d(_d(_d(_d(state).get("military")).get("gear")).get("kit"))
    book = repeat_book(memory, ASSIGN_KIT_BOOK)
    trial = _kit_rested(memory, a)
    book.clear()
    book.update({"at": now, **({"trial": trial} if trial else {}), "action": {k: v for k, v in a.items() if k != "dry_run"},
                 "assigned": r.get("assigned") if isinstance(r.get("assigned"), int) else None,
                 "fillable": int(kit.get("fillable") or 0) if kit else None})


def note_kit_tries(s: dict, memory) -> None:
    """(planner_cycle.note_cycle, before the plan) The last ok assign_kit judged
    once on this report: nothing assigned, or the fillable armour places not
    fewer than before, is "done, nothing changed" on the attempt ledger (held
    from LEDGER_STREAK in a row on: select() reads it through ledger_wait)."""
    kit = _d(_d(_d(_d(s).get("military")).get("gear")).get("kit"))
    _assign_kit_judge(s, memory, kit)


def _assign_kit_judge(s: dict, memory, kit: dict) -> None:
    if memory is None:
        return
    from planner_backoff import repeat_book
    from planner_core_base import abs_tick
    book = repeat_book(memory, ASSIGN_KIT_BOOK)
    at, now = book.get("at"), abs_tick(s)
    if not isinstance(at, int) or book.get("judged") or not at < now:
        return
    act = book.get("action") if isinstance(book.get("action"), dict) else None
    if act is None:
        return
    trial = book.get("trial")
    if trial and not book.get("booked"):   # (r3) it rested already: it rests again till this one is seen to stay
        book["booked"] = True
        _kit_none(memory, act, now, s, trial)
    assigned, before = book.get("assigned"), book.get("fillable")
    now_fill = int(_d(kit).get("fillable") or 0)
    none = (isinstance(assigned, int) and assigned <= 0) or (
        isinstance(before, int) and now_fill > 0 and now_fill >= before)
    if not none:
        # (r3) looked at till KIT_STAYS_DAYS are over: DF took the armour back a day later, and the next hand-out
        # went out as if nothing had been (46 in half a year of the answering replay)
        if now - at >= KIT_STAYS_DAYS * TICKS_PER_DAY:
            from planner_attempts import attempt_key, record_effect
            book["judged"] = True
            record_effect(memory, attempt_key(act))
        return
    book["judged"] = True
    if trial:
        return
    # (no word the ledger's fingerprint reads as space or people: a changed one would end the streak)
    _kit_none(memory, act, now, s, KIT_NONE if isinstance(assigned, int) and assigned <= 0 else
              KIT_BACK + ": as many places without armour as before")


def _kit_none(memory, act: dict, now: int, s: dict, why: str) -> None:
    from planner_attempts import attempt_key, record_no_effect
    from planner_core import Proposal
    act = {k: v for k, v in act.items() if k != "dry_run"}
    record_no_effect(memory, attempt_key(act), now, s, None, why, Proposal("assign_kit", act, "", 3))


def _kit_rested(memory, act: dict) -> str:
    """The word its last rest was for, or ""."""
    from planner_attempts import LEDGER_STREAK, NO_CHANGE, attempt_key, ledger_book
    rec = _d(ledger_book(memory).get(attempt_key(act)))
    why = str(rec.get("w") or rec.get("nw") or "")
    return why if why.startswith(NO_CHANGE) and int(rec.get("s") or rec.get("ns") or 0) >= LEDGER_STREAK else ""
