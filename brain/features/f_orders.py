"""Orders kept moving (0.109): a needed job that nobody takes at its bench goes before other work.

The six forts of 23 Dec and the bench's were_inside (0.108.1: 6 of 14 orders unmoved for 14 days or
more): most stuck orders had what they needed. Their one job stood at the workshop, every dwarf held
the labour, and the dwarves were busy with hauling, gathering (160 plant jobs at once in each fort's
spring) and digging; at 28 days the order was cancelled and its recipe held for weeks. On the same
bench three of the four orders gear_now had hurried were made (two within about 5 days, one within
13); the fourth, a shield, still stood after 13. A help, not a cure.

- An AI order whose job has waited `orders_first_days` with nobody at it: that job done first (DF's
  "do now", the bridge's gear_now under a name of its own). The fort's drink and meals while short and
  coffins and slabs for the waiting dead first of all, then beds, buckets and what the hospital and the
  wells use, then the rest. Crafts, jewellery, statues and gems never.
- At most `orders_first_max` such jobs at a time, one a bench, or everything would be first. An order
  hurried `orders_first_tries` times that still made nothing lacks something else: left to the
  stuck rules. Nothing under the alarm or with an enemy in reach (gear_now's hour).
- (0.109.3) While soldiers stand without a weapon, its job waits a day, not five, in a place of its own
  (planner_gear_now.bare_kinds): one such order a bench. (0.109.4) Charcoal and coke with the fuel all but gone
  likewise (planner_fuel_now).
- Every rule's "do now" goes through one ledger in the bridge (lua/ai-feat-donow.lua): a ceiling from
  the dwarves who can work, water, cells, gates and weapons before the rest, and an end to each.
  `orders_donow_on` False: every flag a rule asks for is set and stays, as before.
"""

from __future__ import annotations

import planner_armoury as armoury
import planner_bench_crew as bench_crew
import planner_bench_spread as bench_spread
import planner_fuel_share as fuel_share
import planner_order_hands as order_hands
import planner_order_life as order_life
import planner_stock_word as stock_word
import planner_stone_way as stone_way
from digest import _d, _l
from order_check import LAVISH_NEEDS
from planner_core import Proposal, _traits, abs_tick, reachable_threats, stuck_days, supply_order_kept
from planner_core_base import TICKS_PER_DAY
from planner_fuel_now import CONFIG as FUEL_CONFIG
from planner_newfields import nothing_for
from planner_stone_word import CONFIG as STONE_CONFIG
from util import int_or_none as _int

RULE = "orders_first"
CONFIG = {
    "orders_on": True,
    "orders_first_days": 5,         # a job waiting this long at its bench with nobody at it goes first
    "orders_first_max": 2,          # so many at a time in the whole fort
    "orders_first_tries": 3,        # hurried so often and nothing made: not a matter of hands
    "orders_first_again_days": 3,   # the same order again after this (DF dropped the job and made a new one)
    "orders_first_cooldown_ticks": 1200,
    "orders_vital_on": True,        # an order the fort lives by is never held longer than ...
    "orders_vital_days": 7,         # ... this by a refusal or by "done, nothing changed" (order_effect)
    "orders_donow_on": True,        # the bridge's one ledger of "do now" jobs, with its ceiling
    "orders_first_place_on": True,  # a "do now" job of a workshop also stands first in its shop's list (lua/ai-shop-first.lua)
    "orders_first_rivals_on": False,   # ...and, untaken for half a day, other shops' jobs for the same hands are suspended as
                                    # long: only the bench (shop_front) can say whether that is needed
}
PLACE = {"place": "orders_first_place_on", "rivals": "orders_first_rivals_on"}      # the report's word -> the setting
HALL_DAYS = 2                       # (0.119) a table, chair, bed or door that a dug dining or bedroom level waits for: one such order at a time
MARK_DAYS = 14                      # a hurried job counts against the most for so long
LUXURY = ("crafts", "ring", "bracelet", "earring", "amulet", "statue", "figurine", "scepter", "crown", "toy")
NEVER = {"shear_creature", "milk_creature",      # (0.119) they wait for an animal that is ready, not for hands: 21 of 117 "never"
         "encrust_goods", "encrust_furniture", "cut_gems", "ballista_parts", "catapult_parts", "ballista_arrows", "ballista_arrowheads"}
