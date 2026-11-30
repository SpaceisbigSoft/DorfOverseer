"""(fix148) The cistern rule's waits and its retire cap (planner_wells'
_cistern_rule imports these inside the function).

W1: C's cistern rule asked its next step every cycle while the step only
waited ("being dug: N tiles left", "being built", "being linked": 163 times in
7 h). As waterworks does (planner_water's dig_left/build_left), the bridge's
status says what the step waits on and the step is not asked meanwhile; the
stuck sweep (planner_stuck) is the net: past its timeout it asks the step
itself, then gives the cistern up (F's "69 tiles left" unchanged for 2 h).
The filling and plug steps are still asked every cycle: the step itself runs
the leak guard, the dry-source and level-still clocks and the reopen.

W3: the bridge retires at most CISTERN_RETIRE_MAX cisterns the AI retired
itself (lua/ai-builder-cistern-status.lua cistern_retire); past it every retire
is refused, so none is asked and it is said once a cycle (a note: the cistern
rule asks nothing of the player; the stuck sweep's Needs-you line is the one).
"""

from __future__ import annotations

__all__ = ["cistern_waits", "cistern_retire", "retire_capped"]


def _count(v) -> int | None:
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def cistern_waits(st: dict) -> str | None:
    """What the cistern's step only waits on now, as the bridge's status reads
    it, else None (ask it). An older bridge's status (no dig_left, no
    well_built) is asked as before."""
    stage = st.get("stage")
    left = _count(st.get("dig_left"))
    if stage in ("digging", "hole") and left is not None and left > 0:
        return f"{left} tile(s) left to dig"
    if (stage == "building" and st.get("gate") in ("planned", "shut", "open") and st.get("lever") in ("planned", "built")
            and "planned" in (st.get("gate"), st.get("lever"))):
        return "being built: " + " and ".join(w for w, k in (("the floodgate", "gate"), ("the lever", "lever"))
                                              if st.get(k) == "planned")
    if stage == "linking" and st.get("link_pending") and not st.get("linked"):
        return "a dwarf is to link its lever"
    if stage == "well" and st.get("well_built") is False:
        return "its well being built"
    return None


def retire_capped(st: dict) -> bool:
    """The AI has retired as many cisterns as the bridge allows (an older bridge: never)."""
    n, cap = _count(st.get("retired_by_ai")), _count(st.get("retire_max"))
    return n is not None and cap is not None and n >= cap


def cistern_retire(st: dict, proposals: list, notes: list, p) -> None:
    """A retire proposed, unless at the bridge's cap: then said once, not asked."""
    if retire_capped(st):
        if not any(isinstance(x, str) and "the AI has retired" in x for x in notes):
            notes.append(f"the AI has retired {st.get('retired_by_ai')} cisterns already (the bridge's limit): this "
                         f"one is left as it is ({p.reason})")
        return
    proposals.append(p)
