"""(0.112 6.4) A bedrooms level is lived in as it is dug (lua/ai-feat-asdug.lua).

Fort C, 254 to 257: 24 to 36 dwarves without a room for three years. Seven bedrooms levels of 280 to 520 tiles were
begun and given up, one of them with 388 of its 521 tiles dug: every whole room in it was lost with the rest.

A level that is late ends where its digging has got to: the whole rooms are furnished and given, the rest is let go,
and those still without a room are counted anew for the next level. Late is: a room stands for everybody without
one and the level is asdug_enough_days old; or nothing of it was dug for asdug_still_days; or it is asdug_most_days
old; or another rule is about to give it up. Never under an alarm (nobody can furnish either), never the ruler's.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, abs_tick
from planner_core_base import stamp_tick
from util import int_or_none as _int

CONFIG = {
    "asdug_on": True,
    "asdug_rooms_min": 4,          # fewer whole rooms than this (and than the households without one): dug on
    "asdug_enough_days": 28,
    "asdug_still_days": 14,
    "asdug_most_days": 63,         # a season from arriving, less the weeks its beds take
    "asdug_cooldown_ticks": 2 * TICKS_PER_DAY,
}


def _sec(s: dict, k: str) -> dict:
    v = _d(s.get(k))
    return {} if "error" in v or k in _d(s.get("_errors")) else v


def late(s: dict, memory, cfg: dict, ending: set) -> list:
    """[(project id, whole rooms, all rooms, why)] of the bedrooms levels to end where they are."""
    homes = _sec(s, "homes")
    wanted = _int(homes.get("rooms_wanted"))
    if wanted is not None:             # (0.118y) less the rooms that only wait for their bed to be built
        wanted -= _int(homes.get("free_waiting")) or 0
    if wanted is None and not ending or wanted is not None and wanted <= 0:
        return []                      # (homes not read this cycle: only a level about to be given up is judged)
    open_, now, out = {p.get("id"): p for p in _l(_sec(s, "projects").get("open")) if isinstance(p, dict)}, abs_tick(s), []
    book = _d(_d(_d(getattr(memory, "ext", None)).get("dig_crew")).get("levels"))
    for r in _l(_sec(s, "asdug").get("levels")):
        p = open_.get(_d(r).get("id"))
        ready, rooms = _int(_d(r).get("ready")) or 0, _int(_d(r).get("rooms")) or 0
        if not p or p.get("phase") != "dig" or not 0 < ready < rooms:
            continue
        begun = stamp_tick(p.get("started"))
        since = _int(_d(book.get(str(p["id"]))).get("since"))
        age = (now - begun) // TICKS_PER_DAY if isinstance(begun, int) else 0
        still = (now - since) // TICKS_PER_DAY if since is not None and since <= now else 0
        if p["id"] in ending:
            out.append((p["id"], ready, rooms, "it was about to be given up"))
        elif wanted is None or s.get("civ_alert") is True or ready < min(cfg["asdug_rooms_min"], wanted):
            continue
        elif ready >= wanted and age >= cfg["asdug_enough_days"]:
            out.append((p["id"], ready, rooms, f"there is a room for each of the {wanted} household(s) without one"))
        elif still >= cfg["asdug_still_days"]:
            out.append((p["id"], ready, rooms, f"nothing of it was dug for {still} days"))
        elif age >= cfg["asdug_most_days"]:
            out.append((p["id"], ready, rooms, f"it is dug for {age} days and {wanted} household(s) have no room"))
    return out


def rule(s, ctx, proposals, notes) -> None:
    cfg = {k: ctx.cfg.get(k, v) for k, v in CONFIG.items()}
    ends = lambda p: _d(p.action).get("project_id") if _d(p.action).get("type") == "cancel_project" else None  # noqa: E731
    cancels = {ends(p) for p in proposals} - {None}
    for id_, ready, rooms, why in late(s, ctx.memory, cfg, cancels):
        if id_ in cancels:
            proposals[:] = [p for p in proposals if ends(p) != id_]
        proposals.append(Proposal("asdug", {"type": "level_cut", "project_id": id_},
                                  f"{ready} of the {rooms} rooms of the bedrooms level (project {id_}) are dug and {why}: "
                                  "it ends there and is furnished now, the rest is let go", 3))


FEATURE = {
    "name": "asdug",
    "config": CONFIG,
    "rules": [("filter", rule)],
    "classes": {"asdug": "survival", "level_cut": "survival"},
    "sections": {"asdug": {}},
    "words": {"level_cut": "furnish the rooms that are dug"},
    "themes": {"asdug": "a room for everybody"},
    "limit_exempt": ["asdug"],
}
