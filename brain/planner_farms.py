"""planner_farms: drink, farms and food (split out of planner_industry in
0.105.25, 13c): the drink target and the crisis's drinking, the brew jobs
open, the crops (autofarm's thresholds, or the plots set by the AI), the
farm plots wanted, the kitchen's ban on brewables, fishing, milk, cheese and
eggs. planner_industry re-exports every name here."""

from __future__ import annotations

import math
from culture import layout_style, new_history, profile_from
from digest import _d, _l
from planner_core import *  # noqa: F401,F403
from planner_farms_supply import ban_due, brew_plants_low, farms_on, lift_factor, mode_rule

__all__ = ["drink_short", "_crop_rules", "farm_plots_live", "crops_owned", "drink_known_short", "_farm_crops_rule", "_kitchen_rule", "_seed_reserve_rule", "_fishery_rule", "_dairy_rule", "_eggs_rule", "drink_below_target", "drink_crisis", "drink_target_per_dwarf", "crisis_brew_room", "brew_jobs_open", "brews_unserved", "vessels_spoken_for", "farm_target", "thirsty_farm_extra", "_farm_rule", "drink_swap_wanted"]


def drink_short(s: dict, cfg: dict) -> bool:
    """(0.99.6) Under the urgent drink line and little a still can brew."""
    citizens = max(1, int(_d(s.get("dwarves")).get("total") or 1))
    drink = int(_d(s.get("stocks")).get("drink") or 0)
    sup = _d(s.get("supplies"))
    brewable = int(sup.get("brewable_plants") or 0) + int(sup.get("brewable_growths") or 0)
    return drink < citizens * cfg["urgent_drink_per_dwarf"] and brewable < citizens


def _seeded(crops: dict) -> dict:
    """The crops a plot can grow: seeds in stock and a season (trees have none)."""
    return {k: v for k, v in crops.items() if int(v.get("seeds") or 0) > 0
            and (v.get("seasons") is None or _l(v.get("seasons")))}


def _surface_farm_rule(farms: dict, seeded: dict, drink: int, citizens: int, cfg: dict, proposals: list) -> None:
    # (0.99.6) region2: 10 plots, all underground, nothing planted (25
    # plump helmet seeds, 3 cave wheat) while 500+ seeds of brewable
    # surface crops waited: plots on the surface's soil for them
    under_brew = sum(int(v.get("seeds") or 0) for k, v in seeded.items() if v.get("brews") and v.get("underground"))
    surface_brew = sum(int(v.get("seeds") or 0) for k, v in seeded.items()
                       if v.get("brews") and not v.get("underground"))
    plots_under = int(farms.get("plots_underground") or 0)
    if any(p.rule == "surface_farm" for p in proposals):
        return                       # (0.119) asked already this cycle (planner_newfields.sky_field)
    if (int(farms.get("plots_surface") or 0) == 0 and surface_brew >= cfg["surface_farm_seeds"]
            and under_brew < plots_under * cfg["seeds_per_plot"]):
        n = min(cfg["surface_farm_tiles"], surface_brew)
        proposals.append(Proposal("surface_farm", {"type": "farm_plots", "tiles": n, "dig": False, "outside": True,
                                                   "surface": True},      # (0.111) else soil indoors took the tiles
                                  f"drink is short ({drink} for {citizens}): the {plots_under} plots are "
                                  f"underground with {under_brew} seeds of underground crops to brew, and "
                                  f"{surface_brew} seeds of surface crops wait: lay out {n} tiles of plots "
                                  "on the surface's soil for them", 2))


