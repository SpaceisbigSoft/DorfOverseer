"""Keep the ruler's leases and their game-time accounting in the fort's save."""

import json
import math
from copy import deepcopy
from fractions import Fraction

DAY = 1200
YEAR = 403200
STOP_CODES = frozenset({
    "danger_long", "food_low", "drink_low", "clothes_low", "haul_worse", "site_lost", "owner_off", "deaths",
})

_LIMIT = (1 << 63) - 1
_LIMIT_BYTES = 4000
_PARAM_BYTES = 256
# Two ledger rows with empty reasons, the empty book, and the clock fit in this allowance.
_BOOK_ROOM = 1500
_CHECK_DAYS = (10, 30, 100)
_RESULTS = ("met", "part", "missed", "stopped", "danger", "void", "owner")
_CHOOSERS = ("live", "scripted", "frozen")
_STANCES = ("build", "arm", "craft", "comfort", "grow")
_BAD = object()


class _Ledger(list):
    """Carry events between calls whose return values are reserved for records."""

    __slots__ = ("events",)

    def __init__(self):
        super().__init__()
        self.events = []


def _mapping(value):
    return value if isinstance(value, dict) else {}


def _sequence(value):
    return value if isinstance(value, (list, tuple)) else ()


def _integer(value, low=-_LIMIT, high=_LIMIT, default=None):
    return value if type(value) is int and low <= value <= high else default


def _number(value):
    if type(value) is float:
        return value if math.isfinite(value) else None
    return _integer(value)


def _choice(value, choices, default=None):
    return value if isinstance(value, str) and value in choices else default


def _text(value, limit):
    if not isinstance(value, str):
        return ""
    return "".join(char for char in value[:limit] if char.isprintable())


def _key(value):
    if isinstance(value, str) and 0 < len(value) <= 80 and value.isprintable():
        if len(value.encode("utf-8")) <= 80:
            return value
    return None


def _keys(value):
    return list(dict.fromkeys(key for item in _sequence(value) if (key := _key(item)) is not None))


def _size(value, *, sort_keys=False):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=sort_keys).encode("utf-8"))


def _json_value(value, depth=0):
    """Reject a bad parameter whole so cleaning cannot change the selected option."""
    if value is None or type(value) is bool or _number(value) is not None:
        return value
    if isinstance(value, str):
        return value if len(value) <= _PARAM_BYTES and value.isprintable() else _BAD
    if depth == 3 or not isinstance(value, (dict, list)) or len(value) > 16:
        return _BAD
    if isinstance(value, list):
        items = [_json_value(item, depth + 1) for item in value]
        return _BAD if any(item is _BAD for item in items) else items
    items = {}
    for key, item in value.items():
        clean = _json_value(item, depth + 1)
        if _key(key) is None or clean is _BAD:
            return _BAD
        items[key] = clean
    return items


def _params(value, allowed=None):
    clean = {}
    for key, item in _mapping(value).items():
        if _key(key) is None:
            continue
        item = _json_value(item)
        if item is _BAD:
            continue
        if allowed is not None:
            if not any(
                (option := _json_value(raw)) is not _BAD and _same_value(item, option)
                for raw in _sequence(allowed.get(key))
            ):
                continue
        clean[key] = item
        if _size(clean) > _PARAM_BYTES:
            del clean[key]
    return clean


def _same_value(left, right):
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def _codes(value):
    return list(dict.fromkeys(code for item in _sequence(value) if (code := _choice(item, STOP_CODES))))


