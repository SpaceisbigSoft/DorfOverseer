"""Feature `idle` (0.110 3.10): the pairs of rules that undo each other wait out a gap (planner_flips.py), and a rule
that stays silent while its occasion is there is named (planner_waits.py: the table of the rules that never acted).
Its game side (lua/ai-feat-idle.lua, lua/ai-action-book.lua) counts what came of the writes and what is set to and fro
(section action_book). The switch of 4.8 is core: bridge_safety's safety_honest_bridge_on."""

from __future__ import annotations

CONFIG = {
    "idle_on": True,                  # the whole file (package 3.10)
    "idle_flips_on": True,            # an object set to and fro waits 28 days for its next change (never defence or an emergency)
    "idle_loops_on": True,            # (0.111) the same ask with nothing come of it rests, longer each time, till the facts change (planner_loop_rests)
    "idle_known_on": True,            # (0.112) what the report says the game would refuse isn't asked (planner_known)
    "idle_waits_on": True,            # a rule silent for days while its occasion is there is named in the notes
}


def _flips(s, ctx, proposals, notes) -> None:
    from planner_flips import hold_rule
    hold_rule(s, ctx, proposals, notes)


def _waits(s, ctx, proposals, notes) -> None:
    from planner_waits import watch_rule
    watch_rule(s, ctx, proposals, notes)


def _loops(s, ctx, proposals, notes) -> None:
    from planner_loop_rests import hold_rule
    hold_rule(s, ctx, proposals, notes)


def _known(s, ctx, proposals, notes) -> None:
    from planner_known import known_rule
    known_rule(s, ctx, proposals, notes)


def _record(action, reply, memory, now) -> None:
    from planner_loop_rests import record
    record(action, reply, memory, now)
    from planner_unforbid import record as unforbid_record
    unforbid_record(action, reply, memory, now)


FEATURE = {
    "name": "idle",
    "config": CONFIG,
    "rules": [("filter", _waits), ("filter", _flips), ("filter", _loops), ("filter", _known)],
    "record": _record,
    "sections": {"action_book": {}, "known": {}},
}
