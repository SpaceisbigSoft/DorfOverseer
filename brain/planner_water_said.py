"""(0.110 water) A fact of the map is said once, not each time its turn comes round.

Night of 24 Dec, B: "the muddied farm level not asked again: no still, fresh water ..." 125 times, the magma workshop
122, the moat 109; A: one shaft "is kept shut: Paddlecrevice ..." 283 times. The words are the same but for the numbers.
"""

from __future__ import annotations

import re

from planner_core_base import TICKS_PER_DAY, abs_tick

__all__ = ["say_fact"]

FACT_DAYS = 336                # a fact of the map: once a game year
KEEP = 40


def said_on(cfg: dict | None = None) -> bool:
    from util import conf_soft
    return conf_soft(cfg, "water_said_once_on") is True and conf_soft(cfg, "water_on") is not False


def say_fact(s: dict, memory, notes: list, key: str, text: str, days: int = FACT_DAYS, sig: str | None = None,
             cfg: dict | None = None) -> bool:
    """Adds `text` when it is new for `key` (its words, numbers left out, or `sig`) or was last said `days` ago."""
    ext = getattr(memory, "ext", None)
    if not isinstance(ext, dict) or not said_on(cfg):
        notes.append(text)
        return True
    book = ext.setdefault("water", {}).setdefault("said", {})
    now = abs_tick(s)
    sig = (sig if sig is not None else re.sub(r"\d+", "#", text))[:80]
    old = book.get(key)
    # said in this very cycle too: a plan made twice for one report says the same
    if (isinstance(old, list) and len(old) == 2 and old[0] == sig and isinstance(old[1], int)
            and 0 < now - old[1] < days * TICKS_PER_DAY):
        return False
    book[key] = [sig, now]
    if len(book) > KEEP:
        for k in sorted(book, key=lambda k: book[k][1])[:len(book) - KEEP]:
            del book[k]
    notes.append(text)
    return True
