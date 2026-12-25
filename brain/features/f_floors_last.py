"""(0.110 6.4) Floors that last (brain/masterplan_floors.py, lua/ai-builder-floors.lua `lasting`).

The night of 24 Dec, new levels that went onto a floor: 95% in 250, 63% in 252, 48% in 254, 37% in 255. Of the 118 that
did not: 137 answers "no room" of the two floors offered, 61 "the stair's hub" of a level the old way had already dug
round the stair, 19 a level "too big for a run" the first time its size was asked for.

  the next floors   up to six are offered instead of the kind's own, two at least beyond them; their hubs are kept
                    clear of every level placed the old way (floor_keep_boxes reads the same list)
  a longer run      a level too big for a run is looked for again at once with the run it needs
"""

from __future__ import annotations

CONFIG = {"floors_last_on": True}

FEATURE = {"name": "floors_last", "config": CONFIG}
