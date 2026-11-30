"""(0.105.148 B3, B6) planner_entrance_spots: an entrance keyed by its spot.

The bridge's entrance ids are list places (lua/ai-gates-scan.lua
find_entrances), and a scan could number them anew: one gate's traps were
refused under ids 1, 2 and 3, its wings and lever under 4, 1 and 2, and each
back-off began again. Every action on an entrance is given the entrance's
spot ("x,y,z", its first tile in map order, as the scan reports it) when
select() takes it up; the bridge runs it on the entrance at that spot
(ai-bridge.lua run_action), and the refusal key (planner_core_refusals
refusal_key), the ledger (planner_attempts attempt_text) and the outcome
books (planner_core_outcomes) use the spot carried, not the id looked up
after the answer.

(B6) A search the bridge carries on from call to call (`searching` in its
answer: the siege or mood workshop's room search, lua/ai-siege.lua
shop_spot_anywhere) is asked again after SEARCHING_WAIT_DAYS with no
back-off, SEARCHING_TRIES times in a row; then it counts as a refusal.
"""

from __future__ import annotations
from digest import _d, _l

__all__ = ["SEARCHING_TRIES", "SEARCHING_WAIT_DAYS", "entrance_spot_of", "_action_spot", "stamp_entrance_spots"]

SEARCHING_TRIES = 24
SEARCHING_WAIT_DAYS = 1


def entrance_spot_of(state: dict, entrance_id) -> str | None:
    """The spot of the entrance with this id in this state ("x,y,z"), or None."""
    if isinstance(entrance_id, bool) or not isinstance(entrance_id, int):
        return None
    for e in _l(_d(_d(state).get("entrances")).get("entrances")):
        if isinstance(e, dict) and e.get("id") == entrance_id:
            if all(isinstance(e.get(c), int) and not isinstance(e.get(c), bool) for c in ("x", "y", "z")):
                return f"{e['x']},{e['y']},{e['z']}"
            return None
    return None


def _action_spot(state: dict, a: dict) -> str | None:
    """The spot of the entrance an action was planned for: the one it carries
    (entrance_spot), else the one its id names in this state (an action from
    before 0.105.148, or with no entrances read)."""
    sp = _d(a).get("entrance_spot")
    if isinstance(sp, str) and sp:
        return sp
    from planner_core_outcomes import _entrance_spot
    return _entrance_spot(state, _d(a).get("entrance_id"))


def stamp_entrance_spots(state: dict, proposals: list) -> None:
    """Every proposed action on an entrance (an int entrance_id) is given the
    entrance's spot, once (one stamped already is left as it is)."""
    for p in proposals or []:
        a = getattr(p, "action", None)
        if not isinstance(a, dict) or "entrance_spot" in a:
            continue
        sp = entrance_spot_of(state, a.get("entrance_id"))
        if sp:
            a["entrance_spot"] = sp
