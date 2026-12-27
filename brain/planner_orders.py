"""planner_orders: the work orders kept moving (split out of planner_industry
in 0.105.25, 13c): order slots and the workshop an order goes to, jobs
left without an order, suspended jobs resumed, the AI's orders approved,
stuck orders cancelled (select() then holds the recipe: stuck_hold_days),
coffins on the bench, an order in a stone the dwarves can't reach made
again in any stone (item8). planner_industry re-exports every name here."""

from __future__ import annotations

from digest import _d, _l
from planner_core import *  # noqa: F401,F403

__all__ = ["_order_remake_rule", "remake_due", "_bench_coffins_rule", "STONE_CRAFTS", "order_shop", "_order_slots_rule", "_orphan_jobs_rule", "_unsuspend_rule", "_approve_rule", "_stuck_orders_rule"]


def _bench_coffins_rule(s: dict, memory, proposals: list) -> None:
    """(0.104.21) A tomb level waits for coffins and the AI's coffin order has
    made no job at a workshop for 3 days (Enxah: 29 coffins ordered, none
    started in two game months, 106 dead unburied): coffin jobs put straight
    on a mason's bench (a carpenter's while stone is short), 5 at a time."""
    if memory is None or not jobs_reported(s):
        return
    waiting = sum(int(_d(_d(p.get("furnish")).get("waiting")).get("Coffin") or 0)
                  for p in _l(_d(s.get("projects")).get("open")) if isinstance(p, dict))
    if waiting <= 0:
        return
    now = abs_tick(s)
    idle = []
    for o in _l(s.get("orders")):
        if (isinstance(o, dict) and o.get("by_ai") and str(o.get("recipe") or "").endswith("_coffin")
                and not (_d(o.get("jobs")).get("n") or 0)):
            w = _d(memory.order_watch.get(str(o.get("id"))))
            if isinstance(w.get("since"), int) and now - w["since"] >= 3 * TICKS_PER_DAY:
                idle.append(o)
    if not idle:
        return
    material = "wood" if stone_short(s, 5) else "stone"
    action = {"type": "bench_jobs", "kind": "coffin", "count": min(5, waiting), "material": material}
    if material == "stone" and masons_jammed(s):
        action["make_room"] = True             # (0.104.32) lift autoslab's stuck engrave jobs
    proposals.append(Proposal("coffins", action,
                              f"a tomb level waits for {waiting} coffin(s) and the AI's coffin order has made no job "
                              f"in {(now - _d(memory.order_watch.get(str(idle[0].get('id')))).get('since', now)) // TICKS_PER_DAY} "
                              f"days: put {min(5, waiting)} straight on a {'carpenter' if material == 'wood' else 'mason'}'s bench", 3))


ORDER_REMAKE_DAYS = 7     # (item8) default for order_remake_days


def remake_due(s: dict, memory, cfg: dict) -> list:
    """(0.105.112 item8) The AI's one-time orders for a stone recipe in one
    named stone that have made no job in order_remake_days: [(order, days)].
    B (24 Nov): a stone coffin order in the fort's bauxite stone, placed in
    264, made no job in 2,349 days: all six bauxite boulders lay on the
    flooded level (z136) the dwarves can't walk to, so DF never found one; the
    stuck rule leaves the last coffin order standing while the dead wait, and
    the coffins rule put coffins straight on the bench every few minutes."""
    if memory is None or not jobs_reported(s) or "orders" in _d(s.get("_errors")):
        return []
    days_ = int(cfg.get("order_remake_days", ORDER_REMAKE_DAYS))
    now = abs_tick(s)
    out = []
    for o in _l(s.get("orders")):
        if not isinstance(o, dict) or not o.get("by_ai") or o.get("repeats") or o.get("validated") is False:
            continue
        recipe, mat = str(o.get("recipe") or ""), str(o.get("material") or "")
        if not recipe.startswith("stone_") or not mat.startswith("INORGANIC:") or (o.get("amount_left") or 0) <= 0:
            continue
        if _d(o.get("jobs")).get("n"):
            continue
        w = _d(memory.order_watch.get(str(o.get("id"))))
        if not isinstance(w.get("since"), int):
            continue
        days = stuck_days(w, now)
        if days >= days_:
            out.append((o, days))
    return out


