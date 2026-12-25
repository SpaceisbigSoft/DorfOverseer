"""Each squad fight's estimate beside its outcome, for calibration (brain/planner_fight_record.py), and what it teaches the odds."""
from __future__ import annotations

import planner_fight_record as fr

FEATURE = {
    "name": "fightrec",
    "config": dict(fr.CONFIG),
    "off": fr.off,
    "note_cycle": fr.note_cycle,
    "record": fr.note_order,
    "journal": fr.closed,
}
