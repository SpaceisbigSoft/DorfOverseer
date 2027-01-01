"""(0.110 3.10) The rules that never acted in the night runs of 24 Dec 2026 (207 of 526), and what each waits for.
Those seen to act since moved from WAITS to ACTED; those taken out: GONE.
(0.118) Made anew from the games up to 26 Dec, with the rules made since: 245 of 649. A new rule comes on WAITS with its
test until a game shows it (tests/test_118_ledger_idle.py); tools/idle_rules.py reads the journals and writes the table
docs/idle-rules-0118.md.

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
    # (0.118) ...and in the seventh and eighth game (26 Dec, 0.115 and 0.116)
    "calm_burrow": ("stressed dwarves over the threshold and a hospital/calm room free; stops there in every state read", "1072_minds", "asked in a tantrum, refused: no free bedroom with drink in reach"),
    "care_diagnose": ("2 diagnosers present", "110_health_people", "the best civilian given the diagnosing (Merchant city)"),
    "construct_blocks": ("blocks for halls and keeps only; no surface building in this preset", "construct_fixes", "40 blocks for the soil floors of a Garden fort"),
    "destroyer_gate": ("a building destroyer outside a weak gate; the war half finds its gatehouse already asked for", "g3_lid_gatehouse", "a drawbridge at the end of a walled corridor, second year of three found forts"),
    "disposal_move_dump": ("dump zone stands on no ramp edge", "item8_dump_near", "the garbage dump moved to a tile whose ramps do not stop the haulers (Deep mine)"),
    "fruit_pause": ("many gather jobs with food over the pause level", "item6_stress", "the fruit zones paused at 21 food a dwarf, 13 times"),
    "fruit_resume": ("undoes fruit_pause: never paused", "item6_stress", "...and set going again at 14, 10 times"),
    "gate_dogs": ("free war-trained animals; war_animals is refused every time", "planner", "plain dogs penned inside the main gate"),
    "gate_guard": ("invaders on the map outside a gate; no siege came", "r29_siege", "two squads at the gate the goblins came to"),
    "hauling_back": ("relieved haulers gone stale; relieved_stale is 0", "1094_haulers", "hauling given back to one without a key post"),
    "herd_breeders": ("only at a high Husbandry band", "item39_refusals", "a yak and three cows kept from the butcher (Garden fort)"),
    "killer": ("a vampire or a murderer to hunt or jail; killers list empty, weres go to walled cells", "fix148_society", "the vampire locked in a cell"),
    "landmark_step": ("only landmarks on the surface or being opened; both landmarks were dug in rock and are done", "111_rules_idle", "the next step of a hall of the chronicle, 6 times"),
    "mission_way": ("a mission waiting behind shut gates; open_gates and way_out handle it", "r47_mission_send", "asked once, refused: that gate was not shut by the AI"),
    "residency": ("Outsiders -80: no residents ask", "r2_h9", "petitions to stay put to the player's screen (Monastery, Merchant city)"),
    "shelter_flee": ("a danger close to the shelter itself", "h5_shelter_plan", "the civilians to another level, a forgotten beast inside"),
    "siege_cages": ("enough cages in store", "1072_siege", "cages made for the cage traps that stood empty, 17 times"),
    "siege_lane": ("\"no room for a lane in front of the bridge: ramp\"", "1072_siege", "ten walls along the way to the gatehouse"),
    "siege_traps": ("a lane", "1072_siege", "a trap on each tile of that lane, 27 times"),
    "slaughter": ("\"no spare tame animal\"; mood_reserve and mood do the killing (24 and 13)", "106_missions", "asked 4 times for soap, refused: no spare animal (three or more of a kind)"),
    "tavern_chest": ("every tavern has a chest", "planner", "a chest for the goblets (Deep mine)"),
    "way_out": ("only a fort sealed in for days with no danger", "r47_way_out", "the AI's own hatch opened, the fort sealed in"),
    "wood_axe_back": ("9 free axes in store", "1074_review_army", "the one axe back from the squads to the woodcutters (Deep mine)"),
}
# (0.111) taken out: each could never act with this bridge, or another rule does the same (docs/clear-out-plan.md, part B)
GONE = frozenset(("smelting", "webs", "kit", "artifact_display"))
WAITS = {
    "bolt_store": ("occasion", "0.119, 29 Dec: no game has played it yet; asks once the bridge tells military.gear.bolt_store", "119_bolts"),
    "ready_bolts": ("occasion", "a working deck, a clear loader and a covered stockpile flank", "ready_bolts"),
    "alloy": ("map", "no tin, zinc or bismuth bars ever; needs n>0 of a metal pair (stops at that test in every state read)", "r41_alloys"),
    "ambush_arm": ("off", "ambush_on False until the bench's beast_ambush passes", "109_ambush"),
    "ambush_build": ("off", "ambush_on False", "109_ambush"),
    "ambush_parts": ("off", "ambush_on False", "109_ambush"),
    "animal_trainer": ("character", "only at a high Husbandry band with wild animals to tame, or war animals wanted; War-hold has neither", "husbandry"),
    "archer_post": ("occasion", "besiegers or a great beast outside AND a free crossbow squad with bolts; no siege came (goblins \"too_far\")", "siege"),
    "artifact_takeout": ("occasion", "an artifact boxed in a bag or chest with a display job", "106_artifacts"),
    "bait_parts": ("occasion", "a fort of 25 past its first year, calm, every way in with a gate that works, and a piece of the bait room short; on since 28 Dec", "109_beast_bait"),
    "bait_room": ("occasion", "a fort of 25 past its first year, calm, every way in with a gate that works; on since 28 Dec", "109_beast_bait"),
    "barrow_order": ("settled", "barrows needed never above those in stock", "r41_pile_links"),
    "beast_lure": ("off", "beastgate_lure_on False until a game has shown it", "119_ebeast_gate"),
    "beast_hunt": ("gated", "the cavern beast SEEN, alone and the plan ready; lure rule meanwhile stands down \"the squads can take it\" (86 notes A,B,F): neither acts", "k54_beasts"),
    "berserk_hold": ("settled", "mode message only: game side already has the value asked (its switch safety_hold_on is off)", "1071_deaths"),
    "berserk_kill": ("settled", "mode message only: game side already has the value asked", "1094_berserk_wake"),
    "bootstrap_chair": ("occasion", "only a manager without a chair and no order validated for days; bed/chair made in time", "small_open"),
    "burial": ("occasion", "unburied dead with tombs closed to citizens or forbidden bodies; burial_assign and burial_others do the rest", "r99_bodies_dump"),
    "butchery_labor": ("settled", "28-29 butchers hold the labour already", "provisions"),
    "cages": ("occasion", "full cage traps; the forts have 0 cage traps built", "planner"),
    "care_clean": ("settled", "28 cleaners hold the labour", "r35_people"),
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
    "citizenship": ("occasion", "a resident who asks to become a citizen: Monastery and Merchant city had no such petition answered in their first year", "r10_p1"),
    "cleanup_dead": ("settled", "0 removable dead units counted", "r40_cleanup"),
    "cleanup_dead_dry": ("settled", "0 removable dead units counted", "110_idle_rules"),
    "cleanup_items": ("occasion", "items unreachable for a game year; \"unreachable_old_safe\" is 0", "r40_cleanup"),
    "cleanup_items_dry": ("occasion", "as cleanup_items", "r40_cleanup"),
    "cleanup_spatter": ("occasion", "spatter never over the threshold (291 blocks)", "r40_cleanup"),
    "cleanup_spatter_dry": ("occasion", "as cleanup_spatter", "r40_cleanup"),
    "cleanup_units": ("occasion", "5 old unreachable ravens counted, under its minimum or not removable", "r40_cleanup"),
    "cleanup_units_dry": ("occasion", "as cleanup_units", "110_idle_rules"),
    "coffins": ("shadowed", "coffin jobs waiting at an idle bench; burial_coffins orders them first", "planner"),
    "convict": ("off", "convict_on False (guards' beatings killed patients)", "planner"),
    "court_meeting": ("character", "follows garden_court: none built", "r9_c1"),
    "crossing": ("map", "crossings.crossings is empty: no water cuts the site", "planner"),
    "deep_descent": ("off", "deep_descent switch False in settings and config", "r47_descent_reserves"),
    "disposal_dump": ("occasion", "30+ worn or enemy junk items free; miasma_clear marks the rot instead", "disposal_remains"),
    "disposal_empty": ("gated", "150 items lying dumped in the zone: 0 ever arrive, though up to 403 are marked", "item8_dump_near"),
    "disposal_field": ("occasion", "200 clothes of other races' make loose where armies fell, with the Rules at \"destroy\"; made after fort B's games of 27 Dec", "118q_oldage_field"),
    "disposal_melt": ("character", "keep_enemy_gear True (War-hold) leaves no gear counted as meltable, while soldiers lack greaves for want of bars (278 notes)", "disposal_remains"),
    "disposal_melt_order": ("gated", "follows disposal_melt: 0 marked", "k48_a2_orders"),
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
    "fruit_pickers": ("settled", "24 dwarves pick already", "item6_stress"),
    "fuel_trim": ("occasion", "fuel over 80 with coke orders waiting", "110_orders_hands"),
    "garden_court": ("gated", "Agriculture, Grandeur and Surface (Garden fort) and 20 dwarves: it had 16", "r9_c1"),
    "gate": ("dead", "a lever the player named \"AI gate\": never in an unattended fort (the AI's own levers are the gate watcher's)", "r33_planner"),
    "gate_cut": ("map", "a too-wide or refused surface opening; both openings are 1 wide and gated", "army"),
    "gate_doors": ("shadowed", "openings are stairs: door_spots 0; hatch, lever and gatehouse close them", "planner"),
    "gates_switch": ("settled", "mode message only", "106_gates"),
    "gear_far_mode": ("settled", "mode message only", "1091_gearout"),
    "gear_mode": ("settled", "mode message only", "106_gear"),
    "gems": ("held", "wants a Jeweler's level; lost its slot when proposed, mood_reserve built the Jeweler's in all four forts", "f4_read_guard"),
    "ghost_mason": ("occasion", "a ghost whose slab is blocked for want of the mason labour", "r35_people"),
    "ghost_masons": ("occasion", "a ghost and no mason's workshop", "fix26_orders"),
    "glass": ("map", "no sand layer on this site", "planner"),
    "grand_plan": ("off", "grandplan_on False", "109_grandplan"),
    "grandeur": ("gated", "Grandeur 50 or more (Monastery) and a fort no longer young (young until 20 dwarves or 40 food a head: the six found forts ended their first year at 15 to 20)", "item7"),
    "grove_guard": ("occasion", "trees marked inside the AI's grove", "item10"),
    "hall": ("gated", "the field hall of a Garden fort wants 30 citizens, the market hall of a Merchant city too; both had 15 or 16 at the end of the first year", "construct_planner"),
    "herd": ("occasion", "a herd over the limit with nest boxes on", "census"),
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
    "keep": ("gated", "Surface 50 or more (Garden fort) and a fort no longer young (young until 20 dwarves or 40 food a head: the six found forts ended their first year at 15 to 20)", "construct_planner"),
    "killzone": ("map", "entrance 1: \"the 1-wide stretch 2 tiles in is only 2 long (3 wanted)\"; entrance 2 has the gatehouse's corridor", "106_caverns"),
    "killzone_parts": ("map", "follows killzone", "111_rules_idle"),
    "kitchen": ("shadowed", "kitchen ban flag flips only when drink is short; meal_drink does the cooking ban (143 done)", "k48_cycle_guards"),
    "landmark_level": ("gated", "a design level started again after a loss; landmark starts its own", "111_rules_idle"),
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
    "mood_guard": ("settled", "mode message only", "109_moodguard"),
    "mood_opts": ("settled", "mode message only", "106_moods"),
    "stages_mode": ("settled", "mode message only", "120_stages_feature"),
    "water_safe_mode": ("settled", "mode message only", "120_water_safe_brain"),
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
    "reserve_storage": ("gated", "a high Stockpile slider (Hermit hold +60, Merchant city +40) and a fort no longer young (young until 20 dwarves or 40 food a head: the six found forts ended their first year at 15 to 20)", "item5_hermit"),
    "ruler_hurry": ("off", "came in 0.109.5: newer than every run read (0.109.0 and 0.109.4)", "1095_ruler_hurry"),
    "second_way_shut": ("map", "the second way's gate can't be walled: \"a stair up, which walls and doors can't stand on\" (second_way_gate refused 6 of 8)", "110_idle_rules"),
    "secrets": ("occasion", "no necromancer's book in the fort", "r95_secrets"),
    "siege_ammo": ("gated", "a built engine", "siege"),
    "siege_engine": ("gated", "no ballista spot: needs a carved fortification with a free 5x5 of floor behind it; carving looped, 53 notes in 4 forts", "siege"),
    "siege_operator": ("gated", "a built engine (28 operators stand ready)", "siege"),
    "siege_parts": ("gated", "a planned engine", "siege"),
    "slabs_free": ("occasion", "ghosts with a slab claimed elsewhere", "planner"),
    "slabs_orders": ("settled", "no stale or endless memorial orders", "item7_memorials"),
    "soap_rush": ("occasion", "infected wounded, no soap and all parts ready at once", "109_s2_hospital"),
    "soil_floor": ("gated", "Grandeur or Craftsmanship high (Monastery, Merchant city), a finished hall on soil and the blocks for it (60 wanted, 8 free)", "construct_planner"),
    "strategist": ("off", "the AI strategist is switched off (ai_frequency 0)", "r4_k4"),
    "surface_farm": ("shadowed", "drink short, no surface plot and 50 surface seeds; farms and farm_crops act first", "planner"),
    "sync_offices": ("settled", "0 offices out of step", "planner"),
    "syndrome_quarantine": ("occasion", "no contagious carrier (carriers 0)", "syndromes"),
    "tame_wild": ("gated", "a high Husbandry band (Garden fort +80) or, in a middling one, a beast on show; a caged wild animal and a fort no longer young", "husbandry"),
    "tanning": ("settled", "auto-tan is on and hides are 0", "provisions"),
    "thief_watch": ("occasion", "a thief seen in a crowd of visitors", "k48_thieves_crowd"),
    "traction_rest": ("occasion", "nobody waits for traction", "small_open"),
    "training_squad": ("settled", "a Welfare over the floor (Monastery) and somebody stressed who longs to train: one stressed at most in its first year", "r47_training"),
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
    "way_out_dig": ("occasion", "as way_out", "r47_way_out"),
    "well_rescue": ("occasion", "nobody fell into a well shaft", "r47_wellsafe"),
    "weres_watch": ("settled", "mode message only", "106_weres"),
    # (0.118) rules made since 24 Dec, and those whose name is no text in their Proposal: none acted in any game up to 26 Dec
    "army_mode": ("settled", "mode message only: the bridge keeps the trades' best out of the draft already", "110_army_size"),
    "bees_order": ("off", "bees_on False: no game has shown a hive placed", "111_crafts_bees_potash"),
    "bees_place": ("off", "bees_on False", "111_crafts_bees_potash"),
    "sheltered_hives_recall": ("occasion", "the bees trial has a Garden or Husbandry hive and outdoor work is recalled", "f13_sheltered_hives"),
    "bees_tend": ("off", "bees_on False", "111_crafts_bees_potash"),
    "bench_free": ("off", "orders_turns_work_on on trial (docs/unseen.md)", "111_hands_work"),
    "bench_turn": ("off", "orders_turns_work_on on trial", "111_hands_work"),
    "cartline": ("off", "cartline_on False: no game has shown a cart led up a carved ramp", "111_crafts_cartline"),
    "cartline_cart": ("off", "cartline_on False", "111_crafts_cartline"),
    "cartline_stop": ("off", "a cart on the line while cartline_on is off: none was ever laid", "118_ledger_idle"),
    "caverns_choke_build": ("off", "caverns_choke_on on trial (scene beast_choke)", "110_caverns_choke"),
    "caverns_choke_open": ("off", "caverns_choke_on on trial", "110_caverns_choke"),
    "caverns_choke_post": ("off", "caverns_choke_on on trial", "110_caverns_choke"),
    "caverns_choke_shut": ("off", "caverns_choke_on on trial", "110_caverns_choke"),
    "caverns_wood": ("gated", "a cavern way open for silk: none was ever opened", "110_caverns_wood"),
    "caverns_wood_stop": ("gated", "undoes caverns_wood marks", "110_caverns_wood"),
    "clothes_home": ("occasion", "somebody in no squad bare beside free clothes: switched off until 0.118, unplayed since", "111_soldiers_life"),
    "court_place": ("gated", "a titled noble's room under its worth and a free statue worth 200: the best free one was 52", "110_world_court"),
    "court_statue": ("gated", "a titled noble's room under its worth: no baron yet", "110_world_court"),
    "court_suite": ("gated", "a monarch or duke in the fort, or a titled noble with a room that has no floor to be worthy", "111_court_suite"),
    "court_suite_dig": ("gated", "as court_suite", "111_court_suite"),
    "crafts_porcelain": ("map", "kaolinite and a kiln", "110_stores_plan"),
    "crafts_toys": ("settled", "14 toys in store", "111_crafts_bees_potash"),
    "defence_breach": ("occasion", "a hole in the wall with enemies near it (the scene `breach` alone)", "110_defence_brain"),
    "defence_cages": ("settled", "as many traps stand inside the gate as wanted (3 a gate); 0 or 1 free mechanisms", "110_defence_brain"),
    "defence_refill": ("gated", "a refuge that stands (defence_refuge_on on trial); only the bench played one", "112_fill_refuge"),
    "defence_trapmove": ("occasion", "a siege that sprang traps and got away: sprung 0 in every report", "114_siegeway_moves"),
    "gear_ore": ("shadowed", "`ore` mines the vein first while there is no crisis", "112_dress_metal"),
    "lone_builder": ("off", "lone_builder_on on trial", "113_shorewell_builder"),
    "melt_now": ("occasion", "soldiers short of weapon-grade metal and pieces marked for melting: 0 marked", "110_orders_armoury"),
    "melt_spare": ("settled", "no spare weapon or armour while the bars are short", "110_orders_armoury"),
    "mood_hospital": ("occasion", "a strange mood that waits for cloth or thread only the hospital has", "item2_hospital_release"),
    "moon_cell": ("shadowed", "the walled vaults are the one were system (weres_one_system_on); this one only when they fail for 14 days", "item14_were_moon"),
    "obsidian": ("map", "12 boulders of obsidian: none on these maps", "planner"),
    "pieces_drop": ("occasion", "a piece of furniture out of every reach for 168 days", "111_mend_rest"),
    "ruler": ("off", "no ruler: a live one waits for the owner's word (4.6), the scripted one plays on the bench", "109_s15_renewal"),
    "ruler_step": ("off", "as ruler", "1095_ruler_hurry"),
    "saga_gems": ("character", "Craftsmanship high, cut gems in store, a jeweller: Monastery and Merchant city had no jeweller's shop and one cut gem at most in their first year", "112_craft_sliders"),
    "saga_vein": ("character", "Mining 100 or more (Deep mine) and three miners free of digging: it had 182 to 335 tiles to dig", "112_craft_sliders"),
    "saga_wares": ("gated", "a high Trade slider (Merchant city) and stone, wood or bone to spare in its first year", "111_sliders_deeds"),
    "seal_leak": ("occasion", "a beast that can walk to the dwarves though every way is locked: leak empty", "110_beasts_seal"),
    "seal_walls_down": ("occasion", "walls of a seal that is lifted: no seal of A, B or F was lifted", "110_beasts_seal"),
    "showhalls_statue": ("shadowed", "smoothing and engraving first; `grandeur` and the statues of the halls take the free ones", "110_halls_show"),
    "showpieces_calm": ("settled", "only when showpieces_on is switched off with a renewal under way", "110_halls_showpieces"),
    "squad_share": ("off", "gear_life_share_on on trial (docs/unseen.md)", "111_soldiers_life"),
    "stock_look": ("occasion", "a heap of ore or gems counted and turned down", "110_orders_stock_word"),
    "stone_way": ("map", "8 boulders or more where nobody can walk: the one pocket found held 5", "111_stone_reach"),
    "stores_bins": ("occasion", "a full pile of single goods and 3 empty bins: never both (empty 0 in 50 reports)", "110_stores_plan"),
    "stores_cheese": ("shadowed", "`dairy` makes the cheese order (207 in the night forts); this one raises its number", "110_stores_plan"),
    "stores_cull": ("settled", "every grazer has its grass", "110_stores_plan"),
    "stores_idle": ("occasion", "new in 0.118y, unplayed: 100 goods in the shops or full goods piles, as fort B has", "118y_idlecraft_brake"),
    "taverns_asks": ("occasion", "a petition for an artifact or a service", "112_open_fort"),
    "taverns_drink": ("off", "the Rules line Taverns: private; follows taverns_public", "110_taverns_public"),
    "taverns_goblets": ("off", "as taverns_drink", "110_taverns_public"),
    "taverns_public": ("off", "the Rules line Taverns: private (as founded)", "110_taverns_public"),
    "taverns_rooms": ("off", "follows taverns_public: no guest room", "112_open_fort"),
    "thresh_bushes": ("occasion", "new in 0.117, unplayed: B has the bushes", "117_stores_table"),
    "tree_far": ("settled", "no tree marked far from the ways in (far_lift 0)", "113_game4_asks"),
    "held_thirst": ("occasion", "nobody held past 35,000 by a meeting or a job", "119_n5_thirst"),
    "water_reserve": ("occasion", "new in 0.119: a cavern lake beside the fort, its place free", "110_water_reserve"),
    "water_reserve_parts": ("occasion", "as water_reserve", "111_reserve_seal"),
    "water_tanks": ("off", "fills the bucket tanks again when the reserve is switched off: none was ever dug", "110_water_reserve"),
    "wells_two_layers": ("off", "asleep by a fault till 0.118: it waited for the word \"no reserve can be dug\" of a reserve that is switched off. water_layers_alone_on (on trial) lets it act alone", "118_ledger_idle"),
    "were_cells": ("shadowed", "as moon_cell", "item14_were_moon"),
    "works_end": ("occasion", "a landmark level with nothing dug, cut off for 84 days, its landmark dug nowhere else (A 84 and B 87 on 24 Dec; the 0.110 slots free such a one sooner)", "118_ledger_idle"),
    "cut_off_caravan": ("occasion", "a merchant cut off from the depot and from the map's edge: seen once (game 8, Garden fort), before the rule was there", "118c_years_depot"),
    "barren_butcher": ("occasion", "a land where nothing grows and too little food for the winter: no such embark was ever played", "118_ground_barren"),
    "barren_herd": ("occasion", "a land without grass and grazers that starve: no such embark was ever played", "118_ground_barren"),
    "zoo_catch": ("settled", "the cage traps inside the gate stand", "112_craft_zoo"),
    "zoo_show": ("occasion", "a caged wild beast in the store: 0 in 50 reports", "110_stores_plan"),
    # (0.118) the last lanes' rules, never played
    "cartline_moved": ("off", "cartline_on False: no stone ever came up by a cart", "118_crafts_shown"),
    "court_ore": ("gated", "a titled noble's room under its worth, no bar of a precious metal and its ore in store", "118_halls_court"),
    "gather_twice": ("occasion", "plant-gathering jobs twice on one shrub; made after 1,210 of them on some 110 shrubs in game 7", "118_hands_work"),
    "minds_pick": ("occasion", "a very unhappy dwarf and a digging crew of two or more; made from the week rows of games 7 and 8", "118_minds_sums"),
    "moods_glass_mine": ("occasion", "a glassmaker's mood ahead with no raw glass and no sand, a free pick and 20 tiles to dig", "118_moods_kinds"),
    "potash_fed": ("gated", "a field that got its potash: the rule tells of it, potash_feed did the work under its own name", "118_crafts_shown"),
    "saga_barrows": ("character", "Engineering -50 or less in a grown, calm fort with fewer than a wheelbarrow for ten dwarves", "118_sliders_ends"),
    "saga_cell_parts": ("character", "Justice -50 or less and a cell without its bed or chair, none lying ready", "118_sliders_ends"),
    "stair_wall": ("occasion", "seven calm days, an old stair under a hatch alone and two other gates with working drawbridges; the owner's yes of 28 Dec; played that evening on fort B, three of three", "119_stairwall"),
    "stair_open": ("occasion", "an old stair closed for good and, for seven calm days, fewer than two bridged gates left; never played", "119_stairwall"),
    "free_squad": ("occasion", "a calm fort with a whole squad of three to ten off duty and another of three or more on it; made from the War-hold of 28 Dec, never played", "119_nresting_week"),
    "ownworks": ("occasion", "a fort at its cap with a free slot, stone in store and few pieces waiting; made from the Monastery of 28 Dec, never played", "119_nyearfour_ownworks"),
    "warway_work": ("occasion", "a calm fort of 30 whose last siege left three dead at one gate, a breach by an open way or a flier inside, and that gate has a place for it; made from drawn sieges, never played", "119_war_works"),
    "warway_cages": ("occasion", "a thief got into the fort or enemies came by an open way, and three cages and five mechanisms lie in store; never played", "119_war_works"),
    "warway_level": ("occasion", "a siege, a victory or five quiet years, a free slot, stone in store and few pieces waiting; never played", "119_war_works"),
    "quarry_way": ("occasion", "a fort short of stone whose quarry was refused twice, or a main stair shut below by a room; made from the Garden fort of 28 Dec, never played", "119_fquarry_way"),
    "cottage_court": ("character", "a low-Spacing Hermit hold with up to six households needing rooms", "f12_cottage_court"),
    "work_places": ("occasion", "a workshop and a stockpile standing, once in 28 days; never played", "120_work_places"),
    "dormuse_begin": ("occasion", "surplus beds held long enough and an old dormitory to reuse; never played", "120_dormuse"),
    "dormuse_mode": ("settled", "mode message only", "120_dormuse"),
    "library_grow": ("occasion", "the library has run out of room for scholars or books; never played", "120_library_one"),
    "seats_mend": ("occasion", "a table can take a chair and the fort is quiet; never played", "120_seats_game"),
    "seats_mode": ("settled", "mode message only", "120_seats_game"),
    "halls_forms_widen": ("occasion", "a Merchant city's street 5 wide in the plan or a garden court, from about 50 dwarves on; never played", "120_halls_forms_brain"),
    "stairs_sides": ("occasion", "a new fort whose stair was planned three wide, its still, kitchen and five beds standing; never played", "120_stairs_brain"),
    "hall_link": ("occasion", "a quiet fort of 20 with halls that nearly meet, a long way round or rooms that hang on one crossing; never played", "120_links_brain"),
    "inner_bridge": ("occasion", "a War-hold or Hermit hold of 50, or high Fortification, with a hall whose neck closes something; never played", "120_inner_brain"),
    "inner_core": ("occasion", "20 dwarves and a quiet hour: the look behind the last bridge, its store, a lever nobody inside reaches; never played", "120_core_brain"),
    "inner_core_switch": ("occasion", "the switches of the look behind the last bridge differ from the settings; never played", "120_core_brain"),
    "inner_bridge_switch": ("occasion", "a danger inside, beyond a ready inner bridge; never played", "120_inner_brain"),
    "wagon_way": ("occasion", "every fort from its first days on; made from drawn lands, never played", "120_receiving_brain"),
    "fire_deck": ("character", "a fortified fort with 40 citizens and a roofed deck site over a working gate", "f1_fire_deck"),
    "walled_yards": ("character", "a farming or herding fort with a completed walled court and free flats beside it", "f2_walled_yards"),
    "walled_yards_mode": ("occasion", "a switch toggle after a yard claims ground", "f2_walled_yards"),
    "flush_roof": ("character", "a recessed gated opening with ground-level support and free wagon clearance", "f3_flush_roof"),
    "apron_canopy": ("occasion", "a live branch crossing with a reachable trunk and room in the felling budget", "apron_canopy"),
    "apron_canopy_off": ("occasion", "the canopy switch changes with an owned cut waiting", "apron_canopy"),
    "preserve_ore_monument": ("character", "a dry exposed vein by a used hall with bars to spare", "120_ore_monument"),
    "ore_monument_mode": ("occasion", "the ore monument switch changes", "120_ore_monument"),
    "counter_kit_stock": ("occasion", "two fights with the undead or with beasts, a resting squad without hammers or spears, and metal to spare", "f66_counter_kit"),
    "counter_kit_fit": ("gated", "counter_kit_fit_on, on trial: an off-duty squad dressed for the fights it had", "f66_counter_kit"),
    "dry_front": ("occasion", "standing wing walls and clear approach, bypass, support and working ground for the apron", "dry_front"),
    "dry_front_mode": ("occasion", "the dry-front switch changes while an apron is open", "planner_dry_front"),
    "receiving": ("occasion", "a fort whose depot inside is joined, with Outsiders, Surface and Trade over -40; never played", "120_receiving_brain"),
    "receiving_switch": ("occasion", "a switch of the depot's court that differs from the fort's; never played", "120_receiving_brain"),
    "zoo_trained": ("gated", "an animal trained by an order of zoo_training's: told when the order is tidied away", "118_crafts_shown"),
}
UNTESTED: set = set()       # (0.111) each has a test that makes it act
