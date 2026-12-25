"""What the defence's effect files read (0.110 3.8, 5.2 to 5.5): pure, None where the report does not tell."""

from __future__ import annotations


def section(r):
    d = r.get("defence") if isinstance(r, dict) else None
    return d if isinstance(d, dict) and "error" not in d and "works" in d else None


def works(r, kind):
    d = section(r)
    if d is None:
        return None
    return [w for w in (d["works"] if isinstance(d["works"], list) else []) if isinstance(w, dict) and w.get("kind") == kind]


def mine(r, action):
    """The work this action is about; {} while there is none, None unread."""
    ws = works(r, action.get("kind"))
    if ws is None:
        return None
    if action.get("kind") == "refuge":
        return ws[0] if ws else {}
    return next((w for w in ws if w.get("spot") == action.get("spot")), {})


def is_(kind):
    """`when`: the answers of this kind's steps that ordered something."""
    return lambda action, result: (isinstance(action, dict) and action.get("kind") == kind and isinstance(result, dict)
                                   and result.get("ok") is True and result.get("stage") in ("dig", "build", "link"))


STAGES = ("dig", "build", "link", "done")


def further(before, now, action, result):
    """A step on: another stage, fewer pieces missing, or it stands."""
    n = mine(now, action)
    if n is None:
        return None
    if n.get("state") == "ready":
        return True
    b = mine(before, action)
    if b is None or not n:
        return None if b is None else False
    was = result.get("stage") if isinstance(result, dict) else None
    if was in STAGES and n.get("stage") in STAGES and STAGES.index(n["stage"]) > STAGES.index(was):
        return True
    return was == "build" and (n.get("wants") != result.get("what") or n.get("stage") != "build")


def standing(kind):
    def read(r):
        ws = works(r, kind)
        return None if ws is None else sum(1 for w in ws if w.get("state") == "ready")
    return read
