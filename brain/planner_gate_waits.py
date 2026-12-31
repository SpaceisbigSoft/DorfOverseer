"""(fix148, B7 and B8) Two gate checks kept out of planner_gates (its names
and top-level code are pinned, tests/test_r7_d5.py):

- lever_serving: an unlinked AI gate lever that serves an entrance (the
  report's entrances.unlinked_levers) holds place_gate_lever, which the
  bridge would refuse; mechanisms ordered when the link waits on them.
- ground_refused_near: fortify's refusal for the ground (a stair up: walls
  and doors can't stand on it) filed under a spot near this one holds it.
- (G2) link_jobs_rule / link_cause: an AI gate lever's link job that stalls
  (lever 223 on fort A, 2 Dec: built, its one job the link to the cavern
  way's drawbridge 419, for months) gets a remedy and a reason that names
  the cause."""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, ask_player, queued


def lever_serving(s: dict, e: dict, free, proposals: list) -> bool:
    """(fix148 B7) Is an unlinked AI gate lever there for this entrance (the
    report's entrances.unlinked_levers, its `serves`)? The bridge refuses
    place_gate_lever while one is (lua/ai-gates.lua lever_waiting_for), and
    the brain's free levers leave out one with a job (its link waiting on
    mechanisms): B (30 Nov) asked for a new lever 7.5 times an hour. Then no
    new lever: mechanisms ordered when they are what the link waits for (2,
    the link's), nothing else (the lever is being built, or its link is)."""
    eid = e.get("id")
    for lv in _l(_d(s.get("entrances")).get("unlinked_levers")):
        if not (isinstance(lv, dict) and eid is not None and eid in _l(lv.get("serves"))):
            continue
        if lv.get("built") and isinstance(free, int) and free < 2 and not queued(s, {"mechanisms"}):
            proposals.append(Proposal("mechanisms", {"type": "work_order", "recipe": "mechanisms",
                                                     "amount": 2 - free},
                                      f"{2 - free} mechanism(s) to link the AI gate lever {lv.get('id')} "
                                      f"to the gate at the {e.get('kind')} entrance ({free} free)", 6,
                                      is_order=True))
        return True
    return False


GROUND_REFUSAL = "can't stand on"      # fortify's line_blocked: "the way in at xN yN is a stair up, which ..."
LINK_CANCEL_NOTES = "gate_link_cancel_notes"


def link_cancel_key(lever, target, load: str) -> str:
    return f"lever:{lever}>{target}@{load}"


def link_failure(memory, lever, target, load, receipts=None) -> tuple:
    failures = _d(getattr(memory, "gate_failures", None))
    ticks = _d(getattr(memory, "gate_failure_ticks", None))
    key = f"lever:{lever}>{target}"
    if isinstance(load, str) and load:
        cancelled = link_cancel_key(lever, target, load)
        if cancelled in failures:
            key = cancelled
    why, when = failures.get(key), ticks.get(key)
    for cancellation in _l(receipts):
        row = _d(cancellation)
        if row.get("lever") == lever and row.get("target") == target and type(row.get("tick")) is int:
            if type(when) is not int or row["tick"] > when:
                why, when = f"the link job {row.get('job')} was cancelled", row["tick"]
    return why, when


def ground_refused_near(s: dict, e: dict, memory, cfg: dict, now: int):
    """(fix148 B8) A fortify refusal for the ground itself (a stair up, a
    ramp: walls and doors can't stand on it) filed under an entrance spot
    near this one (3 tiles, same level) and still waiting: its reason, else
    None. The scan's first tile of a way in moves a tile as the map changes
    (B, 30 Nov: y129, then y128), and the moved spot was tried again at once,
    refused for the same stair."""
    from planner_retry_wait import retry_wait
    from planner_gates import _near_spot
    fails = _d(getattr(memory, "gate_failures", None))
    ticks = _d(getattr(memory, "gate_failure_ticks", None))
    for sp, why in fails.items():
        if ":" in str(sp) or GROUND_REFUSAL not in str(why):
            continue
        when = ticks.get(sp)
        if not (isinstance(when, int) and _near_spot(e, [sp])):
            continue
        if 0 <= now - when < retry_wait(s, memory, sp, cfg["gate_retry_ticks"]):
            return why
    return None


# (G2) a link job standing this many game days, not suspended, the linker able to walk there:
# cancelled (the lever free again, the link asked again after gate_retry_ticks) and said
LINK_STALL_DAYS = 14


def _link_age(s: dict, memory, lid, job_id, load) -> int:
    """(G2) Game days this lever's link job (by its id) has been seen standing."""
    from planner_backoff import repeat_book
    from planner_core import abs_tick, TICKS_PER_DAY
    now = abs_tick(s)
    book = repeat_book(memory, "lever_link")
    rec = _d(book.get(str(lid)))
    if rec.get("job") != job_id or rec.get("load") != load or not isinstance(rec.get("at"), int) or now < rec["at"]:
        rec = {"job": job_id, "load": load, "at": now}
        book[str(lid)] = rec
    for k in [k for k, v in book.items() if not isinstance(v, dict) or not isinstance(v.get("at"), int)
              or not 0 <= now - v["at"] < 336 * TICKS_PER_DAY]:
        book.pop(k, None)
    return (now - rec["at"]) // TICKS_PER_DAY


