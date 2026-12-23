"""(0.106) Drink kept ahead of need, kitchen bans sent only when they do something,
one crop a plot a season, surplus meals for the trader.

5 Dec, six forts:
  * 1,792 of 2,109 kitchen bans banned nothing: asked whenever good meals were short,
    whether the ban stood or not. Now once, then only when a kind has come into
    the store since the last answer (ban_due).
  * 45% of 9,900 crop changes went back to the crop before (lua/ai-feat-farms.lua has
    the cause). The bridge settles a plot's crop once a season; farms_mode switches
    that off with farms_on.
  * E fell to 0.05 drinks a dwarf with 270-366 brewable plants, 33-76 empty barrels
    and free brewers. In all six forts, at the season snapshots with brew jobs at a
    still, somebody worked one in 0 of 13 under the alarm and in 54 of 80 without it
    (orders[].jobs.working): the first still stands 12 tiles from the main stair,
    just outside the shelter. farms_brew_now puts it in and the waiting brews first (brew_rule).
  * with four stills the barrels were next (E, autumn 254: 13 empty for a gap of 276
    brews, orders of 1-5): containers_rule orders for the brews to come.

State: memory.ext["farms"] = {"bans": {action: {"k": kinds, "t": tick}},
"lifts": {crop: [tick lifted, times banned again]}, "surplus_meals": n}."""

from __future__ import annotations

import math

from digest import _d, _l
from planner_core import (BREW_RECIPES, TICKS_PER_DAY, Proposal, abs_tick, brewable_counts, queued)

DEFAULTS = {
    "farms_on": True,
    "farms_brew_line": 5,              # drinks a dwarf: under it the waiting brews go first
    "farms_brew_urgent": 3,            # ... and under it, as urgent
    "farms_brewable_line": 6,          # drinks a dwarf: under it, with too few plants to brew, the plots grow brewable crops
    "farms_containers_ahead": 30,      # empty barrels and pots wanted for the brews to come, at most
    "farms_ban_recheck_days": 84,      # a kitchen ban that stands is asked again after this whatever the store shows
    "farms_relift_days": 112,          # a seed ban back within this of its lifting: held to a higher seed count
    "farms_meals_keep": 10,            # meals a dwarf kept home before any is surplus
    "farms_meals_surplus_max": 300,    # surplus meals said at most
}
LIFT_MAX = 4                           # seeds wanted for a lift: h6_seed_lift x this at most
LIFTS_KEEP = 24
KINDS_KEEP = 60


def conf(cfg, k):
    v = _d(cfg).get(k)
    return DEFAULTS[k] if v is None else v


def farms_on(cfg) -> bool:
    return bool(conf(cfg, "farms_on"))


def book(memory) -> dict:
    """memory.ext["farms"] (a throw-away dict when there is no memory)."""
    if memory is None:
        return {}
    ext = getattr(memory, "ext", None)
    if not isinstance(ext, dict):
        ext = memory.ext = {}
    if not isinstance(ext.get("farms"), dict):
        ext["farms"] = {}
    return ext["farms"]


def _read(memory) -> dict:
    """The same to read only: a plan never changes the memory."""
    return _d(_d(getattr(memory, "ext", None)).get("farms"))


def _num_at(d, k):
    v = _d(d).get(k)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _citizens(s) -> int:
    return max(1, int(_num_at(s.get("dwarves"), "total") or 1))


def drink_pd(s: dict) -> float | None:
    """Drinks a dwarf, or None when the report doesn't say."""
    if "stocks" in _d(s.get("_errors")):
        return None
    n = _num_at(s.get("stocks"), "drink")
    return None if n is None else n / _citizens(s)


# --- the kitchen's bans ---------------------------------------------------------------

def store_kinds(s: dict, action: str) -> list[str]:
    """The kinds in store a ban of this type is about, as far as the report names them."""
    if action == "kitchen_drinks":
        return sorted(str(k) for k, n in _d(_d(s.get("supplies")).get("drink_by_kind")).items() if n)
    st = _d(s.get("stocks"))
    out = [k for k in ("eggs", "fish", "plant_growths", "seeds") if _num_at(st, k)]
    out += [str(k) for k, c in _d(_d(s.get("farms")).get("crops")).items() if _num_at(c, "stock")]
    return sorted(out)[:KINDS_KEEP]


