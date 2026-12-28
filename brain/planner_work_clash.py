"""(0.107.3) Where two rules ask for the same work (used by planner_select and order_check).

Six forts' first year, 23 Dec 2026:
  * one order for one need: "planned_parts" (buildingplan's list) and "furniture"
    (the levels' list) count the same beds, doors and tables, and both ordered
    them in the same cycle: 12 pairs of bed orders, 28 orders of one recipe in one
    tick. The second then sat 14 days and was cancelled as a copy.
  * goods to sell and trinkets hold no stone, wood or bars back from what the
    fort is waiting for: B, 2 Limestone 250: 9 boulders, 7 of them for crafts, so no
    mechanism, table or cabinet could be ordered ("14 claimed by open orders").
    (0.107.4) Not by looking away from their claim (both orders were then open on the same
    last boulders, and the needed one could stall): the queued craft order is taken off first,
    the needed one goes when the report shows it gone, and crafts asked for beside a needed
    order get what that leaves (sale_yields).
"""

from __future__ import annotations

from digest import _d, _l

__all__ = ["one_order", "one_handout", "yields", "SALE", "sale_yields"]

SALE = {"stone_crafts", "stone_mugs", "stone_ring", "stone_earring", "stone_amulet", "stone_bracelet",
        "wood_crafts", "metal_crafts", "metal_ring", "metal_earring", "metal_amulet", "metal_bracelet"}
FINE = SALE | {"stone_statue", "metal_statue"}      # asks that wait for these as before
COUNTS_ALL = {"planned_parts", "mechanism_stock"}   # their number holds the other rules' too
APART = {"mood", "mood_reserve", "mandate", "strategist"}


def yields(recipe, asked) -> bool:
    """An order of `recipe` gives its input up for one of `asked`."""
    return str(recipe) in SALE and str(asked) not in FINE


def _family(recipe):
    from planner_building_stores import PLANNED_RECIPES
    return next((same for first, same in PLANNED_RECIPES.values() if recipe == first or recipe in same), None)


def one_order(p, allowed: list, cfg: dict) -> tuple[str | None, int]:
    """p, a building's part another rule already orders this cycle: joined to that
    order. (why p is held or None, pieces added to the order that went)."""
    from planner_upkeep import cfg_of
    a = _d(p.action)
    if a.get("type") != "work_order" or p.rule in APART or not cfg_of(cfg, "upkeep_one_order"):
        return None, 0
    n, same = a.get("amount"), _family(a.get("recipe"))
    if not same or not isinstance(n, int):
        return None, 0
    for q in allowed:
        b = _d(q.action)
        m = b.get("amount")
        if b.get("type") != "work_order" or b.get("recipe") not in same or q.rule in APART or not isinstance(m, int):
            continue
        one_need = bool({p.rule, q.rule} & COUNTS_ALL)
        if b["recipe"] != a["recipe"]:                       # in wood beside stone: only what is still short
            if not one_need:
                continue
            if n > m:
                p.action = dict(a, amount=n - m)
                return None, 0
            return f"{p.rule}: {q.rule} orders the same {m} this cycle ({b['recipe']})", 0
        if a.get("material") and b.get("material") and a["material"] != b["material"]:
            continue
        total = max(n, m) if one_need else n + m
        new = dict(b, amount=total)
        # the fort's own stone for it, where the rule that names it wanted them all; (0.107.4) for
        # more pieces than that any stone will do (a handful of siltstone held the whole order up)
        if a.get("material") != b.get("material"):
            named = n if a.get("material") else m
            if total <= named:
                new["material"] = a.get("material") or b["material"]
            else:
                new.pop("material", None)
        q.action = new
        return f"{p.rule}: one order with {q.rule}'s this cycle ({total} {str(a['recipe']).replace('_', ' ')})", total - m
    return None, 0


def one_handout(p, allowed: list, cfg: dict) -> str | None:
    """(0.109.3) The free weapons are handed out once a cycle. gear_fix (fix_gear_gaps) ends in the same
    hand-out as assign_weapons, both on a cooldown of three days: in 46 of its 61 refusals of 24 Dec ("nothing
    to fix") assign_weapons had given the last free weapon in the same second. The second one waits, its cooldown
    unspent, for the next report; gear_fix still goes where it has more to mend (stale lists, shields ...).
    Off: gear_one_handout_on. Why p is held, or None."""
    from planner_gear_state import on
    t = _d(p.action).get("type")
    if t not in ("assign_weapons", "fix_gear_gaps") or not on(cfg, "gear_one_handout_on"):
        return None
    if t == "fix_gear_gaps" and getattr(p, "only_handout", False) is not True:
        return None
    other = "fix_gear_gaps" if t == "assign_weapons" else "assign_weapons"
    q = next((q for q in allowed if _d(q.action).get("type") == other), None)
    if q is None or _d(p.action).get("away"):
        return None
    return f"{p.rule}: {q.rule} hands out the free weapons this cycle; asked again at the next report if one is left"


