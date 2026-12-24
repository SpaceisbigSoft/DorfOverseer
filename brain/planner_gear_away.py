"""planner_gear_away (0.109): a weapon given to a soldier who cannot walk to it is no weapon.

The bench, 23 Dec (goblins, 0.108.1, scn-20261223223337-3d9d): DF gave the first two soldiers the
embark's axe and sword, which lay on the grass beside the gate. A game day later the alarm rang, the
gate shut, and the weapons were outside. The entries read "given", so nothing was made for them, and
an axe forged inside had no empty entry to go to: 3 soldiers, none with a weapon, for ten days.

- Such a place counts as empty for the forge (planner_gear_arms) once it has been so half a day in a
  danger, a week in peace, and only for soldiers who can walk to a forge (one shut out comes home).
- A free weapon he can walk to takes the far one's place on the entry (lua assign_weapons `away`):
  at once in a danger, after a day in peace. The far one goes back on DF's free list.
The bridge counts them: gear.weapons_away {n, forge, fillable}; without it nothing changes."""

from __future__ import annotations

from digest import _d
from planner_core import TICKS_PER_DAY, Proposal, _traits, abs_tick, player_rules, reachable_threats
from planner_gear_state import gear_mem, on
from util import int_or_none as _int

__all__ = ["CONFIG", "places_away", "see_away", "swap_near"]

CONFIG = {
    "gear_away_on": True,           # a given weapon out of walking reach: another made, and handed out instead
    "gear_away_days": 0.5,          # out of reach this long in a danger before the forge makes another...
    "gear_away_calm_days": 7,       # ...and in peace
    "gear_away_swap_days": 1,       # a free weapon in reach takes its place after this long in peace (a danger: at once)
    "arms_near_cooldown_ticks": 600,
}


def _danger(s: dict, memory, cfg: dict, traits: dict) -> bool:
    from planner_draft_guard import held_danger
    return s.get("civ_alert") is True or bool(reachable_threats(s, traits, cfg) or held_danger(s, memory, cfg, 7))


def _row(s: dict) -> dict:
    gear = _d(_d(s.get("military")).get("gear"))
    return {} if "error" in gear else _d(gear.get("weapons_away"))


def see_away(s: dict, memory, cfg: dict) -> int:
    """Ticks since the first weapon was seen out of its soldier's reach (-1: none is). Safe to call twice a cycle."""
    m, now = gear_mem(memory), abs_tick(s)
    if not on(cfg, "gear_away_on") or (_int(_row(s).get("n")) or 0) <= 0:
        m.pop("away_since", None)
        return -1
    since = m.get("away_since")
    if not isinstance(since, int) or since > now:
        since = m["away_since"] = now
    return now - since


def places_away(s: dict, memory, cfg: dict, traits: dict) -> tuple[int, int]:
    """(places whose given weapon counts as none for the forge, those of them a free weapon in reach fills)."""
    held, row = see_away(s, memory, cfg), _row(s)
    if held < 0:
        return 0, 0
    days = cfg.get("gear_away_days", 0.5) if _danger(s, memory, cfg, traits) else cfg.get("gear_away_calm_days", 7)
    if held < float(days) * TICKS_PER_DAY:
        return 0, 0
    n = _int(row.get("forge")) or 0
    return n, min(n, _int(row.get("fillable")) or 0)


def swap_near(s: dict, ctx, proposals: list, notes: list) -> None:
    cfg, memory, row = ctx.cfg, ctx.memory, _row(s)
    held = see_away(s, memory, cfg)
    if held < 0:
        return
    n, fill = _int(row.get("n")) or 0, _int(row.get("fillable")) or 0
    danger = _danger(s, memory, cfg, ctx.traits or _traits(s))
    if danger:
        notes.append(f"{n} soldier(s) can't walk to the weapon they were given (it lies outside the gates, or cut off): "
                     + ("one in reach is handed out instead" if fill else "none lies free in reach"))
    if fill and player_rules(s)["make_gear"] and (
            danger or held >= float(cfg.get("gear_away_swap_days", 1)) * TICKS_PER_DAY):
        # (this call fills the empty entries too)
        proposals[:] = [p for p in proposals if p.action.get("type") != "assign_weapons"]
        proposals.append(Proposal("arms_near", {"type": "assign_weapons", "limit": 10, "away": True},
                                  f"{fill} soldier(s) can't walk to the weapon they were given and a free one lies in "
                                  "reach: they take that one", 1 if danger else 3))
