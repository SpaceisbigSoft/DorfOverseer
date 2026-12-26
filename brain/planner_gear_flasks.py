"""planner_gear_flasks (0.111): a flask made is a flask carried, and no squad changes its barracks in an alarm.

Fort B, 25 Dec (0.110's first game): 17 soldiers without flask or waterskin for 21 days while 13 free ones lay in
the fort: leather, metal and glass all ended in the store, for DF's own hand-out leaves some soldiers out and nothing
of ours gave them any (quivers, armour and weapons have such a step since 0.105). `flask_give` is it: the bridge says
how many it could give (gear.flasks_fillable), DF gets a day for its own first.

The same game, 11:59:08: the alarm was raised, the squad sent to the muster, and in the same second moved to another
barracks. `calm_rooms` holds those moves while an alarm is up or being raised, or a squad is being sent to fight."""

from __future__ import annotations

from digest import _d
from planner_core import TICKS_PER_DAY, Proposal, abs_tick, player_rules
from planner_gear_state import gear_mem, on
from util import int_or_none as _int

__all__ = ["CONFIG", "calm_rooms", "flask_give"]

CONFIG = {
    "gear_flasks_on": True,            # free flasks and waterskins given to the soldiers DF leaves without
    "gear_flasks_days": 1,             # DF's own hand-out gets this long
    "gear_flasks_cooldown_ticks": 2 * TICKS_PER_DAY,
    "gear_calm_rooms_on": True,        # no squad changes its barracks while an alarm is up
}
ROOMS = ("gear_barracks_move", "squad_barracks", "gear_drill_zone", "gear_bow_barracks")


def flask_give(s, ctx, proposals, notes) -> None:
    if ctx.memory is None or "military" in _d(s.get("_errors")):
        return                                        # (unread: the wait goes on)
    g, m, now = _d(_d(s.get("military")).get("gear")), gear_mem(ctx.memory), abs_tick(s)
    n = _int(g.get("flasks_fillable")) or 0
    if not on(ctx.cfg, "gear_flasks_on") or n <= 0:
        m.pop("flasks_since", None)
        return
    since = m.get("flasks_since")
    if not isinstance(since, int) or since > now:
        since = m["flasks_since"] = now
    if now - since < float(ctx.cfg.get("gear_flasks_days", 1)) * TICKS_PER_DAY or not player_rules(s)["make_gear"]:
        return
    short = max(n, (_int(g.get("flask_places")) or 0) - (_int(g.get("flasks_assigned")) or 0))
    proposals.append(Proposal("gear_flasks", {"type": "gear_flasks", "limit": min(20, n)},
                              f"{short} soldier(s) without a flask or waterskin and {n} free in reach the game doesn't "
                              "hand out: give them one", 4))


def _fighting(s, proposals) -> bool:
    if s.get("civ_alert") is True:
        return True
    for p in proposals:
        a = p.action
        if (a.get("type") == "civ_alert" and a.get("on") is True or a.get("type") == "squad_station"
                or a.get("type") == "squad_orders" and a.get("kill")):
            return True
    return False


def calm_rooms(s, ctx, proposals, notes) -> None:
    if not on(ctx.cfg, "gear_calm_rooms_on") or not any(p.action.get("type") in ROOMS for p in proposals):
        return
    if _fighting(s, proposals):
        proposals[:] = [p for p in proposals if p.action.get("type") not in ROOMS]
        notes.append("the squads keep their barracks while the alarm is up")
