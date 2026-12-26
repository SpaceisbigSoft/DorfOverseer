"""(0.116c) What a refusal has told, kept by the rule that asked (the seventh game, 26 Dec: 387 refusals in 91 texts).

  inside_well_rest   an ordinary well where the surface freezes is looked for under the fort's own floors only. That search
                     found nothing 24 times in five forts' first year: such a drop is no thing that comes with a new level or
                     a new dwarf, and both ended the general wait (2 to 5 days apart). Asked again after well_retry_days;
                     the winter cistern, the cavern well and the water zone go on beside it.
  shelter_days       "found no inside tiles" is the answer on a fort's first two days, before anything is dug; the third try
                     came 28 days later in all five forts (day 44). Every three days, till there is a floor inside.
  shop_needs_level   a shop placed on free floor, refused three times for want of room: no floor frees itself, so its
                     level is dug (War-hold: no leatherworks after 12 refusals in 78 days, 8 soldiers without a waterskin).
"""
from __future__ import annotations

from digest import _d

SHELTER_EARLY_DAYS, SHELTER_EARLY_TRIES = 3, 12
SHOP_TRIES = 3


def inside_well_rest(memory, now: int, days: int) -> int:
    """Days left before the fort's own floors are searched again for a well (0: now)."""
    why = str(getattr(memory, "well_failure", "") or "")
    last = _d(getattr(memory, "last_fired", None)).get("well")
    if "looks only inside the fort" not in why or "ran out of time" in why or not isinstance(last, int):
        return 0
    left = last + int(days) * 1200 - now
    return -(-left // 1200) if 0 < left <= int(days) * 1200 else 0


def note_shelter(memory, reply: dict) -> None:
    ext = getattr(memory, "ext", None)
    if not isinstance(ext, dict):
        return
    if "no inside tiles" in str(_d(reply).get("error") or ""):
        ext["shelter_none_dug"] = True
    else:
        ext.pop("shelter_none_dug", None)


def shelter_days(memory, days: int) -> int:
    """The wait before the next try, no longer than SHELTER_EARLY_DAYS while the fort had no floor to shelter in."""
    if _d(getattr(memory, "ext", None)).get("shelter_none_dug") is True \
            and int(getattr(memory, "shelter_attempts", 0) or 0) < SHELTER_EARLY_TRIES:
        return min(days, SHELTER_EARLY_DAYS)
    return days


def shop_needs_level(memory, action: dict) -> bool:
    """This shop was refused SHOP_TRIES times in a row for want of floor (the attempt ledger's own count)."""
    from planner_attempts import LEDGER_BOOK, attempt_key
    rec = _d(_d(_d(getattr(memory, "repeat_book", None)).get(LEDGER_BOOK)).get(attempt_key(action)))
    why = str(rec.get("w") or "")
    return rec.get("o") == "refused" and int(rec.get("n") or 0) >= SHOP_TRIES and why.startswith("no free") and "floor" in why
