"""Prepare surplus kits around the fort's normal gear work."""

import planner_counter_kit as kit

FEATURE = {
    "name": kit.KEY,
    "config": kit.CONFIG,
    "sections": {kit.KEY: {}},
    "rules": [("safety", kit.mark_pending), ("late", kit.stock_rule), ("late", kit.fit_rule), ("filter", kit.clear_pending_view)],
    "classes": {kit.STOCK: "defence", kit.FIT: "defence"},
    "words": {kit.FIT: "fit a squad's counter-kit"},
    "no_cooldown": [kit.FIT],
    "note_cycle": kit.note,
    "record": kit.record,
    "off": kit.off,
}