def _ready(p, s: dict, memory, cfg: dict, now: int) -> bool:
    """A needed order that select() would let go but for the stone: no craft is taken off
    for one that waits for something else."""
    from order_check import _miss_for
    from planner_core import COOLDOWN_KEYS, NO_COOLDOWN, _refused_wait, cooldown_key
    a = p.action
    last = _d(getattr(memory, "last_fired", None)).get(cooldown_key(p))
    cool = cfg.get(COOLDOWN_KEYS.get(p.rule, f"{p.rule}_cooldown_ticks"), cfg["rule_cooldown_ticks"])
    if p.rule not in NO_COOLDOWN and isinstance(last, int) and 0 <= now - last < cool:
        return False
    return (_d(getattr(memory, "stuck_cancelled", None)).get(str(a.get("recipe"))) is None
            and _miss_for(memory, a.get("recipe"), a.get("material")) is None
            and _refused_wait(memory, p, now, s.get("bridge_version")) is None)


def _mandated(s: dict, cfg: dict) -> set:
    from planner_core import MANDATE_RECIPES
    from planner_years import mandate_recipe
    out = set()
    for m in _l(s.get("mandates")):
        if isinstance(m, dict):
            out |= {MANDATE_RECIPES.get(m.get("item")), mandate_recipe(m, s, cfg, [])[0]}
    return out


def sale_yields(proposals: list, s: dict, memory, cfg: dict, held: list) -> list:
    """Before select()'s limits: for each input a needed order is short of, one queued craft
    order that takes it is cancelled (a cycle), and the crafts proposed get what is left."""
    from order_check import _claimed, _gross, needs_of_row, order_feasible, order_needs
    from planner_core import Proposal, abs_tick
    from planner_upkeep import cfg_of
    if memory is None or not cfg_of(cfg, "upkeep_sale_yields") or not cfg.get("order_check", True):
        return proposals
    orders = [p for p in proposals if _d(p.action).get("type") == "work_order"]
    if not orders or not isinstance(s.get("orders"), list):
        return proposals
    now, wants, first, off = abs_tick(s), {}, {}, None
    kept_for = _mandated(s, cfg)
    rows = [o for o in s["orders"] if isinstance(o, dict) and o.get("by_ai") and str(o.get("recipe")) in SALE
            and o.get("recipe") not in kept_for and isinstance(o.get("id"), int) and int(o.get("amount_left") or 0) > 0]
    ids = {o["id"] for o in rows}
    without = dict(s, orders=[o for o in s["orders"] if not (isinstance(o, dict) and o.get("id") in ids)])
    for p in sorted(orders, key=lambda q: q.priority):
        a = p.action
        if p.rule == "idle" and cfg_of(cfg, "upkeep_idle_spares_sale"):
            continue                    # (0.118f) work made for idle hands is no need: the crafts are work too, and are sold
        need = order_needs(a.get("recipe"), a, cfg)["input"]
        if str(a.get("recipe")) in FINE or not need or not isinstance(a.get("amount"), int) \
                or not _ready(p, s, memory, cfg, now) or not order_feasible(a.get("recipe"), without, a, cfg)["ok"]:
            continue
        wants[need[0]] = wants.get(need[0], 0) + a["amount"] * need[1]
        first.setdefault(need[0], p)
    if not wants:
        return proposals
    for key, n in wants.items():
        have = _gross(key, s)
        if have is None:
            continue
        # what it can have at most, and what it has beside the crafts on order
        short = min(n, have - _claimed(key, without, cfg)) - (have - _claimed(key, s, cfg))
        takes = [(int(o["amount_left"]) * needs_of_row(o, cfg)["input"][1], o) for o in rows
                 if (needs_of_row(o, cfg)["input"] or ("",))[0] == key]
        if short > 0 and takes and off is None:
            takes.sort(key=lambda t: (t[0] < short, t[0] if t[0] >= short else -t[0], t[1]["id"]))
            o, p = takes[0][1], first[key]
            off = Proposal("sale_yields", {"type": "cancel_work_order", "order_id": o["id"], "sale": o.get("recipe")},
                           f"{p.rule} needs {p.action['amount']} {str(p.action['recipe']).replace('_', ' ')} and the "
                           f"{o['amount_left']} {str(o['recipe']).replace('_', ' ')} still on order take what it is made of: "
                           "that order is taken off (the crafts again from what is left)", min(p.priority, 2))
    out = []
    for p in proposals:
        a = _d(p.action)
        need = order_needs(a.get("recipe"), a, cfg)["input"] if a.get("type") == "work_order" else None
        if (need and need[0] in wants and str(a.get("recipe")) in SALE and p.rule not in APART
                and isinstance(a.get("amount"), int) and _gross(need[0], s) is not None):
            room = (_gross(need[0], s) - _claimed(need[0], s, cfg) - wants[need[0]]) // need[1]
            if room < 1:
                held.append(f"{p.rule}: no {a['recipe']} this cycle: {first[need[0]].rule} needs what they are made of")
                continue
            if a["amount"] > room:
                p.action = dict(a, amount=room, of=a["amount"])      # (of: planner_trade_terms knows its order by it)
            wants[need[0]] += p.action["amount"] * need[1]
        out.append(p)
    return out + ([off] if off else [])
