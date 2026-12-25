"""planner_refuse_again (0.111): a standing order of the AI's that an older save took back."""

from __future__ import annotations

from planner_core_base import TICKS_PER_DAY

__all__ = ["refuse_again"]


def refuse_again(s: dict, cfg: dict, memory, now: int, order: str, is_on: bool, asked) -> bool:
    """(0.111) An order the AI switched on and that is off again: ours to switch on once more?

    B's copy (25 Dec 2026) was an autosave from before the switch: the book said "switched on", DF said off, and "left as
    you set it" left 34 marked things outside for good. The same comes after every crash and every older save loaded. In a
    run with nobody at the keyboard no player set it: asked again after disposal_again_days. With a player: only while
    the order was never seen on after it was asked (then it was lost with a save, not set by them).
    disposal_again_on off: as before."""
    if memory is None or not cfg.get("disposal_again_on", True):
        return False
    seen = memory.ext.setdefault("disposal", {}).setdefault("seen_on", {})
    if is_on:
        seen[order] = now
        return False
    if asked is None or 0 <= now - asked < int(cfg.get("disposal_again_days", 2)) * TICKS_PER_DAY:
        return False
    at = seen.get(order)
    return s.get("unattended") is True or not isinstance(at, int) or not asked <= at <= now
