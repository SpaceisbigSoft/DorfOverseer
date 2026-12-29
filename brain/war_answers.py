"""Choose work that answers what happened to the fort and reflects how it fights."""

from __future__ import annotations

from util import as_dict, as_list, is_int


SEASON = 84 * 1200
NEAR = 0.15

PARTS = {
    "archers": ("an archers' room", True),
    "thrower": ("a bolt thrower", True),
    "cages": ("cage traps inside the gate", True),
    "barracks": ("a barracks", False),
    "storage": ("deeper stores", False),
    "hospital": ("a larger hospital", False),
    "memorial": ("a memorial hall", False),
    "garden": ("a garden of statues", False),
}

ANSWERS = {
    "breach_open": {"cages": 0.60, "barracks": 0.55, "archers": 0.50},
    "breach_dug": {"barracks": 0.65, "hospital": 0.45, "storage": 0.40},
    "gate_dead": {"archers": 0.65, "thrower": 0.60, "memorial": 0.50, "barracks": 0.45},
    "long_siege": {"storage": 0.70, "hospital": 0.50},
    "flyer": {"archers": 0.60, "barracks": 0.40},
    "thief": {"cages": 0.70},
    "victory": {"memorial": 0.60, "garden": 0.55},
    "quiet": {"garden": 0.60, "storage": 0.40},
}

LEANS = {
    "meet": {"barracks": 0.20, "hospital": 0.10, "memorial": 0.05},
    "lure": {"cages": 0.20, "barracks": 0.10},
    "shoot": {"archers": 0.20, "thrower": 0.20},
    "outlast": {"storage": 0.20, "cages": 0.10},
    "see": {"garden": 0.10, "hospital": 0.10, "cages": 0.05},
    "under": {"barracks": 0.10, "storage": 0.10},
}


def _bonuses(way):
    return LEANS.get(way, {}) if isinstance(way, str) else {}


def options(event, ways, can, *, given=None) -> list[dict]:
    event = as_dict(event)
    kind = event.get("k")
    if not isinstance(kind, str) or kind not in ANSWERS or not callable(can):
        return []

    event_spot = event.get("spot")
    if not isinstance(event_spot, str):
        event_spot = ""

    ways = as_dict(ways)
    first = _bonuses(ways.get("first"))
    second = _bonuses(ways.get("second"))
    given = as_dict(given)
    scores = ANSWERS[kind]
    choices = []
    for part, (label, at_gate) in PARTS.items():
        if part not in scores:
            continue
        spot = event_spot if at_gate else ""
        if not can(part, spot):
            continue

        times = given.get(part)
        penalty = 0.12 * min(max(times, 0), 3) if is_int(times) else 0.0
        score = scores[part] + first.get(part, 0.0) + second.get(part, 0.0) / 2 - penalty
        choices.append({"id": part, "score": round(score, 4), "label": label, "spot": spot})

    choices.sort(key=lambda option: -option["score"])
    return choices


def due(last, tick) -> bool:
    if not is_int(last):
        return True
    return is_int(tick) and (last > tick or tick - last >= SEASON)


def choose(events, ways, can, draw=None, given=None) -> dict | None:
    for event in as_list(events):
        choices = options(event, ways, can, given=given)
        if not choices:
            continue

        picked = choices[0]
        reason = ""
        if callable(draw):
            best = picked["score"]
            # Compare at the same precision as the scores.
            close = [option for option in choices if round(best - option["score"], 4) < NEAR]
            if len(close) > 1:
                picked, reason = draw(close, event)

        event_why = event.get("why")
        if not isinstance(event_why, str):
            event_why = ""
        why = f"{event_why}: {picked['label']}"
        if isinstance(reason, str) and reason:
            why += f", {reason}"

        return {
            "event": event,
            "part": picked["id"],
            "spot": picked["spot"],
            "label": picked["label"],
            "why": why,
        }
    return None


def wants(events, ways, given=None) -> list[str]:
    parts = []
    for event in as_list(events):
        choices = options(event, ways, lambda _part, _spot: True, given=given)
        if choices and choices[0]["id"] not in parts:
            parts.append(choices[0]["id"])
    return parts