SOON = {"wooden_bed", "wooden_bucket", "wooden_splint", "wooden_crutch", "cloth_rope", "yarn_rope", "silk_rope",
        "metal_chain", "mechanisms", "stone_blocks", "traction_bench"}


CONFIG.update(FUEL_CONFIG)          # (0.109.4) planner_fuel_now
CONFIG.update(STONE_CONFIG)         # (0.109.5) planner_stone_word
CONFIG.update(stock_word.CONFIG)    # (0.110) what DF refuses is no stock, by heap
CONFIG.update(stone_way.CONFIG)     # (0.111) a passage to cut-off stone
CONFIG.update(order_hands.CONFIG)   # (0.110) no more luxury than there are hands
CONFIG.update(bench_crew.CONFIG)    # (0.110) fixed smiths, masons, cooks, weavers; squads take turns at the benches
CONFIG.update(armoury.CONFIG)       # (0.110) from ore to worn piece
CONFIG.update(bench_spread.CONFIG)  # (0.113) one kind's work over all its benches
CONFIG.update(fuel_share.CONFIG)    # (0.117) no more forge and smelter orders than fuel
CONFIG.update(order_life.CONFIG)    # (0.110) each order from placed to ended
CONFIG["orders_input_frees_on"] = True     # (0.113) order_effect.input_grown


def _book(memory) -> dict:
    return memory.ext.setdefault("orders", {}).setdefault("first", {})


def rank(s: dict, recipe: str, cfg: dict) -> int | None:
    """0 before 1 before 2; None: never hurried."""
    if not recipe or recipe in NEVER or recipe.endswith(LUXURY):
        return None
    if recipe.startswith("brew_") or recipe.endswith("_meal"):
        if recipe == "prepare_lavish_meal" and (_int(_d(s.get("farms_kitchen")).get("cheap_kept")) or 0) < LAVISH_NEEDS:
            return None                             # its ingredients aren't there: the cook drops it again
        return 0 if supply_order_kept(s, recipe, cfg) else 2
    dead = _d(s.get("dead"))
    if recipe.endswith(("_coffin", "_slab")):
        return 0 if (_int(dead.get("unburied")) or 0) + (_int(dead.get("ghosts")) or 0) > 0 else 2
    return 1 if recipe in SOON else 2