def ban_due(s: dict, memory, cfg: dict, action: str, banned: bool, keep: int = 0) -> bool:
    """Ask for the ban when it would do something. The bridge counts that (farms_kitchen):
    kinds no ban holds yet, and for kitchen_cheap the worthier food left (under `keep` a
    standing ban must be let go, and a new one would be at once). Without the count: the
    ban doesn't stand, a kind the report names has come in, or farms_ban_recheck_days
    have passed."""
    if not farms_on(cfg) or memory is None:
        return True
    k = _d(s.get("farms_kitchen"))
    new, kept = _num_at(k, "cheap_new" if action == "kitchen_cheap" else "drinks_new"), _num_at(k, "cheap_kept")
    if new is not None and (action != "kitchen_cheap" or kept is not None):
        if action == "kitchen_cheap" and kept < keep:
            return banned
        return new > 0
    if not banned:
        return True
    rec = _d(_d(_read(memory).get("bans")).get(action))
    now, at = abs_tick(s), rec.get("t")
    if not isinstance(at, int) or not isinstance(now, int) or not 0 <= now - at < conf(cfg, "farms_ban_recheck_days") * TICKS_PER_DAY:
        return True
    return bool(set(store_kinds(s, action)) - set(_l(rec.get("k"))))


# --- the seed reserve -------------------------------------------------------------------

def lift_factor(memory, cfg: dict, crop: str) -> int:
    """How many times h6_seed_lift the seeds must reach before the crop's ban lifts:
    one more each time the ban came back soon after a lifting."""
    if not farms_on(cfg) or memory is None:
        return 1
    rec = _d(_read(memory).get("lifts")).get(crop)
    return min(LIFT_MAX, 1 + int(rec[1])) if isinstance(rec, list) and len(rec) == 2 else 1


def record(action: dict, reply: dict, memory, now: int) -> None:
    """The feature's `record`: what a ban covered, and the seed bans' comings and goings."""
    t, r, b = action.get("type"), _d(reply), book(memory)
    if r.get("ok") is not True or action.get("dry_run"):
        return
    if t in ("kitchen_cheap", "kitchen_drinks"):
        bans = b.setdefault("bans", {})
        if action.get("ban") is True and r.get("short") is not True:
            bans[t] = {"k": _l(b.get("seen_" + t)), "t": now}
        else:
            bans.pop(t, None)
    elif t == "seed_reserve":
        lifts = b.setdefault("lifts", {})
        for k in _l(r.get("lifted")):
            old = lifts.get(k)
            lifts[k] = [now, old[1] if isinstance(old, list) and len(old) == 2 else 0]
        for k in _l(r.get("banned")):
            old = lifts.get(k)
            if isinstance(old, list) and len(old) == 2:
                soon = 0 <= now - old[0] < DEFAULTS["farms_relift_days"] * TICKS_PER_DAY
                lifts[k] = [old[0], min(LIFT_MAX, old[1] + 1) if soon else 0]
        for k in sorted(lifts, key=lambda k: lifts[k][0])[:-LIFTS_KEEP]:
            del lifts[k]


def note_cycle(s: dict, memory, cfg: dict) -> None:
    """The feature's `note_cycle`: the kinds in store as the coming answers saw them,
    and the meals to sell."""
    b = book(memory)
    for t in ("kitchen_cheap", "kitchen_drinks"):
        b["seen_" + t] = store_kinds(s, t)
    b["surplus_meals"] = surplus_meals(s, memory, cfg)


# --- the trader's meals --------------------------------------------------------------------

def surplus_meals(s: dict, memory, cfg: dict) -> int:
    """Prepared meals past farms_meals_keep a dwarf: 0 when either count is unread, the
    alarm is up (cooking stops with it) or the fort is in a crisis."""
    if "stocks" in _d(s.get("_errors")) or "supplies" in _d(s.get("_errors")) or s.get("civ_alert") is not False:
        return 0
    if _num_at(s.get("dwarves"), "total") is None or _d(getattr(memory, "crisis", None)).get("since"):
        return 0
    n = [_num_at(s.get("stocks"), "prepared_meals"), _num_at(s.get("supplies"), "meal_servings")]
    if None in n:
        return 0
    over = int(min(n)) - _citizens(s) * int(conf(cfg, "farms_meals_keep"))
    return max(0, min(int(conf(cfg, "farms_meals_surplus_max")), over))


def meals_cap(memory, cfg: dict) -> int | None:
    """The surplus the trader may sell; None (no cap): farms off, or none said yet."""
    v = _read(memory).get("surplus_meals")
    return v if farms_on(cfg) and isinstance(v, int) and not isinstance(v, bool) else None


# --- drink ----------------------------------------------------------------------------------

def brew_plants_low(s: dict, cfg: dict) -> bool:
    """Drink under farms_brewable_line a dwarf and less than a brewable plant or fruit a
    dwarf in store: the plots turn to brewable crops now, a season before the need."""
    pd = drink_pd(s)
    if not farms_on(cfg) or pd is None or pd >= conf(cfg, "farms_brewable_line"):
        return False
    sup = _d(s.get("supplies"))
    if "supplies" in _d(s.get("_errors")) or None in (_num_at(sup, "brewable_plants"), _num_at(sup, "brewable_growths")):
        return False
    return sum(brewable_counts(s)) < _citizens(s)


