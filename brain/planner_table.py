"""(0.112) What stood between a full store and a glass or a good plate.

  farms_barrels_on    "Needs empty food storage item", all month, with 16 to 28 barrels and pots standing empty. A
      food pile that may take more barrels claims an empty one and keeps it (DF wiki, Using bins and barrels), and
      brewers leave a claimed one alone until something fills it. The forts of 25 Dec had 20-33 food piles set to
      take 234-378 barrels, and 254 barrels: about one claimed empty a pile, and none for the stills. So the claimed
      ones (farms_watch.barrels_held) are no room for a brew, and DF's own "reserved barrels" (nobody ever set it)
      keeps some from the piles, twice as many while drink is thin. Barrels are made for the lack only while few stand empty in all.
  farms_flour_on      Flour by the fort's size, not ten plants an order; and bags for it (fort A: 0 to 4 empty bags in
      six years, 379 plants to mill, flour orders of 1 or 2).
  farms_winter_on     Meals at their target and ten brewable plants a dwarf in store: autumn's larger target cooks no
      plain ones (25 Dec: 50 fine meals ordered at 828 in store, all of plants worth 2-4).
  farms_dry_alarm_on  The shelter holds no drink and nothing can reach the dwarves: the alarm comes down for the
      thirsty at thirst_act_timer (35,000), not at 50,000. F, its first spring: all seven sat 26 days beside the
      wagon's 60 drinks, dehydrated.
  farms_seeds_on      Seeds to buy are counted without the trees' (pear 51, papaya 12: no plot grows them). A fort
      whose farm died of a famine held "286 seeds" and one of pig tail.

Each off: as 0.111."""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY

DEFAULTS = {
    "farms_barrels_on": True,
    "farms_barrels_keep_pd": 0.1,      # empty barrels a dwarf the piles leave alone...
    "farms_barrels_keep_max": 10,      # ...at most (2 at least)
    "farms_barrels_most_pd": 0.3,      # as many empty, claimed or not (and 10): more of them would not help
    "farms_flour_on": True,
    "farms_winter_on": True,
    "farms_winter_pd": 10,             # brewable plants a dwarf in store
    "farms_dry_alarm_on": True,
    "farms_seeds_on": True,
    "farms_reserve_cooldown_ticks": 7 * TICKS_PER_DAY,
}


def conf(cfg, k):
    v = _d(cfg).get(k)
    return DEFAULTS[k] if v is None else v


def _table_whole(d, k):
    v = _d(d).get(k)
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _pop(s) -> int:
    return max(1, _table_whole(s.get("dwarves"), "total") or 1)


# --- barrels ---------------------------------------------------------------------------------

def unclaimed(s: dict, cfg: dict, n: int) -> int:
    """Of n empty barrels and pots, those no pile has claimed. The bridge doesn't say: n. With many standing
    empty in all, n too: then the piles take whatever is made, and more would not help."""
    held = _table_whole(s.get("farms_watch"), "barrels_held")
    if not conf(cfg, "farms_barrels_on") or held is None or n >= 10 + _pop(s) * float(conf(cfg, "farms_barrels_most_pd")):
        return n
    return max(0, n - held)


def keep_wanted(s: dict, cfg: dict) -> int:
    """Empty barrels the piles are to leave alone: none in a fort with too few to keep food in."""
    most = max(2, min(int(conf(cfg, "farms_barrels_keep_max")), int(_pop(s) * float(conf(cfg, "farms_barrels_keep_pd")))))
    from planner_farms_supply import conf as farm_conf, drink_pd
    pd = drink_pd(s)
    if pd is not None and pd < farm_conf(cfg, "farms_brew_line"):
        most *= 2                      # A, autumn 252: 82 brews ordered, one at the stills; 9.5 drinks a dwarf fell to 2.7 as the meals rose
    return most if (_table_whole(s.get("stocks"), "barrels") or 0) >= 4 * most else 0


