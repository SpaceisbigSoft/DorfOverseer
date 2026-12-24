"""Feature `seasons` (0.106, W10 1.2): the season's push varies. The rule itself is
season.varied (brain/season.py, called by season.pick); here are its switches.
(0.109) And its hall takes the next free building place: planner_season_place.

Off (seasons_on False): every season is chosen as if it were the first, as before.
"""

from __future__ import annotations

import planner_season_place as _p

FEATURE = {
    "name": "seasons",
    "config": {
        "seasons_on": True,
        "seasons_repeat_factor": 0.45,     # an option's score, for each time it came first in...
        "seasons_repeat_window": 4,        # ...this many past seasons
        "seasons_character_ease": 0.05,    # this much more of it kept for what the sliders and quirks push for
        "seasons_place_on": True,          # (0.109) the season's hall has the next building place that comes free
        "seasons_place_min_dwarves": 10,   # ...in a fort of this many (and not a young one)
        "seasons_place_hold_days": 28,     # ...other rules' expansion levels wait this long for it, with a place free
        "seasons_place_wait": 3,           # cycles the action limit holds its start; then it goes beside the others
    },
    "rules": [("filter", _p.hold)],
    "note_cycle": _p.book,
}
