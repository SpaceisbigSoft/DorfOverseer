"""Rooms, prayer, clothes, ghosts, the stressed (brain/planner_comfort.py)."""
from __future__ import annotations

import planner_comfort as pc
from planner_core import MULTI_PER_CYCLE, PLANNER_CONFIG, STUCK_HOLD_EXEMPT

# several dwarves in one cycle (one each at most with homes_stress off: the rules give one)
MULTI_PER_CYCLE.update({"stress_care", "chronic_posts", "chronic_care", "homes_furniture"})
STUCK_HOLD_EXEMPT.add("homes_ghost_slab")       # a ghost doesn't wait 28-56 days for an old stuck order


def _works(s, ctx, proposals, notes):
    pc.furniture_early(s, ctx.cfg, proposals)
    pc.temple_by_need(s, ctx.memory, ctx.cfg, ctx.citizens, proposals, notes)
    pc.slab_rule(s, ctx.memory, ctx.cfg, ctx.citizens, proposals)


def _danger(s, ctx, proposals, notes):
    pc.danger_release(s, ctx.memory, ctx.cfg, proposals)


def _late(s, ctx, proposals, notes):
    pc.urgent_homes(s, ctx.memory, ctx.cfg, proposals)


def _order(s, ctx, proposals, notes):
    pc.furniture_order(s, ctx.cfg, proposals)
    pc.bags_wait(s, ctx.cfg, proposals, notes)


def _record(action, reply, memory, now):
    if reply.get("ok") is not True or action.get("dry_run"):
        return
    book = memory.ext["homes"]
    if action.get("type") == "stress_release" and action.get("unit_id") is not None:
        # never drafted again until content (planner_training's own list)
        if not isinstance(getattr(memory, "never_draft", None), dict):
            memory.never_draft = {}
        memory.never_draft[str(action["unit_id"])] = {"at": now}
    elif action.get("type") == "start_project" and action.get("by_need") == "prayer":
        last, badly = book.get("temple") or {}, book.get("pray_badly") or 0
        helped = badly <= float(PLANNER_CONFIG["homes_temple_better"]) * (last.get("badly") or 0)
        book["temple"] = {"at": now, "badly": badly, "tries": 1 if helped else (last.get("tries") or 0) + 1}


def _note(s, memory, cfg):
    pc.note_homes(s, memory, cfg)
    n = ((s.get("needs") or {}).get("needs") or {}).get("PrayOrMeditate") or {}
    if isinstance(n.get("badly"), int):
        memory.ext["homes"]["pray_badly"] = n["badly"]


def _journal(s, memory):
    return pc.journal_line(s, memory, PLANNER_CONFIG)


FEATURE = {
    "name": "homes",
    "config": dict(pc.CONFIG, homes_furniture_cooldown_ticks=1200, homes_temple_cooldown_ticks=7 * 1200,
                   homes_ghost_slab_cooldown_ticks=3 * 1200, homes_slabs_cooldown_ticks=28 * 1200,
                   stress_danger_cooldown_ticks=1200),
    "rules": [("needs", _danger), ("works", _works), ("late", _late), ("filter", _order)],
    "classes": {"homes_furniture": "survival", "homes_temple": "survival", "homes_ghost_slab": "survival",
                "homes_slabs": "expansion", "stress_danger": "survival", "stress_release": "survival"},
    "words": {"stress_release": "a soldier near breaking leaves the squad"},
    "themes": {"homes_furniture": "furnish the new levels", "homes_temple": "a place to pray",
               "homes_ghost_slab": "lay the ghosts", "homes_slabs": "lay the ghosts",
               "stress_danger": "care for dwarves near breaking"},
    # seldom and small (their cooldowns): they take no slot from the traps and the levers
    "limit_exempt": ["homes_furniture", "homes_temple", "homes_ghost_slab", "homes_slabs", "stress_danger"],
    "note_cycle": _note,
    "record": _record,
    "journal": _journal,
}
