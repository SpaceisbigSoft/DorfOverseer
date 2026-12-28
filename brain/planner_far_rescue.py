"""(0.115) Somebody cut off on a cavern's floor away from the wells.

All logs of 0.109 to 0.114 together hold one such case (0.112, B's copy, Galena 257): the messenger, on the way to a mission.
Last seen on the stairs of well 18, then below its shaft, Kel crossed Cavern1 to the map's edge in some nine days and was home
again on 14 Limestone; meanwhile the player was told that the way up was gone. `travellers_out` says so instead.

`far_rescue` (off, on trial: caverns_far_rescue_on) is for one who is truly lost: well_rescue with far = true
(lua/ai-far-rescue.lua), a stair down beside a cavern well onto the ground he stands on, behind two barriers.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, abs_tick

__all__ = ["on_mission", "travellers_out", "far_rescue"]

WALK_DAYS = 28            # (0.119) ...unless he still gets on from look to look
OUT_DAYS = 10             # a traveller cut off longer than this is somebody lost like any other (ai-gates-save WAYFARER_DAYS)


def on_mission(s: dict) -> set:
    """The ids of those a mission still waits for (`missions.controllers[].waiting`)."""
    return {w["unit_id"] for c in _l(_d(s.get("missions")).get("controllers"))
            for w in _l(_d(c).get("waiting")) if isinstance(_d(w).get("unit_id"), int)}


def _got_on(s: dict, r: dict, memory) -> bool:
    """(0.119) He has got on since the last look, or within a day (armies, 6 to 9 Timber 257: the messenger, out for 11 days, 20 to 30
    tiles farther at each look, was told as lost for good; he came home from his mission)."""
    seen = getattr(memory, "world_seen", None)
    if not isinstance(seen, dict) or not all(isinstance(r.get(k), int) for k in ("x", "y", "z")):
        return False
    now, book = abs_tick(s), seen.setdefault("cave_walk", {})
    for k in [k for k, v in book.items() if not 0 <= now - v[3] < 28 * TICKS_PER_DAY]:
        del book[k]
    old = book.get(str(r.get("id")))
    if old and max(abs(old[0] - r["x"]), abs(old[1] - r["y"]), abs(old[2] - r["z"])) <= 3:
        return bool(old[4]) and now - old[3] < TICKS_PER_DAY
    book[str(r.get("id"))] = [r["x"], r["y"], r["z"], now, bool(old)]
    return bool(old)


def travellers_out(s: dict, rows: list, notes: list, where, memory=None) -> list:
    """The rows left: a mission's travellers are on their way to the map's edge, not lost."""
    ids = on_mission(s)
    going = [r for r in rows if (r.get("mission") is True or r.get("id") in ids) and int(r.get("out_days") or 0) < (WALK_DAYS if _got_on(s, r, memory) else OUT_DAYS)]
    if going:
        notes.append(f"{', '.join(where(r) for r in going[:4])}: on a mission, on the way to the map's edge through the caverns; "
                     "nothing is dug for them")
    return [r for r in rows if r not in going]


def far_rescue(s: dict, cfg: dict, rows: list, proposals: list, notes: list, where, days, memory=None, skip=()) -> list:
    """The rows left when the far rescue is off or has no way for them. skip: ids that are on a mission, not to be called back."""
    if cfg.get("caverns_on", True) is False or cfg.get("caverns_far_rescue_on") is not True:
        return rows
    run = _d(_d(s.get("well_safety")).get("far"))
    for d in _l(run.get("damaged")):                         # (0.118) guarded for good; another well may fetch them
        d = _d(d)
        notes.append(f"the lock beside cavern well {d.get('project_id')} lost both its hatches: the well's own door stays locked"
                     + (f", {d['inside']} citizen(s) behind it" if d.get("inside") else ""))
    if run.get("stage") and run["stage"] not in ("over", "damaged"):
        notes.append(f"{len(rows)} citizen(s) lost in the caverns: the way up by cavern well {run.get('project_id')} behind two "
                     f"barriers is at its step '{run['stage']}'" + (f" ({run['wait']})" if run.get("wait") else ""))
        return []
    after = float(cfg.get("caverns_far_after_days", 2)) * TICKS_PER_DAY
    due = [r for r in rows if r.get("cause") == "no_path" and int(r.get("out_ticks") or 0) >= after
           and all(isinstance(r.get(k), int) for k in ("x", "y", "z"))]
    from planner_water_facts import rescue_no_way
    # (one with no way is asked for again when they move; 0.119: the longest lost, had he none, kept everybody else down there)
    due = [r for r in due if memory is None or not rescue_no_way(memory, r, {})]
    if not due:
        return rows
    r = max(due, key=lambda q: int(q.get("out_ticks") or 0))
    proposals.append(Proposal("well_rescue", {"type": "well_rescue", "x": r["x"], "y": r["y"], "z": r["z"], "far": True,
                                              **({"skip": ids} if (ids := [i for i in skip if isinstance(i, int)]) else {})},
                              f"{where(r)} is lost in the caverns for {days([r])}, far from any well: a stair dug down onto that "
                              "ground beside a cavern well, a locked barrier at each end, one of them always shut, walled after", -1))
    return []
