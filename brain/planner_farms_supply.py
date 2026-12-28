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
    "farms_table_trim_on": True,       # (0.111) standing meal orders the table's plan would not place now are taken off
    "farms_seed_rest_on": True,        # (0.111) no seed brew of a crop at rest while its drink fills the store
    "farms_table_trim_low": 4,         # (0.117) lavish meals ordered are left standing down to this much good food (ordered from stores_table_worthy)
    "farms_kinds_stand_on": True,      # (0.117) what is asked for all brews holds for those made in the week after, too
    "farms_kinds_follow_on": True,     # (0.111) named brews followed to the store: all that wait, a small order, a rest when nothing comes
    "farms_kinds_tries": 4,            # asks without a drop more of the other drinks ...
    "farms_kinds_rest_days": 14,       # ... then none for this long
    "farms_kinds_order_days": 7,       # a small brew order for the other plants, at most this often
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


def seed_rests(s: dict, memory, cfg: dict, crop: str, crops: dict) -> bool:
    """(0.111) A crop the season's plan leaves unsown (months of its plants in store) while its own drink is
    most of the store: no brew for its seed. 25 Dec: 10 more brews of plump helmet with 2,783 in store
    and 977 of 990 drinks their wine. Its seeds come back with the brews once it is wanted."""
    from planner_stores import conf as st_conf, lopsided, resting
    if not conf(cfg, "farms_seed_rest_on") or not farms_on(cfg) or not st_conf(cfg, "stores_fields_on") or not lopsided(s, cfg):
        return False
    by = _d(_d(s.get("supplies")).get("drink_by_kind"))
    most = max(by, key=lambda k: by[k] if isinstance(by[k], int) else 0)
    was = _d(_d(getattr(memory, "ext", None)).get("stores")).get("rest")
    return f":{crop}:" in f":{most}:" and crop in resting(s, was, cfg, _citizens(s))


def record(action: dict, reply: dict, memory, now: int) -> None:
    """The feature's `record`: what a ban covered, and the seed bans' comings and goings."""
    t, r, b = action.get("type"), _d(reply), book(memory)
    if action.get("type") == "work_order" and action.get("why") == "other_drinks" and not action.get("dry_run"):
        b["kinds_order"] = now
    if r.get("ok") is not True or action.get("dry_run"):
        return
    if t == "farms_brew_kinds":
        k = _d(b.get("kinds"))
        b["kinds"] = {"at": now, "n": int(k.get("n") or 0) + 1, "was": k.get("was", b.get("others"))}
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
    n, k = other_drinks(s), _d(b.get("kinds"))
    if n is not None:
        b["others"] = n
        if k and (k.get("was") is None or n >= k["was"] + 5 or n < k["was"]):      # it came (or was drunk): counted afresh
            b["kinds"] = {"at": k.get("at"), "n": 0 if k.get("was") is not None and n >= k["was"] + 5 else k.get("n", 0), "was": n}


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


def other_drinks(s: dict) -> int | None:
    """The drinks in store that aren't of the commonest kind (None: unread)."""
    by = _d(s.get("supplies")).get("drink_by_kind")
    if "supplies" in _d(s.get("_errors")) or not isinstance(by, dict):
        return None
    v = [int(n) for n in by.values() if isinstance(n, (int, float)) and not isinstance(n, bool)]
    return sum(v) - max(v) if v else 0


def kinds_rest(s: dict, memory, cfg: dict) -> str:
    """(0.111) Why no more brews are named now, "" when they may be. 25 Dec: 13 asks in 32 days, 22
    brews named, and 99% of the drink stayed plump helmet wine: each brew was cancelled and made again."""
    k = _d(_read(memory).get("kinds"))
    if not conf(cfg, "farms_kinds_follow_on") or int(k.get("n") or 0) < conf(cfg, "farms_kinds_tries"):
        return ""
    now, at = abs_tick(s), k.get("at")
    if not isinstance(at, int) or not 0 <= now - at < conf(cfg, "farms_kinds_rest_days") * TICKS_PER_DAY:
        return ""
    w = _d(s.get("farms_watch"))
    free, away = _num_at(w, "barrels_free"), _num_at(w, "barrels_away")
    return (f"{k['n']} times waiting brews were asked for another plant and no other drink came to the store"
            + (f" ({free} empty barrels and pots in reach, {away} out of it)" if free is not None else "")
            + ": asked again later")


