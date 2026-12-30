from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, abs_tick


CONFIG = {
    "stages_check_on": True,  # Check each dig stage before ordering it.
    "stages_reload_on": True,  # Check saved records after a load.
}

WORDS = {
    "aquifer": "water-bearing rock",
    "water": "water beside or above",
    "magma": "magma or warm rock",
    "cavern": "a cavern",
    "sky": "open sky",
    "corner": "it would touch another room at a corner only",
    "kept": "ground kept for later works",
    "edge": "the map's edge",
    "taken": "other works stand there",
    "dug": "dug already",
    "marked": "marked for digging already",
    "soil": "no soil",
    "game": "the game would not take the marks",
    "size": "too big",
    "reach": "out of reach",
    "support": "rock would be left hanging",
    "way": "a way would be cut off",
    "air": "open to the sky or a cavern",
    "other": "no one word for it",
}


def mode_rule(s, ctx, proposals, notes):
    sec = _d(s.get("stages"))
    action = {"type": "stages_mode"}
    for name in ("check", "reload"):
        current = sec.get(name)
        if isinstance(current, bool):
            wanted = bool(ctx.cfg.get(f"stages_{name}_on", True))
            if current != wanted:
                action[name] = wanted

    if len(action) > 1:
        reason = (
            "the bridge checks each stage of a dig before it is ordered, "
            "and the records after a load (stages_check_on, stages_reload_on)"
        )
        proposals.append(Proposal("stages_mode", action, reason, 5))


def note_rule(s, ctx, proposals, notes):
    sec = _d(s.get("stages"))
    worst = _d(_d(sec.get("book")).get("worst"))
    reason, n, total = worst.get("reason"), worst.get("n"), worst.get("of")
    if isinstance(reason, str) and type(n) is int and type(total) is int and total > 0:
        notes.append(
            f"places for new works: {n} of {total} asked for this season were refused for one reason: "
            f"{WORDS.get(reason, reason)}"
        )

    load = _d(sec.get("load"))
    conflict_n = load.get("conflict_n")
    if type(conflict_n) is int and conflict_n > 0:
        notes.append(
            f"after loading: {conflict_n} places where two plans or water stand against each other; "
            "those tiles wait, the rest goes on"
        )


def why_filter(s, ctx, proposals, notes):
    ext = getattr(ctx.memory, "ext", None)
    if not isinstance(ext, dict):
        return

    why = {}
    for proposal in proposals:
        action = proposal.action
        kind = action.get("kind")
        if action.get("type") == "start_project" and isinstance(kind, str):
            why[kind] = proposal.reason[:140]

    if why:
        stages = _d(ext.get("stages"))
        stages["why"] = why
        ext["stages"] = stages


def with_why(action, memory):
    try:
        if action.get("type") == "start_project" and "why" not in action:
            kind = action.get("kind")
            if isinstance(kind, str):
                ext = _d(getattr(memory, "ext", None))
                why = _d(_d(ext.get("stages")).get("why")).get(kind)
                if isinstance(why, str):
                    return {**action, "why": why}
    except Exception:
        return action
    return action


FEATURE = {
    "name": "stages",
    "config": CONFIG,
    "rules": [("late", mode_rule), ("late", note_rule), ("filter", why_filter)],
    "classes": {"stages_mode": "survival"},
    "sections": {"stages": {}},
    "words": {"stages_mode": "the check of each dig's stages, on or off"},
    "themes": {"stages_mode": "safe digging"},
}
