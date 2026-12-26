"""(0.106) The farms job's plug-in: rules, switches and records are in planner_farms_supply.py;
the game's side is lua/ai-feat-farms.lua."""

from __future__ import annotations

import planner_booze as _b
import planner_farms_supply as _f
import planner_table as _t

FEATURE = {
    "name": "farms",
    "config": dict(_f.DEFAULTS, **_b.DEFAULTS, **_t.DEFAULTS, farms_kinds_cooldown_ticks=1200, farms_field_cooldown_ticks=28 * 1200,
                   farms_brew_cooldown_ticks=1200, farms_containers_cooldown_ticks=8400,
                   farms_mode_cooldown_ticks=1200, farms_table_cooldown_ticks=1200,
                   farms_other_brew_cooldown_ticks=1200),
    "rules": [("needs", _f.brew_rule), ("needs", _f.containers_rule), ("needs", _b.kinds_rule),
              ("needs", _b.field_rule), ("late", _f.other_brew_rule), ("late", _f.table_trim),
              ("needs", _t.reserve_rule), ("late", _t.quern_rule)],
    "classes": {"farms_brew": "survival", "farms_brew_now": "survival", "farms_containers": "survival",
                "farms_mode": "expansion", "farms_free_hands": "survival",
                "farms_kinds": "survival", "farms_brew_kinds": "survival", "farms_field": "survival",
                "farms_table": "survival", "farms_other_brew": "survival",
                "farms_reserve": "survival", "farms_quern": "expansion"},
    "sections": {"farms_watch": {}, "farms_kitchen": {}},
    "words": {"farms_brew_now": "brew first", "farms_mode": "one crop a season", "farms_free_hands": "empty the hands",
              "farms_brew_kinds": "brew another drink", "farms_reserve": "barrels for the stills"},
    "themes": {"farms_brew": "keep the drink flowing", "farms_containers": "keep the drink flowing",
               "farms_kinds": "drinks of more kinds", "farms_field": "drinks of more kinds",
               "farms_other_brew": "drinks of more kinds", "farms_table": "good meals", "farms_reserve": "keep the drink flowing",
               "farms_mode": "tend the farms", "farms_quern": "good meals"},
    "note_cycle": _f.note_cycle,
    "record": _f.record,
    "journal": _f.journal,
}