def _order_remake_rule(s: dict, memory, cfg: dict, proposals: list) -> None:
    """(item8) Each such order (one a cycle) taken off and made again in any
    stone the masons can reach (wood where stone is short and the recipe has
    a wooden kind): two steps of the one rule, the cancel first. No stuck
    hold is booked: the recipe isn't what failed, the stone was."""
    due = remake_due(s, memory, cfg)
    if not due:
        return
    o, days = max(due, key=lambda t: t[1])
    from planner_building_stores import WOODEN_FURNITURE
    recipe, amount = str(o.get("recipe")), min(int(o.get("amount_left") or 1), 50)
    mat = str(o.get("material")).split(":", 1)[1].lower().replace("_", " ")
    wooden = WOODEN_FURNITURE.get(recipe)
    if stone_short(s, amount) and wooden and _has_shop(_d(s.get("buildings")), "Carpenters") \
            and int(_d(s.get("stocks")).get("wood") or 0) >= amount:
        remade, how = {"type": "work_order", "recipe": wooden, "amount": amount}, "in wood (stone is short)"
    elif stone_short(s, amount):
        return                              # no stone to make it of: the quarry rule first
    else:
        remade, how = {"type": "work_order", "recipe": recipe, "amount": amount}, "in any stone the masons can reach"
    proposals.append(Proposal("order_remake", {"type": "cancel_work_order", "order_id": o.get("id")},
                              f"the AI's {recipe} order in {mat} ({amount} left) has made no job in {days} days "
                              f"(no {mat} the dwarves can reach): take it off", 3))
    proposals.append(Proposal("order_remake", remade,
                              f"the {recipe} order in {mat} taken off: {amount} made again {how}", 3, True))


STONE_CRAFTS = ("crafts", "ring", "bracelet", "earring", "amulet", "figurine", "mug", "scepter", "crown", "goblet")


def order_shop(recipe) -> str | None:
    """(0.104.23) The workshop an AI order is made at, where it's sure: the
    table above, then stone furniture and blocks at the mason's."""
    r = str(recipe or "")
    shop = recipe_shop(r)
    if shop:
        return shop
    if r.startswith("stone_"):
        return "Craftsdwarfs" if any(r.endswith(k) or k in r for k in STONE_CRAFTS) else "Masons"
    return None


def _order_slots_rule(s: dict, proposals: list, cfg: dict | None = None, memory=None) -> None:
    """(0.104.23) A workshop whose order slots ("max general orders") are all
    held by jobs nobody is on, while the AI's orders for it get no job:
    five more slots (to 15 at most). Enxah's masons: autoslab's 5 engrave
    jobs waited 250 days for blank slabs and held every slot, so the AI's
    slab, coffin and block orders never reached the bench.
    (0.113) Not while the kind has a place without it (planner_bench_spread)."""
    from planner_bench_spread import room_elsewhere
    if not jobs_reported(s):
        return
    waiting = {}
    for o in _l(s.get("orders")):
        if isinstance(o, dict) and o.get("by_ai") and o.get("active") and not (_d(o.get("jobs")).get("n") or 0):
            shop = order_shop(o.get("recipe"))
            if shop:
                waiting.setdefault(shop, []).append(str(o.get("recipe")))
    for w in _l(_d(s.get("order_desk")).get("workshops")):
        if not isinstance(w, dict) or not isinstance(w.get("job_list"), list):
            continue
        mx = int(w.get("max_orders") or 0)
        from_orders = [j for j in w["job_list"] if isinstance(j, dict) and j.get("order")]
        if (mx and mx < 15 and len(from_orders) >= mx and not any(j.get("worker") for j in from_orders)
                and waiting.get(str(w.get("type"))) and not room_elsewhere(s, _d(cfg), w, memory)):
            proposals.append(Proposal("order_slots", {"type": "order_slots", "workshop_id": w.get("id"),
                                                      "max": min(15, mx + 5)},
                                      f"the {w.get('type')} workshop's {mx} order slots are all held by jobs nobody is "
                                      f"on ({', '.join(sorted({str(j.get('type')) for j in from_orders}))}) while the "
                                      f"AI's {', '.join(sorted(set(waiting[str(w.get('type'))]))[:3])} get none: "
                                      f"{min(15, mx + 5)} slots", 2))
            return


def _orphan_jobs_rule(s: dict, proposals: list) -> None:
    """(0.104.34) Jobs left on the benches by work orders that are gone (the
    AI cancels a stuck order, DF keeps its jobs, unworked for good: Enxah's
    three craftsdwarf's held 14 such jewellery and craft jobs while 21 dwarves
    badly wanted to craft): taken off."""
    n = int(_d(s.get("order_desk")).get("orphan_jobs") or 0)
    if n > 0:
        proposals.append(Proposal("orphan_jobs", {"type": "clear_orphan_jobs"},
                                  f"{n} job(s) wait on the workshops' benches for work orders that are gone: take "
                                  "them off, so the benches take new work", 3))