def first_rule(s, ctx, proposals, notes) -> None:
    m, cfg = ctx.memory, ctx.cfg
    if m is None or "orders" in _d(s.get("_errors")) or s.get("civ_alert") is True \
            or reachable_threats(s, ctx.traits or _traits(s), cfg):
        return
    now, c = abs_tick(s), {k: cfg.get(k, v) for k, v in CONFIG.items()}
    from planner_bolts import BOLT_RECIPES, bolts_low      # (0.109.1) the crossbows nearly empty: not five days, not last
    low = bolts_low(s, m, cfg)
    from planner_gear_now import bare_kinds                # (0.109.3) soldiers without a weapon: likewise
    from planner_fuel_now import fuel_kinds                # (0.109.4) the fuel all but gone: likewise
    fuels = fuel_kinds(s, m, cfg)
    from planner_guard_first import part_kinds, _opt        # (0.114) a gate's, a trap's or an engine's part: likewise
    guards = part_kinds(s, cfg)
    from planner_build_time import hall_recipes
    halls, halls_on = hall_recipes(s), 0
    arms, arms_at = bare_kinds(s, cfg) | fuels | guards, set()
    rows = [o for o in _l(s.get("orders")) if isinstance(o, dict) and o.get("by_ai") and _int(o.get("id")) is not None]
    book = _book(m)
    for k in set(book) - {str(o["id"]) for o in rows}:
        del book[k]
    benches, marked, bolts, due = set(), 0, 0, []
    for o in rows:
        j, b = _d(o.get("jobs")), _d(book.get(str(o["id"])))
        since = now - b["at"] if _int(b.get("at")) is not None and b["at"] <= now else None
        if _int(j.get("first")):                    # hurried already (by gear_now too)
            if since is None or since < MARK_DAYS * TICKS_PER_DAY:
                if o.get("recipe") in BOLT_RECIPES:
                    bolts += 1
                elif o.get("recipe") in arms:
                    arms_at.add(j.get("at_id"))
                    continue
                else:
                    marked += 1
                    halls_on += o.get("recipe") in halls
                benches.add(j.get("at_id"))
            continue
        w = _d(m.order_watch.get(str(o["id"])))
        free = (_int(j.get("n")) or 0) - (_int(j.get("suspended")) or 0)
        if (o.get("repeats") or free <= 0 or _int(j.get("working")) or j.get("holders") == 0
                or _int(w.get("since")) is None):
            continue
        days = stuck_days(w, now)
        r = rank(s, str(o.get("recipe") or ""), cfg)
        if r is not None and nothing_for(s, str(o.get("recipe") or ""), o["id"]):
            r = None                                # (0.116) nothing in store to make it of: no hurry helps
        wait = c["orders_first_days"]
        if low and o.get("recipe") in BOLT_RECIPES:
            r, wait = 1, cfg.get("bolts_low_first_days", 1)
        elif o.get("recipe") in arms:
            r, wait = 1, _opt(cfg, "finished_guard_order_days") if o["recipe"] in guards else cfg.get("orders_fuel_days" if o["recipe"] in fuels else "gear_bare_first_days", 1)
        elif r is not None and o.get("recipe") in halls:
            r, wait = min(r, 1), min(wait, HALL_DAYS)
        if r is None or days < wait:
            continue
        if b.get("left") == o.get("amount_left") and since is not None and (
                (_int(b.get("n")) or 0) >= c["orders_first_tries"]
                or since < c["orders_first_again_days"] * TICKS_PER_DAY):
            continue
        due.append((r, -days, o["id"], o))
    due.sort(key=lambda t: t[:3])
    take, food = [], []
    for r, d, i, o in due:
        at = _d(o.get("jobs")).get("at_id")
        # (0.109.1) one bolt order at a time, and its place is still free for drink, meals and the dead's coffins
        bolt = o.get("recipe") in BOLT_RECIPES
        if o.get("recipe") in arms:                 # (0.109.3) beside the two others, and beside another job of its forge
            if at not in arms_at:
                arms_at.add(at)
                take.append((o, -d))
            continue
        if marked + (bolts if r else 0) >= c["orders_first_max"] or bolt and bolts:
            continue
        # an axe is asked for again and again: it keeps its forge from the rest (r 2), never from the well's chain,
        # the waiting dead's coffin or the last bolts
        if at is not None and (at in benches or r == 2 and at in arms_at):
            continue
        if o.get("recipe") in halls:
            if halls_on and -d < c["orders_first_days"]:
                continue
            halls_on += 1
        benches.add(at)
        if bolt:
            bolts += 1
        else:
            marked += 1
        take.append((o, -d))
        if r == 0 and str(o.get("recipe")).startswith(("brew_", "prepare_")):
            food.append(o["id"])
    if take:
        proposals.append(Proposal(RULE, {"type": "orders_first", "orders": [o["id"] for o, _ in take],
                                         "left": [o.get("amount_left") for o, _ in take], **({"food": food} if food else {})},
                                  "; ".join(f"the {str(o['recipe']).replace('_', ' ')} job has waited {d} days at its bench "
                                            "with nobody at it" + (" and the fuel is all but gone" if o["recipe"] in fuels else
                                               " while what guards the fort waits for it" if o["recipe"] in guards else
                                               " while soldiers have no weapon" if o["recipe"] in arms else "")
                                            for o, d in take)
                                  + ": it goes before other work", 3))


