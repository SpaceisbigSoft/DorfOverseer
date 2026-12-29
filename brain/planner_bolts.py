"""(item2) Bolts for the crossbow squad: one open order at a time, sized to
the gap, and another material when one stalls or is held.

Why (fort A, the War-hold, 25 Nov 21:35-23:00, at war with the goblins): 10
crossbow soldiers with 0 of the 500 bolts wanted. The `arms` rule ordered 5
lots of wooden bolts each cycle (21:37, 22:20, 22:21, 22:22, 22:23): the gap
was 500 wanted less 25 a queued lot, and each order was capped at 5 lots, so
one order never closed it. `stuck_order` cancelled the orders that stood at
"2 left" (21:35, 21:54, 22:38), each recipe hold 28 then 56 days, and nothing
was ordered in another material meanwhile; the range shot the stock away
(125 -> 61 -> 19 -> 0 in an hour). Called from
planner_military_squads._ranged_squad_rule.

(0.110, package 1.11, with arrivals_birds_on) Of the wood ordered in the last years of the night of 24 Dec
wooden bolts took 72-84% in A, 69-79% in F, 37-68% in C, nearly all shot at the range; each tree angers
the wild. So: bone first, metal while no soldier waits for a weapon, wood last and never more than
bolts_wood_share of the wood ordered this year and last (`note_wood` keeps the book, memory.ext["bolt_wood"]);
the range has bolts_practice_per_soldier at a time, the rest of a squad's bolts are for the fight, and what
is made for the range is bolts_practice_year lots a soldier a year at most.
"""

from __future__ import annotations

from digest import _d, _l
from planner_bolt_store import available
from planner_core import (GEAR_METALS, TICKS_PER_DAY, Proposal, _has_shop, abs_tick, order_job_state, stuck_days,
                          stuck_hold_days)

__all__ = ["BOLT_RECIPES", "bolt_orders", "bolts_held", "bolts_order", "reserve_split", "bolts_low"]

NUMBERS = {"bolts_wood_share": 0.15,         # wooden bolts' part of the wood ordered (two years)
           "bolts_wood_free": 3,              # ...and these lots a year whatever the share
           "bolts_wood_rich_share": 0.40,     # (0.115) ...for the range of a military fort with much wood in store (0: never)
           "bolts_wood_rich": 120,            # logs in store from which that holds,
           "bolts_wood_rich_end": 60,         # till so few are left: the range takes none of these last ones
           "bolts_wood_rich_militarism": 50,
           "bolts_practice_per_soldier": 10,  # bolts a soldier's range may use up at a time (the rest: combat only)
           "bolts_practice_year": 8,          # lots (25) a soldier a year made for the range (0.112: was 2; see bars_first)
           "bolts_low_bars_keep": 5,          # bars left for armour while the squads are nearly out of bolts
           "bolts_low_wood_keep": 4}          # ...and logs; wood then for one fill of the fight's bolts a year, whatever the share
BOLT_RECIPES = ("metal_bolts", "wooden_bolts", "bone_bolts")


def _answered(cfg) -> bool:
    v = cfg.get("arrivals_birds_on") if isinstance(cfg, dict) else None
    return True if v is None else bool(v)


def _n(cfg, k):
    v = cfg.get(k) if isinstance(cfg, dict) else None
    return NUMBERS[k] if v is None else v


def wood_book(memory) -> dict:
    return _d(_d(getattr(memory, "ext", None)).get("bolt_wood"))


def _wood_year(ext: dict, year: int) -> dict:
    b = _d(ext.get("bolt_wood"))
    if b.get("year") == year:
        return b
    kept = _d(b.get("now")) if b.get("year") == year - 1 else {}
    return {"year": year, "last": kept, "now": {}, "ids": b.get("ids") or []}


def _add_wood(row: dict, recipe, n: int, store: bool = False) -> None:
    row["all"] = row.get("all", 0) + n
    if recipe == "wooden_bolts":
        key = "store" if store else "bolts"
        row[key] = row.get(key, 0) + n


