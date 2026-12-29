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
    called without waiting out the drought's 224 days;
  * verdict (0.119): one word from home, one answer. Ten forts' first caravans (six of 5 Dec, a Monastery and three Deep mines of
    28 Dec): in the year after, either DF's looks for migrants and the calls all found somebody (E, the Monastery) or none did (the
    other eight), and the next caravan ended it in all of those. So once a call, or DF's own look at least trade_call_after_days after
    the caravan left, has found nobody, none is called before the next has gone. In the eight the second wave had come before that
    caravan left, in the two after it; but that is no rule: the War-hold of 29 Dec had its second wave 9 days before (days 84198, 84207)
    and both the call of 84282 and DF's own look of 84387 brought people. What fits all five forts whose numbers are kept is the wealth
    for each head when the caravan left: 2124 (War-hold) and 1388 (Monastery) brought people, 791 to 891 (the three Deep mines) nobody, and
    their next caravan's 3040 and more did. Five forts: a guess still. When in doubt a wave is called: a call counts as such an answer only if the number of citizens
    stood still while it was waited for (`sure`), DF's own look only in a fort known to be under its cap. Why is not known (the people told of against the wealth? the waves told of?): `migrant_word` in
    the journal keeps what home was told (lua/ai-recovery.lua word_home) at each new word and each answer.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY
from util import int_or_none as _int

__all__ = ["DEFAULTS", "enabled", "note_calls", "call_window", "call_due", "calls_journal", "CALL_RULES", "verdict", "looks"]

DEFAULTS = {
    "trade_calls_on": True,          # migrant waves called by the own caravan's leaving
    "trade_call_after_days": 14,     # the first call this long after it has gone
    "trade_call_again_days": 28,     # ...the second this long after the first
    "trade_call_tries": 2,           # calls that brought nobody before the next caravan is waited for
    "trade_call_until_days": 126,    # no first call later than this after it
    "trade_call_quiet_days": 84,     # no wave this long: the fort is waiting for one
    "trade_call_answer_days": 14,    # a wave within this long of a call is its answer
    "trade_call_verdict_on": True,   # (0.119) a wave that brought nobody on this word from home: none is called till the next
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
    _note_word(o, s, now)
    came, pop = _int(o.get("came")), _int(o.get("last_pop"))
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
                    "after": (t - left) // TICKS_PER_DAY if left is not None and t >= left else None,
                    "pop": _int(o.get("pop_was")), **({"word": dict(o["word"])} if _d(o.get("word")) else {})})
    wave = _int(o.get("last_wave"))
    answer = int(_setting(cfg, "trade_call_answer_days")) * TICKS_PER_DAY
    for e in log:
        seen = _int(e.get("at"))
        if (seen is not None and seen > now) or (seen is None and e.get("out") == "nobody" and now - e["tick"] <= answer):
            for k in ("out", "sure", "pop"):                   # an older save loaded: what came after it is not known any more
                e.pop(k, None)
        if e.get("out") is not None:
            continue
        e["at"] = now
        if e.get("pop") is None or pop != e["pop"] or o.get("pop_was") is None:            # one came, one died, one unread: no telling who the wave brought
            e["pop"] = None
        if any(x is not None and e["tick"] <= x <= e["tick"] + answer for x in (wave, came)):
            e["out"] = "came"                                  # DF's own word too: one dwarf alone is no wave to the count
        elif now - e["tick"] > answer:
            e["out"], e["sure"] = "nobody", e["pop"] is not None
        else:
            continue
        e["said"] = False
    o["call_log"] = sorted(log, key=lambda e: e["tick"])[-8:]


