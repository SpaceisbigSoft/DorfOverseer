"""(0.111, 2.7) A cycle's steps to the game in few calls.

Measured in the first game of 0.110 (fort B, 25 Dec, 30 days): 286 actions went each in a
call of its own, 10-17 a cycle, and of the 25 s they took some 11 s were the calls
themselves (dfhack-run starting and waiting its turn: 38 ms each; the median action works 6 ms).

run(steps, i): the steps from the i-th on that may go in one call, in their own order, as far as the first that may
not: a screen driver or a long search (bridge.never_batched), a level (its save comes first, and its floor
hint belongs to its own journal line), a deletion from the world (its line is written before), and in copilot
mode a big step (the player is asked). Nothing is taken out of its turn.
send(bridge, run): {id(step): its answer, or the error act() would have raised}. The bridge numbers each action, so
one resend after no answer runs none twice, and cuts what is too long for a command line; an action refused
or failed does not stop the others. No answer: every step of that call has it, none is sent again, and
the cycle's later steps wait (overseer_cycle's no_answer), as with one call each.

`call_batch_on` False: a call each, the settings together (planner_slot_order.send_together), as before.
"""

from __future__ import annotations

from dfhack import DFHackError
from planner_core import PLANNER_CONFIG

__all__ = ["CALLS_CONFIG", "ALONE", "on", "may_join", "run", "send"]

CALLS_CONFIG = {"call_batch_on": True}
PLANNER_CONFIG.update({k: v for k, v in CALLS_CONFIG.items() if k not in PLANNER_CONFIG})
RUN_MAX = 20                                    # (as bridge.BATCH_MAX_ACTIONS: held ones may split a call off)
ALONE = frozenset({"start_project", "save_game", "mine_ore", "quarry"})      # (bridge.BATCH_NEVER besides; the last two take `quiet`)


def on(cfg=None) -> bool:
    v = cfg.get("call_batch_on") if isinstance(cfg, dict) else None
    return bool(PLANNER_CONFIG.get("call_batch_on", True) if v is None else v)


def may_join(p, copilot: bool = False) -> bool:
    from bridge import never_batched
    a = getattr(p, "action", None)
    if not isinstance(a, dict) or not isinstance(a.get("type"), str) or a["type"] in ALONE or never_batched(a):
        return False
    from planner_cleanup import CLEANUP_ACTIONS
    if a["type"] in CLEANUP_ACTIONS and not a.get("dry_run"):
        return False
    if copilot:
        from overseer_words import is_big
        return not is_big(a)
    return True


def run(steps: list, i: int, copilot: bool = False) -> list:
    out = []
    for p in steps[i:i + RUN_MAX]:
        if not may_join(p, copilot):
            break
        out.append(p)
    return out


def send(bridge, steps: list, memory=None, cfg: dict = PLANNER_CONFIG) -> dict:
    """{} where there are fewer than two steps or the bridge has no batch: each goes alone then."""
    if len(steps) < 2 or not callable(getattr(bridge, "can_batch", None)) or not bridge.can_batch():
        return {}
    from planner_floors import core_site_action

    out: dict = {}

    def told(p):
        def got(reply, error):
            out[id(p)] = reply if error is None else error
        return got
    for p in steps[:-1]:
        bridge.defer(core_site_action(p.action, memory, cfg), told(p))
    last = told(steps[-1])
    try:
        last(bridge.act(core_site_action(steps[-1].action, memory, cfg)), None)
    except DFHackError as e:
        last(None, e)
    return out
