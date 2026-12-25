"""planner_gear_now (0.109): in a danger the soldiers' weapons are forged before other work.

The bench, 23 Dec (beast_surface, 0.107.0): a cyclops before the shut gate, three soldiers whose
weapons lay outside it. Three axes were ordered on day 6 and stood as one waiting job at the one
forge beside helms, shirts, shields, boots and a trap blade; on day 14 still "no squad has 3+
armed soldiers". Every dwarf holds the smith's labour, so DF gives the job to whoever comes
free, after hauling and digging.

- While the alarm is up, an enemy can reach the dwarves, or one could in the last
  `gear_now_days` days: the kind the soldiers on duty lack (weapons, then body armour, then
  shields), if the AI's order of it has a job waiting at the forge that nobody works: that
  job done first (lua/ai-feat-gear.lua gear_now, DF's "do now").
- One kind at a time, or everything would be first. Nothing in peace.

(0.109.3) In peace: bare_kinds, for f_orders. The night of 24 Dec, four forts: each had one forge, 20-25 jobs
waiting at it, and in the months with soldiers unarmed it gave the army four pieces of armour to each
weapon (F: 7 axes ordered on day 391, the last made about day 460; 8 of 36 bare, iron and fuel in store).
Only a shop's first job is taken (ai-shop-first), and an order's days count anew with each piece made: every
axe waited the five days of orders_first again.

(0.109.4) The same night, and nothing to put first: no axe was ordered. (1) A, 28 soldiers, 6 bare: "waiting for 3
bars" beside 22 iron bars, up to all 22 claimed by open orders of shields, gauntlets, helms, boots and 6 picks. DF
reserves no bar, the AI's own count does (order_check._claimed): for the bare places those goods' claims don't count
(bars_yield). (2) An axe order cancelled as stuck, or trimmed beside its copy, kept every new one off for up to 56 days
(A, days 721-754, 769-796 and 2224-2280, 41 bars in store): 7 at most while soldiers are bare (bare_hold_over)."""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, _traits, player_rules, reachable_threats
from planner_gear_state import on
from util import int_or_none as _int

__all__ = ["CONFIG", "forge_first", "bare_kinds", "bare_melee", "bars_yield", "bare_hold_over"]

CONFIG = {
    "gear_now_on": True,        # the lacking weapons', armour's and shields' jobs first in a danger
    "gear_now_days": 3,         # ...and this long after it
    "gear_now_cooldown_ticks": 600,
    "gear_bare_first_on": True,     # (0.109.3) in peace too: soldiers without a weapon and none free, its job soon first ...
    "gear_bare_first_days": 1,      # ... after so long with nobody at it (any other order: orders_first_days)
    "gear_bare_bars_on": True,      # (0.109.4) ... its bars before armour's, picks', crafts' and furniture's claims on them
    "gear_bare_hold_on": True,      # (0.109.4) ... and no old stuck order of it holds a new one off longer than ...
    "gear_bare_hold_days": 7,       # ... this
}

WEAPONS = {"metal_battle_axe", "metal_spear", "metal_mace"}
# whose claims stand against a bare soldier's weapon too: the well's, the dead's, the second forge's, the crossbows'
KEEP_CLAIM = {"metal_chain", "metal_bucket", "metal_anvil", "metal_coffin", "metal_bolts"}
KINDS = (("weapons", WEAPONS), ("body armour", {"metal_mail_shirt", "metal_breastplate"}), ("shields", {"metal_shield"}))


def bare_kinds(s: dict, cfg: dict) -> frozenset:
    """The recipes of the weapons soldiers' places are empty of, with no free one to hand out (the
    bridge's weapon_gaps, _ranged, _fillable). Empty: none lacks, off, or not read."""
    g = _d(_d(s.get("military")).get("gear"))
    gaps = _int(g.get("weapon_gaps")) or 0
    if (not on(cfg, "gear_bare_first_on") or "error" in g or gaps - (_int(g.get("weapon_gaps_fillable")) or 0) <= 0
            or not player_rules(s)["make_gear"]):
        return frozenset()
    from planner_core import GEAR_WEAPONS
    from planner_gear_arms import CROSSBOWS
    bows = _int(g.get("weapon_gaps_ranged")) or 0
    return frozenset((GEAR_WEAPONS.values() if gaps > bows else ())) | frozenset(CROSSBOWS if bows > 0 else ())


