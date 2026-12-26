"""(0.116) What swims in the water an ordinary cistern is filled from (lua/ai-cistern-swim.lua: the look and its rules).

Here only its word: whether it looks at all (`water_swim_on`), whether it may keep the floodgate shut for as long as the
swimmer is there, and the plug undug (`water_swim_hold_on`, on trial: that keeps a cistern from being filled), and
whether the fort is short of water, when the gate stays open whatever swims there.
"""

from __future__ import annotations

from digest import _d

__all__ = ["swim_word", "swim_held", "RULE"]

RULE = "cistern_swim"


def swim_held(st: dict) -> str:
    return str(_d(st.get("swim")).get("held") or "")


def swim_word(s: dict, st: dict, cfg: dict, proposals: list, proposal) -> None:
    """The bridge's word sent when it is not as wished (an older bridge has none)."""
    now = st.get("swim")
    if not isinstance(now, dict):
        return
    from planner_wells_caverns import shaft_water_short
    short = shaft_water_short(s, [], cfg)
    on = cfg.get("water_swim_on", True) is True and cfg.get("water_on", True) is not False
    want = {"on": on, "hold": on and cfg.get("water_swim_hold_on") is True, "dry": bool(short)}
    if all(now.get(k) is v for k, v in want.items()):
        return
    why = (f"the fort is short of water ({short}): the cistern's floodgate stays open whatever swims there" if want["dry"]
           else "the cistern's floodgate is shut while a danger swims near it" if on else "the look at the cistern's swimmers is off")
    proposals.append(proposal(RULE, {"type": "cistern_step", "swim": want}, why, 1))
