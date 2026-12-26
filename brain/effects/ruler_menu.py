"""0.110 8.6: a landmark and missions on the ruler's menu (brain/ruler_offers.py)."""

PACKAGE = "8.6"
SWITCH = "ruler_menu_on"
TITLE = "The ruler's bigger menu: what the forts have done before"


def _list(report):
    d = report.get("landmarks") if isinstance(report, dict) else None
    rows = d.get("list") if isinstance(d, dict) else None
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else None


def _stands(before, now, action, result):
    """His landmark: built. Another's drawing is not judged."""
    if action.get("ruler") is not True or not isinstance(result, dict):
        return None
    rows, ident = _list(now), result.get("landmark_id")
    if rows is None or ident is None:
        return None
    r = next((r for r in rows if r.get("id") == ident), None)
    return None if r is None else r.get("status") in ("built", "done") or bool(r.get("done"))


def _built(report):
    rows = _list(report)
    return None if rows is None else sum(r.get("status") in ("built", "done") or bool(r.get("done")) for r in rows)


EFFECTS = [{"action": "build_blueprint", "what": "the ruler's landmark stands", "within_days": 260, "check": _stands,
            "when": lambda a, r: a.get("ruler") is True}]
MEASURES = [{"name": "landmarks built", "read": _built, "good": "one more for each lease"}]
DONE = "leases of three kinds none has finished yet (a landmark, a renewal, the great hall; a far trip where the map has one) end 'met' " \
       "by the ruler's own steps, in two forts (journal: kind ruler, what closed, id great:landmark, work:renewal, hall:dining, did 1 or more)"
