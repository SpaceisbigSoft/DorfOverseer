"""(0.116c) What makes a Merchant city (Trade +100) sell more in its first year, out of what it has made anyway.

The city played on 26 Dec 2026 (run 084710) gave its first caravan goods worth 1,781 and bought for 1,176, no more than the War-hold.
Its bench, its hands and its depot were not to blame: 98 loads worth 2,519 were called to the depot on the day the caravan came.

  meals     25 meals went to the depot on day 180, but the terms were taken back that same day (reckoned: one mouth more, 28 meals over the line became
            18, under a step of 25), so they were not offered. For every fort: meals for sale stay for sale while two a dwarf less than the
            line are left. The city keeps seven a dwarf, not ten: it had some 14, and as much raw food again.
  wait      the deal was struck on day 188 with 42 loads there and 56 on the way. The merchants stay 20 days and more (59 visits, the
            shortest 20.5 days to "leaving soon"); the city waits until nine in ten are there, never past day 12 of the visit.
  stock     after the caravan nothing was made to sell until the year's end: the dwarves' own amulets stood on order (they stay home while
            a dwarf wants one), and the line was 45 worth a dwarf. The city's goods go beside them, up to three times that.

Not done, for want of a cause: an earlier depot (asked on day 100, it stood before day 169, the first caravan came on day 180), a second bench for the
first autumn (jobs waited for hands, not for a bench). `trademore_city_on` off: none of it, the meals' hold neither."""

from __future__ import annotations

from digest import _d
from planner_core import TICKS_PER_DAY, abs_tick

CONFIG = {"trademore_city_on": True, "trademore_city_slider": 100,
          "trademore_city_meals_keep": 7,           # meals a dwarf kept home by the city (others: trade_meals_keep_per_dwarf)
          "trademore_city_meals_hold": 2,           # what is for sale stays so while this much less a dwarf is left (every fort)
          "trademore_city_wait_days": 10,           # the deal waits so long for the goods on their way...
          "trademore_city_visit_days": 12,          # ...but never past this day of the visit
          "trademore_city_stock": 3}                # times the worth of goods other forts keep in store


def _opt(cfg, k: str):
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def on(cfg) -> bool:
    return _opt(cfg, "trademore_city_on") is True


def city(s: dict, cfg) -> bool:
    v = _d(_d(s.get("settings")).get("traits")).get("trade")
    return on(cfg) and isinstance(v, (int, float)) and not isinstance(v, bool) and v >= _opt(cfg, "trademore_city_slider")


def sells_treasures(traits) -> bool:
    """(the owner, 26 Dec 2026) Cut gems and goods of precious metal are for sale in a Merchant city, however greedy. Six cut gems stay
    for the moods as everywhere (trade_gems_keep). It buys none for its hoard either (planner_slider_deeds.hoard_wants)."""
    from planner_core import PLANNER_CONFIG
    v = _d(traits).get("trade")
    return on(PLANNER_CONFIG) and isinstance(v, (int, float)) and not isinstance(v, bool) and v >= _opt(PLANNER_CONFIG, "trademore_city_slider")


def _calm(s: dict, memory) -> bool:
    return s.get("civ_alert") is False and not _d(getattr(memory, "crisis", None)).get("since") and not {"stocks", "supplies", "dwarves"} & set(_d(s.get("_errors")))


def meals(s: dict, cfg: dict, memory, have: int, citizens: int, plain: int, line: int, most: int) -> int:
    """The meals for sale: `plain` as planner_trade_terms reckons them (over `line` a dwarf, in steps of 25), the city's lower line, and
    what is for sale already held on to."""
    if not on(cfg) or not _calm(s, memory):
        return plain
    if city(s, cfg):
        line = min(line, int(_opt(cfg, "trademore_city_meals_keep")))
        plain = max(plain, min(most, max(0, have - line * citizens) // 25 * 25))
    now = _d(_d(s.get("trade")).get("terms")).get("meals")
    now = int(now) if isinstance(now, (int, float)) and not isinstance(now, bool) else 0
    if plain < now <= most and have - now >= max(0, line - int(_opt(cfg, "trademore_city_meals_hold"))) * citizens:
        return now
    return plain


def wait(s: dict, cfg: dict, memory, here: int, coming: int, waited: int) -> bool:
    """Does the city's deal still wait for goods on their way? `waited`: ticks since the trader stood there."""
    if not city(s, cfg) or coming * 9 <= here or not 0 <= waited < int(_opt(cfg, "trademore_city_wait_days")) * TICKS_PER_DAY:
        return False
    visits = _d(_d(_d(getattr(memory, "ext", None)).get("trademore")).get("now")).values()
    came = [v["came"] for v in map(_d, visits) if type(v.get("came")) is int and not v.get("traded")]
    # (nobody wrote down when it came: the plain wait alone)
    return bool(came) and 0 <= abs_tick(s) - min(came) < int(_opt(cfg, "trademore_city_visit_days")) * TICKS_PER_DAY


def stock(s: dict, cfg: dict) -> int:
    """Times the usual worth of goods kept in store to sell."""
    return max(1, int(_opt(cfg, "trademore_city_stock"))) if city(s, cfg) else 1


def in_the_way(s: dict, cfg: dict, every: set, goods: set) -> set:
    """The orders beside which no goods to sell are ordered: the city's own goods alone, not what its dwarves wear."""
    return goods if city(s, cfg) else every
