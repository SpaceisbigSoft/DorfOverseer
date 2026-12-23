"""Feature `seasons` (0.106, W10 1.2): the season's push varies. The rule itself is
season.varied (brain/season.py, called by season.pick); here are its switches.

Off (seasons_on False): every season is chosen as if it were the first, as before.
"""

from __future__ import annotations

FEATURE = {
    "name": "seasons",
    "config": {
        "seasons_on": True,
        "seasons_repeat_factor": 0.45,     # an option's score, for each time it came first in...
        "seasons_repeat_window": 4,        # ...this many past seasons
        "seasons_character_ease": 0.05,    # this much more of it kept for what the sliders and quirks push for
    },
}
