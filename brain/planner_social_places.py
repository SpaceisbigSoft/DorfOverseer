"""planner_social_places (0.105.113 item9): the taverns and temples drawn
together when the fort has more than its size needs.

B "Monastery", 24 Nov 23:30-23:40 (state.json, probe i9-rec): 35 citizens,
94 a season before (timeline.csv), and every place built for the 94 still
open: 3 taverns, 5 temples (two to all gods, three to one god each), 2
guildhalls, a library, 4 hospitals. DF sends each idle dwarf to one of them:
11 idle in 6 locations and the barracks, never more than 3 in one, 4 in no
zone. 26 of 35 badly missed friends (8 of them soldiers), 21 of those with
3 or more close friends they never met; 40-50% of the fort unhappy or
worse. Drink was not short (DrinkAlcohol badly 0), the squads were off duty
(0.105.97's leisure), the recreation burrow already kept one tavern and one
temple (0.105.110) but held 2-8 of the 35.

So: one tavern and one temple for every `social_places_per` (40) citizens
(one at least, `social_halls_max` at most); the others' zones made inactive
(DF's zone screen) by the bridge (lua/ai-society-burrows.lua
social_consolidate: the best kept, as the recreation burrow ranks them, the
player's own choices never touched: `player_kept`, kept besides), so the idle meet in the ones kept. The
ones the AI retired are set going again when the fort grows past a quarter
more than the open ones serve (`per` x open + `per` // 4: no flapping at
the line). Temples only while an open one serves all gods (a temple to one
god retired would leave its worshippers none). Guildhalls, the library and
hospitals are never touched.

(0.119 night) A pious fort (Piety `temple_more_piety`, 50, and up) keeps as
many temples open as its Piety raises (1 + Piety // 50, as next_temple), once
it has ten citizens for each beyond the first: the Monastery (Piety +150,
night of 28 Dec) shut its best one, worth 15,894, for a year. The temples it
digs for its gods once it is at its cap (planner_ownworks) stay open beside
these, up to `social_halls_max` in all.

Config keys read with defaults (PLANNER_CONFIG is pinned by r7 d6):
`social_places_per` 40, `social_places_on` True.
"""

from __future__ import annotations

import math

from digest import _d, _l
from planner_core import Proposal

__all__ = ["social_places_keep", "pious_temples", "social_places_plan", "_social_places_rule"]


def social_places_keep(citizens: int, cfg: dict) -> int:
    """How many taverns (and temples) a fort of `citizens` keeps open."""
    per = max(1, int(cfg.get("social_places_per", 40)))
    return max(1, min(int(cfg.get("social_halls_max", 6)), math.ceil(max(0, citizens) / per)))


def _piety(s: dict) -> float:
    return float(_d(_d(s.get("settings")).get("traits")).get("piety", 0) or 0)


