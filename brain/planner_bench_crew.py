"""Fixed hands at the benches, and soldiers' turns at them (0.110, 3.3 second part; lua/ai-feat-bench_crew.lua).

run200, 24 Dec: 331 of 645 cancelled orders had a job waiting at a bench that 26 and more dwarves could have taken; 69 of
101 adults were soldiers on constant training and the 31 others hauled, gathered and dug.

  crew    one to three smiths, masons, cooks (they brew too) and weavers with no other work. One for a trade whose jobs
          have stood untaken `orders_crew_days`; a second while CREW_MANY of them stand so. Fewer only once no job of
          the trade has been there for `orders_crew_idle_days`. At most one of CREW_SHARE grown hands in all, none under
          CREW_HANDS hands; the cook first, the smith next while metal or arms are short.
  turns   in a fort where every squad trains (Militarism 50+; below it half of them work already) one squad in four stands
          a month on "Ready" by turns while too many jobs wait for hands (planner_order_hands): uniform and weapon on, no
          training, so its men take jobs. planner_gear_train puts it back on training after the month. Nobody leaves
          the army or joins it, so the workers' 45% floor (planner_army_size) is as it was. Never with an enemy in reach,
          under the alarm, in the week after a danger, nor so that under half the armed squads train.
Both under `orders_hands_on`; `orders_crew_on` and `orders_turns_on` for one alone.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY, abs_tick
from planner_order_hands import BOOK, hands, on
from util import int_or_none as _int

CONFIG = {
    "orders_crew_on": True,
    "orders_crew_days": 2,          # a trade's jobs untaken so long before it gets hands of its own
    "orders_crew_idle_days": 14,    # no job of the trade for so long before one goes
    "orders_turns_on": True,
    "orders_turns_quiet_days": 7,   # no danger for so long before a squad stands its month at the benches
}
TRADES = {
    "cook": ("COOK", "BREWER"),
    "smith": ("FORGE_WEAPON", "FORGE_ARMOR", "FORGE_FURNITURE", "METAL_CRAFT", "SMELT", "BURN_WOOD"),
    "mason": ("STONE_CARVER", "STONECUTTER", "STONE_CRAFT", "MECHANIC"),
    "weaver": ("WEAVER", "CLOTHESMAKER", "PROCESS_PLANT", "LEATHER", "TANNER", "SPINNER"),
}                                   # as in the Lua file
CREW_MANY, CREW_MOST = 4, 2
CREW_HANDS, CREW_SHARE = 14, 8
CREW_BIG = 30                       # grown hands from which a trade may have a second


def _trade_jobs(s: dict) -> dict:
    """{trade: (jobs there are, jobs nobody is at)}: the AI's orders, and every waiting job by labour."""
    all_, wait, by = {}, {}, {lab: t for t, labs in TRADES.items() for lab in labs}
    for o in _l(s.get("orders")):
        j = _d(_d(o).get("jobs"))
        t = by.get(j.get("labor"))
        if t:
            n = _int(j.get("n")) or 0
            all_[t] = all_.get(t, 0) + n
            wait[t] = wait.get(t, 0) + max(0, n - (_int(j.get("working")) or 0) - (_int(j.get("suspended")) or 0))
    rows: dict = {}
    for w in _l(_d(s.get("labor")).get("waiting")):
        t = by.get(_d(w).get("labor"))
        if t:
            rows[t] = rows.get(t, 0) + (_int(w.get("jobs")) or 0)
    return {t: (max(all_.get(t, 0), rows.get(t, 0)), max(wait.get(t, 0), rows.get(t, 0))) for t in TRADES}


def _first(s: dict, cfg: dict) -> list:
    from planner_stock_word import metal_short
    arms = _int(_d(_d(s.get("military")).get("gear")).get("weapon_gaps")) or 0
    return ["cook", "smith", "mason", "weaver"] if arms or metal_short(s, cfg) else ["cook", "mason", "weaver", "smith"]


