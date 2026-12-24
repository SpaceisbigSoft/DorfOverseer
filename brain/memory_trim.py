"""(0.109.1) Old entries out of the working memory that no rule reads any more.

`working` stood at 92-103 KB in all four forts of 24 Dec (24 KB of it
action_log, 12-14 KB order_loop), and it is written into the save and the logs
as it changes. Two books only grow by what is long settled:

  action_log         every action done, a year back, for the loop check
                     (planner_core_refusals._loop_count: 80 and more a year).
                     A key idle for a loop hold (loop_hold_days, 28) and far
                     under its limit is no loop: dropped. Kept: the
                     types with a low limit (a project every month IS their
                     loop), and the bags' and alerts' keys, which other rules read.
  order_loop.misses  a stuck cancel's record: read for order_miss_days,
                     stuck_again_days and the longest stuck hold; older: dropped.

Off: planner config "memory_trim_on".
"""

from __future__ import annotations

import json

READ_ELSEWHERE = ("bags:", "alerts:")     # planner_industry (bag sink), planner_military_threats


def _tick(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _limit(key: str) -> int:
    from planner_core_refusals import LOOP_LIMITS, LOOP_LIMIT_DEFAULT
    try:
        kind = json.loads(key.partition(":")[2]).get("type")
    except (ValueError, AttributeError):
        kind = None
    return LOOP_LIMITS.get(str(kind), LOOP_LIMIT_DEFAULT)


def trim(memory, now: int, cfg: dict) -> int:
    """Drops them; how many went."""
    if cfg.get("memory_trim_on", True) is False:
        return 0
    from planner_core import TICKS_PER_DAY
    gone = 0
    idle = int(cfg.get("loop_hold_days", 28)) * TICKS_PER_DAY
    log = getattr(memory, "action_log", None)
    if isinstance(log, dict):
        for k, v in list(log.items()):
            ticks = [t for t in v if _tick(t)] if isinstance(v, list) else []
            limit = _limit(str(k))
            if (ticks and now - max(ticks) >= idle and limit >= 80 and len(ticks) * 4 < limit
                    and not str(k).startswith(READ_ELSEWHERE)):
                del log[k]
                gone += 1
    book = getattr(memory, "order_loop", None)
    misses = book.get("misses") if isinstance(book, dict) else None
    if isinstance(misses, dict):
        days = max(int(cfg.get(k, d)) for k, d in
                   (("order_miss_days", 56), ("stuck_again_days", 90), ("stuck_retry_max_days", 112)))
        for k, v in list(misses.items()):
            t = v.get("tick") if isinstance(v, dict) else None
            if _tick(t) and now - t > days * TICKS_PER_DAY:
                del misses[k]
                gone += 1
    return gone
