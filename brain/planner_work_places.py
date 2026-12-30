"""Track workshop demand and the walking distance to stores."""
from __future__ import annotations

from math import isfinite

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY, abs_tick

BOOK = "work_places"
SEASON = 84
PAIR_LIMIT = 60
CONFIG = {
    "work_places_on": True,
    # These numbers are guesses. Level is the cost of one level up or down, in steps.
    "work_places_level": 4,
    "work_places_limit": 60,
    "work_places_look_days": 28,
    "work_places_bad_days": 168,
}


def _book(memory, create=False) -> dict:
    ext = getattr(memory, "ext", None)
    if not isinstance(ext, dict):
        return {}
    book = ext.get(BOOK)
    if isinstance(book, dict):
        return book
    if create:
        book = ext[BOOK] = {}
        return book
    return {}


# (r6 c2) kept local: unlike util's helpers (a float that is whole counts)
def _whole(value) -> int | None:
    if type(value) is int:
        return value
    if type(value) is float and value.is_integer():
        return int(value)
    return None


def _number(value) -> int | float | None:
    if type(value) not in (int, float) or value < 0:
        return None
    try:
        return value if isfinite(value) else None
    except OverflowError:
        return None


def _tick(s) -> int | None:
    try:
        return _whole(abs_tick(_d(s)))
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        return None


def _on(cfg) -> bool:
    return _d(cfg).get("work_places_on", CONFIG["work_places_on"]) is not False


def _steps(cfg, key: str) -> int | float:
    value = _number(_d(cfg).get(key))
    return CONFIG[key] if value is None else value


def _trait(traits, key: str) -> int:
    value = _d(traits).get(key)
    return value if type(value) is int and -100 <= value <= 150 else 0


def _standing(kinds):
    return (
        kind for kind, count in _d(kinds).items()
        if isinstance(kind, str) and kind and (_whole(count) or 0) > 0
    )


def measure(s) -> dict[str, int | float] | None:
    s = _d(s)
    errors = s.get("_errors")
    if "orders" not in s or "orders" in _d(errors) or "orders" in _l(errors) or errors == "orders":
        return None

    from planner_core_fort import recipe_shop

    buildings = _d(s.get("buildings"))
    demand = {}
    for group in ("workshops", "furnaces"):
        demand.update(dict.fromkeys(_standing(buildings.get(group)), 0))

    for row in _l(s["orders"]):
        row = _d(row)
        recipe = row.get("recipe")
        if not isinstance(recipe, str) or not recipe:
            continue
        amount = row.get("amount_left")
        if row.get("repeats"):
            amount = row.get("amount_total") or amount
        amount = _number(amount)
        if amount is None:
            continue
        shop = recipe_shop(recipe)
        if isinstance(shop, str) and shop:
            demand[shop] = demand.get(shop, 0) + min(amount, 30)
    return demand


def _next_state(state: str, avg: int | float) -> str:
    if state == "busy":
        return "usual" if avg < 12 else state
    if state == "idle":
        return "usual" if avg > 5 else state
    if avg >= 20:
        return "busy"
    return "idle" if avg <= 2 else "usual"


def _sample(s, book: dict, now: int) -> None:
    seen = _whole(book.get("seen"))
    if seen is not None:
        if seen > now:
            book["seen"] = now
            return
        if now - seen < 7 * TICKS_PER_DAY:
            return
    demand = measure(s)
    if demand is None:
        return

    avg = book["avg"] = _d(book.get("avg"))
    states = book["state"] = _d(book.get("state"))
    since = book["since"] = _d(book.get("since"))
    for shop, amount in demand.items():
        old = _number(avg.get(shop))
        avg[shop] = amount if old is None else old + 0.2 * (amount - old)
        state, changed = states.get(shop), _whole(since.get(shop))
        if state not in ("usual", "busy", "idle"):
            state, changed = "usual", None
        if changed is not None and changed > now:       # the clock went back: the hold begins again
            changed = since[shop] = now
        if changed is None or now - changed >= SEASON * TICKS_PER_DAY:
            next_state = _next_state(state, avg[shop])
            if changed is None or next_state != state:
                since[shop] = now
            state = next_state
        states[shop] = state
    book["seen"] = now


