"""planner_bushes (0.117): quarry bushes threshed.

Fort B grew them and never used one: 149 lay in store in 255 (the night of 24 Dec), 212 to 218 in 257 with 0 to 2 seeds (the
seventh game), while 24 of 99 dwarves badly missed a good meal and 4% of 819 servings were worth over 20. Nothing in
the AI ordered the job. A bush is no food; "process plant to bag" at a farmer's workshop makes five leaves of it, which
the cooks take, and gives its rock nut back, the only seed of the next field. A leaf's material is worth 5, a plump helmet's 2.

One job takes a stack and an empty bag; the bag is free again when its leaves are cooked. Asked for while the leaves are under
`bush_leaves_pd` a dwarf, or the fort has bushes and hardly a nut. BAGS_LEFT bags stay for seeds and flour.
"""

from __future__ import annotations

from digest import _d
from planner_core import AGENDA_THEMES, COOLDOWN_KEYS, Proposal, _has_shop, queued
from util import int_or_zero as _int

__all__ = ["bush_due", "bush_rule", "DEFAULTS"]

AGENDA_THEMES["thresh_bushes"] = "leaves for good meals"
COOLDOWN_KEYS["thresh_bushes"] = "needs_meal_cooldown_ticks"
DEFAULTS = {
    "bush_thresh_on": True,
    "bush_leaves_pd": 1.0,       # leaves a dwarf in store (30 at least) before more are threshed
    "bush_seeds_low": 10,        # fewer rock nuts than this: threshed for the seed, however many leaves there are
    "bush_order_max": 10,        # stacks an order
}
RECIPE = "process_plants_bag"
BAGS_LEFT = 5


def conf(cfg, k):
    v = _d(cfg).get(k)
    return DEFAULTS[k] if v is None else v


def bush_due(s: dict, cfg: dict) -> tuple[int, str]:
    """(stacks to thresh now, why); 0: none, or an older bridge."""
    su = _d(s.get("supplies"))
    b = _d(su.get("bush"))
    if not conf(cfg, "bush_thresh_on") or "supplies" in _d(s.get("_errors")) or _int(b.get("stacks")) < 1:
        return 0, ""
    if not _has_shop(_d(s.get("buildings")), "Farmers") or queued(s, {RECIPE}):
        return 0, ""
    n = min(_int(b.get("stacks")), int(conf(cfg, "bush_order_max")), _int(su.get("empty_bags")) - BAGS_LEFT)
    line = max(30, int(max(1, _int(_d(s.get("dwarves")).get("total"))) * float(conf(cfg, "bush_leaves_pd"))))
    leaves, nuts = _int(b.get("leaves")), _int(b.get("seeds"))
    if n < 1 or leaves >= line and nuts >= int(conf(cfg, "bush_seeds_low")):
        return 0, ""
    if leaves >= line:
        n = min(n, 2)                         # the nuts alone are wanted
    return n, (f"{_int(b.get('plants'))} quarry bushes lie in store, {leaves} of their leaves and {nuts} rock nuts: {n} stack(s) "
               "threshed into bags (five leaves a bush for the cooks, worth twice a plump helmet, and its seed back)")


def bush_rule(s: dict, memory, cfg: dict, proposals: list) -> None:
    n, why = bush_due(s, cfg)
    if n > 0:
        proposals.append(Proposal("thresh_bushes", {"type": "work_order", "recipe": RECIPE, "amount": n}, why, 6, True))
