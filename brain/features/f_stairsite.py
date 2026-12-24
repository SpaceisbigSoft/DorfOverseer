"""(0.109) The first staircase's place, chosen from the whole embark (brain/stairsite.py)."""
from __future__ import annotations

import stairsite as st

FEATURE = {
    "name": "stairsite",
    "config": dict(st.CONFIG),
    "rules": [("filter", st.ask_filter)],
}
