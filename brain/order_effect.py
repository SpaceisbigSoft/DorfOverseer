"""order_effect (fix148 O2): an AI work order that vanished and made nothing.

DF cancels an order's jobs for want of something the order check can't see
(steel's pig iron for want of flux; shearing with no animal whose wool has
grown) and the order then leaves the list: read as done, the rule placed it
again (steel b23ee8ff, shearing d48e2b23). Each AI order placed (its id from
the bridge's answer) is booked here with its attempt key (planner_attempts)
and its product's count then; when the order is gone from a fresh report and
the product did not rise (for shearing: the animals with wool grown did not
fall), the placement is booked "done, nothing changed" in the attempt ledger
(planner_attempts.record_no_effect). LEDGER_STREAK such in a row hold the
rule's next proposal of the same action (the ledger's backstop, game days
and real minutes, the longer).

Not judged: an order the AI cancelled itself (dropped when its cancel is
answered ok), a recipe whose product the report doesn't count (PRODUCT), an
order never read since it was placed with no product count then.

(0.109, the inbox of 5 Dec) Two more ways to do nothing:
  * furniture made and not one waiting building served (E: 3 weapon racks
    ordered 15 times an hour, "waiting for 3" each time), mugs made and none
    in the tavern (A: 0 of 10 goblets, 12 orders of 10 an hour): these orders
    (WAIT_RULES) are judged by what waits for them, SETTLE_DAYS after they left
    the list (the piece is carried and taken first). Their hold ends as soon
    as what waits changes (a piece taken, another building asking);
  * a product used up at once (blocks, cloth, leather) is no order that made
    nothing: where its own input went down (INPUT) it is not booked.
Off: upkeep_order_waits_on.

Kept in Memory.repeat_book["order_effect"] (at most KEEP orders): {order id:
{"k": attempt key, "r": recipe, "p": product count at placement, "at": tick}}.
"""

from __future__ import annotations

from digest import _d, _l

BOOK = "order_effect"
KEEP = 16
# recipe -> (where the report counts its product, +1: should rise / -1: should fall)
PRODUCT = {
    "pig_iron": (("military", "gear", "pig_iron"), 1),
    "steel": (("military", "gear", "bars", "STEEL"), 1),
    "smelt_ore": (("stocks", "metal_bars"), 1),
    "shear_creature": (("supplies", "shearable_ready"), -1),
    "wooden_bucket": (("supplies", "buckets"), 1),
    "wooden_splint": (("supplies", "splints"), 1),
    "wooden_crutch": (("supplies", "crutches"), 1),
    "stone_blocks": (("stocks", "blocks"), 1),
    "wooden_barrel": (("stocks", "barrels"), 1),
    "wooden_bin": (("stocks", "bins"), 1),
    "mechanisms": (("stocks", "mechanisms"), 1),
    "metal_chain": (("stocks", "chains"), 1),
    "cloth_rope": (("stocks", "chains"), 1),
    "yarn_rope": (("stocks", "chains"), 1),
    "silk_rope": (("stocks", "chains"), 1),
    # (0.109) by its fibre: the fort's whole cloth rose with any other weaving
    "weave_plant_cloth": (("supplies", "cloth_kinds", "plant"), 1),
    "weave_yarn_cloth": (("supplies", "cloth_kinds", "yarn"), 1),
    "weave_silk_cloth": (("supplies", "cloth_kinds", "silk"), 1),
    "make_cheese": (("stocks", "cheese"), 1),
    "spin_thread": (("stocks", "thread"), 1),
    "tan_hide": (("stocks", "leather"), 1),
    "cut_gems": (("stocks", "cut_gems"), 1),
}
# (0.109) recipe -> its input's count: gone down, the order was worked, whatever became of the product
INPUT = {
    "weave_plant_cloth": ("supplies", "thread_kinds", "plant"),
    "weave_yarn_cloth": ("supplies", "thread_kinds", "yarn"),
    "weave_silk_cloth": ("supplies", "thread_kinds", "silk"),
    "make_cheese": ("supplies", "milk"),
    "tan_hide": ("supplies", "hides"),
    "cut_gems": ("stocks", "rough_gems"),
    "stone_blocks": ("stocks", "boulders"),
}
WAIT_RULES = ("furniture", "planned_parts", "tavern")
SETTLE_DAYS = 2          # an order's pieces are carried and taken before it is judged
HELD_BOOK = "order_waits"      # {attempt key: {"r": rule, "c": recipe, "w": what waited}} of the orders booked "none"
WAIT_WHY = "the order was done and what waited for it still waits"
WHY = "the order left the list and no {what} came of it (its jobs cancelled?)"
WHY_OF = {"shear_creature": "the order left the list and no animal was shorn (its jobs cancelled?)"}


