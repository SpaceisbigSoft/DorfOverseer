"""planner_bow_dose (0.118, package 1.7): what a level of shooting costs in bolts, and which link of the range's chain is short.

Games 7 and 8 (B's copy, ten archers, 35 days each): 105, 112 and 162 bolts gone, skill 4.6 to 4.6, 4.6 and 4.7. Read as "they
don't learn". The night of 24 Dec (forts A, B, C, F, 0.109; squads that kept their number from one season's report to the next,
44 seasons): 54,132 bolts gone, 408,000 points of skill gained (ranged_power turned back into skill), 7.5 a bolt, 0.5 to 1.3 levels
a season at 1,000 to 2,300 bolts, with a barracks beside the range. A level costs 500 points and 100 more for each one before it:
960 at skill 4.6, some 128 bolts a man. 105 to 162 bolts for ten are 0.08 to 0.13 of a level: what was seen. So nothing is broken
between the bolt and the skill as far as any log shows; the range gets a tenth of what a level costs.

What holds the bolts back (B, 4 Limestone): 204 logs in store, 3 lots of wood allowed, for wooden bolts are to stay under a
share of the wood ORDERED; 67 bones in 5 stacks, all five kept for moods.
  * `gear_bolts_stock_on` (off, on trial): a military fort with much wood in store (planner_bolts.wood_rich, from 120 logs till 60 are
    left) takes the range's lots from what lies there, not from a share of the orders. The year's cap (bolts_practice_year) stands.
  * `link` names in the journal's `bolts_season` what was short: supply, shooting or learning."""

from __future__ import annotations

from digest import _d

__all__ = ["CONFIG", "POINTS_A_BOLT", "level_cost", "link", "season_words", "stock_lots"]

CONFIG = {"gear_bolts_stock_on": False}      # (TRIAL) the range's wood by the stock, not by the orders' share
POINTS_A_BOLT = 7.5                           # points of skill a bolt used up (above; drills in a barracks counted in)
THIN = 5                                      # bolts on the range's list a man: under it most find none to fetch
USED = 40                                     # bolts a man a season (84 days): under a third of a level


def level_cost(skill: float) -> float:
    return 500 + 100 * max(0.0, float(skill))


def stock_lots(cfg: dict, wood: int, end: int) -> int | None:
    """Lots of wooden bolts the store can spare a rich military fort's range (None: switched off)."""
    return max(0, wood - end) if _d(cfg).get("gear_bolts_stock_on") is True else None


def link(used: float, days: float, thin_pct: float, points: float | None, rest_pct: float = 0, has_pct: float | None = None) -> str | None:
    """The first link that is short: `used` bolts a man in `days`; None: enough shot and learned, or too short a look."""
    if days < 14:
        return None
    if points is not None and used >= 10 and points < used * POINTS_A_BOLT * 0.3:
        return "learning"
    if used >= USED * days / 84:
        return None
    # (0.118n2) most of the season off duty: about 1 point a man a day then, 5 to 7 on training (B, 27 Dec, 3 days read)
    # (0.118y) "quiver": the bolts lie there and most men carry only the fight's (planner_bow_range)
    return "supply" if thin_pct >= 40 else "leave" if rest_pct >= 50 else "quiver" if has_pct is not None and has_pct < 40 else "shooting"


def season_words(r: dict, days: float) -> dict:
    """What the season's line says beside the bolts (r: planner_bolt_supply's own count)."""
    n = r.get("members") or 0
    if not n or not r.get("looks"):
        return {}
    used, x0, x1 = r.get("shot", 0) / n, r.get("xp0"), r.get("xp")
    # (men come and go: another number of them, and the mean says nothing)
    points = round(x1 - x0, 1) if x0 is not None and x1 is not None and r.get("members0") == n else None
    thin = round(100 * r.get("thin", 0) / r["looks"])
    rest = round(100 * r.get("rest", 0) / r["looks"])
    out = {"bolts_a_man": round(used, 1), "range_thin_pct": thin, "range_rest_pct": rest, "points_a_man": points,
           "points_a_bolt": round(points / used, 1) if points is not None and used >= 1 else None,
           "levels_due": round(used * POINTS_A_BOLT / level_cost(r["bow0"]), 2) if r.get("bow0") is not None else None,
           "link": link(used, days, thin, points, rest)}
    if r.get("seen") and r.get("has") is not None:
        has = r["has"] / r["seen"]
        out.update(with_practice=round(has, 1), link=link(used, days, thin, points, rest, 100 * has / n))
    if r.get("seen"):
        out["at_target"] = round(r.get("at", 0) / r["seen"], 1)      # men in DF's ranged practice at one look
    return out