def note_wood(s: dict, memory) -> None:
    """Each cycle: the logs the orders seen for the first time ask for, bolts apart, this year's and last year's."""
    from order_check import order_needs
    ext = getattr(memory, "ext", None)
    year, now = _d(s.get("date")).get("year"), abs_tick(s)
    if not isinstance(ext, dict) or not isinstance(year, int) or "orders" in _d(s.get("_errors")):
        return
    b = _wood_year(ext, year)
    ids, new, now_ = set(_l(b.get("ids"))), [], dict(_d(b.get("now")))
    for o in _l(s.get("orders")):
        i = o.get("id") if isinstance(o, dict) else None
        if not isinstance(i, int):
            continue
        new.append(i)
        n = o.get("amount_total")
        n = n if isinstance(n, int) and n > 0 else o.get("amount_left")
        if i in ids or not isinstance(n, int) or n <= 0 or _d(order_needs(o.get("recipe"))).get("input", None) != ("wood", 1):
            continue
        # The reply already booked the store's orders by id.
        _add_wood(now_, o.get("recipe"), n)
    ext["bolt_wood"] = dict(b, now=now_, ids=sorted(new), tick=now)


def book_wood(action: dict, reply: dict, memory, now) -> None:
    """An order just placed, by the number the game gave it: one done before the next report is counted too."""
    from order_check import order_needs
    ext, a, i = getattr(memory, "ext", None), _d(action), _d(reply).get("order_id")
    n = _d(reply).get("amount") or a.get("amount")
    if not isinstance(ext, dict) or a.get("type") != "work_order" or _d(reply).get("ok") is not True \
            or not isinstance(i, int) or not isinstance(n, int) or n <= 0 \
            or _d(order_needs(a.get("recipe"))).get("input") != ("wood", 1):
        return
    b, year = _d(ext.get("bolt_wood")), int(now) // 403200
    store = a.get("recipe") == "wooden_bolts" and a.get("bolt_store") is True
    if store:
        # Keep the order's purpose even if it opens the year's book.
        b = _wood_year(ext, year)
    if b.get("year") != year or i in _l(b.get("ids")):
        return
    row = dict(_d(b.get("now")))
    _add_wood(row, a.get("recipe"), n, store)
    ext["bolt_wood"] = dict(b, ids=[*_l(b.get("ids")), i], now=row)


def _wood_counts(memory, store: bool = False) -> tuple[int, int, int]:
    b = wood_book(memory)
    own, other = ("store", "bolts") if store else ("bolts", "store")
    rows = [_d(b.get(k)) for k in ("now", "last")]
    # Neither allowance grows or shrinks when the other orders bolts.
    every = sum(r.get("all", 0) - r.get(other, 0) for r in rows)
    return every, sum(r.get(own, 0) for r in rows), rows[0].get(own, 0)


def wood_share(memory) -> float | None:
    """The squads' share of wood ordered this year and last, with store orders apart."""
    every, bolts, _ = _wood_counts(memory)
    return bolts / every if every else None


def wood_rich(s: dict, memory, cfg, wood: int) -> bool:
    """(0.115) The owner, 25 Dec 21:53: more wood may go to the range while the stock is good. Military forts only, so that the
    types stay different; from `bolts_wood_rich` logs on, till `bolts_wood_rich_end` are left (kept in memory: no to and fro)."""
    ext = getattr(memory, "ext", None)
    mil = _d(_d(s.get("settings")).get("traits")).get("militarism")
    if (not isinstance(ext, dict) or float(_n(cfg, "bolts_wood_rich_share")) <= float(_n(cfg, "bolts_wood_share"))
            or not isinstance(mil, (int, float)) or mil < _n(cfg, "bolts_wood_rich_militarism")):
        return False
    ext["bolt_wood_rich"] = yes = wood > int(_n(cfg, "bolts_wood_rich_end" if ext.get("bolt_wood_rich") is True else "bolts_wood_rich"))
    return yes


def wood_lots(memory, cfg, fill: int = 0, share: float | None = None, *, store: bool = False) -> int:
    """How many more lots of wooden bolts may be ordered now (fill: this many a year whatever the share)."""
    share = float(_n(cfg, "bolts_wood_share") if share is None else share)
    every, bolts, this_year = _wood_counts(memory, store)
    return max(int((share * every - bolts) / (1 - share)),
               max(fill, int(_n(cfg, "bolts_wood_free"))) - this_year, 0)