def product_count(state: dict, recipe) -> int | None:
    """The report's count of what this recipe makes (None: not counted)."""
    spec = PRODUCT.get(str(recipe or ""))
    if not spec:
        return None
    v = state
    for k in spec[0]:
        v = _d(v).get(k)
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _count(state, path) -> int | None:
    v = state
    for k in path or ():
        v = _d(v).get(k)
    return v if path and isinstance(v, int) and not isinstance(v, bool) else None


def _switched(cfg) -> bool:
    from planner_upkeep import cfg_of
    return bool(cfg_of(cfg, "upkeep_order_waits_on"))


def _things(recipe) -> tuple:
    """(the project report's kind, buildingplan's word) a furniture recipe serves, stone, wood or metal."""
    from planner_building_stores import FURNITURE_RECIPES, METAL_FURNITURE, PLANNED_RECIPES, WOODEN_FURNITURE
    same = {recipe} | {k for m in (METAL_FURNITURE, WOODEN_FURNITURE) for k, v in m.items() if v == recipe}
    kind = next((k for k, v in FURNITURE_RECIPES.items() if v in same), None)
    word = next((k for k, (r, _all) in PLANNED_RECIPES.items() if r in same), None)
    return kind, word


def waiting_for(state: dict, rule, recipe) -> dict | None:
    """What waits for this order's product: {project, building or tavern: how many}
    (None: not one of WAIT_RULES, or the report doesn't say)."""
    if rule not in WAIT_RULES:
        return None
    errors = _d(state.get("_errors"))
    if rule == "tavern":
        from planner_core import _location, _location_short
        tav = None if "locations" in errors else _location(state, "INN_TAVERN")
        got = _location_short(tav, ("goblets",)).get("goblets") if tav is not None else None
        return {"tavern": got[1] - got[0]} if got else ({} if tav is not None else None)
    if "projects" in errors or "planned" in errors:
        return None
    from planner_building_stores import planned_wants
    kind, word = _things(recipe)
    if kind is None and word != "bin":      # (0.119 f: a bin is asked for by a bolt thrower alone; three that never reach it are enough)
        return None                     # mechanisms, blocks, buckets, hatches: the gates and wells ask the same order
    out = {}
    for p in _l(_d(state.get("projects")).get("open")):
        n = _d(_d(_d(p).get("furnish")).get("waiting")).get(kind)
        if isinstance(n, int) and n > 0:
            out[f"p{p.get('id')}"] = n
    if word:
        for b in _l(_d(state.get("planned")).get("list")):
            n = planned_wants({"planned": {"list": [b]}}).get(word)
            if n:
                out[f"b{b.get('id')}"] = n
    return out


def _served(before: dict, after: dict) -> bool:
    """Something that waited then no longer does, or for less."""
    return any(int(after.get(k) or 0) < n for k, n in before.items())


def _book(memory) -> dict:
    from planner_backoff import repeat_book
    return repeat_book(memory, BOOK)


def note_placed(p, r, memory, state, now, cfg=None) -> None:
    """record()'s hook: an AI work order placed (its id from the answer), or
    an order the AI cancelled (not judged)."""
    a = _d(getattr(p, "action", None))
    r = _d(r)
    if memory is None or r.get("ok") is not True or a.get("dry_run") or not isinstance(now, int):
        return
    if a.get("type") == "cancel_work_order":
        if r.get("cancelled") is False:
            return                                      # (0.118) it had ended by itself: judged as any other
        _book(memory).pop(str(a.get("order_id")), None)
        return
    oid = r.get("order_id")
    recipe = a.get("recipe")
    if a.get("type") != "work_order" or not isinstance(oid, int) or isinstance(oid, bool):
        return
    from planner_attempts import attempt_key
    rule = getattr(p, "rule", None)
    waits = waiting_for(state, rule, recipe) if _switched(cfg) else None
    if waits:
        e = {"k": attempt_key(p), "r": str(recipe), "u": rule, "w": waits, "at": now}
    else:
        have = product_count(state, recipe)
        if have is None:
            return
        e = {"k": attempt_key(p), "r": str(recipe), "p": have, "at": now}
        used = _count(state, INPUT.get(str(recipe)))
        if used is not None:
            e["i"] = used
    book = _book(memory)
    book[str(oid)] = e
    for k in sorted(book, key=lambda k: int(_d(book[k]).get("at") or 0))[:-KEEP]:
        book.pop(k, None)