def _crop_rules(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """(0.99.6) Crops for drink: while drink is short, autofarm's thresholds
    favour the crops a still can brew (the fort has seeds of) and hold back
    the rest; put back to autofarm's default once drink has recovered.
    region2: 18 of 151 plants brewable, drink 42 for 243 dwarves."""
    if memory is None:
        return
    farms = _d(s.get("farms"))
    crops = {k: v for k, v in _d(farms.get("crops")).items() if isinstance(v, dict)}
    if not crops or not has_farms(s):
        return
    if crops_owned(s, memory, cfg) or memory.farm_crops_player:
        # (0.105.7 review) the AI sets the plots itself (autofarm off), or the
        # player took them back: autofarm's thresholds would switch it on
        # again (act_farm_thresholds enables it) in the very cycle
        # set_farm_crops switched it off
        # (0.110) ... but a thirsty fort's surface seeds want a field whoever sets the crops: this
        # return kept the surface field from every fort the AI farms
        import planner_stores as _st
        from planner_booze import field_danger
        if _st.conf(cfg, "stores_fields_on") and not memory.farm_crops_player and drink_short(s, cfg) \
                and not field_danger(s):
            _surface_farm_rule(farms, _seeded(crops), int(_d(s.get("stocks")).get("drink") or 0),
                               max(1, int(_d(s.get("dwarves")).get("total") or 1)), cfg, proposals)
        return
    citizens = max(1, int(_d(s.get("dwarves")).get("total") or 1))
    drink = int(_d(s.get("stocks")).get("drink") or 0)
    # crops a plot can grow: seeds in stock and a season (trees have none)
    seeded = _seeded(crops)
    brew = sorted(k for k, v in seeded.items() if v.get("brews"))
    if drink_short(s, cfg):
        _surface_farm_rule(farms, seeded, drink, citizens, cfg, proposals)
        if not brew:
            # (0.105.35) nothing waits for the player: the AI's own trade asks
            # the next caravan for drink, and the gatherers bring in shrubs and their seeds
            notes.append(f"drink is short ({drink} for {citizens}) and the fort has no seeds of a crop a "
                         "still can brew: the dwarves gather shrubs (for brewing and their seeds) and the AI's "
                         "trade asks the next caravan for drink")
            return
        if memory.farm_steer in ("drink", "crops"):     # (0.105.5) "crops": set_farm_crops sets the plots itself
            notes.append("the farms grow brewable crops while drink is short: " + ", ".join(
                f"{_d(crops[k]).get('name') or k.lower()} ({crops[k].get('seeds')} seeds)" for k in brew[:4]))
            return
        th = {k: cfg["crop_brew_threshold"] for k in brew}
        th.update({k: cfg["crop_other_threshold"] for k in seeded if k not in th})
        proposals.append(Proposal("crops", {"type": "farm_thresholds", "thresholds": th, "steer": "drink"},
                                  f"drink is short ({drink} for {citizens}): farm the crops a still can brew ("
                                  + ", ".join(_d(crops[k]).get("name") or k.lower() for k in brew[:4])
                                  + ") ahead of the rest (autofarm's thresholds)", 2))
    elif memory.farm_steer == "drink" and drink >= citizens * cfg["drink_recovered_per_dwarf"]:
        th = {k: cfg["crop_default_threshold"] for k in seeded}
        if th:
            proposals.append(Proposal("crops", {"type": "farm_thresholds", "thresholds": th, "steer": ""},
                                      f"drink has recovered ({drink} for {citizens}): the farms go back to "
                                      "autofarm's own choice of crops", 5))
    else:
        # (0.104.79) plots left fallow: autofarm plants a crop only while its
        # stock is under the threshold, and its default (50) is a small fort's
        # (Enxah, 88 dwarves: 12 plots, none planted this season, 131 plump
        # helmet seeds, 73 in stock, the stills short of plants for the
        # winter's drink): thresholds that grow with the fort, more for the
        # brewable crops
        plots = int(farms.get("plots") or farms.get("built") or 0)
        planted = sum(int(v.get("planted") or 0) for v in crops.values())
        # (0.105.5) not once the AI sets the plots' crops itself (autofarm is off)
        if plots and planted * 2 < plots and seeded and memory.farm_steer not in ("pop", "crops"):
            th = {k: max(cfg["crop_default_threshold"], citizens * cfg["crop_per_dwarf"]) for k in seeded}
            th.update({k: max(cfg["crop_default_threshold"], citizens * cfg["crop_brew_per_dwarf"]) for k in brew})
            proposals.append(Proposal("crops", {"type": "farm_thresholds", "thresholds": th, "steer": "pop"},
                                      f"{plots - planted} of {plots} farm plots lie fallow this season (autofarm's "
                                      f"thresholds are a small fort's): keep more of each crop for {citizens} "
                                      "dwarves, the brewable ones most", 4))


def farm_plots_live(s: dict, cfg: dict | None = None) -> list:
    """(0.105.5) The report's plots one by one (a bridge from 0.105.5 on;
    an older one: []). (0.110, 1.13) a sown plot is a field, whatever the
    seeds left in store say: planner_stores.sown_fields."""
    import planner_stores as _st
    return _st.sown_fields([p for p in _l(_d(s.get("farms")).get("plot_list")) if isinstance(p, dict)], cfg)


def crops_owned(s: dict, memory, cfg: dict | None = None) -> bool:
    """(0.105.7 review) The AI sets the plots' crops now (autofarm off): it
    did, the player hasn't taken them back, and the report still lists the
    plots with one that can grow something. Else autofarm is the fallback
    (an old bridge or a failed plot list, or only dead plots: no crop logic
    at all otherwise)."""
    if memory is None or getattr(memory, "farm_steer", "") != "crops" or getattr(memory, "farm_crops_player", False):
        return False
    return any(not p.get("dead") for p in farm_plots_live(s, cfg))


def drink_known_short(s: dict, cfg: dict) -> bool:
    """(0.105.7 review) Drink under the urgent line, read from the report: a
    missing stocks section (or count) is not "0 drink"."""
    if "stocks" in _d(s).get("_errors", {}) or not isinstance(_d(s.get("stocks")).get("drink"), (int, float)):
        return False
    citizens = max(1, int(_d(s.get("dwarves")).get("total") or 1))
    return s["stocks"]["drink"] < citizens * cfg["urgent_drink_per_dwarf"]


def _farm_crops_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """(0.105.5) Hammerstirred (2 Nov): six forts' plots lay fallow all year
    with autofarm on (fort B: 4 of 5 fallow, drink 0-11 for 7 dwarves, 147
    seeds; fort E: 4 of 4, drink 9 for 10, 162 seeds). The AI sets each
    plot's crop itself (set_farm_crops: every season where a crop the fort
    has seeds of grows there, brewable first while drink is short) when a
    plot that could grow something lies fallow or holds a crop that can't
    grow there; plots where nothing the fort has grows are said, once."""
    if memory is None:
        return
    mode_rule(s, cfg, proposals)       # (0.106) farms_on for the bridge: here, since a feature off runs no rule
    plots = farm_plots_live(s, cfg)
    if not plots:
        return
    if memory.farm_crops_player:
        # (0.105.7 review) the player switched autofarm back on: theirs
        return
    fm = _d(s.get("farms"))
    citizens = max(1, int(_d(s.get("dwarves")).get("total") or 1))
    drink = int(_d(s.get("stocks")).get("drink") or 0)
    # (0.105.7 review) unknown drink (a failed stocks section) isn't short:
    # it read as 0 and made the rule urgent
    short = drink_known_short(s, cfg) or brew_plants_low(s, cfg)      # (0.106) and before it is
    dead = [p for p in plots if p.get("dead")]
    # (0.105.7 review) said once a season, not every cycle
    season_key = f"{_d(s.get('date')).get('year')}-{_d(s.get('date')).get('season')}"
    if dead and memory.farm_dead_noted != season_key:
        memory.farm_dead_noted = season_key
        where = "surface" if all(not p.get("underground") for p in dead) else "farm"
        notes.append(f"{len(dead)} {where} plot(s) can grow nothing the fort has seeds of, in any season "
                     "(DF offers only \"Leave fallow\"): underground crops need underground plots")
    idle = [p for p in plots if not p.get("dead") and int(p.get("options") or 0) > 0
            and (p.get("fallow") or not p.get("ok_now"))
            and not (farms_on(cfg) and p.get("settled") is True)]        # (0.106) one crop a season
    # the AI hasn't set the crops yet: the later seasons too (autofarm sets only the current one)
    unset = memory.farm_steer != "crops" and any(not p.get("dead") for p in plots)
    # (0.105.33 B4) drink short and the AI's own plots all sown with crops a
    # still can't brew: the bridge swaps them for brewable ones only when
    # asked with drink, and nothing else asked
    swap = short and memory.farm_steer == "crops" and drink_swap_wanted(s, plots)
    from planner_years import fibre_due, fibre_plots      # (0.107) fibre crops while many lack clothes
    fibre = 0 if short else fibre_plots(s, cfg)
    more = bool(fibre) and memory.farm_steer == "crops" and fibre_due(s, memory, cfg, fibre)
    import planner_stores as _st
    if not unset and _st.fields_rule(s, memory, cfg, citizens, plots, proposals):
        return                         # (0.110, 3.7) the season's plan has the plots
    if not idle and not unset and not swap and not more:
        return
    action = {"type": "set_farm_crops", "drink": short}
    if not thread_plants_here(s) and any(_d(c).get("thread") and int(_d(c).get("seeds") or 0) > 0
                                         for c in _d(fm.get("crops")).values()):
        action["thread"] = True
    import planner_booze as _bz                    # (0.109.1) one booze only: the plots newly set brew another
    if _bz.on(cfg) and _bz.wanted(s, cfg):
        action["variety"] = True
    if more:
        action.update(thread=True, thread_plots=fibre)
    why = (f"{len(idle)} of {len(plots)} farm plot(s) lie fallow (or hold a crop that can't grow there) "
           "while the fort has seeds that grow there" if idle else
           f"the {len(plots)} farm plot(s) get a crop for every season the fort's seeds grow in" if unset else
           f"many lack clothes and cloth is short: {fibre} farm plot(s) for a fibre crop" if more and not swap else
           "the AI's farm plots grow crops a still can't brew while a brewable crop the fort has seeds of "
           "could grow there")
    proposals.append(Proposal("farm_crops", action,
                              why + (f": brewable crops first, drink is short ({drink} for {citizens})"
                                     if short else ": set each plot's crop (autofarm off)"),
                              1 if short and idle else 2 if swap else 4))


CROP_SEASONS = ("spring", "summer", "autumn", "winter")


def drink_swap_wanted(s: dict, plots: list) -> bool:
    """(0.105.33 B4) A live plot grows, this season, a crop the AI set that a
    still can't brew, while a brewable crop the fort has seeds of grows there
    this season (underground crops underground, the rest on the surface).
    From the plots' crops when the report gives them (and, from 0.105.33,
    whether the AI set them: ai_now), else from the crops sown this season."""
    fm = _d(s.get("farms"))
    crops = {k: v for k, v in _d(fm.get("crops")).items() if isinstance(v, dict)}
    season = str(fm.get("season") or _d(s.get("date")).get("season") or "")
    def grows_now(c: dict) -> bool:
        ss = c.get("seasons")
        return ss is None or season in _l(ss)
    def brew_for(under) -> bool:
        return any(c.get("brews") and int(c.get("seeds") or 0) > 0 and grows_now(c)
                   and bool(c.get("underground")) == bool(under) for c in crops.values())
    live = [p for p in plots if not p.get("dead")]
    seen = False
    if season in CROP_SEASONS:
        i = CROP_SEASONS.index(season)
        for p in live:
            pc = p.get("crops")
            if not isinstance(pc, list) or len(pc) <= i:
                continue
            seen = True
            c = crops.get(pc[i])
            # (0.105.36) the bridge's own count for this plot (its biome and
            # alignment, as set_farm_crops tests them) when it gives one
            bo = p.get("brew_options")
            can = (bo > 0) if isinstance(bo, int) and not isinstance(bo, bool) else brew_for(p.get("underground"))
            if c is not None and not c.get("brews") and p.get("ai_now") is not False and can:
                return True
    if seen:
        return False
    # an older report (no crops per plot): a crop that doesn't brew is sown
    return any(not c.get("brews") and int(c.get("planted") or 0) > 0 and brew_for(c.get("underground"))
               for c in crops.values())


def _kitchen_rule(s: dict, memory, cfg: dict, proposals: list) -> None:
    """(0.100) Cooking eats brewable plants and fruit and keeps no seed
    (brewing keeps it): while drink is short the kitchen may not cook them;
    the ban is lifted once drink has recovered (only the AI's own bans)."""
    if memory is None:
        return
    citizens = max(1, int(_d(s.get("dwarves")).get("total") or 1))
    st = _d(s.get("stocks"))
    drink = int(st.get("drink") or 0)
    # (0.105.16) meals to spare and drink under its target: cooking a brewable
    # plant adds a meal nobody needs and takes a drink away (B, the Monastery:
    # the ban lifted at 198 drink for 46 with 2,802 meals in store, 62 a dwarf)
    meals = int(st.get("prepared_meals") or 0)
    # (0.105.17) a ban kept for spare meals lifts only 20% over the target (B
    # flipped it at 305 and 315 drink for 44, a target of ~308)
    margin = 1.2 if memory.kitchen_ban else 1.0
    from planner_guests import mouths          # (0.111) the drink's lines, as drink_below_target has them
    drinkers = mouths(s, citizens, cfg, True)
    # (0.111) and the meals have two lines too: one eaten lifted the ban, one cooked set it again
    spare_meals = (meals >= citizens * cfg["meals_per_dwarf"] * cfg.get("kitchen_ban_meals_factor", 3)
                   * (0.85 if memory.kitchen_ban else 1.0)
                   and drink < drinkers * cfg["drink_per_dwarf"] * margin)
    # (0.118t) as soon as drink is short: it waited till fewer plants than dwarves were left to brew
    short = drink_short(s, cfg) or drink_known_short(s, cfg)
    if (short or spare_meals) and not memory.kitchen_ban:
        why = (f"drink is short ({drink} for {citizens})" if short else
               f"drink is under its target ({drink} for {drinkers}) and the fort has meals to spare ({meals})")
        proposals.append(Proposal("kitchen", {"type": "kitchen_brewables", "ban": True},
                                  f"{why}: the kitchen stops cooking the "
                                  "plants and fruit a still can brew (cooking keeps no seed)", 2))
    elif memory.kitchen_ban and not spare_meals and drink >= drinkers * cfg["drink_recovered_per_dwarf"]:
        proposals.append(Proposal("kitchen", {"type": "kitchen_brewables", "ban": False},
                                  f"drink has recovered ({drink} for {drinkers}): the kitchen may cook "
                                  "brewable plants again", 5))
    _meal_drink_rule(s, memory, cfg, proposals)      # (0.105.113 item10)
    _meal_cheap_rule(s, memory, cfg, proposals)      # (0.105.119 item37)
    from planner_flour import flour_rule
    flour_rule(s, memory, cfg, proposals)            # (item7) flour, the worthiest ingredient
    from planner_bushes import bush_rule
    bush_rule(s, memory, cfg, proposals)             # (0.117) quarry bushes threshed: leaves for the cooks, nuts for the fields


MEAL_DRINK_LIFT = 0.5     # (0.105.113 item10) meals under this share of their target: drink may be cooked again
MEAL_CHEAP_VALUE = 3      # (0.105.119 item37) ingredient kinds worth under this a unit are kept from the cooks
MEAL_CHEAP_KEEP_PD = 0.5  # ... while this many units a citizen (20 at least) of the worthier ones are left


# (0.105.123 item22) a want of good meals, once acted on, holds until the good
# meals reach this many times good_meals_pd a dwarf (or nobody is distracted
# for want of one): A and D turned cook_staff on and off ~45 times each in 3 h
# (25 Nov 19:21-22:24) and D's meal_cheap ban came and went within a minute,
# each time the good meals crossed 2 a dwarf (D: 108 for 55)
GOOD_MEAL_LIFT = 1.5


def good_meals_short(s: dict, cfg: dict, citizens: int, held: bool = False) -> bool:
    """(item22) Whether the fort wants good meals: EatGoodMeal distracted
    needs_build_at+ and good meals (worth over 20) under good_meals_pd a
    dwarf; `held` (the AI already acts on the want): until the good meals
    reach GOOD_MEAL_LIFT times that, or nobody is distracted by the need. An
    older report without good_meals: False."""
    good = _d(s.get("supplies")).get("good_meals")
    if not isinstance(good, int) or isinstance(good, bool):
        return False
    pd, need = good / max(1, citizens), unmet(s, "EatGoodMeal")
    if held:
        return pd < cfg["good_meals_pd"] * GOOD_MEAL_LIFT and need > 0
    return pd < cfg["good_meals_pd"] and need >= cfg["needs_build_at"]


def _good_meals_wanted(s: dict, cfg: dict, citizens: int, held: bool = False) -> bool:
    """lavish_due's measure of want (good_meals_short; `held`: with its
    hysteresis); an older report without them: False."""
    return good_meals_short(s, cfg, citizens, held)


def _meal_cheap_rule(s: dict, memory, cfg: dict, proposals: list) -> None:
    """(0.105.119 item37) A meal's worth a serving is about its ingredients'
    worth times the meal's quality, and the cooks take whatever lies
    nearest. C, 25 Nov 18:35 (probe i37meals): 2,189 servings, 47 worth over
    20, 1,049 worth 5 or less; the stores held plant growths, eggs and fish
    at 2 a unit, plants at 3, meat at 3.8, cheese and flour at ~10; a
    quality-4 meal averaged 20.6 (cheap ingredients put it just under the
    bar, A's quality-4 meals 21.7). With the meals at their target (no
    hunger to fear) and the dwarves wanting good meals with few kept, the
    kitchen keeps the cheap kinds (worth under MEAL_CHEAP_VALUE a unit:
    plants, growths, eggs, fish, seeds, milk, fat; meat, cheese and flour
    are never banned) from the cooks, so the lavish meals are made of meat,
    cheese and flour. The bridge (kitchen_cheap) bans only while
    MEAL_CHEAP_KEEP_PD units a citizen of the worthier ones are left, and
    lets go of its ban when they run out (short). Lifted here when the
    meals fall under MEAL_DRINK_LIFT of the target or good meals are enough."""
    if memory is None or not _has_shop(_d(s.get("buildings")), "Kitchen"):
        return
    meals = _d(s.get("stocks")).get("prepared_meals")
    if not isinstance(meals, int) or isinstance(meals, bool):
        return
    citizens = max(1, int(_d(s.get("dwarves")).get("total") or 1))
    target = citizens * cfg["meals_per_dwarf"]
    banned = getattr(memory, "cheap_cook_ban", False)
    keep = max(20, int(citizens * MEAL_CHEAP_KEEP_PD))
    # (item22) a ban kept is lifted only once the good meals are well over the
    # line (good_meals_short held): D lifted and set it again 4 times in 30 min
    if meals >= target and _good_meals_wanted(s, cfg, citizens, held=banned):
        if not ban_due(s, memory, cfg, "kitchen_cheap", banned, keep):         # (0.106) nothing new to ban
            return
        good = _d(s.get("supplies")).get("good_meals")
        proposals.append(Proposal("meal_cheap", {"type": "kitchen_cheap", "ban": True,
                                                 "min_value": MEAL_CHEAP_VALUE, "keep": keep},
                                  f"{good} of {meals} meals are worth over 20 and the store is at its target "
                                  f"({target}): the cooks leave the ingredients worth under {MEAL_CHEAP_VALUE} "
                                  "(plants, eggs, fish) alone and cook good meals of meat, cheese and flour", 8))
    elif banned and (meals < target * MEAL_DRINK_LIFT or not _good_meals_wanted(s, cfg, citizens, held=True)):
        proposals.append(Proposal("meal_cheap", {"type": "kitchen_cheap", "ban": False},
                                  (f"only {meals} meals for {citizens}" if meals < target * MEAL_DRINK_LIFT
                                   else "good meals are enough or few want one")
                                  + ": the cooks may use the cheap ingredients again", 3))


def _meal_drink_rule(s: dict, memory, cfg: dict, proposals: list) -> None:
    """(0.105.113 item10) Meals' worth: a barrel of drink cooked is one
    ingredient of 25-30 servings worth 2-3 each, and the meal's worth a
    serving sinks to the drink's (the good meal DF's EatGoodMeal wants is one
    worth over 20 a serving). A, 25 Nov: 1,201 servings cooked with drink at
    3.4 each, 4,144 without at 9.1; C 4.3 / 6.2; no drink excluded in any of
    the six forts, while 3-73 dwarves were distracted for want of a good
    meal. With meals at their target (meals_per_dwarf a citizen) the cooks
    leave drink alone while the dwarves want good meals and few are kept
    (DF's kitchen exclusions, asked a week apart so new kinds are kept
    too); drink may be cooked again when the meals fall under
    MEAL_DRINK_LIFT of the target (food short, the drink feeds them)."""
    if memory is None or not _has_shop(_d(s.get("buildings")), "Kitchen"):
        return
    st = _d(s.get("stocks"))
    meals, drink = st.get("prepared_meals"), st.get("drink")
    if not isinstance(meals, int) or isinstance(meals, bool) or not isinstance(drink, int):
        return
    citizens = max(1, int(_d(s.get("dwarves")).get("total") or 1))
    target = citizens * cfg["meals_per_dwarf"]
    banned = getattr(memory, "drink_cook_ban", False)
    # only while the dwarves want good meals and few are kept (lavish_due's
    # measure: EatGoodMeal distracted needs_build_at+, good meals under
    # good_meals_pd a dwarf); an older report without them: nothing asked
    sup = _d(s.get("supplies"))
    good = sup.get("good_meals")
    wanted = (isinstance(good, int) and not isinstance(good, bool)
              and good / citizens < cfg["good_meals_pd"] and unmet(s, "EatGoodMeal") >= cfg["needs_build_at"])
    from planner_newfields import drink_for_cups, young_fed
    cups = drink_for_cups(s, memory, cfg)       # (0.115) drink under its target and other food to cook
    if cups:
        if ban_due(s, memory, cfg, "kitchen_drinks", banned):
            proposals.append(Proposal("meal_drink", {"type": "kitchen_drinks", "ban": True},
                                      f"{drink} drink for {citizens}, under its target, and other food to cook: "
                                      "the cooks leave the drink alone", 2))
        return
    if meals >= target and drink > 0 and wanted:
        if not ban_due(s, memory, cfg, "kitchen_drinks", banned):        # (0.106)
            return
        proposals.append(Proposal("meal_drink", {"type": "kitchen_drinks", "ban": True},
                                  f"{meals} meals for {citizens} (the target {target}): the cooks leave drink alone "
                                  "(a barrel cooked makes 25-30 servings worth only the drink's 2-3 each, far "
                                  "from the good meal the dwarves want)", 8))
    elif banned and meals < target * MEAL_DRINK_LIFT and not young_fed(s, cfg, True):
        proposals.append(Proposal("meal_drink", {"type": "kitchen_drinks", "ban": False},
                                  f"only {meals} meals for {citizens}: the cooks may use drink again", 3))


def _seed_reserve_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """(r2h6) The seed reserve. The audit (A1, 14-15 Nov): underground
    farming died in all six forts for want of seed. Plump helmet seeds A 1,
    B 7, C 0, D 0, F 0 (F: 35 of 51 plots dead), while A kept 1,082 plump
    helmets in store: cooking keeps no seed (DF: only brewing, milling,
    processing or eating a plant raw gives it back) and the plump helmet's
    spawn is itself cookable. seedwatch was on in every fort and did not
    hold it. Each farmable crop sown now or grown underground, under
    h6_seed_reserve seeds with seeds or plants to save, keeps its plant and
    seed from the cooks (seed_reserve ban: DF's kitchen exclusions); the
    AI's ban lifts at h6_seed_lift. An underground brewable crop short of
    seed with plants in store gets a small brew order (when none is open):
    the still gives the seed back. Needs the report's farms.seed_bans (the
    bans the AI holds); an older bridge: nothing."""
    fm = _d(s.get("farms"))
    held = fm.get("seed_bans")
    if isinstance(held, dict):
        held = list(held)
    if not isinstance(held, list):
        return
    held = {str(h) for h in held}
    crops = {k: v for k, v in _d(fm.get("crops")).items() if isinstance(v, dict)}
    if not crops:
        return
    reserve, lift = cfg["h6_seed_reserve"], cfg["h6_seed_lift"]

    def n(c, k):
        v = c.get(k)
        return v if isinstance(v, int) and not isinstance(v, bool) else 0

    def farmable(c):
        return c.get("seed") is not False and bool(_l(c.get("seasons")))

    low = [k for k, c in crops.items() if farmable(c) and k not in held and n(c, "seeds") < reserve
           and n(c, "seeds") + n(c, "stock") > 0 and (c.get("underground") or n(c, "planted") > 0)]
    low.sort(key=lambda k: (not crops[k].get("underground"), k != "MUSHROOM_HELMET_PLUMP", n(crops[k], "seeds"), k))
    low = low[:cfg["h6_seed_plants_max"]]
    # (0.106) a crop banned again soon after its ban was lifted keeps it longer
    # (0.118) not one gone from the report: that is no seed and no plant left (all sown), the very crop the ban is for.
    # 209 lifts in the forts' logs, 179 taken back, most with 0-5 seeds
    up = sorted(k for k in held if k in crops and n(crops[k], "seeds") >= lift * lift_factor(memory, cfg, k))
    if low or up:
        a = {"type": "seed_reserve", "target": reserve}
        if low:
            a["ban"] = low
        if up:
            a["lift"] = up
        words = []
        if low:
            words.append(", ".join(f"{_d(crops[k]).get('name') or k.lower()} ({n(crops[k], 'seeds')} seeds)"
                                   for k in low[:4]) + ("..." if len(low) > 4 else "")
                         + f" under {reserve}: the kitchen stops cooking the plant and its seed (cooking "
                         "keeps no seed; brewing or eating it raw gives it back)")
        if up:
            words.append(f"{len(up)} crop(s) have {lift}+ seeds again: the AI's kitchen ban on them lifts")
        proposals.append(Proposal("seed_reserve", a, "; ".join(words), 3 if any(
            crops[k].get("underground") for k in low) else 5))
    # the still gives the seed back: a few underground plants brewed
    short = [k for k, c in crops.items() if farmable(c) and c.get("underground") and c.get("brews")
             and n(c, "seeds") < reserve and n(c, "stock") >= cfg["h6_seed_brew_min"]]
    from planner_farms_supply import seed_rests
    short = [k for k in short if not seed_rests(s, memory, cfg, k, crops)]      # (0.111)
    if not short or queued(s, BREW_RECIPES) > 0:
        return
    if any(p.action.get("type") == "work_order" and p.action.get("recipe") in BREW_RECIPES for p in proposals):
        return
    if memory is not None and _stuck_before(memory, "brew_drink", abs_tick(s), cfg):
        return
    k = min(short, key=lambda k: (k != "MUSHROOM_HELMET_PLUMP", n(crops[k], "seeds")))
    amount = max(1, min(cfg["h6_seed_brew_amount"], n(crops[k], "stock") // 2))
    proposals.append(Proposal("seed_brew", {"type": "work_order", "recipe": "brew_drink", "amount": amount},
                              f"{_d(crops[k]).get('name') or k.lower()}: {n(crops[k], 'seeds')} seeds and "
                              f"{n(crops[k], 'stock')} in store: brew {amount} (the still gives the seed back "
                              "for the underground plots)", 4))


def _fishery_rule(s: dict, cfg: dict, proposals: list) -> None:
    """(0.99.4) Raw fish piling up and no fishery to clean them: only a young
    fort got one (region2: 7940 raw fish at 228 dwarves, meals for the
    lavish cooks cancelled for want of meat or fish)."""
    from planner_newfields import fishery_line          # (0.116) a small fort's fifty never come
    b = _d(s.get("buildings"))
    if _has_shop(b, "Fishery") or int(_d(s.get("stocks")).get("raw_fish") or 0) < fishery_line(s, cfg):
        return
    open_ = [p for p in _l(_d(s.get("projects")).get("open")) if isinstance(p, dict)]
    if _workshops_busy(open_):
        return
    n = int(_d(s.get("stocks")).get("raw_fish") or 0)
    for p in proposals:                    # one workshops level: join the still or kitchen's
        if p.rule == "bottleneck" and p.action.get("kind") == "workshops":
            p.action["shops"] = list(p.action.get("shops") or []) + ["Fishery"]
            p.reason += f"; and a fishery for {n} raw fish"
            p.priority = min(p.priority, 3)
            return
    proposals.append(Proposal("fishery", {"type": "start_project", "kind": "workshops", "shops": ["Fishery"]},
                              f"{n} raw fish and no fishery to clean them for the kitchen: build one", 3))


def _dairy_rule(s: dict, cfg: dict, citizens: int, proposals: list) -> None:
    """(0.104.79) Milk and cheese: the tame cows, goats and the like milked at
    the farmer's workshop, their milk made into cheese there. Cheese is a
    cook's ingredient of more worth than fish and plants (Enxah: no cheese,
    no eggs, 28 dwarves wanting a good meal and 27 good meals for 88), and it
    keeps. Up to `dairy_batch` at a time while the cheese kept is under
    `cheese_per_dwarf` a dwarf; a Beast-friends fort still milks (no harm)."""
    from planner_type_work import herd_early
    if young_fort(s, cfg) and not herd_early(s, cfg) or not _has_shop(s["buildings"], "Farmers"):      # (0.117) a Garden fort's from its first year
        return
    sup, st = _d(s.get("supplies")), _d(s.get("stocks"))
    milkable, milk = int(sup.get("milkable") or 0), int(sup.get("milk") or 0)
    cheese = int(st.get("cheese") or 0)
    if cheese >= citizens * cfg["cheese_per_dwarf"]:
        return
    if milk > 0 and not queued(s, {"make_cheese"}):
        proposals.append(Proposal("dairy", {"type": "work_order", "recipe": "make_cheese",
                                            "amount": min(cfg["dairy_batch"], milk)},
                                  f"{milk} milk and {cheese} cheese for {citizens} dwarves: make cheese "
                                  "(it lifts the meals and keeps)", 6, True))
    elif (milkable > 0 and milk == 0 and not queued(s, {"milk_creature"})
          # (0.105.47) with the herd section, only while one has milk now
          # (planner_husbandry's milking rule then; a job with none ready fails)
          and not isinstance(_d(s.get("herd")).get("milk_now"), int)):
        proposals.append(Proposal("dairy", {"type": "work_order", "recipe": "milk_creature",
                                            "amount": min(cfg["dairy_batch"], milkable)},
                                  f"{milkable} tame animals give milk and the fort has no cheese: milk them "
                                  "(for cheese)", 6, True))


def _eggs_rule(s: dict, cfg: dict, proposals: list) -> None:
    """(0.104.80) Eggs: a hen lays only in a nest box (DF wiki, Nest box);
    Enxah had none. Stone nest boxes are ordered at the mason's while fewer
    are built or free than hens (up to `nest_box_max`), and the bridge pens
    the loose hens and plans the boxes in their pasture."""
    if young_fort(s, cfg):
        return
    sup = _d(s.get("supplies"))
    hens = int(sup.get("egg_layers") or 0)
    if hens < 2:
        return
    want = min(hens, cfg["nest_box_max"])
    built, free = int(sup.get("nest_boxes") or 0), int(sup.get("nest_box_items") or 0)
    herd = _d(s.get("herd"))
    # (0.118) boxes left in a pasture the hens have gone from serve none: counted by the hens that have one, up to twice the most
    lack = int(herd.get("hens_without_box") or 0)
    served = max(0, hens - int(herd.get("egg_layers_loose") or 0) - lack)
    left = min(lack, want - served, 2 * cfg["nest_box_max"] - built) - free - queued(s, {"stone_nest_box"}) if lack else 0
    if built >= want and left <= 0 and not int(herd.get("egg_layers_loose") or 0) \
            and not (free > 0 and int(herd.get("hens_without_box") or 0)):        # (0.118) boxes enough, but not where the hens are
        return
    short = max(left, want - built - free - queued(s, {"stone_nest_box"}))
    if short > 0 and _has_shop(s["buildings"], "Masons"):
        proposals.append(Proposal("nest_box_order", {"type": "work_order", "recipe": "stone_nest_box",
                                                     "amount": min(5, short)},
                                  f"{hens} hens and {built} nest boxes: make stone nest boxes (hens lay only in one)",
                                  5, True))
    loose = hens - int(sup.get("egg_layers_penned") or 0)
    # (0.105.119 item39) the herd section says where the hens are: a pet goes
    # with its owner (the bridge pens none) and a pen whose hens each have a
    # box needs none ("every hen in pasture # has a nest box", A 15, C 13)
    if isinstance(herd.get("egg_layers_loose"), int) and isinstance(herd.get("hens_without_box"), int):
        loose = herd["egg_layers_loose"]
        if loose <= 0 and (free <= 0 or herd["hens_without_box"] <= 0):
            return
    if free > 0 or loose > 0:
        proposals.append(Proposal("eggs", {"type": "nest_boxes", "max": 3},
                                  f"{hens} hens, {built} nest boxes built, {free} free"
                                  + (f", {loose} hens in no pasture" if loose else "")
                                  + ": pen the hens together and put nest boxes in their pasture (for eggs)", 5))


def drink_below_target(s: dict, citizens: int, cfg: dict, memory=None) -> bool:
    """(0.102.2) Drink under the fort's own target per dwarf ((0.104.169) the
    crisis's higher target while the fort is in crisis, given the memory)."""
    drink = _d(s.get("stocks")).get("drink")
    from planner_guests import mouths          # (0.111)
    citizens = mouths(s, citizens, cfg, True)
    return isinstance(drink, (int, float)) and citizens > 0 and drink < citizens * drink_target_per_dwarf(s, memory, cfg)


def drink_crisis(s: dict, memory, cfg: dict) -> bool:
    """(0.104.169) Drink is a crisis lever: the fort is in crisis (crisis.py's
    memory.crisis) and its food isn't thin. Being drunk was by far the fort's
    biggest relief (Teacheroar: inebriation eased -1932 stress across 149
    citizens, the next relief -130) while drink ran under its target. Food
    under the floor wins: the stills' plants are food too."""
    c = getattr(memory, "crisis", None)
    if not (isinstance(c, dict) and c.get("since") and c.get("why")):
        return False
    return food_per_dwarf(s) >= cfg["crisis_drink_food_floor_per_dwarf"]


def drink_target_per_dwarf(s: dict, memory, cfg: dict) -> float:
    """(0.104.169) The drink kept per dwarf: `drink_per_dwarf`, x
    `crisis_drink_share` while drink is a crisis lever."""
    base = float(cfg["drink_per_dwarf"])
    return base * cfg["crisis_drink_share"] if memory is not None and drink_crisis(s, memory, cfg) else base


def crisis_brew_room(s: dict, recipe: str) -> bool:
    """(0.104.169) In a crisis, may the next batch of `recipe` be queued while
    the AI's order of it is still open? Only once the open orders' remaining
    work is all on the stills: every job still to do made (amount_left no
    more than the jobs it has made), so the next batch only waits for a still
    coming free and no copy waits long enough to look stuck.
    (review) DF 53 counts a manager order's amount_left down as its jobs
    FINISH, not as they are made: Teacheroar's live orders all read
    amount_left == amount_total with jobs made and worked (brew_drink 10/10
    with 6 jobs on the stills, stone_crafts 10/10 with 10 made, plaster 1/1
    with its one job worked), so a made job is still in amount_left."""
    for o in _l(s.get("orders")):
        if isinstance(o, dict) and o.get("by_ai") and o.get("recipe") == recipe:
            made = int(_d(o.get("jobs")).get("n") or 0)
            if int(o.get("amount_left") or 0) > made:
                return False
    return True


def brew_jobs_open(s: dict) -> int:
    """(0.104.169, review) The brew jobs the AI's open brew orders have still
    to finish (amount_left: made or not, see crisis_brew_room): each wants an
    empty barrel or pot, so a further brew order is sized by what is left."""
    return sum(max(0, int(o.get("amount_left") or 0)) for o in _l(s.get("orders"))
               if isinstance(o, dict) and o.get("by_ai") and o.get("recipe") in BREW_RECIPES)


def brews_unserved(s: dict, cfg: dict) -> int:
    """(0.113) Of brew_jobs_open, those that have no barrel yet. A brew at the still has taken its barrel, which the
    report counts empty no more; taking the job off as well counted that barrel twice, and each brew under way
    kept one empty barrel from the next order. An older bridge doesn't say: all of them."""
    from planner_table import conf
    held = _d(_d(s.get("farms_watch")).get("brew_holding"))
    if not held or not conf(cfg, "farms_vessels_on"):
        return brew_jobs_open(s)
    n = 0
    for o in _l(s.get("orders")):
        if isinstance(o, dict) and o.get("by_ai") and o.get("recipe") in BREW_RECIPES:
            has = held.get(str(o.get("id")))
            n += max(0, int(o.get("amount_left") or 0) - (has if isinstance(has, int) else 0))
    return n


def vessels_spoken_for(s: dict, cfg: dict) -> str:
    """(0.113) Barrels stand empty, but every one has its brew ordered: said so, not "there are none"."""
    from planner_table import conf
    sup = _d(s.get("supplies"))
    n = int(sup.get("empty_barrels") or 0) + int(sup.get("empty_pots") or 0)
    if n < 1 or not conf(cfg, "farms_vessels_on"):
        return ""
    return (f"each of the {n} empty barrels and pots has its brew ordered already ({brews_unserved(s, cfg)} brews wait "
            "for one): more once the stills have filled them, or the containers ordered are made")


def farm_target(s: dict, traits: dict, citizens: int, cfg: dict) -> int:
    """Farm tiles wanted: per dwarf of the population the fort is growing
    toward (as for bedrooms), more with a higher Agriculture."""
    pop = citizens
    if player_rules(s)["fort_goal"] != "maintain":
        target = growth_target(s, cfg)
        if target > citizens:
            pop = min(target, citizens + cfg["beds_ahead"])
    from planner_guests import mouths          # (0.111) the residents eat, the visitors are served
    pop = mouths(s, pop, cfg, True)
    tiles = math.ceil(pop * cfg["farm_tiles_per_dwarf"] * factor(traits, "agriculture"))
    return max(cfg["min_farm_tiles"], min(cfg["max_farm_tiles"], tiles))


def thirsty_farm_extra(s: dict, memory, citizens: int, cfg: dict, want: int) -> tuple[int, bool]:
    """(0.105.23, 14.1 step 4b) Farm tiles beyond the target while drink is
    under its own target (not only under the urgent line): (tiles, whether
    the brewable seeds are mostly underground crops). B, the Monastery (2 Nov
    23:20): 74 tiles of plump helmets met `farm_target` (66 at 1 a dwarf),
    yet drink stayed at 3 a dwarf with 4 brewable plants in store: the
    harvest was eaten before the stills had it. x(1 + `farm_thirsty_share`),
    at most `farm_thirsty_max_tiles` more, and only with brewable seeds to sow
    in them and somewhere to lay plots (no farm failure on record)."""
    if "stocks" in _d(s.get("_errors")) or memory is None or getattr(memory, "farm_failure", ""):
        return 0, False
    if not drink_below_target(s, citizens, cfg, memory):
        return 0, False
    crops = [v for v in _d(_d(s.get("farms")).get("crops")).values() if isinstance(v, dict)]
    brew = [v for v in crops if v.get("brews") and int(v.get("seeds") or 0) > 0 and _l(v.get("seasons"))]
    seeds = sum(int(v.get("seeds") or 0) for v in brew)
    if seeds <= 0:
        return 0, False
    under = sum(int(v.get("seeds") or 0) for v in brew if v.get("underground"))
    extra = min(math.ceil(want * cfg["farm_thirsty_share"]), cfg["farm_thirsty_max_tiles"], seeds)
    return max(0, extra), under * 2 > seeds


def _farm_rule(s: dict, memory, traits: dict, citizens: int, cfg: dict, proposals: list, notes: list) -> None:
    """Farm plots, placed by the AI itself: on soil or muddy floor the fort
    already has, else a farm level dug in a soil layer."""
    if traits.get("agriculture", 0) <= -100 or citizens < cfg["min_dwarves_for_farms"]:
        return                                   # Hunt and gather: no farms
    have = idle_surface = int(_d(s.get("farms")).get("tiles") or 0)
    # (0.102.3) surface plots with nothing to sow (no seeds of a surface crop
    # that grows in a season; trees' seeds don't go in plots) don't count: the
    # Enxah fort had 42 tiles, 4 of its 6 plots on the surface and bare, and
    # ran dry on its 2 plump helmet plots
    fm = _d(s.get("farms"))
    plots, under = int(fm.get("plots") or 0), int(fm.get("plots_underground") or 0)
    crops = [v for v in _d(fm.get("crops")).values() if isinstance(v, dict)]
    if crops and plots and under < plots and not any(
            int(v.get("seeds") or 0) > 0 and _l(v.get("seasons")) and not v.get("underground") for v in crops):
        have = round(have * under / plots)
    # (0.105.5) Hammerstirred (2 Nov): the forts' surface plots could grow
    # nothing the fort had seeds of in any season (DF's menu: only "Leave
    # fallow"; its seeds nearly all underground crops) while two ran out of
    # drink: the report says so plot by plot, and such plots don't count
    live = farm_plots_live(s, cfg)
    if live:
        have = sum(int(p.get("tiles") or 0) for p in live if not p.get("dead"))
    under_seeds = sum(int(v.get("seeds") or 0) for v in crops
                      if v.get("underground") and _l(v.get("seasons")))
    under_tiles = sum(int(p.get("tiles") or 0) for p in live if p.get("underground") and not p.get("dead"))
    # (0.105.7 review) unknown drink isn't short
    thirsty = drink_known_short(s, cfg)
    # (0.105.7 review) underground plots the AI laid out lately count until
    # the report lists them (else asked again every cooldown)
    asked = _d(getattr(memory, "farm_under_asked", None))
    if (isinstance(asked.get("tick"), int)
            and 0 <= abs_tick(s) - asked["tick"] < cfg["farm_under_wait_days"] * TICKS_PER_DAY):
        # (0.105.33 B4) only the part the plot list doesn't show yet: the
        # bridge lists a placed plot at once, so it was counted twice
        pending = max(0, int(asked.get("tiles") or 0) - under_tiles)
        under_tiles = max(under_tiles, int(asked.get("tiles") or 0))
        have += pending
    # underground crops' seeds wait and no (or too few) underground plots for them
    under_need = (under_seeds >= cfg["seeds_per_plot"] and live
                  and under_tiles < min(under_seeds, cfg["under_farm_tiles"]) and (thirsty or under == 0))
    import planner_newfields as _fy                # (0.115)
    import planner_nofarm as _nf                    # (wave 3) a month and more without a farm
    alarm = _nf.alarm(s, memory, cfg, abs_tick(s))
    sky_last = _fy.sky_last(s, memory, cfg)         # (0.118h) no soil below: the field goes, and grows, under the sky
    if sky_last:
        under_need = False
    if under_need:
        have = min(have, under_tiles)
    idle_surface = max(0, idle_surface - have)       # (0.105.33 B4) never "+-20"
    pr = _d(s.get("projects"))
    open_ = [p for p in _l(pr.get("open")) if isinstance(p, dict)]
    levels = [p for p in open_ if p.get("kind") == "farms"]
    # plots of a farm level still being dug aren't buildings yet
    coming = sum(int(_d(p.get("summary")).get("farm_tiles") or 0) for p in levels if p.get("phase") == "dig")
    want = farm_target(s, traits, citizens, cfg)
    sky = _fy.sky_field(s, memory, traits, cfg, citizens, live, want)         # (0.119) fields follow the seeds
    if sky and not any(p.rule == "surface_farm" for p in proposals):
        proposals.append(Proposal("surface_farm", {"type": "farm_plots", "tiles": sky[0], "dig": False, "outside": True,
                                                   "surface": True}, sky[1], 4))
    if under_need:
        want = max(want, min(under_seeds, cfg["under_farm_tiles"]))
    # (0.105.23, 14.1 step 4b) a thirsty fort farms more for its stills
    extra, extra_under = thirsty_farm_extra(s, memory, citizens, cfg, want)
    want = min(cfg["max_farm_tiles"], want + extra)
    if have + coming >= want * cfg["farm_refill_share"]:
        return
    import planner_stores as _st
    if have and _st.plants_plenty(s, memory, cfg, citizens):
        return                         # (0.110, 3.7) plants for a year and more lie in store: no more land
    if memory.farm_failure:
        # Only the player's problem when the fort is going hungry or thirsty;
        # while it's fed, a smaller field than the rule of thumb is fine.
        st = _d(s.get("stocks"))
        hungry = ("stocks" not in s["_errors"]
                  and (st.get("drink", 0) < citizens * cfg["urgent_drink_per_dwarf"]
                       or st.get("prepared_meals", 0) < citizens * cfg["urgent_meals_per_dwarf"]))
        text = f"farm plots: {memory.farm_failure}"
        if alarm is not None:
            text = _nf.words(alarm, memory.farm_failure, cfg.get("farm_alarm_retry_days", 7))
        if hungry:
            # (0.105.35) nothing waits for the player: the AI muddies a farm room
            # itself (the water works' irrigation), unless the player switched it off
            rules_ = player_rules(s)
            from planner_barren import barren
            from planner_dryland import dry_land
            if barren(memory, cfg) and dry_land(s):       # (0.118) no soil, no shrub, no water to muddy a floor with
                notes.append(f"{text}. Food or drink is running low, and this land gives none: the fort eats its stores "
                             "and its animals and buys the rest from the caravans")
            elif rules_.get("irrigation", True) and rules_.get("water_works", True):
                notes.append(f"{text}. Food or drink is running low: the AI muddies a farm room in stone itself "
                             "(the water works' irrigation) and gathers shrubs meanwhile")
            else:
                notes.append(f"{text}. Food or drink is running low, and the muddied farm level is off on the "
                             "Rules tab: the AI gathers shrubs and trades for food and drink instead")
        else:
            notes.append(f"{text} (the fort is fed, so this can wait)")
    # a farm level that couldn't be dug (no soil) isn't tried, or asked about, again for 4 weeks
    failed = memory.farm_failure_tick
    recent_fail = (failed is not None
                   and 0 <= abs_tick(s) - failed < cfg["farm_dig_retry_days"] * TICKS_PER_DAY)
    if not recent_fail:
        # (fix148 B4) refusals in a row: the wait doubles each time, at least an hour of real time
        from planner_retry_wait import waiting
        recent_fail = waiting(s, memory, "farms", cfg["farm_dig_retry_days"] * TICKS_PER_DAY, abs_tick(s))
    if recent_fail:
        recent_fail = _fy.fields_soon(s, memory, cfg, abs_tick(s)) is not False
    if recent_fail and alarm is not None:
        recent_fail = _nf.waits(s, memory, cfg, abs_tick(s), alarm)       # (wave 3) every week
    if recent_fail and sky_last and _fy.sky_unasked(memory):
        recent_fail = False                         # (0.118h) those refusals were of the ground below alone
    if recent_fail:
        return            # nowhere to farm a few days ago: asking every cooldown changes nothing
    # (a farm level gets one more slot than other levels: food comes first)
    dig = not levels and len(open_) < (pr.get("max_open") or 2) + 1
    n = max(4, min(400, want - have - coming))
    room = _fy.under_room(s, live)
    if room is not None and not sky_last:       # (0.119) no more plots under the ground than seeds for them
        if room - coming < 4:
            return
        n = min(n, room - coming)
    action = {"type": "farm_plots", "tiles": n, "dig": dig}
    first = not has_farms(s)
    # (0.115) seeds of underground crops alone: no plots under the sky, where nothing of them grows
    under_only = first and not _fy.sky_fields(s, cfg)
    if under_only or under_need:
        from dig_keepers import founding
        if founding(s):
            return                               # no staircase yet: no floor and no level to lay them on
    if first and not under_only or sky_last:
        action["outside"] = True     # no farm at all: soil or grass under the sky will do until there's better
    if dig:
        action["style"] = layout_style(profile_from(traits, memory.culture or new_history()))
    if under_need or under_only or (extra and extra_under and not first and not sky_last):
        # (0.105.23) the thirsty fort's extra tiles go where its brewable seeds grow (plump helmets: underground)
        action["underground"] = True     # (0.105.5) subterranean floor only: plump helmets don't grow under the sky
        action.pop("outside", None)
    proposals.append(Proposal(
        "farms", action,
        f"{have} farm tiles" + (f" (+{idle_surface}{'' if any(p.get('dead') and p.get('underground') for p in live) else ' on the surface'} with nothing to sow)" if idle_surface else "")
        + (f" (+{coming} being dug)" if coming else "")
        + f" for a fort heading to {want} tiles: lay out {n} more on soil or muddy floor"
        + (", or dig a farm level in soil" if dig else "")
        + (" (or on the surface: the fort has no farm)" if first and not under_need and not under_only else
           " (or on the surface: no soil was found below)" if sky_last else "")
        + (f" (underground: {under_seeds} seeds of underground crops and {under_tiles} underground tiles"
           + (", drink is short" if thirsty else "") + ")" if under_need else "")
        + (f" (drink is under its target: {extra} tiles more for the brewable crops)" if extra else ""),
        1 if alarm is not None else 2 if first or (under_need and thirsty) else 5))