def pious_temples(citizens: int, piety: float, cfg: dict) -> int:
    """(0.119 night) The temples a pious fort of `citizens` keeps open whatever its size asks (0: not pious)."""
    if piety < cfg.get("temple_more_piety", 50):
        return 0
    return min(int(cfg.get("social_halls_max", 6)), 1 + int(piety // 50), 1 + max(0, citizens) // 10)


def own_temples(memory) -> int:
    """(0.119 rooms) The temples a fort at its cap dug for the gods of its own (planner_ownworks)."""
    n = _d(_d(_d(getattr(memory, "ext", None)).get("ownworks")).get("n")).get("god")
    return n if isinstance(n, int) and not isinstance(n, bool) and n > 0 else 0


def _target(active: int, retired: int, citizens: int, cfg: dict, piety: float = 0, own: int = 0) -> int:
    """The open count wanted of one kind: down to the keep when more are
    open; up (from the AI's retired) when the fort has grown past the open
    ones by a quarter of `per`; else as it is."""
    per = max(1, int(cfg.get("social_places_per", 40)))
    keep = max(social_places_keep(citizens, cfg), pious_temples(citizens, piety, cfg))
    if own:                                                  # (dug beside those: no other is shut for them, none opened)
        keep = max(keep, min(active, keep + own, int(cfg.get("social_halls_max", 6))))
    if active > keep:
        return keep
    pious = pious_temples(citizens - 3, piety, cfg)          # (three citizens past the line: no flapping at it)
    if retired > 0 and active < pious:
        return min(active + retired, pious)
    if retired > 0 and citizens > active * per + per // 4:
        return min(active + retired, max(keep, active + 1))
    return active


def social_places_plan(s: dict, cfg: dict, memory=None) -> dict | None:
    """{taverns, temples, open_taverns, open_temples, retired_taverns,
    retired_temples, citizens} when the open taverns or temples should
    change, else None."""
    loc = _d(s.get("locations"))
    if "locations" in (s.get("_errors") or ()) or loc.get("error"):
        return None
    rec = _d(_d(s.get("society")).get("recreation"))
    if rec.get("error"):
        return None
    citizens = int(_d(s.get("dwarves")).get("total") or 0)
    from planner_health_switch import health_on
    if citizens > 0 and health_on(cfg, "health_care_on"):      # (0.110 6.1) 26 of 33 closings came within 5 days of a raid's start
        from planner_recovery import fort_pop
        citizens = int(fort_pop(s) or citizens)
    if citizens <= 0:
        return None
    retired = {x for x in _l(rec.get("retired")) if isinstance(x, int)}
    # the player's (made active again after the AI retired them): kept besides, not counted
    held = {x for x in _l(rec.get("player_kept")) if isinstance(x, int)}
    from planner_taverns import public_ids      # (0.110) the tavern dug for visitors: beside these, never retired
    pub = public_ids(s)
    rows = [e for e in _l(loc.get("list")) if isinstance(e, dict) and _l(e.get("zones")) and e.get("id") not in pub]
    out = {"citizens": citizens}
    change = False
    for kind, key in (("taverns", "INN_TAVERN"), ("temples", "TEMPLE")):
        mine = [e for e in rows if e.get("type") == key]
        open_ = [e for e in mine if not e.get("inactive") and e.get("id") not in held]
        back = [e for e in mine if e.get("inactive") and e.get("id") in retired]
        out["open_" + kind], out["retired_" + kind] = len(open_), len(back)
        if not open_:
            out[kind] = 1                 # none open: the bridge keeps the best one (or has none)
            change = change or bool(back)
            continue
        piety = _piety(s) if kind == "temples" else 0
        t = _target(len(open_), len(back), citizens, cfg, piety, own_temples(memory) if kind == "temples" else 0)
        # a temple to one god retired leaves its worshippers none: only while an
        # open temple serves all gods (one the bridge keeps first)
        if kind == "temples" and t < len(open_) and not any(e.get("any_deity") for e in open_):
            t = len(open_)
        out[kind] = t
        change = change or t != len(open_)
    return out if change else None


def _social_places_rule(s: dict, cfg: dict, proposals: list | None, memory=None) -> None:
    if proposals is None or not cfg.get("social_places_on", True):
        return
    p = social_places_plan(s, cfg, memory)
    if p is None:
        return
    bwf = _d(_d(_d(s.get("needs")).get("needs")).get("BeWithFriends"))
    badly = int(bwf.get("badly") or 0)
    per = int(cfg.get("social_places_per", 40))
    shrink = p["taverns"] < p["open_taverns"] or p["temples"] < p["open_temples"]
    piety = _piety(s)
    pious = pious_temples(p["citizens"], piety, cfg)
    if shrink:
        why = (f"{p['open_taverns']} tavern(s) and {p['open_temples']} temple(s) open for {p['citizens']} "
               f"citizens (one of each for every {per} is enough): the idle scatter over them and friends "
               f"seldom meet ({badly} badly miss friends): keep {p['taverns']} tavern(s) and {p['temples']} "
               "temple(s), the best, and make the others' zones inactive (set going again when the fort grows)")
    else:
        why = (f"the fort has grown to {p['citizens']} citizens: {p['taverns']} tavern(s) and {p['temples']} "
               f"temple(s) open again (of those the AI retired; {p['open_taverns']} and {p['open_temples']} open now)")
    if pious > social_places_keep(p["citizens"], cfg):
        why += f"; a devout fort (Piety {int(piety):+d}) keeps up to {pious} temples open"
    proposals.append(Proposal("social_places", {"type": "social_places", "taverns": p["taverns"],
                                                "temples": p["temples"]}, why, 4))