def _kept_in(s: dict) -> bool:
    wk = _d(_d(s.get("society")).get("weather_keep_in"))
    return s.get("civ_alert") is True or bool(_num_at(wk, "members"))


def brew_rule(s, ctx, proposals, notes) -> None:
    """Drink under farms_brew_line a dwarf and brews waiting with nobody on them: they go
    first, and with the civilians kept in the shelter a still outside it is put in."""
    pd, w = drink_pd(s), _d(s.get("farms_watch"))
    if not farms_on(ctx.cfg) or pd is None or pd >= conf(ctx.cfg, "farms_brew_line") or not _num_at(w, "stills"):
        return
    waiting = int(_num_at(w, "brew_waiting") or 0)
    late = int(_num_at(w, "brew_not_first") or 0)
    out = int(_num_at(w, "stills_outside") or 0) if _kept_in(s) else 0
    if not late and not out:
        return
    a = {"type": "farms_brew_now"}
    if out:
        a["shelter"] = True
    proposals.append(Proposal("farms_brew", a, f"{pd:.1f} drinks a dwarf, {waiting} brew job(s) at the stills with "
                              "nobody on them: they go before other work"
                              + (f"; {out} still(s) lie outside the shelter the civilians are kept in: "
                                 "put in, with their plants and barrels, no danger near" if out else ""),
                              1 if pd < conf(ctx.cfg, "farms_brew_urgent") else 2))


def containers_rule(s, ctx, proposals, notes) -> None:
    """Empty barrels and pots for the brews to come: the gap to the drink target that the
    plants in store can fill, beyond what the open brew orders will take."""
    from planner_farms import brew_jobs_open, drink_target_per_dwarf
    from planner_industry import CONTAINER_RECIPES, _dry_containers
    pd, sup, st = drink_pd(s), _d(s.get("supplies")), _d(s.get("stocks"))
    if not farms_on(ctx.cfg) or pd is None or "supplies" in _d(s.get("_errors")) or not isinstance(sup.get("empty_barrels"), int):
        return
    if any(p.rule == "containers" for p in proposals) or not _num_at(_d(_d(s.get("buildings")).get("workshops")), "Still"):
        return
    cfg, per = ctx.cfg, ctx.cfg["drinks_per_job"]
    opened = brew_jobs_open(s)
    gap = math.ceil(ctx.citizens * (drink_target_per_dwarf(s, ctx.memory, cfg) - pd) / per) - opened
    more = min(gap, sum(brewable_counts(s)) - opened, int(conf(cfg, "farms_containers_ahead")))
    free = sup["empty_barrels"] + int(sup.get("empty_pots") or 0) - opened
    short = more - max(0, free) - queued(s, CONTAINER_RECIPES)
    if more <= 0 or short < 5:
        return
    wood = int(_num_at(sup, "wood_reach") if _num_at(sup, "wood_reach") is not None else _num_at(st, "wood") or 0)
    recipe, what, n = _dry_containers(s, cfg, None, "", min(20, short), wood, int(_num_at(st, "boulders") or 0))
    if recipe is None:
        return
    proposals.append(Proposal("farms_containers", {"type": "work_order", "recipe": recipe, "amount": n},
                              f"{pd:.1f} drinks a dwarf and plants for {more} more brews, but {max(0, free)} empty "
                              f"barrels and pots once the open brews have theirs: make {n} {what}",
                              2 if pd < conf(cfg, "farms_brew_line") else 5, True))


def mode_rule(s: dict, cfg: dict, proposals: list) -> None:
    """The bridge's side of farms_on (one crop a season, the hands' watch) follows the config."""
    have = _d(s.get("farms")).get("settle")
    if isinstance(have, bool) and have != farms_on(cfg):
        proposals.append(Proposal("farms_mode", {"type": "farms_mode", "on": farms_on(cfg)},
                                  "one crop a plot a season " + ("on" if farms_on(cfg) else "off") + " (farms_on)", 6))


# --- the journal ----------------------------------------------------------------------------

def journal(s: dict, memory) -> list[dict]:
    """A line for each dwarf newly freed of what he could not put down."""
    w, b = _d(s.get("farms_watch")), book(memory)
    n = _num_at(w, "freed")
    if n is None or n == b.get("freed"):
        return []
    b["freed"] = n
    return [{"kind": "hands_freed", "total": n, "last": _l(w.get("last"))[:3]}] if n else []
