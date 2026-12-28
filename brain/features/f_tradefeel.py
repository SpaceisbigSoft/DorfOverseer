"""(0.118, 4.2) What the peoples hold against the fort's trade, and what wins them back (brain/planner_trade_feel.py)."""
from __future__ import annotations

import planner_trade_feel as feel

FEATURE = {
    "name": "tradefeel",
    "config": dict(feel.CONFIG),
    "note_cycle": feel.note,
    "journal": feel.journal,
}
