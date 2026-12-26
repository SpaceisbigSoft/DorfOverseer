"""The muster: gather first, go together, only the armed (brain/planner_muster.py)."""
from __future__ import annotations

import planner_enough as enough
import planner_muster as mu
from planner_core import MULTI_PER_CYCLE

MULTI_PER_CYCLE.add("muster")          # one order a squad


def _filter(s, ctx, proposals, notes):
    enough.trim(s, ctx.memory, ctx.cfg, proposals, notes)                # (0.114) one or two enemies: not the whole army
    mu.muster_filter(s, ctx.memory, ctx.cfg, proposals, notes)
    mu.march.guard_rule(s, ctx.memory, ctx.cfg, proposals, notes)        # (0.113) who keeps which gate meanwhile
    from planner_military_few import bare_last
    bare_last(s, ctx.memory, ctx.cfg, proposals, notes)       # (0.109) before the safety's: a berserk dwarf's hunters stay


FEATURE = {
    "name": "muster",
    "config": {**mu.CONFIG, **enough.CONFIG},
    "rules": [("filter", _filter)],
    "note_cycle": mu.note_cycle,
    "classes": {"muster": "defence", "muster_stay": "defence", "muster_call": "defence", "muster_march": "defence"},
    "sections": {"muster": {}},
    "words": {"muster_stay": "keep a squad's unarmed soldiers inside", "muster_call": "call in the soldiers outside alone",
              "muster_march": "the squads sent out gather at the gate and go as one"},
    "themes": {"muster": "defence"},
    "emergency": ["muster"],
    "no_cooldown": ["muster"],
    "limit_exempt": ["muster"],
}
