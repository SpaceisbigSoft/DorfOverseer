"""Turn the fort's records into a short list of events the overseer can act on."""

from __future__ import annotations

from util import as_dict, as_list, is_int, num_or_none

DAY = 1200
YEAR = 336 * DAY
MOST = 24
KINDS = ("breach_open", "breach_dug", "gate_dead", "long_siege", "flyer", "thief", "victory", "quiet")

_SHORT_WHY = {
    "breach_open": "Invaders got in by a way that stood open",
    "breach_dug": "Invaders got in though every gate was shut",
    "gate_dead": "Several of ours fell at the gate",
    "long_siege": "The fort was shut in with an army outside",
    "victory": "Most of the invaders were killed with few losses of our own",
    "quiet": "The fort went years without a siege",
}


def _valid(row):
    return isinstance(row, dict) and row.get("k") in KINDS and is_int(row.get("t"))


def _key(row):
    spot = row.get("spot")
    return row["k"], row["t"], spot if isinstance(spot, str) else ""


def _spot(pos):
    pos = as_dict(pos)
    coords = (pos.get("x"), pos.get("y"), pos.get("z"))
    return ",".join(str(coord) for coord in coords) if all(is_int(coord) for coord in coords) else ""


def _event(kind, tick, n, why, spot=""):
    return {"k": kind, "t": tick, "spot": spot, "n": n, "why": why if len(why) < 120 else _SHORT_WHY[kind]}


def _kind_ticks(rows, kind):
    return (row["t"] for row in rows if _valid(row) and row["k"] == kind)


def add(rows, new) -> list:
    kept = []
    seen = set()
    for row in [*as_list(rows), *as_list(new)]:
        if _valid(row) and _key(row) not in seen:
            seen.add(_key(row))
            kept.append(row)
    kept.sort(key=lambda row: row["t"])

    excess = len(kept) - MOST
    if excess > 0:
        # The stable sort keeps the oldest first within each group.
        order = sorted(range(len(kept)), key=lambda index: not is_int(kept[index].get("done")))
        discard = set(order[:excess])
        kept = [row for index, row in enumerate(kept) if index not in discard]
    return kept


def _breach_event(breach, gates, tick):
    n = breach["most"]
    if breach.get("shut") is True:
        return _event("breach_dug", tick, n, f"{n} got in though every gate was shut")
    open_gates = (gate for gate in gates if gate.get("closed") is not True and is_int(gate.get("threats")))
    gate = max(open_gates, key=lambda gate: gate["threats"], default=None)
    return _event("breach_open", tick, n, f"{n} got in by a way that stood open", _spot(gate))


def _gate_events(gates, tick):
    deadly = [gate for gate in gates if is_int(gate.get("deaths")) and gate["deaths"] >= 3 and _spot(gate)]
    deadly.sort(key=lambda gate: gate["deaths"], reverse=True)
    for gate in deadly[:2]:
        n = gate["deaths"]
        yield _event("gate_dead", tick, n, f"{n} of ours fell at the gate at x{gate['x']} y{gate['y']}", _spot(gate))


def from_siege(rows, summary, tick) -> list:
    rows = as_list(rows)
    summary = as_dict(summary)
    if summary.get("what") != "siege_summary" or not is_int(tick):
        return rows.copy()

    until = summary.get("until")
    ended = until if is_int(until) and until <= tick else tick
    gates = [as_dict(gate) for gate in as_list(summary.get("gates"))]
    breach = as_dict(summary.get("breach"))
    events = []
    if is_int(breach.get("most")):
        events.append(_breach_event(breach, gates, ended))
    events.extend(_gate_events(gates, ended))

    days = num_or_none(summary.get("days"))
    if days is not None and 21 <= days < float("inf"):
        n = int(days)
        events.append(_event("long_siege", ended, n, f"shut in with an army outside for {n} days"))

    invaders, kills, deaths = (summary.get(key) for key in ("invaders", "kills", "deaths"))
    if not breach and all(is_int(n) for n in (invaders, kills, deaths)):
        if invaders >= 20 and 10 * kills >= 7 * invaders and deaths <= 2:
            events.append(_event("victory", ended, kills, f"{kills} of {invaders} invaders killed and {deaths} of ours lost"))
    return add(rows, events) if events else rows.copy()


def _name(threat, fallback, max_length):
    name = threat.get("name")
    if isinstance(name, str):
        name = " ".join(name.translate(str.maketrans(".!?", "   ")).split())
        if name:
            return name[:max_length].rstrip()
    return fallback


def from_rows(rows, threats, inside, tick) -> list:
    rows = as_list(rows)
    if not is_int(tick):
        return rows.copy()

    inside_ids = {enemy for enemy in as_list(inside) if is_int(enemy) or isinstance(enemy, str)}
    enemies = []
    for threat in as_list(threats):
        threat = as_dict(threat)
        enemy = threat.get("id")
        if (is_int(enemy) or isinstance(enemy, str)) and enemy in inside_ids:
            enemies.append(threat)

    events = []
    for kind, flag, suffix in (("flyer", "flier", " flew into the fort"), ("thief", "thief", " got into the fort")):
        if any(tick - previous < 28 * DAY for previous in _kind_ticks(rows, kind)):
            continue
        threat = next((enemy for enemy in enemies if enemy.get(flag)), None)
        if threat is not None:
            name = _name(threat, f"a {kind}", 119 - len(suffix))
            events.append(_event(kind, tick, 1, name + suffix))       # (no gate is named: it came past them all)
    return add(rows, events) if events else rows.copy()


def from_peace(rows, last_siege_year, first_year, year, tick) -> list:
    rows = as_list(rows)
    starts = [start for start in (last_siege_year, first_year) if is_int(start)]
    if not starts or not is_int(year) or not is_int(tick):
        return rows.copy()
    years = year - max(starts)
    if years < 5 or any(0 <= tick - previous < 5 * YEAR for previous in _kind_ticks(rows, "quiet")):
        return rows.copy()
    return add(rows, [_event("quiet", tick, years, f"{years} years without a siege")])


def open_rows(rows, tick) -> list:
    if not is_int(tick):
        return []
    pending = [
        row for row in as_list(rows)
        if _valid(row) and not is_int(row.get("done")) and tick - 2 * YEAR <= row["t"] <= tick
    ]
    return sorted(pending, key=lambda row: (KINDS.index(row["k"]), -_magnitude(row), -row["t"]))


def _magnitude(row):
    n = row.get("n")
    return n if is_int(n) else 0


def answered(rows, row, part, tick) -> list:
    rows = as_list(rows)
    if not _valid(row) or not isinstance(part, str) or not is_int(tick):
        return rows.copy()
    key = _key(row)
    return [dict(item, done=tick, part=part) if _valid(item) and _key(item) == key else item for item in rows]


def drop_future(rows, tick) -> list:
    rows = as_list(rows)
    if not is_int(tick):
        return rows.copy()
    kept = []
    for row in rows:
        fields = as_dict(row)
        occurred, done = fields.get("t"), fields.get("done")
        if is_int(occurred) and occurred > tick:
            continue
        if is_int(done) and done > tick:
            row = {key: value for key, value in fields.items() if key not in ("done", "part")}
        kept.append(row)
    return kept