def _link_levers(s: dict):
    """The unlinked AI gate levers with a link job: [(lever, link)]."""
    out = []
    for lv in _l(_d(s.get("entrances")).get("unlinked_levers")):
        link = _d(lv.get("link")) if isinstance(lv, dict) else {}
        if link and isinstance(lv.get("id"), int):
            out.append((lv, link))
    return out


def link_verdict(lv: dict, link: dict, days: int, free=None):
    """(G2) (remedy, cause) for a lever's link job: remedy "cancel",
    "unsuspend" or None (it waits); cause in words."""
    lid, tid = lv.get("id"), link.get("target")
    what = link.get("target_kind") or "gate"
    if tid is None and link.get("target_missing") is True:
        return "cancel", f"lever {lid}'s link job has no target"
    if link.get("way"):
        return "cancel", (f"lever {lid}'s link job is for the cavern way's own {what} {tid}: the way links its "
                          "own lever to it, and the AI gate lever's linker never gets there (the way's gate shut "
                          "between them)")
    if link.get("reach") is False:
        return "cancel", (f"no dwarf can walk from lever {lid} to the {what} {tid} (another walk group): the "
                          "linker can't get there")
    if link.get("suspended"):
        if days >= LINK_STALL_DAYS:
            return "cancel", f"lever {lid}'s link job to the {what} {tid} was suspended again for {days} days"
        return "unsuspend", f"lever {lid}'s link job to the {what} {tid} is suspended"
    if days >= LINK_STALL_DAYS:
        who = "a mechanic holds it" if link.get("worker") else "no mechanic has taken it"
        mech = f", {free} mechanism(s) free" if isinstance(free, int) else ""
        return "cancel", (f"lever {lid}'s link job to the {what} {tid} has stood {days} days ({who}{mech}): "
                          "something on the way holds the linker (a shut gate? the mechanisms out of reach?)")
    who = "a mechanic is on it" if link.get("worker") else "waiting for a mechanic"
    return None, f"lever {lid}'s link job to the {what} {tid} ({who}, {days} day(s))"


def link_cause(s: dict, memory, target) -> str | None:
    """(G2) Why the drawbridge or gate `target` still waits for its lever's link (a short text), or None."""
    for lv, link in _link_levers(s):
        if link.get("target") == target:
            from planner_core import abs_tick, TICKS_PER_DAY
            rec = _d(_d(_d(getattr(memory, "repeat_book", None)).get("lever_link")).get(str(lv["id"])))
            same_job = rec.get("job") == link.get("job_id") and rec.get("load") == link.get("load")
            days = (abs_tick(s) - rec["at"]) // TICKS_PER_DAY if same_job and isinstance(rec.get("at"), int) else 0
            return link_verdict(lv, link, max(0, days), _d(s.get("entrances")).get("free_mechanisms"))[1]
    return None


def link_jobs_rule(s: dict, memory, proposals: list, notes: list) -> bool:
    """(G2) Each AI gate lever's link job looked at: a link to the cavern
    way's own piece, to a gate the linker can't walk to, or one standing
    LINK_STALL_DAYS cancelled (the lever free again; a link to a gate of the
    gates' asked again after gate_retry_ticks); a suspended one resumed. One
    step a cycle; a refusal held by the attempt ledger. True when proposed."""
    from planner_gate_jobs import ledger_held
    if memory is None:
        return False
    entrances = _d(s.get("entrances"))
    current_load = entrances.get("link_load")
    if isinstance(current_load, str) and current_load:
        for notice in _d(memory.repeat_book.pop(LINK_CANCEL_NOTES, None)).values():
            if _d(notice).get("load") == current_load and isinstance(notice.get("text"), str):
                ask_player(notes, notice["text"])
    free = entrances.get("free_mechanisms")
    for lv, link in _link_levers(s):
        lid, tid = lv["id"], link.get("target")
        job_id, load = link.get("job_id"), link.get("load")
        target_missing = tid is None and link.get("target_missing") is True
        if type(job_id) is not int or not (type(tid) is int or target_missing) or not isinstance(load, str) or not load:
            continue
        days = _link_age(s, memory, lid, job_id, load)
        remedy, cause = link_verdict(lv, link, days, free)
        if remedy is None:
            continue
        act = {"type": "free_gate_jobs", "link_lever": lid, "link_job": job_id, "link_load": load}
        if target_missing:
            act["link_target_missing"] = True
        else:
            act["link_target"] = tid
        serves = [i for i in _l(lv.get("serves")) if isinstance(i, int)]
        if serves:
            act["entrance_id"] = serves[0]
        if remedy == "cancel":
            act["cancel_link"] = True
            if not target_missing and not link.get("way"):
                act["link_retry"] = True
        ent = next((x for x in _l(_d(s.get("entrances")).get("entrances"))
                    if isinstance(x, dict) and x.get("id") == act.get("entrance_id")), None)
        held = ledger_held(memory, s, act, ent)       # (by the spot select() stamps)
        if held:
            notes.append(f"gate_lever: {cause}; the fix was refused ({str(_d(held[1]).get('w') or '')[:60]}): "
                         f"asked again in {held[0]} day(s)")
            continue
        words = "cancel this link job" if remedy == "cancel" else "resume it"
        proposals.append(Proposal("gate_lever", act, f"{cause}: {words}", 3))
        return True
    return False