def _lease(raw):
    raw = _mapping(raw)
    lease_id = _integer(raw.get("id"), 1)
    row, kind, measure = (_key(raw.get(key)) for key in ("row", "kind", "measure"))
    start, target = (_number(raw.get(key)) for key in ("start", "target"))
    opened, deadline = (_integer(raw.get(key)) for key in ("opened", "deadline"))
    state = _choice(raw.get("state"), ("open", "suspended"))
    if None in (lease_id, row, kind, measure, start, target, opened, deadline, state):
        return None
    if start == target or deadline < opened:
        return None
    held_ticks = _integer(raw.get("held_ticks"), 0, default=0)
    held_ticks = min(held_ticks, deadline - opened)
    since = None
    if state == "suspended":
        since = _integer(raw.get("since"), opened, default=opened)
    checks = [_number(item) for item in _sequence(raw.get("checks"))[:3]]
    return {
        "id": lease_id, "row": row, "kind": kind, "title": _text(raw.get("title"), 40),
        "name": _text(raw.get("name"), 40), "why": _text(raw.get("why"), 120),
        "levers": _keys(raw.get("levers")), "measure": measure, "start": start, "target": target,
        "opened": opened, "deadline": deadline, "stop_if": _codes(raw.get("stop_if")),
        "params": _params(raw.get("params")), "state": state, "since": since, "held_ticks": held_ticks,
        "checks": checks + [None] * (3 - len(checks)), "last": _number(raw.get("last")),
        "met_since": _integer(raw.get("met_since"), opened),
        "blind_since": _integer(raw.get("blind_since"), deadline),
        "repeat": raw.get("repeat") is True, "by": _choice(raw.get("by"), _CHOOSERS, "scripted"),
        "did": _integer(raw.get("did"), 0, default=0),
    }


def _ledger_row(raw):
    raw = _mapping(raw)
    lease_id = _integer(raw.get("id"), 1)
    row = _key(raw.get("row"))
    opened, closed = (_integer(raw.get(key)) for key in ("opened", "closed"))
    start, target = (_number(raw.get(key)) for key in ("from", "to"))
    result = _choice(raw.get("result"), _RESULTS)
    if None in (lease_id, row, opened, closed, start, target, result) or closed < opened:
        return None
    return {
        "id": lease_id, "row": row, "name": _text(raw.get("name"), 40),
        "opened": opened, "closed": closed, "from": start, "to": target,
        "got": _number(raw.get("got")), "result": result, "why": _text(raw.get("why"), 60),
        "did": _integer(raw.get("did"), 0, default=0),
    }


def _agenda_item(raw):
    raw = _mapping(raw)
    row = _key(raw.get("row"))
    if row is None:
        return None
    return {
        "row": row, "name": _text(raw.get("name"), 40), "why": _text(raw.get("why"), 120),
        "params": _params(raw.get("params")),
    }


def _decree(raw):
    raw = _mapping(raw)
    decree_id = _key(raw.get("id")) or _integer(raw.get("id"), 1)
    kind = _key(raw.get("kind"))
    at = _integer(raw.get("at"))
    if None in (decree_id, kind, at):
        return None
    what = _json_value(raw.get("what"))
    if what is _BAD or _size(what) > _PARAM_BYTES:
        what = ""
    out = {"id": decree_id, "kind": kind, "what": what, "at": at, "seen": _integer(raw.get("seen"), at)}
    # (0.110) when the game said yes, when it was given up, how often it was asked again and refused
    for key in ("did", "gone", "tries", "no"):
        if (value := _integer(raw.get(key), at if key in ("did", "gone") else 1)) is not None:
            out[key] = value
    return out


def _charter(raw):
    if not isinstance(raw, dict):
        return None
    clean = {}
    for key, limit in (("obsession", 40), ("taboo", 80), ("voice", 80)):
        if text := _text(raw.get(key), limit):
            clean[key] = text
    for key, choices in (("danger", ("hides", "holds", "baits", "duels")), ("stance", _STANCES)):
        if value := _choice(raw.get(key), choices):
            clean[key] = value
    if isinstance(raw.get("ambition"), (list, tuple)):
        clean["ambition"] = [text for item in raw["ambition"] if (text := _text(item, 80))][:3]
    if isinstance(raw.get("plan"), (list, tuple)):
        clean["plan"] = _keys(raw["plan"])[:8]
    grammar = _mapping(raw.get("grammar"))
    if grammar:
        clean["grammar"] = {
            key: text for key in ("shape", "stone", "motif", "spacing") if (text := _text(grammar.get(key), 80))
        }
    return clean or None


