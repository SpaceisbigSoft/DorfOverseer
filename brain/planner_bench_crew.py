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
          the army or joins it, so the workers' floor (planner_army_size) is as it was. Never with an enemy in reach,
          under the alarm, in the week after a danger, nor so that under half the armed squads train.
Both under `orders_hands_on`; `orders_crew_on` and `orders_turns_on` for one alone.

(0.111) The first game, B, 25 Dec: "mason 1442" was smoothing (STONECUTTER), and two of the three places went to it for 32
days while the smith waited three days for his and wooden bolts, milking and shearing had no trade at all.
  crew more  `orders_crew_more_on`: a crafter and a farmhand too, and behind the cook the trade that waited longest.
  haulers    `orders_haulers_on`: one to three who only haul, beside the eighth, while HAUL_MANY haul jobs wait and no hauler
             is free for `orders_crew_days`; let go when under HAUL_FEW wait for `orders_crew_idle_days`.
  carpenter  (0.118) of 973 untaken jobs on orders five days old and more (26 and 27 Dec) 111 were carpentry (beds, barrels, chests, doors), and no trade
             of the crew did it. Behind the cook and with `orders_crew_more_on`, as the crafter.
  the many   (0.119) War-hold, night of 28 Dec: 14 mason jobs waited beside 1 or 2 of a crafter's and a farmhand's, and each
             trade had its one hand; 130 pieces of furniture stood unbuilt. From CREW_CROWD waiting jobs (until under CREW_MANY)
             a trade's second hand, and its third with CREW_THIRD hands and three benches, come before the first of a trade
             with CREW_FEW or less (until CREW_MANY). Never at the cost of the cook's first, nor the smith's while arms are short.
  work       `orders_turns_work_on` (OFF: no game has shown it): a squad on its month of work has no room to drill in.
