"""(0.112) What the squads' names (package 7.4) are seen to do."""

PACKAGE = "7.4"
SWITCH = "saga_squad_names_on"
TITLE = "Squads with names of their own"


def _squads(r):
    m = r.get("military") if isinstance(r, dict) else None
    q = m.get("squads") if isinstance(m, dict) else None
    return [x for x in q if isinstance(x, dict)] if isinstance(q, list) else None


def bare(r):
    rows = _squads(r)
    return None if rows is None else sum(1 for q in rows if q.get("name") == "" and (q.get("members") or 0) > 0 and not q.get("training"))


EFFECTS = []      # (that the squad shows the name is ruler_honest.py's promise: one action, one promise)
MEASURES = [{"name": "squads with no name", "read": bare, "good": "0", "over": "last"}]
DONE = "every squad of the fort has a name nobody else in it has"
