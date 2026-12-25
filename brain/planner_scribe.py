"""(0.109.4) Why the library's scribe copies nothing. Fort A's made no copy in four years, with paper, a post and works
in the fort. The report's `copying` (lua/ai-paper.lua copying) reads DF's own copy orders; this only says, once they
have stood open for a season with a scribe and paper there and no copy was made, what is missing. Nothing is done
about it. The line is kept as it was written for a season (memory.copy_watch), then written afresh."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, abs_tick
from util import int_or_zero as _int

__all__ = ["copy_note", "copy_missing"]

PLACES = {"inside": "in the library but on no shelf", "carried": "in someone's hands", "elsewhere": "outside the library",
          "gone": "not to be found"}


def copy_missing(lib: dict) -> str:
    """What the open orders lack, from the report; the scribe's present job always."""
    c = _d(lib.get("copying"))
    n, at, why = _int(c.get("open")), _d(c.get("at")), []
    why += [f"{_int(at[k])} original(s) {words}" for k, words in PLACES.items() if _int(at.get(k))]
    if _int(c.get("busy")):
        why.append(f"{_int(c['busy'])} original(s) held by a job")
    if _int(c.get("forbidden")):
        why.append(f"{_int(c['forbidden'])} original(s) forbidden")
    if _int(_d(lib.get("want")).get("copies")) <= 0 and "copies" in _d(lib.get("want")):
        why.append("the library wants 0 copies")
    taken = _int(c.get("claimed"))
    why.append(f"{taken} of {n} taken by a scribe" if taken else "no scribe has taken one")
    now = [f"{x.get('doing') or '?'}{' (also hauls)' if x.get('hauls') else ''}" for x in _l(c.get("staff"))
           if isinstance(x, dict) and x.get("post") == "SCRIBE"]
    return "; ".join(why) + (f"; the scribe's present work: {', '.join(now)}" if now else "")


def copy_note(s: dict, lib: dict | None, paper: dict, cfg: dict, notes: list, memory) -> None:
    c = _d(_d(lib).get("copying"))
    w = _d(paper.get("writing"))
    if memory is None or not cfg.get("copy_orders_note_on") or not c or "copies" not in w:
        return                                   # an older bridge, or not read this time: the clock stands
    ready = (_int(c.get("open")) > 0 and _int(_d(_d(lib.get("jobs")).get("SCRIBE")).get("filled")) > 0
             and (_int(_d(lib.get("have")).get("paper")) > 0 or _int(lib.get("blank")) > 0))
    rec, now, copies = _d(getattr(memory, "copy_watch", None)), abs_tick(s), _int(w.get("copies"))
    if not ready:
        memory.copy_watch = {}
        return
    if not isinstance(rec.get("since"), int) or rec["since"] > now or copies > _int(rec.get("copies")):
        rec = {"since": now}
    rec["copies"] = copies                       # (one lost or sold: the next one made still counts)
    memory.copy_watch = rec
    season = _int(cfg.get("copy_orders_days")) * TICKS_PER_DAY
    if now - rec["since"] < season:
        return
    if not rec.get("text") or now - _int(rec.get("told")) >= season:
        rec["told"] = now
        rec["text"] = (f"{_int(c['open'])} copy order(s) of the library have stood open for {(now - rec['since']) // TICKS_PER_DAY} "
                       f"days with a scribe and paper there and no copy made: {copy_missing(lib)}")
    notes.append(rec["text"])