def _note_word(o: dict, s: dict, now: int) -> None:
    """(0.119) What the home civilisation was last told of the fort, and DF's last answer: kept, and said once each."""
    mig = _d(s.get("migration"))
    if (_int(_d(o.get("answer")).get("tick")) or 0) > now:      # an older save loaded
        o.pop("answer", None)
    if (_int(o.get("came")) or 0) > now:
        o.pop("came", None)
    say = [e for e in _l(o.get("word_log")) if isinstance(e, dict) and (_int(e.get("tick")) or 0) <= now]
    word = _d(mig.get("word"))
    if word and word != _d(o.get("word")):
        o["word"] = dict(word)
        say.append({"what": "home was told", "tick": now, "word": dict(word), "fort_now": _d(mig.get("fort"))})
    a = _d(mig.get("answer"))
    y, t = _int(a.get("year")), _int(a.get("tick"))
    if y is not None and t is not None and a.get("said") in ("came", "nobody"):
        at = y * 403200 + t
        if at <= now and at != _d(o.get("answer")).get("tick"):
            if a["said"] == "came":
                o["came"] = at
            # "open": known to have been under its cap, those away counted; an answer read long after says nothing of then
            cap, pops = _int(_d(s.get("society")).get("pop_cap")), [_int(o.get("pop_was")), _int(o.get("last_pop"))]
            fresh = now - at <= 7 * TICKS_PER_DAY and None not in pops and cap is not None
            o["answer"] = {"tick": at, "said": a["said"], "open": fresh and max(pops) < cap}
            say.append({"what": a["said"], "tick": at, "word": _d(o.get("word")), "fort_now": _d(mig.get("fort"))})
    if say:
        o["word_log"] = say[-8:]


def verdict(o: dict, cfg: dict) -> bool:
    """(0.119) DF has looked for migrants on the word the last caravan from home took with it, and found nobody."""
    left = _int(o.get("own_left"))
    if not enabled(cfg) or not _setting(cfg, "trade_call_verdict_on") or left is None or o.get("own_here"):
        return False
    if any(x is not None and x > left for x in (_int(o.get("last_wave")), _int(o.get("came")))):
        return False                                           # this word has brought somebody: call_window's two tries hold
    if any(isinstance(e, dict) and e.get("out") == "nobody" and e.get("sure") is True and (_int(e.get("tick")) or 0) > left for e in _l(o.get("call_log"))):
        return True
    a = _d(o.get("answer"))
    # sooner than that it may still have gone by the word before; the answer to a fort that may be full says nothing of the word
    after = left + int(_setting(cfg, "trade_call_after_days")) * TICKS_PER_DAY
    return a.get("said") == "nobody" and a.get("open") is True and (_int(a.get("tick")) or 0) >= after


def looks(mig: dict) -> str:
    """(0.119) DF's queued Migrants event in words: a look for migrants, not a wave under way."""
    ev = _d((_l(_d(mig).get("events")) or [None])[0])
    season, tick = _int(ev.get("season")), _int(ev.get("tick"))
    when = ""
    if season in (0, 1, 2, 3) and tick is not None and tick >= 0:
        day = min(tick // TICKS_PER_DAY, 83)
        when = f" (day {day + 1} of {('spring', 'summer', 'autumn', 'winter')[season]})"
    return f"DF's own look for migrants this season is still to come{when}: it may bring somebody or nobody"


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
    if verdict(o, cfg):
        return False, ("a wave that found nobody was the answer to the word the last caravan from home took with it: the next is "
                       "called after the next caravan has gone")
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
    o = _d(getattr(memory, "outside", None))
    # (0.119 n5) no line may hold a "fort" of its own: that is the journal's key for whose it is. 28 Dec: the counts lay under it, and
    # not one line was written in five games. A memory kept by that version still has it
    out = [{"kind": "migrant_word", **{("fort_now" if k == "fort" else k): v for k, v in e.items()}}
           for e in _l(o.pop("word_log", None)) if isinstance(e, dict)]
    for e in _l(o.get("call_log")):
        if isinstance(e, dict) and e.get("out") and e.get("said") is False:
            e["said"] = True
            out.append({"kind": "migrant_call", "tick": e["tick"], "rule": e.get("rule"), "outcome": e["out"],
                        "days_after_caravan": e.get("after"), "caravan_here": bool(e.get("here")),
                        **({"sure": e["sure"]} if e["out"] == "nobody" and "sure" in e else {}),
                        **({"word": e["word"]} if e.get("word") else {})})
    return out
