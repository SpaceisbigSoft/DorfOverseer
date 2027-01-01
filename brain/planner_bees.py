"""(0.111, 9.3) Bees: two hives by the way in, honey, wax and mead.

DF's beekeepers fetch the nearest wild colony wherever it hangs, so nothing is begun before the
bridge knows one within the arrivals' leash of a way in (bees_watch.wild_near), and the hives ask
for nobody while an alarm stands or an enemy is about (bees_tend). Then, one step at a time: two
wooden hives, two jugs, the honeycomb pressed, the honey brewed to mead, one lot of wax made to
crafts. Only with drink and meals at hand, free hands, and no luxury held back (planner_crafts.hands_free).

bees_on is False: no game has shown a hive placed, a colony fetched or a comb taken by the AI.
State: memory.ext["bees"] = {step: the tick last asked}."""

from __future__ import annotations

from digest import _d
from planner_core import RECIPE_SHOPS, TICKS_PER_DAY, WOOD_ELSEWHERE, Proposal, _has_shop, abs_tick, queued, young_fort
from planner_crafts import _n, hands_free
from planner_sheltered_hives import prefer

RECIPE_SHOPS.update({"press_honeycomb": "ScrewPress", "wax_crafts": "Craftsdwarfs"})
WOOD_ELSEWHERE["wooden_hive"] = "Craftsdwarfs"

CONFIG = {
    "bees_on": False,
    "bees_hives": 2,
    "bees_days": 14,                  # the same step again at the soonest
    "bees_drink_pd": 5,               # drinks and meals a dwarf before anyone keeps bees
    "bees_meals_pd": 3,
}


