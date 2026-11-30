"""(fix148, B7 and B8) Two gate checks kept out of planner_gates (its names
and top-level code are pinned, tests/test_r7_d5.py):

- lever_serving: an unlinked AI gate lever that serves an entrance (the
  report's entrances.unlinked_levers) holds place_gate_lever, which the
  bridge would refuse; mechanisms ordered when the link waits on them.
- ground_refused_near: fortify's refusal for the ground (a stair up: walls
  and doors can't stand on it) filed under a spot near this one holds it."""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, queued


def lever_serving(s: dict, e: dict, free, proposals: list) -> bool:
    """(fix148 B7) Is an unlinked AI gate lever there for this entrance (the
    report's entrances.unlinked_levers, its `serves`)? The bridge refuses
    place_gate_lever while one is (lua/ai-gates.lua lever_waiting_for), and
    the brain's free levers leave out one with a job (its link waiting on
    mechanisms): B (30 Nov) asked for a new lever 7.5 times an hour. Then no
    new lever: mechanisms ordered when they are what the link waits for (2,
    the link's), nothing else (the lever is being built, or its link is)."""
    eid = e.get("id")
    for lv in _l(_d(s.get("entrances")).get("unlinked_levers")):
        if not (isinstance(lv, dict) and eid is not None and eid in _l(lv.get("serves"))):
            continue
        if lv.get("built") and isinstance(free, int) and free < 2 and not queued(s, {"mechanisms"}):
            proposals.append(Proposal("mechanisms", {"type": "work_order", "recipe": "mechanisms",
                                                     "amount": 2 - free},
                                      f"{2 - free} mechanism(s) to link the AI gate lever {lv.get('id')} "
                                      f"to the gate at the {e.get('kind')} entrance ({free} free)", 6,
                                      is_order=True))
        return True
    return False


GROUND_REFUSAL = "can't stand on"      # fortify's line_blocked: "the way in at xN yN is a stair up, which ..."


def ground_refused_near(s: dict, e: dict, memory, cfg: dict, now: int):
    """(fix148 B8) A fortify refusal for the ground itself (a stair up, a
    ramp: walls and doors can't stand on it) filed under an entrance spot
    near this one (3 tiles, same level) and still waiting: its reason, else
    None. The scan's first tile of a way in moves a tile as the map changes
    (B, 30 Nov: y129, then y128), and the moved spot was tried again at once,
    refused for the same stair."""
    from planner_retry_wait import retry_wait
    from planner_gates import _near_spot
    fails = _d(getattr(memory, "gate_failures", None))
    ticks = _d(getattr(memory, "gate_failure_ticks", None))
    for sp, why in fails.items():
        if ":" in str(sp) or GROUND_REFUSAL not in str(why):
            continue
        when = ticks.get(sp)
        if not (isinstance(when, int) and _near_spot(e, [sp])):
            continue
        if 0 <= now - when < retry_wait(s, memory, sp, cfg["gate_retry_ticks"]):
            return why
    return None