def ledger_rule(s, ctx, proposals, notes) -> None:
    """The bridge's ledger of "do now" jobs follows the switch."""
    have, want = _d(s.get("do_now")).get("mode"), ctx.cfg.get("orders_donow_on") is not False
    d = _d(s.get("do_now"))
    also = {k: bool(ctx.cfg.get(key, CONFIG[key])) for k, key in PLACE.items() if isinstance(d.get(k), bool)}
    if isinstance(have, bool) and (have != want or any(d[k] != v for k, v in also.items())):
        proposals.append(Proposal("donow_mode", {"type": "donow_mode", "on": want, **also},
                                  "the bridge's count of jobs done before others follows the settings orders_donow_on, "
                                  + " and ".join(PLACE.values()), 5))


def record(action: dict, reply: dict, memory, now: int) -> None:
    stock_word.record(action, reply, memory, now)
    stone_way.record(action, reply, memory, now)
    order_life.record(action, reply, memory, now)
    bench_crew.record(action, reply, memory, now)
    bench_spread.record(action, reply, memory, now)
    order_life.note_gate(action, reply, memory, now)
    if action.get("type") != "orders_first" or action.get("dry_run") or _d(reply).get("ok") is not True:
        return
    book = _book(memory)
    for i, left in zip(_l(action.get("orders")), _l(action.get("left"))):
        b = _d(book.get(str(i)))
        book[str(i)] = {"at": now, "left": left, "n": (_int(b.get("n")) or 0) + 1 if b.get("left") == left else 1}


FEATURE = {
    "name": "orders",
    "config": CONFIG,
    "rules": [("works", first_rule), ("late", ledger_rule), ("late", stock_word.drop_rule), ("works", stone_way.way_rule), ("late", order_life.end_rule),
              ("late", order_life.gate_rule), ("works", bench_crew.crew_rule), ("works", bench_spread.spread_rule), ("late", bench_crew.turn_rule),
              ("late", armoury.melt_rule), ("late", armoury.flask_rule), ("late", armoury.say),
              ("filter", order_life.cause_filter)],
    "classes": {RULE: "survival", "donow_mode": "survival", "stock_word": "survival", "stock_look": "expansion", "stone_way": "expansion",
                "order_over": "survival", "meal_gate": "survival", "bench_crew": "survival", "bench_spread": "survival", "bench_turn": "survival", "bench_free": "survival",
                "melt_spare": "survival", "melt_now": "survival", "flask_metal": "survival"},
    "sections": {"do_now": {}, "stock_word": {}, "bench_crew": {}},
    "words": {"orders_first": "a needed job that stood at its bench goes first",
              "donow_mode": "how jobs done before others are counted",
              "melt_spare": "arms nobody takes, marked to melt",
              "bench_crew": "who works at the benches and does nothing else",
              "bench_free": "a squad at work for a month has no room to drill in",
              "stone_way": "dig a passage to stone nobody can walk to",
              "stock_look": "look why a heap is turned down"},
    "themes": {k: "the work orders kept moving" for k in (RULE, "donow_mode", "stock_word", "stock_look", "stone_way", "order_over", "meal_gate", "bench_crew", "bench_spread", "bench_turn", "bench_free")}
    | {k: "the soldiers' arms" for k in ("melt_spare", "melt_now", "flask_metal")},
    "limit_exempt": [RULE, "stock_word", "stock_look", "order_over", "bench_crew", "bench_spread", "bench_turn", "bench_free", "melt_spare"],             # once a day, and it adds no work: no place taken from the fort's
    "record": record,
}
