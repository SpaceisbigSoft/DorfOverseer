"""How long a soldier waits to be dressed (0.112, 3.2: "a new soldier dressed in 56 days").

One queue of bare places a kind, from the counts of a report (places, pieces worn): a place that comes to be bare
joins at the back, a piece put on takes the one that waited longest out, with its days. "whole" is the soldier with
all seven kinds on, by the emptiest kind. Read by planner_armoury (live) and tools/dress_ledger.py (old journals).
"""

from __future__ import annotations

KINDS = ("weapons", "body", "helms", "shields", "boots", "gloves", "pants")
KEEP = 30            # the last so many dressed
GOAL = 56


def step(queue: list, done: list, bare: int, now: float, gone: int = 0) -> None:
    """`bare` places stand without the piece now: the queue follows. `gone`: so many places fewer than at the last look (dead,
    out of the squad): nobody was dressed there, and the newest waits go, as nobody can tell whose they were."""
    queue[:] = [t for t in queue if t <= now]            # (an older save loaded)
    del queue[len(queue) - min(max(0, gone), max(0, len(queue) - max(0, bare))):]
    while len(queue) > max(0, bare):
        done.append(round(now - queue.pop(0), 1))
    queue.extend([now] * (max(0, bare) - len(queue)))
    del done[:-KEEP]


def trim(book: dict) -> dict:
    """A book out of a save, whatever is in it."""
    out = {}
    for k, b in book.items():
        if k in (*KINDS, "whole") and isinstance(b, dict) and all(isinstance(b.get(x), list) for x in ("q", "done")):
            out[k] = {x: [v for v in b[x] if isinstance(v, (int, float)) and not isinstance(v, bool)] for x in ("q", "done")}
    if isinstance(book.get("places"), int):
        out["places"] = book["places"]
    return out


def middle(rows: list):
    rows = sorted(rows)
    return rows[len(rows) // 2] if rows else None


def note(book: dict, places: int, worn: dict, now: float) -> dict:
    """`worn`: {kind: how many wear or hold it}; the kinds not read are left out. -> what the report shows."""
    seen = {k: max(0, places - v) for k, v in worn.items() if k in KINDS and isinstance(v, int) and not isinstance(v, bool)}
    if len(seen) == len(KINDS):
        seen["whole"] = max(seen.values())
    was, book["places"] = book.get("places"), places
    gone = max(0, was - places) if isinstance(was, int) else 0
    for kind, bare in seen.items():
        b = book.setdefault(kind, {"q": [], "done": []})
        step(b["q"], b["done"], bare, now, gone)
    w = book.get("whole") or {"q": [], "done": []}
    out = {"waiting": len(w["q"]), "oldest": round(now - w["q"][0], 1) if w["q"] else 0,
           "over": sum(now - t > GOAL for t in w["q"]), "days": middle(w["done"]), "dressed": len(w["done"])}
    out["kinds"] = {k: middle(book[k]["done"]) for k in KINDS if k in book and book[k]["done"]}
    return out
