"""(0.111) A small field fertilized with potash: brain/planner_potash.py, lua/ai-feat-potash.lua."""

from __future__ import annotations

import planner_potash as _p
from digest import _d
from planner_core import Proposal


def _off(s, ctx, proposals, notes):
    """Switched off with a field asked for: its flag comes off, or DF's planters would feed it every season."""
    w = _d(s.get("potash_watch"))
    if w.get("plot") is not None and not w.get("error"):
        proposals.append(Proposal("potash_done", {"type": "potash_done"}, "potash is off: the field asks for no more", 7))


FEATURE = {
    "name": "potash",
    "config": dict(_p.CONFIG, potash_make_cooldown_ticks=2 * 1200, potash_feed_cooldown_ticks=7 * 1200, potash_done_cooldown_ticks=1200,
                   potash_fed_cooldown_ticks=1200),
    "rules": [("late", _p.rule)],
    "classes": {k: "expansion" for k in ("potash_make", "potash_feed", "potash_done", "potash_fed")},
    "sections": {"potash_watch": {}},
    "words": {"potash_feed": "potash on a field", "potash_done": "the field asks for no more potash"},
    "themes": {k: "tend the farms" for k in ("potash_make", "potash_feed", "potash_done", "potash_fed")},
    "record": _p.record,
    "off": _off,
}
