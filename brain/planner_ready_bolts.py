"""Ask for a dedicated pile at a working War-hold firing deck."""

from digest import _d
from planner_core import Proposal, TICKS_PER_DAY
from planner_siege_lane import lane_quiet

CONFIG = {"ready_bolts_on": True}
RETRY_DAYS = (1, 1, 1, 2, 4, 8, 16, 28)  # A guess for how often to recheck a blocked flank.
READINESS_REASONS = {
    "ready bolts wait for calm",
    "the saved bolt flank is unavailable",
    "no covered flank and clear loader behind the firing deck",
    "no covered ammunition source",
    "ready bolt pile could not be checked",
}


def is_readiness_wait(action, reason):
    return (action.get("type") == "defence_work" and action.get("kind") == "ready_bolts"
            and str(reason or "").removeprefix("wait: ") in READINESS_REASONS)


def wanted(ctx):
    from planner_construct import wings_wanted
    return (ctx.cfg.get("ready_bolts_on", CONFIG["ready_bolts_on"])
            and ctx.cfg.get("defence_loaded_on", True) and wings_wanted(ctx.traits, ctx.cfg))


def offer(s, ctx, proposals, notes):
    defence = _d(s.get("defence"))
    pile = _d(defence.get("ready_bolts"))
    deck = _d(s.get("fire_deck"))
    if (not wanted(ctx) or not _d(defence.get("switches")).get("ready_bolts") or pile.get("source") is not None
            or deck.get("enabled") is not True or deck.get("stage") != "ready"):
        ctx.memory.ext.pop("ready_bolts", None)
        return
    if not lane_quiet(s, ctx.memory, ctx.traits, ctx.cfg):
        return
    d = ctx.memory.ext.setdefault("ready_bolts", {})
    situation = [pile.get("id"), pile.get("piles"), deck.get("entrance_id")]
    if d.get("situation") != situation:
        d.clear()
        d["situation"] = situation
    at = d.get("asked")
    delay = RETRY_DAYS[min(d.get("attempts", 0), len(RETRY_DAYS) - 1)] * TICKS_PER_DAY
    if isinstance(at, int) and 0 <= ctx.now - at < delay:
        return
    proposals.append(Proposal("ready_bolts", {"type": "defence_work", "kind": "ready_bolts"},
                              "stage loose bolts on the covered side of the loader", 7))


def record(action, reply, memory, now):
    if action.get("type") != "defence_work" or action.get("kind") != "ready_bolts" or action.get("dry_run") or reply.get("dry_run"):
        return
    d = _d(memory.ext.get("ready_bolts"))
    if d:
        d["asked"] = now
        d["attempts"] = min(d.get("attempts", 0) + 1, len(RETRY_DAYS) - 1)
