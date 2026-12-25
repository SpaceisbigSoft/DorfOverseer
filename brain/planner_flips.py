"""(0.110 3.10) The pairs of rules that undo each other: one switch (idle_flips_on) with a gap.

The bridge counts, for every object the AI sets on or off, how often it was set back within 28 days
(lua/ai-action-book.lua `flips`, section action_book). An object set back FROM times or more in a year is
proven to chatter: its next change waits until GAP_DAYS after the last one. Nothing that keeps the fort
alive is ever held: no defence, no emergency, no priority 0 or 1, no gate, alarm, squad or burrow.

What the four night forts showed (24 Dec, returns a year on one object): the woodcutters 6 (cured in 0.110
by a gap of their own), the civilian alert 2, a squad sent out and called back 2-3, all others under 2."""

from __future__ import annotations

from digest import _d, _l
from util import is_int

FROM, GAP_DAYS = 4, 28
OBJECT = ("name", "id", "squad_id", "unit_id", "entrance_spot", "zone_id", "location_id", "kind")
# (a gap of its own, or a danger's: left alone whatever class its rule has)
FREE = {"wood_focus", "civ_alert", "arm_gates", "open_gates", "squad_orders", "hunt_recall", "near_gates", "shelter_squads",
        "hospital_burrow", "calm_burrow", "alarm_watch", "killer_cell", "gates_mode"}


def rows(s: dict) -> dict:
    """{key: row} of the objects set to and fro."""
    return {r["key"]: r for r in _l(_d(s.get("action_book")).get("flips"))
            if isinstance(r, dict) and isinstance(r.get("key"), str) and isinstance(r.get("on"), bool)
            and is_int(r.get("n")) and is_int(r.get("at"))}


def object_of(action: dict) -> tuple[str, bool] | None:
    """As the bridge names it (object_of there)."""
    on = action.get("on")
    if not isinstance(on, bool):
        on = action.get("enabled")
    if not isinstance(on, bool):
        return None
    return ":".join([str(action.get("type"))] + [str(action[k]) for k in OBJECT if is_int(action.get(k)) or isinstance(action.get(k), str)]), on


def free(p) -> bool:
    from hold_classes import ACTION_CLASS, RULE_CLASS
    from planner_core_base import EMERGENCY
    t = _d(p.action).get("type")
    return (t in FREE or p.rule in EMERGENCY or p.priority <= 1 or p.guard
            or "defence" in (RULE_CLASS.get(p.rule), ACTION_CLASS.get(t)))


def hold_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    if not ctx.cfg.get("idle_flips_on", True):
        return
    book = rows(s)
    if not book:
        return
    held, keep = {}, []
    for p in proposals:
        o = object_of(_d(p.action))
        r = book.get(o[0]) if o else None
        if r and r["n"] >= FROM and o[1] != r["on"] and 0 <= ctx.now - r["at"] < GAP_DAYS * 1200 and not free(p):
            held[o[0]] = (r, p.rule)
            continue
        keep.append(p)
    if held:
        proposals[:] = keep
        for key, (r, rule) in sorted(held.items())[:4]:
            left = GAP_DAYS - (ctx.now - r["at"]) // 1200
            notes.append(f"{key} was set back {r['n']} times in a year: it stays {'on' if r['on'] else 'off'} for {left} more "
                         f"day(s) (rule {rule} waits)")
