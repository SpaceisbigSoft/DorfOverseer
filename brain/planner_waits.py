"""(0.110 3.10) The rules that never acted in the night runs of 24 Dec 2026 (207 of 526), and what each waits for.
Those seen to act since moved from WAITS to ACTED; those taken out: GONE.

WAITS[rule] = (why, what it waits for, the test that wakes it): `why` is one of
  occasion   the danger or lack it is for did not come
  settled    all is as it wants already (a mode message, a labour everybody has)
  gated      another step must come first (a cavern way, a finished waterwork, an engine)
  character  another preset's: all four forts were War-hold
  map        this site can't have it
  off        its switch is off
  shadowed   another rule gets there first
  held       proposed, and held by the cycle's limits
  dead       can't come true in an unattended fort with this bridge: kept for an older bridge or for the player
The test is tests/test_<name>.py, seen to make the brain propose the rule (the files run with Proposal recorded,
25 Dec); "" where no test does yet: UNTESTED names those, tests/test_110_idle_waits.py lets the list only shrink.

OCCASION: for dangers a report shows plainly, whether the occasion is there. watch_rule says so when one stands
for days and its rule asks nothing: a rule gone silent is found in the first night, not by a count years later."""

from __future__ import annotations

from digest import _d, _l
from util import is_int, is_num

DAY = 1200
SILENT_DAYS = 3


def _n(v) -> int:
    return v if is_int(v) else 0


def _reach(s) -> int:
    return _n(_d(s.get("others_on_map")).get("threats_that_can_reach_dwarves"))


def _fire(s, cfg):
    f = _d(_d(s.get("threats")).get("fire"))
    return _n(f.get("fires")) > 0 and any(is_num(_d(x).get("near")) and x["near"] <= cfg.get("fire_guard_near", 40)
                                          for x in _l(f.get("spots")))


def _raising(s, cfg):
    u = _d(_d(s.get("threats")).get("undead"))
    return (bool(u.get("reanimating")) and _n(u.get("surface_corpses")) >= cfg.get("reanimate_corpses", 5)
            and not _n(u.get("undead")) and not _reach(s))


def _caught(s, cfg):
    p = _d(_d(s.get("threats")).get("prisoners"))
    return _n(p.get("caged")) > 0 and not p.get("cage_rooms")


def _dogs(s, cfg):
    return _n(_d(_d(_d(s.get("society")).get("animals")).get("gate")).get("free")) > 0 and not _reach(s)


def _tombs_shut(s, cfg):
    d = _d(s.get("dead"))
    return _n(d.get("unburied")) > 0 and _n(d.get("free_tombs_no_citizens")) > 0


def _walled_in(s, cfg):
    for c in _l(_d(_d(s.get("env_hazards")).get("cave_ins")).get("list")):
        c = _d(c)
        if _n(c.get("ago")) >= 2 * DAY and any(is_int(_d(t).get("x")) for t in _l(c.get("trapped"))) and not _reach(s):
            return True
    return False


OCCASION = {"fire_guard": _fire, "reanimation": _raising, "prisoners": _caught, "gate_dogs": _dogs, "burial": _tombs_shut,
            "cave_in_dig_out": _walled_in}


def watch_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """The occasions that stand while their rule is silent (memory.ext["idle"]["since"]: rule -> tick)."""
    if not ctx.cfg.get("idle_waits_on", True):
        return
    book = ctx.memory.ext.setdefault("idle", {}).setdefault("since", {})
    asked = {p.rule for p in proposals}
    for rule, there in OCCASION.items():
        try:
            yes = there(s, ctx.cfg)
        except Exception:  # noqa: BLE001  (an odd report: no word on it)
            yes = False
        fired = _d(getattr(ctx.memory, "last_fired", None)).get(rule)
        if not yes or rule in asked:
            book.pop(rule, None)
            continue
        at = book.get(rule)
        if not is_int(at) or at > ctx.now:
            at = ctx.now
        if is_int(fired) and at < fired <= ctx.now:
            at = fired
        book[rule] = at
        days = (ctx.now - at) // DAY
        rest = 2 * _n(ctx.cfg.get(f"{rule}_cooldown_ticks")) // DAY
        if days >= max(SILENT_DAYS, rest):
            notes.append(f"rule {rule} is silent though what it waits for has been there {days} days "
                         f"({ACTED[rule][0] if rule in ACTED else WAITS.get(rule, ('', '?', ''))[1]})")


