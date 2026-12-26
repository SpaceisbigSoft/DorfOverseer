"""(0.111, 9.5) One minecart line that brings stone up from a deep level to the masons.

lua/ai-cartline-plan.lua finds the course (a ramp a level in a straight row, then a short tunnel),
lua/ai-feat-cartline.lua does one step of it a call: dig, track, the stop that tips the load, the route, the
cart. Here: when to begin (a calm, grown fort with free hands and 30 loose stones 8 or more levels
below the masons), a wooden minecart ordered once the track is laid, and a rest after a step that failed.

cartline_on is False: no game has shown a cart guided up carved ramps by the AI, a route made
through DFHack that DF's haulers load, or that the tunnel is dug whole. State:
memory.ext["cartline"] = {"t": last step, "fails": n in a row}.

(0.118) The bridge counts the stones that came up (cart_watch.moved). At the hundredth the rule cartline_moved says so,
once: the plan's milestone, a line the morning page counts."""

from __future__ import annotations

from digest import _d
from planner_core import TICKS_PER_DAY, WOOD_ELSEWHERE, Proposal, _has_shop, abs_tick, queued, young_fort
from planner_crafts import _n, hands_free

WOOD_ELSEWHERE["wooden_minecart"] = "Carpenters"
CONFIG = {
    "cartline_on": False,
    "cartline_goal": 100,             # stones brought up: told once (9.5)
    "cartline_pop": 60,               # citizens before one is dug
    "cartline_days": 2,               # between two steps
    "cartline_fails": 4,              # steps that failed in a row: then left alone for ...
    "cartline_rest_days": 84,
}


def conf(cfg, k):
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    cfg, w = ctx.cfg, _d(s.get("cart_watch"))
    if conf(cfg, "cartline_on") and not w.get("error") and _n(w.get("moved")) >= conf(cfg, "cartline_goal") and not w.get("told"):
        proposals.append(Proposal("cartline_moved", {"type": "cart_told"}, f"the stone line has brought {w['moved']} stones up from the deep", 7))
    if not conf(cfg, "cartline_on") or not w or w.get("error") or w.get("stage") == "runs" and w.get("carts") != 0:
        return
    if young_fort(s, cfg) or ctx.citizens < conf(cfg, "cartline_pop") or s.get("civ_alert") is not False \
            or _d(getattr(ctx.memory, "crisis", None)).get("since") or not hands_free(s, cfg) \
            or {"stocks", "orders", "buildings"} & set(_d(s.get("_errors"))):
        return
    if w.get("stage") is None and not _n(w.get("stones")):
        return
    m, now = _d(_d(getattr(ctx.memory, "ext", None)).get("cartline")), abs_tick(s)
    wait = conf(cfg, "cartline_rest_days") if _n(m.get("fails")) >= conf(cfg, "cartline_fails") else conf(cfg, "cartline_days")
    if isinstance(m.get("t"), int) and 0 <= now - m["t"] < wait * TICKS_PER_DAY:
        return
    if w.get("stage") in ("route", "runs") and not _n(w.get("carts_free")):
        if _has_shop(_d(s.get("buildings")), "Carpenters") and _n(_d(s.get("stocks")).get("wood")) >= 10 \
                and not queued(s, {"wooden_minecart"}):
            proposals.append(Proposal("cartline_cart", {"type": "work_order", "recipe": "wooden_minecart", "amount": 1},
                                      "the stone line is laid and has no cart: make one", 7, True))
        return
    words = {None: f"{_n(w.get('stones'))} loose stones lie {_n(w.get('below'))} levels below the masons: a minecart line up to them",
             "dig": f"the stone line: {_n(w.get('left'))} tile(s) still to dig or carve",
             "track": f"the stone line: {_n(w.get('left'))} tile(s) of track still to carve"}
    proposals.append(Proposal("cartline", {"type": "cart_step"}, words.get(w.get("stage"), "the stone line: its next step"), 8))


def off_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """The feature off: the cart leaves the AI's own route."""
    if _n(_d(s.get("cart_watch")).get("carts")):
        proposals.append(Proposal("cartline_stop", {"type": "cart_stop"}, "the stone line is off: its cart stops", 6))


def record(action: dict, reply: dict, memory, now: int) -> None:
    if action.get("type") != "cart_step" or action.get("dry_run") or _d(reply).get("ok") is None:
        return
    b = memory.ext["cartline"]
    if reply.get("waiting"):            # the stop is still being built: looked at again, no step that failed
        b["t"] = now
        return
    b.update(t=now, fails=0 if reply["ok"] is True else _n(b.get("fails")) % 1000 + 1)
