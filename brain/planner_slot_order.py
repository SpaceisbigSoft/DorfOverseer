"""(0.107.3) Who gets the cycle's few action slots: survival and defence first.

hold_classes sorts the steps for a crisis: nearly all of the fort's work is
"survival" there (dumps, trade, crafts), so by it a chore and the cistern are equals.
And select() took the steps by priority alone: a soldier's uniform (5) waited for a
finished project's paperwork (4). Replayed over 154 saved forts of 5 and 23 Dec
(924 cycles), 2,057 times a survival or defence step waited in a cycle where such
work took a slot.

1. slot_class(): a short list. "survival": water, food, the wounded, the dead, ways out,
   lives in danger, and whatever its own rule calls urgent (priority 0-2);
   "defence": hold_classes' defence; "other": the rest.
2. first(): survival and defence before "other", each in the order planner_upkeep
   gave it; so no "other" step takes a slot such a step wanted.
3. Nothing waits for good. Within survival and defence a step held upkeep_first_wait
   cycles, aged to the floor rank, goes before one that has not waited (a noisy defence rule
   goes, and its own wait starts again); an "other" step held upkeep_low_wait cycles
   gets, the longest wait first, the cycle's one extra slot, on top of the ordinary ones (planner_upkeep.Slots).
4. free(): settings that cost the game nothing (a flag or a number written, no
   job made, no item moved, no long search) use no slot, upkeep_free_max a cycle;
   those over it queue as before. The overseer sends them in one call (send_together).

`upkeep_first_on` False: the order and the slots as before."""

from __future__ import annotations

import hold_classes as _hc
from dfhack import DFHackError
from planner_core_base import limit_exempt

DEFAULTS = {
    "upkeep_first_on": True,
    "upkeep_first_wait": 3,     # cycles held after which a survival or defence step goes before a fresh one of its rank
    "upkeep_low_wait": 3,       # cycles held after which another step has the cycle's extra slot
    "upkeep_free_max": 8,       # settings a cycle that use no slot
}
SURVIVAL, DEFENCE, OTHER = "survival", "defence", "other"
URGENT = 2                     # a rule's own word that it is urgent (planner_upkeep.AGE_FLOOR is the next)

SURVIVAL_RULES = frozenset({
    # water
    "water", "water_traffic", "water_zone", "well", "well_dig", "well_lid", "well_parts", "well_rescue", "well_safety",
    "well_shaft", "cistern", "cistern_parts", "cistern_shut", "frost_water_zone", "frost_well", "ice_shore_well",
    "ice_traffic", "ice_zones", "winter_water", "thirst", "secrets", "waterworks_shut", "waterworks_check", "magma_guard",
    "magma_reclaim", "magma_shut", "lure_shut",
    # drink and food
    "drink", "drink_fruit", "food", "food_standing", "food_store", "food_store_level", "farms", "farm_crops",
    "surface_farm", "crops", "kitchen", "seed_reserve", "seed_brew", "fat_ban", "meal_drink", "containers", "farms_brew",
    "farms_brew_now", "farms_brew_kinds", "farms_kinds", "farms_field", "farms_containers", "farms_reserve", "farms_free_hands", "stores_fields", "stores_cheese", "stores_cull", "fishery", "butchery_labor", "butchery_shop", "slaughter",
    "hunting", "hunting_stop", "fruit_pickers", "fruit_zone", "fruit_resume", "gather", "pasture", "new_pasture",
    "firstyear_basics",
    # the wounded and the sick
    "hospital", "hospital_beds", "hospital_burrow", "hospital_guard", "hospital_stock", "doctor_patient", "doctor_post",
    "staff", "care_clean", "care_diagnose", "care_feed", "infected_rest", "traction", "traction_parts", "traction_rest",
    "bed_rest", "soap", "soap_rush", "syndrome_clean", "syndrome_quarantine", "miasma_clear", "rescue_labor",
    # ways out, lives in danger
    "stranded", "insane", "insane_water", "patient_water", "held_thirst", "cave_in_dig_out", "way_in", "way_out", "way_out_dig", "second_way",
    "remove_webs", "location_access", "gates_tree", "gates_fell_tree", "gates_tree_stair", "vault_open", "alarm_work", "alarm_work_in",
    # tantrums, moods, the jailed
    "stress_care", "stress_danger", "stress_release", "calm_burrow", "break_fights", "fight_watch", "staff_tantrum",
    "tantrum_soldier", "chronic_care", "jail_urgent", "prisoners_water", "mood", "mood_shelter", "mood_hospital",
    "mood_place_shop", "mood_rush", "mood_fell", "mood_logs",
    # the dead (ghosts)
    "burial", "burial_coffins", "burial_others", "burial_assign", "coffins", "slabs", "slabs_ghost", "tombs_ghosts",
    "ghost_mason", "ghost_masons", "homes_ghost_slab",
    # what all of it is done with
    "tools", "picks", "wood_axe", "found",
})
# levels dug for these are survival; any other level of a rule above is work
LEVELS = frozenset({"hospital", "well", "farms", "tombs"})
FOOD_SHOPS = frozenset({"fishery", "butchery_shop", "food", "drink", "kitchen"})

