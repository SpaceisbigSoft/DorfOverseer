"""hospital_lacks (0.109 s2): what a hospital still lacks, less what is on its way.

The bridge's fort-wide counts (supplies.plaster, .soap, .splints...) hold what
lies in the hospital's own chests too. All six forts of 5 Dec 2026: one bag of
plaster made and stored (have 150 of 750), so `plaster` read 1 for good, the
kiln rule waited for it to be 0 again, and 44 of 44 reports after it say
"powder" short. Only what lies outside the hospital can still be hauled in.
"""

from __future__ import annotations

from digest import _d
from planner_core import LOCATION_UNITS, _location_short

__all__ = ["on", "inside", "lacks"]

SUPPLY = {"powder": "plaster"}            # the location's name for it -> the supplies'


def on(cfg: dict) -> bool:
    return bool(cfg.get("hospital_whole_on", True))


def inside(s: dict, loc: dict, key: str) -> int:
    """Items (bags, bars...) of the fort-wide count that lie in the hospital.
    The bridge counts them (supplies.hospital, 0.109); before that a part-used
    one counts as one item of DF's total."""
    u = LOCATION_UNITS.get(key, 1)
    n = -(-int(_d(loc.get("have")).get(key) or 0) // u)
    seen = _d(_d(s.get("supplies")).get("hospital")).get(SUPPLY.get(key, key))
    return max(n, seen) if isinstance(seen, int) else n


def lacks(s: dict, loc: dict | None, key: str) -> int:
    """How many more must be made (or bought) for the hospital to be full."""
    row = _location_short(loc, (key,)).get(key) if loc else None
    if not row:
        return 0
    total = int(_d(s.get("supplies")).get(SUPPLY.get(key, key)) or 0)
    return max(0, row[1] - row[0] - max(0, total - inside(s, loc, key)))
