"""Filter proposed levels against the fort's work budget."""

import planner_dig_budget as b


def _rule(s, ctx, proposals, notes):
    b.rule(s, ctx.memory, ctx.cfg, ctx.traits, proposals, notes)


def _note(s, memory, cfg):
    b.note_pace(s, memory, cfg)
    return []


FEATURE = {"name": "dig_budget", "config": dict(b.CONFIG), "rules": [("filter", _rule)], "note_cycle": _note}