def _pending(raw):
    raw = _mapping(raw)
    kind = _choice(raw.get("kind"), ("council", "founding"))
    asked = _integer(raw.get("asked"))
    run = _key(raw.get("run"))
    ticket = _json_value(raw.get("ticket"))
    if None in (kind, asked, run) or ticket is _BAD or ticket is None or type(ticket) is bool:
        return None
    if _size(ticket) > _PARAM_BYTES:
        return None
    return {"ticket": ticket, "kind": kind, "asked": asked, "run": run, "rows": _keys(raw.get("rows"))}


def _lock(raw):
    raw = _sequence(raw)
    if len(raw) != 2:
        return None
    until = _integer(raw[0])
    days = _integer(raw[1], 1, 3 * YEAR // DAY)
    return [until, days] if until is not None and days is not None else None


def _counts(raw):
    counts = {}
    for kind, pair in _mapping(raw).items():
        if _key(kind) is None or len(_sequence(pair)) != 2:
            continue
        tries, met = (_integer(value, 0, default=0) for value in pair)
        counts[kind] = [max(tries, met), met]
    return counts


def _next_id(state, leases, rows):
    newest = max((entry["id"] for entry in (*leases, *rows)), default=0)
    return min(_LIMIT, max(newest + 1, _integer(state.get("next"), 1, default=1)))


def _normalize(state):
    leases = []
    ids = set()
    for raw in _sequence(state.get("leases")):
        entry = _lease(raw)
        if entry is not None and entry["id"] not in ids:
            ids.add(entry["id"])
            raw.clear()
            raw.update(entry)
            leases.append(raw)

    raw_ledger = state.get("ledger")
    ledger = raw_ledger if isinstance(raw_ledger, _Ledger) else _Ledger()
    ledger[:] = [entry for raw in _sequence(raw_ledger) if (entry := _ledger_row(raw)) is not None]
    agenda = [entry for raw in _sequence(state.get("agenda")) if (entry := _agenda_item(raw)) is not None][:3]
    raw_stance = _mapping(state.get("stance"))
    name = _choice(raw_stance.get("name"), _STANCES)
    until = _integer(raw_stance.get("until"))
    stance = {"name": name, "until": until} if name is not None and until is not None else None
    turns = _mapping(state.get("turns"))
    waits = _mapping(state.get("_wait"))
    clean = {
        "v": 2, "next": _next_id(state, leases, ledger), "leases": leases, "agenda": agenda,
        "decrees": [entry for raw in _sequence(state.get("decrees")) if (entry := _decree(raw)) is not None][-4:],
        "stance": stance, "ledger": ledger,
        "locked": {
            key: lock for key, raw in _mapping(state.get("locked")).items()
            if _key(key) is not None and (lock := _lock(raw)) is not None
        },
        "streaks": {
            key: count for key, raw in _mapping(state.get("streaks")).items()
            if _key(key) is not None and (count := _integer(raw, 1)) is not None
        },
        "done": _keys(state.get("done"))[-20:], "counts": _counts(state.get("counts")),
        "charter": _charter(state.get("charter")),
        "plan": _keys(state["plan"]) if isinstance(state.get("plan"), (list, tuple)) else None,
        "scars": [text for raw in _sequence(state.get("scars")) if (text := _text(raw, 60))][-3:],
        "turns": {key: tick for key in ("council", "founding") if (tick := _integer(turns.get(key))) is not None},
        "pending": _pending(state.get("pending")),
    }
    if (tick := _integer(state.get("_tick"))) is not None:
        clean["_tick"] = tick
    if waiting := {
        item["row"]: tick for item in agenda if (tick := _integer(waits.get(item["row"]))) is not None
    }:
        clean["_wait"] = waiting
    if wish := _text(state.get("wish"), 120):
        clean["wish"] = wish
    state.clear()
    state.update(clean)


def _archive(ledger, why=None):
    row = ledger.pop(0)
    archived = row.copy()
    if why is not None:
        archived["why"] = why
    ledger.events.append({"event": "archived", "row": archived})
    return row


def _trim(state):
    ledger = state["ledger"]
    while len(ledger) > 6:
        _archive(ledger)
    size = _size(state)
    reasons = {}
    for row in ledger:
        if size < _LIMIT_BYTES:
            return
        reasons[row["id"]] = row["why"]
        size -= _size(row["why"]) - 2
        row["why"] = ""
    while size >= _LIMIT_BYTES and len(ledger) > 2:
        row = _archive(ledger, reasons.get(ledger[0]["id"]))
        size -= _size(row) + 1

    def drop_item(items, index):
        item = items.pop(index)
        return _size(item) + bool(items)

    def drop_key(items, key):
        value = items.pop(key)
        return _size(key) + 1 + _size(value) + bool(items)

    for key in ("scars", "locked", "done", "agenda"):
        items = state[key]
        while size >= _LIMIT_BYTES and items:
            if key == "locked":
                size -= drop_key(items, next(iter(items)))
            elif key == "agenda":
                row = items[-1]["row"]
                size -= drop_item(items, -1)
                waits = state.get("_wait", {})
                if row in waits and all(item["row"] != row for item in items):
                    if len(waits) == 1:
                        size -= drop_key(state, "_wait")
                    else:
                        size -= drop_key(waits, row)
            else:
                size -= drop_item(items, 0)

    # Imported state and other ruler modules can supply more data than the trim list can absorb.
    for key in ("streaks", "counts"):
        items = state[key]
        for item in list(items):
            if size < _LIMIT_BYTES:
                return
            size -= drop_key(items, item)
    for key in ("decrees", "plan"):
        items = state[key]
        while size >= _LIMIT_BYTES and items:
            size -= drop_item(items, 0 if key == "decrees" else -1)
    for key in ("wish", "stance", "charter", "pending"):
        if size < _LIMIT_BYTES:
            return
        if key == "wish":
            if key in state:
                size -= drop_key(state, key)
        else:
            size -= _size(state[key]) - 4
            state[key] = None
    while size >= _LIMIT_BYTES and state["leases"]:
        size -= drop_item(state["leases"], -1)


def book(ext) -> dict:
    state = _mapping(ext).get("ruler")
    if not isinstance(state, dict) or state is ext:
        state = {}
    _normalize(state)
    _trim(state)
    if isinstance(ext, dict):
        ext["ruler"] = state
    return state


def trim(book) -> list:
    if not isinstance(book, dict):
        return []
    _normalize(book)
    _trim(book)
    ledger = book["ledger"]
    archived = [event for event in ledger.events if event["event"] == "archived"]
    ledger.events[:] = [event for event in ledger.events if event["event"] != "archived"]
    return archived


def _previous(state):
    tick = _integer(state.get("_tick"))
    if tick is not None:
        return tick
    ticks = list(_mapping(state.get("turns")).values()) + list(_mapping(state.get("_wait")).values())
    ticks.append(_mapping(state.get("pending")).get("asked"))
    for key, fields in (
        ("leases", ("opened", "since", "met_since", "blind_since")),
        ("ledger", ("closed",)), ("decrees", ("at", "seen")),
    ):
        ticks.extend(_mapping(item).get(field) for item in _sequence(state.get(key)) for field in fields)
    return max((tick for value in ticks if (tick := _integer(value)) is not None), default=None)


def _tick_add(tick, change):
    return max(-_LIMIT, min(_LIMIT, tick + change))


def _shift(record, fields, change):
    for key in fields:
        if record.get(key) is not None:
            record[key] = _tick_add(record[key], change)


def _lock_until(lock, now, previous):
    until, days = lock
    change = min(0, now - previous) if previous is not None else 0
    return min(_tick_add(until, change), _tick_add(now, days * DAY))


def _clock(state, now):
    previous = _previous(state)
    if previous is not None and now < previous:
        change = now - previous
        for entry in state["leases"]:
            _shift(entry, ("opened", "deadline", "since", "met_since", "blind_since"), change)
        for row in state["ledger"]:
            _shift(row, ("opened", "closed"), change)
        for decree in state["decrees"]:
            _shift(decree, ("at", "seen", "did", "gone"), change)
        _shift(state["turns"], ("council", "founding"), change)
        waits = state.get("_wait", {})
        _shift(waits, waits, change)
        if state["stance"] is not None:
            _shift(state["stance"], ("until",), change)
        if state["pending"] is not None:
            _shift(state["pending"], ("asked",), change)
    for row, lock in list(state["locked"].items()):
        lock[0] = _lock_until(lock, now, previous)
        if lock[0] <= now:
            del state["locked"][row]
    state["_tick"] = now


def _prepare(state, now):
    if not isinstance(state, dict) or _integer(now) is None:
        return False
    _normalize(state)
    _clock(state, now)
    return True


def clock_back(book, now):
    """Rebase live timers so an older game tick preserves the elapsed time already observed."""
    if _prepare(book, now):
        _trim(book)


def _cfg(cfg, key, default):
    return _integer(_mapping(cfg).get(key), 0, default=default)


def _row(raw):
    raw = _mapping(raw)
    row, kind, measure = (_key(raw.get(key)) for key in ("id", "kind", "measure"))
    target = _number(raw.get("target"))
    days = _integer(raw.get("deadline_days"), 5, 700)
    stops = raw.get("stop_if", [])
    if None in (row, kind, measure, target, days) or not isinstance(stops, (list, tuple)):
        return None
    if any(_choice(code, STOP_CODES) is None for code in stops):
        return None
    return {
        "id": row, "kind": kind, "measure": measure, "title": _text(raw.get("title"), 40),
        "value": _number(raw.get("now_value")), "target": target, "days": days, "stops": _codes(stops),
        "levers": _keys(raw.get("levers")), "repeat": raw.get("repeat") is True,
        "blocked": any(_text(item, 100) for item in _sequence(raw.get("blockers"))),
        "allowed": _mapping(raw.get("params")),
    }


def _new_lease(row, answer, now, by, lease_id):
    answer = _mapping(answer)
    return {
        "id": lease_id, "row": row["id"], "kind": row["kind"], "title": row["title"],
        "name": _text(answer.get("name"), 40), "why": _text(answer.get("why"), 120),
        "levers": row["levers"], "measure": row["measure"], "start": row["value"], "target": row["target"],
        "opened": now, "deadline": _tick_add(now, row["days"] * DAY), "stop_if": row["stops"],
        "params": _params(answer.get("params"), row["allowed"]), "state": "open", "since": None,
        "held_ticks": 0, "checks": [None, None, None], "last": row["value"], "met_since": None,
        "blind_since": None, "repeat": row["repeat"], "by": _choice(by, _CHOOSERS, "scripted"), "did": 0,
    }


def _lease_room(entry):
    """Reserve room for the largest observations and timestamps this lease can acquire."""
    sample = -1.7976931348623157e308
    widest = dict(entry, state="suspended", last=sample, checks=[sample] * 3)
    for key in ("opened", "deadline", "since", "held_ticks", "met_since", "blind_since", "did"):
        widest[key] = -_LIMIT
    return _size(widest) + 1


# (0.111) works that need neither his building place nor miners: orders, a renewal, missions. They take most of a year (bolts
# 85 days, suits 210, two missions home 240) and sat on the one seat while no hall could begin
SMALL = frozenset({"bolts", "stores", "suits", "renewal", "missions"})


def beside_on(cfg) -> bool:
    return _mapping(cfg).get("ruler_beside_on") is True


def _full(kind, cfg, leases):
    """No seat for this kind: `ruler_max_open` works in all, or (0.111, `ruler_beside_on`) so many of each sort."""
    most = _cfg(cfg, "ruler_max_open", 1)
    if beside_on(cfg):
        return sum((entry["kind"] in SMALL) == (kind in SMALL) for entry in leases) >= most
    return len(leases) >= most


def seat_free(book, cfg) -> bool:
    leases = [entry for raw in _sequence(_mapping(book).get("leases")) if (entry := _lease(raw)) is not None]
    return not _full("bolts", cfg, leases) or not _full("temple", cfg, leases)


def _opening(state, row, now, cfg, leases):
    if row is None:
        return False, "invalid row"
    if row["id"] in _keys(state.get("done")):
        return False, "done"
    if row["value"] is None:
        return False, "unmeasurable"
    if row["value"] == row["target"]:
        return False, "already at target"
    if row["blocked"]:
        return False, "blocked"
    if any(entry["state"] == "suspended" for entry in leases):
        return False, "suspended lease"
    if _full(row["kind"], cfg, leases):
        return False, "too many leases"
    levers = set(row["levers"])
    if any(levers.intersection(entry["levers"]) for entry in leases):
        return False, "lever held"
    lock = _lock(_mapping(state.get("locked")).get(row["id"]))
    if lock is not None and _lock_until(lock, now, _previous(state)) > now:
        return False, "locked"
    next_id = _next_id(
        state, leases,
        [entry for raw in _sequence(state.get("ledger")) if (entry := _ledger_row(raw)) is not None],
    )
    if next_id == _LIMIT:
        return False, "lease ids exhausted"
    draft = _new_lease(row, {}, now, "scripted", next_id)
    draft["name"] = "\U0001f600" * 40
    draft["why"] = "\U0001f600" * 120
    room = _lease_room(draft) + _PARAM_BYTES - 2
    if _BOOK_ROOM + room + sum(map(_lease_room, leases)) >= _LIMIT_BYTES:
        return False, "save space"
    return True, ""


def can_open(book, row, now, cfg) -> tuple[bool, str]:
    if not isinstance(book, dict) or _integer(now) is None:
        return False, "invalid book or tick"
    leases = [entry for raw in _sequence(book.get("leases")) if (entry := _lease(raw)) is not None]
    return _opening(book, _row(row), now, cfg, leases)


def open_lease(book, row, answer, now, by, cfg) -> dict:
    if not isinstance(book, dict) or _integer(now) is None:
        raise ValueError("invalid book or tick")
    row = _row(row)
    _prepare(book, now)
    ok, why = _opening(book, row, now, cfg, book["leases"])
    if not ok:
        _trim(book)
        raise ValueError(why)
    entry = _new_lease(row, answer, now, by, book["next"])
    book["next"] += 1
    book["leases"].append(entry)
    book.pop("_wait", None)             # (0.109.4) what waits behind a lease does not age: its days start again after it
    counts = book["counts"].setdefault(entry["kind"], [0, 0])
    counts[0] = min(_LIMIT, counts[0] + 1)
    book["ledger"].events.append({"event": "opened", "lease": deepcopy(entry)})
    _trim(book)
    return entry


def suspend(book, now):
    if not _prepare(book, now):
        return
    for entry in book["leases"]:
        if entry["state"] == "open":
            entry.update(state="suspended", since=now)
            book["ledger"].events.append({"event": "suspended", "id": entry["id"]})
    _trim(book)


def resume(book, now):
    if not _prepare(book, now):
        return
    for entry in book["leases"]:
        if entry["state"] == "suspended":
            elapsed = max(0, now - entry["since"])
            entry["held_ticks"] = min(_LIMIT, entry["held_ticks"] + elapsed)
            _shift(entry, ("deadline", "met_since", "blind_since"), elapsed)
            entry.update(state="open", since=None)
            book["ledger"].events.append({"event": "resumed", "id": entry["id"]})
    _trim(book)


def _close(state, entry, result, why, now):
    lease_id, row, did = entry["id"], entry["row"], entry["did"]
    record = {
        "id": lease_id, "row": row, "name": entry["name"], "opened": entry["opened"], "closed": now,
        "from": entry["start"], "to": entry["target"], "got": entry["last"], "result": result,
        "why": "the rules did it" if result == "met" and did == 0 else _text(why, 60), "did": did,
    }
    state["leases"].remove(entry)
    state["ledger"].append(record)
    state["ledger"].events.append({"event": "closed", "row": record.copy()})

    days = None
    if result in ("missed", "stopped"):
        streak = min(_LIMIT, state["streaks"].pop(row, 0) + 1)
        state["streaks"][row] = streak
        days = 60 if streak == 1 else 3 * YEAR // DAY
    elif result in ("part", "met"):
        state["streaks"].pop(row, None)
        if result == "part" or entry["repeat"]:
            days = 28
        elif row not in state["done"]:
            state["done"].append(row)
            del state["done"][:-20]
        if result == "met" and did:
            counts = state["counts"].setdefault(entry["kind"], [0, 0])
            counts[1] = min(_LIMIT, counts[1] + 1)
            counts[0] = max(counts[0], counts[1])
    if days is not None:
        state["locked"].pop(row, None)
        state["locked"][row] = [_tick_add(now, days * DAY), days]
    return record


def close(book, lease_id, result, why, now, cfg) -> dict | None:
    if _integer(lease_id, 1) is None or _choice(result, _RESULTS) is None or not _prepare(book, now):
        return None
    entry = next((entry for entry in book["leases"] if entry["id"] == lease_id), None)
    record = _close(book, entry, result, why, now) if entry is not None else None
    # A caller receiving the ledger row should still see the reason if the save trims it.
    record = record.copy() if record is not None else None
    _trim(book)
    return record


def _stop(entry, flags):
    if isinstance(flags, dict):
        active = {code for code in STOP_CODES if flags.get(code) is True}
    elif isinstance(flags, (list, tuple, set, frozenset)):
        active = {code for item in flags if (code := _choice(item, STOP_CODES)) is not None}
    else:
        return None
    # (0.110) too many dead come first, for a lease begun before that sign was known too: danger's doing, no blame
    for code in ("deaths", "danger_long", "owner_off", *entry["stop_if"]):
        if code in active and (code == "deaths" or code in entry["stop_if"]):
            return {"danger_long": "danger", "deaths": "danger", "owner_off": "owner"}.get(code, "stopped"), code
    return None


def _at_target(entry, value):
    if value is None:
        return False
    target = entry["target"]
    return value >= target if target > entry["start"] else value <= target


def _deadline(entry, value, now):
    if now < entry["deadline"]:
        return None
    if value is None:
        if entry["blind_since"] is None:
            entry["blind_since"] = entry["deadline"]
        if now - entry["blind_since"] >= 10 * DAY:
            return "void", "no reading by the end of the deadline grace"
        return None
    midpoint = (Fraction(entry["start"]) + Fraction(entry["target"])) / 2
    halfway = value >= midpoint if entry["target"] > entry["start"] else value <= midpoint
    return ("part", "at least halfway") if halfway else ("missed", "short of halfway")


def step(book, values, flags, now, cfg) -> list:
    """`flags`: the stop signs, and "unfinished", the ids of the leases whose own hall is counted before it is
    furnished (0.109.4): one at its target waits for the end of its work, and is worth "part" until then.
    "partly" (0.110): {id: why} of the halls that are over and not whole, or whole and used by nobody.
    "hurried" (0.109.5): those whose level was dug at the fort's own priority; the row of the ledger says so."""
    if not _prepare(book, now):
        return []
    values = _mapping(values)
    ledger = book["ledger"]
    unfinished = _sequence(_mapping(flags).get("unfinished"))
    hurried = _sequence(_mapping(flags).get("hurried"))
    partly = _mapping(_mapping(flags).get("partly"))

    def shut(entry, result, why):
        _close(book, entry, result, why + "; the fort hurried it" if entry["id"] in hurried else why, now)
    max_held = _cfg(cfg, "ruler_suspend_max_days", 120) * DAY
    for entry in book["leases"][:]:
        value = _number(values.get(entry["measure"]))
        entry["last"] = value
        decision = _stop(entry, flags)
        suspended = entry["state"] == "suspended"
        elapsed = max(0, now - entry["since"]) if suspended else 0
        # suspended too long is danger's doing, whatever else is short that day; the owner's word stands
        if (decision is None or decision[0] == "stopped") and entry["held_ticks"] + elapsed > max_held:
            decision = "danger", "suspended too long"
        counted = _at_target(entry, value)
        at_target = counted and entry["id"] not in unfinished and entry["id"] not in partly
        # (0.117) bolts seen once at their number have not held a day: in part, or called off for danger
        once = entry["kind"] in SMALL and (entry["met_since"] is None or now - entry["met_since"] < DAY)
        if decision is not None and decision[0] == "stopped" and at_target and once:
            decision = "part", decision[1]
        elif decision is not None and decision[0] in ("danger", "stopped") and at_target and not once:
            decision = "met", "target held"          # what stands is no failure, whatever stops the work now
        elif decision is not None and decision[0] == "stopped" and counted:
            decision = "part", decision[1]           # dug and counted, not yet furnished
        elif decision is None and counted and entry["id"] in partly and not suspended:
            decision = "part", str(partly[entry["id"]])
        if decision is not None:
            shut(entry, *decision)
            continue

        if not at_target:
            entry["met_since"] = None
        if suspended:
            continue
        if entry["blind_since"] is not None and now - entry["blind_since"] > 10 * DAY:
            entry["last"] = None
            _close(book, entry, "void", "no reading by the end of the deadline grace", now)
            continue
        if value is not None:
            entry["blind_since"] = None        # (0.111) read again: a promise reached in its last days was still ended "void"
            active_ticks = now - entry["opened"] - entry["held_ticks"]
            for index, day in enumerate(_CHECK_DAYS):
                if entry["checks"][index] is None and active_ticks >= day * DAY:
                    entry["checks"][index] = value
                    ledger.events.append({"event": "check", "id": entry["id"], "day": day, "value": value})
        if at_target:
            if entry["met_since"] is None:
                entry["met_since"] = now
            elif now - entry["met_since"] >= DAY:
                shut(entry, "met", "target held")
            continue                    # (reached on the last day: it has its day to hold)
        decision = _deadline(entry, value, now)
        if decision is not None:
            shut(entry, *decision)
    _trim(book)
    events, ledger.events = ledger.events, []
    return events


GONE_DAYS = 3


def next_agenda(book, menu, now, cfg) -> tuple[dict, dict] | None:
    """Peek at the first usable entry while aging the entries that still have to wait."""
    if not _prepare(book, now):
        return None
    rows = {}
    for raw in _sequence(menu):
        if row_id := _key(_mapping(raw).get("id")):
            rows.setdefault(row_id, raw)
    waits = book.get("_wait", {})
    kept = []
    waiting = {}
    selected = None
    for item in book["agenda"]:
        row_id = item["row"]
        raw = rows.get(row_id)
        row = _row(raw)
        ok, why = _opening(book, row, now, cfg, book["leases"])
        if raw is None:                 # (0.111) not on the menu of this one report: a section unread for a cycle wiped it out
            since = waits.get(row_id, now)
            if now - since < GONE_DAYS * DAY:
                waiting[row_id] = since
                kept.append(item)
            continue
        if why in ("invalid row", "done", "already at target", "lease ids exhausted"):
            continue
        # Only what is wrong with the row itself ages it: waiting behind the open lease does not.
        if why in ("blocked", "locked", "unmeasurable"):
            since = waits.get(row_id, now)
            if now - since >= 60 * DAY:
                continue
            waiting[row_id] = since
        kept.append(item)
        if ok and selected is None:
            selected = item, raw
    book["agenda"] = kept
    if waiting:
        book["_wait"] = waiting
    else:
        book.pop("_wait", None)
    _trim(book)
    if selected is not None and any(item is selected[0] for item in book["agenda"]):
        return selected
    return None


def held(book) -> dict:
    levers = {}
    for raw in _sequence(_mapping(book).get("leases")):
        entry = _lease(raw)
        if entry is not None and entry["state"] == "open":
            for lever in entry["levers"]:
                levers.setdefault(lever, raw)
    return levers