def note(s, memory, cfg) -> None:
    if not _on(cfg) or not isinstance(s, dict) or not isinstance(getattr(memory, "ext", None), dict):
        return
    book = _book(memory, create=True)
    now = _tick(s)
    if now is not None:
        _sample(s, book, now)

    report = s[BOOK] = _d(s.get(BOOK))
    report["bad"] = bad(memory, now)
    report["busy"] = sorted(shop for shop, factor in loads(memory).items() if factor == 2)


def loads(memory) -> dict[str, int | float]:
    factors = {}
    for shop, state in _d(_book(memory).get("state")).items():
        if not isinstance(shop, str) or not shop:
            continue
        if state == "busy":
            factors[shop] = 2
        elif state == "idle":
            factors[shop] = 0.5
    return factors


def work_action(action, s, memory, cfg=None):
    try:
        if not isinstance(action, dict) or action.get("type") != "start_project":
            return action
        if action.get("kind") not in ("workshops", "storage") or "work" in action:
            return action
        if cfg is None:
            from planner_core import PLANNER_CONFIG

            cfg = PLANNER_CONFIG
        if not _on(cfg):
            return action

        from planner_core import _traits

        dwarves = _whole(_d(_d(s).get("dwarves")).get("total"))
        if dwarves is None or dwarves < 0:
            return action
        industry = _trait(_traits(s), "industriousness")
        return dict(action, work={
            "on": True,
            "level": _steps(cfg, "work_places_level"),
            "limit": _steps(cfg, "work_places_limit"),
            "pull": round(2 ** (industry / 100), 2),
            # Guess eight dishes per dwarf per season, with drink counted by barrels.
            "serve": 8 * dwarves,
            "loads": loads(memory),
        })
    except Exception:
        return action


def rule(s, ctx, proposals: list, notes: list) -> None:
    from planner_core import Proposal

    memory, cfg = getattr(ctx, "memory", None), _d(getattr(ctx, "cfg", None))
    if not _on(cfg) or not isinstance(getattr(memory, "ext", None), dict):
        return
    buildings = _d(_d(s).get("buildings"))
    piles = _whole(buildings.get("stockpiles"))
    if not any(_standing(buildings.get("workshops"))) or (piles is not None and piles <= 0):
        return

    now = _tick(s)
    if now is None:
        return
    looked = _whole(_book(memory).get("looked"))
    days = _whole(cfg.get("work_places_look_days"))
    if days is None or days <= 0:
        days = CONFIG["work_places_look_days"]
    if looked is not None and 0 <= now - looked < days * TICKS_PER_DAY:
        return

    action = {
        "type": "work_steps",
        "level": _steps(cfg, "work_places_level"),
        "limit": _steps(cfg, "work_places_limit"),
    }
    proposals.append(Proposal(BOOK, action, "see how far the shops walk to their stores", 8))


def _pairs(rows) -> dict[str, dict]:
    pairs = {}
    for row in _l(rows):
        row = _d(row)
        shop, flag, way = row.get("shop"), row.get("flag"), row.get("way")
        if not all(isinstance(label, str) and label for label in (shop, flag, way)):
            continue
        x, y, z = (_whole(row.get(axis)) for axis in ("x", "y", "z"))
        steps = _number(row.get("steps"))
        if x is None or y is None or z is None or steps is None:
            continue
        key = f"{shop}|{x}|{y}|{z}|{flag}|{way}"
        pairs.setdefault(key, {"shop": shop, "x": x, "y": y, "z": z, "flag": flag, "way": way, "steps": steps})
        if len(pairs) == PAIR_LIMIT:
            break
    return pairs


