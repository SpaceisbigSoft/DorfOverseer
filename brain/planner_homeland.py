"""(0.111, 4.3) A fort whose own civilisation is gone, or no longer sends anybody (lua/ai-feat-world.lua, `homeland`).

DF sends the autumn caravan, the liaison and the migrants from the fort's own civilisation; when it is dead none comes, and
the AI called migrant waves and waited for caravans for ever. Two signs:
  * gone      no other site of it holds a soul, read so twice, homeland_sure_days apart;
  * silent    no caravan from home for homeland_silent_days, though a depot stands (books of planner_migrant_calls).
Said once, journalled once (and once more if it proves wrong). What it changes, while it lasts:
  * other peoples are met, and asked to trade, twice as often (planner_peoples);
  * two are taught behind every master (planner_heirs): no migrant will bring the trade;
  * gone only: no migrant wave is called (planner_migrant_calls.call_window).
`homeland_on` off: none of it. State: memory.ext["homeland"].
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, abs_tick
from util import int_or_none as _int

CONFIG = {
    "homeland_on": True,
    "homeland_sure_days": 56,
    "homeland_silent_days": 700,        # two autumns without one, and a bit
}


def _opt(cfg, key):
    for c in (_d(cfg), PLANNER_CONFIG):
        if c.get(key) is not None:
            return c[key]
    return False if key == "homeland_on" else CONFIG[key]        # (a planner without the feature: as before)


def _peek(memory) -> dict:
    return _d(_d(getattr(memory, "ext", None)).get("homeland"))


def alone(memory, cfg=None) -> str | None:
    """"gone", "silent" or None: what other rules ask."""
    st = _peek(memory).get("state")
    return st if _opt(cfg, "homeland_on") and st in ("gone", "silent") else None


def _empty(s: dict):
    """Is there no soul left of it? None: not read."""
    h = _d(s.get("homeland"))
    if h.get("read") is not True or _int(h.get("people")) is None or "homeland" in _d(s.get("_errors")):
        return None
    return h["people"] == 0


def note_cycle(s: dict, memory, cfg: dict) -> list:
    if memory is None:
        return []
    if not isinstance(getattr(memory, "ext", None), dict):
        memory.ext = {}
    e, now = memory.ext.setdefault("homeland", {}), abs_tick(s)
    o = _d(getattr(memory, "outside", None))
    if (_int(e.get("first")) or 0) > now or _int(e.get("first")) is None:
        e["first"] = now                             # (an older save loaded: counted anew)
    empty = _empty(s)
    if empty is False:
        e.pop("empty", None)
    elif empty and ((_int(e.get("empty")) if _int(e.get("empty")) is not None else now + 1) > now):
        e["empty"] = now
    here = o.get("own_here") is True
    if here or o.get("own_read") is not True or not _d(s.get("trade")).get("depot"):
        e["quiet"] = now                             # here, not read, or nowhere to come to
    left = [t for t in (_int(e.get("first")), _int(o.get("own_left")), _int(e.get("quiet"))) if t is not None and t <= now]
    silent = bool(left) and now - max(left) >= int(_opt(cfg, "homeland_silent_days")) * TICKS_PER_DAY
    since = _int(e.get("empty"))
    gone = since is not None and now - since >= int(_opt(cfg, "homeland_sure_days")) * TICKS_PER_DAY and not here
    if empty is None and e.get("state") == "gone" and not here:
        gone = True                                  # unread this time: as it was
    state, was = "gone" if gone else "silent" if silent else None, e.get("state")
    if isinstance(o, dict) and getattr(memory, "outside", None) is o:
        if state == "gone":
            o["homeless"] = True
        else:
            o.pop("homeless", None)
    if state == was:
        return []
    e["state"] = state
    text = {"gone": "the fort's own civilisation is dead: no other site of it holds a soul. No caravan, liaison or migrant will come "
                    "from home; the fort lives by its births, its own pupils and the other peoples' caravans",
            "silent": "no caravan from the fort's own people for two autumns: the fort counts on other peoples' caravans, and teaches "
                      "two behind every master",
            None: "the fort's own people are heard of again: caravans and migrants may come from home"}[state]
    e["log"] = (_l(e.get("log")) + [{"kind": "homeland", "state": state, "before": was, "text": text}])[-6:]
    return [text]


def journal(s: dict, memory) -> list:
    e = _peek(memory)
    out = _l(e.get("log"))
    if out:
        e["log"] = []
    return out
