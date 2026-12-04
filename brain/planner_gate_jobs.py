"""(0.105.115 item20) planner_gate_jobs: a planned gate's suspended jobs
resumed (planner_gates._gate_parts_rule's free_gate_jobs) paced when DF
suspends them again. Kept out of planner_gates, whose names are pinned
(tests/test_r7_d5.py)."""

from __future__ import annotations

from digest import _d, _l
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, abs_tick

__all__ = ["GATE_JOBS_TRIES", "GATE_JOBS_PACE_DAYS", "GATE_JOBS_REAL_MINUTES", "gate_jobs_paced",
           "GATE_JOBS_LOUD_DAYS", "GATE_REPLAN_DAYS", "jobs_words", "ledger_held", "gate_jobs_step", "replanned",
           "way_wait_note"]

# (0.105.115 item20) B, 25 Nov (2.5 h): free_gate_jobs at the hatch over the surface entrance
# 131 times, every second game day (~50 s): "unsuspended 1" 100 times (DF suspends the job
# again: what holds it is past what the AI sees) and 31 "no suspended job at the 1 piece(s)
# planned there". The same pieces resumed GATE_JOBS_TRIES times: then once every
# GATE_JOBS_PACE_DAYS game days or GATE_JOBS_REAL_MINUTES real minutes (the longer), in peace;
# at once again when the pieces planned there change or danger is about
GATE_JOBS_TRIES = 3
GATE_JOBS_PACE_DAYS = 7
GATE_JOBS_REAL_MINUTES = 10


def gate_jobs_paced(s: dict, e: dict, memory) -> bool:
    """(item20) Is this entrance's free_gate_jobs to wait (the same pieces
    resumed GATE_JOBS_TRIES times lately, in peace)? Counts the try when not."""
    if memory is None or not isinstance(e.get("id"), int):
        return False
    from planner_backoff import repeat_book, real_ticks
    from planner_refusal_streak import danger
    book = repeat_book(memory, "gate_jobs")
    # (0.105.148 B3) by the entrance's spot: its id is a list place a rescan renumbers
    k = f"{e.get('x')},{e.get('y')},{e.get('z')}" if isinstance(e.get("x"), int) else str(e["id"])
    ids = sorted(i for i in _l(e.get("pending_ids")) if isinstance(i, int))
    now = abs_tick(s)
    rec = _d(book.get(k))
    same = rec.get("ids") == ids and isinstance(rec.get("at"), int) and 0 <= now - rec["at"]
    pace = max(GATE_JOBS_PACE_DAYS * TICKS_PER_DAY, real_ticks(s, GATE_JOBS_REAL_MINUTES))
    if (same and int(rec.get("n") or 0) >= GATE_JOBS_TRIES and now - rec["at"] < pace
            and not danger(memory, s, PLANNER_CONFIG)):
        return True
    if same and now - rec["at"] < PLANNER_CONFIG["rule_cooldown_ticks"]:
        return False        # the rule's cooldown holds it: the same try, not counted again
    book[k] = {"ids": ids, "n": int(rec.get("n") or 0) + 1 if same else 1, "at": now}
    for kk in [x for x, v in book.items() if not isinstance(v, dict) or not isinstance(v.get("at"), int)
               or not 0 <= now - v["at"] < 336 * TICKS_PER_DAY]:
        book.pop(kk, None)
    return False


# (G2) Fort A, 2 Dec (0.105.149): "the door planned at the cavern entrance ... has waited 442 / 488 /
# 541 / 588 days with N free: resume its suspended building job", every ~10 real minutes for hours,
# each refused "no suspended job at the 1 piece(s) planned there"; the planned door was never built
# and a forgotten beast came in that way. Now: the report says what each planned piece's jobs are
# (entrances[].pending_jobs: suspended, active, none); a piece with no job at all (a dead plan) is
# cancelled and the gate planned again (free_gate_jobs replan), one whose job stands unsuspended is
# not "resumed" (nothing is suspended), and past GATE_JOBS_LOUD_DAYS any of them gets the loud line
# and the replan. A refusal is held by the attempt ledger (planner_attempts), which gate_jobs, a
# critical rule, never consulted through the streak's wait.
GATE_JOBS_LOUD_DAYS = 30
GATE_REPLAN_DAYS = 7


