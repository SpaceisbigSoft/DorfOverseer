"""(0.109.5) Squads that lost their barracks to a failed move.

Until 0.109.5 every move to an emptier barracks (gear_barracks_move) ended with
the squad in NO barracks: DFHack takes the zone off the squad's own list and
leaves an empty row in the zone's, the bridge read that row as "still there" and
undid the new one too. Forts A and B, 24 Dec: squads 189, 211, 218 and 192, 201,
215 listed in 2 to 5 barracks and using none, for 2 to 5 years, skill 0.0 to 1.5
(215: 15.1, trained before its move); squads with one barracks 22 to 40.

The bridge now reports such rows apart (`left`). A squad of the AI's in them alone
is given a barracks again (planner_military's barracks_assign). Any other squad's
is left as it is: taking a squad out of a barracks by hand looks the same.
"""

from __future__ import annotations

from digest import _d, _l

__all__ = ["left_alone"]


def left_alone(mil: dict, squads: list, memory, cfg: dict) -> set:
    """The squads with an empty row only that barracks_assign passes by, as it did before."""
    left = {i for b in _l(_d(mil).get("barracks")) if isinstance(b, dict) for i in _l(b.get("left"))}
    if not left or not cfg.get("barracks_left_on", True):
        return left
    from planner_gear_state import ai_squad_ids
    return left - set(ai_squad_ids(memory, squads))
