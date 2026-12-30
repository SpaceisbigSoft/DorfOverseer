"""Register the ore budget filter and its action recorder."""

from __future__ import annotations

import planner_ore_budget as b
from planner_ore_budget import CONFIG


def _rule(s, ctx, proposals, notes):
    try:
        b.rule(s, ctx.memory, ctx.cfg, proposals, notes)
    except Exception:
        return


def record(action, reply, memory, now):
    try:
        b.record(action, reply, memory, now)
    except Exception:
        return


FEATURE = {"name": "ore_budget", "config": dict(CONFIG), "rules": [("filter", _rule)], "record": record}