def table_trim(s: dict, ctx, proposals, notes) -> None:
    """(0.111) The table's plan (planner_stores) held new meal orders back, but those placed before stood
    on: 28 fine and 18 lavish meals with 2 meat and no cheese or flour in store, cancelled for want of a
    cookable item for a month, and the few that were cooked were poor ones. The AI's own are taken off."""
    from planner_core import MEAL_RECIPES
    from planner_stores import table_plan
    if not farms_on(ctx.cfg) or not conf(ctx.cfg, "farms_table_trim_on") or "orders" in _d(s.get("_errors")):
        return
    plan = table_plan(s, ctx.memory, ctx.cfg)
    if plan is None or plan["mode"] != "good":
        return
    for o in _l(s.get("orders")):
        r = _d(o).get("recipe")
        if r not in MEAL_RECIPES or o.get("by_ai") is not True or o.get("repeats") or not _num_at(o, "amount_left") \
                or plan["lavish" if r == "prepare_lavish_meal" else "plain"] or not isinstance(o.get("id"), int):
            continue
        if any(p.action.get("order_id") == o["id"] for p in proposals):
            continue
        if r == "prepare_lavish_meal" and plan["worthy"] >= conf(ctx.cfg, "farms_table_trim_low"):
            continue                     # (0.117) two lines: 20 were ordered at 8 units and taken off next cycle at 7 (26 Dec)
        proposals.append(Proposal("farms_table", {"type": "cancel_work_order", "order_id": o["id"]},
                                  f"{o['amount_left']} {r.replace('_', ' ')}(s) still stand, the meals are at their target and "
                                  f"{plan['worthy']} units of cheese, flour, meat and bush leaves are in store: they would be poor ones, or "
                                  "none. Taken off; good ones are ordered when there is food for them", 6))
        return


def other_brew_rule(s: dict, ctx, proposals, notes) -> None:
    """(0.111) One drink over 60% of a full store, other plants waiting and no brew open that could
    take them: a small order, whose jobs farms_brew_kinds then asks for those plants."""
    import planner_booze as _bz
    from planner_stores import lopsided
    cfg, w = ctx.cfg, _d(s.get("farms_watch"))
    if not farms_on(cfg) or not conf(cfg, "farms_kinds_follow_on") or not _bz.on(cfg) or not lopsided(s, cfg):
        return
    pd = drink_pd(s)
    if pd is None or pd < conf(cfg, "farms_brew_line") or s.get("civ_alert") is True or "orders" in _d(s.get("_errors")):
        return
    at, now = _read(ctx.memory).get("kinds_order"), abs_tick(s)
    if isinstance(at, int) and 0 <= now - at < conf(cfg, "farms_kinds_order_days") * TICKS_PER_DAY:
        return
    if kinds_rest(s, ctx.memory, cfg) or queued(s, BREW_RECIPES) > 0 or not _num_at(w, "stills") \
            or any(p.action.get("recipe") in BREW_RECIPES for p in proposals):
        return
    kinds = {k: n for k, n in _d(_d(s.get("farms_kitchen")).get("brew_kinds")).items() if isinstance(n, int) and n >= 5}
    free = _num_at(w, "barrels_free")
    from planner_table import unclaimed
    n = min(4, len(kinds) * 2, 4 if free is None else unclaimed(s, cfg, int(free)) - 2)
    if n < 1:
        return
    proposals.append(Proposal("farms_other_brew", {"type": "work_order", "recipe": "brew_drink", "amount": n,
                                                   "why": "other_drinks"},
                              "most of the drink is of one kind and " + ", ".join(
                                  f"{v} {k.lower().replace('_', ' ')}" for k, v in sorted(kinds.items())[:4])
                              + f" wait unbrewed: {n} brew(s), asked for those plants by name", 6, True))


