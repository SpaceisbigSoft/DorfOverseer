"""(0.110) What the package 1.13 of the lane stores promises (read by the effect ledger)."""

from __future__ import annotations


def _at(r, *keys):
    for k in keys:
        r = r.get(k) if isinstance(r, dict) else None
    return r


def _num_at(r, *keys):
    v = _at(r, *keys)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def tiles_a_dwarf(r):
    t, n = _num_at(r, "farms", "tiles"), _num_at(r, "dwarves", "total")
    return round(t / n, 2) if t is not None and n else None


PACKAGE = "1.13"
SWITCH = "stores_sown_on"
TITLE = "Sown plots are fields"
EFFECTS = []
MEASURES = [{"name": "farm tiles a dwarf", "read": tiles_a_dwarf, "good": "<= 2"}]
DONE = "no new field is laid while the sown ones hold the target (0.109: about 890 needless tiles in four forts)"
