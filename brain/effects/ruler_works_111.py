"""0.111 4.6/8.6: works that get finished (last pieces, a hall and an order side by side, the plan's great hall)."""

PACKAGE = "4.6"
SWITCH = "ruler_beside_on"
TITLE = "The ruler's works get finished"


def _halls(report):
    p = report.get("projects") if isinstance(report, dict) else None
    rows = p.get("ruler_halls") if isinstance(p, dict) else None
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else None


def _great(before, now, action, result):
    """The great hall he began: whole. Every other start is not judged."""
    rows, ident = _halls(now), (result or {}).get("project_id") if isinstance(result, dict) else None
    if rows is None or ident is None:
        return None
    r = next((r for r in rows if r.get("id") == ident), None)
    if r is None or not isinstance(r.get("placed"), int):
        return None
    return r.get("phase") != "furnish" and 0 < r["placed"] <= (r.get("done") or 0)


def _whole(report):
    rows = _halls(report)
    return None if rows is None else sum(r.get("phase") != "furnish" and 0 < (r.get("placed") or 0) <= (r.get("done") or 0) for r in rows)


EFFECTS = [{"action": "start_project", "what": "the great hall stands whole", "within_days": 160, "check": _great,
            "when": lambda a, r: a.get("ruler") is True and a.get("set_piece") == "great hall"}]
MEASURES = [{"name": "the ruler's halls that stand whole", "read": _whole, "good": "one more every season or two"}]
DONE = "two works of the ruler's end 'met' by his own steps in one season of a grown fort (journal: kind ruler, what closed, did 1 or more), " \
       "one of them a hall, one an order, a renewal or missions"
