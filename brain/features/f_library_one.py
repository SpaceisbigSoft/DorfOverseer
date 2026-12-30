"""Register the rule for keeping the fort's scholars in one library."""

from __future__ import annotations

from planner_library_one import CONFIG, record, rule

FEATURE = {
    "name": "library_one",
    "config": dict(CONFIG),
    "rules": [("late", rule)],
    "record": record,
    "words": {"library_grow": "more seats and shelves in the library"},
    "themes": {"library_grow": "one library for the scholars"},
}
