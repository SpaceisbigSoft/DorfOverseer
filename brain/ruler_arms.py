"""The ruler's two free arms, beside the model: they answer a council without a call.

    scripted(book, menu, decrees, now, cfg, needs)   # the cheapest row of the need left unmet longest
    frozen(book, menu, decrees, now, cfg, needs)     # the founding's plan, step by step

Both give the same answer check_council() gives, so all three arms run on the same code after it.
`needs` is {row id: tick since when it stands unmet on the menu} (brain/ruler_loop.py keeps it).
"""

from __future__ import annotations

import zlib

import ruler_lease as lease

__all__ = ["cost", "feasible", "scripted", "frozen", "founding"]

NEED_STEP = 28 * lease.DAY         # needs unmet about as long (within a month) count as equal: the cheaper goes first
DECREE_GAP = 60 * lease.DAY
NAMES = ("Patience", "Embers", "the First Pick", "Quiet Stone", "Long Winters", "the Open Hand",
         "Good Beer", "the Seven", "Old Debts", "the Deep Road", "Lanterns", "Even Weights")
DANGERS = ("hides", "holds", "baits", "duels")


def _n(v) -> float:
    return v if type(v) in (int, float) and v == v and 0 <= v < 1e12 else 0


def _dict(v) -> dict:
    return v if isinstance(v, dict) else {}


def _list(v) -> list:
    return v if isinstance(v, list) else []


def cost(row) -> float:
    """One number for a row's price: hands first, then what it uses up, then how long it takes.
    A price that isn't there counts as the dearest hands: unknown is never cheap."""
    c = _dict(_dict(row).get("cost"))
    labour = _n(c.get("labour")) or 5
    return labour * 10 + (_n(c.get("stone")) + _n(c.get("wood"))) / 20 + _n(c.get("days")) / 20


def feasible(book, menu, now, cfg) -> list[dict]:
    """The rows that could open if no lease were in the way."""
    free = dict(book, leases=[])
    out, seen = [], set()
    for row in _list(menu):
        if isinstance(row, dict) and lease.can_open(free, row, now, cfg)[0] and row["id"] not in seen:
            seen.add(row["id"])
            out.append(row)
    return out


def _plan(book) -> list[str]:
    plan = book.get("plan") or _dict(book.get("charter")).get("plan")
    return [k for k in _list(plan) if isinstance(k, str)]


def _params(row) -> dict:
    """The first value offered for each parameter."""
    return {k: v[0] for k, v in _dict(row.get("params")).items() if isinstance(k, str) and isinstance(v, list) and v}


def _item(row, why: str) -> dict:
    return {"row": row["id"], "name": str(row.get("title") or row["kind"])[:40], "why": why[:120],
            "params": _params(row)}


def _name(key: str) -> str:
    return "Hall of " + NAMES[zlib.crc32(key.encode()) % len(NAMES)]


def _decrees(book, rows, now) -> list[dict]:
    """One small decree now and then, none twice."""
    had = _list(book.get("decrees"))
    if any(type(d.get("at")) is int and 0 <= now - d["at"] < DECREE_GAP for d in had):
        return []
    ids = {d.get("id") for d in had}
    for r in _list(rows):
        rid, params = _dict(r).get("id"), _dict(r).get("params")
        if not isinstance(rid, str) or rid in ids:
            continue
        if params == "name":
            return [{"id": rid, "param": _name(rid)}]
        if isinstance(params, list) and params:
            return [{"id": rid, "param": params[0]}]
    return []


def _answer(book, agenda, decrees, now, line="") -> dict:
    return {"agenda": agenda, "stance": _dict(book.get("charter")).get("stance"),
            "decrees": _decrees(book, decrees, now), "close": [], "line": line, "wish": ""}


def scripted(book, menu, decrees, now, cfg, needs=None) -> dict:
    needs, plan = _dict(needs), _plan(book)

    def key(row):
        since = needs.get(row["id"])
        age = max(0, now - since) if type(since) is int else 0
        kind = plan.index(row["kind"]) if row["kind"] in plan else len(plan)
        return -(age // NEED_STEP), cost(row), kind, row["id"]
    rows = sorted(feasible(book, menu, now, cfg), key=key)
    if not rows:
        return _answer(book, [], decrees, now)
    row = rows[0]
    since = needs.get(row["id"])
    days = (now - since) // lease.DAY if type(since) is int and since <= now else 0
    why = str(row.get("why_now") or "") or "the cheapest work open to the fort"
    return _answer(book, [_item(row, f"{why} (wanting for {days} days)" if days >= 28 else why)], decrees, now)


def frozen(book, menu, decrees, now, cfg, needs=None) -> dict:
    """The plan's kinds in order; a kind already tried comes round again only after the others."""
    plan, counts = _plan(book), _dict(book.get("counts"))
    steps = []
    for i, kind in enumerate(plan):
        tried = counts.get(kind)
        tried = tried[0] if isinstance(tried, list) and tried and type(tried[0]) is int else 0
        often = plan.count(kind)                          # how many times this very step has had its turn
        steps.append((max(0, tried - plan[:i].count(kind) + often - 1) // often, i, kind))
    rows = sorted(feasible(book, menu, now, cfg), key=lambda r: (cost(r), r["id"]))
    agenda, taken = [], set()
    for _round, i, kind in sorted(steps):
        row = next((r for r in rows if r["kind"] == kind and r["id"] not in taken), None)
        if row is not None and len(agenda) < 3:
            taken.add(row["id"])
            agenda.append(_item(row, f"step {i + 1} of the plan made at the founding"))
    return _answer(book, agenda, decrees, now)


def founding(facts, run: str) -> dict:
    """A plain charter without a call, the same each time for the same run: for the scripted arm, and
    for a fort whose founding call never came through."""
    from ruler_turn import STANCES, TABOOS, _founding_choices
    choices = _founding_choices(facts)
    seed = zlib.crc32(str(run).encode())

    def pick(values, turn):
        return values[(seed >> turn) % len(values)] if values else None
    kinds = list(dict.fromkeys(choices["plan"]))
    at = seed % len(kinds) if kinds else 0
    return {"ambition": ["a fort that finishes what it begins"], "obsession": "finished work",
            "taboo": pick(TABOOS, 3), "danger": pick(DANGERS, 5),
            "grammar": {k: v for k in ("shape", "stone", "motif") if (v := pick(choices[k], 7))},
            "voice": "few words, plainly said", "stance": pick(STANCES, 9), "plan": (kinds[at:] + kinds[:at])[:8]}