def _unsuspend_rule(s: dict, proposals: list) -> None:
    """(0.104.13) The AI's own orders whose jobs a workshop suspended: taken
    up again (the player's "resume"). An order's suspended job never moves by
    itself, so it was cancelled as stuck after 28 days and placed again, round
    and round (Enxah: the wooden bucket 31 times while patients waited for
    water). Never a construction or a player's job (the bridge checks)."""
    held = [o for o in _l(s.get("orders")) if isinstance(o, dict) and o.get("by_ai")
            and (_d(o.get("jobs")).get("suspended") or 0) > 0]
    if not held:
        return
    what = sorted({str(o.get("recipe") or o.get("job")) for o in held})
    proposals.append(Proposal("unsuspend", {"type": "unsuspend_orders"},
                              f"{len(held)} of the AI's work order(s) have a suspended job ({', '.join(what[:4])}): "
                              "resume them", 3))


def _approve_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """(0.101.2) The AI's own orders the manager hasn't approved in
    `approve_after_days` (no working office yet: an office needs a chair, a
    chair needs an approved order) are approved by the AI itself."""
    if memory is None or "orders" in _d(s.get("_errors")):
        return              # (0.105.46, I3) only from a fresh order list that shows unapproved orders
    now = abs_tick(s)
    waiting = []
    for o in _l(s.get("orders")):
        if isinstance(o, dict) and o.get("by_ai") and o.get("validated") is False:
            w = _d(memory.order_watch.get(str(o.get("id"))))
            if isinstance(w.get("since"), int) and now - w["since"] >= cfg["approve_after_days"] * TICKS_PER_DAY:
                waiting.append(o)
    # (0.101.4) no order in the fort has started at all (none active) after
    # `approve_after_days`+2 days: the manager has no office chair to hand them
    # out from. One chair is made straight at a workshop.
    mine = [o for o in _l(s.get("orders")) if isinstance(o, dict) and o.get("by_ai")]
    if mine and not any(isinstance(o, dict) and o.get("active") for o in _l(s.get("orders"))):
        old = [o for o in mine if isinstance(_d(memory.order_watch.get(str(o.get("id")))).get("since"), int)
               and now - memory.order_watch[str(o.get("id"))]["since"] >= (cfg["approve_after_days"] + 2) * TICKS_PER_DAY]
        # (0.110 r3) an office of the manager's with a chair standing in it: one more chair starts no order
        if old and any(isinstance(x, dict) and x.get("manager_owns") and _d(x.get("built")).get("Chair")
                       for x in _l(_d(s.get("order_desk")).get("offices"))):
            notes.append(f"none of the fort's {len(mine)} AI work order(s) has started, though the manager's office has its chair: "
                         "they wait for the manager's round or for what they are made of")
        elif old:
            proposals.append(Proposal("bootstrap_chair", {"type": "bootstrap_chair"},
                                      f"none of the fort's {len(mine)} AI work orders has started: the manager hands "
                                      "orders out only from an office with a chair, and the chair waits on an order. "
                                      "Make one chair straight at a workshop", 1))
    if waiting:
        # (0.105.46, I3) the very orders it approved within approve_after_days
        # show unapproved again: approving them again is a loop, not a fix
        from order_check import approve_repeat
        if approve_repeat(memory, [o.get("id") for o in waiting], cfg, now):
            notes.append(f"{len(waiting)} of the AI's work orders it approved lately show unapproved again: "
                         "not approved again in a loop (the game takes the approval back)")
            return
    if waiting:
        # (0.104.71) say why as it is: Enxah's manager has an office with a chair
        # and is busy hauling, so "no working office" was wrong
        offices = [x for x in _l(_d(s.get("order_desk")).get("offices")) if isinstance(x, dict)]
        has_office = any(x.get("manager_owns") and _d(x.get("built")).get("Chair") for x in offices)
        job = _d(_d(s.get("order_desk")).get("manager")).get("job")
        why = (f"the manager is busy ({job})" if has_office and job else
               "the manager has an office but hasn't come to it" if has_office else
               "no working office yet: it needs a chair, which needs an approved order")
        proposals.append(Proposal("approve_orders", {"type": "approve_orders"},
                                  f"{len(waiting)} of the AI's work orders have waited "
                                  f"{cfg['approve_after_days']}+ days for the manager's approval ({why}): approve them", 2))


def _sheet_hint(s: dict, what: str) -> str:
    """(item5) A quire or scroll order stalled by sheets stuck in a workshop: why."""
    from planner_paper import SHEET_RECIPES, sheet_stall
    if what not in SHEET_RECIPES:
        return ""
    why = sheet_stall(s)
    return f" ({why})" if why else ""