def practice_lots(memory, members: int, cfg, year) -> int:
    """How many more lots may be made for the range this year."""
    p = _d(_d(getattr(memory, "ext", None)).get("bolt_practice"))
    return max(0, members * int(_n(cfg, "bolts_practice_year")) - (p.get("lots", 0) if p.get("year") == year else 0))


def bolts_low(s: dict, memory, cfg: dict) -> bool:
    """(0.109.1) The crossbow squads are nearly out: under a quarter of the bolts they want, until half are there."""
    from planner_core import is_ranged
    mil = _d(s.get("military"))
    g = _d(mil.get("gear"))
    want = sum(int(q.get("members") or 0) for q in _l(mil.get("squads")) if isinstance(q, dict) and is_ranged(q)) * int(
        cfg.get("bolts_per_soldier", 50))
    have = g.get("bolts")
    if not cfg.get("bolts_low_on") or want <= 0 or isinstance(have, bool) or not isinstance(have, int):
        return False
    ext = getattr(memory, "ext", None)
    was = isinstance(ext, dict) and _d(ext.get("bolts")).get("low") is True
    from planner_bolt_supply import idle_bolts
    low = available(g) - idle_bolts(memory) < want * (0.5 if was else 0.25)
    if isinstance(ext, dict) and low != was:
        ext["bolts"] = {"low": low}
    return low


def bolt_orders(s: dict, memory, cfg: dict) -> tuple[int, dict]:
    """(item2) The open bolts orders: (lots left on those that move, {recipe:
    (days still, lots left, why)} of the AI's that have stood still
    `bolts_stall_days` or more). The player's orders always count as moving."""
    now = abs_tick(s)
    watch = _d(getattr(memory, "order_watch", None))
    # (0.109.1) nearly out: another material beside an order that stands two days already, not a week
    stall = int(cfg.get("bolts_low_stall_days" if bolts_low(s, memory, cfg) else "bolts_stall_days", 7))
    moving, stalled = 0, {}
    for o in _l(s.get("orders")):
        if not isinstance(o, dict) or o.get("recipe") not in BOLT_RECIPES:
            continue
        left = max(0, int(o.get("amount_left") or 0))
        if o.get("repeats"):
            left = max(left, int(o.get("amount_total") or 0))
        if left <= 0:
            continue
        w = watch.get(str(o.get("id")))
        days = stuck_days(w, now) if isinstance(w, dict) and isinstance(w.get("since"), int) else 0
        if o.get("by_ai") and days >= stall:
            j = _d(o.get("jobs"))
            why = j.get("why") or order_job_state(o) or "nothing the report shows"
            prev = stalled.get(o["recipe"])
            stalled[o["recipe"]] = (max(days, prev[0]) if prev else days, left + (prev[1] if prev else 0), why)
        else:
            moving += left
    return moving, stalled


def bolts_held(recipe: str, action: dict, s: dict, memory, cfg: dict) -> str:
    """(item2) Why select() would hold a bolts order of this recipe now ("" if
    it wouldn't): cancelled as stuck lately (stuck_retry_days, unless what it
    lacked has come), or the order loop's check (inputs, workshop, labour)."""
    if memory is None:
        return ""
    now = abs_tick(s)
    p = Proposal("arms", action, "", 4, True)
    sc = _d(_d(getattr(memory, "stuck_cancelled", None)).get(recipe))
    if isinstance(sc.get("tick"), int) and 0 <= now - sc["tick"] < stuck_hold_days(sc, cfg) * TICKS_PER_DAY:
        try:
            from order_check import hold_lifted
            lifted = hold_lifted(p, s, memory, cfg)
        except Exception:  # noqa: BLE001
            lifted = False
        if not lifted:
            return f"cancelled as stuck {(now - sc['tick']) // TICKS_PER_DAY} day(s) ago"
    try:
        from order_check import order_gate
        return order_gate(p, s, memory, cfg, now) or ""
    except Exception:  # noqa: BLE001  (never stops the rule)
        return ""


