"""(0.110) What the package 3.7 of the lane stores promises (read by the effect ledger)."""

from __future__ import annotations


def _at(r, *keys):
    for k in keys:
        r = r.get(k) if isinstance(r, dict) else None
    return r


def _num_at(r, *keys):
    v = _at(r, *keys)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _season(r):
    s = _at(r, "farms", "season")
    return ("spring", "summer", "autumn", "winter").index(s) if s in ("spring", "summer", "autumn", "winter") else None


def growing(r):
    """Tiles that hold a crop this season."""
    i, plots = _season(r), _at(r, "farms", "plot_list")
    if i is None or not isinstance(plots, list):
        return None
    return sum(p.get("tiles") or 0 for p in plots if isinstance(p, dict) and len(p.get("crops") or []) > i and p["crops"][i])


def growing_a_dwarf(r):
    t, n = growing(r), _num_at(r, "dwarves", "total")
    return round(t / n, 2) if t is not None and n else None


def drink_share(r):
    by = _at(r, "supplies", "drink_by_kind")
    v = [x for x in by.values() if isinstance(x, (int, float))] if isinstance(by, dict) else []
    return round(100 * max(v) / sum(v)) if sum(v) > 0 else None


def planted(before, now, action, result):
    """A crop of the plan stands on a plot; for a thirsty fort one of those a still can use."""
    i, plots = _season(now), _at(now, "farms", "plot_list")
    if i is None or not isinstance(plots, list):
        return None
    want = (action.get("plan") or {}).get(_at(now, "farms", "season")) or []
    if not want:
        return None
    have = {p["crops"][i] for p in plots if isinstance(p, dict) and len(p.get("crops") or []) > i}
    first = [k for k, _ in want if k in (action.get("first") or [])]
    return any(k in have for k in first or [k for k, _ in want])


PACKAGE = "3.7"
SWITCH = "stores_fields_on"
TITLE = "Fields by need, drinks of several kinds"
EFFECTS = [{"action": "stores_fields", "what": "a crop of the plan stands on the plots", "within_days": 3, "check": planted}]
MEASURES = [{"name": "tiles growing a dwarf", "read": growing_a_dwarf, "good": "<= 1.8"},
            {"name": "percent of the drink of one kind", "read": drink_share, "good": "<= 60"}]
DONE = "tiles in crop within 125% of the target for five years; no drink over 60% of the store from year 3"