def note_orders(state: dict, memory, now, cfg=None) -> list:
    """A fresh report (its orders read): each booked order gone from the list
    whose product did not move the right way is booked "none" in the attempt
    ledger. Returns notes (none: the ledger says its own held line)."""
    if memory is None or not isinstance(now, int) or not isinstance(state.get("orders"), list):
        return []
    _let_go(state, memory, cfg)
    book = _book(memory)
    if not book:
        return []
    live = {str(o.get("id")): o for o in _l(state.get("orders")) if isinstance(o, dict) and o.get("id") is not None}
    for k, e in book.items():
        _look(state, e, live.get(k))
    from planner_attempts import record_effect, record_no_effect
    for oid in [k for k in list(book) if k not in live]:
        if isinstance(_d(book.get(oid)).get("w"), dict):
            _judge_waits(state, memory, now, cfg, book, oid)
            continue
        e = _d(book.pop(oid, None))
        at = e.get("at")
        if not isinstance(at, int) or at > now:
            continue                                    # an older save
        before, have = e.get("p"), product_count(state, e.get("r"))
        if not isinstance(before, int) or have is None:
            continue
        sign = PRODUCT.get(str(e.get("r")), ((), 1))[1]
        if (have - before) * sign > 0 or e.get("up"):
            record_effect(memory, str(e.get("k")))      # it made something: three in a row begins again
            continue
        if e.get("iu"):
            continue                                    # (0.113) its input was taken at some look, whatever came in since
        if e.get("dn"):
            continue                                    # (0.109.1) others took of it meanwhile: not known what it made
        used = _count(state, INPUT.get(str(e.get("r"))))
        if used is not None and isinstance(e.get("i"), int) and used < e["i"]:
            continue                                    # (0.109) worked, and its product used already
        what = str(e.get("r")).replace("_", " ")
        why = WHY_OF.get(str(e.get("r"))) or WHY.format(what=what)
        rec = record_no_effect(memory, str(e.get("k")), now, state, why=why)
        if isinstance(rec, dict) and used is not None:
            rec["in"] = used                            # (0.113) what there was to make it of
    return []


INPUT_LEAST = 5


def input_grown(rec, action, state, cfg=None) -> bool:
    """(0.113) An order held because it "made nothing" (rec: the ledger's) has twice as much to work with now. B, 257:
    eight cheeses, each made of the day's one milk and eaten, were read as none; held for 336 days while 18 milk gathered."""
    if _d(cfg).get("orders_input_frees_on", True) is False or not str(_d(rec).get("w")).startswith("the order left the list"):
        return False
    now_ = _count(state, INPUT.get(str(_d(action).get("recipe"))))
    then = _d(rec).get("in")
    then = then if isinstance(then, int) and not isinstance(then, bool) else 0
    return now_ is not None and now_ >= max(INPUT_LEAST, 2 * then)


