from features.f_showpieces import defer_displays
from planner_slow_years import CONFIG, journal, observe

FEATURE = {"name": "slow_years", "config": CONFIG, "note_cycle": observe, "journal": journal,
           "rules": [("filter", defer_displays)]}
