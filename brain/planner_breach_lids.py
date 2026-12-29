"""planner_breach_lids (0.119): the wells' hatches locked while the cavern way's last tile is dug (lua/ai-breach-lids.lua).

The owner, 28 Dec 19:33, on "May a locked hatch on a well shaft count as shut? If not, the way into that cavern is never
finished": "yes". A well's hatch stands open for its bucket, so the breach asks for the lock first. Here: only while the
fort can do without those wells, and let go the moment it can't. The bridge has the hold, its end and its rest.
"""

from __future__ import annotations

from digest import _d, _l

__all__ = ["DRINK_EACH", "dying", "lock_ids", "lock_waits", "locked", "short_now"]

DRINK_EACH = 4                  # with no other water: drinks a head in store before the wells are locked (let go under 2)
OPEN_WELL = ("open",)


def lock_ids(w: dict, cfg: dict | None = None) -> list:
    """The wells whose hatches are all the last tile waits for, when the bridge may lock them now."""
    from planner_cavern_ways import switched
    if not (switched(cfg, "caverns_breach_check") and switched(cfg, "caverns_breach_lids_on")):
        return []
    k = _d(_d(_d(w).get("ways")).get("lock"))
    return [i for i in _l(k.get("ids")) if isinstance(i, int)] if k.get("can") is True else []


def _gates(s: dict) -> list:
    from planner_shaft_guard import shaft_gates
    return shaft_gates(s)


def _other_well(s: dict, ids) -> bool:
    """Another cavern well that draws now: finished (its project closed), its hatch open, water read under it."""
    from planner_wells_caverns import _frost_wells
    being_built = {p.get("id") for p in _l(_d(s.get("projects")).get("open")) if isinstance(p, dict)}
    wet = {(r.get("x"), r.get("y")) for r in _frost_wells(s) if r.get("water") == "water"}      # (not read: no other water)
    column = lambda x: (_d(x.get("shaft_hatch")).get("x"), _d(x.get("shaft_hatch")).get("y"))  # noqa: E731
    return any(x.get("gate") in OPEN_WELL and x.get("project_id") not in ids and not x.get("cancelled")
               and x.get("project_id") not in being_built and column(x) in wet
               and not x.get("digging") and not x.get("door_locked") for x in _gates(s))


def _plain_well(s: dict) -> bool:
    """A well over no cavern shaft with water read under it."""
    from planner_wells_caverns import _frost_wells
    shafts = {(_d(x.get("shaft_hatch")).get("x"), _d(x.get("shaft_hatch")).get("y")) for x in _gates(s)}
    return all(None not in c for c in shafts) and any(
        r.get("water") == "water" and (r.get("x"), r.get("y")) not in shafts for r in _frost_wells(s))


def _thirsty(s: dict) -> str:
    from planner_shaft_guard import shaft_thirst_lethal
    return shaft_thirst_lethal(s)


def lock_waits(s: dict, cfg: dict, w: dict) -> str:
    """Why those wells are not locked now ("" when the fort has other water, or drink enough and nobody who needs water)."""
    from planner_wells_caverns import shaft_water_short
    thirst = _thirsty(s)
    if thirst:
        return thirst
    if _other_well(s, lock_ids(w)) or _plain_well(s):
        return ""
    b = _d(s.get("buildings"))                     # (no well is known to give water: only a zone is left to be counted)
    s = dict(s, buildings=dict(b, other=dict(_d(b.get("other")), Well=0)))
    n = max(1, int(_d(s.get("dwarves")).get("total") or 1))
    dry = shaft_water_short(_nobody_spared(s), _gates(s), cfg)
    if not dry:                                    # other water: even somebody hurt or a drink too few does not make it short
        return ""
    why = shaft_water_short(s, _gates(s), cfg)
    if why:
        return why
    drink = _d(s.get("stocks")).get("drink")
    if not isinstance(drink, (int, float)) or isinstance(drink, bool) or drink < n * DRINK_EACH:
        return f"no other water, and drink {drink if drink is not None else 'not read'} for {n} dwarves"
    return ""


def _nobody_spared(s: dict) -> dict:
    """The same fort with somebody hurt: shaft_water_short then says "" for other water alone."""
    return dict(s, dwarves=dict(_d(s.get("dwarves")), needs_medical_care=1))


def locked(gates: list) -> list:
    return [x for x in gates if isinstance(x, dict) and x.get("breach_lock")]


def dying(s: dict) -> bool:
    """Somebody dies of thirst with only well water to save them: the one release that waits for no miner."""
    return bool(_thirsty(s))


def short_now(s: dict, gates: list, short: str) -> str:
    """Why the locked hatches are let go now: short of water (the shaft rule's own word) with no other well open, or somebody dying of thirst."""
    held = locked(gates)
    if not held:
        return ""
    return _thirsty(s) or ("" if _other_well(s, {x.get("project_id") for x in held}) else short)
