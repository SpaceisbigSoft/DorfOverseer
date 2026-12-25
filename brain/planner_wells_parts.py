"""(0.111 reserve) What a new well really still lacks: buildingplan's own word, once the well is placed.

Before: `well_parts_plan` asked the fort's free stock alone. A placed well claims its chain, so the free chains stood
at 0 again and another was ordered (the first game of 0.110, 5 and 22 Galena 257: "wants 0 Chain; 1 Mechanism", and
two more silver chains); and a well behind others in buildingplan's queue got one mechanism ordered at a time, which
the first in the queue took (A and C, year 250: 91 and 79 days for one mechanism, 5 orders of one).
"""
from __future__ import annotations

import re

from digest import _d, _l

__all__ = ["parts_on", "well_lacks"]

AHEAD_MAX = 6            # made at once at most, for those ahead of the well in the queue
# buildingplan's name for a part -> the parts plan's
PARTS = {"block": "block", "bucket": "bucket", "chain": "chain", "rope": "chain", "mechanism": "mechanism"}


def parts_on(cfg: dict | None = None) -> bool:
    from util import conf_soft
    return conf_soft(cfg, "water_well_parts_on") is not False and conf_soft(cfg, "water_on") is not False


def well_lacks(s: dict, building: list, cfg: dict | None = None) -> dict | None:
    """{part: how many to make} of the placed wells, a part they have being absent; None: not told (a well still to
    be placed, no list, words it can't read), then the stock is asked as before."""
    if not parts_on(cfg) or not building or any(_d(p).get("phase") != "furnish" for p in building):
        return None
    pl = _d(s.get("planned"))
    every = _l(pl.get("list"))
    rows = [b for b in every if isinstance(b, dict) and b.get("kind") == "Well"]
    if len(rows) < len(building):
        # placed and gone from the list: it has all its parts; a list cut short, or a well not placed, can't tell
        whole = isinstance(pl.get("n"), int) and pl["n"] == len(every)
        if not whole or any(not _d(_d(p).get("furnish")).get("placed") for p in building):
            return None
    out: dict = {}
    for b in rows:
        items = _l(b.get("items"))
        if not items:
            return None
        for it in items:
            m = re.match(r"^\s*(\d+)\s+([A-Za-z]+)", str(_d(it).get("want") or ""))
            part = PARTS.get(m.group(2).lower().rstrip("s")) if m else None
            if part is None:
                return None
            n = int(m.group(1))
            if n <= 0:
                continue
            q = _d(it).get("queue")
            ahead = q if isinstance(q, int) and not isinstance(q, bool) else 0
            out[part] = min(AHEAD_MAX, max(out.get(part, 0) + n, ahead))
    return out
