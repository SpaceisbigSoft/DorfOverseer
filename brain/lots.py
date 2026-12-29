"""Close calls in a fort's style, drawn when a choice opens."""

from __future__ import annotations

import hashlib
import json

from util import as_dict, as_list, is_int, num_or_none

TASTE_KEYS = ("hall", "smooth", "statues", "palette", "temple")
LAYOUT_OPTIONS = {"grid", "rings", "branching", "stacked"}
MAX_EVENTS = 64
REDRAW_YEARS = 5


def taste(area: dict) -> bool:
    if area["key"] in TASTE_KEYS:
        return True
    if area["key"] in ("gate", "entry_doors", "traps"):
        return False
    return (area["name"].casefold() == "layout pattern"
            or set(area["options"]) == LAYOUT_OPTIONS)


def enabled(history: dict) -> bool:
    return bool(history.get("seed")) and history.get("culture_lots_on") is True


def configure(history: dict, on: bool) -> None:
    if not on:
        history.pop("culture_lots_on", None)
        return
    if not enabled(history) or not isinstance(history.get("lot_choices"), dict):
        # Take up the choices the fort already made before opening any new ones.
        history["lot_choices"] = {a: {"id": oid} for a, oid in as_dict(history.get("choices")).items()}
    history["culture_lots_on"] = True
    if len(as_list(history.get("lot_events"))) > MAX_EVENTS:
        _remember(history, _story(history))


def _fold(history: dict, events: list) -> tuple[str, list]:
    base = history.get("lot_digest")
    base = base if isinstance(base, str) else ""
    if len(events) > MAX_EVENTS:
        # Keep visible ages so the next report cannot count them a second time.
        ages = list(_ages(history))
        events = sorted(events, key=lambda e: e in ages)
        past = json.dumps([base, events[:-MAX_EVENTS]], separators=(",", ":")).encode()
        base = hashlib.sha256(past).hexdigest()
        events = events[-MAX_EVENTS:]
    return base, events


def _remember(history: dict, events: list) -> None:
    base, events = _fold(history, events)
    history["lot_events"] = events
    if base:
        history["lot_digest"] = base


def note(history: dict, kind: str, year) -> None:
    if enabled(history):
        events = as_list(history.get("lot_events"))
        events.append([kind, year if is_int(year) else None])
        _remember(history, events)


def _ages(history: dict):
    for era in reversed(as_list(history.get("eras"))):
        era = as_dict(era)
        event, year = era.get("event"), era.get("year")
        if event and is_int(year):
            yield ["age/" + event if isinstance(event, str) else "age", year]


def _story(history: dict) -> list:
    events = [e for e in as_list(history.get("lot_events"))
              if isinstance(e, list) and len(e) == 2 and isinstance(e[0], str)
              and (e[1] is None or is_int(e[1]))]
    for event in reversed(list(_ages(history))):
        if event not in events:
            events.append(event)
    return events


def _number(seed, history: dict, area: str) -> float:
    base, events = _fold(history, _story(history))
    events.sort(key=lambda e: (e[0], e[1] is None, e[1] or 0))
    # Forts whose whole story still fits keep their original draw.
    story = json.dumps([base, events] if base else events, separators=(",", ":")).encode()
    digest = hashlib.sha256(story).hexdigest()
    key = json.dumps(["culture lots", str(seed), digest, area], separators=(",", ":")).encode()
    return int(hashlib.sha256(key).hexdigest()[:8], 16) / 0x100000000


def draw(options: list[dict], seed, history: dict, area: str, spread: float = 0.15) -> tuple[dict, str]:
    """Return the selected option and its reason from a nonempty list."""
    ranked = sorted(options, key=lambda option: -option["score"])
    top = ranked[0]
    if spread <= 0:
        return top, ""
    # Use score points because a distant last place should never widen a close call.
    pool = []
    for option in ranked:
        gap = top["score"] - option["score"]
        if gap >= spread:
            break
        pool.append((option, 1 - gap / spread))
    if len(pool) == 1:
        return top, ""
    names = ", ".join(option.get("label") or option["id"] for option, _ in pool)
    reason = f"drawn among {len(pool)} close choices ({names})"
    ticket = _number(seed, history, area) * sum(weight for _, weight in pool)
    for option, weight in pool:
        if ticket < weight:
            return option, reason
        ticket -= weight
    return pool[-1][0], reason


