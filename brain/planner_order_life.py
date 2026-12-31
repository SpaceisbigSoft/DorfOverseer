"""Orders that end (0.110, 3.1): each of the AI's orders from placed to ended, in one book.

Gem setting: 66 orders in four forts "never moved" and were cancelled as stuck. They had worked. DF never counts a
decoration order down (bug 10092 of its tracker, open since 0.43): the order stays at 3 of 3 left and goes on until no
gem of its kind is left. Fort F, 251: nine sardonyxes cut, an order to set 2; 86 days later 30 gems of other kinds cut
and 21 cut gems counted: all nine sardonyxes were gone, no caravan had come. DF said so itself: "cancels
Encrust finished goods with sardonyx: Needs gem sardonyxes". So such an order is judged by its gems, and taken off when
as many as were asked for are gone.

For the rest one record per order: what, how many, made so far, days without a hand on it. It ends "made" (off the list by
itself) or "cancelled" with a cause: material, worker (nobody has the labour), bench gate (the workshop's own list or
skill), shop, suspended, hands (somebody could have, nobody came). The cause stands in the cancel's reason. A recipe
none of whose last NEVER_ORDERS orders made a single piece is said and held NEVER_DAYS, then tried with one piece.

Kept in memory.ext["order_life"] (the open ones) and ["order_tally"] (by recipe, and how the last RECENT ended); the summary goes into the report as `order_life`:
  {open, waiting, ended, made, stuck, stuck_pct, never: [...], causes: {...}, gems_set}   (of the last RECENT orders)
`orders_end_on` False: none of it.

(0.113, `orders_rest_on`) Ordered and cancelled: an order taken off with less than half of it made gives its recipe (and
material) a rest, whoever asks next: 7 days, twice as long each time in a row, 56 at most. B, 257: plant cloth 9 times in 89
days by two rules in turn, milking 9 of 22, a fruit brew 3 of 3; each cancel was right and none was remembered. One order
that ends by itself, or twice the goods in store, ends the rest. Ores, coal and gems have theirs heap by heap
(planner_stock_word); what the fort lives by has none, or a week at most.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY, abs_tick
from util import int_or_none as _int

BOOK, TALLY = "order_life", "order_tally"
CONFIG = {
    "orders_end_on": True,
    "orders_never": 3,              # so many ended orders of a recipe, not one piece from any of them
    "orders_never_days": 112,       # held so long after the last of them, then one piece is tried
    "orders_need_days": 7,          # what the fort needs now (needed_now) waits at most so long after a stuck or fruitless order
    "orders_gate_days": 5,          # a meal stood so long at a kitchen whose skill gate keeps every free cook out
    "orders_gate_rest_days": 56,    # and the gate stays down so long
    "orders_gate_double_on": True,  # (0.114) twice as long each time it had to come down again, a year at most
    "orders_pieces_keep_on": True,  # (0.118h) pieces the placed buildings wait for, their job only short of hands: not taken off
    "orders_pieces_keep_days": 56,  # for so long: then the sweep ends it (planner_stuck, DEFAULT_DAYS order)
    "orders_rest_on": True,         # (0.113) taken off with little made: a rest before it is ordered again
    "orders_rest_days": 7,
    "orders_rest_most": 56,
    "orders_rest_again": 112,       # a cancel so long after the last begins anew
}
DECOR = {"encrust_goods": "cut", "encrust_furniture": "cut"}    # recipe -> the stock_word list its material is counted in
DECOR_BLIND_DAYS = 28               # a bridge that doesn't count gems by kind: such an order is taken off after this
RECENT = 200
GATE_REST_MAX = 56
KEEP_RECIPES = 60
VITAL = ("brew_", "prepare_", "make_charcoal", "wooden_barrel", "wooden_bucket", "metal_pick")     # never held
# rules that order only what is short: the wounded's goods and soap, the wells' parts, the last picks
NEED_RULES = ("hospital", "hospital_beds", "hospital_stock", "traction_parts", "soap", "soap_rush", "well_parts", "cistern_parts", "well_lid", "picks")
CLOTHES = tuple(f"{k}_{w}" for k in ("cloth", "silk", "yarn", "leather") for w in ("shoes", "trousers", "shirt"))
CLOTH_WAYS = ("process_plants", "weave_plant_cloth", "weave_silk_cloth", "weave_yarn_cloth", "spin_thread", "shear_creature",
              "collect_webs", "tan_hide")
VESSELS = ("wooden_barrel", "stone_large_pot", "wooden_bucket")
CAUSES = {"material": "for want of material", "worker": "for want of a worker", "gate": "at a bench gate", "shop": "for want of a bench",
          "suspended": "suspended", "hands": "for want of hands"}


CODE = {"done": "d", "over": "d", "taken off": "t", "material": "m", "worker": "w", "gate": "g", "shop": "b", "suspended": "s", "hands": "h"}


def on(cfg) -> bool:
    return _d(cfg).get("orders_end_on", True) is not False


def _book(memory) -> dict:
    b = memory.ext.setdefault(BOOK, {})
    if not isinstance(b.get("open"), dict):
        b["open"] = {}
    return b


def _tally(memory) -> dict:
    """{"by": {recipe: [ended, pieces made, cancelled with nothing made in a row, tick, last cause]}, "recent": "ddmh..."}"""
    t = memory.ext.setdefault(TALLY, {})
    if not isinstance(t.get("by"), dict):
        t["by"] = {}
    if not isinstance(t.get("recent"), str):
        t["recent"] = ""
    return t


def _row(memory, recipe) -> list:
    r = _d(_d(_d(getattr(memory, "ext", None)).get(TALLY)).get("by")).get(str(recipe))
    return r if isinstance(r, list) and len(r) == 5 else [0, 0, 0, None, None]


def cause_of(o: dict, s: dict, cfg: dict, memory=None) -> tuple:
    """(one of CAUSES, words): why this order made nothing lately."""
    from order_check import order_feasible
    from planner_stock_word import heap_of, left_of, refused, words
    recipe, mat, j = o.get("recipe"), o.get("material"), _d(o.get("jobs"))
    n = _int(j.get("n")) or 0
    heap = heap_of(recipe, mat)
    if left_of(heap, s) == 0:
        return "material", f"the {words(heap)} there is was turned down by the dwarves"
    if heap:
        r = next((r for r in _l(_d(s.get("mood_help")).get("cancels")) if isinstance(r, dict) and refused(heap, r)), None)
        if r:
            return "material", f"the job was dropped: {str(r.get('why'))[:60]}"
    if n and (_int(j.get("suspended")) or 0) >= n:
        return "suspended", "its job is suspended at the bench"
    if n and j.get("holders") == 0:
        return "worker", f"nobody outside the squads has the labour {j.get('labor')}"
    if n and (j.get("permitted") or j.get("min_skill") or j.get("max_skill")):
        who = (f"only {j['permitted']} named dwarf(s)" if j.get("permitted")
               else f"only skill {j.get('min_skill') or 0} to {j.get('max_skill') or 'any'}")
        return "gate", f"{who} may work at its bench"
    chk = order_feasible(recipe, s, {"material": mat}, cfg, exclude_id=o.get("id"))
    if not chk["ok"]:
        return {"inputs": "material", "fuel": "material", "workshop": "shop", "labour": "worker"}.get(chk.get("missing"), "material"), \
            str(chk.get("what"))
    from planner_fuel_share import burns, claimed, scarce      # (0.117) it was said to want hands, with 1 fuel and 11 such jobs on order
    fuel = _int(_d(s.get("supplies")).get("fuel"))
    if scarce(s, memory, cfg) and burns(recipe, s, cfg, mat) and fuel <= claimed(s, cfg, exclude_id=o.get("id")):
        return "material", f"{fuel} charcoal or coke, and the other orders' jobs burn it"
    if n:
        return "hands", (f"its job waited at the bench, {j['holders']} dwarves have the labour and none came" if j.get("holders")
                         else "its job waited at the bench and nobody came")
    return "material", "no job came of it: the game found no material or no bench with room"


def pieces_wait(k, what: str, days: int, s: dict, cfg: dict, memory=None) -> bool:
    """(0.118h) An order that is not cancelled as stuck: placed buildings wait for its pieces, its job lies ready at the bench
    and only hands are short. Hermit hold, 27 Dec, 251: one mason's bench, 12 to 28 jobs; doors and cabinets were cancelled
    on days 446 and 450 (the door's job had been put first the day before) and not ordered again for 29 days, a level of
    seven rooms stood 142 days without them. A cancel brings no hands, and another order takes the same place in the queue."""
    if _d(cfg).get("orders_pieces_keep_on", CONFIG["orders_pieces_keep_on"]) is False or not on(cfg):
        return False
    if days >= int(_d(cfg).get("orders_pieces_keep_days", CONFIG["orders_pieces_keep_days"])):
        return False
    from planner_building_stores import PLANNED_RECIPES, planned_wants
    if not any(n and (what.endswith("_" + {"box": "chest"}.get(t, t).replace(" ", "_")) or what in PLANNED_RECIPES.get(t, ("", ()))[1])
               for t, n in planned_wants(s).items()):
        return False
    o = next((o for o in _l(s.get("orders")) if isinstance(o, dict) and str(o.get("id")) == str(k)), None)
    return o is not None and cause_of(o, s, cfg, memory)[0] == "hands"


def _rows(s: dict) -> dict:
    return {str(o["id"]): o for o in _l(s.get("orders")) if isinstance(o, dict) and o.get("by_ai") and not o.get("repeats")
            and o.get("recipe") and _int(o.get("id")) is not None}


def _replacement_pairs(rows: dict):
    pairs = set()
    for row in rows.values():
        if type(row) is not dict:
            return False
        recipe, material = row["recipe"], row.get("material")
        if type(recipe) is not str or material is not None and type(material) is not str:
            return False
        pairs.add((recipe, str(material or "")[:40]))
    return pairs


def note(s: dict, state: dict, memory, cfg: dict) -> list:
    """Once a report, after the order watch."""
    if memory is None:
        return []
    if not on(cfg):
        memory.ext.pop(BOOK, None)
        memory.ext.pop(TALLY, None)
        return []
    if "orders" in _d(s.get("_errors")) or not isinstance(s.get("orders"), list):
        return []
    now, b = abs_tick(s), _book(memory)
    rows, live, waiting, spent = _rows(s), b["open"], 0, {}
    replacements = None
    for k, e in list(live.items()):
        if k not in rows:
            entry = _d(e)
            if (_int(entry.get("at")) or 0) > now:      # (an older save: this order is not placed yet, so it never ended)
                del live[k]
                continue
            if type(e) is not dict or type(entry.get("r")) is not str or type(entry.get("m")) is not str:
                replacements = False
            _end(_tally(memory), entry, now, memory)
            rest = entry.get("end") != "taken off"
            if not rest:
                if replacements is None:
                    replacements = _replacement_pairs(rows)
                if replacements is False:
                    rest = not any(o["recipe"] == e.get("r") and str(o.get("material") or "")[:40] == e.get("m")
                                   for o in rows.values())
                else:
                    rest = (entry.get("r"), entry.get("m")) not in replacements
            if rest:
                _rest(_tally(memory), entry, now, s, cfg)     # (0.118) not for a spare copy whose like stands
            del live[k]
    for k, o in rows.items():
        left = _int(o.get("amount_left")) or 0
        e = live.get(k)
        if not isinstance(e, dict) or _int(e.get("at")) is None or e["at"] > now:
            e = live[k] = {"r": o["recipe"], "m": str(o.get("material") or "")[:40], "n": _int(o.get("amount_total")) or left,
                           "left": left, "at": now, "moved": now}
        if left != e.get("left"):
            e["left"], e["moved"] = left, now
        if o["recipe"] in DECOR:
            _decor(e, s, memory, k, now, spent)
        j = _d(o.get("jobs"))
        if (_int(j.get("n")) or 0) > (_int(j.get("working")) or 0):
            waiting += 1
    out = summary(memory, len(live), waiting, cfg)
    s[BOOK] = state[BOOK] = out
    t = _tally(memory)                                  # said once a hold: when it begins and after each try that failed
    said = _d(t.get("said"))
    new = [r for r in out["never"] if said.get(r) != _row(memory, r)[2]]
    t["said"] = {r: _row(memory, r)[2] for r in out["never"]}
    return [f"never made: {', '.join(r.replace('_', ' ') for r in new)} (three orders or more, not one piece): "
            f"each held {_days(cfg)} days (what is needed now a week), then tried with one"] if new else []


def _days(cfg):
    return int(_d(cfg).get("orders_never_days", CONFIG["orders_never_days"]))


def _cut_left(e: dict, s: dict) -> int | None:
    """Every cut gem of its kind in the fort, free or not: one forbidden, marked for the dump or in a job is not set yet."""
    w = _d(s.get("stock_word"))
    by = w.get(DECOR[e["r"]] + "_all")
    return None if not isinstance(by, dict) else _int(by.get(e.get("m"))) or 0


def _decor(e: dict, s: dict, memory, k: str, now: int, spent: dict) -> None:
    """Gems gone since the last look are gems set (or sold: the order ends a little early then), each by one order only:
    `spent` counts what this look's earlier orders of the kind took."""
    n = _cut_left(e, s)
    if n is None:
        return
    last = _int(e.get("gems"))
    done, m = _int(e.get("set")) or 0, e.get("m")
    here = 0 if last is None else min(last - n - spent.get(m, 0), max(0, (_int(e.get("n")) or 1) - done))
    if here > 0:
        spent[m] = spent.get(m, 0) + here
        e["set"] = done + here
        e["moved"] = now
        w = _d(getattr(memory, "order_watch", None)).get(k)
        if isinstance(w, dict):
            w["since"] = now                            # it moves, whatever DF's counter says
    e["gems"] = n


def decor_done(e: dict, now: int) -> str | None:
    """Why a decoration order is over; None: it goes on."""
    done = _int(e.get("set")) or 0
    if done >= (_int(e.get("n")) or 1):
        return f"{done} set of {e.get('n')} asked for"
    if done and e.get("gems") == 0:
        return f"{done} set, no gem of the kind is left"
    if e.get("gems") is None and now - (_int(e.get("at")) or now) >= DECOR_BLIND_DAYS * TICKS_PER_DAY:
        return f"{DECOR_BLIND_DAYS} days given to it"
    return None


def _end(t: dict, e: dict, now: int, memory) -> None:
    """Off the list: cancelled by the AI (record() left how in `end`), else done."""
    r, end = str(e.get("r")), e.get("end")
    n, left = _int(e.get("n")) or 0, _int(e.get("left")) or 0
    if r in DECOR:
        made, how = _int(e.get("set")) or 0, "done" if e.get("set") or not end else end
    elif end:
        made, how = max(0, n - left), end
    else:
        made, how = n, "done"
    ended, pieces, none, _at, why = _row(memory, r)
    blind = how in ("done", "over", "taken off")        # (nothing seen, and no failure either)
    t["by"][r] = [ended + 1, pieces + made, 0 if made else none if blind else none + 1, now, how if how in CAUSES else why]
    t["recent"] = (t["recent"] + CODE.get(how, "h"))[-RECENT:]
    for k in sorted(t["by"], key=lambda k: _row(memory, k)[3] or 0)[:-KEEP_RECIPES]:
        del t["by"][k]


def rest_on(cfg) -> bool:
    return on(cfg) and _d(cfg).get("orders_rest_on", True) is not False


def _heap_count(recipe, material, s: dict):
    """(the heap's kind, what the report counts of it); ("", None) where no heap is kept."""
    from planner_stock_word import counted, heap_of
    heap = heap_of(recipe, material)
    return (heap.split(":", 1)[0], counted(heap, s)) if heap else ("", None)


def _rest(t: dict, e: dict, now: int, s: dict, cfg: dict) -> None:
    """An order off the list: its recipe's rest begins, grows or is over. t["rest"] = {recipe|material: [times, tick, goods then]}."""
    if not rest_on(cfg):
        t.pop("rest", None)
        return
    r, m = str(e.get("r")), str(e.get("m") or "")
    if r in DECOR or r.startswith(VITAL):
        return
    book = t["rest"] = _d(t.get("rest"))
    key = f"{r}|{m}"
    n, left = _int(e.get("n")) or 0, _int(e.get("left")) or 0
    if not e.get("end"):
        book.pop(key, None)                             # (ended by itself)
        return
    if n and (n - left) * 2 >= n:
        return
    from planner_stock_word import MOOT
    kind, have = _heap_count(r, m, s)
    if kind in MOOT:
        return
    old = book.get(key) if isinstance(book.get(key), list) and len(book[key]) == 3 else [0, now, None]
    again = 0 <= now - old[1] < int(_d(cfg).get("orders_rest_again", CONFIG["orders_rest_again"])) * TICKS_PER_DAY
    book[key] = [old[0] + 1 if again else 1, now, have]
    for k in sorted(book, key=lambda k: book[k][1])[:-KEEP_RECIPES]:
        del book[k]


def rested(p, s: dict, memory, cfg: dict, now: int) -> str | None:
    """The order gate: this was ordered and taken off a while ago."""
    if memory is None or not rest_on(cfg):
        return None
    a = p.action
    r, m = str(a.get("recipe")), str(a.get("material") or "")[:40]
    row = _d(_d(_d(getattr(memory, "ext", None)).get(TALLY)).get("rest")).get(f"{r}|{m}")
    if not isinstance(row, list) or len(row) != 3 or r.startswith(VITAL) or needed_now(p, s, cfg):
        return None
    times, at, then = row
    from order_effect import vital_days
    from planner_built import link_order
    from planner_stock_word import OWN
    dead = _d(s.get("dead"))
    if p.rule in OWN or link_order(p, s, cfg) or r.endswith(("_slab", "_coffin")) and (
            (_int(dead.get("ghosts")) or 0) or (_int(dead.get("unburied")) or 0)):
        return None
    days = min(int(_d(cfg).get("orders_rest_most", CONFIG["orders_rest_most"])),
               int(_d(cfg).get("orders_rest_days", CONFIG["orders_rest_days"])) * 2 ** min(times - 1, 8))
    vital = vital_days(p, cfg)
    if vital is not None:
        days = min(days, vital)
    gone = (now - at) / TICKS_PER_DAY
    if not 0 <= gone < days:
        return None
    _kind, have = _heap_count(r, a.get("material"), s)
    if have is not None and then is not None and have >= max(2 * then, then + 4):
        return None                                     # (new goods came: not what the dwarves turned down)
    return (f"{p.rule}: no {r} order: ordered and taken off {times} time(s) in a row with little or nothing made; "
            f"asked again in {max(1, round(days - gone))} day(s), sooner when more to make it of comes in")


def _never(memory, recipe, cfg) -> bool:
    ended, pieces, none, at, _why = _row(memory, recipe)
    return not pieces and none >= int(_d(cfg).get("orders_never", CONFIG["orders_never"])) and at is not None and recipe not in DECOR


def summary(memory, n_open: int, waiting: int, cfg: dict) -> dict:
    t = _d(memory.ext.get(TALLY))
    rec = [c for c in str(t.get("recent") or "") if c != "t"]
    causes = {k: rec.count(CODE[k]) for k in CAUSES if CODE[k] in rec}
    stuck = sum(causes.values())
    return {"open": n_open, "waiting": waiting, "ended": len(rec), "stuck": stuck,
            "stuck_pct": round(100 * stuck / len(rec), 1) if len(rec) >= 20 else None, "causes": causes,
            "never": sorted(r for r in _d(t.get("by")) if _never(memory, r, cfg)), "gems_set": sum(_row(memory, r)[1] for r in DECOR)}      # (0.118c) in goods and in furniture


def _bare(s: dict) -> bool:
    """As many citizens without a piece of clothing as the sewing rule acts on (planner_clothes.sew)."""
    n = _int(_d(s.get("dwarves")).get("total")) or 0
    return any((_int(v) or 0) >= max(3, n * 0.05) for v in _d(_d(_d(s.get("needs")).get("clothing")).get("without")).values())


def needed_now(p, s: dict, cfg: dict) -> bool:
    """(0.110 r3) Would a season's hold on this order let somebody thirst, freeze, fester or stand unarmed?"""
    r = str(p.action.get("recipe"))
    if p.rule in NEED_RULES:
        return True
    if r in CLOTHES or r in CLOTH_WAYS:
        return _bare(s)
    if r in VESSELS:
        from planner_core_base import supply_order_kept
        return bool(supply_order_kept(s, "brew_drink", cfg))
    return r == "make_charcoal" and _int(_d(s.get("supplies")).get("fuel")) == 0


def hold_over(p, days: int, s: dict, cfg: dict) -> bool:
    """An order that came to nothing so many days ago holds this one back no longer. Asked of all three holds: the stuck
    recipe's (planner_select), the missing input's (order_check) and never_held's. One made for the bare soldiers' arms, or
    needed now, waits a week; what it lacks still holds it (order_feasible)."""
    from planner_gear_now import bare_hold_over
    if bare_hold_over(p.action.get("recipe"), days, s, cfg):
        return True
    return on(cfg) and days >= int(_d(cfg).get("orders_need_days", CONFIG["orders_need_days"])) and needed_now(p, s, cfg)


def never_held(p, s: dict, memory, cfg: dict, now: int) -> str | None:
    """The order gate: none of this recipe's orders ever made a piece. The fort's drink and food, and the dead's
    slabs and coffins while they wait, are never held by it; after the wait one piece is tried."""
    a = p.action
    r = str(a.get("recipe"))
    if memory is None or not on(cfg) or r.startswith(VITAL) or r in DECOR:
        return None
    if not _never(memory, r, cfg):
        return None
    from planner_stock_word import MOOT, heap_of, on as word_on
    if word_on(cfg) and (heap_of(r, a.get("material")) or "").split(":", 1)[0] in MOOT:
        return None                                     # one ore refused says nothing of the next: held heap by heap there
    from planner_built import link_order
    if link_order(p, s, cfg):
        return None                                     # a gate without its lever; order_gate keeps it to the pieces short
    _ended, _pieces, none, at, why = _row(memory, r)
    dead = _d(s.get("dead"))
    if r.endswith(("_slab", "_coffin")) and ((_int(dead.get("ghosts")) or 0) or (_int(dead.get("unburied")) or 0)):
        return None
    days = (now - at) // TICKS_PER_DAY
    if 0 <= days < _days(cfg) and not hold_over(p, days, s, cfg):
        wait = min(_days(cfg), int(_d(cfg).get("orders_need_days", CONFIG["orders_need_days"]))) if needed_now(p, s, cfg) else _days(cfg)
        return (f"{p.rule}: none of the {none} {r} orders ever made a piece ({CAUSES.get(why, 'no cause seen')}): "
                f"one is tried again in {wait - days} day(s)")
    if isinstance(a.get("amount"), int) and a["amount"] > 1:
        p.action = dict(a, amount=1)
    return None


def record(action: dict, reply: dict, memory, now: int) -> None:
    """A cancel that went through: the order's end is known when it leaves the list."""
    if action.get("type") != "cancel_work_order" or _d(reply).get("ok") is not True or action.get("dry_run") or memory is None \
            or reply.get("cancelled") is False:           # (0.118) gone before the cancel came: it ended by itself
        return
    b = _d(_d(getattr(memory, "ext", None)).get(BOOK))
    e = _d(b.get("open")).get(str(action.get("order_id")))
    if isinstance(e, dict):
        e["end"] = (e.get("cause") or "hands") if action.get("stuck") else "over" if e.get("r") in DECOR else "taken off"


def end_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """A decoration order that has set what was asked for is taken off: DF never ends it."""
    from planner_core import Proposal
    m = ctx.memory
    if m is None or not on(ctx.cfg) or "orders" in _d(s.get("_errors")):
        return
    now = abs_tick(s)
    for k, e in sorted(_d(_d(m.ext.get(BOOK)).get("open")).items()):
        why = decor_done(e, now) if _d(e).get("r") in DECOR else None
        if why:
            proposals.append(Proposal("order_over", {"type": "cancel_work_order", "order_id": int(k)},
                                      f"the {e['r']} order in {e.get('m', '').split(':')[-1].lower()} is over ({why}): DF never "
                                      "counts such an order down and would go on till the last gem", 4))


def gate_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """A meal stands at a kitchen that takes only skilled cooks, and nobody comes: any cook again, for a while."""
    from planner_core import Proposal
    m, cfg = ctx.memory, ctx.cfg
    if m is None or not on(cfg):
        return
    now, b = abs_tick(s), _d(m.ext.get(BOOK))
    if not b:
        return
    low = _int(_d(_d(s.get("supplies")).get("cooks")).get("kitchen_min"))
    asked, tries = _int(b.get("gate_try")), _int(b.get("gate_tries")) or 0
    if asked is not None and low is not None and now > asked:
        if low <= 0:                                    # the report says so: the rest counts from here
            # (0.114) B's copy: shut 3 times in 260 days, and each time a meal order stood till the kitchens were opened again
            if b.pop("gate_stood", None):
                b["gate_fails"] = 1 + (_int(b.get("gate_fails")) or 0)
            b["gate_down"] = now
            b.pop("gate_try", None)
            b.pop("gate_tries", None)
        else:                                           # "ok" and still shut: asked again, later each time; a week apart
            from planner_core_base import supply_order_kept         # at most while meals are short, else the rest goes on doubling
            wait = min(8 if supply_order_kept(s, "prepare_fine_meal", cfg) else GATE_REST_MAX, 2 ** max(0, tries - 1))
            if now - asked >= wait * TICKS_PER_DAY:
                b.pop("gate_try", None)
            elif tries >= 3:
                notes.append(f"the kitchens were opened to any cook {tries} times and still take only skill {low}+: asked again in "
                             f"{wait - (now - asked) // TICKS_PER_DAY} day(s)")
    if gate_rest(m, now, cfg) or _int(b.get("gate_try")) is not None:
        kept = [p for p in proposals if not (p.action.get("type") == "kitchen_skill" and (_int(p.action.get("min_level")) or 0) > 0)]
        if len(kept) != len(proposals):
            proposals[:] = kept
            notes.append("the kitchens stay open to any cook a while: with a skill gate the meals stood")
        if low is None or low <= 0 or _int(b.get("gate_try")) is not None:
            return                                      # (shut again in its rest: looked at below)
    if low is None or low <= 0 or s.get("civ_alert") is True or any(p.action.get("type") == "kitchen_skill" for p in proposals):
        return
    for k, o in _rows(s).items():
        e, j = _d(_d(b.get("open")).get(k)), _d(o.get("jobs"))
        if (str(o["recipe"]).startswith("prepare_") and _int(j.get("n")) and not _int(j.get("working")) and j.get("min_skill")
                and now - (_int(e.get("moved")) or now) >= int(cfg.get("orders_gate_days", 5)) * TICKS_PER_DAY):
            proposals.append(Proposal("meal_gate", {"type": "kitchen_skill", "min_level": 0},
                                      f"a {o['recipe'].replace('_', ' ')} order has stood {(now - e['moved']) // TICKS_PER_DAY} days: the "
                                      f"kitchens take only cooks of skill {low}+ and none came: any cook again", 3))
            return


def gate_rest(memory, now: int, cfg: dict) -> bool:
    at = _int(_d(_d(getattr(memory, "ext", None)).get(BOOK)).get("gate_down"))
    if at is None or now < at:
        return False
    n = _int(_d(_d(memory.ext).get(BOOK)).get("gate_fails")) or 1
    more = 2 ** min(n - 1, 3) if _d(cfg).get("orders_gate_double_on", True) else 1      # (0.114) 56, 112, 224 days, then a year
    return now - at < min(int(_d(cfg).get("orders_gate_rest_days", 56)) * more, 336) * TICKS_PER_DAY


def note_gate(action: dict, reply: dict, memory, now: int) -> None:
    if (action.get("type") == "kitchen_skill" and action.get("min_level") == 0 and _d(reply).get("ok") is True
            and not action.get("dry_run") and memory is not None and isinstance(memory.ext.get(BOOK), dict)):
        b = memory.ext[BOOK]                            # "ok" is not yet an open kitchen: gate_rule reads the next report
        b["gate_try"], b["gate_tries"] = now, (_int(b.get("gate_tries")) or 0) + 1
        if reply.get("_rule") == "meal_gate":           # (not opened for want of meals, which is no fault of the gate)
            b["gate_stood"] = True


def cause_filter(s: dict, ctx, proposals: list, notes: list) -> None:
    """Every cancel of a stuck order names its cause, in its reason and in the book."""
    m, cfg = ctx.memory, ctx.cfg
    if m is None or not on(cfg):
        return
    rows, live = _rows(s), _d(_d(m.ext.get(BOOK)).get("open"))
    for p in proposals:
        a = p.action
        if a.get("type") != "cancel_work_order" or not a.get("stuck"):
            continue
        o, e = rows.get(str(a.get("order_id"))), live.get(str(a.get("order_id")))
        if o is None or not isinstance(e, dict):
            continue
        kind, why = cause_of(o, s, cfg, m)
        e["cause"] = kind
        p.reason = f"{p.reason}; {CAUSES[kind]}: {why}"