def reserve_rule(s, ctx, proposals, notes) -> None:
    have = _table_whole(s.get("farms_watch"), "barrels_reserved")
    if have is None or {"stocks", "farms_watch", "dwarves"} & set(_d(s.get("_errors"))):
        return                                        # an older bridge, or unread
    if conf(ctx.cfg, "farms_barrels_on"):
        want = keep_wanted(s, ctx.cfg)
        if have == want or have and want and abs(have - want) < 2:
            return
    else:
        want = 0                                      # DF's own, and what every fort had
        if not have or not _d(s.get("farms_watch")).get("barrels_reserved_ai"):
            return
    proposals.append(Proposal("farms_reserve", {"type": "farms_reserve", "n": want},
                              f"{want} empty barrels are kept for the stills: the food piles claimed "
                              f"{_table_whole(s.get('farms_watch'), 'barrels_held') or 0} empty ones, and a brewer finds none"
                              if want else "the food piles may claim every empty barrel again", 5))


# --- the table --------------------------------------------------------------------------------

def flour_most(s: dict, cfg: dict, line: int) -> int:
    """Plants milled an order: a quarter of the dwarves' number, `line` at least."""
    return max(line, min(30, _pop(s) // 4)) if conf(cfg, "farms_flour_on") else line


def flour_bags(s: dict, cfg: dict) -> int:
    """Empty bags wanted on top for a flour order (each plant milled fills one)."""
    from planner_core import _has_shop
    from planner_farms import good_meals_short
    b, sup = _d(s.get("buildings")), _d(s.get("supplies"))
    edible = _table_whole(sup.get("millable"), "edible") or 0
    if not conf(cfg, "farms_flour_on") or edible < 20 or not (_has_shop(b, "Quern") or _has_shop(b, "Millstone")) \
            or not good_meals_short(s, cfg, _pop(s), held=True):
        return 0
    return min(10, _pop(s) // 8)


def winter_waived(s: dict, cfg: dict) -> bool:
    """The winter's larger store of meals isn't cooked from poor food: the plants lie there to eat and to brew."""
    n = _table_whole(s.get("supplies"), "brewable_plants")
    return bool(conf(cfg, "farms_winter_on")) and n is not None and n >= _pop(s) * conf(cfg, "farms_winter_pd")


def plot_seeds(s: dict, cfg: dict, total):
    """The seeds a plot can grow, of `total`; unread: `total`."""
    crops = [c for c in _d(_d(s.get("farms")).get("crops")).values() if isinstance(c, dict)]
    if not conf(cfg, "farms_seeds_on") or total is None or not crops or "farms" in _d(s.get("_errors")):
        return total
    return min(total, sum(_table_whole(c, "seeds") or 0 for c in crops if c.get("seasons") is None or _l(c.get("seasons"))))


# --- thirst under the alarm ----------------------------------------------------------------------

NEAR = 60            # an enemy nearer than this, or that has a way in: the alarm waits for the last moment


def dry_alarm_at(s: dict, cfg: dict, dehydrated: int) -> int:
    """The thirst from which the AI's alarm comes down over a shelter without drink."""
    if not conf(cfg, "farms_dry_alarm_on") or {"others_on_map", "entrances"} & set(_d(s.get("_errors"))) \
            or not isinstance(s.get("others_on_map"), dict):
        return dehydrated
    from planner_core import great_present
    o = s["others_on_map"]
    far = all(isinstance(t.get("distance_to_nearest_dwarf"), (int, float)) and t["distance_to_nearest_dwarf"] >= NEAR
              and t.get("can_reach_dwarves") is False for t in _l(o.get("threats")) if isinstance(t, dict) and not t.get("caged"))
    if not far or _table_whole(o, "threats_that_can_reach_dwarves") or great_present(s):
        return dehydrated
    return min(dehydrated, int(_d(cfg).get("thirst_act_timer", 35000)))