def _stuck_orders_rule(s: dict, memory, cfg: dict, proposals: list) -> None:
    """The AI's own work orders that have stood still: copies of one order
    (0.54 piled up two dozen coke orders on one smelter) after 2 weeks, all
    but the one that moved last; a single one after 4 weeks. Cancelled, a few
    a cycle, and not placed again for 4 weeks (select holds it); one that gets
    stuck again after that is Needs you (_watchdog_notes)."""
    if memory is None:
        return
    if "orders" in _d(s.get("_errors")):
        return          # (0.104.81, 13c) no fresh order list: the watch is stale, cancel nothing
    now = abs_tick(s)
    groups: dict[str, list] = {}
    # (0.101.2) an order still waiting for the manager's approval isn't stuck
    unapproved = {str(o.get("id")) for o in _l(s.get("orders")) if isinstance(o, dict) and o.get("validated") is False}
    # (0.101.4) nor is any order while none at all has started (no manager's
    # office: cancelling and placing them again only churns)
    orders = [o for o in _l(s.get("orders")) if isinstance(o, dict)]
    if any("validated" in o for o in orders) and not any(o.get("active") for o in orders):
        return
    # (0.105.48, A2-7) copies are orders of one recipe in one material: an
    # iron helm order and a steel one are two orders (the material as the
    # order list gives it, normalised as the stuck memory's key)
    from order_check import miss_key
    from planner_order_life import pieces_wait      # (0.118h)
    mat_of = {str(o.get("id")): o.get("material") for o in orders}
    for k, w in memory.order_watch.items():
        if k in unapproved:
            continue
        if (isinstance(w, dict) and w.get("by_ai") and isinstance(w.get("since"), int)
                and (w.get("left") or 0) > 0):
            groups.setdefault(miss_key(str(w.get("what")), mat_of.get(k)), []).append((watch_since(w), k, w))
    out = []
    for gkey, lst in sorted(groups.items()):
        what = gkey.split("|", 1)[0]
        # (r1g8) the fort's drink and meals, while short or under the alarm,
        # are never cancelled as stuck (nor booked, so never banned): the
        # order waits for the stills and kitchens (E: 9 brew cancels, bans of
        # 28-112 days, drink 1,458 -> 183 while dwarves died of thirst)
        # (x4, S7) but their stalled extra copies still go: one order of each
        # recipe (and material) stays standing, the trim books no stuck hold
        kept = supply_order_kept(s, what, cfg)
        lst.sort()
        if len(lst) > 1:
            # (0.118o) the copy kept: the one that moved last, but before it one whose job lies ready for pieces a building waits for
            ready = [r for r in lst if pieces_wait(r[1], what, stuck_days(r[2], now), s, cfg, memory)]
            if ready:
                lst = [r for r in lst if r is not ready[-1]] + ready[-1:]
            for since, k, w in lst[:-1]:
                days = stuck_days(w, now)    # (r1g8) the alarm's days don't count
                if days >= cfg["order_stuck_days"]:
                    out.append((0, k, what, f"{len(lst)} of the AI's {what} orders and this one hasn't moved in "
                                            f"{days} days: cancel it (one is kept"
                                            + (f"; {kept}: the one that moved last stands" if kept and not ready else "") + ")", False))
            lst = lst[-1:]
        if kept:
            continue
        since, k, w = lst[0]
        days = stuck_days(w, now)
        # (0.105.22) the last slab or coffin for the waiting dead stays (B: 19
        # cancelled, each "not placed again for 28 days" while ghosts killed)
        if what in ("stone_slab", "stone_coffin") and (int(_d(s.get("dead")).get("ghosts") or 0) > 0
                                                       or int(_d(s.get("dead")).get("unburied") or 0) > 0):
            continue
        if days >= cfg["order_stuck_you_days"] and not _stuck_before(memory, what, now, cfg) \
                and not pieces_wait(k, what, days, s, cfg, memory):
            out.append((1, k, what, f"the AI's {what} order ({w.get('left')} left) hasn't moved in {days} days: "
                                    f"cancel it (not placed again for {cfg['stuck_retry_days']} days)"
                                    + _sheet_hint(s, what), True))
    taken = {p.action.get("order_id") for p in proposals if p.action.get("type") == "cancel_work_order"}
    for _, k, what, why, single in sorted(out)[:cfg["stuck_cancel_max"]]:
        try:
            oid = int(k)
        except ValueError:
            continue
        if oid in taken:                    # (another rule cancels it this cycle)
            continue
        action = {"type": "cancel_work_order", "order_id": oid}
        if single:
            action["stuck"] = what
        proposals.append(Proposal("stuck_order", action, why, 6))
