"""Read the seat audit and propose chair placements and work orders."""

from digest import _d, _l
from planner_core import Proposal
from planner_core_base import queued

CONFIG = {"seats_on": True, "seats_mend_max": 2}


def read(s: dict) -> dict:
    state = _d(s)
    section = _d(state.get("seats"))
    errors = state.get("_errors")
    if ("error" in section and "mode" not in section) or "seats" in _d(errors) or "seats" in _l(errors):
        return {}
    return section


def counted(s: dict, cfg: dict) -> int | None:
    section = read(s)
    seats = section.get("seats")
    if _d(cfg).get("seats_on", True) is True and section.get("mode") is True and type(seats) is int:
        # (a table whose chair is only to be placed is a seat soon: no reason for another hall)
        soon = section.get("dining_mend")
        return seats + (soon if type(soon) is int else 0)
    return None


def _mend_max(ctx) -> int:
    if isinstance(ctx, dict):
        cfg = _d(ctx.get("cfg")) or _d(ctx.get("config")) or ctx
    else:
        cfg = _d(getattr(ctx, "cfg", None)) or _d(getattr(ctx, "config", None))
    value = cfg.get("seats_mend_max", CONFIG["seats_mend_max"])
    return min(4, max(1, value)) if type(value) is int else CONFIG["seats_mend_max"]


def rule(s, ctx, proposals, notes) -> None:
    section = read(s)
    if section.get("mode") is False:
        proposals.append(Proposal("seats_mode", {"type": "seats_mode", "on": True},
                                  "check which dining and library tables have working seats (seats_on)", 6))
    if section.get("mode") is not True:
        return

    growing = [
        _d(getattr(p, "action", None)).get("zone_id")
        for p in proposals if getattr(p, "rule", None) == "library_grow"
    ]
    candidates = []
    for raw_hall in _l(section.get("halls")):
        hall = _d(raw_hall)
        zone = hall.get("id")
        if type(zone) is not int:
            continue
        mend = hall.get("mend")
        if type(mend) is int and mend > 0 and zone not in growing:
            candidates.append((-mend, zone))

        shut, none = hall.get("shut"), hall.get("none")
        shut = max(0, shut) if type(shut) is int else 0
        none = max(0, none) if type(none) is int else 0
        tables, seats = hall.get("tables"), hall.get("seats")
        if (shut or none) and type(tables) is int and type(seats) is int:
            name = "library" if hall.get("kind") == "library" else "dining hall"
            notes.append(f"{name} {zone}: {max(0, tables - seats)} of {tables} tables seat no one "
                         f"({shut} shut, {none} with no place for a chair)")

    if candidates and s.get("civ_alert") is not True and not s.get("_crisis"):
        negative_mend, zone = min(candidates)
        proposals.append(Proposal("seats_mend", {"type": "seats_mend", "zone": zone, "max": _mend_max(ctx)},
                                  f"zone {zone} has room for {-negative_mend} chairs at tables that need a seat", 5))

    mend = section.get("mend")
    chairs = _d(_d(s).get("supplies")).get("chairs")
    if type(mend) is not int or mend <= 0 or type(chairs) is not int or chairs >= mend:
        return
    if any(getattr(p, "rule", None) == "furniture" and _d(getattr(p, "action", None)).get("recipe") == "stone_chair"
           for p in proposals):
        return

    try:
        ordered = queued(s, {"stone_chair", "wooden_chair", "metal_chair"})
    except (AttributeError, IndexError, KeyError, OverflowError, TypeError, ValueError):
        return
    if ordered == 0:
        amount = min(10, mend - chairs)
        proposals.append(Proposal("furniture", {"type": "work_order", "recipe": "stone_chair", "amount": amount},
                                  f"{mend} tables can take chairs and {chairs} chairs are free in storage", 3, True))


def off(s, ctx, proposals, notes) -> None:
    if read(s).get("mode") is True:
        proposals.append(Proposal("seats_mode", {"type": "seats_mode", "on": False}, "seats_on is off", 6))
