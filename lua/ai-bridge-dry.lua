-- ai-bridge-dry: DRY_OK, the actions whose dry run changes nothing.
--
-- (0.112) A part of ai-bridge, not a script of its own: ai-bridge.lua runs it in its own environment on every
-- command, right after the catalog (ACTIONS). What is global here is the bridge's.

if not BRIDGE_VERSION then qerror('ai-bridge-dry is a part of ai-bridge; run ai-bridge') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-bridge-dry'] = '0.110.0'   -- bumped with BRIDGE_VERSION

-- (13c) The actions whose dry run changes nothing in the fort, all the way
-- down: their dry runs get through while the AI is halted (cmd_act). A new
-- action whose dry run is read-only goes here too. (Was a chain of names kept
-- by hand in cmd_act; farm_thresholds, unstick_uniforms and set_rules were
-- missing.) (0.105.26) Only these take a dry run at all: cmd_act refuses
-- dry_run for any other action, as their handlers ignored it and acted for
-- real. The second list was checked handler by handler (each one's dry run
-- returns before it changes anything); unpause, pull_gate and narrow_detail
-- (its widen writes before its dry-run return) are not on it.
DRY_OK = {}
for _, name in ipairs({
    'start_project', 'farm_plots', 'place_well', 'make_pasture', 'link_lever', 'save_game',
    'quiet_announcements', 'found_fort', 'assign_labor', 'gather_plants', 'trim_gathering', 'appoint',
    'place_surface', 'place_keep', 'deep_depot', 'make_squad', 'mine_ore', 'explore_dig', 'clear_gate', 'bring_goods',
    'unload_depot', 'kitchen_skill', 'place_slabs', 'give_room', 'set_uniform', 'adopt_uniform',
    'petition_orders', 'set_uniform_weapon', 'allow_stone', 'prioritize_dig', 'renew_well_dig', 'redig_projects', 'convict', 'quarry', 'polish',
    'trade_deal', 'call_trader', 'open_trade', 'close_trade', 'squad_barracks', 'feeder_pile',
    'idle_crafting', 'give_trinkets', 'staff_location', 'vacate_post', 'add_posts', 'staff_labors',
    'dismiss_alerts', 'place_in_zone', 'answer_petition', 'retarget_hall', 'remove_workshops',
    'survey_water', 'cistern_step', 'water_zone', 'sand_zone', 'water_work', 'set_farm_crops',
    'kitchen_brewables', 'farm_thresholds', 'unstick_uniforms', 'set_rules',
    -- (0.105.26) honoured all the way down, not listed before
    'accept_cups', 'add_doctor_post', 'allow_burial', 'answer_meeting', 'apply_preset', 'approve_orders',
    'assign_kit', 'assign_quivers', 'assign_weapons', 'bench_jobs', 'bootstrap_chair', 'break_fights',
    'fight_watch',   -- (item1) its dry run says what it would do and changes nothing
    'build_crossing', 'build_gatehouse', 'calm_burrow', 'clear_orphan_jobs', 'clear_webs', 'close_meeting',
    'cut_entrance', 'dig_stairwell', 'fire_guard', 'fix_gear_gaps', 'free_slabs', 'free_stray_gear',
    'gate_dogs', 'guard_gate', 'hospital_burrow', 'house_dwarves', 'furnish_liked', 'join_levels', 'keep_mousers',
    'kitchen_fat', 'kitchen_drinks', 'kitchen_cheap', 'seed_reserve', 'ledger_set', 'location_access', 'mark_run', 'mood_free_items', 'moon_cell', 'nest_boxes',
    'order_instrument', 'order_slots', 'pair_chairs', 'place_gate_lever', 'prisoner_room', 'prune_remains',
    'quick_location', 'recreation', 'remove_crossing', 'remove_webs', 'repair_rooms', 'rest_infected', 'bed_rest',
    'restrict_water', 'scrub_dead_units', 'seal_cavern', 'seal_well_stairs', 'send_mission', 'shelter_squads',
    'slaughter_one', 'squad_bolts', 'assign_bolts', 'split_bolts', 'squad_release', 'squad_swap', 'squad_trim', 'sync_offices',
    'traction_rest', 'train_war', 'trim_instrument_orders', 'trim_labor', 'unforbid_dead',
    'unsuspend_orders', 'well_shaft',
    'refresh_shelter',   -- (0.105.26)
    'weather_burrow',    -- (item4) its dry run counts who would be kept in
    'polish_room',       -- (0.105.41) a noble's room smoothed or engraved
    -- (0.105.27) disposal: each dry run returns before it changes anything
    'unforbid_items', 'mark_melt', 'mark_dump', 'empty_dump', 'set_standing_orders', 'place_dump',
    -- (0.105.30) construction: each plans and returns before it places anything
    'place_hall', 'build_wings', 'floor_rooms',
    'open_entrance',     -- (0.105.34) its dry run checks the distance and changes nothing
    'close_threatened_gates', 'free_gate_jobs',   -- (0.105.35) each dry run only counts
    'unstick_gate',      -- (0.105.32) its dry run says what it would do, and changes nothing
    -- (0.105.32) the way in: planned (and quickfort's dry run) before anything is designated
    'dig_way_in',
    'unmark_project_dig',   -- (0.105.35) its dry run counts the marked tiles and changes nothing
    -- (D0) each checks the drawing (and quickfort's dry run) before it designates or places anything
    'build_blueprint', 'landmark_step',
    -- (0.105.40) world cleanup: each dry run counts and returns before it removes anything
    'cleanup_items', 'cleanup_units', 'cleanup_spatter', 'cleanup_dead_units',
    'insane_guard',   -- (0.105.40b) its dry run counts the doors and changes nothing
    'insane_water',   -- (item7) its dry run names who is due
    'killer_cell',    -- (item3) its dry run finds the rooms and changes nothing
    'shelter_pick', 'squad_station',   -- (0.105.45) each dry run checks and changes nothing
    'stuck_reset',    -- (0.105.45) its dry run counts the lever's pull jobs and changes nothing
    'build_lure', 'lure_open', 'lure_shut',   -- (0.105.45) each dry run plans or checks and changes nothing
    'cavern_way',     -- (item3) its dry run plans or checks the step and marks, places or pulls nothing
    'add_haulers', 'relieve_haulers',   -- (0.105.40 M5) each dry run names the dwarves and changes nothing
    -- (0.105.40b, M6) the food store: each dry run finds the spot (quickfort's dry run) and changes nothing
    'food_pile', 'food_barrels',
    'pile_barrows', 'feeder_link',   -- (0.105.41, item 2) each dry run checks the pile and changes nothing
    'paint_traffic',   -- (0.105.41) its dry run counts the tiles and paints none
    -- (0.105.41, item 4) provisions: each dry run names or finds (quickfort's dry run) and changes nothing
    'hunters', 'food_standing', 'fruit_zone', 'cavern_farm',
    -- (item5) each dry run surveys (and quickfort's dry run) and changes nothing
    'fortify_post', 'archer_post', 'place_siege_engine', 'place_siege_shop', 'place_mood_shop',
    'make_pit', 'pit_prisoners',   -- (item6) each dry run finds and checks, and changes nothing
    'magma_guard', 'magma_reclaim',   -- (0.105.41, item 7) each dry run counts and changes nothing
    'cavern_logging', 'keep_grove', 'bench_caps',   -- (item10) each dry run counts and changes nothing
    -- (0.105.41, item 11) each dry run counts (and names) and changes nothing
    'clean_contaminants', 'quarantine_syndromes', 'clear_miasma',
    'place_display', 'display_artifact',   -- (item 12) each dry run checks and returns before it builds or makes a job
    'hunt_send', 'hunt_recall',   -- (0.105.45) each dry run checks the target and squads, and gives no order
    'build_killzone', 'reset_cage_traps',   -- (0.105.45) each dry run plans (or counts) and places nothing
    'thirst_unforbid',   -- (0.105.46, I2) its dry run counts the drinks and lets none go
    'forbid_secrets',    -- (0.105.95) its dry run changes no flag
    'thirst_way', 'thirst_patient', 'thirst_probe',   -- (R1 g2) each dry run plans or counts and changes nothing
    'call_migrants',   -- (0.105.46, I4) its dry run names the script and queues nothing
    'clear_caravan_goods',   -- (item3) its dry run counts the goods and removes none
    'free_caravan',    -- (r2 h9) its dry run counts the merchants and tells none to leave; (0.105.97) moves none,
                       -- runs only fix/stuck-merchants -n
    'mood_shelter',    -- (0.105.47, J1) its dry run counts the tiles and adds none
    'hospital_release',   -- (item2) its dry run counts what it would lower and release, and changes nothing
    'hospital_cap',       -- (0.105.112) its dry run counts what it would cap and set out, and changes nothing
    'open_meeting',    -- (0.105.47) its dry run finds the diplomacy light and clicks nothing
    'close_world',     -- (0.105.48, K9) its dry run says whether the World screen would be left, and presses nothing
    'hospital_guard', 'tantrum_step_down',   -- (0.105.47) each dry run checks and changes nothing
    'training_squad',   -- (0.105.47) its dry run names the leader or counts the places and changes nothing
    'coffins_anywhere', 'engrave_memorials', 'train_cook',   -- (0.105.47) each dry run finds and names, and changes nothing
    'prune_memorial_orders',   -- (item7) its dry run counts the orders and changes nothing
    'entomb_dead',   -- (item8) its dry run names the dead and their tombs and assigns none
    'well_safety', 'well_rescue',   -- (0.105.47) each dry run plans and checks, and changes nothing
    'near_gates', 'retire_water_zones',   -- (0.105.47, I7d) each dry run counts and changes nothing
    'cross_cavern',    -- (0.105.47) its dry run plans the step (quickfort's dry run) and marks nothing
    -- (0.105.47) the herd: each dry run counts (and names) and changes nothing
    'herd_breeders', 'tame_wild', 'train_hunt', 'herd_targets',
    'place_garden_court',   -- (0.105.47) its dry run finds the site (quickfort's dry run) and places nothing
    'garden_court_meeting',   -- (r9 c1) its dry run reads the zone and the door and switches nothing
    'mission_way',   -- (0.105.47) its dry run is open_entrance's (checks the distance) and holds nothing
    'mission_pets',  -- (0.105.47, J17) its dry run names the pets and moves none
    'way_out_open', 'way_out_leave',   -- (0.105.47, J16) each dry run says what it would pull or unlock and changes nothing
    'park_project',   -- (y2) its dry run checks the level and its sig and saves nothing
    'social_places',  -- (0.105.113 item9) its dry run names the places and switches no zone
    'were_cells',     -- (0.105.115 item24) its dry run is link_lever's (checks the mechanisms) and makes no job
}) do DRY_OK[name] = true end
