"""(dev109) The ruler's charter kept in the plan: the taboo's filter and its cost. The rest of a charter
(look, hall order, attitude) is applied at the start of each plan (planner_design.design_rule calls
ruler_charter.sync). Does nothing while ruler_mode is off or the ruler has no charter."""

from __future__ import annotations

import ruler_charter as _c

FEATURE = {
    "name": "charter",
    "config": {"charter_on": True},
    "rules": [("filter", _c.taboo_filter)],
    "classes": {"name_hall": "expansion", "name_squad": "expansion"},          # lua/ai-feat-naming.lua, the ruler's decrees
    "words": {"name_hall": "give a hall its name", "name_squad": "give a squad its name"},
}
