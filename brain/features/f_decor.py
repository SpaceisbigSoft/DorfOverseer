"""(0.109.2) How the halls are finished, and a workshop put up in a hall that stands (lua/ai-feat-decor.lua).

  halls         (the section) each hall's rock smooth and engraved in percent, its value, its state:
                smooth, wait, engrave, engraving, finished, left (asked three times, resting)
  shop_in_hall  a kiln, a tanner's shop or the like whose level the building slots would refuse goes on free
                floor in one of the AI's workshop halls instead: no level, no slot. The night of 24 Dec:
                "already N unfinished building projects" refused C's kiln 12 times and F's twice, with
                workshop halls standing in both; neither fort had one at the end.
  placed        (the filter) no level opens for such a workshop, so the rules, which wait while a workshops level
                is under way, asked for a second the next day: until it stands (28 days at most) no more of its kind.
"""

from __future__ import annotations

from digest import _d, _l
import planner_working_halls

CONFIG = {
    "decor_on": True,           # off: such a workshop waits for a building slot, as before 0.109.2
    **planner_working_halls.CONFIG,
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
    out = {"type": "shop_in_hall", "shops": list(shops)}
    hint = planner_working_halls.hint(s, cfg, action, out["shops"])
    if hint:
        out["working_hall"] = hint
    return out


def instead(s: dict, cfg: dict, p) -> bool:
    """(planner_slots.cap_full_pass) p's level can't have a slot: its workshops in a hall instead?"""
    a = in_hall(s, cfg, p.action)
    if a:
        p.action = a
        p.reason += " (the building slots are full: on free floor in a workshop hall that stands)"
    return a is not None


def record(action: dict, reply: dict, memory, now: int) -> None:
    """What went into a hall, and when: {"placed": {kind: tick}}."""
    if action.get("type") != "shop_in_hall" or reply.get("ok") is not True or reply.get("dry_run") or action.get("dry_run"):
        return
    book = memory.ext["decor"].setdefault("placed", {})
    for r in _l(reply.get("placed")):
        if _d(r).get("kind") in SHOPS:
            book[r["kind"]] = now


def coming(s: dict, memory, now: int) -> list:
    """The kinds put in a hall and not built yet; one built, taken away or as old as a stale level's is forgotten."""
    from planner_built import _read, shop_waits
    from planner_core import TICKS_PER_DAY
    from planner_core_fort import STALE_PROJECT_DAYS
    book = _d(memory.ext["decor"].get("placed"))
    for k, at in list(book.items()):
        days = (now - at) / TICKS_PER_DAY
        if not 0 <= days < STALE_PROJECT_DAYS or (days >= 1 and _read(s, "built_watch") and not shop_waits(s, k)):
            del book[k]
    return sorted(book)


def placed_filter(s, ctx, proposals, notes) -> None:
    wait = set(coming(s, ctx.memory, ctx.now))
    if not wait:
        return
    out = set()
    for p in list(proposals):
        a, shops = p.action, _l(p.action.get("shops"))
        # (a strange mood's level and the ruler's own order aren't the fort's second one)
        if (a.get("type") not in ("start_project", "shop_in_hall") or a.get("mood") is True or a.get("ruler") is True
                or not wait & set(shops)):
            continue
        out |= wait & set(shops)
        left = [k for k in shops if k not in wait]
        if [k for k in left if k not in _l(a.get("added_shops"))]:
            p.action = dict(a, shops=left)
            if a.get("added_shops"):
                p.action["added_shops"] = [k for k in a["added_shops"] if k in left]
        else:
            proposals[:] = [q for q in proposals if q is not p]
    if out:
        notes.append(f"{' and '.join(sorted(out))} placed in a workshop hall and not built yet: no second one asked for")


FEATURE = {
    "name": "decor",
    "config": CONFIG,
    "rules": [("filter", placed_filter)],
    "record": record,
    "classes": {"shop_in_hall": "expansion"},
    "sections": {"halls": {}},
    "words": {"shop_in_hall": "put a workshop on free floor in a workshop hall"},
}