def crew_wanted(s: dict, memory, cfg: dict) -> dict | None:
    """{trade: how many}; None: can't be told, or nothing to change."""
    sec = _d(s.get("bench_crew"))
    was = _d(sec.get("want"))
    n, now = hands(s), abs_tick(s)
    if not was or n is None or {"orders", "labor", "bench_crew"} & set(_d(s.get("_errors"))):
        return None
    b = memory.ext.setdefault(BOOK, {})
    since, gone = b.setdefault("wait", {}), b.setdefault("quiet", {})
    want = {}
    for t, (there, waiting) in _trade_jobs(s).items():
        cur = _int(was.get(t)) or 0
        for book, yes in ((since, waiting > 0), (gone, there == 0)):
            at = _int(book.get(t))
            if not yes:
                book.pop(t, None)
            elif at is None or at > now:
                book[t] = now
        ask = cur
        if t in since and now - since[t] >= int(cfg.get("orders_crew_days", 2)) * TICKS_PER_DAY:
            ask = max(cur, 2 if waiting >= CREW_MANY and n >= CREW_BIG else 1)
        elif cur and t in gone and now - gone[t] >= int(cfg.get("orders_crew_idle_days", 14)) * TICKS_PER_DAY:
            ask = cur - 1
            gone[t] = now
        from planner_heirs import crew as heirs          # (0.111) a pupil beside the last master of a trade
        ask = max(ask, heirs(s, memory, cfg, t, there))
        want[t] = min(CREW_MOST, ask)
    room = 0 if n < CREW_HANDS - (2 if any(was.values()) else 0) else max(1, n // CREW_SHARE)
    order = sorted(_first(s, cfg), key=lambda t: not _int(was.get(t)))      # (who stands at a bench stays: no swaps at 20 bars)
    one = {t: 0 for t in TRADES}
    for step in (1, 2):                                 # each its first before any its second
        for t in order:
            if want[t] >= step and room > 0:
                one[t], room = step, room - 1
    return one


def crew_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_core import Proposal
    m, cfg = ctx.memory, ctx.cfg
    if m is None:
        return
    was = _d(_d(s.get("bench_crew")).get("want"))
    if not (on(cfg) and cfg.get("orders_crew_on", True)):
        if any(_int(v) for v in was.values()):
            proposals.append(Proposal("bench_crew", {"type": "bench_crew", **{t: 0 for t in TRADES}},
                                      "the fixed hands at the benches are switched off: back to all their work", 3))
        return
    if s.get("civ_alert") is True:
        return
    want = crew_wanted(s, m, cfg)
    if want is None or all((_int(was.get(t)) or 0) == n for t, n in want.items()):
        return
    jobs = _trade_jobs(s)
    text = ", ".join(f"{n} {t}{'s' if n > 1 else ''}" for t, n in want.items() if n) or "nobody"
    proposals.append(Proposal("bench_crew", {"type": "bench_crew", **want},
                              f"jobs waiting for hands: {', '.join(f'{t} {w}' for t, (_a, w) in jobs.items() if w) or 'none'}: "
                              f"{text} at the benches and at no other work", 4))


def turn_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_core import Proposal, _traits, player_rules, reachable_threats
    from planner_draft_guard import held_danger
    # (only squads on constant training: another routine is the player's choice)
    from planner_gear_state import ai_squad_ids, armed_of, gear_mem, is_ready, rest_routine, resting
    m, cfg = ctx.memory, ctx.cfg
    mil = _d(s.get("military"))
    if (m is None or not on(cfg) or not cfg.get("orders_turns_on", True) or _d(s.get(BOOK)).get("luxury_waits") is not True
            or not player_rules(s)["train_squads"] or "military" in _d(s.get("_errors")) or s.get("civ_alert") is True):
        return
    traits = ctx.traits or _traits(s)
    if ((traits.get("militarism", 0) or 0) < cfg["train_rotate_below_militarism"]
            or (ctx.citizens or 0) < cfg["train_min_citizens"]
            or reachable_threats(s, traits, cfg) or held_danger(s, m, cfg, int(cfg.get("orders_turns_quiet_days", 7)))):
        return
    rest = rest_routine(_l(mil.get("routines")), cfg)
    if not is_ready(rest):
        return                                          # off duty DF has them put weapon and armour away
    squads = [q for q in _l(mil.get("squads")) if isinstance(q, dict) and q.get("id") is not None and (_int(q.get("members")) or 0) > 0]
    armed = [q for q in squads if armed_of(q)]
    away = [q for q in squads if resting(q)]
    if len(squads) < 2 or len(away) >= max(1, len(squads) // 4):
        return
    if any(p.action.get("type") == "squad_routine" for p in proposals):
        return
    last, mine = _d(gear_mem(m).get("rest")), ai_squad_ids(m, squads)
    can = [q for q in squads if q["id"] in mine and q["id"] in m.squads_trained and "constant" in str(q.get("routine")).lower() and not q.get("ai_orders")
           and not _int(q.get("orders")) and not q.get("sheltering") and not q.get("training")
           and sum(1 for x in armed if x is not q and not resting(x)) * 2 >= len(armed)]
    if not can:
        return
    q = min(can, key=lambda q: (_int(last.get(str(q["id"]))) or 0, -(_int(q.get("members")) or 0), q["id"]))
    d = _d(s.get(BOOK))
    proposals.append(Proposal("bench_turn", {"type": "squad_routine", "squad_id": q["id"], "routine": rest},
                              f"{d.get('waiting')} jobs wait at the benches for {d.get('hands')} civilians: {q.get('name') or 'a squad'} "
                              f"({q.get('members')}) works a month in uniform ({rest}), then trains again", 4))