def jobs_words(pj: dict) -> str:
    """"1 with no job at all, 1 whose job stands unsuspended" (pending_jobs said)."""
    pj = _d(pj)
    bits = []
    if (pj.get("suspended") or 0) > 0:
        bits.append(f"{pj['suspended']} suspended")
    if (pj.get("active") or 0) > 0:
        bits.append(f"{pj['active']} whose job stands unsuspended (no builder has come)")
    if (pj.get("none") or 0) > 0:
        bits.append(f"{pj['none']} with no building job at all")
    return ", ".join(bits)


def ledger_held(memory, s: dict, act: dict, e: dict | None = None):
    """(G2) The attempt ledger's hold of this free_gate_jobs (days, record), or
    None. gate_jobs is critical (never held by the streak's wait), so a
    refusal booked in the ledger is consulted here. e: the entrance, whose
    spot select() stamps on the action (the ledger's key is by the spot)."""
    if e is not None and "entrance_spot" not in act and all(isinstance(e.get(c), int) for c in ("x", "y", "z")):
        act = dict(act, entrance_spot=f"{e['x']},{e['y']},{e['z']}")
    try:
        from planner_attempts import ledger_wait
        from planner_core import Proposal
        return ledger_wait(memory, Proposal("gate_jobs", act, "", 3), s, abs_tick(s))
    except Exception:  # noqa: BLE001  (the ledger unreadable: not held)
        return None


def _replan_paced(s: dict, e: dict, memory) -> bool:
    """(G2) The same pieces replanned lately (GATE_REPLAN_DAYS game days or
    GATE_JOBS_REAL_MINUTES real minutes, the longer)? Counts the try when not."""
    if memory is None:
        return False
    from planner_backoff import repeat_book, real_ticks
    book = repeat_book(memory, "gate_replan")
    k = f"{e.get('x')},{e.get('y')},{e.get('z')}"
    ids = sorted(i for i in _l(e.get("pending_ids")) if isinstance(i, int))
    now = abs_tick(s)
    rec = _d(book.get(k))
    pace = max(GATE_REPLAN_DAYS * TICKS_PER_DAY, real_ticks(s, GATE_JOBS_REAL_MINUTES))
    if rec.get("ids") == ids and isinstance(rec.get("at"), int) and 0 <= now - rec["at"] < pace:
        return True
    book[k] = {"ids": ids, "at": now}
    for kk in [x for x, v in book.items() if not isinstance(v, dict) or not isinstance(v.get("at"), int)
               or not 0 <= now - v["at"] < 336 * TICKS_PER_DAY]:
        book.pop(kk, None)
    return False


def gate_jobs_step(s: dict, e: dict, memory, free, word: str, where: str, proposals: list, notes: list,
                   ai_plan: bool = False, propose: bool = True) -> bool:
    """(G2) The planned gate piece at entrance e waits (closing_days at least
    planner_gates.GATE_PART_STUCK_DAYS) with parts free: the step its jobs
    call for. True when it proposed or held one (the rule's one a cycle)."""
    from planner_core import Proposal, ask_player
    days = e["closing_days"]
    pj = _d(e.get("pending_jobs"))
    known = all(isinstance(pj.get(k), int) for k in ("suspended", "active", "none"))
    dead = known and pj["suspended"] == 0 and pj["none"] > 0
    standing = known and pj["suspended"] == 0 and pj["none"] == 0 and pj["active"] > 0
    # (G2 fix2) only with the jobs known (this bridge's report): an older report keeps the resume
    long_wait = known and days >= GATE_JOBS_LOUD_DAYS
    act = {"type": "free_gate_jobs", "entrance_id": e["id"]}
    if ai_plan:
        act["ai_plan"] = True
    jw = jobs_words(pj) if known else ""
    if long_wait or dead:
        act["replan"] = True
        if long_wait:
            line = (f"LONG WAIT: the {word} planned at {where} has waited {days} days with {free} free"
                    + (f" ({jw})" if jw else "") + ": resuming its jobs did nothing, so the AI cancels that "
                    "plan and plans the gate there again; if it stays unbuilt, look at the spot (out of reach "
                    "of the builders? a gate shut between them and it?)")
            ask_player(notes, line)
        else:
            line = (f"the {word} planned at {where} has no building job at all after {days} days (a dead "
                    "plan: nothing to resume): the AI cancels it and plans the gate there again")
            notes.append(line)
        if not propose:
            return False
        held = ledger_held(memory, s, act, e)
        if held:
            rec = _d(held[1])
            notes.append(f"gate_jobs: the replan at {where} was refused ({str(rec.get('w') or 'refused')[:80]}): "
                         f"asked again in {held[0]} day(s), sooner if the fort changes")
            return True
        if _replan_paced(s, e, memory):
            return True                 # replanned lately: the next scan shows the new plan
        proposals.append(Proposal("gate_jobs", act, line if long_wait else
                                  f"the {word} planned at {where} has no building job (a dead plan, {days} "
                                  "days): cancel it and plan the gate again", 2 if long_wait else 3))
        return True
    if standing:
        notes.append(f"the {word} planned at {where} has waited {days} days though {free} {word}(s) are "
                     f"free: its building job stands unsuspended, so there is nothing to resume; no builder "
                     f"has come (the spot out of reach?); at {GATE_JOBS_LOUD_DAYS} days the AI plans it again")
        return False
    # suspended (or an older bridge: the jobs unknown): resumed, paced (item20) and held by the ledger
    from planner_gates import GATE_PART_STUCK_DAYS
    handled = False
    if propose:
        held = ledger_held(memory, s, act, e)
        if held:
            rec = _d(held[1])
            notes.append(f"gate_jobs: resuming the jobs at {where} was refused ({str(rec.get('w') or 'refused')[:80]}): "
                         f"asked again in {held[0]} day(s), sooner if the fort changes")
            handled = True
        elif gate_jobs_paced(s, e, memory):
            handled = True              # (item20) resumed lately and suspended again: later
        else:
            proposals.append(Proposal("gate_jobs", act,
                                      f"the {word} planned at {where} has waited {days} days "
                                      f"with {free} free: resume its suspended building job", 3))
            handled = True
    if days >= 2 * GATE_PART_STUCK_DAYS:
        ask_player(notes, f"a {word} planned at {where} has waited {days} days though "
                          f"{free} {word}(s) are free, one more was made and the suspended jobs "
                          "on what the AI planned there resumed: something the AI can't see holds it (the spot blocked?); the AI "
                          "keeps it planned and maps the entrances again each week")
    else:
        notes.append(f"a {word} planned at {where} has waited {days} days though "
                     f"{free} {word}(s) are free: one more is made and its suspended building "
                     "job resumed")
    return handled


