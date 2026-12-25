"""(0.110, 4.2) Trade that matters (brain/planner_trade_wide.py)."""
from __future__ import annotations

import planner_trade_wide as wide

FEATURE = {
    "name": "tradewide",
    "config": dict(wide.CONFIG),
    "rules": [("late", wide.export_rule), ("filter", wide.exports)],
    "classes": {"export_stock": "expansion"},
    "themes": {"export_stock": "goods for the caravans"},
    "note_cycle": wide.note_feelings,
    "record": wide.record,
    "journal": wide.journal,
}
