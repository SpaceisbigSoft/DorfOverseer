"""planner_gear_state (106 gear): the small state and the helpers the gear
modules share: which routine a squad rests on, whether it rests, and this
job's own memory (memory.ext["gear"], JSON-safe)."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, abs_tick

__all__ = ["gear_mem", "on", "is_off", "is_ready", "resting", "routine_named", "rest_routine", "ai_squad_ids",
           "note_rest", "book_rest", "ready_rests", "off_orders", "in_uniform", "armed_of", "MONTH"]

MONTH = 28 * TICKS_PER_DAY


def on(cfg: dict, key: str) -> bool:
    """A switch of this job (`gear_on` turns all of it off)."""
    return bool(cfg.get("gear_on", True)) and bool(cfg.get(key, True))


def gear_mem(memory) -> dict:
    if memory is None:
        return {}
    ext = getattr(memory, "ext", None)
    if not isinstance(ext, dict):
        ext = {}
        try:
            memory.ext = ext
        except Exception:  # noqa: BLE001  (an odd memory object: this cycle only)
            return {}
    m = ext.get("gear")
    if not isinstance(m, dict):
        m = ext["gear"] = {}
    return m


def is_off(r) -> bool:
    return "off duty" in str(r or "").lower()


def is_ready(r) -> bool:
    """DF's own "Ready" routine: the uniform on all year, no orders."""
    return str(r or "").strip().lower() == "ready"


def resting(q: dict) -> bool:
    """A squad with no training now: off duty, or on Ready."""
    r = _d(q).get("routine")
    return is_off(r) or is_ready(r)


def in_uniform(q: dict) -> bool:
    """Its routine keeps the uniform on now, as far as the name tells (DF's
    staggered blocks take it off for months: not counted)."""
    r = str(_d(q).get("routine") or "").lower()
    return bool(r) and not is_off(r) and "staggered" not in r


def routine_named(routines: list, *words: str) -> str | None:
    return next((r for r in _l(routines) if isinstance(r, str) and all(w in r.lower() for w in words)), None)


def rest_routine(routines: list, cfg: dict) -> str | None:
    """What a squad rests on: Ready where DF has it, else off duty as before."""
    if on(cfg, "gear_ready_on"):
        r = next((r for r in _l(routines) if is_ready(r)), None)
        if r:
            return r
    return routine_named(routines, "off duty")


def ai_squad_ids(memory, squads: list) -> set:
    """The AI's squads: trained or made by it, or in a uniform it set."""
    return (set(getattr(memory, "squads_trained", None) or []) | set(getattr(memory, "squads_made", None) or [])
            | {q.get("id") for q in squads if isinstance(q, dict) and q.get("ai_uniform")})


def armed_of(q: dict) -> int:
    """Soldiers of the squad with a weapon (in hand, or given)."""
    a = _d(_d(q).get("power")).get("armed")
    return a if isinstance(a, int) and not isinstance(a, bool) else 0


def ready_rests(memory) -> dict:
    """{squad id: when the AI sent it to Ready}: the AI's own rests. A squad on
    Ready that isn't here was put there by the player and stays there."""
    return {int(k): v for k, v in _d(gear_mem(memory).get("rested_at")).items()
            if str(k).lstrip("-").isdigit() and isinstance(v, int)}


def off_orders(memory) -> set:
    """The squads the AI itself sent off duty, the answer lost included (a
    timeout: planner_record books only an "ok", and the squad read as sent off
    by the player, so nobody woke it in an attack nor once the fort had grown)."""
    return {int(k) for k in _d(gear_mem(memory).get("off_at")) if str(k).lstrip("-").isdigit()}


def book_rest(action: dict, reply: dict, memory, now: int) -> None:
    """A squad_routine order answered (the feature's record hook): to Ready, the
    rest begins now; to anything else it is over. Refused: nothing changed."""
    if action.get("type") != "squad_routine" or action.get("dry_run") or _d(reply).get("ok") is False:
        return
    book, off = (gear_mem(memory).setdefault(k, {}) for k in ("rested_at", "off_at"))
    if is_off(action.get("routine")):
        off[str(action.get("squad_id"))] = now
    elif _d(reply).get("ok") is True:
        off.pop(str(action.get("squad_id")), None)
    if is_ready(action.get("routine")):
        book[str(action.get("squad_id"))] = now
    elif _d(reply).get("ok") is True:
        book.pop(str(action.get("squad_id")), None)


def note_rest(s: dict, memory, squads: list) -> None:
    """When each of the AI's squads was last seen resting; a squad gone, or no
    longer on Ready (the player moved it), is off the AI's rests."""
    if memory is None:
        return
    m, now = gear_mem(memory), abs_tick(s)
    mine, last, at = ai_squad_ids(memory, squads), m.setdefault("rest", {}), m.setdefault("rested_at", {})
    here, off = {str(q.get("id")): q for q in squads}, m.setdefault("off_at", {})
    for k, q in here.items():
        if q.get("id") in mine and resting(q):
            last[k] = now
        # (a day's grace: the report may be older than the order)
        if k in at and not is_ready(q.get("routine")) and now - at[k] > TICKS_PER_DAY:
            at.pop(k)
        if k in off and not is_off(q.get("routine")) and now - off[k] > TICKS_PER_DAY:
            off.pop(k)                                  # (off duty again later: the player's order)
    for d in (last, at, off):
        for k in [k for k in d if k not in here]:
            d.pop(k)
