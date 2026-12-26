"""(0.109.1) Smoothing kept to the hands there are (lua/ai-feat-smooth.lua).

The night of 24 Dec, forts A, B, C, F: 2,650 to 4,300 smoothing jobs open in each for one or two free
hands, many under furniture not yet built, which is held up by them.

  smooth_tidy  past `smooth_per_hand` for each grown dwarf (smooth_min..smooth_max) and half as many
               again, the oldest set aside down to it; under half of it, marked again. Nothing is lost:
               the tiles are in the save. While on, the builder marks no floor under what is not yet
               built: it is marked once that stands. What was marked before: the marks feature.
  polish       (the filter) no further level smoothed while there is that much open or set aside; (0.109.2)
               in the rooms people use: a store's or corridor's backlog holds no dining hall up.
(0.109.2, smooth_worth_on) What goes first when hands are few is the room's worth (lua/ai-feat-decor.lua):
the nobles' own, dining, temple, tavern, bedrooms; workshops, corridors and stores last.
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
    "smooth_worth_on": True,    # the rooms worth most first; off: by age alone
    "smooth_tidy_cooldown_ticks": 1200,
}


def _section(s: dict) -> dict:
    x = _d(s.get("smoothing"))
    return {} if x.get("error") or "smoothing" in _d(s.get("_errors")) else x


def cap(s: dict, cfg: dict) -> int:
    c = {k: cfg.get(k, v) for k, v in CONFIG.items()}
    hands = _int(_d(s.get("labor")).get("adults")) or _int(_d(s.get("dwarves")).get("total")) or 0
    return max(c["smooth_min"], min(c["smooth_max"], hands * c["smooth_per_hand"]))


def no_room(s: dict, cfg: dict, memory, more: int) -> str:
    """(0.113) Why `more` tiles marked now would be set aside again at the next look ("": they would stay). Game 4: the
    same 242 tiles of a tomb hall marked by engrave_project and dropped by smooth_tidy a day later, three times in 28 days."""
    from types import SimpleNamespace
    x = _section(s)
    if not cfg.get("smooth_on", True) or _int(x.get("open")) is None:
        return ""
    most = cap(s, cfg)
    if cfg.get("showhalls_on") and _d(s.get("show_halls")).get("halls"):
        from features import f_showhalls
        most = f_showhalls.tidy_cap(s, SimpleNamespace(cfg=cfg, memory=memory), most)
    n = _int(x.get("open")) or 0
    return f"{n} smoothing jobs are open and the hands do {most}" if n + more > most * 3 // 2 else ""


def tidy_rule(s, ctx, proposals, notes) -> None:
    x, most = _section(s), cap(s, ctx.cfg)
    n, ready = (_int(x.get(k)) or 0 for k in ("open", "ready"))
    hall, heap = False, 0
    if ctx.cfg.get("showhalls_on") and _d(s.get("show_halls")).get("halls"):
        # (0.110 6.3) hall by hall: what lies aside of halls is dropped, they are asked for one by one; few marks beside
        from features import f_showhalls
        hall = f_showhalls.in_hand(s, ctx.memory) is not None
        most = f_showhalls.tidy_cap(s, ctx, most)
        heap = _int(x.get("halls")) or 0 if hall else 0
    # (by the rooms' worth, so not without it)
    drop = ctx.cfg.get("finished_on") is True and bool(ctx.cfg.get("smooth_worth_on", True))      # (0.110 3.4) no heap: 2,902 tiles lay aside on 24 Dec, 71 came back in 200 days
    spare = _int(x.get("spare")) or 0 if drop else 0
    if n > most * 3 // 2:
        why = f"{n} smoothing jobs are open, more than the hands can do: the oldest set aside, down to {most}"
    elif heap:
        why = f"{heap} smoothing job(s) of the halls set aside: dropped, the halls are finished one by one"
    elif ready > spare and n * 2 <= most:
        why = f"{n} smoothing job(s) open and {ready - spare} set aside: marked again, up to {most}"
    elif spare:
        why = f"{spare} tiles of stores, workshops and corridors lie set aside to be smoothed: let go"
    elif x.get("mode") is False:
        why = "smooth_on is on: smoothing kept to the hands there are"
    else:
        return
    action = {"type": "smooth_tidy", "cap": most}
    if not ctx.cfg.get("smooth_worth_on", True):
        action["worth"] = False
    if hall:
        action["forget"] = True
    if drop:
        action["drop"] = True
    proposals.append(Proposal(RULE, action, why, 4))


def polish_filter(s, ctx, proposals, notes) -> None:
    x = _section(s)
    n = _int(x.get("good")) if ctx.cfg.get("smooth_worth_on", True) else None
    if n is None:
        n = (_int(x.get("open")) or 0) + (_int(x.get("later")) or 0)
    if n >= cap(s, ctx.cfg):
        proposals[:] = [p for p in proposals if p.action.get("type") != "polish"]


def off_rule(s, ctx, proposals, notes) -> None:
    x = _section(s)
    if _int(x.get("ready")) or x.get("mode") is True:
        proposals.append(Proposal(RULE, {"type": "smooth_tidy", "all": True},
                                  "smooth_on is off: the smoothing set aside is marked again", 7))


FEATURE = {
    "name": "smooth",
    "config": CONFIG,
    "rules": [("works", tidy_rule), ("filter", polish_filter)],
    "off": off_rule,
    "classes": {RULE: "survival", "free_miners": "survival"},
    "sections": {"smoothing": {}},
    "words": {RULE: "smoothing set aside or marked again",
              "free_miners": "give the miners kept to digging their other work back"},
    "themes": {RULE: "smoothing the hands can do"},
    "limit_exempt": [RULE],
}
