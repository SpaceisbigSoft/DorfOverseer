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
    "weave_plant_cloth": (("stocks", "cloth"), 1),
    "weave_yarn_cloth": (("stocks", "cloth"), 1),
    "weave_silk_cloth": (("stocks", "cloth"), 1),
    "spin_thread": (("stocks", "thread"), 1),
    "tan_hide": (("stocks", "leather"), 1),
    "cut_gems": (("stocks", "cut_gems"), 1),
}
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


def _book(memory) -> dict:
    from planner_backoff import repeat_book
    return repeat_book(memory, BOOK)


def note_placed(p, r, memory, state, now) -> None:
    """record()'s hook: an AI work order placed (its id from the answer), or
    an order the AI cancelled (not judged)."""
    a = _d(getattr(p, "action", None))
    r = _d(r)
    if memory is None or r.get("ok") is not True or a.get("dry_run") or not isinstance(now, int):
        return
    if a.get("type") == "cancel_work_order":
        _book(memory).pop(str(a.get("order_id")), None)
        return
    oid = r.get("order_id")
    recipe = a.get("recipe")
    if a.get("type") != "work_order" or not isinstance(oid, int) or isinstance(oid, bool) or recipe not in PRODUCT:
        return
    have = product_count(state, recipe)
    if have is None:
        return
    from planner_attempts import attempt_key
    book = _book(memory)
    book[str(oid)] = {"k": attempt_key(p), "r": str(recipe), "p": have, "at": now}
    for k in sorted(book, key=lambda k: int(_d(book[k]).get("at") or 0))[:-KEEP]:
        book.pop(k, None)


def note_orders(state: dict, memory, now) -> list:
    """A fresh report (its orders read): each booked order gone from the list
    whose product did not move the right way is booked "none" in the attempt
    ledger. Returns notes (none: the ledger says its own held line)."""
    if memory is None or not isinstance(now, int) or not isinstance(state.get("orders"), list):
        return []
    book = _book(memory)
    if not book:
        return []
    live = {str(o.get("id")) for o in _l(state.get("orders")) if isinstance(o, dict) and o.get("id") is not None}
    from planner_attempts import record_no_effect
    for oid in [k for k in list(book) if k not in live]:
        e = _d(book.pop(oid, None))
        at = e.get("at")
        if not isinstance(at, int) or at > now:
            continue                                    # an older save
        before, have = e.get("p"), product_count(state, e.get("r"))
        if not isinstance(before, int) or have is None:
            continue
        sign = PRODUCT.get(str(e.get("r")), ((), 1))[1]
        if (have - before) * sign > 0:
            continue                                    # it made something
        what = str(e.get("r")).replace("_", " ")
        why = WHY_OF.get(str(e.get("r"))) or WHY.format(what=what)
        record_no_effect(memory, str(e.get("k")), now, state, why=why)
    return []