def _long_bad(pairs: dict, starts: dict, now: int) -> list[tuple[str, dict]]:
    age_limit = CONFIG["work_places_bad_days"] * TICKS_PER_DAY
    aged = []
    for key, pair in pairs.items():
        first = _whole(starts.get(key))
        if first is not None and now - first >= age_limit:
            aged.append((first, key, pair))
    aged.sort(key=lambda row: row[0])
    return [(key, dict(pair, days=(now - first) // TICKS_PER_DAY)) for first, key, pair in aged]


def _lines(rows) -> list[dict]:
    return [row for row in _l(rows) if _d(row).get("kind") == "work" and isinstance(row.get("text"), str)]


def record(action, reply, memory, now) -> None:
    action, reply = _d(action), _d(reply)
    if action.get("type") != "work_steps" or action.get("dry_run") or reply.get("dry_run"):
        return
    now = _whole(now)
    ok = reply.get("ok")
    if now is None:
        return
    book = _book(memory, create=True)
    if ok is not True:       # refused, or no word at all: again in three days
        book["looked"] = now - (CONFIG["work_places_look_days"] - 3) * TICKS_PER_DAY
        return

    partial = reply.get("partial") is True
    pairs = _pairs(reply.get("pairs"))
    previous = _d(book.get("bad"))
    starts = {}
    if partial:
        for key, tick in previous.items():
            first = _whole(tick)
            if isinstance(key, str) and first is not None:
                starts[key] = first

    limit = _steps({"work_places_limit": action.get("limit")}, "work_places_limit")
    states = _d(book.get("state"))
    for key, pair in pairs.items():
        first = _whole(previous.get(key))
        steps = pair["steps"]
        if first is not None and steps > 0.8 * limit:
            starts[key] = first
        elif steps > limit and states.get(pair["shop"]) != "idle":
            starts[key] = now
        else:
            starts.pop(key, None)

    if partial:
        # Keep the last distance for bad pairs omitted by a partial look.
        for key, pair in _pairs(book.get("pairs")).items():
            if len(pairs) == PAIR_LIMIT:
                break
            if key in starts:
                pairs.setdefault(key, pair)

    starts = {key: tick for key, tick in starts.items() if key in pairs}      # never more than are told of
    told = list(dict.fromkeys(key for key in _l(book.get("told")) if isinstance(key, str) and key in starts))
    lines = _lines(book.get("say"))
    for key, pair in _long_bad(pairs, starts, now):
        if key in told:
            continue
        told.append(key)
        text = (
            f"the {pair['shop']} workshop at x{pair['x']} y{pair['y']} has stood {pair['steps']} steps "
            f"from its {pair['flag']} for {pair['days']} days: a better place is worth finding one day"
        )
        lines.append({"kind": "work", "text": text})
    book.update(looked=now, pairs=list(pairs.values()), bad=starts, told=told[-PAIR_LIMIT:], say=lines[-6:])


def bad(memory, now) -> list[dict]:
    now = _whole(now)
    if now is None:
        return []
    book = _book(memory)
    aged = _long_bad(_pairs(book.get("pairs")), _d(book.get("bad")), now)
    return [pair for _, pair in aged[:10]]


def journal(s, memory) -> list[dict]:
    return _lines(_book(memory).pop("say", None))


def filter_rule(s, ctx, proposals: list, notes: list) -> None:
    if not _on(getattr(ctx, "cfg", None)):
        return
    traits = getattr(ctx, "traits", None)
    stockpile, caution = _trait(traits, "stockpile"), _trait(traits, "caution")
    for proposal in _l(proposals):
        action = _d(getattr(proposal, "action", None))
        if action.get("type") != "start_project" or action.get("kind") != "storage" or action.get("work_sized") is True:
            continue
        size = _whole(action.get("room_size"))
        if size is None or size <= 5:
            continue
        changes = {}
        if size >= 7 and stockpile >= 50:
            extra = 4 if stockpile >= 100 else 2
            new_size = min(size + extra, 11)  # Guess how large a store is worth digging.
            if new_size != size:
                changes["room_size"] = new_size

        piles = _l(action.get("piles"))
        if stockpile > 0 and caution >= 50 and len(piles) < 6 and piles.count("food") == 1:
            after_food = piles.index("food") + 1
            changes["piles"] = piles[:after_food] + ["food"] + piles[after_food:]
        if changes:
            proposal.action = dict(action, work_sized=True, **changes)


def levels(action, elevs, partner, traits, ok, cap=8) -> list:
    offered = list(elevs) if isinstance(elevs, (list, tuple)) else []
    cap = _whole(cap)
    if not isinstance(action, dict) or not offered or not isinstance(partner, (list, tuple)) or not partner:
        return offered
    if cap is None or not callable(ok) or any(_whole(e) is None for e in offered):
        return offered
    p = _whole(partner[-1])
    if p is None:
        return offered

    first = offered[0]
    room = min(2, max(0, cap - 1))
    if not room:
        return [first]
    if _trait(traits, "verticality") > 0:
        candidates = (p + 1, p - 1, p) if (_whole(first) + p) % 2 else (p - 1, p + 1, p)
    else:
        candidates = (p, p - 1, p + 1)

    front = [first]
    try:
        for e in candidates:
            if e != first and ok(e):
                front.append(e)
                if len(front) == room + 1:
                    break
    except Exception:
        return offered
    return (front + [e for e in dict.fromkeys(offered) if e not in front])[:cap]
