"""(0.106, W5 2.3) When a migrant wave is called: after the fort's own caravan
has gone home, not before.

After the first two waves DF sends migrants by the wealth the last departing
caravan of the fort's own civilisation reported. The 5 Dec run (six forts):
the nine calls of 251 made before that year's autumn caravan had left brought
nobody; the first call after it had gone brought a wave at once in all four
forts that made one, but only 6 weeks to 4 months after, for the calls were
paced by 224 days without a wave and 112 between calls.

  * note_calls (each cycle, from planner_outside.note_outside) books in
    memory.outside: the own caravan here / gone (`own_here`, `own_left`), and
    each call the AI made with its outcome (`call_log`: came, nobody);
  * call_window: may a wave be called now? With no own caravan ever seen:
    yes, as before. Else not while it is here or can't be read; from
    `trade_call_after_days` after it left; twice at most for each caravan (or
    since the last wave after it), `trade_call_again_days`
    apart; not later than `trade_call_until_days` after it, unless a wave has
    come since (then its report was good enough, and calls worked all year);
  * call_due: the caravan gone long enough and no wave for a season: a wave is
    called without waiting out the drought's 224 days.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY
from util import int_or_none as _int

__all__ = ["DEFAULTS", "enabled", "note_calls", "call_window", "call_due", "calls_journal", "CALL_RULES"]

DEFAULTS = {
    "trade_calls_on": True,          # migrant waves called by the own caravan's leaving
    "trade_call_after_days": 14,     # the first call this long after it has gone
    "trade_call_again_days": 28,     # ...the second this long after the first
    "trade_call_tries": 2,           # calls that brought nobody before the next caravan is waited for
    "trade_call_until_days": 126,    # no first call later than this after it
    "trade_call_quiet_days": 84,     # no wave this long: the fort is waiting for one
    "trade_call_answer_days": 14,    # a wave within this long of a call is its answer
}
CALL_RULES = ("migrant_drought", "recovery_migrants", "migrant_call")


def _setting(cfg: dict, key: str):
    v = _d(cfg).get(key)
    return DEFAULTS[key] if v is None else v


def enabled(cfg: dict) -> bool:
    return bool(_setting(cfg, "trade_calls_on"))


def note_calls(o: dict, s: dict, memory, cfg: dict, now: int) -> None:
    """Books the own caravan and the calls into `o` (memory.outside)."""
    if not enabled(cfg):
        return
    for k in ("own_left",):
        if _int(o.get(k)) is not None and o[k] > now:          # an older save loaded
            o.pop(k, None)
    # lua/ai-trade.lua home_caravan: "here", "gone", or no answer (unread, or an older bridge)
    home = _d(s.get("trade")).get("home_caravan")
    o["own_read"] = home in ("here", "gone")
    if home == "here":
        o["own_here"] = True
    elif home == "gone" and o.get("own_here"):
        o["own_here"] = False
        o["own_left"] = now
    log = [e for e in _l(o.get("call_log")) if isinstance(e, dict) and (_int(e.get("tick")) or 0) <= now]
    fired = _d(getattr(memory, "last_fired", None))
    left = _int(o.get("own_left"))
    for rule in CALL_RULES:
        t = _int(fired.get(rule))
        if t is None or t > now or any(e.get("tick") == t for e in log):
            continue
        if t < now - 28 * TICKS_PER_DAY:
            continue                                           # made before this was kept
        log.append({"tick": t, "rule": rule, "out": None, "here": bool(o.get("own_here")),
                    "after": (t - left) // TICKS_PER_DAY if left is not None and t >= left else None})
    wave = _int(o.get("last_wave"))
    answer = int(_setting(cfg, "trade_call_answer_days")) * TICKS_PER_DAY
    for e in log:
        if e.get("out") is not None:
            continue
        if wave is not None and e["tick"] <= wave <= e["tick"] + answer:
            e["out"] = "came"
        elif now - e["tick"] > answer:
            e["out"] = "nobody"
        else:
            continue
        e["said"] = False
    o["call_log"] = sorted(log, key=lambda e: e["tick"])[-8:]


def call_window(o: dict, now: int, cfg: dict) -> tuple[bool, str]:
    """(may a wave be called now, else why not)."""
    if o.get("homeless"):                             # (0.111, planner_homeland)
        return False, "nobody is left of the fort's own civilisation to come"
    if not enabled(cfg):
        return True, ""
    if o.get("own_here"):
        return False, "the caravan from home is still here: a wave is called after it has gone (it reports the fort)"
    left = _int(o.get("own_left"))
    if left is None:
        return True, ""
    if o.get("own_read") is False:
        return False, "whether the caravan from home is here couldn't be read this time"
    days, first = (now - left) // TICKS_PER_DAY, int(_setting(cfg, "trade_call_after_days"))
    if days < first:
        return False, f"the caravan from home left {days} days ago: a wave is called {first} days after it"
    # a wave since it left: its report was good, and calls count from that wave
    wave = _int(o.get("last_wave"))
    good = wave is not None and left < wave <= now
    since = wave if good else left
    tries = [t for t in (_int(e.get("tick")) for e in _l(o.get("call_log")) if isinstance(e, dict))
             if t is not None and since < t <= now]
    if len(tries) >= int(_setting(cfg, "trade_call_tries")):
        return False, (f"{len(tries)} waves called since the last caravan from home left brought nobody: the next "
                       "is called after the next caravan has gone")
    again = int(_setting(cfg, "trade_call_again_days"))
    if tries and now - max(tries) < again * TICKS_PER_DAY:
        return False, f"a wave was called less than {again} days ago"
    if not good and not tries and days > int(_setting(cfg, "trade_call_until_days")):
        return False, (f"no wave came of the caravan from home that left {days} days ago: the next is called after "
                       "the next caravan has gone")
    return True, ""


def call_due(o: dict, now: int, cfg: dict) -> bool:
    """The own caravan gone long enough, and no wave for a season."""
    left = _int(o.get("own_left"))
    if not enabled(cfg) or left is None or not call_window(o, now, cfg)[0]:
        return False
    if (now - left) // TICKS_PER_DAY > int(_setting(cfg, "trade_call_until_days")):
        return False
    start = max([x for x in (_int(o.get("first")), _int(o.get("last_wave"))) if x is not None] or [now])
    return now - start >= int(_setting(cfg, "trade_call_quiet_days")) * TICKS_PER_DAY


def calls_journal(memory) -> list:
    """The calls' outcomes not yet in the journal (each once)."""
    out = []
    for e in _l(_d(getattr(memory, "outside", None)).get("call_log")):
        if isinstance(e, dict) and e.get("out") and e.get("said") is False:
            e["said"] = True
            out.append({"kind": "migrant_call", "tick": e["tick"], "rule": e.get("rule"), "outcome": e["out"],
                        "days_after_caravan": e.get("after"), "caravan_here": bool(e.get("here"))})
    return out
