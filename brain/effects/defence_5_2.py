"""(0.110 5.2) A refuge that holds."""

from effects._defence import further, is_, standing, works

PACKAGE = "5.2"
SWITCH = "defence_refuge_on"
TITLE = "A refuge that holds"


def picked(before, now, action, result):
    ws = works(now, "refuge")
    return None if ws is None else bool(ws) and ws[0].get("in_use") is True


def everybody_in(before, now, action, result):
    ws = works(now, "refuge")
    if not ws or not isinstance(ws[0].get("inside"), int) or not isinstance(ws[0].get("hiders"), int):
        return None
    if ws[0]["hiders"] <= 0:
        return None                      # (chosen in peace: nobody hides yet)
    return ws[0]["inside"] >= 0.9 * ws[0]["hiders"]


def _is_pick(action, result):
    return isinstance(action, dict) and action.get("refuge") is True and isinstance(result, dict) and result.get("ok") is True


def stocked(r):
    """Days of drink for those who hide (2 a head and season week is what a dwarf takes: 4 a head is wanted)."""
    ws = works(r, "refuge")
    if not ws or not isinstance(ws[0].get("drink"), int) or not ws[0].get("hiders"):
        return None
    return round(ws[0]["drink"] / ws[0]["hiders"], 1)


def lasts(r):
    """(0.112) Days its drink and meals last those who hide: one drinks every 21 days (25,000 ticks) and eats every 42.
    The longest alarm of six years in four forts stood 29 days."""
    ws = works(r, "refuge")
    if not ws or not ws[0].get("hiders") or not all(isinstance(ws[0].get(k), int) for k in ("drink", "meals")):
        return None
    return round(min(ws[0]["drink"] * 21, ws[0]["meals"] * 42) / ws[0]["hiders"])


def shut_for_nothing(r):
    """1 while its bridge is up with no danger on the map."""
    ws = works(r, "refuge")
    o = r.get("others_on_map") if isinstance(r, dict) else None
    if not ws or not isinstance(o, dict) or not isinstance(o.get("threats"), (list, dict)):
        return None
    return int(ws[0].get("up") is True and not o["threats"])


def _stores(r):
    """(0.114) The refuge's piles as lua/ai-store-watch.lua keeps their books; None where the report has none."""
    d = r.get("defence") if isinstance(r, dict) else None
    st = d.get("stores") if isinstance(d, dict) else None
    rows = st.get("rows") if isinstance(st, dict) else None
    out = [x for x in rows if isinstance(x, dict) and str(x.get("pile")).startswith("AI refuge")] if isinstance(rows, list) else []
    return out or None


def _sum(r, part, key):
    rows = _stores(r)
    if rows is None:
        return None
    vals = [x[part].get(key) for x in rows if isinstance(x.get(part), dict)]
    return sum(v for v in vals if isinstance(v, int)) if vals else None


def _books_read(r) -> bool:
    d = r.get("defence") if isinstance(r, dict) else None
    st = d.get("stores") if isinstance(d, dict) else None
    return isinstance(st, dict) and isinstance(st.get("rows"), (list, dict))         # (Lua's empty list may come as {})


def load_came(before, now, action, result):
    """The count is the pile's whole life's: books unread before the order say nothing; books with no such pile yet, none came."""
    was, got = _sum(before, "total", "arrived"), _sum(now, "total", "arrived")
    if got is None or was is None and not _books_read(before):
        return None
    return got > (was or 0)


def came_share(r):
    """Of a hundred ordered loads whose end is known, those that came."""
    came = _sum(r, "total", "arrived")
    if came is None:
        return None
    lost = sum(n for x in _stores(r) if isinstance(x.get("total"), dict) and isinstance(x["total"].get("lost"), dict)
               for n in x["total"]["lost"].values() if isinstance(n, int))
    return round(100 * came / (came + lost)) if came + lost else None


def carried_off(r):
    """Units that left the refuge's piles on the last whole day by any way but a mouth."""
    rows = _stores(r)
    days = [x["last"] for x in rows or [] if isinstance(x.get("last"), dict)]
    if not days:
        return None
    return sum(n for d in days if isinstance(d.get("out"), dict) for k, n in d["out"].items() if k not in ("drunk", "eaten") and isinstance(n, int))


def _fed(action, result):
    return (isinstance(action, dict) and action.get("kind") == "refuge" and isinstance(result, dict) and result.get("ok") is True
            and result.get("stage") == "feed" and (result.get("made") or 0) > 0)


EFFECTS = [
    {"action": "defence_work", "when": is_("refuge"), "what": "the refuge is a step further", "within_days": 28, "check": further, "class": "defence"},
    {"action": "shelter_pick", "when": _is_pick, "what": "the refuge is the shelter", "within_days": 1, "check": picked, "class": "survival", "hold_days": 0},
    {"action": "shelter_pick", "when": _is_pick, "what": "nine of ten who hide are in the refuge", "within_days": 1, "check": everybody_in, "class": "survival", "hold_days": 0},
    {"action": "defence_work", "when": _fed, "what": "a load ordered for the refuge has come", "within_days": 3, "check": load_came, "class": "defence"},
]
MEASURES = [
    {"name": "refuges that stand", "read": standing("refuge"), "good": ">= 1"},
    {"name": "drink in the refuge a head", "read": stocked, "good": ">= 2"},
    {"name": "days the refuge's stock lasts", "read": lasts, "good": ">= 42"},
    {"name": "the refuge shut with no danger on the map", "read": shut_for_nothing, "good": "<= 0", "over": "max"},
    {"name": "loads ordered for the refuge that came, of a hundred", "read": came_share, "good": ">= 80"},
    {"name": "units carried off out of the refuge in a day", "read": carried_off, "good": "<= 0", "over": "max"},
]
DONE = "in ten dangers, everybody who hides is inside the refuge nine times, and its bridge is down within a day after each"
