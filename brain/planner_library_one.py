"""Keep the fort's scholars in one library while it has seats or room to grow."""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal
from planner_core_base import TICKS_PER_DAY, abs_tick

CONFIG = {
    "library_one_on": True,
    "library_grow_max": 6,
    "library_grow_days": 14,
    "library_spare_seats": 1,
}

_PIECES = ("table", "chair", "bookcase")
_PERSON_KEYS = ("ruler", "deity_hf", "religion", "profession", "royal", "landmark")


def _count(value) -> int:
    return value if type(value) is int and value >= 0 else 0


def _setting(cfg, key) -> int:
    value = _d(cfg).get(key)
    return value if type(value) is int and value >= 0 else CONFIG[key]


def _first_zone(entry) -> int | None:
    return next((zone for zone in _l(entry.get("zones")) if type(zone) is int and zone >= 0), None)


def libraries(s) -> list:
    entries = _l(_d(_d(s).get("locations")).get("list"))
    active = [
        entry for entry in entries
        if isinstance(entry, dict) and entry.get("type") == "LIBRARY"
        and entry.get("inactive") is not True and _first_zone(entry) is not None
    ]
    return sorted(active, key=seats, reverse=True)


def scholars(e) -> int:
    return sum(
        _count(_d(job).get("filled"))
        for name, job in _d(_d(e).get("jobs")).items()
        if isinstance(name, str) and name.casefold() in ("scholar", "scribe")
    )


def seats(e) -> int:
    return sum(_count(count) for count in _d(_d(e).get("zone_chairs")).values())


def full(e, cfg) -> bool:
    return (
        isinstance(_d(e).get("zone_chairs"), dict)
        and scholars(e) + _setting(cfg, "library_spare_seats") > seats(e)
    )


def state(memory) -> dict:
    ext = _d(getattr(memory, "ext", None))
    data = _d(ext.get("library_one"))
    ext["library_one"] = data
    for field in ("sets", "step", "shut"):
        data[field] = _d(data.get(field))
    data.setdefault("last", None)
    return data


def _step(data, zone) -> int:
    step = _count(data["step"].get(zone))
    return step if step < len(_PIECES) else 0


def _fort_library_start(proposal) -> bool:
    action = _d(getattr(proposal, "action", None))
    return (
        action.get("type") == "start_project" and action.get("kind") == "library"
        and not any(key in action for key in _PERSON_KEYS)
    )


def rule(s, ctx, proposals, notes) -> None:
    s = _d(s)
    cfg = _d(getattr(ctx, "cfg", CONFIG))
    if cfg.get("library_one_on", CONFIG["library_one_on"]) is not True or "locations" in _d(s.get("_errors")):
        return

    active = libraries(s)
    if not active:
        return

    entry = active[0]
    zone_id = _first_zone(entry)
    zone = str(zone_id)
    data = state(getattr(ctx, "memory", None))
    now = abs_tick(s)
    if type(now) is int:
        for key, tick in list(data["shut"].items()):
            if type(tick) is int and now - tick >= 336 * TICKS_PER_DAY:
                del data["shut"][key]

    kept = [proposal for proposal in proposals if not _fort_library_start(proposal)]
    has_start = len(kept) != len(proposals)
    step = _step(data, zone)
    blocked = None
    if type(data["shut"].get(zone)) is int:
        blocked = "its zone has no free floor"
    elif sum(_count(count) for count in data["sets"].values()) >= _setting(cfg, "library_grow_max"):
        blocked = "the furniture set limit has been reached"
    # A placed chair can free a seat before the set has its bookcase.
    if not full(entry, cfg) and (step == 0 or blocked):
        if has_start:
            proposals[:] = kept
            notes.append("one library for the fort's scholars: it has a seat free, no second is dug")
        return
    if blocked:
        if has_start:
            notes.append(f"the library is full and {blocked}, so a second can be dug")
        return

    if has_start:
        proposals[:] = kept

    if s.get("civ_alert") is True or s.get("_crisis"):
        return
    if any(getattr(p, "rule", None) == "seats_mend" and _d(getattr(p, "action", None)).get("zone") == zone_id
           for p in proposals):
        return

    chests = entry.get("chests")
    if type(chests) is int and chests == 0:
        return

    last = data["last"]
    delay = _setting(cfg, "library_grow_days") * TICKS_PER_DAY
    if step == 0 and delay and type(last) is int and (type(now) is not int or now - last < delay):
        return
    if any(getattr(proposal, "rule", None) == "library_grow" for proposal in proposals):
        return

    data["zone"] = zone_id
    piece = _PIECES[step]
    proposals.append(Proposal(
        "library_grow",
        {"type": "place_in_zone", "zone_id": zone_id, "what": piece},
        f"the library is full, so add a {piece} to make room for its scholars and books",
        5,
    ))


def record(action, reply, memory, now) -> None:
    action, reply = _d(action), _d(reply)
    if action.get("type") != "place_in_zone" or action.get("what") not in _PIECES:
        return
    if action.get("dry_run") or reply.get("dry_run"):
        return

    zone_id = action.get("zone_id")
    if type(zone_id) is not int or zone_id < 0:
        return
    zone = str(zone_id)
    saved = _d(_d(getattr(memory, "ext", None)).get("library_one"))
    if saved.get("zone") not in (zone_id, zone):
        return

    if reply.get("ok") is True:
        data = state(memory)
        step = _step(data, zone) + 1
        if step == len(_PIECES):
            data["step"][zone] = 0
            data["sets"][zone] = _count(data["sets"].get(zone)) + 1
            data["last"] = now
        else:
            data["step"][zone] = step
        return

    error = reply.get("error")
    if isinstance(error, str) and any(w in error.casefold() for w in ("no free floor", "quickfort refused")) and type(now) is int:
        data = state(memory)
        data["shut"][zone] = now
        data["step"][zone] = 0
