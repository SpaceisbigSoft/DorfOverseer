"""(0.112, 4.2) Clothes bought, goods kept in store to sell, each caravan written down (brain/planner_trade_more.py)."""
from __future__ import annotations

import planner_trade_more as more

FEATURE = {
    "name": "trademore",
    "config": dict(more.CONFIG),
    "classes": {"export_ore": "expansion"},
    "themes": {"export_ore": "goods for the caravans"},
    "note_cycle": more.note,
    "record": more.record,
    "journal": more.journal,
}
