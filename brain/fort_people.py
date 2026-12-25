"""(0.110, 1.13) The fort's people, those out on a mission too.

dwarves.total counts the citizens on the map. With 20 to 27 of 100 out on a raid (54 pillages and
12 raids in the night of 24 Dec) the week's numbers fell by a quarter and rose again: a wave of
"migrants" as a squad came home, a small fort "young" again while its soldiers were away, the
population's year starting anew, a fort with everybody out read as fallen. fort_people() counts
both (planner_recovery.fort_pop, dwarves.away); what is measured of those at home (stress, idle
hands) stays over those at home. Switch: missions_away_ours_on.
"""

from __future__ import annotations

__all__ = ["fort_people"]


def fort_people(s: dict):
    """The citizens, on the map or away on a mission; dwarves.total as it reads when the switch is off
    or nothing of the missions was read."""
    dw = s.get("dwarves") if isinstance(s, dict) else None
    n = dw.get("total") if isinstance(dw, dict) else None
    if not isinstance(n, int) or isinstance(n, bool) or n < 0:
        return n
    try:
        from planner_messenger import on
        if not on("missions_away_ours_on"):
            return n
        from planner_recovery import soldiers_away
        off = dw.get("away")
        off = off if isinstance(off, int) and not isinstance(off, bool) and off >= 0 else soldiers_away(s)
        return n + off
    except Exception:  # noqa: BLE001  (never less than what is on the map)
        return n
