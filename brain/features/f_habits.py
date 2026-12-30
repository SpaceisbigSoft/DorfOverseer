"""Register habit event notes and project reply recording."""

from __future__ import annotations

CONFIG = {"habits_on": True}


def note_cycle(s, memory, cfg) -> list[str] | None:
    try:
        import planner_habits

        return planner_habits.look(s, memory) or None
    except Exception:
        return None


def record(action, reply, memory, now) -> None:
    try:
        import planner_habits

        planner_habits.answered(action, reply, memory)
    except Exception:
        return None


FEATURE = {"name": "habits", "config": CONFIG, "note_cycle": note_cycle, "record": record}
