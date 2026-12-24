"""(0.109.2) How the halls are finished, and a workshop put up in a hall that stands (lua/ai-feat-decor.lua).

  halls         (the section) each hall's rock smooth and engraved in percent, its value, its state:
                smooth, wait, engrave, engraving, finished, left (asked three times, resting)
  shop_in_hall  a kiln, a tanner's shop or the like whose level the building slots would refuse goes on free
                floor in one of the AI's workshop halls instead: no level, no slot. The night of 24 Dec:
                "already N unfinished building projects" refused C's kiln 12 times and F's twice, with
                workshop halls standing in both; neither fort had one at the end.
"""

from __future__ import annotations

from digest import _d

CONFIG = {
    "decor_on": True,           # off: such a workshop waits for a building slot, as before 0.109.2
}
# those of 3x3 the bridge can place so (SHOP_KEYS there)
SHOPS = frozenset(("Kiln", "Tanners", "Ashery", "SoapMaker", "Smelter", "WoodFurnace", "GlassFurnace", "MetalsmithsForge",
                   "Butchers", "Fishery", "Farmers", "Loom", "Clothiers", "Leatherworks", "Jewelers", "Bowyers",
                   "Mechanics", "Craftsdwarfs", "Masons", "Carpenters", "Kitchen", "Still"))
SHOPS_MOST = 3


def in_hall(s: dict, cfg: dict, action: dict) -> dict | None:
    """The action that puts a refused level's workshops in a hall that stands, or None."""
    x = _d(s.get("halls"))
    shops = action.get("shops")
    if (not cfg.get("decor_on", True) or not x or x.get("error") or x.get("no_shop_room")
            or "halls" in _d(s.get("_errors")) or action.get("type") != "start_project"
            or action.get("kind") != "workshops" or action.get("join") is False
            or not isinstance(shops, (list, tuple)) or not 1 <= len(shops) <= SHOPS_MOST or not SHOPS.issuperset(shops)):
        return None
    return {"type": "shop_in_hall", "shops": list(shops)}


def instead(s: dict, cfg: dict, p) -> bool:
    """(planner_slots.cap_full_pass) p's level can't have a slot: its workshops in a hall instead?"""
    a = in_hall(s, cfg, p.action)
    if a:
        p.action = a
        p.reason += " (the building slots are full: on free floor in a workshop hall that stands)"
    return a is not None


FEATURE = {
    "name": "decor",
    "config": CONFIG,
    "classes": {"shop_in_hall": "expansion"},
    "sections": {"halls": {}},
    "words": {"shop_in_hall": "put a workshop on free floor in a workshop hall"},
}
