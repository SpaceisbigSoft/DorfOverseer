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

from digest import _d

__all__ = ["cistern_waits", "cistern_retire", "retire_capped", "cistern_shut_now", "cistern_relink",
           "unlinked", "link_wanted", "RELINK_FIRST_DAYS", "RELINK_MAX_DAYS", "cistern_never_waits", "cistern_stalled"]

RELINK_FIRST_DAYS = 7           # a link made and lost again: asked again after this, doubling
RELINK_MAX_DAYS = 84
STALL_TOLD_DAYS = 7            # (0.119) no water that long: told
LINK_MECHANISMS = 2


def _count(v) -> int | None:
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def link_wanted(st: dict) -> bool:
    """(0.118d) The floodgate's lever link is still to be made and no job for it waits: it takes 2 free mechanisms."""
    if st.get("link_pending") or st.get("linked"):
        return False
    return st.get("stage") in ("building", "linking") or unlinked(st)


def cistern_waits(st: dict) -> str | None:
    """What the cistern's step only waits on now, as the bridge's status reads
    it, else None (ask it). An older bridge's status (no dig_left, no
    well_built) is asked as before."""
    stage = st.get("stage")
    left = _count(st.get("dig_left"))
    if stage in ("digging", "hole") and left is not None and left > 0 and not _count(st.get("dig_again")):     # (0.118y) marks lost: asked
        return f"{left} tile(s) left to dig"
    if (stage == "building" and st.get("gate") in ("planned", "shut", "open") and st.get("lever") in ("planned", "built")
            and "planned" in (st.get("gate"), st.get("lever"))):
        return "being built: " + " and ".join(w for w, k in (("the floodgate", "gate"), ("the lever", "lever"))
                                              if st.get(k) == "planned")
    # (0.118d) asked without them it was refused, and each refusal held the next asking longer (15 days: 2 lay free meanwhile)
    free = _count(st.get("mechanisms_free"))
    # (0.118q) not before both stand: the lever itself is made of the one that lies free (0.118p: nor once one is gone again)
    if stage in ("building", "linking") and st.get("gate") in ("shut", "open") and st.get("lever") == "built" \
            and free is not None and free < LINK_MECHANISMS and link_wanted(st):
        return f"its lever's link takes {LINK_MECHANISMS} free mechanisms, {free} there"
    if stage == "linking" and st.get("link_pending") and not st.get("linked"):
        return "a dwarf is to link its lever"
    if stage == "well" and st.get("well_built") is False:
        return "its well being built"
    return None


def unlinked(st: dict) -> bool:
    """(0.109.2) Past the linking stage, the floodgate standing and no lever driving it."""
    return st.get("lever_linked") is False and st.get("gate") in ("open", "shut")


def cistern_shut_now(st: dict) -> str | None:
    """(0.109.2) Why the floodgate must be shut this cycle, else None: open and
    not closed all round, or with water already over the cistern (`leak_now`,
    read by every report; it was seen only by the step, which waits its 2 days
    and more after an answer to wait). None with no lever linked: a pull shuts
    nothing then, and its refusal would hold the shut once the lever is back."""
    if st.get("gate") != "open" or st.get("lever_linked") is False:
        return None
    if st.get("leak_now"):
        return f"water is getting out of the cistern (over it at {st['leak_now']}): shut its floodgate now"
    if st.get("sealed_now") is False:
        return ("the cistern's floodgate is open and it isn't closed where the water goes "
                f"({st.get('unsealed')}): shut it now")
    return None


def cistern_never_waits(p, r) -> bool:
    """(0.109.2) An answer that books no wait: the floodgate's shut (its pull
    failed: asked again next cycle, water is coming in). A `rejected` shut
    (nothing to shut, no lever) is a refusal like any other.
    (0.110 r3) And the lake reserve's "wait" (its search a slice further, a level of its shaft being dug, a lever pulled,
    its shaft being closed): booked, each cost 2 to 7 days, so a search of 20 slices and a shaft of 40 levels took
    years. Not so while it waits for the cavern itself (a danger, the lake, leave, a hole in its rock)."""
    a = _d(getattr(p, "action", None))
    if a.get("type") == "lake_cistern":
        r = _d(r)
        return r.get("waiting") is True and (r.get("shutting") is True or not any(
            r.get(k) for k in ("danger", "lake_bad", "asks_cavern", "open_at")))
    if a.get("type") == "cistern_step" and _d(r).get("swim") is True:      # (0.116) a danger swims by its plug: looked at each cycle
        return True
    if a.get("type") == "cistern_step" and _d(r).get("mechanisms_needed") and not _d(r).get("out_of_reach"):
        n = _count(_d(r).get("free_mechanisms"))                             # (0.118d) the stuck sweep's asking: cistern_waits holds it
        return n is not None and n < LINK_MECHANISMS
    return a.get("type") == "cistern_step" and a.get("shut") is True and not _d(r).get("rejected")


def cistern_relink(s: dict, st: dict, cfg: dict, proposals: list, notes: list, proposal) -> None:
    """(0.109.2) A lever or its link lost once the cistern is built (or its water
    coming in): asked for again a step a cycle (the lever placed, then linked;
    lua/ai-builder-cistern-status.lua cistern_relink), not only noted. A link
    made and lost again waits RELINK_FIRST_DAYS, doubling to RELINK_MAX_DAYS."""
    if not unlinked(st) or not cfg.get("cistern_relink_done_on", True):
        return
    if st.get("link_pending") or st.get("lever") == "planned":
        notes.append("the cistern's lever is being " + ("linked to its floodgate again" if st.get("link_pending")
                                                          else "built again"))
        return
    if _d(s.get("others_on_map")).get("threats_that_can_reach_dwarves"):
        return
    n, days = _count(st.get("relinks")) or 0, _count(st.get("relink_days"))
    if n and days is not None:
        wait = min(RELINK_MAX_DAYS, RELINK_FIRST_DAYS * 2 ** min(n - 1, 10))
        if days < wait:
            notes.append(f"the cistern's lever link was lost again ({n} time(s)): asked again in {wait - days} day(s)")
            return
    what = "link its lever to the floodgate again" if st.get("lever") == "built" else "place its lever again"
    proposals.append(proposal("cistern", {"type": "cistern_step", "relink": True},
                              f"no lever works the cistern's floodgate ({st.get('gate')}, {st.get('depth') or 0}/7 deep): "
                              + what, 3 if st.get("gate") == "open" else 4))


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


def cistern_stalled(st: dict, proposals: list, notes: list, proposal) -> bool:
    """(0.119) Its gate open, water by its plug, and it does not rise (28 Dec 2026: 0/7 for 68 days, "filling" to the end).
    The bridge counts the days and wakes the water at each step; past its limit (`stall_dead`) the cistern is retired and
    another planned. True: nothing more is asked of it this cycle. No lever: it can't be shut, the relink comes first."""
    days = _count(st.get("stalled"))
    if days is None or days < STALL_TOLD_DAYS:
        return False
    what = f"the cistern takes no water: {st.get('depth') or 0}/7 for {days} days, its gate open and water beside its plug"
    if st.get("stall_dead") is not True or unlinked(st):
        notes.append(f"{what}: the AI has the game look at that water again, then retires it and plans another")
        return False
    cistern_retire(st, proposals, notes, proposal(
        "cistern", {"type": "cistern_step", "retire": True, "why": f"it took no water for {days} days"},
        f"{what}: retire it, its floodgate shut; another is planned elsewhere", 4))
    return True