def _scores(ranked: list[dict]) -> dict:
    return {r["id"]: r["score"] for r in ranked}


def _holds(top: dict, cur: dict, saved: dict, stickiness: float) -> bool:
    gap = top["score"] - cur["score"]
    old_gap = num_or_none(saved.get("gap"))
    # A runner-up starts with a gap. The same gap cannot reopen its own draw.
    return cur is top or gap < stickiness or (old_gap is not None and gap <= old_gap)


def age_area(history: dict, rankings, near: float, stickiness: float) -> str:
    """The closest changed call, shared by every reader of this age."""
    age = next(_ages(history), None)
    seen = history.get("lot_age")
    last = history.get("lot_redraw_year")
    if age is None or age == seen or near <= 0:
        return ""
    if isinstance(seen, list) and len(seen) == 2 and is_int(seen[1]) and age[1] <= seen[1]:
        return ""
    if is_int(last) and age[1] - last < REDRAW_YEARS:
        return ""
    records = as_dict(history.get("lot_choices"))
    calls = []
    for area, ranked in rankings:
        saved = as_dict(records.get(area))
        if len(ranked) < 2 or not isinstance(saved.get("scores"), dict):
            continue
        top = ranked[0]
        gap = top["score"] - ranked[1]["score"]
        if gap >= near or saved["scores"] == _scores(ranked):
            continue
        cur = next((r for r in ranked if r["id"] == saved.get("id")), None)
        # A choice already beaten by the sliders needs no age to open it.
        if (cur is not None and top["score"] - cur["score"] < near
                and _holds(top, cur, saved, stickiness)):
            calls.append((gap, area))
    return min(calls)[1] if calls else ""


def select(ranked: list[dict], history: dict, area: str, current, near: float, stickiness: float,
           reopen: bool = False):
    """Read a kept taste choice or work out the choice for the next commit."""
    records = history.get("lot_choices")
    saved = as_dict(records.get(area)) if isinstance(records, dict) else {"id": current}
    top = ranked[0]
    cur = next((option for option in ranked if option["id"] == saved.get("id")), None)
    age = next(_ages(history), history.get("lot_age"))
    if cur is not None and not reopen:
        if "age" not in saved and "scores" not in saved:
            # An old choice starts here even if its era was already under way.
            saved = {"id": cur["id"], "age": age, "gap": top["score"] - cur["score"], "why": ""}
        if _holds(top, cur, saved, stickiness):
            if not isinstance(saved.get("scores"), dict):
                saved = dict(saved, scores=_scores(ranked))
            return cur, cur is not top, saved
    pick, why = draw(ranked, history["seed"], history, area, near)
    record = {"id": pick["id"], "age": age, "gap": top["score"] - pick["score"],
              "why": why, "scores": _scores(ranked)}
    if reopen:
        record["redrawn"] = age[1]
    return pick, False, record


def keep(history: dict, records: dict) -> None:
    history["lot_choices"] = records
    choices = as_dict(history.get("choices"))
    choices.update({area: record["id"] for area, record in records.items()})
    history["choices"] = choices
    age = next(_ages(history), None)
    if age is not None and age != history.get("lot_age"):
        # Ages still count after the visible eras have been trimmed.
        _remember(history, _story(history))
        history["lot_age"] = age
        # A draw uses the fort's turn even if the same option wins again.
        if any(r.get("redrawn") == age[1] for r in records.values()):
            history["lot_redraw_year"] = age[1]
    elif len(as_list(history.get("lot_events"))) > MAX_EVENTS:
        _remember(history, _story(history))
