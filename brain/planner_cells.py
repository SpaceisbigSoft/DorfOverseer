"""Size a fort's ordinary jail by Justice and its population."""

from digest import _d

CONFIG = {"cells_on": True}


def enabled(cfg):
    return _d(cfg).get("cells_on", CONFIG["cells_on"]) is not False


def early(traits, cfg):
    return enabled(cfg) and (_d(traits).get("justice") or 0) >= 100


def mining_exception(traits, cfg):
    return enabled(cfg) and (_d(traits).get("justice") or 0) >= 40


def minimum(traits):
    justice = _d(traits).get("justice") or 0
    if justice >= 100:
        return 1
    return 20 - round(justice / 10)  # Guess one cell per 20 dwarves at 0 and per 15 at +50.


def wanted(traits, citizens):
    justice = _d(traits).get("justice") or 0
    if justice <= -100 or citizens < minimum(traits):
        return 0
    if justice >= 100:
        return min(24, max(4, citizens // 10))  # Guess four founder cells and up to three grown blocks.
    return min(24, citizens // minimum(traits))


def plan(traits, citizens):
    if (_d(traits).get("justice") or 0) <= -100:
        return None
    return {"min_dwarves": minimum(traits), "cells": max(1, min(8, wanted(traits, citizens)))}


def refusal(traits, citizens):
    if (_d(traits).get("justice") or 0) <= -100:
        return "Justice is -100: the fort has no jail level"
    if type(citizens) is int and citizens < minimum(traits):
        return f"the jail waits for {minimum(traits)} dwarves"
    return None


def furnished(action, cfg):
    if action.get("type") == "start_project" and action.get("kind") == "jail" and enabled(cfg):
        return dict(action, cells_furnished=True)
    return action


def housing_beds(s, built, cfg=None):
    jail_beds = _d(_d(s).get("cells")).get("built_beds")
    if enabled(cfg) and type(built) is int and type(jail_beds) is int and jail_beds > 0:
        return max(0, built - jail_beds)
    return built


def filter_rule(s, ctx, proposals, notes):
    from planner_core import level_refused

    kept = []
    for p in proposals:
        action = p.action
        if action.get("type") == "start_project" and action.get("kind") == "jail":
            why = level_refused(s, "jail", ctx.cfg)
            if why:
                if why not in notes:
                    notes.append(why)
                continue
            p.action = furnished(action, ctx.cfg)
        kept.append(p)
    proposals[:] = kept
