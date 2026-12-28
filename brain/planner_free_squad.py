"""(0.119) A resting squad's free week, all its men together.

War-hold, 28 Dec 2026: 80 of 95 adults badly missed friends, 48 of the 51 soldiers among them. Soldiers on duty were free 0 to 2% of the
time, those off duty worked (55% at jobs, 14% hauling, 9% smoothing), and the free days came one man at a time. Friends are made by those
who are free together. So the squad whose turn it is does no work for the first week or so of its month off, held in no burrow: tavern
and temples are open to it, and it stays in uniform on "Ready".

    turn    one squad at a time, each at most once in `freetime_squad_again_days`, the one longest without first
    guard   another squad of three or more stays on duty; an alarm, a threat in reach or a short larder calls them back at once
    size    no more than one in `freetime_squad_one_in` of the grown; while it lasts nobody else is given free days
            (planner_freetime); ten men at most, as many as the single leaves may be
    worth   judged by itself (freetime.squads, friends counted), given up under one in ten of 24 met

No worker is lost: a soldier off duty counts as none (planner_workforce). The bridge's half: lua/ai-feat-freetime.lua `squad`."""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, abs_tick
from util import int_or_none as _num

RULE = "free_squad"
GUARD, MOST, DAY = 3, 10, 1200
CONFIG = {
    "freetime_squad_on": True,
    "freetime_squad_again_days": 84,
    "freetime_squad_one_in": 6,
    "freetime_squad_begin_days": 14,           # so far into its month off a week still fits
    "free_squad_cooldown_ticks": 3 * DAY,
}


def week_on(v: dict) -> bool:
    return any(_d(x).get("squad") is not None for x in _l(v.get("out")))


def trouble(s: dict, cfg: dict, away: int) -> str:
    """Danger, a short larder or an unread report: planner_freetime's own test, without its verdict on the single leaves."""
    from planner_freetime import hindrance
    return hindrance({**s, "freetime": {}}, cfg, away)


def _began(memory, sid):
    from planner_gear_state import gear_mem
    m = gear_mem(memory)
    return next((t for t in (_num(_d(m.get(k)).get(str(sid))) for k in ("rested_at", "off_at")) if t is not None), None)


def pick(s: dict, cfg: dict, memory) -> dict | None:
    from planner_gear_state import resting
    from planner_leisure import squad_shortage
    from planner_off_duty import off_squads
    v, now = _d(s.get("freetime")), abs_tick(s)
    grown, off = _num(_d(s.get("dwarves")).get("adults")) or 0, off_squads(s, cfg)
    squads = [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("id") is not None]
    if not any(not resting(q) and (_num(q.get("members")) or 0) >= GUARD and not q.get("orders") and not q.get("ai_orders") for q in squads):
        return None
    short, can = squad_shortage(s), []
    for q in squads:
        n, began, last = off.get(q["id"], 0), _began(memory, q["id"]), _num(_d(v.get("weeks")).get(str(q["id"])))
        if (GUARD <= n <= MOST and n * int(cfg["freetime_squad_one_in"]) <= grown and began is not None
                and 0 <= now - began <= int(cfg["freetime_squad_begin_days"]) * DAY
                and (last is None or last >= int(cfg["freetime_squad_again_days"]))
                and _d(short.get(q["id"])).get("short", n)):
            can.append((last is not None, -(last or 0), -_d(short.get(q["id"])).get("short", 0), q["id"], q))
    return min(can, key=lambda r: r[:4])[4] if can else None


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_friends import beats
    v, cfg = s.get("freetime"), ctx.cfg
    if (not cfg.get("freetime_squad_on") or not isinstance(v, dict) or v.get("error") or not isinstance(v.get("out"), list)
            or week_on(v) or trouble(s, cfg, 0)):
        return
    t = _d(v.get("squads"))
    if not beats(_num(t.get("n")) or 0, _num(t.get("met")) or 0, 0, 0, int(cfg["freetime_judged"]), float(cfg["freetime_worth"])):
        return
    q = pick(s, cfg, ctx.memory)
    if q is None:
        return
    days = int(cfg["freetime_days"])
    proposals.append(Proposal(RULE, {"type": "free_days", "squad": q["id"], "most": MOST, "days": days},
                              f"{q.get('name') or 'a squad'} is off duty: its {q.get('members')} men do no work for {days} days, all together, "
                              "the tavern and the temples open to them; friends are made by those who are free at the same time", 5))