"""

from __future__ import annotations

from digest import _d, _l
from planner_capacity import standing
from planner_core_base import TICKS_PER_DAY, abs_tick
from planner_order_hands import BOOK, hands, on
from util import int_or_none as _int

CONFIG = {
    "orders_crew_on": True,
    "orders_crew_days": 2,          # a trade's jobs untaken so long before it gets hands of its own
    "orders_crew_idle_days": 14,    # no job of the trade for so long before one goes
    "orders_crew_more_on": True,
    "orders_haulers_on": True,
    "orders_turns_work_on": False,
    "orders_turns_on": True,
    "orders_turns_quiet_days": 7,   # no danger for so long before a squad stands its month at the benches
}
TRADES = {
    "cook": ("COOK", "BREWER"),
    "smith": ("FORGE_WEAPON", "FORGE_ARMOR", "FORGE_FURNITURE", "METAL_CRAFT", "SMELT", "BURN_WOOD"),
    "mason": ("STONE_CARVER", "STONE_CRAFT", "MECHANIC"),
    "weaver": ("WEAVER", "CLOTHESMAKER", "PROCESS_PLANT", "LEATHER", "TANNER", "SPINNER"),
    "carpenter": ("CARPENTER",),
    "crafter": ("WOOD_CRAFT", "BONE_CARVE"),
    "farmhand": ("MILK", "SHEARER", "MILLER", "MAKE_CHEESE"),
}                                   # as in the Lua file
CREW_MANY, CREW_MOST = 4, 2
CREW_HANDS, CREW_SHARE = 14, 8
MORE = ("carpenter", "crafter", "farmhand")
HAULER = "hauler"
HAUL_MANY, HAUL_FEW, HAUL_SHOPS = 40, 15, 10
CREW_BIG = 30                       # grown hands from which a trade may have a second
CREW_CROWD, CREW_FEW = 8, 2         # (0.119) waiting jobs that make a trade the one to help first, and the one to wait
CREW_THIRD = 40                     # grown hands from which a crowded trade may have a third
BENCHES = {"cook": ("Kitchen", "Still"), "smith": ("MetalsmithsForge", "Smelter"), "mason": ("Masons",), "weaver": ("Loom", "Clothiers"),
           "carpenter": ("Carpenters",), "crafter": ("Craftsdwarfs",), "farmhand": ("Farmers",)}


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


def _marks(b: dict, jobs: dict) -> tuple:
    """(0.119) ({trades with a crowd of jobs}, {trades with next to none}): each on at one number, off at another."""
    many, few = _d(b.get("many")), _d(b.get("few"))
    b["many"] = {t: 1 for t, (_a, w) in jobs.items() if w >= CREW_CROWD or t in many and w >= CREW_MANY}
    b["few"] = {t: 1 for t, (_a, w) in jobs.items() if w <= CREW_FEW or t in few and w < CREW_MANY}
    return b["many"], b["few"]


def _shared(want: dict, was: dict, order: list, room: int, jobs: dict, many: dict, few: dict, safe: list) -> dict:
    """{trade: hands} of the places there are."""
    one = {t: 0 for t in TRADES}

    def firsts(line, room, step=1):
        for t in line:
            if want[t] >= step > one[t] and room > 0:
                one[t], room = step, room - 1
        return room
    crowded = [t for t in order if t in many and want[t] > 1]
    if crowded:                                         # (0.119)
        room = firsts([t for t in order if t in safe], room)
        room = firsts([t for t in order if t not in few], room)
        while room > 0:
            line = [t for t in crowded if 0 < one[t] < want[t]]
            if not line:
                break                                   # who has the hands keeps them, then the most jobs a hand
            t = min(line, key=lambda t: (one[t] >= (_int(was.get(t)) or 0), -jobs[t][1] / (one[t] + 1), order.index(t)))
            one[t], room = one[t] + 1, room - 1
    for step in (1, 2, 3):                              # each its first before any its second (a third: heirs, a crowd)
        room = firsts(order, room, step)
    return one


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
    more = cfg.get("orders_crew_more_on", True)
    jobs = _trade_jobs(s)
    many, few = _marks(b, jobs)
    for t, (there, waiting) in jobs.items():
        cur = _int(was.get(t)) or 0
        if t in MORE and not (more and t in was):       # switched off, or an older bridge
            want[t] = 0
            continue
        for book, yes in ((since, waiting > 0), (gone, there == 0)):
            at = _int(book.get(t))
            if not yes:
                book.pop(t, None)
            elif at is None or at > now:
                book[t] = now
        third = t in many and n >= CREW_THIRD and sum(standing(_d(s.get("buildings")), x) for x in BENCHES[t]) > CREW_MOST
        cur = min(cur, CREW_MOST + third)
        ask = cur
        if t in since and now - since[t] >= int(cfg.get("orders_crew_days", 2)) * TICKS_PER_DAY:
            ask = max(cur, 3 if third else 2 if waiting >= CREW_MANY and n >= CREW_BIG else 1)
        elif cur and t in gone and now - gone[t] >= int(cfg.get("orders_crew_idle_days", 14)) * TICKS_PER_DAY:
            ask = cur - 1
            gone[t] = now
        from planner_heirs import crew as heirs          # (0.111) a pupil beside the last master of a trade
        want[t] = max(min(CREW_MOST + third, ask), heirs(s, memory, cfg, t, there))
    room = 0 if n < CREW_HANDS - (2 if any(was.values()) else 0) else max(1, n // CREW_SHARE)
    line = _first(s, cfg)
    if more:                                            # the cook first, then who waited longest
        line = [line[0]] + sorted(line[1:] + list(MORE), key=lambda t: since.get(t, now))
    order = sorted(line, key=lambda t: not _int(was.get(t)))      # (who stands at a bench stays: no swaps at 20 bars)
    first = _first(s, cfg)
    one = _shared(want, was, order, room, jobs, many, few, first[:1] + [t for t in first[1:2] if t == "smith"])
    if HAULER in was:
        one[HAULER] = _haulers(s, cfg, n, _int(was.get(HAULER)) or 0, since, gone, now)
    return {t: k for t, k in one.items() if t in was or t not in MORE}


def _haulers(s: dict, cfg: dict, n: int, cur: int, since: dict, gone: dict, now: int) -> int:
    h = _d(s.get("hauling"))
    shops = _int(_d(_d(s.get("carry")).get("shop")).get("waiting")) or 0     # things that lie in the workshops
    wait, idle = _int(_d(h.get("backlog")).get("waiting")), _int(_d(h.get("haulers")).get("idle_any"))
    if not cfg.get("orders_haulers_on", True) or n < CREW_HANDS - (2 if cur else 0):
        return 0
    if wait is None:
        return cur
    for book, yes in ((since, (wait >= HAUL_MANY or shops >= HAUL_SHOPS) and not idle), (gone, wait < HAUL_FEW and shops < HAUL_SHOPS // 2)):
        if not yes:
            book.pop(HAULER, None)
        elif not isinstance(book.get(HAULER), int) or book[HAULER] > now:
            book[HAULER] = now
    most = 1 + (n >= 24) + (n >= 40)
    if HAULER in since and now - since[HAULER] >= int(cfg.get("orders_crew_days", 2)) * TICKS_PER_DAY:
        return most
    if cur and HAULER in gone and now - gone[HAULER] >= int(cfg.get("orders_crew_idle_days", 14)) * TICKS_PER_DAY:
        gone[HAULER] = now
        return cur - 1
    return min(cur, most)


def crew_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_core import Proposal
    m, cfg = ctx.memory, ctx.cfg
    if m is None:
        return
    was = _d(_d(s.get("bench_crew")).get("want"))
    if not (on(cfg) and cfg.get("orders_crew_on", True)):
        if any(_int(v) for v in was.values()):
            proposals.append(Proposal("bench_crew", {"type": "bench_crew", **{t: 0 for t in was}},
                                      "the fixed hands at the benches are switched off: back to all their work", 3))
        return
    if s.get("civ_alert") is True:
        return
    want = crew_wanted(s, m, cfg)
    if want is None or all((_int(was.get(t)) or 0) == n for t, n in want.items()):
        return
    jobs = _trade_jobs(s)
    text = ", ".join(f"{n} {t}{'s' if n > 1 else ''}" for t, n in want.items() if n) or "nobody"
    carry = _int(_d(_d(s.get("hauling")).get("backlog")).get("waiting"))
    if carry and want.get(HAULER, 0) != (_int(was.get(HAULER)) or 0):
        jobs[HAULER] = (carry, carry)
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
    if m is not None:
        _free_rule(s, m, cfg, _l(mil.get("squads")), proposals)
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
    proposals.append(Proposal("bench_turn", {"type": "squad_routine", "squad_id": q["id"], "routine": rest, **({"work": True} if work_on(cfg) else {})},
                              f"{d.get('waiting')} jobs wait at the benches for {d.get('hands')} civilians: {q.get('name') or 'a squad'} "
                              f"({q.get('members')}) works a month in uniform ({rest}), then trains again", 4))


def work_on(cfg) -> bool:
    return bool(on(cfg) and cfg.get("orders_turns_work_on", False))


def record(action: dict, reply: dict, memory, now: int) -> None:
    """A squad sent to work a month (not one that rests: planner's war_leisure sends those to the taverns)."""
    if memory is not None and action.get("type") == "squad_routine" and action.get("work") and _d(reply).get("ok") is True:
        memory.ext.setdefault(BOOK, {}).setdefault("turns", {})[str(action.get("squad_id"))] = now
    if memory is not None and action.get("type") == "bench_free" and "in no room" in str(_d(reply).get("error")):
        _d(_d(memory.ext.get(BOOK)).get("turns")).pop(str(action.get("squad_id")), None)    # (nothing to lend: the next squad's turn)


def _free_rule(s: dict, m, cfg: dict, squads: list, proposals: list) -> None:
    """Its room to drill in is lent out for the month: the bridge gives it back by itself once it is off Ready."""
    from planner_core import Proposal
    from planner_gear_state import is_ready
    turns = _d(_d(m.ext.get(BOOK)).get("turns"))
    by = {str(q.get("id")): q for q in squads if isinstance(q, dict)}
    for k, at in list(turns.items()):
        if k not in by or at > abs_tick(s) or not is_ready(by[k].get("routine")) and abs_tick(s) - at > TICKS_PER_DAY:
            turns.pop(k)
    sec = _d(s.get("bench_crew"))
    if not work_on(cfg) or "ready" not in sec or s.get("civ_alert") is True:
        return
    for k in turns:
        if is_ready(by[k].get("routine")) and by[k]["id"] not in _l(sec.get("freed")):
            proposals.append(Proposal("bench_free", {"type": "bench_free", "squad_id": by[k]["id"]},
                                      f"{by[k].get('name') or 'a squad'} works this month: no room to drill in meanwhile, "
                                      "or its men drill alone and take no job", 4))
            return
