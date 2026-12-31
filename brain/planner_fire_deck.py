"""A small rock firing deck above a working surface gate."""

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY, _refused_wait
from planner_siege_lane import lane_quiet

CONFIG = {"fire_deck_on": True, "fire_deck_cooldown_ticks": TICKS_PER_DAY}


def _reported_deck(s):
    deck = _d(s.get("fire_deck"))
    # Normalizing an older report fills missing sections with empty dicts.
    if "fire_deck" not in _d(s.get("_errors")) and type(deck.get("enabled")) is bool:
        return deck
    return {}


def set_posts(deck, proposals, on):
    if deck.get("entrance") and deck["enabled"] != on:
        proposals.append(Proposal("fire_deck", {"type": "fire_deck", "enabled": on},
                                  "open the firing deck for archers" if on else "take the firing deck off the archers' list", 4))
        return True
    return False


def off(s, ctx, proposals, notes):
    set_posts(_reported_deck(s), proposals, False)


def offer(s, ctx, proposals, notes):
    if not ctx.cfg.get("fire_deck_on", True) or ctx.citizens < 40:
        return
    deck = _reported_deck(s)
    if set_posts(deck, proposals, True):
        return
    if deck.get("enabled") is not True or deck.get("stage") in ("ready", "blocked"):
        return
    if any((ctx.traits.get(k) or 0) < 40 for k in ("militarism", "fortification")):
        return
    if ctx.rules.get("fortify_entrances") is False or not lane_quiet(s, ctx.memory, ctx.traits, ctx.cfg):
        return
    saved = _d(deck.get("entrance"))
    attempts = ctx.memory.ext.setdefault("fire_deck", {})
    for e in _l(_d(s.get("entrances")).get("entrances")):
        if e.get("kind") != "surface" or not e.get("sealed") or e.get("deep_road"):
            continue
        if saved and any(e.get(k) != saved.get(k) for k in ("x", "y", "z")):
            continue
        spot = f"{e.get('x')},{e.get('y')},{e.get('z')}"
        prev = attempts.get(spot)
        if type(prev) is int and 0 <= ctx.now - prev < ctx.cfg["fire_deck_cooldown_ticks"]:
            continue
        proposal = Proposal("fire_deck", {"type": "fire_deck", "entrance_id": e["id"]},
                            "a roofed firing deck with a stair of its own on the barracks side", 5)
        if _refused_wait(ctx.memory, proposal, ctx.now, s.get("bridge_version"), s) is not None:
            continue
        attempts[spot] = ctx.now
        proposals.append(proposal)
        return