# Each looked up in lua/: writes a flag or a number, and nothing walks, drops or is made
FREE_ACTIONS = frozenset({
    "kitchen_cheap", "kitchen_drinks", "kitchen_fat", "kitchen_brewables", "kitchen_skill", "seed_reserve",
    "set_farm_crops", "farm_thresholds", "train_cook",
    "tool", "gear_tools",                                       # a DFHack tool or a labour on or off
    "set_uniform", "set_uniform_weapon", "adopt_uniform",       # (unstick_uniforms drops things, assign_kit searches)
    "location_access", "set_population_cap", "approve_orders", "allow_stone", "set_standing_orders",
    # (0.113) the bridge's own switches, sent when a fort is new: in the first cycles they took the pasture's, the fields'
    # and the first gate's slots (three a cycle)
    "arrivals_set", "caverns_switches", "defence_switch", "finished_mode", "mission_opts", "name_squad",
    "trade_terms",                                              # (0.114) a table of numbers; sent 25 times in 32 days with caravans about (B, 25 Dec)
})


def cfg_of(cfg, key):
    v = cfg.get(key) if isinstance(cfg, dict) else None
    return DEFAULTS[key] if v is None else v


def on(cfg) -> bool:
    return bool(cfg_of(cfg, "upkeep_first_on"))


def _act(p) -> dict:
    a = getattr(p, "action", None)
    return a if isinstance(a, dict) else {}


def slot_class(p) -> str:
    """survival, defence or other: whose slot it is."""
    a, rule = _act(p), getattr(p, "rule", None)
    if (getattr(p, "priority", None) or 0) <= URGENT or any(a.get(k) for k in _hc.SAFE_FLAGS):
        return SURVIVAL
    cls = _hc.rule_class(rule)
    if a.get("type") == "start_project" and cls != DEFENCE:
        return SURVIVAL if a.get("urgent") and not a.get("royal") or rule in FOOD_SHOPS or (
            rule in SURVIVAL_RULES and a.get("kind") in LEVELS) else OTHER
    if cls == DEFENCE:
        return DEFENCE
    if rule in SURVIVAL_RULES:
        return SURVIVAL
    # a rule in no table (the strategist's go by what the step does)
    if (cls is None or rule in _hc.BY_ACTION) and _hc.ACTION_CLASS.get(a.get("type")) == DEFENCE:
        return DEFENCE
    return OTHER


def vital(p) -> bool:
    """Not one that waits behind the fort's work (danger's own rules use no slot, and keep their lead)."""
    return limit_exempt(getattr(p, "rule", "")) or slot_class(p) != OTHER


def first(ordered: list) -> list:
    """Survival and defence, then the rest, each in the order given."""
    return [p for p in ordered if vital(p)] + [p for p in ordered if not vital(p)]


def free(p) -> bool:
    return _act(p).get("type") in FREE_ACTIONS


def send_together(bridge, steps: list) -> dict:
    """The settings among a cycle's steps in one call to the game: {id(step): its reply, or the error
    act() would have raised}. {} where there are fewer than two or the bridge has no batch: each
    is sent alone then. After no answer none is sent again."""
    steps = [p for p in steps if free(p)]
    if len(steps) < 2 or not callable(getattr(bridge, "can_batch", None)) or not bridge.can_batch():
        return {}
    out: dict = {}

    def told(p):
        def got(reply, error):
            out[id(p)] = reply if error is None else error
        return got
    for p in steps[:-1]:
        bridge.defer(p.action, told(p))
    told_last = told(steps[-1])
    try:
        told_last(bridge.act(steps[-1].action), None)
    except DFHackError as e:
        told_last(None, e)
    return out