def _kept_in(s: dict) -> bool:
    wk = _d(_d(s.get("society")).get("weather_keep_in"))
    return s.get("civ_alert") is True or bool(_num_at(wk, "members"))


def brew_rule(s, ctx, proposals, notes) -> None:
    """Drink under farms_brew_line a dwarf and brews waiting with nobody on them: they go
    first, and with the civilians kept in the shelter a still outside it is put in."""
    pd, w = drink_pd(s), _d(s.get("farms_watch"))
    from planner_newfields import picking_glut
    line = conf(ctx.cfg, "farms_brew_line")
    if picking_glut(s, ctx.cfg):                       # (0.115) everybody picks: the still is manned before its line
        line = max(line, ctx.cfg["drink_per_dwarf"])
    if not farms_on(ctx.cfg) or pd is None or pd >= line or not _num_at(w, "stills"):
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
    from planner_farms import brew_jobs_open, brews_unserved, drink_target_per_dwarf
    from planner_industry import CONTAINER_RECIPES, _dry_containers
    pd, sup, st = drink_pd(s), _d(s.get("supplies")), _d(s.get("stocks"))
    if not farms_on(ctx.cfg) or pd is None or "supplies" in _d(s.get("_errors")) or not isinstance(sup.get("empty_barrels"), int):
        return
    if any(p.rule == "containers" for p in proposals) or not _num_at(_d(_d(s.get("buildings")).get("workshops")), "Still"):
        return
    cfg, per = ctx.cfg, ctx.cfg["drinks_per_job"]
    opened = brew_jobs_open(s)
    gap = math.ceil(ctx.citizens * (drink_target_per_dwarf(s, ctx.memory, cfg) - pd) / per) - opened
    plants = sum(brewable_counts(s))
    more = min(gap, plants - opened, int(conf(cfg, "farms_containers_ahead")))
    free = sup["empty_barrels"] + int(sup.get("empty_pots") or 0)
    reach = _num_at(s.get("farms_watch"), "barrels_free")           # (0.111) those a brewer can get at
    from planner_table import unclaimed                             # (0.112) ... and no pile has claimed
    free = unclaimed(s, cfg, free if reach is None else min(free, int(reach))) - brews_unserved(s, cfg)
    # (0.113) the brews ordered already count too: the drink rule goes by every empty barrel, the piles' own as well, and
    # ten brews with none to go into covered the target, so nobody made any
    owed, more = min(max(0, -free), plants) if gap + opened > 0 else 0, max(0, more)
    short = more + owed - max(0, free) - queued(s, CONTAINER_RECIPES)
    if short < (1 if pd < conf(cfg, "farms_brew_line") else 5):       # (0.118t) a small fort is never short of five
        return
    short = max(short, 3)                                             # (_dry_containers makes no fewer)
    wood = int(_num_at(sup, "wood_reach") if _num_at(sup, "wood_reach") is not None else _num_at(st, "wood") or 0)
    recipe, what, n = _dry_containers(s, cfg, None, "", min(20, short), wood, int(_num_at(st, "boulders") or 0))
    if recipe is None:
        return
    proposals.append(Proposal("farms_containers", {"type": "work_order", "recipe": recipe, "amount": n},
                              f"{pd:.1f} drinks a dwarf and plants for {more} more brews"
                              + (f", {owed} ordered ones with no barrel to go into" if owed else "") + f", but {max(0, free)} empty "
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
    told = _d(w.get("full_hands"))                       # (0.118) those found by DF's own cancels
    n = _num_at(w, "freed")
    if n is not None:
        n += _num_at(told, "freed") or 0
    if n is None or n == b.get("freed"):
        return []
    b["freed"] = n
    # (0.118n) the latest of both watches first: three old ones of the one hid each new one of the other
    last = sorted(_l(told.get("last")) + _l(w.get("last")), key=lambda r: -(_num_at(_d(r), "tick") or 0))
    return [{"kind": "hands_freed", "total": n, "last": last[:3]}] if n else []
