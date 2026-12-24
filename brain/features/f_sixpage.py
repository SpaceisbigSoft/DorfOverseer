"""The six-fort page's feeder: what this fort is thinking, written each cycle to
logs/thinking.json (brain/thinking.py) for brain/watch_page.py. Watches only: no
proposal is added, changed or taken out, and nothing is kept in the save."""

from __future__ import annotations

import thinking


def watch_plan(s, ctx, proposals, notes):
    """The filter stage sees the plan at its end; the list is left exactly as it is."""
    thinking.note_plan(s, ctx.memory, proposals, ctx.now)


def record(action, reply, memory, now):
    thinking.note_did(action, reply, now)


def journal(s, memory):
    """The next cycle's start: last cycle's plan and answers with this report's numbers."""
    try:
        thinking.write(s, memory)
    except OSError:
        pass                       # a locked file: the next cycle writes it
    return []


FEATURE = {
    "name": "sixpage",
    "config": {"sixpage_on": True},
    "rules": [("filter", watch_plan)],
    "record": record,
    "journal": journal,
}
