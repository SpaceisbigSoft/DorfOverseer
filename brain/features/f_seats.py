"""Register dining and library seating with the planner."""

from planner_seats import CONFIG, off, rule

FEATURE = {
    "name": "seats",
    "config": dict(CONFIG),
    "rules": [("late", rule)],
    "off": off,
    "classes": {"seats_mend": "expansion", "seats_mode": "survival"},
    "sections": {"seats": {}},
    "words": {"seats_mend": "a chair to each table", "seats_mode": "check which tables have working seats"},
    "themes": {"seats_mend": "room at the table", "seats_mode": "dining and library seats"},
    "limit_exempt": ["seats_mode"],
}
