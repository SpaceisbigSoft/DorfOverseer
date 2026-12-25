"""(0.110 9.2) Joined rooms (lua/ai-feat-mansions.lua): a bedroom and the free one behind its wall made one home.

From the fourth year, one home a year at most, a step an action, in a calm and fed fort with free bedrooms left over: an
office holder's first (his dining room or office), then a legend's. Nothing is dug but one wall tile between two rooms the AI
dug; a door goes in it. Switched off: none begins, one under way is brought to its end.

ext: {"last": tick the last was begun, "say": []}
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, abs_tick, noble_room_kinds
from util import int_or_none as _int

NAME = "mansions"
CONFIG = {
    "mansions_on": True,
    "mansions_first_year": 3,             # whole years the fort has stood
    "mansions_every_days": 336,
    "mansions_workers": 20,
    "mansions_miners": 2,
    "mansions_begin_cooldown_ticks": 7 * TICKS_PER_DAY,
    "mansions_step_cooldown_ticks": 1200,
}


def _opt(cfg, k):
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def _sec(s: dict) -> dict:
    x = _d(s.get("mansions"))
    return {} if x.get("error") or "mansions" in _d(s.get("_errors")) else x


def _book(memory) -> dict:
    ext = memory.ext if isinstance(getattr(memory, "ext", None), dict) else {}
    return ext.setdefault(NAME, {})


def _step(x: dict, proposals: list) -> None:
    now = _d(x.get("now"))
    if now.get("ready"):
        proposals.append(Proposal("mansions_step", {"type": "mansion_step"},
                                  f"{now.get('name')}'s home is made larger: its next step ({now.get('stage')})", 6))


def begin_why_not(s: dict, ctx, x: dict) -> str | None:
    """None: a home may be begun now."""
    from features.f_showhalls import fed, quiet
    from planner_renewal import years
    cfg, lab, now = ctx.cfg, _d(s.get("labor")), abs_tick(s)
    if (years(s, ctx.memory) or 0) < _opt(cfg, "mansions_first_year"):
        return "the fort is young"
    last = _book(ctx.memory).get("last")
    if isinstance(last, int) and 0 <= now - last < _opt(cfg, "mansions_every_days") * TICKS_PER_DAY:
        return "one a year"
    if any(_int(_d(m).get("year")) == _d(s.get("date")).get("year") for m in _l(x.get("list"))):
        return "one a year"
    if (_int(lab.get("adults")) or 0) < _opt(cfg, "mansions_workers") or (_int(lab.get("miners")) or 0) < _opt(cfg, "mansions_miners"):
        return "too few hands"
    if not quiet(s) or _d(s.get("others_on_map")).get("threats_that_can_reach_dwarves") or not fed(s, cfg):
        return "not calm and fed"
    # (somebody without a room comes first: the free one is his)
    homes = _d(s.get("homes"))
    if (_int(homes.get("adults_roomless")) or 0) > 0:
        return "somebody has no room at all"
    return None


def rule(s, ctx, proposals, notes) -> None:
    x = _sec(s)
    if x.get("now"):
        _step(x, proposals)
        return
    can = _d(x.get("can"))
    if not can or begin_why_not(s, ctx, x):
        return
    kinds = noble_room_kinds(_d(ctx.traits), ctx.memory)
    nobles = "office" in kinds or "dining" in kinds
    if can.get("why") == "office" and not nobles:
        notes.append("mansions: the first in line holds an office, and this fort gives its nobles nothing more")
    what = "dining room" if can.get("kind") == "dining" else "office"
    proposals.append(Proposal("mansions_begin", {"type": "mansion_begin", "nobles": nobles},
                              f"{can.get('name')}, " + ("who holds an office" if can.get("why") == "office" else "a legend of the fort")
                              + f": the free room behind the wall becomes a {what} of that home", 7))


def _off(s, ctx, proposals, notes) -> None:
    _step(_sec(s), proposals)


def _record(action, reply, memory, now) -> None:
    if action.get("type") not in ("mansion_begin", "mansion_step") or action.get("dry_run") or reply.get("dry_run") is True:
        return
    b = _book(memory)
    ok = reply.get("ok") is True
    if action["type"] == "mansion_begin" and ok:
        b["last"] = now
    what = ("begun" if ok else None) if action["type"] == "mansion_begin" else "done" if ok and reply.get("done") else "given up" if reply.get("given_up") else None
    if what:
        b["say"] = (_l(b.get("say")) + [{"what": what, "name": reply.get("name"), "unit_id": reply.get("unit_id"),
                                         "room": reply.get("kind"), "error": None if ok else reply.get("error")}])[-6:]


def _journal(s, memory) -> list:
    b = _book(memory)
    say, b["say"] = _l(b.get("say")), []
    return [{"kind": "mansion", **e} for e in say if isinstance(e, dict)]


FEATURE = {
    "name": NAME,
    "config": CONFIG,
    "rules": [("late", rule)],
    "off": _off,
    "record": _record,
    "journal": _journal,
    "classes": {"mansions_begin": "expansion", "mansions_step": "expansion", "mansion_begin": "expansion", "mansion_step": "expansion"},
    "sections": {"mansions": {}},
    "words": {"mansion_begin": "join two bedrooms into one home", "mansion_step": "the next step of a joined home"},
    "themes": {"mansions_begin": "homes worth living in", "mansions_step": "homes worth living in"},
    "limit_exempt": ["mansions_begin", "mansions_step"],
}
