"""Register quiet digging and bedroom furnishing rules."""

import planner_quiet_beds as q


def _rule(s, ctx, proposals, notes):
    q.rule(s, ctx.memory, ctx.cfg, ctx.traits, proposals, notes)


def _note(s, memory, cfg):
    q.let_ask_again(s, memory)
    return []


FEATURE = {"name": "quiet_beds", "config": dict(q.CONFIG), "rules": [("filter", _rule)], "note_cycle": _note}