# (0.112) acted in the games of 0.110 and 0.111 (25 Dec: game1, game2): (what it waits for, its test, what it did there)
ACTED = {
    "arms_near": ("a weapon held by a soldier cut off outside for a day", "109_gear_away", "weapons given to 2 soldiers cut off outside"),
    "cave_in_dig_out": ("a dwarf walled in by a cave-in", "110_idle_rules", "a dwarf walled in, refused: no open ground of theirs to come up to"),
    "envoy": ("missions_other_goals on, and a site worth an errand", "106_missions", "the messenger sent to improve trade"),
    "farms_field": ("\"a field for other drinks waits: Agitated Raven is about\": birds nobody hunts block it", "1091_society", "24 tiles sown under the sky"),
    "fire_guard": ("a fire within fire_guard_near tiles of a dwarf", "110_idle_rules", "2,935 tiles restricted round a fire"),
    "mission_opts": ("the bridge's switches unlike the config's", "106_missions", "the sender's switches set"),
    "near_gates_refresh": ("strays while the near-gates burrow is on (12 short spells); acted in the earlier 5 Dec run", "1063_beast", "newcomers taken into the burrow"),
    "patient_water": ("a patient unconscious in bed and close to dying", "1092_patient_water", "a patient's thirst set back through DFHack"),
    "petition_build": ("a petition agreed to and not yet built", "planner", "a guildhall for the craftsmen begun"),
    "redig": ("a project whose marks were lost", "110_idle_rules", "a landmark's lost mark set again"),
}
# (0.111) taken out: each could never act with this bridge, or another rule does the same (docs/clear-out-plan.md, part B)
GONE = frozenset(("smelting", "webs", "kit", "artifact_display"))
WAITS = {
    "alloy": ("map", "no tin, zinc or bismuth bars ever; needs n>0 of a metal pair (stops at that test in every state read)", "r41_alloys"),
    "ambush_arm": ("off", "ambush_on False until the bench's beast_ambush passes", "109_ambush"),
    "ambush_build": ("off", "ambush_on False", "109_ambush"),
    "ambush_parts": ("off", "ambush_on False", "109_ambush"),
    "animal_trainer": ("character", "only at a high Husbandry band with wild animals to tame, or war animals wanted; War-hold has neither", "husbandry"),
    "archer_post": ("occasion", "besiegers or a great beast outside AND a free crossbow squad with bolts; no siege came (goblins \"too_far\")", "siege"),
    "artifact_takeout": ("occasion", "an artifact boxed in a bag or chest with a display job", "106_artifacts"),
    "bait_parts": ("off", "bait_on False until beast_bait passes", "109_beast_bait"),
    "bait_room": ("off", "bait_on False", "109_beast_bait"),
    "barrow_order": ("settled", "barrows needed never above those in stock", "r41_pile_links"),
    "beast_hunt": ("gated", "the cavern beast SEEN, alone and the plan ready; lure rule meanwhile stands down \"the squads can take it\" (86 notes A,B,F): neither acts", "k54_beasts"),
    "berserk_hold": ("settled", "mode message only: game side already has the value asked (its switch safety_hold_on is off)", "1071_deaths"),
    "berserk_kill": ("settled", "mode message only: game side already has the value asked", "1094_berserk_wake"),
    "bootstrap_chair": ("occasion", "only a manager without a chair and no order validated for days; bed/chair made in time", "small_open"),
    "burial": ("occasion", "unburied dead with tombs closed to citizens or forbidden bodies; burial_assign and burial_others do the rest", "r99_bodies_dump"),
    "butchery_labor": ("settled", "28-29 butchers hold the labour already", "provisions"),
    "cages": ("occasion", "full cage traps; the forts have 0 cage traps built", "planner"),
    "calm_burrow": ("occasion", "stressed dwarves over the threshold and a hospital/calm room free; stops there in every state read", "1072_minds"),
    "care_clean": ("settled", "28 cleaners hold the labour", "r35_people"),
    "care_diagnose": ("settled", "2 diagnosers present", "110_health_people"),
    "cavern_logging": ("gated", "wood short, but a beast unseen below stops it (\"no cavern tree is marked while it lives\"); also needs cavern trees in reach (0)", "item10"),
    "cavern_logging_stop": ("gated", "undoes cavern_logging marks; none were ever made", "item10"),
    "cavern_openings": ("map", "a cavern entrance with a door spot; openings are stairs and well shafts, where walls and doors cannot stand", "item7"),
    "cavern_scan": ("occasion", "a stale map of the openings with a great beast below, and no scan asked for already that cycle", "r35_mil"),
    "cavern_way_open": ("gated", "cavern way never reaches \"ready\": A at the bridge, B loops at the breach, C and F refused (no rock under the stair)", "item3_cavern_way"),
    "cavern_way_plug": ("gated", "a breached cavern way whose drawbridge failed; none breached", "g1_cavern_plug"),
    "cavern_way_plug_now": ("gated", "as cavern_way_plug", "g1_cavern_plug"),
    "cavern_way_shut": ("gated", "shuts an opened cavern way; none ever opened", "item3_cavern_way"),
    "caverns_switches": ("settled", "mode message only: game side already agrees", "106_caverns"),
    "chronic_care": ("occasion", "a dwarf with 3+ tantrums in the window; tantrums.chronic is 0", "r47_tantrums"),
    "chronic_convict": ("off", "chronic cases, and conviction is switched off (convict_on False)", "r9_f3"),
    "chronic_posts": ("occasion", "as chronic_care", "106_homes"),
    "cistern": ("map", "\"no still, fresh water within reach of a cistern under a fort level\" (36 notes, 4 forts)", "1092_water"),
    "cistern_parts": ("map", "follows cistern: no site", "1092_water"),
    "cistern_shut": ("map", "follows cistern: no site", "1092_water"),
    "citizenship": ("character", "Outsiders -80 shuts visitors out: no petitions for citizenship at all", "r10_p1"),
    "cleanup_dead": ("settled", "0 removable dead units counted", "r40_cleanup"),
    "cleanup_dead_dry": ("settled", "0 removable dead units counted", "110_idle_rules"),
    "cleanup_items": ("occasion", "items unreachable for a game year; \"unreachable_old_safe\" is 0", "r40_cleanup"),
    "cleanup_items_dry": ("occasion", "as cleanup_items", "r40_cleanup"),
    "cleanup_spatter": ("occasion", "spatter never over the threshold (291 blocks)", "r40_cleanup"),
    "cleanup_spatter_dry": ("occasion", "as cleanup_spatter", "r40_cleanup"),
    "cleanup_units": ("occasion", "5 old unreachable ravens counted, under its minimum or not removable", "r40_cleanup"),
    "cleanup_units_dry": ("occasion", "as cleanup_units", "110_idle_rules"),
    "coffins": ("shadowed", "coffin jobs waiting at an idle bench; burial_coffins orders them first", "planner"),
    "construct_blocks": ("character", "blocks for halls and keeps only; no surface building in this preset", "construct_fixes"),
    "convict": ("off", "convict_on False (guards' beatings killed patients)", "planner"),
    "court_meeting": ("character", "follows garden_court: none built", "r9_c1"),
    "crossing": ("map", "crossings.crossings is empty: no water cuts the site", "planner"),
    "deep_descent": ("off", "deep_descent switch False in settings and config", "r47_descent_reserves"),
    "destroyer_gate": ("occasion", "a building destroyer outside a weak gate; the war half finds its gatehouse already asked for", "g3_lid_gatehouse"),
    "disposal_dump": ("occasion", "30+ worn or enemy junk items free; miasma_clear marks the rot instead", "disposal_remains"),
    "disposal_empty": ("gated", "150 items lying dumped in the zone: 0 ever arrive, though up to 403 are marked", "item8_dump_near"),
    "disposal_melt": ("character", "keep_enemy_gear True (War-hold) leaves no gear counted as meltable, while soldiers lack greaves for want of bars (278 notes)", "disposal_remains"),
    "disposal_melt_order": ("gated", "follows disposal_melt: 0 marked", "k48_a2_orders"),
    "disposal_move_dump": ("occasion", "dump zone stands on no ramp edge", "item8_dump_near"),
    "disposal_orders": ("settled", "standing orders already as wanted from an earlier act", "disposal_remains"),
    "disposal_place_dump": ("shadowed", "a dump zone exists from miasma_dump", "r99_bodies_dump"),
    "doctor_post": ("occasion", "more waiting patients a doctor than allowed; 0-1 waiting", "r4_k1"),
    "donow_mode": ("settled", "mode message only", "109_donow"),
    "drop_ambush": ("off", "drop_on False until a staged beast passes", "106_drop"),
    "drop_arm": ("off", "drop_on False", "106_drop"),
    "drop_build": ("off", "drop_on False", "106_drop"),
    "drop_keep": ("off", "drop_on False", "106_drop"),
    "drop_parts": ("off", "drop_on False", "106_drop"),
    "dump": ("occasion", "only while the overseer calls the game slow; and \"destroy\" makes disposal place the dump", "disposal_fixes"),
    "excess_shops": ("occasion", "only over 2 soap makers or 2 screw presses", "planner"),
    "expel": ("character", "only in Growth \"shrink\" mode; goal here is expand", "planner"),
    "export": ("held", "held at the cycle's action limit when proposed on 24 Dec; mostly no caravan agreement asks for a makeable good", "world"),
    "farms_mode": ("settled", "mode message only", "106_farms"),
    "fat_ban": ("shadowed", "meal_drink shares its cooldown; needs soap low and fat in store with infected at once", "109_s2_hospital"),
    "flood": ("map", "2+ wet dwarves beside an open cistern; no cistern", "r35_mil"),
    "food_standing": ("settled", "game's kitchen/butcher standing orders already on", "provisions"),
    "free_miners": ("occasion", "only when miners are kept from digging with food short", "1091_loops"),
    "frost_water_zone": ("map", "zones never all frozen without a bank; winter_water and ice_zones cover it", "1062_logs"),
    "frost_well": ("shadowed", "wells freeze but winter_water and ice_shore_well come first", "hazards"),
    "fruit_pause": ("occasion", "many gather jobs with food over the pause level", "item6_stress"),
    "fruit_pickers": ("settled", "24 dwarves pick already", "item6_stress"),
    "fruit_resume": ("gated", "undoes fruit_pause: never paused", "item6_stress"),
    "fuel_trim": ("occasion", "fuel over 80 with coke orders waiting", "110_orders_hands"),
    "garden_court": ("character", "wants Agriculture, Grandeur and Surface high; War-hold has Grandeur -40", "r9_c1"),
    "gate": ("dead", "a lever the player named \"AI gate\": never in an unattended fort (the AI's own levers are the gate watcher's)", "r33_planner"),
    "gate_cut": ("map", "a too-wide or refused surface opening; both openings are 1 wide and gated", "army"),
    "gate_dogs": ("occasion", "free war-trained animals; war_animals is refused every time", "planner"),
    "gate_doors": ("shadowed", "openings are stairs: door_spots 0; hatch, lever and gatehouse close them", "planner"),
    "gate_guard": ("occasion", "invaders on the map outside a gate; no siege came", "r29_siege"),
    "gates_switch": ("settled", "mode message only", "106_gates"),
    "gear_far_mode": ("settled", "mode message only", "1091_gearout"),
    "gear_mode": ("settled", "mode message only", "106_gear"),
    "gems": ("held", "wants a Jeweler's level; lost its slot when proposed, mood_reserve built the Jeweler's in all four forts", "f4_read_guard"),
    "ghost_mason": ("occasion", "a ghost whose slab is blocked for want of the mason labour", "r35_people"),
    "ghost_masons": ("occasion", "a ghost and no mason's workshop", "fix26_orders"),
    "glass": ("map", "no sand layer on this site", "planner"),
    "grand_plan": ("off", "grandplan_on False", "109_grandplan"),
    "grandeur": ("character", "Grandeur 50+; -40 here", "item7"),
    "grove_guard": ("occasion", "trees marked inside the AI's grove", "item10"),
    "hall": ("character", "surface dining hall: needs Surface ambition", "construct_planner"),
    "hauling_back": ("occasion", "relieved haulers gone stale; relieved_stale is 0", "1094_haulers"),
    "herd": ("occasion", "a herd over the limit with nest boxes on", "census"),
    "herd_breeders": ("character", "only at a high Husbandry band", "item39_refusals"),
    "herd_cull": ("character", "only at a low Husbandry band with autobutcher off", "husbandry"),
    "homes_ghost_slab": ("occasion", "ghosts while the slab order is held as stuck", "106_homes"),
    "infected_rest": ("occasion", "idle infected dwarves with a free bed; bed_rest takes them first", "planner"),
    "insane": ("occasion", "a door of the AI's own or deadly ground beside an insane dwarf; \"no door of the AI's own stands between\"", "r41_insane"),
    "instrument_orders": ("shadowed", "over 3 unbegun instrument orders; stuck_order cancels them first", "r4_k1"),
    "invite_beast": ("off", "the owner's test switch, off", "r142_beast_invite"),
    "invite_siege": ("off", "the owner's test switch, off", "r29_siege"),
    "jail_more": ("occasion", "jails nearly empty (0 of 7 restraints used)", "planner"),
    "jail_size": ("occasion", "as jail_more", "planner"),
    "jail_urgent": ("occasion", "a tantrum wave with no jail while all slots are full", "planner"),
    "keep": ("character", "Surface 50+", "construct_planner"),
    "killer": ("occasion", "a vampire or a murderer to hunt or jail; killers list empty, weres go to walled cells", "fix148_society"),
    "killzone": ("map", "entrance 1: \"the 1-wide stretch 2 tiles in is only 2 long (3 wanted)\"; entrance 2 has the gatehouse's corridor", "106_caverns"),
    "killzone_parts": ("map", "follows killzone", "111_rules_idle"),
    "kitchen": ("shadowed", "kitchen ban flag flips only when drink is short; meal_drink does the cooking ban (143 done)", "k48_cycle_guards"),
    "landmark_level": ("gated", "a design level started again after a loss; landmark starts its own", "111_rules_idle"),
    "landmark_step": ("character", "only landmarks on the surface or being opened; both landmarks were dug in rock and are done", "111_rules_idle"),
    "law_swap": ("occasion", "a law officer who killed citizens", "i115_law_beatings"),
    "leather_gear": ("shadowed", "every soldier place wanted in metal; leather kept for moods", "item10"),
    "location_value": ("character", "an agreed temple or guildhall petition; all 122 petitions declined", "planner"),
    "lure_archer": ("gated", "follows lure_build", "lure"),
    "lure_build": ("map", "\"no cavern door of the AI's has room behind it for a lure pocket\" (117 notes A,B,F); else stands down for beast_hunt", "k54_beasts"),
    "lure_open": ("gated", "follows lure_build", "lure"),
    "lure_shut": ("gated", "follows lure_build", "lure"),
    "magma_guard": ("occasion", "no loose magma: nothing magma was ever dug", "hazards"),
    "magma_reclaim": ("occasion", "as magma_guard", "hazards"),
    "magma_shut": ("gated", "follows waterworks_magma: refused by the map", "hazards"),
    "marks_mode": ("settled", "mode message only", "1091_moods"),
    "meeting": ("occasion", "a diplomat's meeting screen never stood open when read; the 160 journalled meetings close by themselves", "1091_moods"),
    "miasma_refuse": ("settled", "the refuse pile already lies outside", "syndromes"),
    "minds_silk": ("shadowed", "a silk web supply with cloth short; homes_sew and minds_cloth use plant cloth", "1072_minds"),
    "mission_pets": ("occasion", "squads kept home only by their pets", "r47_raids"),
    "mission_way": ("shadowed", "a mission waiting behind shut gates; open_gates and way_out handle it", "r47_mission_send"),
    "mood_guard": ("settled", "mode message only", "109_moodguard"),
    "mood_opts": ("settled", "mode message only", "106_moods"),
    "necro_corpses": ("occasion", "a necromancer siege; none", "captives"),
    "pair_chairs": ("settled", "0 lone chairs left in the taverns with chairs (4 and 20); A's oldest tavern has no chair at all", "item39_refusals"),
    "paper_pile": ("settled", "a sheet pile exists (feeder made it)", "item5_sheets"),
    "petition_retarget": ("character", "as petition_build", "planner"),
    "pit_prisoners": ("character", "prisoners \"keep\" in the Rules; caged list empty", "captives"),
    "prisoner_pit": ("character", "as pit_prisoners", "captives"),
    "prisoners": ("occasion", "caged prisoners and no cage room; 0 caged at the reads", "110_idle_rules"),
    "prune": ("occasion", "a slow game with 30,000+ items; 11,500-14,400 here", "census"),
    "prune_keep_parts": ("gated", "follows prune", "r33_fix_gates"),
    "quick_temple": ("shadowed", "a real temple was dug first (homes_temple); quick_tavern acted", "planner"),
    "reanimation": ("occasion", "no reanimating ground here", "110_idle_rules"),
    "recovery_migrants": ("shadowed", "recovery ends or waves come first; migrant_call and migrant_drought made the 12 calls", "106_trade"),
    "renewal_switch": ("settled", "mode message only", "109_s15_renewal"),
    "rescue_labor": ("settled", "everybody rescues (\"EverybodyDoesThis\")", "threats"),
    "reserve_storage": ("character", "a high Stockpile slider", "item5_hermit"),
    "residency": ("character", "Outsiders -80: no residents ask", "r2_h9"),
    "ruler_hurry": ("off", "came in 0.109.5: newer than every run read (0.109.0 and 0.109.4)", "1095_ruler_hurry"),
    "second_way_shut": ("map", "the second way's gate can't be walled: \"a stair up, which walls and doors can't stand on\" (second_way_gate refused 6 of 8)", "110_idle_rules"),
    "secrets": ("occasion", "no necromancer's book in the fort", "r95_secrets"),
    "shelter_flee": ("occasion", "a danger close to the shelter itself", "h5_shelter_plan"),
    "siege_ammo": ("gated", "a built engine", "siege"),
    "siege_cages": ("settled", "enough cages in store", "1072_siege"),
    "siege_engine": ("gated", "no ballista spot: needs a carved fortification with a free 5x5 of floor behind it; carving looped, 53 notes in 4 forts", "siege"),
    "siege_lane": ("map", "\"no room for a lane in front of the bridge: ramp\"", "1072_siege"),
    "siege_operator": ("gated", "a built engine (28 operators stand ready)", "siege"),
    "siege_parts": ("gated", "a planned engine", "siege"),
    "siege_traps": ("gated", "a lane", "1072_siege"),
    "slabs_free": ("occasion", "ghosts with a slab claimed elsewhere", "planner"),
    "slabs_orders": ("settled", "no stale or endless memorial orders", "item7_memorials"),
    "slaughter": ("shadowed", "\"no spare tame animal\"; mood_reserve and mood do the killing (24 and 13)", "106_missions"),
    "soap_rush": ("occasion", "infected wounded, no soap and all parts ready at once", "109_s2_hospital"),
    "soil_floor": ("character", "Grandeur or Craftsmanship high", "construct_planner"),
    "strategist": ("off", "the AI strategist is switched off (ai_frequency 0)", "r4_k4"),
    "surface_farm": ("shadowed", "drink short, no surface plot and 50 surface seeds; farms and farm_crops act first", "planner"),
    "sync_offices": ("settled", "0 offices out of step", "planner"),
    "syndrome_quarantine": ("occasion", "no contagious carrier (carriers 0)", "syndromes"),
    "tame_wild": ("character", "only at a high Husbandry band", "husbandry"),
    "tanning": ("settled", "auto-tan is on and hides are 0", "provisions"),
    "tavern_chest": ("settled", "every tavern has a chest", "planner"),
    "thief_watch": ("occasion", "a thief seen in a crowd of visitors", "k48_thieves_crowd"),
    "traction_rest": ("occasion", "nobody waits for traction", "small_open"),
    "training_squad": ("character", "Welfare over a floor; -40 here", "r47_training"),
    "tree_autochop": ("occasion", "DFHack's autochop found on in savage land (its switch tree_irritation_on is on); the AI leaves it off", "1091_tree_irritation"),
    "uniform_adopt": ("settled", "every AI squad carries the AI's uniform", "planner"),
    "unsuspend": ("occasion", "an AI order whose job a workshop suspended", "planner"),
    "vault_open": ("settled", "the game-side watch lets the weres out itself", "106_weres"),
    "waterworks_check": ("gated", "a finished waterwork: C's farm level was retired, none finished", "r29_w3_water"),
    "waterworks_mist": ("off", "mist_on False until a game has shown it", "109_mist"),
    "waterworks_power": ("gated", "a finished pump stack", "x_e3"),
    "waterworks_power_run": ("gated", "a running power work", "x_fix"),
    "waterworks_pump": ("map", "wells exist, so no pump is wanted", "x_e3"),
    "waterworks_pump_labor": ("gated", "a pump stack", "111_rules_idle"),
    "waterworks_shut": ("gated", "an open waterwork that floods", "waterworks"),
    "way_out": ("occasion", "only a fort sealed in for days with no danger", "r47_way_out"),
    "way_out_dig": ("occasion", "as way_out", "r47_way_out"),
    "well_rescue": ("occasion", "nobody fell into a well shaft", "r47_wellsafe"),
    "weres_watch": ("settled", "mode message only", "106_weres"),
    "wood_axe_back": ("settled", "9 free axes in store", "1074_review_army"),
}
UNTESTED: set = set()       # (0.111) each has a test that makes it act
