"""Plan a new use for the oldest dormitory after other beds have proved enough."""

from __future__ import annotations

from math import ceil, isfinite

from digest import _d, _l
from planner_core import Proposal
from planner_core_base import abs_tick, TICKS_PER_DAY
from planner_core_rules import _traits, growth_target
from planner_building_rooms import hospital_shortfall

CONFIG = {
    "dorm_reuse_on": True,
    "dorm_reuse_hold_days": 28,
    "dorm_reuse_keep": 4,
    "dorm_reuse_owned_share": 0.8,  # Guess at the share already using other beds.
}

USES = ("hospital", "store", "tavern", "meeting")


def _count(value) -> bool:
    return type(value) is int and value >= 0


def _number(value) -> bool:
    return type(value) is int or type(value) is float and isfinite(value)


def _failed(s, name) -> bool:
    errors = s.get("_errors")
    return name in _d(errors) or name in _l(errors)


def _section(s) -> dict:
    s = _d(s)
    section = _d(s.get("dorm_use"))
    if _failed(s, "dorm_use") or "error" in section and "mode" not in section:
        return {}
    return section


def numbers(s, cfg) -> dict | None:
    s, cfg = _d(s), _d(cfg)
    if _failed(s, "dwarves"):
        return None
    section = _section(s)
    citizens = _d(s.get("dwarves")).get("total")
    total, owned, shared = (section.get(key) for key in ("beds", "owned", "shared"))
    if not all(_count(value) for value in (citizens, total, owned, shared)):
        return None

    dorms = _l(section.get("dorms"))
    if not dorms or any(not _count(_d(dorm).get("id")) or not _count(_d(dorm).get("beds")) for dorm in dorms):
        return None
    first = min(dorms, key=lambda dorm: dorm["id"])
    if first["beds"] > shared or owned > total or shared > total:
        return None

    spare = cfg.get("min_spare_beds", 2)
    spare_share = cfg.get("spare_beds_share", 0.1)
    ahead = cfg.get("beds_ahead", 8)
    share = cfg.get("dorm_reuse_owned_share", CONFIG["dorm_reuse_owned_share"])
    days = cfg.get("dorm_reuse_hold_days", CONFIG["dorm_reuse_hold_days"])
    if not all(_count(value) for value in (spare, ahead, days)):
        return None
    if not _number(spare_share) or spare_share < 0 or not _number(share) or not 0 <= share <= 1:
        return None
    try:
        target = growth_target(s, cfg)
        high = citizens + max(spare, ceil(citizens * spare_share))
        in_use = owned + shared - first["beds"] >= share * citizens
    except (AttributeError, LookupError, TypeError, ValueError, ArithmeticError):
        return None
    if not _count(target):
        return None
    if target > citizens:
        high = max(high, citizens + ahead)

    return {
        "citizens": citizens,
        "first": first,
        "elsewhere": total - first["beds"],
        "high": high,
        "low": citizens,
        "in_use": in_use,
        "hold_days": days,
        "target": target,
    }


def hold(book, n, now) -> bool:
    """Keep the waiting period through a dip that still leaves enough beds."""
    if not isinstance(book, dict) or not _count(now):
        return False
    n = _d(n)
    elsewhere, high, low, days = (n.get(key) for key in ("elsewhere", "high", "low", "hold_days"))
    if not all(_count(value) for value in (elsewhere, high, low, days)) or type(n.get("in_use")) is not bool:
        return False

    since, last = book.get("since"), book.get("at")
    if not _count(since) or since > now or (_count(last) and last > now):
        book.pop("since", None)
        since = None
    book["at"] = now
    if elsewhere < low or not n["in_use"]:
        book.pop("since", None)
        return False
    if since is None and elsewhere >= high:
        since = book["since"] = now
    return since is not None and elsewhere >= high and now - since >= days * TICKS_PER_DAY


def _slider(traits, name):
    value = traits.get(name)
    return max(-100, min(100, value)) if _number(value) else 0


def choose(s, traits, cfg) -> tuple[str, str, str]:
    s, traits, cfg = _d(s), _d(traits), _d(cfg)
    citizens = _d(s.get("dwarves")).get("total")
    buildings = _d(s.get("buildings"))
    taverns = _d(_d(s.get("locations")).get("count")).get("INN_TAVERN", 0)
    halls = _d(buildings.get("zones")).get("MeetingHall", 0)
    stockpiles = buildings.get("stockpiles")

    scores = []
    try:
        from planner_wards import report as ward_report
        hospital = None if ward_report(s, cfg) else hospital_shortfall(s, traits, cfg)
    except (AttributeError, LookupError, TypeError, ValueError, ArithmeticError):
        hospital = None
    if isinstance(hospital, dict):
        scores.append((100, "hospital", "the hospital needs overflow space"))

    score = 40 + _slider(traits, "craftsmanship") / 10
    why = "the fort can use a furniture stockpile"
    if _count(stockpiles) and _count(citizens) and stockpiles * 10 < citizens:
        score += 30
        why = "the fort has few stockpiles for its population"
    scores.append((score, "store", why))

    score = 35 + _slider(traits, "outsiders") / 5
    why = "the fort can use a tavern"
    if _count(taverns):
        if _d(_d(s.get("receiving")).get("guest")):
            taverns += 1
        if taverns == 0:
            score += 30
            why = "the fort has no tavern"
        elif taverns >= 2:
            score -= 100
    scores.append((score, "tavern", why))

    score = 30 + _slider(traits, "piety") / 10
    why = "the fort can use a meeting room"
    if _count(halls) and halls == 0:
        score += 20
        why = "the fort has no meeting hall"
    scores.append((score, "meeting", why))

    _, use, why = max(scores, key=lambda item: item[0])
    return use, "u", why