def reserve_split(s: dict, cfg: dict, proposals: list) -> None:
    """(106 gear) Every crossbow squad keeps a combat-only reserve, in peace
    too (planner_army splits it at war only): the bridge fills the reserve
    first, so the range practises on what lies above it. D's stock fell from
    500 to 133 bolts at the range in two years of peace."""
    per = int(cfg.get("bolts_reserve_per_soldier") or 0)
    for q in _l(_d(s.get("military")).get("squads")):
        a = _d(_d(q).get("ammo"))
        res, wanted = a.get("reserve"), int(a.get("wanted") or 0)
        if q.get("id") is None or isinstance(res, bool) or not isinstance(res, int):
            continue                                    # none to split, or a bridge that can't
        n = min(int(q.get("members") or 0) * per, wanted // 2)
        if _answered(cfg):                              # (0.110) all but the range's few
            n = max(n, wanted - int(q.get("members") or 0) * int(_n(cfg, "bolts_practice_per_soldier")))
            n = min(n, wanted - 1)
        # (0.109.1) split once, for the soldiers of that day: B kept 25 bolts for ten soldiers, A 100, C 125, and the
        # range shot the rest away. Raised as the squad grows (by two soldiers' worth at least), never lowered
        if res and not (a.get("raises") is True and cfg.get("bolts_reserve_grows_on") and n - res >= 2 * per):
            continue
        if n > 0 and not any(p.action.get("type") in ("split_bolts", "squad_bolts") for p in proposals):
            proposals.append(Proposal("bolts", {"type": "split_bolts", "squad_id": q["id"], "reserve": n},
                                      f"{q.get('name') or 'a crossbow squad'} keeps {n} of its {wanted} bolts for "
                                      "combat only, filled before the range's (practice uses up the rest)", 3))
            return


def bolts_order(s: dict, g: dict, cfg: dict, proposals: list, memory, members: int, want: int, shop: bool,
                 wood: int) -> None:
    """Bolts for the crossbow squad. (item2) A, the War-hold (25 Nov): orders of
    5 lots each placed one a cycle until the queued lots covered the whole
    gap (22:20-22:23, four orders in four minutes: `bshort` took the 500
    wanted less 5 lots queued, so a 5-lot order never closed it); each stood
    at "2 left", was cancelled as stuck and its recipe held 28-56 days while
    the range shot the stock away. Now one open order at a time, sized to the
    gap (`bolts_order_max` lots); while it stands still `bolts_stall_days` the
    next material that may go (metal at the forge, wood at the bowyer's, bone
    at the craftsdwarf's) is ordered beside it, and a recipe select would hold
    (stuck lately, no input, no workshop or worker) gives way to the next."""
    from planner_gear_state import on
    from planner_bolt_supply import candidates, sort_rule, supplied      # (0.114) metal is the fight's, wood and bone the range's
    mine = supplied(s, cfg)
    if on(cfg, "gear_bolts_on"):
        sort_rule(s, cfg, proposals, memory) if mine else reserve_split(s, cfg, proposals)
    moving, stalled = bolt_orders(s, memory, cfg)
    if mine:
        low = bolts_low(s, memory, cfg)
        _propose(s, g, cfg, proposals, memory, members, want, stalled, low,
                 *candidates(s, g, cfg, memory, members, shop, wood, low, moving))
        return
    if moving > 0:
        return                                          # one order at a time: it is being worked
    from planner_bolt_supply import idle_bolts
    gap = want - available(g) + idle_bolts(memory)
    if gap <= 0:
        return
    jobs = min(int(cfg.get("bolts_order_max", 10)), max(1, -(-gap // 25)))
    bars = _d(g.get("bars"))
    metal = next((m for m in GEAR_METALS if (bars.get(m) or 0) >= 1 + cfg["bolt_bars_keep"]), None)
    # (0.105.113 item11) the forge's bars go to the soldiers' arms first:
    # while a place waits for a weapon and the bowyer has wood, the bolts
    # (shot away at the range) are wooden. C: ~110 orders of iron bolts in
    # 12 hours, 19 melee places without a weapon and 3 squads unarmoured
    wood_first = shop and wood >= jobs + cfg.get("bolt_wood_keep", 10) and (
        int(g.get("weapon_gaps") or 0) > 0 or int(g.get("armed") or 0) < int(g.get("soldiers") or 0))
    bones = int(_d(s.get("needs")).get("bones") or 0)
    bone_keep = cfg.get("h4_bone_bolts_keep", 10)
    cands = []
    if metal and g.get("forges"):
        n = min(jobs, int(bars.get(metal) or 0) - cfg["bolt_bars_keep"])
        cands.append(("metal_bolts", n, {"material": f"INORGANIC:{metal}"}, f"in {metal.lower()}"))
    logs = wood - int(cfg.get("bolt_wood_keep", 10))       # (0.109.1) never the last logs: beds, buckets, barrels
    if shop and logs >= 1:
        cands.append(("wooden_bolts", min(jobs, logs), {}, "of wooden bolts"))
    if wood_first and len(cands) == 2:
        cands.reverse()
    # (106 gear) metal bolts for the combat reserve; what the range shoots away is wood, then bone
    practice = on(cfg, "gear_bolts_on") and available(g) >= members * int(
        cfg.get("bolts_reserve_per_soldier") or 0)
    if _has_shop(s["buildings"], "Craftsdwarfs") and bones >= 1 + bone_keep:
        # (r2h4) bone bolts at the craftsdwarf's: no forge bars, no bowyer's
        cands.append(("bone_bolts", min(jobs, bones - bone_keep), {}, "of bone bolts"))
    if practice:
        cands.sort(key=lambda c: c[0] == "metal_bolts")
    skipped, low = [], False
    if _answered(cfg):
        low = bolts_low(s, memory, cfg)
        if low:                                          # (0.110) nearly out: the last logs and bones but a few too
            by = {c[0]: c for c in cands}
            keep = int(_n(cfg, "bolts_low_wood_keep"))
            if shop and wood > keep:
                by["wooden_bolts"] = ("wooden_bolts", min(jobs, wood - keep), {}, "of wooden bolts")
            if _has_shop(s["buildings"], "Craftsdwarfs") and bones:
                by["bone_bolts"] = ("bone_bolts", min(jobs, bones), {}, "of bone bolts")
            cands = list(by.values())
        cands, skipped, practice = _thrifty(s, g, cfg, memory, members, cands, bars, jobs, low)
    _propose(s, g, cfg, proposals, memory, members, want, stalled, low, cands, skipped, practice)


def _propose(s: dict, g: dict, cfg: dict, proposals: list, memory, members: int, want: int, stalled: dict, low: bool,
             cands: list, skipped: list, practice: bool) -> None:
    """The first of the ways that may go now."""
    from planner_bolt_supply import idle_bolts
    idle = idle_bolts(memory)
    for recipe, n, extra, words in cands:
        if n < 1:
            continue
        if recipe in stalled:
            days, left, why = stalled[recipe]
            skipped.append(f"the {recipe.replace('_', ' ')} order ({left} left) has stood {days} days ({why})")
            continue
        action = {"type": "work_order", "recipe": recipe, "amount": n, **extra}
        held = bolts_held(recipe, action, s, memory, cfg)
        if held:
            skipped.append(f"{recipe.replace('_', ' ')}: {held}")
            continue
        if practice and _answered(cfg):
            action["practice"] = True
            from planner_gear_state import on
            if not on(cfg, "gear_bolt_supply_on"):
                action["whole_lots"] = True          # (record_practice has no cfg: a lot is a lot, as in 0.113)
        proposals.append(Proposal("arms", action,
                                  f"{available(g)} bolts for {members} crossbow soldiers ({want} wanted"
                                  + (f"; {idle} of them nobody can be given" if idle else "") + "): "
                                  f"make {n} lot(s) {words}"
                                  + (f" ({'; '.join(skipped)})" if skipped else ""), 3 if low else 4, True))
        return


def _thrifty(s: dict, g: dict, cfg: dict, memory, members: int, cands: list, bars: dict, jobs: int,
             low: bool) -> tuple:
    """(0.110) (the ways to make bolts in the order of the wood they spare, why one is left out, for the range?)."""
    from planner_bolt_supply import idle_bolts
    have, said = max(0, available(g) - idle_bolts(memory)), []     # Count the same bolts as bolts_low.
    year = _d(s.get("date")).get("year")
    fight = members * (int(cfg.get("bolts_per_soldier", 50)) - int(_n(cfg, "bolts_practice_per_soldier")))
    practice, lack = have >= fight, -(-(fight - have) // 25)     # (what goes past the fight's share is the range's)
    by = {c[0]: c for c in cands}
    if "metal_bolts" not in by and g.get("forges") and low:
        keep = int(_n(cfg, "bolts_low_bars_keep"))       # nearly out: bars the armour would else have
        metal = next((m for m in GEAR_METALS if (bars.get(m) or 0) > keep), None)
        if metal:
            by["metal_bolts"] = ("metal_bolts", min(jobs, int(bars[metal]) - keep), {"material": f"INORGANIC:{metal}"},
                                 f"in {metal.lower()}")
    if "wooden_bolts" in by:
        c, lots = by["wooden_bolts"], wood_lots(memory, cfg, -(-fight // 25) if low else 0)
        if lots < c[1]:
            said.append(f"wooden bolts: {'no' if not lots else 'only %d' % lots} lot(s) more, they are to stay under "
                        f"{float(_n(cfg, 'bolts_wood_share')):.0%} of the wood ordered")
        by["wooden_bolts"] = (c[0], min(c[1], lots), *c[2:])
    armed = int(g.get("weapon_gaps") or 0) <= 0 and int(g.get("armed") or 0) >= int(g.get("soldiers") or 0)
    order = ("bone_bolts", "metal_bolts", "wooden_bolts") if armed and not practice else \
        ("bone_bolts", "wooden_bolts", "metal_bolts")
    out = [by[k] for k in order if k in by]
    if practice:
        lots = practice_lots(memory, members, cfg, year)
        out = [(c[0], min(c[1], lots), *c[2:]) for c in out if c[0] != "metal_bolts"]
    else:
        out = [(c[0], min(c[1], lack), *c[2:]) for c in out]
    if not low and bars_first(s, cfg):
        out = [c for c in out if c[0] != "metal_bolts"]
    return out, said, practice


def bars_first(s: dict, cfg: dict) -> bool:
    """(0.112) No iron shot away while a soldier's place waits for its armour. What the range uses up is made good as
    the fight's share, in metal (B's copy, 25 Dec: nine lots of iron bolts in forty days, none of them for a fight).

    What a level costs: fort A made 1,357 lots in six years for some nine archers, B 264 for ten; their mean crossbow
    skill came to 16.6 and 4.5 (out of the squads' ranged_power). Both make about five points a bolt, and a level is
    500 points and 100 more each time: 200 bolts at skill 4, 400 at 15. At two lots a year nobody learns to shoot;
    eight, of bone and the wood allowed (bolts_wood_share), are two levels a year for a beginner."""
    from planner_dress import bare, on
    if not on(cfg) or not _d(cfg).get("gear_bolts_after_armour_on"):       # (armour switched off never comes)
        return False
    return sum(bare(s).values()) > 0


def record_practice(action: dict, reply: dict, memory, now) -> None:
    """The lots ordered for the range, by the year (features/f_arrivals record)."""
    ext = getattr(memory, "ext", None)
    if not isinstance(ext, dict) or not str(_d(action).get("recipe") or "").endswith("_bolts") or not action.get("practice") \
            or _d(reply).get("ok") is not True:
        return
    year = int(now) // 403200
    from planner_bolt_supply import lot_share
    p = _d(ext.get("bolt_practice"))
    n = lot_share(action.get("recipe"), int(action.get("amount") or 0), {"gear_bolt_supply_on": not action.get("whole_lots")})      # (0.114: a lot of bone is 5 bolts)
    ext["bolt_practice"] = {"year": year, "lots": (p.get("lots", 0) if p.get("year") == year else 0) + n}
