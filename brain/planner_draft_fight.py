"""planner_draft_fight (0.109.1 drafts): no civilian drafted into a fight.

F, night of 24 Dec: 05:40:47 squad 205 was sent at a werellama (its unarmed told to
stay) and three civilians were drafted into it the same second: a stay order is
worked out when the kill order is given, so they took that order bare-handed.
07:05:16 the same with a cyclops; 10:20 three more while four agitated marmots
could reach the dwarves. The mid-fight freeze reads memory.fight, set for great
dangers only.

- No fill and no new squad while an enemy can reach the dwarves, a were is loose or
  an agitated flier is near, and `gear_draft_hold_after_days` after (the reach comes and
  goes as the gates move). Below `guard_min_soldiers` the guard is drafted anyway,
  and one unbroken danger holds the draft for `gear_draft_hold_max_days` at most (an
  enemy camped in reach for a year is no reason to stay weak).
- Never into a squad with a kill order or out on a hunt, whatever the hold says.
- A squad sent while somebody drafted lately is in it and somebody holds no weapon:
  those without one stay at the spot inside (the muster did so outdoors only)."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, _traits, abs_tick, reachable_threats
from util import is_num as _num

__all__ = ["CONFIG", "danger_here", "note_hold", "draft_hold", "out_ids", "fresh_stay"]

CONFIG = {
    "gear_draft_hold_on": True,             # (0.109.1) no draft while an enemy can reach the dwarves, never into a squad out to kill
    "gear_draft_hold_after_days": 1,        # ...nor this long after it was last seen
    "gear_draft_hold_max_days": 28,         # ...but one unbroken danger holds it no longer than this
    "gear_draft_unarmed_stay_on": True,     # (0.109.1) the drafted without a weapon stay inside when their squad is sent
    "gear_draft_fresh_days": 28,            # ...drafted this lately
}


def _conf(cfg: dict, k: str):
    return cfg.get(k, CONFIG[k])


def danger_here(s: dict, cfg: dict) -> str:
    """Why nobody is drafted now ("" if nothing is about)."""
    try:
        reach = reachable_threats(s, _traits(s), cfg)
    except Exception:  # noqa: BLE001  (no threats read: the other looks)
        reach = []
    if reach:
        return f"{len(reach)} enemy(s) can reach the dwarves"
    from planner_military_weres import were_alert, were_beasts, were_threat_rows
    if (were_alert(s) or any(w["own"] for w in were_beasts(s))
            or cfg.get("weres_spared_on", True) is not False and were_threat_rows(s)):       # (0.110: walking in or not)
        return "a werebeast is loose"
    from planner_birds import matters
    near = [t for t in _l(_d(s.get("others_on_map")).get("threats"))
            if isinstance(t, dict) and t.get("agitated") and t.get("flier") and not t.get("caged")
            and matters(t, cfg) and _num(t.get("distance_to_nearest_dwarf"))
            and t["distance_to_nearest_dwarf"] <= cfg.get("near_threat_tiles", 30)]
    return f"{near[0].get('name') or 'an agitated flier'} is near the dwarves" if near else ""


def note_hold(s: dict, memory, cfg: dict) -> None:
    """Each cycle before planning: since when the danger is here, and when it was last."""
    from planner_gear_state import gear_mem
    if memory is None or not _conf(cfg, "gear_draft_hold_on"):
        return
    m, now = gear_mem(memory), abs_tick(s)
    rec = _d(m.get("draft_hold"))
    last = rec.get("last")
    live = isinstance(last, int) and 0 <= now - last < _conf(cfg, "gear_draft_hold_after_days") * TICKS_PER_DAY
    why = danger_here(s, cfg)
    if why:
        # (a gap under two holds is the same danger: a flicker begins no new month)
        same = isinstance(last, int) and 0 <= now - last < 2 * _conf(cfg, "gear_draft_hold_after_days") * TICKS_PER_DAY
        m["draft_hold"] = {"since": rec["since"] if same and isinstance(rec.get("since"), int) else now,
                           "last": now, "why": why[:80]}
    elif rec and not live and not (isinstance(last, int)
                                   and 0 <= now - last < 2 * _conf(cfg, "gear_draft_hold_after_days") * TICKS_PER_DAY):
        m.pop("draft_hold", None)


def draft_hold(s: dict, memory, cfg: dict, have: int) -> str:
    """Why no soldier is drafted now ("": draft)."""
    if not _conf(cfg, "gear_draft_hold_on") or have < int(cfg.get("guard_min_soldiers", 3)):
        return ""
    from planner_gear_state import gear_mem
    rec, now = _d(gear_mem(memory).get("draft_hold")) if memory is not None else {}, abs_tick(s)
    since, last = rec.get("since"), rec.get("last")
    if isinstance(since, int) and now - since >= _conf(cfg, "gear_draft_hold_max_days") * TICKS_PER_DAY:
        return ""                                   # camped for a month: the fort may grow behind it
    why = danger_here(s, cfg)
    if why:
        return why
    if isinstance(last, int) and 0 <= now - last < _conf(cfg, "gear_draft_hold_after_days") * TICKS_PER_DAY:
        return f"{rec.get('why') or 'an enemy was here'}, a moment ago"
    return ""


def out_ids(cfg: dict, squads: list, proposals: list) -> set:
    """The squads out to kill, or sent this cycle: nobody is drafted into them."""
    if not _conf(cfg, "gear_draft_hold_on"):
        return set()
    out = {q.get("id") for q in squads if q.get("hunting") is not None
           or (_l(q.get("kill_ids")) and not q.get("sheltering"))}
    for p in proposals:
        a = _d(p.action)
        if a.get("type") == "squad_orders" and a.get("kill"):
            out.add(a.get("squad_id"))
        elif a.get("type") == "hunt_send":
            out |= set(_l(a.get("squad_ids")))
    return out


def fresh_stay(s: dict, memory, cfg: dict, squads: list, proposals: list) -> None:
    """The kill orders of squads with somebody unarmed, while anybody was drafted lately:
    the bridge keeps those without a weapon in hand at the spot inside (stay_at)."""
    if memory is None or not _conf(cfg, "gear_draft_unarmed_stay_on"):
        return
    now, days = abs_tick(s), _conf(cfg, "gear_draft_fresh_days")
    if not any(isinstance(t, int) and 0 <= now - t < days * TICKS_PER_DAY
               for t in _d(getattr(memory, "drafted", None)).values()):
        return
    from planner_muster import _spot, held_n, ready_n
    by, at = {q.get("id"): q for q in squads}, None
    for p in proposals:
        a = _d(p.action)
        q = by.get(a.get("squad_id"))
        if (a.get("type") != "squad_orders" or not a.get("kill") or a.get("stay_at") or q is None
                or held_n(q) is None or not 0 < ready_n(q) < int(q.get("members") or 0)):
            continue
        at = at or _spot(s, memory, cfg, proposals)
        if not at:
            return
        p.action = dict(a, stay_at=dict(at))