def _look(state: dict, e, o=None) -> None:
    """(0.109.1) A booked order's product, read at every report: two mechanisms made and taken by the lever's link before
    the order was judged left the count as it was, and three such held all mechanism orders for 28 days. "up": it rose
    at some look; "dn": it fell (used by others, for what should rise)."""
    if not isinstance(e, dict) or not isinstance(e.get("p"), int):
        return
    used = _count(state, INPUT.get(str(e.get("r"))))
    if used is not None and isinstance(e.get("i"), int):
        # under what lay there when it was placed, or its own count went down; not any dip after more came in: that
        # let every order of the same stuff off for one piece another had taken
        left, total = _d(o).get("amount_left"), _d(o).get("amount_total")
        if used < e["i"] or isinstance(left, int) and isinstance(total, int) and left < total:
            e["iu"] = 1
    # (0.118) its own count went down: pieces were made, whoever took them before the next report (a lever's mechanisms;
    # likely steel forged at once: held up to 72 days as "no steel came of it")
    left, total = _d(o).get("amount_left"), _d(o).get("amount_total")
    if PRODUCT.get(str(e.get("r")), ((), -1))[1] > 0 and isinstance(left, int) and isinstance(total, int) and left < total:
        e["up"] = 1
    have = product_count(state, e.get("r"))
    if have is None:
        return
    step = (have - (e["c"] if isinstance(e.get("c"), int) else e["p"])) * PRODUCT[str(e.get("r"))][1]
    if step > 0:
        e["up"] = 1
    elif step < 0 and PRODUCT[str(e.get("r"))][1] > 0:
        e["dn"] = 1
    e["c"] = have


# (0.109.1) what the fort lives by, or cannot fight or bury its dead without: no hold of such an order outlasts
# orders_vital_days, whatever its count said; drink and meals under their target take none from the attempt ledger
VITAL = {"mechanisms", "wooden_bucket", "metal_bucket", "wooden_barrel", "stone_large_pot", "metal_chain", "cloth_rope", "yarn_rope",
         "silk_rope", "wooden_splint", "wooden_crutch", "stone_blocks", "wooden_bed", "wooden_shield"}
VITAL_ENDS = ("_coffin", "_slab", "_pick", "_battle_axe", "_spear", "_short_sword", "_mace", "_war_hammer", "_crossbow",
              "_bolts", "_shield", "_breastplate", "_helm", "_mail_shirt")
VITAL_DAYS = 7


def vital_days(p, cfg) -> float | None:
    """The longest hold, in game days, of a vital work order (None: not one, or switched off)."""
    a = _d(getattr(p, "action", None))
    if a.get("type") != "work_order" or _d(cfg).get("orders_vital_on", True) is False:
        return None
    from planner_core_base import BREW_RECIPES, MEAL_RECIPES
    r = str(a.get("recipe") or "")
    if r in VITAL or r.endswith(VITAL_ENDS) or r in BREW_RECIPES or r in MEAL_RECIPES:
        return float(_d(cfg).get("orders_vital_days") or VITAL_DAYS)
    return None


def _judge_waits(state, memory, now, cfg, book, oid) -> None:
    """An order of WAIT_RULES gone from the list: SETTLE_DAYS later, did anything get its piece?"""
    from planner_core_base import TICKS_PER_DAY
    e = book[oid]
    gone, at = e.get("g"), e.get("at")
    if not isinstance(at, int) or at > now or not _switched(cfg):
        book.pop(oid, None)                             # an older save, or switched off
        return
    if not isinstance(gone, int) or gone > now:
        e["g"] = now
        return
    if now - gone < SETTLE_DAYS * TICKS_PER_DAY:
        return
    after = waiting_for(state, e.get("u"), e.get("r"))
    if after is None:
        return                                          # not told this cycle
    book.pop(oid, None)
    from planner_attempts import record_effect, record_no_effect
    if _served(e["w"], after):
        record_effect(memory, str(e.get("k")))
        return
    from planner_backoff import repeat_book
    record_no_effect(memory, str(e.get("k")), now, state, why=WAIT_WHY)
    held = repeat_book(memory, HELD_BOOK)
    held.pop(str(e.get("k")), None)
    held[str(e.get("k"))] = {"r": e.get("u"), "c": e.get("r"), "w": after}
    for k in list(held)[:-KEEP]:
        del held[k]


def _let_go(state, memory, cfg) -> None:
    """What waited has changed since the order was booked "none" (a piece taken, a new
    building asking): the ledger's record of it goes, its hold and its streak with it."""
    from planner_backoff import repeat_book
    held = repeat_book(memory, HELD_BOOK)
    if not held:
        return
    from planner_attempts import ledger_book
    for k in list(held):
        e = _d(held[k])
        now_ = waiting_for(state, e.get("r"), e.get("c")) if _switched(cfg) else {}
        if now_ is not None and now_ != e.get("w"):
            del held[k]
            if _d(ledger_book(memory).get(k)).get("o") in ("none", "ok"):
                ledger_book(memory).pop(k, None)
