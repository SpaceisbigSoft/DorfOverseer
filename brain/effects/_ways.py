"""Small readers for the checks of brain/effects: a way into a report, None wherever it ends."""

from __future__ import annotations


def at(report, way: str):
    """at(s, "military.gear.held.armed"); None when any of it is missing."""
    v = report
    for k in way.split("."):
        if not isinstance(v, dict):
            return None
        v = v.get(k)
    return v


def num(report, way: str):
    v = at(report, way)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def rows(report, way: str):
    """The list there, its dicts only; None when there is no list."""
    v = at(report, way)
    return [] if v == {} else [r for r in v if isinstance(r, dict)] if isinstance(v, list) else None


def book(v):
    """A map of the report, else None. An empty one comes as []: DFHack writes every empty Lua table so (0.113: 6,000
    of them in 22 reports of real forts), and "nobody is wanted for anything" was read as "the report has no word"."""
    return {} if v == [] else v if isinstance(v, dict) else None


def row(report, way: str, key: str, value):
    """The first row with row[key] == value; {} when the list is there without it, None without the list."""
    rs = rows(report, way)
    return None if rs is None else next((r for r in rs if r.get(key) == value), {})


def count(report, way: str):
    """(0.118) A count in a book of counts, "buildings.other.Well": the bridge leaves out what there is none of, so a fort
    without a well has no such line, and "another well stands" was unknown for each first one. No book: None."""
    v = num(report, way)
    return 0 if v is None and book(at(report, way.rpartition(".")[0])) is not None else v


def up(way: str, enough: str | None = None, counts: bool = False):
    """A check: the number there rose since the order (or is as high as the one at `enough`). `counts`: a line not there is 0."""
    read = count if counts else num

    def check(before, now, action, result):
        a, b, top = read(before, way), read(now, way), num(now, enough) if enough else None
        if b is None:
            return None
        if top is not None and b >= top:
            return True
        return None if a is None else b > a
    return check


def down(way: str):
    """A check: the number there fell since the order, or is 0."""
    def check(before, now, action, result):
        a, b = num(before, way), num(now, way)
        return None if b is None else True if b == 0 else None if a is None else b < a
    return check


def share(part: str, whole: str):
    """A measure: percent of `part` in `whole` (None when the whole is 0 or missing)."""
    def read(report):
        a, b = num(report, part), num(report, whole)
        return None if a is None or not b else round(100.0 * a / b, 1)
    return read


HERD_ORDERS = ("shear_creature", "milk_creature")       # they wait for an animal that is ready


def no_goods(report, q: dict | None, order_id) -> bool:
    """(0.119) This order waits, or was taken off, for want of an animal or a material: that nobody was at it says nothing of the hands.
    The night of 28 Dec: 41 of 178 "never" of work_order were milk and wool, 15 quicklime the kiln never had stone for."""
    if q is None:
        return order_id in (since(report, "wanting") or ())
    return q.get("recipe") in HERD_ORDERS and not at(q, "jobs.working")


def since(report, kind: str):
    """(0.111) What the AI itself did after the order (effect_ledger._since): "cancelled" order ids, "reset" units, the
    number of bodies that "crumbled". Empty where nothing says so."""
    v = at(report, "_since")
    return (v or {}).get(kind) or (0 if kind == "crumbled" else set())
