"""(0.110) Fields by need, the table, clothes, bins, the herd's grass: brain/planner_stores.py;
the game's side is lua/ai-feat-stores.lua."""

from __future__ import annotations

import planner_idle_brake as _i
import planner_stores as _s


def _off(s, ctx, proposals, notes) -> None:
    _s.off_rule(s, ctx, proposals, notes)
    _i.rule(s, ctx, proposals, notes)            # (the brake lets go)


FEATURE = {
    "name": "stores",
    "config": dict(_s.CONFIG, **_i.CONFIG, stores_idle_cooldown_ticks=1200, stores_fields_cooldown_ticks=1200, stores_dress_cooldown_ticks=1200,
                   stores_bins_cooldown_ticks=28 * 1200, stores_cull_cooldown_ticks=3 * 1200,
                   stores_cheese_cooldown_ticks=1200),
    "rules": [("needs", _s.dress_rule), ("needs", _s.bins_rule), ("needs", _i.rule), ("late", _s.herd_rule),
              ("filter", _s.table_filter), ("filter", _s.bins_filter), ("filter", _s.stop_filter)],
    "classes": {"stores_fields": "survival", "stores_dress": "survival", "stores_bins": "expansion", "stores_idle": "expansion",
                "stores_bin_pile": "expansion", "stores_cull": "survival", "stores_cheese": "survival"},
    "sections": {"stores_watch": {}},
    "words": {"stores_fields": "plan the season's fields", "stores_dress": "clothes under the armour",
              "stores_bin_pile": "a pile for the bins", "stores_cull": "a beast without grass to the butcher"},
    "themes": {"stores_fields": "tend the farms", "stores_dress": "clothes for all",
               "stores_bins": "shorten the hauling", "stores_idle": "shorten the hauling", "stores_cull": "tend the herd", "stores_cheese": "cook good meals"},
    "limit_exempt": ["stores_fields", "stores_dress"],
    "off": _off,
    "note_cycle": _s.note_cycle,
    "record": _s.record,
}