def replanned(memory, state: dict, a: dict, r: dict, now: int) -> None:
    """(G2) free_gate_jobs cancelled the AI's plan at an entrance (r.cancelled):
    what the AI remembers building there forgotten, so the gate rule plans it
    again once the next scan reads the entrance open."""
    from planner_entrance_spots import _action_spot
    spot = _action_spot(state, a)
    memory.rescan_entrances = True
    if not spot:
        return
    try:
        x, y, z = (int(v) for v in str(spot).split(","))
    except ValueError:
        return
    from planner_gates import _near_spot
    e = {"x": x, "y": y, "z": z}
    fort = getattr(memory, "gates_fortified", None)
    if isinstance(fort, dict):
        for sp in [sp for sp in fort if _near_spot(e, [sp])]:
            fort.pop(sp, None)
            _d(getattr(memory, "gates_fortified_ticks", None)).pop(sp, None)
    req = getattr(memory, "gate_doors_requested", None)
    if isinstance(req, list):
        req[:] = [sp for sp in req if not _near_spot(e, [sp])]
    extra = getattr(memory, "gate_part_extra", None)
    if isinstance(extra, dict):
        for k in [k for k in extra if str(k).split("|")[0] == spot]:
            extra.pop(k, None)


def way_wait_note(s: dict, e: dict, where: str, notes: list) -> None:
    """(G2) An entrance on the cavern way, closing on the way's own pieces
    (the scan's way_waiting / way_unworked: the way builds and works them, the
    gates resume and replan nothing there): said once it has waited
    GATE_JOBS_LOUD_DAYS, loud, with the way's own state."""
    from planner_core import ask_player
    days = e.get("closing_days")
    if not (e.get("cavern_way") and isinstance(days, int) and days >= GATE_JOBS_LOUD_DAYS):
        return
    bits = [f"{n} {k}" for k, n in sorted(_d(e.get("way_waiting")).items()) if isinstance(n, int) and n > 0]
    if _l(e.get("way_unworked")):
        bits.append("its drawbridge's lever link")
    if not bits:
        return
    st = _d(s.get("cavern_way")).get("state")
    ask_player(notes, f"LONG WAIT: {where} is the cavern way's, and its own " + ", ".join(bits)
               + f" has waited {days} days unbuilt" + (f" (the cavern way reads '{st}')" if st else "")
               + ": the cavern way builds them (its builders go through its gate), the gates plan nothing "
               "there; until then that way into the caverns is open")
