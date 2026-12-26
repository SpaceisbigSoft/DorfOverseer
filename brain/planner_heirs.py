"""(0.111, 4.3) Another taught before the last master is gone (lua/ai-feat-world.lua, section `heirs`).

Smiths, masons, cooks, weavers, doctors, the broker, the manager: when only one is any good at it, or the best is within
heirs_old_years of a natural death and nobody else is any good, the fort has no heir for that trade.
  * smith, mason, cook, weaver: a second at the benches with no other work beside the first, while there are such jobs
    (planner_bench_crew takes the best, then the next best; one line there);
  * doctor: one more is given the diagnosing, once a year (DF teaches it by the patients alone);
  * broker, manager: only said. The office is filled again from the best left (planner_office_swap); nothing teaches it.
Each want is said and journalled when it begins and when it ends, not in between. Not in a fort of under heirs_citizens.
`heirs_on` off: none of it. State: memory.ext["heirs"] = {"want": {trade: tick}, "doctor": tick, "log": []}.
"""

from __future__ import annotations

from digest import _d, _l, game_text
from planner_core import PLANNER_CONFIG, Proposal, TICKS_PER_DAY, abs_tick
from util import int_or_none as _int

CONFIG = {
    "heirs_on": True,
    "heirs_citizens": 30,
    "heirs_level": 3,               # DF's rating from which one is of use (Competent)
    "heirs_old_years": 5,
    "heirs_doctor_days": 336,
}
BENCH = ("smith", "mason", "cook", "weaver")
WORDS = {"smith": "smith", "mason": "mason", "cook": "cook or brewer", "weaver": "weaver", "doctor": "doctor",
         "broker": "trader", "manager": "manager"}


def _opt(cfg, key):
    for c in (_d(cfg), PLANNER_CONFIG):
        if c.get(key) is not None:
            return c[key]
    return False if key == "heirs_on" else CONFIG[key]          # (a planner without the feature: as before)


def _peek(memory) -> dict:
    return _d(_d(getattr(memory, "ext", None)).get("heirs"))


def missing(s: dict, cfg: dict, memory=None) -> dict:
    """{trade: why}: the trades with one good dwarf left, or an old one, and no other of use."""
    pop = _int(_d(s.get("dwarves")).get("total"))
    if not _opt(cfg, "heirs_on") or pop is None or pop < int(_opt(cfg, "heirs_citizens")) or "heirs" in _d(s.get("_errors")):
        return {}
    from planner_homeland import alone
    level, old, out = int(_opt(cfg, "heirs_level")), int(_opt(cfg, "heirs_old_years")), {}
    few = 2 if alone(memory, cfg) else 1             # nobody will come from home: two behind each master
    was = _d(_peek(memory).get("want"))
    for trade, t in _d(_d(s.get("heirs")).get("trades")).items():
        rows = [r for r in _l(_d(t).get("top")) if isinstance(r, dict)]
        top = [r for r in rows if (_int(r.get("level")) or 0) >= level]
        if trade == "doctor" and not top:            # (0.115, game 6: gone or out of practice, nobody was taught in their stead)
            # (one a level rusty is still the master he was: "no doctor left" came and went within a week)
            near = [r for r in rows if trade in was and (_int(r.get("level")) or 0) >= level - 1]
            out[trade] = (f"{game_text(near[0].get('name') or 'one dwarf', 40)} is the only one who knows it, and out of practice" if near
                          else "nobody left is any good at it")
            continue
        if trade not in WORDS or not top:
            continue                                 # none at all: another rule's want (the crews, the offices)
        lasting = [r for r in top if _int(r.get("left")) is None or r["left"] > old]
        who, best = game_text(top[0].get("name") or "one dwarf", 40), top[0]
        if len(lasting) > few or (len(lasting) == len(top) and (_int(_d(t).get("n")) or 0) > few):
            continue
        if _int(best.get("left")) is not None and best["left"] <= old:
            out[trade] = f"{who} is old, {best['left']} year(s) to live at most, and {len(lasting)} other(s) know the trade"
        else:
            out[trade] = f"{who} is " + ("the only one" if len(top) == 1 else f"one of {len(top)}") + " who knows it"
    return out


