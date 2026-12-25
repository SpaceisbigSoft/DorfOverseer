"""planner_off_duty (0.110, for 6.2): one answer to "who is off duty, since when, by whom, and who may go".

A squad's rest was kept in five places (memory.squads_rested and rested_at, ext gear's rested_at, off_at
and small), and each rule that wanted to rest a squad read some of them. These two read them all and
change nothing; the order itself stays `squad_routine`, with the routine planner_gear_state.rest_routine
gives, and planner_record and f_gear.record go on booking it.

  off_duty(s, memory, cfg)   {squad id: {"by": "ai" | "player" | "small", "routine", "since", "until"}}
  may_rest(s, memory, cfg)   the ids of the squads that may be sent to rest now, each taken alone"""

from __future__ import annotations

from digest import _d, _l
from planner_core import _traits, abs_tick, reachable_threats
from planner_gear_state import (MONTH, ai_squad_ids, armed_of, gear_mem, in_uniform, is_off, is_ready, off_orders,
                                ready_rests, rest_routine, resting)

__all__ = ["off_duty", "may_rest"]


def _manned(s: dict) -> list:
    return [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("id") is not None
            and isinstance(q.get("members"), int) and q["members"] > 0]


def off_duty(s: dict, memory, cfg: dict) -> dict:
    """Every manned squad that trains nothing now. "small": at work in uniform until the fort has grown (no
    rest). `since`, `until`: ticks, None when not known; until: when the AI sends it back to training."""
    if memory is None:
        return {}
    ready, off, at = ready_rests(memory), off_orders(memory), _d(getattr(memory, "rested_at", None))
    gm = gear_mem(memory)
    small, sent = _l(gm.get("small")), _d(gm.get("off_at"))
    booked = set(getattr(memory, "squads_rested", None) or [])
    month, out = int(cfg.get("train_rest_month_ticks", MONTH)), {}
    for q in _manned(s):
        i, r = q["id"], q.get("routine")
        if not resting(q) or q.get("training"):                  # (the training squad is planner_training's)
            continue
        since = ready.get(i) if is_ready(r) else at.get(str(i), sent.get(str(i)))
        since = since if isinstance(since, int) and not isinstance(since, bool) else None
        if is_ready(r) and i in small:
            by, since = "small", None
        else:
            by = "ai" if (i in ready if is_ready(r) else i in booked or i in off) else "player"
        out[i] = {"by": by, "routine": r, "since": since, "until": since + month if by == "ai" and since is not None else None}
    return out


def may_rest(s: dict, memory, cfg: dict) -> list:
    """The AI's own squads that train now and could rest: no enemy in reach, no alarm, not out or sheltering;
    the guard of 3 trains on without it, and where a rest takes the uniform off another armed squad keeps its own."""
    if memory is None or s.get("civ_alert") or "military" in _d(s.get("_errors")):
        return []
    try:
        if reachable_threats(s, _traits(s), cfg):
            return []
    except Exception:  # noqa: BLE001  (the threats unread: nobody rests on a guess)
        return []
    rest = rest_routine(_l(_d(s.get("military")).get("routines")), cfg)
    if not rest:
        return []
    squads = _manned(s)
    mine, need = ai_squad_ids(memory, squads), int(cfg.get("min_squad_to_fight", 3))
    train = [q for q in squads if not resting(q) and not q.get("training")]
    out = []
    for q in train:
        if q["id"] not in mine or q.get("ai_orders") or q.get("orders") or q.get("sheltering"):
            continue
        others = [x for x in train if x is not q]
        if sum(x["members"] for x in others) < int(cfg.get("guard_min_soldiers", 3)):
            continue
        if is_off(rest) and not any(in_uniform(x) and armed_of(x) >= need for x in squads if x is not q):
            continue
        out.append(q["id"])
    return out