def keep(s, cfg, n) -> int:
    """Keep a few beds when the current growth target warrants them."""
    n, cfg = _d(n), _d(cfg)
    citizens, target = n.get("citizens"), n.get("target")
    beds = cfg.get("dorm_reuse_keep", CONFIG["dorm_reuse_keep"])
    if not all(_count(value) for value in (citizens, target, beds)) or target * 5 < citizens * 6:
        return 0
    return min(beds, 8)


def _core_needs_beds(s, n) -> bool:
    core = _d(_d(_d(s.get("inner_core")).get("look")).get("core"))
    inner, holds = core.get("inner"), core.get("holds")
    if not _count(inner) or inner < 1 or not _count(holds):
        return False
    first = n["first"]
    e = first.get("e")
    if type(e) is not int or not any(type(z) is int and z == e for z in _l(core.get("elevs"))):
        return False
    left = holds - first["beds"]
    return left < n["citizens"] and 2 * left < n["citizens"]


def _field(obj, name):
    return obj.get(name) if isinstance(obj, dict) else getattr(obj, name, None)


def _book(memory) -> dict | None:
    ext = _field(memory, "ext")
    if not isinstance(ext, dict):
        return None
    if not isinstance(ext.get("dormuse"), dict):
        ext["dormuse"] = {}
    return ext["dormuse"]


def rule(s, ctx, proposals, notes) -> None:
    s = _d(s)
    cfg = _field(ctx, "cfg")
    if not isinstance(cfg, dict):
        cfg = _d(_field(ctx, "config"))
    if cfg.get("dorm_reuse_on", CONFIG["dorm_reuse_on"]) is not True:
        return

    section = _section(s)
    if section.get("mode") is False:
        proposals.append(Proposal("dormuse_mode", {"type": "dormuse_mode", "on": True}, "dorm_reuse_on is on", 6))
        return
    current = _d(section.get("now"))
    if current:
        if _count(current.get("zone")) and current.get("use") in USES:
            notes.append(f"dormitory {current['zone']} is being reused as {current['use']} (step {current.get('step')})")
        return
    if section.get("mode") is not True:
        return

    n = numbers(s, cfg)
    if n is None:
        return
    book = _book(_field(ctx, "memory"))
    try:
        tick = abs_tick(s)
    except (AttributeError, LookupError, TypeError, ValueError, ArithmeticError):
        return
    if not hold(book, n, tick) or s.get("civ_alert") is not False or s.get("_crisis"):
        return
    try:
        traits = _traits(s)
    except (AttributeError, LookupError, TypeError, ValueError, ArithmeticError):
        traits = {}
    use, piles, why = choose(s, traits, cfg)
    if use != "hospital" and _core_needs_beds(s, n):
        return
    zone = n["first"]["id"]
    action = {"type": "dormuse_begin", "zone": zone, "use": use, "keep": 0 if use == "hospital" else keep(s, cfg, n)}
    if use == "store":
        action["piles"] = piles
    reason = f"{n['elsewhere']} beds elsewhere have sufficed for {n['hold_days']} days and {why}"
    proposals.append(Proposal("dormuse_begin", action, reason, 7))


def off(s, ctx, proposals, notes) -> None:
    if _section(s).get("mode") is True:
        proposals.append(Proposal("dormuse_mode", {"type": "dormuse_mode", "on": False}, "dorm_reuse_on is off", 6))


def journal(s, memory) -> list:
    """Tell the journal about each completed reuse once."""
    book = _book(memory)
    if book is None:
        return []
    told = [key for key in _l(book.get("told")) if isinstance(key, str)]
    seen = set(told)
    lines = []
    for entry in _l(_section(s).get("past")):
        entry = _d(entry)
        zone, use, tick = (entry.get(key) for key in ("zone", "use", "tick"))
        if entry.get("done") is not True or not _count(zone) or not _count(tick) or use not in USES:
            continue
        key = f"{zone}:{use}:{tick}"
        if key in seen:
            continue
        seen.add(key)
        told.append(key)
        label = {"store": "a furniture stockpile", "tavern": "a tavern", "meeting": "a meeting room",
                 "hospital": "hospital overflow"}[use]
        lines.append({"kind": "level", "state": "reused", "text": f"dormitory {zone} became {label}"})
    if lines:
        book["told"] = told
    return lines
