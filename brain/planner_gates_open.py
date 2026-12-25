"""planner_gates_open: what lua/ai-feat-gates.lua reports about the gates
opened for citizens shut out, read by the stranded and way-out rules
(planner_gates_stuck, planner_way_out) and the feature (features/f_gates).

- with_spot: an action on an entrance names its spot as well as its number
  (the numbers are list places a scan gives anew); the game refuses it with
  "entrance moved" when no entrance is there any more;
- cure_failed: the split watch pulled the piece shut and open again several
  times and its two sides are still two walk groups: on to taking it down;
- up_tree / tree_notes: a citizen up a tree has "no way in" that no stair
  cures: said as such, and the tree is felled (features/f_gates).

With `gates_on` off (or a report without these fields) nothing changes."""

from __future__ import annotations

from digest import _d

__all__ = ["with_spot", "cure_failed", "up_tree", "off_ground", "tree_notes", "middle_of"]


def _on(cfg: dict) -> bool:
    return _d(cfg).get("gates_on", True) is not False


def with_spot(act: dict, e: dict, cfg: dict) -> dict:
    """The action with entrance e's spot ("x,y,z", as the scan reports it)."""
    e = _d(e)
    if _on(cfg) and all(isinstance(e.get(c), int) and not isinstance(e.get(c), bool) for c in ("x", "y", "z")):
        act["entrance_spot"] = f"{e['x']},{e['y']},{e['z']}"
    return act


def cure_failed(pc: dict, cfg: dict) -> bool:
    return _on(cfg) and _d(_d(pc).get("cure")).get("how") == "gave_up"


def up_tree(r: dict, cfg: dict) -> bool:
    return (_on(cfg) and _d(cfg).get("gates_tree_on", True) is not False
            and _d(_d(r).get("perch")).get("kind") == "tree")


def off_ground(r: dict, cfg: dict) -> bool:
    """(0.109.1) On no walkable ground (walk group 0: in the air, a tree, deep water):
    the game refuses every stair there ("nobody can stand at ..."), 100 times in one
    night over four forts."""
    return _on(cfg) and _d(r).get("group") == 0


def tree_notes(rows: list, notes: list, cfg: dict, where, days) -> list:
    """The rows not up a tree; the others said with what the AI does."""
    up = [r for r in rows if up_tree(r, cfg)]
    if up:
        n = int(_d(cfg).get("gates_tree_days", 2))
        notes.append(f"{len(up)} citizen(s) up a tree for {days(up)} and can't walk down: "
                     f"{', '.join(where(r) for r in up[:3])}: no stair helps them; the AI has the tree felled once "
                     f"they've been up {n} day(s), with no enemy about")
    return [r for r in rows if not up_tree(r, cfg)]


def middle_of(rows: list) -> tuple[int, int, int]:
    """(0.110 4.8) The spot of the one who stands nearest the middle of them. The medians of x, y and z were taken
    apart, so with two or more it could be a tile nobody stands on (rock, air), and the stair was refused."""
    import statistics
    from bridge_safety import on
    mid = [int(statistics.median_low([r[k] for r in rows])) for k in ("x", "y", "z")]
    if not on("safety_honest_bridge_on"):
        return mid[0], mid[1], mid[2]
    # (a level counts for more than a tile: the stair starts on the level it is given)
    r = min(rows, key=lambda r: (max(abs(r["x"] - mid[0]), abs(r["y"] - mid[1])) + 5 * abs(r["z"] - mid[2]), r["x"], r["y"], r["z"]))
    return int(r["x"]), int(r["y"]), int(r["z"])
