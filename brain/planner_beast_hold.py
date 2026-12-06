"""(0.105.143) The squads a cavern beast's kill plan holds (planner_threats
_beast_hunt), kept from the "no more threats" recall (planner_military)."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, abs_tick


BEAST_POST_DAYS = 3     # (0.105.143) a beast hunt's posted squads are kept at most this long before the fight


def recall_kept(s: dict, memory, cfg: dict | None = None) -> set:
    """The squads "no more threats" leaves on their post (planner_military):
    the beast hunt's (beast_hunt_squads) and (R37 item4) the ones standing at
    a cursed dwarf's door-room cell over the change (planner_moon_guard);
    (item11) every AI-ordered squad while a hostile that killed a citizen in
    the last game day lives (planner_killer_hold)."""
    from planner_moon_guard import moon_guard_squads
    from planner_killer_hold import killer_hold_squads    # (item11) a citizen's killer still on the map
    return beast_hunt_squads(s, memory, cfg) | moon_guard_squads(s, memory) | killer_hold_squads(s, memory)


def beast_hunt_squads(s: dict, memory, cfg: dict | None = None) -> set:
    """(0.105.143) The squads the cavern beast's kill plan (planner_threats
    _beast_hunt) has posted at the cavern door or sent at it: "no more
    threats" leaves them be (a sealed beast reaches nobody, so the recall
    took them off their post every cycle: C 29 Nov 21:56-21:58). While the
    seal is open for the fight, and while posting, for BEAST_POST_DAYS at most."""
    h = getattr(memory, "beast_hunt", None) if memory is not None else None
    if not isinstance(h, dict):
        return set()
    ids = {i for i in _l(h.get("squads")) if isinstance(i, int)}
    if h.get("stage") == "open":
        return ids
    if h.get("stage") == "posting":
        now, since = abs_tick(s), h.get("posted")
        days = _d(cfg).get("beast_post_days", BEAST_POST_DAYS)
        if isinstance(now, int) and isinstance(since, int) and 0 <= now - since < days * TICKS_PER_DAY:
            return ids
    return set()
