"""Rooms, prayer, clothes, ghosts, the stressed (brain/planner_comfort.py)."""
from __future__ import annotations

import planner_clothes as cl
import planner_comfort as pc
import planner_minds as pm
import planner_petitions as pt
from planner_core import MULTI_PER_CYCLE, PLANNER_CONFIG, STUCK_HOLD_EXEMPT

# several dwarves in one cycle (one each at most with homes_stress off: the rules give one)
MULTI_PER_CYCLE.update({"stress_care", "chronic_posts", "chronic_care", "homes_furniture"})
STUCK_HOLD_EXEMPT.add("homes_ghost_slab")       # a ghost doesn't wait 28-56 days for an old stuck order
STUCK_HOLD_EXEMPT.add("minds_slab")


def _works(s, ctx, proposals, notes):
    pc.furniture_early(s, ctx.cfg, proposals)
    pc.temple_by_need(s, ctx.memory, ctx.cfg, ctx.citizens, proposals, notes)
    pc.slab_rule(s, ctx.memory, ctx.cfg, ctx.citizens, proposals)
    pm.silk_weave(s, ctx.cfg, ctx.citizens, proposals)


def _danger(s, ctx, proposals, notes):
    pc.danger_release(s, ctx.memory, ctx.cfg, proposals)
    pm.quiet(s, ctx.memory, ctx.cfg, ctx.citizens, proposals)


def _late(s, ctx, proposals, notes):
    pc.urgent_homes(s, ctx.memory, ctx.cfg, proposals)


def _order(s, ctx, proposals, notes):
    pc.furniture_order(s, ctx.cfg, proposals)
    pc.bags_wait(s, ctx.cfg, proposals, notes)
    pm.cloth_first(s, ctx.cfg, ctx.citizens, proposals)
    cl.sew(s, ctx.cfg, ctx.citizens, proposals, ctx.memory)


def _slabs(s, ctx, proposals, notes):
    # (0.110) a rule of its own: the read guard holds what a rule proposes when any section it read is missing, and
    # the sewing before it reads `society` (a ghost's slab fell with it)
    pm.slabs(s, ctx.memory, ctx.cfg, proposals)


def _record(action, reply, memory, now):
    if reply.get("ok") is not True or action.get("dry_run"):
        return
    book, kind = memory.ext["homes"], action.get("type")
    if kind == "stress_release" and action.get("unit_id") is not None:
        # not drafted again until content: written by the list's owner, as for its own releases
        from planner_core import Proposal
        from planner_training import note_training
        note_training(Proposal("stress_care", {"type": "squad_release", "unit_id": action["unit_id"]}, "", 3),
                      reply, memory, now)
    elif kind == "start_project" and action.get("by_need") == "prayer":
        asked, last = action.get("asked") or {}, book.get("temple") or {}
        tries = last.get("tries") if (last.get("at") or 0) <= now else 0
        book["temple"] = {"at": now, "id": reply.get("project_id"), "n": asked.get("temples"),
                          "badly": asked.get("badly"), "tries": tries or 0}
    elif kind == "location_access":
        pc.record_access(action, reply, book)


def _note(s, memory, cfg):
    pc.note_homes(s, memory, cfg)
    pc.note_temple(s, memory, cfg)
    pt.note_petitions(s, memory, cfg)


def _journal(s, memory):
    return pc.journal_line(s, memory, PLANNER_CONFIG) + pm.journal_line(s, memory, PLANNER_CONFIG)


FEATURE = {
    "name": "homes",
    "config": dict(pc.CONFIG, **pm.CONFIG, **pt.CONFIG, **cl.HOMES_CONFIG, homes_furniture_cooldown_ticks=1200, homes_temple_cooldown_ticks=7 * 1200,
                   homes_ghost_slab_cooldown_ticks=3 * 1200, homes_slabs_cooldown_ticks=28 * 1200,
                   stress_danger_cooldown_ticks=1200,
                   minds_quiet_cooldown_ticks=1200, minds_slab_cooldown_ticks=3 * 1200,
                   minds_silk_cooldown_ticks=3 * 1200, minds_cloth_cooldown_ticks=3 * 1200),
    "rules": [("needs", _danger), ("works", _works), ("late", _late), ("filter", _order), ("filter", _slabs)],
    "classes": {"homes_furniture": "survival", "homes_temple": "survival", "homes_ghost_slab": "survival",
                "homes_slabs": "expansion", "stress_danger": "survival", "stress_release": "survival",
                "minds_quiet": "survival", "mind_quiet": "survival", "minds_slab": "survival",
                "minds_silk": "survival", "minds_cloth": "survival", "homes_sew": "survival"},
    "sections": {"minds": {}},
    "words": {"mind_quiet": "lighter days for a dwarf near breaking", "stress_release": "a soldier near breaking leaves the squad"},
    "themes": {"homes_furniture": "furnish the new levels", "homes_temple": "a place to pray",
               "homes_ghost_slab": "lay the ghosts", "homes_slabs": "lay the ghosts",
               "stress_danger": "care for dwarves near breaking", "minds_quiet": "care for dwarves near breaking",
               "minds_slab": "lay the ghosts", "minds_silk": "clothes for all", "minds_cloth": "clothes for all",
               "homes_sew": "clothes for all"},
    # seldom and small (their cooldowns): they take no slot from the traps and the levers
    "limit_exempt": ["homes_furniture", "homes_temple", "homes_ghost_slab", "homes_slabs", "stress_danger",
                     "minds_quiet", "minds_slab", "minds_cloth", "minds_silk", "homes_sew"],
    "note_cycle": _note,
    "record": _record,
    "journal": _journal,
}
