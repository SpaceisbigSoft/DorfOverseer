"""Offer the saved dry-front apron during quiet construction windows."""

from design_rules import PRESET_SLIDERS, nearest_preset
from digest import _d
from planner_construct import construct_quiet
from planner_core import Proposal, TICKS_PER_DAY
from planner_siege_lane import lane_quiet

CONFIG = {"dry_front_on": True, "dry_front_cooldown_ticks": 3 * TICKS_PER_DAY}


def _report(s):
    row = s.get("dry_front")
    if "dry_front" in _d(s.get("_errors")) or not isinstance(row, dict) or "error" in row:
        return None
    return row if all(type(row.get(k)) is bool for k in ("enabled", "has_plan", "eligible", "done", "pending")) else None


def _fort(s, ctx):
    setting = _d(s.get("settings")).get("preset")
    preset = setting if isinstance(setting, str) and setting in PRESET_SLIDERS else nearest_preset(ctx.traits)
    fortification = ctx.traits.get("fortification") or 0
    if preset == "Hermit hold" or (preset == "Garden fort" and fortification < 40):
        return False
    return preset == "War-hold" or fortification >= ctx.cfg["gatehouse_fortification"]


def offer(s, ctx, proposals, notes):
    row = _report(s)
    if not ctx.cfg.get("dry_front_on", True) or not row or not row["eligible"] or row["done"]:
        return
    if ctx.rules.get("fortify_entrances") is False or not _fort(s, ctx):
        return
    if not lane_quiet(s, ctx.memory, ctx.traits, ctx.cfg) or construct_quiet(s, ctx.memory, ctx.traits, ctx.cfg, ctx.rules):
        return
    if not row["enabled"]:
        if row["has_plan"]:
            proposals.append(Proposal("dry_front_mode", {"type": "dry_front", "enabled": True},
                                      "resume the gate's stone apron", 1))
        return
    if row["pending"]:
        return
    refused = _d(ctx.memory.ext.get("dry_front")).get("refused")
    if isinstance(refused, int) and 0 <= ctx.now - refused < ctx.cfg.get("dry_front_cooldown_ticks", CONFIG["dry_front_cooldown_ticks"]):
        return
    proposals.append(Proposal("dry_front", {"type": "dry_front"}, "pave the dry gate apron while the fort is quiet", 7))


def off(s, ctx, proposals, notes):
    row = _report(s)
    if row and row["has_plan"] and row["enabled"] and not row["done"]:
        proposals.append(Proposal("dry_front_mode", {"type": "dry_front", "enabled": False},
                                  "pause the gate's stone apron", 1))


def record(a, reply, memory, now):
    a, reply = _d(a), _d(reply)
    if a.get("type") != "dry_front" or a.get("dry_run") or "enabled" in a:
        return
    if reply.get("ok") is False:
        memory.ext.setdefault("dry_front", {})["refused"] = now
    elif reply.get("ok") is True:
        memory.ext.pop("dry_front", None)
