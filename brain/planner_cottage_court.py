"""Offer one small grouped bedroom project in a low-Spacing Hermit hold."""

from design_rules import PRESET_SLIDERS, nearest_preset
from digest import _d
from planner_core import Proposal, _refused_wait, abs_tick
from planner_season_place import rests

CONFIG = {"cottage_court_on": True}
CAPACITY = 6  # Guess for four cottages and two annex rooms. See ai-cottage-court.
MAX_SPACING = 0  # Guess. The Hermit preset itself has neutral Spacing.


def rule(s, ctx, proposals, notes):
    if ctx.cfg.get("cottage_court_on", True) is False:
        return
    report = _d(s.get("cottage_court"))
    if report.get("court") is not False or "cottage_court" in _d(s.get("_errors")):
        return
    preset = _d(s.get("settings")).get("preset")
    kind = preset if isinstance(preset, str) and preset in PRESET_SLIDERS else nearest_preset(ctx.traits)
    spacing = ctx.traits.get("spacing", 0)
    if kind != "Hermit hold" or type(spacing) not in (int, float) or spacing > MAX_SPACING:
        return
    homes = _d(s.get("homes"))
    wanted, free = homes.get("rooms_wanted"), homes.get("free_bedrooms", 0)
    reach, waiting = homes.get("rooms_reachable", wanted), homes.get("free_waiting", 0)
    if "homes" in _d(s.get("_errors")) or "error" in homes or not all(type(n) is int for n in (wanted, free, reach, waiting)):
        return
    if not 0 < wanted - min(free, reach) - waiting <= CAPACITY or rests(s, ctx.cfg, ctx.memory):
        return
    for i, proposal in enumerate(proposals):
        action = proposal.action
        if (action.get("type") != "start_project" or action.get("kind") != "bedrooms"
                or action.get("dormitory") or action.get("urgent")):
            continue
        order = dict(action, cottage_court=True, rooms=CAPACITY, room_size=2, floor=False, grand=False, giveway=False)
        cottage = Proposal("cottage_court", order, "a quiet cottage court with a dining nook and two annex rooms", proposal.priority)
        if _refused_wait(ctx.memory, cottage, abs_tick(s), s.get("bridge_version"), s) is None:
            proposals[i] = cottage
        break