def bare_melee(s: dict, cfg: dict) -> int:
    """How many places wait for a melee weapon that is neither free nor on order."""
    from planner_core import GEAR_WEAPONS, queued
    kinds = set(GEAR_WEAPONS.values())
    if not on(cfg, "gear_bare_bars_on") or not kinds & bare_kinds(s, cfg):
        return 0
    g = _d(_d(s.get("military")).get("gear"))
    n = [_int(g.get(k)) or 0 for k in ("weapon_gaps", "weapon_gaps_ranged", "weapon_gaps_fillable")]
    melee = max(0, n[2] - (_int(g.get("weapon_gaps_fillable_ranged")) or 0))     # (0.111) a free crossbow arms no axeman
    return max(0, n[0] - n[1] - melee - queued(s, kinds))


def bars_yield(recipe, s: dict, cfg: dict):
    """The recipes whose claims on the bars count against this one; None: all (no weapon a bare soldier waits for)."""
    kinds = bare_kinds(s, cfg) if on(cfg, "gear_bare_bars_on") else ()
    return KEEP_CLAIM | set(kinds) if recipe in kinds else None


def bare_hold_over(recipe, days: int, s: dict, cfg: dict) -> bool:
    """An order cancelled as stuck so many days ago holds back no more weapons for bare soldiers."""
    return (on(cfg, "gear_bare_hold_on") and days >= int(cfg.get("gear_bare_hold_days", 7))
            and recipe in bare_kinds(s, cfg))


def _lacking(mil: dict) -> set:
    """The kinds fewer soldiers have than there are on duty ({} when that can't be read)."""
    g = _d(mil.get("gear"))
    duty = _int(g.get("on_duty")) or 0
    if duty < 1 or "error" in g:
        return set()
    held = _d(g.get("held"))
    soldiers = _int(g.get("soldiers")) or 0

    def lacks(k, n):
        if n is None or n < duty:
            return n is not None
        return n < soldiers and (_int(g.get(k)) is not None and g[k] < duty)      # (0.111) those off duty hold the rest
    armed = max(_int(held.get("armed")) or 0, _int(g.get("armed")) or 0)
    rows = {"weapons": ("armed", armed), "body armour": ("armored", _int(held.get("armored"))),
            "shields": ("shielded", _int(held.get("shielded")))}
    return {kind for kind, (k, n) in rows.items() if lacks(k, n)}


def forge_first(s, ctx, proposals, notes) -> None:
    cfg, mil = ctx.cfg, _d(s.get("military"))
    if not on(cfg, "gear_now_on") or not player_rules(s)["make_gear"]:
        return
    lack = _lacking(mil)
    if not lack:
        return
    from planner_draft_guard import held_danger
    if not (s.get("civ_alert") is True or reachable_threats(s, ctx.traits or _traits(s), cfg)
            or held_danger(s, ctx.memory, cfg, int(cfg.get("gear_now_days", 3)))):
        return
    for what, recipes in KINDS:
        if what not in lack:
            continue
        rows = [(o, _d(o.get("jobs"))) for o in _l(s.get("orders"))
                if isinstance(o, dict) and o.get("by_ai") and o.get("recipe") in recipes and _int(o.get("id")) is not None]
        if any(_int(j.get("working")) or _int(j.get("first")) for _o, j in rows):
            return                                      # at the anvil, or first already
        ids = [o["id"] for o, j in rows if (_int(j.get("n")) or 0) - (_int(j.get("suspended")) or 0) > 0]
        if ids:
            proposals.append(Proposal("gear_now", {"type": "gear_now", "orders": ids[:4]},
                                      f"soldiers lack {what} in a danger and the job stands at the forge with nobody "
                                      "on it: it goes before other work", 1))
            return
