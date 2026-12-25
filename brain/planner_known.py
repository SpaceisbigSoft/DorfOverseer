"""(0.112 4.8) Known before it is asked: what the report's section `known` (lua/ai-feat-idle.lua) says an action would
answer, counted by the action's own test. A step it would refuse isn't sent, and the note says why.

    staff_free    dwarves who could take a post in a location (staff_location's own test). Four forts, six years: 44 of
                  91 asks refused, "nobody free to take the post".
    refused       {action: why} of those whose own dry run says no: make_squad (18 refused), train_cook (14)."""

from __future__ import annotations

from digest import _d, game_text


def _whole(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def refused(s: dict, a: dict) -> str | None:
    """Why the game would refuse this step now, in a few words; None: it may go (or an older bridge)."""
    k = _d(s.get("known"))
    if "known" in _d(s.get("_errors")):
        return None
    if a.get("type") == "staff_location" and _whole(k.get("staff_free")) and k["staff_free"] < 1:
        return "nobody is free for a post now (every adult is a soldier, holds an office or a post, is hurt or too unhappy)"
    why = _d(k.get("refused")).get(a.get("type"))
    if isinstance(why, str) and not any(a.get(x) for x in ("release", "urgent", "unit_id")):
        return game_text(why, 100)
    return None


def known_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    if not ctx.cfg.get("idle_known_on", True):
        return
    said = set()
    for p in list(proposals):
        why = refused(s, _d(p.action))
        if why:
            proposals[:] = [q for q in proposals if q is not p]
            if why not in said:
                said.add(why)
                notes.append(f"{p.rule} waits: {why}")
