"""Close calls in a fort's style, drawn when a choice opens."""

from __future__ import annotations

import hashlib
import json

from util import as_dict, as_list, is_int, num_or_none

TASTE_KEYS = ("hall", "smooth", "statues", "palette", "temple")
LAYOUT_OPTIONS = {"grid", "rings", "branching", "stacked"}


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


def note(history: dict, kind: str, year) -> None:
    if enabled(history):
        events = as_list(history.get("lot_events"))
        events.append([kind, year if is_int(year) else None])
        history["lot_events"] = events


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
    for event in _ages(history):
        if event not in events:
            events.append(event)
    return sorted(events, key=lambda e: (e[0], e[1] is None, e[1] or 0))


def _number(seed, history: dict, area: str) -> float:
    story = json.dumps(_story(history), separators=(",", ":")).encode()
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


def select(ranked: list[dict], history: dict, area: str, current, near: float, stickiness: float):
    """Read a kept taste choice or work out the choice for the next commit."""
    records = history.get("lot_choices")
    saved = as_dict(records.get(area)) if isinstance(records, dict) else {"id": current}
    top = ranked[0]
    cur = next((option for option in ranked if option["id"] == saved.get("id")), None)
    age = next(_ages(history), history.get("lot_age"))
    if cur is not None:
        gap = top["score"] - cur["score"]
        if "age" not in saved:
            # An old choice starts here even if its era was already under way.
            return cur, cur is not top, {"id": cur["id"], "age": age, "gap": gap, "why": ""}
        old_gap = num_or_none(saved.get("gap"))
        # A runner-up starts with a gap. The same gap cannot reopen its own draw.
        if saved["age"] == age and (cur is top or gap < stickiness
                                    or (old_gap is not None and gap <= old_gap)):
            return cur, cur is not top, saved
    pick, why = draw(ranked, history["seed"], history, area, near)
    return pick, False, {"id": pick["id"], "age": age, "gap": top["score"] - pick["score"], "why": why}


def keep(history: dict, records: dict) -> None:
    history["lot_choices"] = records
    choices = as_dict(history.get("choices"))
    choices.update({area: record["id"] for area, record in records.items()})
    history["choices"] = choices
    age = next(_ages(history), None)
    if age is not None and age != history.get("lot_age"):
        # Ages still count after the visible eras have been trimmed.
        history["lot_events"] = _story(history)
        history["lot_age"] = age