def crew(s: dict, memory, cfg: dict, trade: str, there: int) -> int:
    """(planner_bench_crew.crew_wanted) the least number at this trade's bench: a master and his pupil(s), while there is work."""
    if not (there > 0 and trade in BENCH and trade in _d(_peek(memory).get("want"))):
        return 0
    from planner_homeland import alone
    return 3 if alone(memory, cfg) else 2            # (as `missing` asks: two behind each master)


def note_cycle(s: dict, memory, cfg: dict) -> list:
    if memory is None or not isinstance(_d(s.get("heirs")).get("trades"), dict):
        return []
    if not isinstance(getattr(memory, "ext", None), dict):
        memory.ext = {}
    e = memory.ext.setdefault("heirs", {})
    was, now, want = _d(e.get("want")), abs_tick(s), missing(s, cfg, memory)
    said, log = [], _l(e.get("log"))
    for t, why in want.items():
        if t not in was:
            said.append(f"no heir for the fort's {WORDS[t]}: {why}" + (": a second works beside the first" if t in BENCH else ""))
            log.append({"kind": "heir", "trade": t, "step": "wanted", "text": said[-1]})
    trades = _d(_d(s.get("heirs")).get("trades"))
    # (0.115) the last good doctor gone: said once, and a pupil at once whatever the year's wait
    doc = _d(trades.get("doctor"))
    best = max([_int(_d(r).get("level")) or 0 for r in _l(doc.get("top"))], default=0)
    good = int(_opt(cfg, "heirs_level"))
    if "doctor" in want and best < good - 1 and e.get("had_doctor"):
        e.pop("doctor", None)
        log.append({"kind": "heir", "trade": "doctor", "step": "lost", "text": "the fort has no doctor left"})
        e["had_doctor"] = False
    elif best >= good:
        e["had_doctor"] = True
    for t in was:
        if t not in want and isinstance(trades.get(t), dict):
            top = [game_text(_d(r).get("name"), 40) for r in _l(trades[t].get("top"))[:2]]
            lost = not [r for r in _l(trades[t].get("top")) if (_int(_d(r).get("level")) or 0) >= int(_opt(cfg, "heirs_level"))]
            log.append({"kind": "heir", "trade": t, "step": "lost" if lost else "taught",
                        "text": f"the fort has no {WORDS[t]} left" if lost else f"the fort's {WORDS[t]}s have an heir: {', '.join(top)}"})
    e["want"] = {t: _int(was.get(t)) if _int(was.get(t)) is not None else now for t in want}
    e["log"] = log[-12:]
    return said


def heirs_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """The second doctor."""
    at = _int(_peek(ctx.memory).get("doctor"))
    if "doctor" not in _d(_peek(ctx.memory).get("want")) or s.get("civ_alert") is True:
        return
    if at is not None and 0 <= ctx.now - at < int(_opt(ctx.cfg, "heirs_doctor_days")) * TICKS_PER_DAY:
        return
    if any(p.action.get("type") == "assign_labor" and p.action.get("job") == "DIAGNOSE" for p in proposals):
        return
    proposals.append(Proposal("heir_doctor", {"type": "assign_labor", "job": "DIAGNOSE", "count": 1},
                              ("no good doctor is left" if _peek(ctx.memory).get("had_doctor") is False else "the fort's only doctor has no heir")
                              + ": one more is given the diagnosing, to learn it by the next patients", 6))


def record(action, reply, memory, now) -> None:
    a = _d(action)
    if a.get("type") == "assign_labor" and a.get("job") == "DIAGNOSE" and not a.get("dry_run") and "doctor" in _d(_peek(memory).get("want")):
        memory.ext["heirs"]["doctor"] = now          # (done, or refused "everybody does it": not asked again this year)


def journal(s: dict, memory) -> list:
    e = _peek(memory)
    out = _l(e.get("log"))
    if out:
        e["log"] = []
    return out
