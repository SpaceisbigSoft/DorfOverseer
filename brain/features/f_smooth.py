"""(0.109.1) Smoothing kept to the hands there are, and off what is still to be built (lua/ai-feat-smooth.lua).

The night of 24 Dec, forts A, B, C, F: 2,650 to 4,300 smoothing jobs open in each for one or two free
hands, and 60 to 170 buildings suspended ("Waiting for carve/smooth/engrave"), 28 of them beds in C
with 16-21 dwarves without a bedroom, the oldest for 1,600 days.

  smooth_tidy  jobs under what is not yet built set aside until it stands; past `smooth_per_hand`
               for each grown dwarf (smooth_min..smooth_max) and half as many again, the oldest set aside
               down to it; under half of it, marked again. Nothing is lost: the tiles are in the save.
  polish       (the filter) no further level smoothed while there is that much open or set aside.
"""

from __future__ import annotations

from digest import _d
from planner_core import Proposal
from util import int_or_none as _int

RULE = "smooth_tidy"
CONFIG = {
    "smooth_on": True,
    "smooth_per_hand": 4,       # open smoothing and engraving jobs for each grown dwarf
    "smooth_min": 40,
    "smooth_max": 200,
    "smooth_tidy_cooldown_ticks": 1200,
}


def _section(s: dict) -> dict:
    x = _d(s.get("smoothing"))
    return {} if x.get("error") or "smoothing" in _d(s.get("_errors")) else x


def cap(s: dict, cfg: dict) -> int:
    c = {k: cfg.get(k, v) for k, v in CONFIG.items()}
    hands = _int(_d(s.get("labor")).get("adults")) or _int(_d(s.get("dwarves")).get("total")) or 0
    return max(c["smooth_min"], min(c["smooth_max"], hands * c["smooth_per_hand"]))


def tidy_rule(s, ctx, proposals, notes) -> None:
    x, most = _section(s), cap(s, ctx.cfg)
    n, sites, ready = (_int(x.get(k)) or 0 for k in ("open", "sites", "ready"))
    why = []
    if sites:
        why.append(f"{sites} smoothing job(s) lie under what is still to be built and hold it up: set aside until it stands")
    if n - sites > most * 3 // 2:
        why.append(f"{n} smoothing jobs are open, more than the hands can do: the oldest set aside, down to {most}")
    elif ready and (n - sites) * 2 <= most:
        why.append(f"{n - sites} smoothing job(s) open and {ready} set aside: marked again, up to {most}")
    if why:
        proposals.append(Proposal(RULE, {"type": "smooth_tidy", "cap": most}, "; ".join(why), 4))


def polish_filter(s, ctx, proposals, notes) -> None:
    x = _section(s)
    if (_int(x.get("open")) or 0) + (_int(x.get("later")) or 0) >= cap(s, ctx.cfg):
        proposals[:] = [p for p in proposals if p.action.get("type") != "polish"]


def off_rule(s, ctx, proposals, notes) -> None:
    if _int(_section(s).get("later")):
        proposals.append(Proposal(RULE, {"type": "smooth_tidy", "all": True},
                                  "smooth_on is off: the smoothing set aside is marked again", 7))


FEATURE = {
    "name": "smooth",
    "config": CONFIG,
    "rules": [("works", tidy_rule), ("filter", polish_filter)],
    "off": off_rule,
    "classes": {RULE: "survival"},
    "sections": {"smoothing": {}},
    "words": {RULE: "smoothing set aside or marked again"},
    "themes": {RULE: "beds before smooth floors"},
    "limit_exempt": [RULE],
}
