"""Limit ore mining to what the fort can use and how much vein it can leave open."""

from __future__ import annotations

from math import isfinite

from digest import _d
from planner_core import Proposal, TICKS_PER_DAY, _traits, abs_tick, factor, mining_plan


CONFIG = {
    "ore_budget_on": True,
    "ore_budget_base": 60,
    "ore_budget_per_dwarf": 3,
    "ore_budget_least": 10,
    "ore_budget_need_days": 28,
}


def _dwarf_count(s: dict, key: str) -> int:
    value = _d(s.get("dwarves")).get(key)
    return max(0, value) if type(value) is int else 0


def _mining_traits(s: dict) -> dict:
    if not isinstance(s.get("settings"), dict):
        return {}
    try:
        traits = _d(_traits(s))
    except (AttributeError, TypeError, ValueError, OverflowError):
        return {}
    mining = traits.get("mining", 0)
    if type(mining) is int or (type(mining) is float and isfinite(mining)):
        return traits
    return {key: value for key, value in traits.items() if key != "mining"}


def cap(s: dict, cfg: dict) -> int:
    """Return the open vein allowance for the population and Mining slider."""
    base = cfg.get("ore_budget_base", CONFIG["ore_budget_base"])
    per_dwarf = cfg.get("ore_budget_per_dwarf", CONFIG["ore_budget_per_dwarf"])
    return int((base + per_dwarf * _dwarf_count(s, "total")) * factor(_mining_traits(s), "mining"))


def _budget(memory) -> dict:
    return _d(_d(getattr(memory, "ext", None)).get("ore_budget"))


def opened(memory) -> int:
    """Return the recorded number of open vein tiles."""
    tiles = _budget(memory).get("tiles")
    return max(0, tiles) if type(tiles) is int else 0


def record(action, reply, memory, now) -> None:
    """Record fresh marks from a successful ore dig."""
    try:
        action, reply = _d(action), _d(reply)
        if action.get("type") != "mine_ore" or reply.get("ok") is not True or reply.get("dry_run"):
            return
        tiles = reply.get("new_tiles", reply.get("tiles", action.get("count")))
        if type(tiles) is not int or tiles <= 0:
            return
        ext = getattr(memory, "ext", None)
        if isinstance(ext, dict):
            budget = _budget(memory)
            budget.update(tiles=opened(memory) + tiles, last=now)
            ext["ore_budget"] = budget
    except Exception:
        return


def _stores(s: dict) -> tuple[int, int] | None:
    ore = _d(s.get("industry")).get("ore_stock")
    bars = _d(_d(s.get("military")).get("gear")).get("bars")
    if type(ore) is not int or ore < 0 or not isinstance(bars, dict):
        return None
    if any(type(count) is not int or count < 0 for count in bars.values()):
        return None
    return sum(bars.values()), ore


def useful(s: dict, p: Proposal, cfg: dict) -> int:
    """Return the number of vein tiles the fort can use."""
    action = _d(p.action)
    count = action.get("count")
    count = max(0, count) if type(count) is int else 0
    if action.get("metal") == "GEM" or p.rule == "gear_ore":
        return count
    stores = _stores(s)
    if stores is None:
        return count
    bars, ore = stores
    plan = mining_plan(_mining_traits(s), cfg)
    missing = plan["bars_below"] - bars - 4 * ore
    if p.rule in ("prospect", "saga_vein"):
        missing = max(missing, plan["ore_stock_max"] - ore)
    return max(0, missing)


def need(s: dict) -> bool:
    """Return whether reported stores fall below the fort's reserve."""
    stores = _stores(s)
    if stores is None:
        return False
    bars, ore = stores
    return bars + 4 * ore < max(10, 2 * _dwarf_count(s, "in_squads"))


def _need_due(s: dict, memory, cfg: dict) -> bool:
    last = _budget(memory).get("last")
    if type(last) is not int:
        return True
    try:
        now = abs_tick(s)
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        return False
    days = cfg.get("ore_budget_need_days", CONFIG["ore_budget_need_days"])
    return now - last >= days * TICKS_PER_DAY


def rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """Filter ore proposals in place and add at most one refusal note."""
    if cfg.get("ore_budget_on") is not True:
        return

    limit, used = cap(s, cfg), opened(memory)
    room = limit - used
    least = cfg.get("ore_budget_least", CONFIG["ore_budget_least"])
    kept, changes = [], []
    note = None
    for p in proposals:
        action = _d(p.action)
        count = action.get("count")
        if action.get("type") != "mine_ore" or type(count) is not int or count < 0:
            kept.append(p)
            continue

        wanted = useful(s, p, cfg)
        n = min(count, wanted, room)
        cap_limited = room < wanted
        if n >= least or n == count:
            if n < count:
                why = f"{used} of {limit} tiles of open ore" if cap_limited else "what the fort can use"
                changes.append((p, dict(action, count=n), p.reason + f" ({n} of {count} tiles: {why})"))
        elif (p.rule != "prospect" and (need(s) or p.rule == "gear_ore" or action.get("urgent") is True)     # (bars of gold arm nobody)
                and _need_due(s, memory, cfg)):
            changes.append((p, dict(action, count=min(count, least)), p.reason))
        else:
            if note is None:
                if cap_limited:
                    people = _dwarf_count(s, "total")
                    note = f"no vein mined: {used} of {limit} tiles of open ore for {people} dwarves"
                else:
                    note = "no vein mined: bars and ore enough in store"
            continue
        kept.append(p)

    if note is not None:
        notes.append(note)
    for p, action, reason in changes:
        p.action = action
        p.reason = reason
    proposals[:] = kept
