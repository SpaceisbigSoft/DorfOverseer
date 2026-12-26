"""(0.115) What the first new fort ever played (the scene `found`, 25 Dec 2026: seven dwarves, 340 days) showed of the
first year's food and drink. Read by planner_farms and planner_stores.

  drink into the pots   three times within a day or two the drink fell by what the meals rose: day 63 to 65 by 25, day
                        141 to 145 by 82 (7.8 to 2.2 a head) with 161 fruits in store. The ban on it stood for the
                        meals' worth alone. Now: none while drink is under its target and there is other food to cook.
  fields too early      42 tiles were laid on the first day under the open sky; the fort had seeds of underground crops
                        only, and nothing grew on them all year. Now: only for seeds that grow there.
  fields too late       two asks before there was a staircase to dig from were booked as refusals like that of day 34,
                        and doubled its wait to 112 days: first field on day 146. Now: no ask before the staircase, and
                        a young fort with seeds and no underground field asks again after 7, 14, 28 days.
"""
from __future__ import annotations

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY

FIELD_DAYS, FIELD_DAYS_MOST = 7, 28
OTHER_FOOD, OTHER_FOOD_KEPT = 2, 1        # units of raw food a head from which the cooks can do without drink; under which not


def _n(v) -> int:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


def drink_for_cups(s: dict, memory, cfg: dict) -> bool:
    """Is the drink wanted in the cups, and is there something else to cook?"""
    from planner_core_fort import RAW_FOOD
    from planner_guests import mouths
    st = _d(s.get("stocks"))
    drink, meals = st.get("drink"), st.get("prepared_meals")
    if memory is None or "stocks" in _d(s.get("_errors")) or "error" in st \
            or any(not isinstance(v, int) or isinstance(v, bool) for v in (drink, meals)):
        return False
    held = getattr(memory, "drink_cook_ban", False) is True
    citizens = max(1, _n(_d(s.get("dwarves")).get("total")))
    if drink <= 0 or drink >= mouths(s, citizens, cfg, True) * cfg["drink_per_dwarf"] * (1.2 if held else 1.0):
        return False
    # (a grown fort's plants may all be kept from the cooks for seed or the still: there the meals alone say it)
    raw = sum(_n(st.get(k)) for k in RAW_FOOD) if citizens < cfg["young_fort"] else 0
    return (raw >= citizens * (OTHER_FOOD_KEPT if held else OTHER_FOOD)
            or meals >= citizens * cfg["meals_per_dwarf"] * (0.5 if held else 0.75))


def seeds_for(s: dict, underground: bool) -> int | None:
    """Seeds in store of crops that grow there; None when the report names no crops."""
    crops = [c for c in _d(_d(s.get("farms")).get("crops")).values() if isinstance(c, dict)]
    if not crops:
        return None
    return sum(_n(c.get("seeds")) for c in crops if bool(c.get("underground")) is underground
               and (c.get("seasons") is None or _l(c.get("seasons"))))


def sky_fields(s: dict, cfg: dict) -> bool:
    """May the fort's first field lie under the open sky?"""
    n = seeds_for(s, False)
    return n is None or n >= cfg["seeds_per_plot"] or (seeds_for(s, True) or 0) < cfg["seeds_per_plot"]


def fields_soon(s: dict, memory, cfg: dict, now: int) -> bool | None:
    """A young fort with underground seeds and no field for them: does it still wait after a refusal? None: the usual wait."""
    fm = _d(s.get("farms"))
    if (_n(_d(s.get("dwarves")).get("total")) >= cfg["young_fort"] or _n(fm.get("plots_underground"))
            or (seeds_for(s, True) or 0) < cfg["seeds_per_plot"]):
        return None
    from planner_retry_wait import RETRY_BOOK, fail_count
    n = fail_count(memory, "farms")
    at = _d(_d(_d(getattr(memory, "repeat_book", None)).get(RETRY_BOOK)).get("farms")).get("at")
    if not n or not isinstance(at, int):
        return None
    return 0 <= now - at < min(FIELD_DAYS_MOST, FIELD_DAYS * 2 ** min(n - 1, 5)) * TICKS_PER_DAY