def conf(cfg, k):
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def outdoors_safe(s: dict, ctx) -> bool:
    from planner_core import _traits, reachable_threats
    from planner_farms import farm_plots_live  # noqa: F401  (loads the farms' names first)
    from planner_booze import field_danger
    if s.get("civ_alert") is not False or field_danger(s) or "others_on_map" in _d(s.get("_errors")):
        return False
    traits = getattr(ctx, "traits", None) or (_traits(s) if isinstance(s.get("settings"), dict) else {})
    return not reachable_threats(s, traits, ctx.cfg)


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    cfg, w = ctx.cfg, _d(s.get("bees_watch"))
    if not conf(cfg, "bees_on") or not w or w.get("error"):
        return
    safe = outdoors_safe(s, ctx)
    sheltered = prefer(s, ctx)
    sw = _d(s.get("sheltered_hives")) if sheltered else {}
    flags = {"sheltered": True} if sheltered else {}
    recall = _n(sw.get("recall")) if "recall" in sw else _n(w.get("tend_shut"))
    tend = _n(sw.get("tend")) if "tend" in sw else _n(w.get("tend_safe"))
    stop = _n(sw.get("stop"))
    if _n(w.get("hives")) and (not safe and recall or safe and tend):
        recall_now = sheltered and (not safe or stop > 0)
        rule_name = "sheltered_hives_recall" if recall_now else "bees_tend"
        why = "no beekeeper goes out while there is danger outside: the hives ask for nobody"
        if safe:
            why = ("some hive work no longer has a safe return or colony source" if stop else
                   "the hives ask for a colony near the way in, and give their honeycomb where another colony can take the place")
        action = {"type": "bees_tend", "safe": safe, **flags}
        if recall_now:
            action["recall_only"] = True
        proposals.append(Proposal(rule_name, action, why, 2 if recall_now or not safe else 5))
        return
    if not safe or young_fort(s, cfg) or _d(getattr(ctx.memory, "crisis", None)).get("since") or not hands_free(s, cfg) \
            or {"stocks", "supplies", "orders", "buildings", "bees_watch"} & set(_d(s.get("_errors"))):
        return
    st, su, b, now = _d(s.get("stocks")), _d(s.get("supplies")), _d(s.get("buildings")), abs_tick(s)
    if _n(st.get("drink")) < ctx.citizens * conf(cfg, "bees_drink_pd") \
            or _n(st.get("prepared_meals")) < ctx.citizens * conf(cfg, "bees_meals_pd"):
        return
    asked = _d(_d(getattr(ctx.memory, "ext", None)).get("bees"))

    def due(step):
        t = asked.get(step)
        return not isinstance(t, int) or not 0 <= now - t < conf(cfg, "bees_days") * TICKS_PER_DAY

    def order(recipe, n, why):
        if n > 0 and due(recipe) and not queued(s, {recipe}):
            proposals.append(Proposal("bees_order", {"type": "work_order", "recipe": recipe, "amount": n}, why, 8, True))
            return True
        return False

    # what the bees gave is used first, wherever the hives are now
    if _n(w.get("honey")) and _has_shop(b, "Still") and _n(su.get("empty_barrels")) + _n(su.get("empty_pots")) >= 3 \
            and order("make_mead", 1, f"{w['honey']} honey in store: brew mead"):
        return
    if _n(w.get("honeycomb")) and _n(w.get("jugs")) and _has_shop(b, "ScrewPress") \
            and order("press_honeycomb", min(2, _n(w["honeycomb"])), f"{w['honeycomb']} honeycomb: press the honey out into a jug"):
        return
    if _n(w.get("wax")) and _has_shop(b, "Craftsdwarfs") and order("wax_crafts", 1, f"{w['wax']} wax cake(s): crafts of it"):
        return
    want, have = int(conf(cfg, "bees_hives")), _n(w.get("hives"))
    wild_near = _n(sw.get("wild_near")) if sheltered else _n(w.get("wild_near"))
    if have < want and not wild_near and not _n(w.get("colonies")):
        return                                                # none to fetch near the way in: nothing is begun
    wood = _n(st.get("wood")) - ctx.citizens * cfg["wood_per_dwarf"]
    if have < want and _n(w.get("hive_items")) and due("bees_place"):
        site = "in a sheltered garden flank" if sheltered else "under the sky by the way in"
        proposals.append(Proposal("bees_place", {"type": "bees_place", "max": want, **flags},
                                  f"{wild_near} wild colony(ies) of honey bees near the way in and a hive in "
                                  f"store: set it up {site}", 8))
    elif have + _n(w.get("hive_items")) < want:
        if wood >= 10 and _has_shop(b, "Craftsdwarfs"):
            order("wooden_hive", want - have - _n(w.get("hive_items")),
                  f"{_n(w.get('wild_near'))} wild colony(ies) of honey bees near the way in: hives for honey, wax and mead")
    elif _n(w.get("jugs")) < 2 and wood >= 10 and _has_shop(b, "Craftsdwarfs"):
        order("wooden_jug", 2 - _n(w.get("jugs")), "a jug for the honey of the hives")


def off_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """The feature off: the AI's own hives send nobody out any more."""
    sheltered = prefer(s, ctx)
    sw = _d(s.get("sheltered_hives")) if sheltered else {}
    recall = _n(sw.get("recall")) if "recall" in sw else _n(_d(s.get("bees_watch")).get("tend_shut"))
    if recall:
        flags = {"sheltered": True} if sheltered else {}
        name = "sheltered_hives_recall" if sheltered else "bees_tend"
        proposals.append(Proposal(name, {"type": "bees_tend", "safe": False, **flags}, "bees are off: the AI's hives ask for nobody", 6))


def record(action: dict, reply: dict, memory, now: int) -> None:
    step = action.get("recipe") if action.get("type") == "work_order" else action.get("type")
    if step in ("make_mead", "press_honeycomb", "wax_crafts", "wooden_hive", "wooden_jug", "bees_place") \
            and _d(reply).get("ok") is True and not action.get("dry_run") and not reply.get("dry_run"):
        memory.ext["bees"][step] = now
