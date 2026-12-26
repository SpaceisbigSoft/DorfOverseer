# Code map: what each file does

Moved out of the handoff at 0.105.64 (its "How it fits together" table). Add a row when a file or family is added.

| File | Job |
| --- | --- |
| `lua/ai-bridge.lua` | (0.105.25: the hub) commands, `BRIDGE_VERSION`, `ACTIONS`, `DRY_OK`, `SECTIONS`, the section cache; loads its parts into its own environment; `version`, `modules` |
| `lua/ai-bridge-report.lua`, `-actions`, `-orders`, `-probes` | the report's readers and event feed; action handlers; work orders, recipes, tools; probes and screen recording |
| `lua/ai-builder.lua` + its parts (`PARTS`, 27 at 0.105.64): `ai-builder-sites`, `-projects` (+ `-progress`, `-finish`, `-founding`, `-wayin`, `-polish`), `-farms`, `-wells` (+ `-shaft`, `-watch`, `-place`), `-cistern` (+ `-status`, `-step`), `-surface`, `-keep`, `-deepdepot`, `-wagonroad`, `-dump`, `-rooms` (+ `-rooms-walls`), `-halls`, `-landmarks`, `-court`, `-floorstore`, `-floorpiles`, `-floors` | a 30 KB hub and its parts: where a level goes; the project lifecycle (progress, finishing, founding and cancelling, the way in, polish); farms, water and sand zones, pastures; wells; the cistern; the surface crossings, the keep, the deep depot, the wagon road, the dump; rooms, feeder piles, slabs; the surface halls; the Design track's landmarks; the garden court; the hallway-first floors |
| `lua/ai-util.lua` | shared helpers: `fort_entity`, `abs_tick`, `site_get`/`site_put`, the one item-free check |
| `lua/ai-military-gear.lua` (a hub since r9: parts `-why`, `-ammo`, `-fixes`, `-kit`), `ai-society-burrows.lua` (r9: a hub, its parts `-hospital`, `-calm`, `-weather`) | the gear half of ai-military; the recreation, hospital and calm burrows and the weather keep-in (the old modules forward every name) |
| (0.116) `tools/dead_rules.py`; `tests/test_116_deadrules_tool.py` | rules that can never act: report fields, texts, actions, parameters, settings, functions and feature files that nothing answers, brain/ against lua/ (a hit looked at and right: `ALLOWED`, with why); every switch the brain sends to the game sent for real in `embark_world` and read back |
| (0.109.1) `brain/features/f_smooth.py`, `lua/ai-feat-smooth.lua`; `brain/planner_fortify.py`; `tests/test_1091_loops.py` | open smoothing kept to the hands (the rest on record, marked again later) ; the builder marks no floor under what is still to be built (switch `smooth_on`); an entrance's fortifications asked for three times with nothing changed rest a season |
| (0.109.5) `planner_locations._location_supply_rules`, `ai-carry.lua loose_instruments`, `ai-bridge-report-civic.lua`; `tests/test_1095_instruments.py` | no instrument ordered while those made lie in the fort (switch `instruments_wait_on`); `locations.loose_instruments`, a location's `chests_open` (placed, not built: DF stores nothing in them) |
| (0.109.2) `lua/ai-builder-projects-polish.lua`, `brain/features/f_decor.py`, `lua/ai-feat-decor.lua`; `tests/test_1092_decor.py` | a hall's smoothing and engraving read from its tiles (`rock_count`, `hall_step`, `polish_pick`, `engrave_project`); the `halls` section; the worth of a room (`ranker`, used by `smooth_tidy`); `shop_in_hall`: a 3x3 workshop in a standing workshop hall when the building slots are full (switches `decor_on`, `smooth_worth_on`) |
| (0.109) `lua/ai-feat-donow.lua`; `brain/features/f_orders.py` `ledger_rule`; `tests/test_109_donow.py` | the one owner of DF's "do now" flag: a ledger, a ceiling from the dwarves who can work, water, cells, gates and weapons first, the flag taken off at the end; every rule asks `want(class, jobs)` (switch `orders_donow_on`) |
| (0.115) `brain/planner_newfields.py`, `dig_keepers.dig_fed`, `f_dig_crew.size`; `tests/test_115_firststair_found.py` | the first new fort's year (scene `found`): a miner of its own for the first staircase, two till the still or kitchen stands; "short of meals" says nothing of miners where there is no kitchen; drink under its target kept from the cooks; no field under the sky for seeds that grow below, none asked for before the staircase, asked again after 7, 14, 28 days |
| (0.116) `lua/ai-meal-stacks.lua`, `planner_food.stacks_words`; `planner_newfields.meals_line`; `ai-defence-audit FILL.each`, `ai-defence-plans LINKED`; `tests/test_116c_late_food.py` | a whole stack of meals gone: where it lay the look before, its flags and rot counter, and what it is now; a young fort's meals kept to five a head, for the food rule and the kitchen's plan alike; the refuge linked to the piles with the fullest barrels, and a new one's drink pile sized for part-empty ones |
| (0.116) `ai-carry` `lie`, `stale_meal`, `carry_first{meals}`; `planner_carry.carry_rule`; `ai-food-store` `shop_meals`; `planner_newfields.young_fed`; `tests/test_116b_meals_rot.py` | cooked meals that lie in the kitchen carried before other work, or given another pile; a young fort with food enough a head keeps its drink out of the pots |
| (0.116) `planner_newfields.cook_stacks`, `nothing_for`, `fishery_line`; `ai-bridge-actions-kitchen cheap_cook_kinds` (third value), `ai-food-store meals_off`, `planner_food.meals_gone`; `tests/test_116_newfort_meals.py` | meals ordered by the solid food a cook may take (`farms_kitchen.cook_stacks`), no brew or meal put first with nothing to make it of; a fishery from two raw fish a head in a small fort; meals gone by the stack said with why |
| (0.115) `ai-feat-dig_crew.diggers`, `ai-feat-water.ponds_first`, `planner_newfields.many_bedless`, `picking_glut`, `fruit_enough`; `tests/test_115_firststair_year.py` | the rest of that year: no office and no squad for the crew or a fort's only miner while others can; the buckets that fill a winter cistern before other work, and the stuck sweep leaves it alone; bedrooms a need (`beds`) while a quarter has none, the loom waits for them; a brew goes before a glut of picking, and a young fort's fruit zone rests when it has enough |
| (0.109) `brain/planner_gear_away.py`, `lua/ai-military-gear.lua` `weapons_away`, `assign_weapons` `away`; `tests/test_109_gear_away.py` | a weapon given to a soldier who can't walk to it (outside the shut gate) is none: another is forged, and a free one in reach takes its place (switch `gear_away_on`) |
| (0.109) `brain/planner_built.py` `first_rule`, `spare_for_link`, `link_order`, `lua/ai-feat-built.lua` `make_first`, `spare_mechanisms`; `tests/test_109_partsfirst.py` | wells, levers and gate pieces before traps in buildingplan's queues for parts (switch `built_first_on`); a gate lever's link takes the mechanisms that waiting traps hold, and its order waits neither for claimed stone nor for an old cancel (`built_spare_on`) |
| `lua/ai-moods.lua`, `ai-missions.lua`, `ai-mission-send.lua`, `ai-camera.lua` | a mood's missing materials; the missions report; sending the messenger by the World screen; the camera director |
| `lua/ai-builder.lua`, `ai-layouts.lua` (hub; `ai-layouts-kinds`, `ai-layouts-rooms`), `ai-blueprints.lua` (hub; `-translate`, `-stages`) | Digging and furnishing projects; room layouts for each kind; the landmarks' blueprint format |
| `lua/ai-gates.lua` | Maps entrances, finds what closes them, the gate watcher, doors and fortified gates |
| `lua/ai-military.lua` | Squads, routines, kill orders, gear report |
| `lua/ai-society.lua` | Shelter burrow, pastures, population cap, sending dwarves away |
| `lua/ai-industry.lua` | Ore uncovered near the fort, by metal; mining a vein safely |
| `lua/ai-trade.lua` | Caravans and the depot: the fort's crafts taken there for a caravan |
| `lua/ai-nobles.lua` | The fort's offices: appointing the manager, bookkeeper, broker and chief medical dwarf |
| `lua/ai-nobles-swap.lua`, `brain/planner_office_swap.py` | (r11 n1) The interim messenger swapped out for a free suitable citizen; a civilian office given to a far better-suited free citizen (all-or-nothing) |
| `brain/order_effect.py` | (fix148 O2) an AI order gone from the list that made nothing, booked "none" in the attempt ledger (three in a row: held); (0.109) furniture and tavern mugs judged by what waited for them, let go when that changes (`upkeep_order_waits_on`); the mood reserve's weaving rests in `planner_moods._weave_ok` (`upkeep_weave_rest_on`) |
| `brain/planner_draft_fight.py` | (0.109.1) No draft while an enemy can reach the dwarves, never into a squad out to kill; the lately drafted without a weapon stay inside |
| `brain/planner_leisure.py` | (0.105.82) Soldiers short of leisure (drink, merriment, company, prayer, rest): their squads take turns off rather than all training for idle civilians; (0.105.97) friends counted in an unhappy fort, `company_short` (friends/drink/prayer, from the bridge's per-squad counts in society.recreation.squads): half the squads train at most, a short squad rests a turn more, off-duty soldiers get recreation-burrow places |
| (0.105.119 item35) `brain/planner_leisure.py` `war_leisure_rule`, `brain/planner_welfare.py` `_coffins_other_shop`, `tests/test_item35_war_leisure.py` | a militant fort (Militarism 50+, where the rotation never runs) rests one of its AI squads in every 3 for a month while company_short (rule `war_leisure`, reason "another squad trains" so the rest month is booked); coffins placed for the dead that wait on a stuck order in one material ordered in the other too (`burial_coffins`) |
| `brain/planner_social_places.py` | (0.105.113 item9) The taverns and temples drawn together: one of each open for every `social_places_per` (40) citizens, the rest's zones made inactive by the bridge (`social_places` -> lua/ai-society-burrows.lua `social_consolidate`, ranked as the recreation burrow's `rec_gathering`), the AI's retired set going again when the fort grows; temples only while one to all gods stays open; the player's never touched |
| `brain/features/__init__.py` + `f_<name>.py` | (0.105.153, hooks) the feature files: one `FEATURE` dict each (config, rules in five stages of plan(), classes, sections, words, themes, note_cycle/record/journal), merged by the loader; names on its fixed list; a broken or clashing file is left out and said; state in `memory.ext[name]` (capped); (0.109) `off`: run instead of all the rest while `<name>_on` is False, to stop what the game's side goes on with by itself (`tests/test_109_switches.py`); `tests/test_features.py` |
| `brain/planner_plan_parts.py` | (hooks) moved out of planner.py for room: plan()'s step 1 `threat_alert`, `_idle_at_cap`, `_set_adopted` |
| `brain/backup.py` | A copy of the save once a real day while unattended (backups/) |
| `brain/save_first.py` | (0.109.2) "Save the game before each new level": the level waits until that save is on the disk |
| `brain/save_check.py` | (r14 k1) A save folder torn when the PC went down (world.sav missing, empty or ending in zeros; 0.109: or DFHack's data files in it, the AI's memory): never loaded, copied or restored |
| `lua/ai-health.lua`, `ai-homes.lua` | (0.104.168) The infected and their hospital beds (item5: bed rest for the wounded up and working, the re-diagnosis trial); homes: couples, rooms, upgrades |
| `brain/planner_care.py`, `planner_homes.py` | (0.104.168) Care (infected to bed, doctors, offices refilled); homes rules |
| `brain/planner_bedrest.py` | (item5) The wounded up and working put to bed for the doctors (`bed_rest`, lua/ai-health.lua bed_rest/bed_survey), a healer kept |
| `lua/ai-threats.lua`, `brain/planner_threats.py` | (0.105.0) Fire guard, prisoners, thieves, undead, werebeast cells, cavern seals, surface beasts, the wounded |
| `lua/ai-diplomacy.lua`, `brain/planner_world.py`, `probe_meeting.py` | (0.105.0) Meetings answered, the world report, exports, tribute, the Messenger and Make contact |
| `brain/planner_contact.py` | (r10 p3) How much contact: initial contact for every fort (the contact book in `memory.world_seen.contacts`), then further contact by character and situation |
| `lua/ai-waterworks-mist.lua` (settings, hooks, plan), `lua/ai-waterworks-mist-work.lua` (steps, gates, alarm, watcher, report row), `lua/ai-watersim.lua`, `brain/planner_mist.py`, `tools/water_bed.py` | (0.109) The mist work (off by default), the water simulator that tries it, and its test bed; docs/study-water.md |
| `lua/ai-waterworks.lua`, `brain/planner_water.py` | (0.105.0) Moat, magma workshops, irrigation, pumps (staged, with flood-path dry runs); (0.109 u3) `lua/ai-waterworks-forge.lua`, `brain/planner_magma_forge.py`: the magma forge hall, off by default; `tools/magma_dry.py` plans it on a map read from a save; [study-magma.md](study-magma.md) |
| `brain/planner_army.py`, `pin.py`, `scenario_mark.py` | (0.105.0) Gear gaps, quivers, bolts, shelter, the vertical cut; the keeper's pin; test-copy marks |
| (item2) `brain/planner_bolts.py` | the crossbow squad's bolts orders: one open at a time, sized to the gap; a stalled or held recipe gives way to another material |
| `brain/fresh_start.py` | (0.105.100) The keeper's planned restart every `fresh_start_hours` (3): staggered by port (60 min in all), one game at a time on the PC, at a calm moment (logs/calm.json, the overseer's word), saved, closed by its pid and reopened; the keeper's own Python started again |
| `brain/fresh_early.py` | (0.109.1) The planned restart before its time when this game has slowed against its own first hour, and not the whole PC (`fresh_start_early_on`) |
| `brain/switches_off.py` | (0.109.1) A fort's own off switches: config.json `"switches_off": [names]`, any true/false `*_on` setting of the planner or a feature, read at the overseer's start, applied last (`tests/test_1091_switches_off.py`) |
| `brain/restart_backup.py` | (0.109.1) A copy of the save at each planned restart, the game closed; the last five kept beside the day's copies (`restart_backup_on`) |
| `brain/memory_trim.py` | (0.109.1) Settled entries dropped from the memory's action_log and order_loop (`memory_trim_on`) |
| (0.105.41) `lua/ai-noble-demands`, `ai-pile-links`, `ai-traffic`, `ai-provisions`, `ai-siege`, `ai-captives`, `ai-hazards`, `ai-bans`, `ai-paper`, `ai-benches`, `ai-forestry`, `ai-leather-gear`, `ai-syndromes`, `ai-artifacts`; `brain/planner_<same topics>.py` (peace for ai-diplomacy's peace answer) | nobles' rooms; barrows and feeder links; traffic zones; hunting, butchery, fruit, meals, cavern farms; fortifications, ballistae, posts, caravan guard, wildlife; prisoners' pit, undead sieges; spilt magma, cave-ins, frost, heat; export bans; paper; training benches; cavern logging and the grove; leather armour; syndromes and miasma; artifacts on display |
| (0.105.45) `lua/ai-hunt`, `ai-threat-facts`, `ai-killzone`, `ai-lure`, `ai-shelter-plan`, `ai-stuck`; `brain/planner_hunt`, `planner_matchup`, `planner_killzone`, `planner_lure`, `planner_shelter`, `planner_stuck` | hunting; a threat's facts and the matchup; kill zones at gates; the lure pocket; the shelter away from the threat; the sweep for things stuck in progress |
| (s11) `lua/ai-siege-odds.lua`, `docs/sieges.md` | the section `siege_odds`: whether a siege can come to this fort at all (settings, enemies, landmass, distance, size), read only, no rule on it; why none came to Hammerstirred |
| (R29 W2) `brain/planner_siege_watch`, `brain/scenario_siege` | a siege watched to its end and its summary (per-gate records, alarm, shelter, squads, field watch) for the journal; the invited siege's lines; a whole siege played through the planner without the game (`python brain/scenario_siege.py`) |
| (0.105.119 item30) `brain/planner_mechanisms` | enough free mechanisms for every lever link waiting (were cells, gates, kill zones, planned parts) plus a reserve |
| (0.105.46) `brain/seen.py`, `order_check.py`, `planner_thirst`, `planner_recovery`, `old_saves.py`; `lua/ai-thirst`, `ai-recovery`, `ai-slices`, `ai-cavern-scan` | the seen-in-game ledger; the order check; the thirst watch; collapse recovery; old test saves; long walks sliced; caverns' seen samples |
| (item8) `tests/test_item8_dump_near.py` | what DF dumped beside a dump zone (`ai-disposal` near_items, ramp_edge, left_beside; mark_dump / empty_dump `near`, place_dump `move`): the rules disposal_dump_near and disposal_move_dump, and burial_others' bodies beside a ramp-edged dump |
| (0.105.109) `brain/planner_backoff.py` | the back-offs for answers that come back the same: a "wait" answer word for word (unload_depot), a no-effect streak judged by a count (gather_trim); (0.105.115 item20) the real-minute caps (state perf.fps: `real_ticks`, `care_cap_ticks`) and `Memory.repeat_book` |
| (R32 b) `brain/planner_gates_why.py` | what the gates rules say: each entrance that can't shut and why (the arm line), and the lifted lockdown's open; never lifted for a destroyer, flier, great beast or an enemy among the dwarves (release_void) |
| (0.105.115) `brain/planner_gate_jobs.py` | a planned gate's suspended jobs resumed (free_gate_jobs) paced once DF suspends the same pieces again, in peace |
| (0.105.47) `lua/ai-way-out`, `ai-mission-way`, `ai-raids`, `ai-tantrums`, `ai-welfare`, `ai-well-safety`, `ai-herd`, `ai-descent`, `ai-builder-court`, `ai-meeting-open`, `ai-screen-buttons`; `brain/planner_way_out`, `planner_raids`, `planner_tantrums`, `planner_welfare`, `planner_wellsafe`, `planner_husbandry`, `planner_descent`, `planner_garden`, `planner_guided` | the way out; missions' way and raids; tantrums; the dead and small forts; cavern wells' safety; the herd; the cavern crossing; the garden court; meetings; Guided live |
| (0.105.75) `brain/planner_stairs_blocked` | the staircases blocked by water: every level by them refused for water lately (the stairwell rule then digs a new one away from it) |
| (0.105.48) `brain/hold_classes.py`, `fort_run.py`, `planner_guards.py`; `tests/snapshots.py`, `test_df_names.py`, `brain/tools/gen_df_names.py` | every rule and action classed survival/defence/expansion (crisis and recovery hold by it); the run's own id; unread sections and outdoor work in danger; the committed plan snapshots; the DF-names check and its generator |
| (0.105.55) `lua/ai-floorplan`, `ai-floorplace`, `ai-floorunits`, `ai-builder-floorstore`, `ai-builder-floors`, `ai-builder-floorpiles`; `brain/floor_grammar`, `masterplan_floors`, `planner_floors`, `planner_floor_notes`; `brain/tools/draw_level.py` | the floor record; the hall and slots; levels cut into room units; the saved record and the `floors` report; the site on a floor; workshops' pile rooms; the hall's proportions from sliders and style; each kind's district and floor; the hint on each level; notes and the digest line; levels drawn as text |
| (0.105.64) hubs `ai-waterworks`, `ai-society`, `ai-military`, `ai-threats` + `<hub>-<theme>.lua` parts (PARTS); builder parts `projects-*`, `wells-*`, `cistern-*`, `keep`, `deepdepot`, `wagonroad`, `dump`; `ai-bridge-catalog`, `ai-bridge-sections` (HUB_PARTS) | the 13c splits: names stay `reqscript('<hub>').name`; tests read a family with `split_src`, `builder_part_src`, `bridge_hub_src` (`tests/lua_modules_util.py`) |
| (0.105.65) hubs `ai-util` (+ dig, flows, doors, helpers), `ai-thirst` (+ remedies), `ai-trade` (+ screen, depot), `ai-homes` (+ furnish), `ai-missions` (+ targets, report), `ai-mission-send` (+ steps, data, run), `ai-military-gear` (+ why, ammo, fixes, kit), `ai-society-burrows` (+ hospital, calm, weather), `ai-blueprints` (+ translate, stages), `ai-layouts` (+ kinds), `gui/ai-overseer` (+ rules, culture, in lua/gui/); gates part `watch-look`; builder parts `landmarks-place`, `landmarks-stages` | the r9 splits: no Lua file over 60 KB; tests list split hubs in `SPLIT` (`tests/lua_modules_util.py`), `UTIL_SRC` carries ai-util's parts |
| (0.105.113) `lua/ai-builder-rooms-walls.lua` (builder part after `-rooms`), `ai-bridge-report-dead.lua` (bridge part after `-report-supplies`), `ai-killers.lua` (now a hub: `PARTS = {'cell'}`, `PART_LOCALS`) + `ai-killers-cell.lua` | the size-limit splits: rooms opened up and their walls built back (`room_gaps`, `repair_rooms`, ...); the report's tombs and the dead (`in_ai_tombs`, `standing_orders_dead`, `get_dead`); the cell row's pile (`larder_row`, `larder_remove`), `keep_apart`, `cell`, the `killers` report. Names unchanged; `ai-killers` is in `SPLIT` |
| (0.105.119) `lua/ai-trade-unload.lua` (ai-trade's first part: `PARTS = {'unload', 'screen', 'depot'}`), `ai-fights.lua` (now a hub: `PARTS = {'scan'}`, `PART_LOCALS`; state, timer and loop stay in the hub) + `ai-fights-scan.lua`, `ai-threats-seal.lua` (ai-threats part after `actions`), bridge parts `ai-bridge-report-civic.lua` (after `-report`), `ai-bridge-orders-jobs.lua` (after `-orders`), `ai-bridge-actions-trade.lua` (after `-actions-works`) | the size-limit splits: `unload`, `clear_caravan_goods`; `spare_beatings`, `beating_on`, `cursed_choke`, `scan_units`, `grapple_of`, `choke_of`; `seal_cavern`, `fire_breath_of`, `mark_fire_breathers`; `get_meetings`, `answer_petition`, `get_locations`, `get_stocks`; `act_approve_orders` .. `act_tool` (bench, orphan jobs, slots, cancel); `act_bring_goods` .. `act_dismiss_alerts` (trade, water, cistern, locations, petitions, alerts). Names unchanged; `ai-fights` is in `SPLIT`, `ai-bridge-orders` in `BRIDGE_SPLIT` |
| (0.105.123) `lua/ai-siege.lua` (now a hub: `PARTS = {'invite'}`, `PART_LOCALS`; a missing part is said, not fatal) + `ai-siege-invite.lua` | the Rules' "Invite a siege (test)": `invite_siege` (the civ by reach: `rank_civs`, `reach_rows`; the army watched for 7 days, `army_watch`; then the next civ, 3 at most; a re-invite after an invitation with no army), `invited` (field_watch's record). `ai-siege` is in `SPLIT` |
| (0.109) `lua/ai-bridge-actions-kitchen.lua` (bridge part after `-actions-fort`), `lua/ai-waterworks-mist-work.lua` (ai-waterworks part after `mist`) | the size-limit splits: `brewable_cook_keys` .. `act_seed_reserve` (the kitchen's labour, the cooking bans and the AI's record of them, seeds kept back; `act_bed_rest` stays in `-fort`); `mist_shut`, `mist_alarm`, `mist_step`, `mist_beat`, `mist_watch_start`/`_stop`, `mist_resume`, `mist_row`. Names unchanged |
| (item3, junction closers) `lua/ai-cavern-junctions.lua` `reaches_fort` (best-first, `WALK_MAX` 8000), `column_walls`, `found_layers`; `lua/ai-threats-survey.lua` `prune_junction_rows`; `brain/planner_threats.py` `bare_reasons`; `brain/planner_cavern_junctions.py` `unclosed_notes`; `tests/test_item3_junction_closers.py` | a fort hall under the cavern's own stair: the hatch where the walk finds the hall's way up, else walls on the cavern floor round that stair (`closer` 'cavern_column') where nobody is shut in; junction rows the search no longer lists leave the openings record; the seal line says why each bare way down has no closer |
| (item3) `lua/ai-cavern-way.lua`, `brain/planner_cavern_way.py`, `tests/test_item3_cavern_way.py` | the guarded cavern way: a stair from one of the fort's deepest levels and a straight 1-wide tunnel to the first cavern's floor, a plain door at its cavern end (on ai-threats' openings record: the seal locks it, a lure pocket fits behind it), a hatch on a lever over the stair's top as its gate, kept shut; `plan_way` (pure), `build_step`, `set_gate`, the watcher (shuts it for a danger), `report` (the `cavern_way` section, in the pulse); the brain opens it for silk webs, a cavern hunt, the lure's builders, cavern trees or a stranded citizen while no danger is near (bridge action `cavern_way` step build/open/shut; Rules switch `cavern_way`) |
| (item1) `lua/ai-spawn.lua` | `spawn_units{race, caste, count, pos, spread, civ_id, group_id, flags, equip}`: units set down for the AI's tests (the siege test's war party, `spawn_party`; the danger test, `spawn_test_threat`): DFHack's modtools/create-unit first, else (create-unit stale for DF 53: `world.arena_spawn`) natively as DFHack's own fix of create-unit does: `dfhack.units.create`, put in `world.units.active`, one unit a tile round pos (teleport onto its own tile sets the occupancy), armed by `dfhack.items.createItem` + `moveToInventory` on the body part (the civ's own weapon), no historical figure; ids or nil and why, and info (route, each route's error, counts; `brief(info)` for a record). (The arena-click route of 0.105.124 is gone: DF 53 placed no unit from a simulated click.) Tests: `tests/test_item1_spawn.py` |
| (0.105.142) `lua/ai-beast-invite.lua` | `invite_beast(dry)`: the Rules' "Invite a forgotten beast (test)" (`invite_beast`, off by default, set by `logs/rules-request.json`): one of the world's own `FORGOTTEN_BEAST_<n>` creatures (non-fliers first) set down by ai-spawn 8-20 tiles from the AI cavern way's far end (`plan.out`) on its walk area; refused while halted or with a great danger about; a beast DFHack doesn't call a danger made a marauder; recorded in `ai-overseer/beast-invite`, the switch then off. Planner: `planner_siege._invite_beast_rule`. Tests: `tests/test_r142_beast_invite.py` |
| (0.106) `brain/features/__init__.py`, `lua/ai-bridge-features.lua` | the feature loader: one `f_<name>.py` (FEATURE dict: config, rules by stage, classes, words, themes, record, journal; its own notebook `memory.ext["<name>"]`) and one `ai-feat-<name>.lua` (actions, sections, dry_ok, halted_ok, timers) per feature, merged into the planner and the bridge; a broken or clashing file is left out and said. Each feature has an off switch `<name>_on` |
| (0.106 weres) `f_weres`, `ai-feat-weres.lua`, `brain/planner_moon.py` | the cursed walled in by rock before the full moon and let out when it is surely past (six days at most; a mother with her baby); the moon by formula |
| (0.106 arrivals) `f_arrivals`, `ai-feat-arrivals.lua` | the watch for great beasts and weres arriving, the standing work leash's burrow (off unless config.json has `"arrivals_leash_on": true`; also while agitated fliers are about; ended by leash_stop when it does harm), the full moon's curfew |
| (0.106 gates) `f_gates`, `ai-feat-gates.lua`, `ai-gate-call.lua`, `ai-past-beast.lua` (0.109: an unarmed soldier called in is not walked past a beast), `brain/planner_gates_open.py` | a gate opened briefly for citizens shut out (called to it first, before the bridge of a gatehouse; `tests/test_109_shutout_replay.py` plays the bench's Cyclops again) and always shut again; split gates; a dwarf in a tree |
| (0.116) `ai-cavern-news.lua` | between two surveys: has a new way into the cavern opened? the blocks round the fort's side there, the dig jobs, the joined walk |
| (0.106 caverns) `f_caverns`, `ai-feat-caverns.lua`, `ai-cavern-feet.lua`, `ai-cavern-ways.lua`, `brain/planner_cavern_ways.py` | no breach while another way stands open; rescue stairs' feet walled |
| (0.107.2 pace) `brain/urgent_pace.py`, `lua/ai-pace-watch.lua`, `brain/real_hold.py` | the urgent pace: a small report and danger's answers every quarter game day while something is urgent (`urgent_pace_on`), started at once by the status poll's counts; holds in real seconds end after so many game days at the latest (`real_hold_days_on`) |
| (0.107.1) `lua/ai-beast-stay.lua` | a beast the tests set down is made to stay and attack (the bench, the invited forgotten beast): the flags the goblins had, else other ways; one heading off the map is set back, up to 6 times; its goals and flags noted for the bench |
| (0.106.3) `lua/ai-last-seen.lua` | where a followed enemy was last seen: tells one that walked off the map from one merely not found (alarm, arrivals, bench) |
| (0.106 alarm) `f_alarm`, `ai-feat-alarm.lua` | the alarm down soon after the danger is dead or gone; indoor food and drink work in the shelter |
| (0.109.1 birds) `brain/planner_fliers.py`, `lua/ai-birds-watch.lua` (between two looks of the brain, every 100 ticks: the alarm for a bird at a civilian or within 20 tiles of one outside; asked by `ai-feat-arrivals`, told its mode by `arrivals_set` `birds`); `tests/test_1092_birdalarm.py`, `tests/test_1092_birdwatch.py` | when agitated birds and bird folk count as a threat (`wild_fliers_on`), their alarm bounded, no gate shut for them alone (`wild_fliers_gates_on`); `features/f_alarm._lone_gone`: a lone ambusher unseen two days ends the alarm (`alarm_lone_on`) |
| (0.109.5) `lua/ai-seal-doors.lua`, `brain/planner_seal_doors.py` (in `f_caverns`), `ai-util-doors` `door_last` | a door of the cavern seal found open: a journal line (feature `caverns`, what `seal_door_open`) with the AI's last write to its lock and who stood near; Needs you only when it would not lock (`caverns_door_told_on`) |
| (0.109.4 breach) `lua/ai-breach-watch.lua` (every 100 ticks, asked by `ai-feat-arrivals`, its mode told by `arrivals_set` `breach`); `planner_siege_watch._watched`; `tests/test_1094_breachwatch.py` | an invader within the walls between two looks of the brain: written down (who, where, when, gates, over), the brain woken (`ai-pace-watch` `inside`), the alarm if it is down (`arrivals_breach_on`), squads with no order sent at one deep inside (`arrivals_breach_send_on`) |
| (0.109.1 alarm) `brain/planner_alarm_held.py`; `tests/alarm_year.py` (a game year through the real planner, the table), `tests/test_1091_alarm_worth.py` | the alarm only where it protects someone: down once every enemy is held off behind the shut gates (`alarm_held_on`), the squads out at them at clearly good odds (`alarm_sortie_on`), work outside with all of them far (`alarm_far_on`), the gates open again with none near them for ten days (`alarm_lift_on`); (0.110) the gates open for the squads sent at enemies beside citizens shut out, at clearly good odds (`alarm_relief_on`; `tests/test_110_first_game.py`) |
| (0.106 muster) `f_muster`, `f_squadown`, `ai-feat-muster.lua`, `brain/planner_muster.py`, `planner_squad_owner.py` | squads gather inside, only the armed go (0.109.4: one added to a sortie already out goes straight after it, `_joins`, `tests/test_1094_reinforce.py`); who sent each squad, why, and when that is over |
| (0.109.5) `brain/planner_siege_hold.py`; asked by `planner_matchup.all_out`, `planner_holdfast._many_matchup`, `planner_military`, `planner_alarm_held` (the sortie); `tests/test_1095_siege_wait.py` | a siege at bad odds: the gate held till drink, food or mood fail, not till day 4 (`siege_hold_on`) |
| (0.109.4) `f_parley`, `brain/planner_parley.py`, `lua/ai-feat-parley.lua`; `tests/test_1094_parley.py` | an army that asks for a parley: told, never answered, at poor odds left alone (`parley_on`); a thirsty squad at its post goes to drink with enemies in reach but far (`parley_drink_on`); docs/sieges.md |
| (0.109.3) `f_fightrec`, `brain/planner_fight_record.py`; deaths from `planner_combat_log.combat_journal`; `tests/test_1093_fight_record.py` | one journal line a squad fight (kind `fight_record`): the odds it was judged at (need, need by size alone, army), killed, left, lost; reads only, to calibrate the odds (`fightrec_on`) |
| (0.106 gear) `f_gear`, `ai-feat-gear.lua`, `ai-gear-far.lua` (0.109.1: gear and bolts lying far outside off the soldiers while the alarm is up or a flier is about), `ai-rescue-out.lua` (0.109.1: the wounded outside fetched during the alarm), `ai-killer-birds.lua` (0.109.1: is an agitated flier of 2,500+ near this place or way? asked by those two and by the tree felling), `brain/planner_gear_arms.py`, `planner_gear_state.py`, `planner_gear_train.py`, `planner_military_arms.py`, `planner_military_training.py` | what the army lacks, forged; Constant training, rest on Ready; drafting paced by weapons |
| `brain/planner_barracks_left.py` | (0.109.5) The AI's squads that a failed `gear_barracks_move` left in no barracks (the bridge's `barracks[].left`: rows with mode 0, `ai-military-duty` `room_used`) are given one again; switch `barracks_left_on` |
| (0.109.1 birdsquads) `brain/planner_birds.py`; asked by `planner_siege._wild_rule`, `planner_muster` (the stand-in), `planner_squad_owner`, `planner_hunt`, `planner_military_squads._ranged_squad_rule`; `lua/ai-siege.lua` `flier_spot`; `tests/test_1091_birds.py` | agitated birds: strong crossbows, else a veteran melee squad posted where one struck or landed, held while one lives within 60 tiles (`wild_flier_melee_on`); a killer rested, never given up; a second crossbow squad for a year after a killer or a flock (`second_crossbow_squad_on`) |
| (0.109 orders) `f_orders`; `order_check.twin_ahead` | a needed order's job nobody takes for days done before other work (`orders_on`; the bridge's gear_now as `orders_first`); an order waiting behind an identical one is not stuck (`order_twin_on`) |
| (0.109.4 bars) `brain/planner_gear_now.py` `bars_yield`, `bare_melee`, `bare_hold_over`; `brain/planner_fuel_now.py`; `tests/test_1094_bars.py` | the bare soldiers' weapons before armour's claims on the bars (`order_check._claimed`, `planner_gear_arms.arms_orders`), no stuck hold of weeks on them; charcoal and coke first while the fuel is all but gone (hook in `f_orders.first_rule`) |
| (0.109.5 stone) `brain/planner_stone_word.py` `note_stone` (hook in `planner_cycle.note_cycle`); `get_stone_use` `reach`, `far` (lua/ai-bridge-report.lua); `tests/test_1095_stone_word.py` | boulders DF refuses the masons ("Needs non-economic hard stone boulders") left out of `stone_use.usable` |
| (0.106 safety) `f_safety`, `f_mood_guard`, `ai-feat-safety.lua`, `ai-berserk.lua` (0.109.1: the soldiers gather, then go together: `as_one`; `tests/test_1091_berserk_together.py`), `ai-berserk-near.lua` (0.109.2: who goes at once, civilians turned back, how long he was loose; `tests/test_1092_berserk_near.py`, `tests/berserk_replay.py` plays the bench's runs on), `ai-berserk-wake.lua` (0.109.4: soldiers asleep woken when those awake are too few; `tests/test_1094_berserk_wake.py`), `ai-berserk-coming.lua` (0.109.4: who of those sent is really on his way, the call back; `tests/test_1094_berserk_coming.py`, `tests/berserk_hunts.py` plays the six hunts of 24 Dec on), `ai-mood-guard.lua` (0.109: a strange mood in its last day); one soldier's own orders: `ai-feat-muster.lua` OWNERS; core: `bridge_safety.py` (the checks), `feature_part.py` (a base rule's way into a feature file) | insane dwarves never attacked, stale orders dropped, version and preset guards |
| (0.109.1) `brain/planner_patient_water.py`, `lua/ai-patient-water.lua` (hooked by `f_safety`, `ai-feat-safety.lua`; `tests/test_1092_patient_water.py`) | a citizen lying unconscious in a bed near death of thirst or hunger: the timer set back through DFHack, a cheat (`safety_patient_water_on`) |
| (0.109.1) `f_marks`, `ai-feat-marks.lua` | a building suspended over a smoothing mark let go (suspendmanager's "Waiting for carve/smooth/engrave"); a mood's unbuilt workshop hurried (`shop_hurry`). What the liaison is asked for the moods: `planner_mood_kit.liaison_first` |
| (0.106 moods) `f_moods`, `ai-feat-moods.lua`, `ai-mood-animals.lua`, `brain/planner_mood_kit.py` | the standing kit for strange moods, what a mood can really take, which animal is butchered |
| (0.106 benches) `f_benches`, `brain/planner_capacity.py` | workshops by need: waiting work against places |
| (0.106 upkeep) `f_upkeep`, `brain/planner_upkeep.py` | upkeep in its own slots; "done, nothing changed" remembered |
| (0.107.3) `brain/planner_slot_order.py` | survival and defence steps get the cycle's slots before the fort's other work; settings that cost nothing use none and go in one call (`upkeep_first_on`) |
| (0.109) `brain/planner_calm_slots.py` | a calm fort's own slots for the steps the limit held longest, with a job-flood brake (`upkeep_calm_on`) |
| (0.106 trade) `f_trade`, `ai-feat-trade.lua`, `brain/planner_trade_terms.py`, `planner_migrant_calls.py` | trades that close, what is bought and sold; a migrant wave called after the caravan has gone home |
| (0.106 scenario) `f_scenario`, `ai-feat-scenario.lua`, `brain/scenario_bench.py`, `scenario_clean.py` (0.106.2, the runs' copies listed or deleted), `scenario_defs.py`, `scenario_fake.py`, `scenario_stats.py`; (0.107.1) `scenario_rules.py` (grow, thirst, berserk, raid20, caravan, two), `scenario_health.py` (a run in numbers, `compare`), `scenario_times.py` (real minutes) | staged dangers on MARKED COPIES of a save only, judged; verdicts over repeated runs |
| (0.109) `brain/scenario_cli.py` | the bench's command line, its parts that play nothing (out of `scenario_bench.py`) |
| (0.109) `brain/scenario_slot.py` | the bench's test slot (`make-slot`): another version run in a resting fort's game, DFHack's script path changed in that game's memory only, the fort's keeper lock held |
| (0.109.3) `ruler_danger` in `lua/ai-builder-ruler.lua` | why the ruler's starts are refused; agitated small wildlife far off (60 tiles, a raven 20) is none; reported as `projects.ruler_danger`, by which `brain/ruler_place.danger` holds the lease (`ruler_same_danger_on`) |
| (0.109.5) `ruler_below` in `lua/ai-builder-ruler.lua`, `ruler_place._shut_away` | what the fort has shut away pauses no work of the ruler's: a great beast behind the cavern seal (over 40 tiles from every dwarf, released 20 farther) and a changed were sealed in its cell, on both sides (`ruler_shut_danger_on`, Lua `RULER_SHUT_ON`) |
| (0.109.4) `ruler_facts.flags` "unfinished", `ruler_place.waiting_tiles`, `own_ids` | a hall lease is met when its level is finished, not when its zone is laid (`ruler_whole_hall_on`); the ruler's undug tiles don't count in the fort's dig backlog (`ruler_backlog_own_on`); each level of the ruler's landmark steps in his own slot |
| (0.109.5) `brain/ruler_hurry.py` | the ruler's open temple, tavern, dining hall, jail or bedrooms of a kind the fort itself would begin now is dug at the fort's own priority (2 urgent, 4 ordinary), once the need has stood a day, until it is gone a week; back to last at once for danger, water, cells, defence or an urgent level of the fort's (`ruler_hurry_on`; `prioritize_project`'s `hurry` and `lower`). Tests: `tests/test_1095_ruler_hurry.py` |
| (0.109) `brain/scenario_ruler.py` | the bench's ruler set: `ruler_off`, `ruler_scripted`, `ruler_hang`, `ruler_live` (tokens: `--spend-tokens` only); the run's own ruler settings laid over config.json in the overseer's process (the file is never written), `ruler-watch.jsonl` (0.109.5: the fort's dig pace judged levels against levels, well shafts against well shafts: `pace`, `dig_words`), the judges, the pair in `compare` |
| (0.109.3) `brain/ruler_night.py` | the ruler's live night from both ends, no tokens: `before` (GO, or what is missing in the folders' config.json, versions, purse, sign-in) and `after` (one page: calls, tokens, leases, decrees, deaths, refused survival steps; also on a bench run's logs) |
| (0.109) `brain/scenario_firsts.py`, `lua/ai-scenario-firsts.lua` | the bench's group `firsts` (command `firsts`): features built and never seen working, each judged by its own report field (`FIELD`), on the slot's save or a late fort's old one; raw goods staged on marked copies; a fail carries its evidence bundle |
| (after 0.109.1) `lua/ai-shop-first.lua` | a "do now" job of a workshop to the front of its shop's list (`orders_first_place_on`); other shops' jobs for the same hands suspended for half a day (`orders_first_rivals_on`, off). Called by `ai-feat-donow` alone; the bench's `shop_front` tests it |
| (0.109.2) `lua/ai-carry.lua`, `brain/planner_carry.py` | what DF counts as a location's and nobody carried there: section `carry`, action `carry_first` (hung in ai-feat-built / f_built; do-now class `stores`), rule `carry_rule`; `promised(s)`: the hospital's goods still to come. Tests: `tests/test_1092_carry.py` |
| (0.109.1) `brain/scenario_orders.py`, `lua/ai-scenario-orders.lua` | the bench's group `orders`: `own_order`, `do_now`, `irritation` (`solo`: no overseer, the game measures itself), `birds`, `leash`; each gives a verdict and an `answer`; steps: `docs/bench-0.109.1.md` |
| (0.109.2) `brain/scenario_siegerun.py`, `lua/ai-scenario-siege.lua`, `tests/test_1092_real_siege.py` | the bench's `siege`: a REAL siege, DF's own army sent (`way=event`) or led here (`way=march`) on a marked copy of a grown save, with its written pass rule; the breach line is `planner_siege_watch._breach` (`siege_breach_on`; `in_fort` from `ai-threat-facts`); args `hold=inside`: squads and surface gates held until an invader is inside; [sieges.md](sieges.md). Not `scenario_siege.py`, the planner's played siege |
| (0.109 bait) `f_bait`, `planner_bait.py`, `ai-feat-bait.lua`, `ai-bait.lua`; the bench: `scenario_beast.py` (beast_gate, beast_bait) | OFF: a dead end outside the gates, four cage traps on its one approach, a table at its end, for a beast that breaks buildings and springs traps; judged by `beast_bait` |
| (0.109 ambush) `f_ambush`, `planner_ambush.py`, `ai-feat-ambush.lua`, `ai-ambush.lua` (its slab is `ai-drop.lua`'s, its place `ai-bait.lua`'s search); the bench: `scenario_beast.py` (beast_ambush); [beasts.md](beasts.md) | OFF: a baited pit outside the gates with a slab of rock over it, sprung by the bridge's own watcher on a great beast no trap takes; refuses any ground near a cavern |
| (0.109 renewal) `f_renewal`, `planner_renewal.py` (when, and the telling), `ai-feat-renewal.lua` (what, and the work); `tools/renewal_replay.py` | an old fort changes a little: bare fields cleared, a hall's wooden furniture changed for finer, the first idle shop a memorial, the great dining hall one strip larger; one at a time, one small a year from year 3, one big an era |
| (0.109.1 trees) `f_tree`, `planner_tree.py`, `ai-feat-tree.lua` (section `wild`) | the wild's anger at the felling: DF's counter, the chance of an attack, the caverns' counters; a `wild` journal line a tree or new year (`other`: what the formula leaves over), timeline and metrics columns, a report line, a warning from 50%; `tree_irritation_on` (off): felling kept under the minimum; the wood a fort uses is worked out in planner_tree's docstring |
| (0.115) `tools/read_game.py` | a bench game read whole from its results folder and run folders: one page and a JSON; standard Python alone, nothing of the brain's imported; (0.116) `paces`: under SPEED, whether the machine was slow (every timer alike), a section alone, or DF itself; `tests/test_115_reader_game.py`, `tests/test_116c_slow_pace.py` |
| (0.106) `brain/death_ledger.py`, `run_evidence.py`, `tools/replay_states.py` | one class per death from the journals; whether a run's evidence is whole; the replay gate (`--base <tree> --new <tree> --brief`) before every merge |
| (0.106) `brain/planner_plan_parts.py`, `lua/ai-bridge-halted.lua` | pieces moved out of `planner.py` and `ai-bridge-catalog.lua` to make room |
| (0.105.143) `brain/planner_beast_hold.py` | `beast_hunt_squads(s, memory, cfg)`: the squads the cavern beast's kill plan (`planner_threats._beast_hunt`, `memory.beast_hunt`) holds: while the seal is open for the fight, and while posting at the cavern door for `BEAST_POST_DAYS` (3) at most; `planner_military`'s "no more threats" recall leaves them be. Tests: `tests/test_r143_beast_conflicts.py` |
| (item1, 29 Nov) `brain/planner_beast_commit.py` | the cavern beast's hunt commits once posted: `kept_door` (the door or crossbow post kept per beast in `memory.beast_hunt["door"/"post"]`, chosen again only when lost or the beast is clearly at another way), `held_verdict` (the can-win verdict on the Switch `beast_win:<id>`: on at the bar, off at `beast_win_off_share`, `beast_win_hold_s` real seconds of hold, booked by `book_win` on the committing proposal), `station_due`/`note_sent` (an identical squad_station in force not sent again). Called from `planner_threats.beast_tactic` and `_beast_hunt`. Tests: `tests/test_item1_beast_commit.py` |
| (0.105.147) `brain/planner_quiet.py` | `quiet_notes(s, memory, cfg, notes)`: the quiet-rule check (Phase 14 §5 step 0, no tokens): a target unmet (`TARGETS`: bolts for the crossbow squad / `arms`, barefoot citizens / `comfort`, an empty library / the paper rules) while its owning rules' `memory.last_fired` is `QUIET_DAYS` (14) game days old: a "quiet rule: ..." note (`memory.quiet_rules` {since, told}); called from `planner_core_fort._watchdog_notes`. The offline rule-writer's input. Tests: `tests/test_r147_quiet_rules.py` |
| (0.105.147) `brain/run_digest.py` | the finished run read for the offline rule-writer, no tokens: `digest(folder, keeper_log, since, until)` (deaths by class with killers, refusals with numbers taken out, loops of 10+ an hour, the quiet-rule lines, outcome verdicts, ADJUST_BOUNDS) and `markdown()`. Tests: `tests/test_run_digest.py` |
| (0.105.147) `brain/rule_writer.py` | the offline rule-writer (Phase 14 §5 step 1): `prompt` (writes `logs/rule-writer/prompt-*.md`, no tokens), `parse` (an answer's proposals into experiment specs, each `experiment.check`ed; ideas kept as words), `ask` (one call through the subscription backend, no tools; only with `--spend-tokens` and `config.json` `"rule_writer_tokens": true`). Tests: `tests/test_rule_writer.py` |
| (item8, 30 Nov) `brain/suggest_inbox.py` | the suggestion inbox, writer (a), no tokens, read-only on the logs: `scan` (`--fort X=<logs/forts/site>`, `--fort-root X=<DF-AI folder>` = its newest logs/forts/* + logs/unattended.log, `--hours`/`--since`) finds repeat_no_effect (the same ok action `REPEAT_MIN` 6+ an hour, each with a new job/order id in its result), never_settles (any other same ok action 120+ in 3 h, ranked last), flip (a post/state, or a result's per-item stage, changing 3 times in 15 min or reversed within 5 min), same_warning (a reason's warning phrase 8 cycles over an hour), refusal_streak (5), quiet (run_digest.quiet_lines), deaths (a death_class 3+ or rising); one entry per problem across forts (key: detector|rule|subject, numbers out) merged into `<inbox>/suggestions.json` + `Suggestions.md` (rejected stays shut to 3x the threshold, built reopens on recurrence); `mark <id> built|rejected|open --why`, `list`. (0.109.2) `watched`: the game time each fort ran on each version; `close_stale`: an open entry not seen in `STALE_YEARS` (3) fort-years on newer versions goes to state "stale" by itself (kept, open again when seen; deaths twice as long; 10 years in all forts for one whose own no longer run); the list, `top` and the store's `top` go by what recurs on the newest version; `marks <file.json>` marks many, `--in <version>` counts a recurrence only from that version on; flips are judged by game days too. Reads with `run_digest.rows`. Tests: `tests/test_suggest_inbox.py` |
| (r10 p1) `lua/probes/probe-petitions.lua`; petitions in `lua/ai-bridge-report.lua` (`get_petitions`, `answer_petition`) and `ai-bridge-report-fort.lua` (`petition_orders_bind`, `petitions_screen_busy`); `brain/planner_visitors.py` | DF's petition standing orders reached on Windows by DF's own names and set from the weighing; citizenship declined; the read-only petitions probe (the runner's `probe` job) |
| (item7) `lua/ai-memorials.lua`, `brain/planner_memorials.py`, `tests/test_item7_memorials.py` | memorial slab orders that never end (frequency NONE) taken off, the rest made once, the walking ghosts' first (`prune_memorial_orders`, rule `slabs_orders`); one slab a dead put up; `brain/planner_unseen.py`, `tests/test_item7_unseen.py`: the great dangers below not yet seen (`deep.unseen`), sealed out if they can walk to the dwarves, the seal kept while they live |
| (item8, 0.105.112) `brain/planner_orders.py` `_order_remake_rule`, `brain/planner_welfare.py` `_burial_assign_rule`, `lua/ai-welfare.lua` `entomb_dead`, `tests/test_item8_burial.py` | an AI stone order in one named stone with no job for `order_remake_days` cancelled and made again in any stone (rule `order_remake`); the fort's own dead lying free in reach beside open tombs for `burial_assign_days` given a free tomb each (rule `burial_assign`, action `entomb_dead`) |
| (item4) `brain/planner_prospect.py`, `tests/test_item4_mining.py` | work for idle miners: exploratory mining (rule `prospect`, `mine_ore` with a metal or `GEM`: lua/ai-industry.lua `is_gem`, each_vein's gems) while little waits to dig, by the Mining slider; the vein rule's dig cap (`vein_dig_cap`) and pace (`ore_paced`) by miners and Mining; `planner_descent.by_character` (the Deep mine's crossing past Cavern1) |
| (item5) `brain/planner_paper.py` `sheets_usable`, `sheet_stall`, `_sheet_pile`; `lua/ai-paper.lua` `sheets_held`; `lua/ai-builder-rooms.lua` FEEDERS.ScrewPress, `SHEET_FEEDER`, `holds_sheets`; `tests/test_item5_sheets.py` | paper sheets left in the workshop that made them (DF 53 stores sheets in their own pile group, `sheet`, Quickfort `S`; none of the AI's piles took them): the report's `paper.sheets_in_shops`/`sheets_shop`/`sheet_piles`, a sheet pile beside the shop (rule `paper_pile`, action `feeder_pile`), make_quire sized by the reachable sheets, the stuck-order cancel saying why |
| (0.109.4) `lua/ai-paper.lua` `copying`, `brain/planner_scribe.py` | The library's `copying` in the locations report: DF's own copy orders (`scribeinfo.scribejobs`), where their originals are, what scribes and scholars do now; one note when orders stand open a season (`copy_orders_note_on`) |
| (item5) `brain/planner_artifacts.py` `note_display_tries`, `display_held`; `lua/ai-artifacts.lua` `pending_job`, `note_try`, `why_not`; `tests/test_item5_artifact_repeat.py` | an artifact given a put-on-display job again and again (C, 30 Nov: 44 an hour, each ok, each job gone): no second job while one waits (ok, `already`), each job remembered by item (`tries`), the report's `why_not`/`why`/`display` and `read_at`; a later report with the artifact still loose and no job waiting books "done, nothing changed" in the attempt ledger, 3 in a row hold the pair a game day (an hour real at least), then a season, said once |
| (item7, reset round) `brain/planner_attempts.py` `_ledger_prune`, `ledger_open`, `ledger_bytes`; `brain/report_keep.py` `read_full`, `kept_ages`, `mark_ages`, `critical_due`, `KEPT_CRITICAL`; `brain/read_guard.py` `RULE_READS`, `rule_sections`, `kept_stale`; `tests/test_item7_ledger_bound.py`, `test_item7_kept_report.py`, `test_item7_military_hold.py` | the 27 Nov builders' risks: the attempt ledger bounded by design (`LEDGER_BYTES` 6000, `LEDGER_KEEP` 24, strings capped, a rule's settled records `LEDGER_RULE_SETTLED` 4; settled before open, oldest first); each kept section's read time and age (perf.kept_age), the time-critical ones asked again in the next pulse past one game hour / 3 real minutes and held as stale (steps naming ids or tiles); a multi-rule guarded function (`_military_rules`) holds only the rules whose own sections failed |
| `lua/ai-labor.lua` | Who does what: miners, woodcutters, plant gatherers, fishers, farmers through the game's work details; shrubs marked for gathering; water to fish in |
| `lua/ai-reports.lua` | Turns game announcements into events (moods, tantrums, sieges...) |
| `lua/ai-overseer-settings.lua`, `gui/ai-overseer.lua` (+ `gui/ai-overseer-rules`: Rules and Army tabs; `gui/ai-overseer-culture`: Needs you, Culture, Camera tabs) | Sliders, Rules tab, Needs you tab |
| `lua/ai-status.lua`, `ai-overlay.lua` | Status and the on-screen overlay |
| `brain/overseer.py` | The main loop, modes (Advisor, Co-pilot, Autopilot), Needs you list |
| `brain/planner.py` | `plan()`, `note_cycle()`, `select()`, `record()`; re-exports every rule module |
| `brain/planner_core.py`, `planner_config.py` | Memory, proposals, the holds and back-offs; `PLANNER_CONFIG` (every tuning number) |
| `brain/planner_*.py` | the rules by theme: building, wells, growth, society, moods, visitors, health, locations, industry, farms, labor, trade, orders, military, gates, army, threats, water, world, care |
| `brain/util.py`, `brain/tools/` | `load_json`, ticks, `folder_lock`; one-off scripts (`try_actions`, `try_building`, `token_test`, `probe_title`) |
| `brain/scorecard.py` | the slider scorecard (`--every 2y`, run stamps, the health table) |
| `brain/culture.py` | Fort personality: hall style, stone palette, gate style, memorials |
| `brain/leanings.py`, `temperament.py` | The fort's own and the site's leanings, history pushes (0.95); each slider's effects in words, the window's "Now:" line (0.94) |
| `brain/strategist.py`, `tokens.py` | The optional AI strategist and its token budget |
| `brain/ai_window.py` | (R29 W9) `logs/ai-window.json`: the strategist on for one fort folder for a span of game time (one year), its own caps, the spend by season (`ai-window.state.json`; `python brain/ai_window.py` prints it) |
| `brain/weights.py`, `choices.json`, `quirks.py` | The weights engine, its data, and earned quirks |
| `brain/learning.py`, `calibrate.py`, `outcomes.py` | Learning from the player, self-tuned targets, the outcome log |
| `brain/memstore.py` | The six kinds of memory: save keys, schema versions and migrations, logs per fort, size budgets |
| (FB round, 29 Nov) `brain/planner_beast_posture` | a forgotten beast: no melee in its line (cuts kept inside, melee only at clear odds), crossbows at a choke ahead of it, the melee squads to the shelter, no shelter on its levels |
| `brain/timeline.py`, `atlas.py`, `chronicle.py` | Daily numbers with seasons and years; the survey, registry, entrances and located events; the fort's story |
| `brain/masterplan.py`, `phases.py` | The master plan (spine, districts, names, placement hints); the fort's phases of life |
| `brain/digest.py` | Compact fort summary; lists required report sections |
| `brain/selftest.py`, `scenario.py`, `replay.py`, `metrics.py` | In-game checks and test runs |
| `brain/health_check.py` | The unattended run's check: loops, refusals, churn, standing Needs you, FPS, housekeeping |
| (0.109 stairsite) `lua/ai-builder-stairsite.lua`, `brain/stairsite.py`, `f_stairsite` | where the first staircase goes: the whole embark surveyed in slices, each place scored on what the fort wants (sliders, quirks, charter), one of the good ones drawn by the founding's own seed (`ai-overseer/found_seed`); `stair_facts()` gives the chosen place (gate, hill, road...) to other parts; `stairsite_on`, `stairsite_seed`. Tests and pictures: `tests/test_109_stairsite.py [--draw folder]` |
| (0.109 u1) `lua/ai-grandplan.lua`, `lua/ai-builder-grandplan.lua`, `lua/ai-grandplan-marks.lua`, `lua/ai-feat-grandplan.lua`, `brain/planner_grandplan.py`, `f_grandplan` | a fort composed whole on one staircase, from independent choices (seed, charter, rock), handed out room by room to `start_project{grand}` and saved in `ai-overseer/grandplan`; its voids cut a ring at a time (`grand_plan` step void); `grandplan_on` (False), `grandplan_min_citizens`, `grandplan_seed`. The marks only refuse likeness. `docs/study-architecture.md`; pictures: `tools/draw_grandplans.py` |
| (0.109 u4) `brain/nature.py`, `lua/ai-cavern-garden.lua`, `tools/study_ground.py`, `tests/ground_world.py`; `docs/study-site.md` | the volcano, river or cliff by the stair: a name, one hall facing it, a lead for the charter; what closing a cavern part would take (reads only); the ground under a study export with the works taken off; the survey on that real ground |
| (0.109 v3-sixforts) `brain/fort_seed.py`, `tools/six_forts.py`, `tools/fort_differences.py` | a fort's own seed by folder, port and run; six folders made ready to differ (or twins); what differs between forts, as a page and a picture |
| (0.109.2) `brain/planner_siege_spot.py` (the siege workshop's and the lure archers' entrance), `brain/planner_gate_fails.py` (gate refusals follow the opening's tile), `brain/planner_cistern_wait.py` (+ the cistern's relink, `cistern_shut_now`) | small rules kept out of the pinned modules |
| (0.109.5) `tools/merge_up.py` | After branches are merged: renew what every merge moves, show what changed, and check what merges break |
| (0.109.5) `tools/ruler_menu.py` | The ruler's menu over saved reports: what a fort would be offered, and how often there is a real choice |
| (0.109.5) `tools/release_prep.py` | One command for a new version: the number, the bench page, the night's page, the changelog, then merge_up |
| (0.110.0) `brain/effect_ledger.py` | (0.110) The effect ledger: did what was ordered also happen? |
| (0.110.0) `brain/effects/<lane>_<package>.py` | one file per package: its switch, what must be seen after each of its actions, what is measured, when it is done |
| (0.110.0) `brain/morning_read.py` | (0.110) What a run left on the disk, read for the morning report (morning_report.py) |
| (0.110.0) `brain/morning_report.py` | (0.110) The morning report: what one night showed, on one page, the worst first |
| (0.110.0) `tools/morning.py` | The morning report (0.110): one page over any run folders, the worst first |
| (0.110.0) `tools/switch_sets.py` | Which fort plays without which packages (0.110), so that one night with many packages still tells which did what |
| (0.110.0) `brain/features/f_crafts.py` | (0.110) Porcelain, toys, dyed cloth: brain/planner_crafts.py, lua/ai-feat-crafts.lua |
| (0.110.0) `brain/features/f_defence.py` | (0.110) The defence's own works and its audit (brain/planner_defence.py, brain/planner_defence_audit.py |
| (0.110.0) `brain/features/f_health.py` | Feature `health` (0.110): bodies gone before they smell (2.4), the moods' rare goods put by and the patients judged by their thirst (1.12), the bleeding first and the wait for a bed measured (2.9), the care for needs judged by its ... |
| (0.110.0) `brain/features/f_mandates.py` | (0.110, 4.1) A noble's mandates followed to their end (brain/planner_mandates.py) |
| (0.110.0) `brain/features/f_seal.py` | (0.110, 2.3) seal: walls at the cavern seal's doors, and whether it holds (planner_seal_proof.py |
| (0.110.0) `brain/features/f_showhalls.py` | (0.110 6.3) Halls worth visiting (lua/ai-feat-showhalls.lua) |
| (0.110.0) `brain/features/f_showpieces.py` | (0.110 9.1) Showpieces: a landmark begun in time and built to its end, renewal that completes (lua/ai-feat-showpieces.lua) |
| (0.110.0) `brain/features/f_stores.py` | (0.110) Fields by need, the table, clothes, bins, the herd's grass |
| (0.110.0) `brain/features/f_tradewide.py` | (0.110, 4.2) Trade that matters (brain/planner_trade_wide.py) |
| (0.110.0) `brain/features/f_water.py` | (0.110) Water that stays: brain/planner_lake_cistern.py (the reserve), planner_shaft_reach.py (the shaft's hatch by reach), planner_well_truth.py (a well is one that gives water), planner_water_said.py (a fact of the map said once) |
| (0.110.0) `brain/features/f_zoo.py` | (0.110) A training ground, and beasts on show |
| (0.110.0) `brain/fort_people.py` | (0.110, 1.13) The fort's people, those out on a mission too |
| (0.110.0) `brain/night_drill.py` | (0.110, 2.11) Crash drills: in a long run on a copy (brain/night_long.py), five things go wrong on purpose, one after another, and each time the fort must be back in play within ten minutes with nobody's hand on it |
| (0.110.0) `brain/night_guard.py` | (0.110, 1.5) Never a lost night: what the keeper itself keeps an eye on |
| (0.110.0) `brain/night_long.py` | (0.110, 1.3) One long run of the night queue |
| (0.110.0) `brain/night_saves.py` | (0.110, 1.3) The saves of the night queue |
| (0.110.0) `brain/planner_army_size.py` | planner_army_size (0.110, 1.8): an army the fort can afford |
| (0.110.0) `brain/planner_care_effect.py` | (0.110 6.1) The care for needs, judged by the need itself |
| (0.110.0) `brain/planner_crafts.py` | (0.110, 9.3) Crafts the fort never tried |
| (0.110.0) `brain/planner_defence.py` | (0.110 5.2-5.5) The defence's own works: a refuge that holds, a second line behind every way in, the archers' room, a bolt thrower, and a wall opened from outside answered and closed |
| (0.110.0) `brain/planner_defence_audit.py` | (0.110 3.8) What of the defence was ordered and what stands |
| (0.110.0) `brain/planner_errands.py` | (0.110) The squads' trips taken in turn, and the errands beyond pillage |
| (0.110.0) `brain/planner_lake_cistern.py` | (0.110 2.1) Water that stays: the reserve, a sealed cistern beside the cavern lake with a well of its own over it (lua/ai-lake-cistern.lua |
| (0.110.0) `brain/planner_mandates.py` | (0.110, 4.1) A noble's mandate followed to its end |
| (0.110.0) `brain/planner_missions_base.py` | (0.110, split out of planner_missions) The missions' goals and words, the reserve that stays home, the squads free to go, and what of the danger could not be read |
| (0.110.0) `brain/planner_missions_follow.py` | (0.110, split out of planner_missions) Each mission followed out and home |
| (0.110.0) `brain/planner_missions_stops.py` | (0.110, split out of planner_missions) The World-screen sender's stopped runs |
| (0.110.0) `brain/planner_missions_way.py` | (0.110, split out of planner_missions) A mission's setting out |
| (0.110.0) `brain/planner_one_were.py` | planner_one_were (0.110, 2.2): the rock vault is the fort's one were system |
| (0.110.0) `brain/planner_order_hands.py` | No more luxury than there are hands (0.110, 3.3 first part) |
| (0.110.0) `brain/planner_order_life.py` | Orders that end (0.110, 3.1): each of the AI's orders from placed to ended, in one book |
| (0.110.0) `brain/planner_seal_proof.py` | planner_seal_proof (0.110, 2.3): the cavern seal by what it holds, not by what was ordered |
| (0.110.0) `brain/planner_shaft_reach.py` | (0.110 2.1) A cavern well's hatch judged by whether a beast can be there before it is shut (lua/ai-shaft-reach.lua |
| (0.110.0) `brain/planner_squad_arms.py` | planner_squad_arms (0.110, 7.4): squads with weapons of their own |
| (0.110.0) `brain/planner_squads_train.py` | planner_squads_train (0.110, 1.7): every squad trains |
| (0.110.0) `brain/planner_stock_word.py` | The game's word on stock (0.110, 1.10): a heap DF refuses is no stock |
| (0.110.0) `brain/planner_stores.py` | (0.110) What the fort keeps: fields, the table, clothes on backs, bins, the herd's grass |
| (0.110.0) `brain/planner_trade_wide.py` | (0.110, 4.2) Trade that matters: bigger wants, the goods the agreements pay for, and the civilisations' feelings read and answered |
| (0.110.0) `brain/planner_water_said.py` | (0.110 water) A fact of the map is said once, not each time its turn comes round |
| (0.110.0) `brain/planner_well_truth.py` | (0.110 1.13) One truth for "a well": it gives water, it isn't only built |
| (0.110.0) `brain/planner_zoo.py` | (0.110, 9.4) Animals trained and shown. |
| (0.110.0) `brain/ruler_honest.py` | The ruler's word held against the game (0.110, packages 2.8 and 4.7) |
| (0.110.0) `brain/ruler_stance.py` | Three stances with weight (0.110, package 7.4) |
| (0.110.0) `brain/saga_tales.py` | A saga worth reading (0.110, 4.5): the season's tale and the year's chapter |
| (0.110.0) `brain/scenario_dangers.py` | (0.110) Six more dangers for the bench (merged into scenario_defs, as scenario_rules is |
| (0.110.0) `brain/scenario_gauntlet.py` | (0.110, package 2.5) The gauntlet: nineteen dangers and two crash drills one after another in ONE game, one start, nobody at the keyboard (brain/scenario_long.py has the game, the quiet between two, the saves, the command line) |
| (0.110.0) `brain/scenario_ground.py` | (0.110, package 5.1) The siege proving ground |
| (0.110.0) `brain/scenario_long.py` | (0.110) One long game of the scenario bench |
| (0.110.0) `lua/ai-army.lua` | ai-army (0.110, packages 1.7, 1.8 and 7.4) |
| (0.110.0) `lua/ai-barony.lua` | ai-barony (0.110, 4.1): the barony taken, and its holder chosen, when the liaison offers one |
| (0.110.0) `lua/ai-bodies.lua` | ai-bodies (0.110 2.4): the dead that lie about the fort and what is marked for the dump, seen to the day they lie there and not when they smell |
| (0.110.0) `lua/ai-camera-taste.lua` | ai-camera-taste (0.110, 4.7): what ai-camera shows when it has a choice |
| (0.110.0) `lua/ai-defence-audit.lua` | ai-defence-audit (0.110 3.8): what of the defence can really be got to |
| (0.110.0) `lua/ai-defence-breach.lua` | ai-defence-breach (0.110 5.5): a wall opened from outside while invaders are about, found and closed after |
| (0.110.0) `lua/ai-defence-plans.lua` | ai-defence-plans (0.110): where the defence's own works go, and what each is made of |
| (0.110.0) `lua/ai-defence-works.lua` | ai-defence-works (0.110): the defence's own works, built one small step at a time and each judged by the MAP, not by what was asked |
| (0.110.0) `lua/ai-depot-spot.lua` | ai-depot-spot (0.110, 4.2): why the game won't place the trade depot in its dug hall, and what is done about it |
| (0.110.0) `lua/ai-feat-crafts.lua` | ai-feat-crafts (0.110, 9.3): what the kiln can fire, and what the new crafts have made |
| (0.110.0) `lua/ai-feat-defence.lua` | ai-feat-defence (0.110): the defence's own works, as the brain asks for them (brain/planner_defence.py) |
| (0.110.0) `lua/ai-feat-health.lua` | ai-feat-health (0.110): the bodies about the fort (ai-bodies), the wounded's wait for a bed (ai-wounded) and what is put by for a strange mood (ai-mood-keep), plugged into the bridge |
| (0.110.0) `lua/ai-feat-ruler-stance.lua` | ai-feat-ruler-stance (0.110 7.4): the benches of the ruler's season |
| (0.110.0) `lua/ai-feat-seal.lua` | ai-feat-seal (0.110, 2.3): what the cavern seal holds by, and whether it holds |
| (0.110.0) `lua/ai-feat-showhalls.lua` | ai-feat-showhalls (0.110 6.3, brain/features/f_showhalls.py) |
| (0.110.0) `lua/ai-feat-showpieces.lua` | ai-feat-showpieces (0.110 9.1, brain/features/f_showpieces.py) |
| (0.110.0) `lua/ai-feat-stores.lua` | ai-feat-stores (0.110): the season's fields, clothes under the armour, a pile for the bins, and the grazers no grass was found for |
| (0.110.0) `lua/ai-feat-water.lua` | (0.110 2.1) The fort's water that stays: the sealed cistern beside a cavern lake (lua/ai-lake-cistern.lua) |
| (0.110.0) `lua/ai-feat-zoo.lua` | ai-feat-zoo (0.110, 9.4): a training ground for the animal trainers, training orders for animals long gone taken off the list, and a caged wild beast put on show in a hall |
| (0.110.0) `lua/ai-lake-cistern.lua` | (0.110 2.1) The reserve: a sealed cistern beside the cavern lake, under its own well |
| (0.110.0) `lua/ai-leash.lua` | ai-leash (0.110, split from ai-feat-arrivals) |
| (0.110.0) `lua/ai-mandates.lua` | ai-mandates (0.110, 4.1): the work orders a noble's mandate may ask for that the AI had no recipe for |
| (0.110.0) `lua/ai-mission-send-errands.lua` | ai-mission-send-errands (0.110): a citizen rescued and an artifact recovered, from DF's own lists of them |
| (0.110.0) `lua/ai-mood-keep.lua` | ai-mood-keep (0.110 1.12): what no fort can make in time, put by for the next strange mood |
| (0.110.0) `lua/ai-scenario-dangers.lua` | ai-scenario-dangers (0.110, packages 2.5 and 5.1) |
| (0.110.0) `lua/ai-scenario-how.lua` | ai-scenario-how (0.110, packages 2.5 and 5.1) |
| (0.110.0) `lua/ai-shaft-reach.lua` | (0.110 2.1) A cavern well's shaft judged by reach |
| (0.110.0) `lua/ai-stock-word.lua` | ai-stock-word (0.110): what lies in the fort by kind, so that a heap DF refuses can be left out and the next one tried |
| (0.110.0) `lua/ai-unit-kinds.lua` | ai-unit-kinds (0.110, 2.7): who is on the map, by kind, for the report's perf section (one row a game day in perf.jsonl) |
| (0.110.0) `lua/ai-wounded.lua` | ai-wounded (0.110 2.9): how long the wounded lie before they are in a hospital bed, and the bleeding first |
| (0.110.0) `tools/night_queue.py` | (0.110, 1.3) The night queue: one start in the evening, several games at work, everything closed in the morning |
| (0.110.0) `tools/probes/probe-encrust.lua` | does gem setting work, and what does its order look like? READ ONLY |
| (0.110.0) `tools/probes/probe-refused-heaps.lua` | why DF turns down stone, ore and gems that are on the books |
| (0.110.0) `tools/probes/probe-rot-haul.lua` | probe-rot-haul (0.110 2.4): why what is marked for the dump is not carried there |
| (0.110.0) `tools/probes/stores-trousers.lua` | (0.110 stores) Read only, changes nothing |
| (0.110.0) `tools/starting_points.py` | (0.110, 1.3) Starting points: saves of several ages kept whole, for the night queue ("save" |
| (0.110.0) `tools/works_dry.py` | (0.110 release 8, without the game) Every water and magma work planned by the AI's own Lua on maps read out of saves |
| (0.110.0) `brain/dig_owner.py` | (0.110 1.9) One owner of a dig that stands still (the switch |
| (0.110.0) `brain/features/f_dig_crew.py` | (0.110 1.9) A digging crew: 2 to 6 dwarves whose only work is the digging (lua/ai-feat-dig_crew.lua) |
| (0.110.0) `brain/features/f_finished.py` | (0.110 3.4) Finished means finished (lua/ai-feat-finished.lua) |
| (0.110.0) `brain/scenario_caverns.py` | (0.110 5.8, 5.9) The caverns on the bench (merged into scenario_defs, as scenario_beast is) |
| (0.110.0) `lua/ai-cavern-open.lua` | (0.110 5.8) The cavern way opened for good |
| (0.110.0) `lua/ai-cavern-site.lua` | (0.110 5.8, split from ai-cavern-way) Where the cavern way fits |
| (0.110.0) `lua/ai-feat-dig_crew.lua` | ai-feat-dig_crew (0.110 1.9, brain/features/f_dig_crew.py) |
| (0.110.0) `lua/ai-feat-finished.lua` | ai-feat-finished (0.110 3.4, brain/features/f_finished.py) |
| (0.110.0) `brain/features/f_court.py` | (0.110 6.5) A royal court: the rooms of the monarch, the duke, the count and the baron brought to the worth their office asks, one room after the other, with the finest statues the fort can make (lua/ai-feat-court.lua) |
| (0.110.0) `brain/features/f_mansions.py` | (0.110 9.2) Joined rooms (lua/ai-feat-mansions.lua) |
| (0.110.0) `brain/planner_off_duty.py` | planner_off_duty (0.110, for 6.2): one answer to "who is off duty, since when, by whom, and who may go" |
| (0.110.0) `brain/planner_petitions.py` | (0.110, 4.4) One modest guildhall for a trade that keeps asking, a "no" that is remembered, and the open fort (off) |
| (0.110.0) `brain/planner_wells_layers.py` | (0.110 2.1) A second cavern well into ANOTHER cavern layer |
| (0.110.0) `lua/ai-feat-court.lua` | ai-feat-court (0.110 6.5, brain/features/f_court.py) |
| (0.110.0) `lua/ai-feat-mansions.lua` | ai-feat-mansions (0.110 9.2, brain/features/f_mansions.py) |
| (0.110.0) `brain/features/f_floors_last.py` | (0.110 6.4) Floors that last (brain/masterplan_floors.py, lua/ai-builder-floors.lua `lasting`) |
| (0.110.0) `brain/features/f_idle.py` | Feature `idle` (0.110 3.10): the pairs of rules that undo each other wait out a gap (planner_flips.py), and a rule that stays silent while its occasion is there is named (planner_waits.py |
| (0.110.0) `brain/features/f_works_finish.py` | (0.110 3.5) Works that finish (lua/ai-feat-works_finish.lua) |
| (0.110.0) `brain/planner_flips.py` | (0.110 3.10) The pairs of rules that undo each other |
| (0.110.0) `brain/planner_health_switch.py` | (0.110) The health package's switches as the base rules read them |
| (0.110.0) `brain/planner_waits.py` | (0.110 3.10) The rules that never acted in the night runs of 24 Dec 2026 (207 of 526), and what each waits for |
| (0.110.0) `lua/ai-action-book.lua` | ai-action-book (0.110 4.8, the honest bridge) |
| (0.110.0) `lua/ai-feat-idle.lua` | ai-feat-idle (0.110 4.8, brain/features/f_idle.py) |
| (0.110.0) `lua/ai-feat-works_finish.lua` | ai-feat-works_finish (0.110 3.5, brain/features/f_works_finish.py) |
| (0.110.0) `lua/ai-siege-wild.lua` | a wild animal near the dwarves: is it at grips with one, does it only defend itself, is it wildlife at all, where can a squad stand against one that flies |
| (0.110.0) `tools/probes/stores-shops.lua` | Read-only. Why do finished things lie in the workshops (run200 |
| (0.110.0) `brain/planner_armoury.py` | From ore to worn piece (0.110, 3.2): one ledger for every piece the soldiers lack, and what it waits for |
| (0.110.0) `brain/planner_bench_crew.py` | Fixed hands at the benches, and soldiers' turns at them (0.110, 3.3 second part |
| (0.110.0) `lua/ai-feat-bench_crew.lua` | ai-feat-bench_crew (0.110 3.3, brain/planner_bench_crew.py) |
| (0.110.0) `lua/ai-spare-melt.lua` | ai-spare-melt (0.110 3.2, brain/planner_armoury.py) |
| (0.110.0) `brain/planner_cavern_choke.py` | (0.110 5.9) Crossbows at the cavern way's choke (lua/ai-choke.lua has the drawing) |
| (0.110.0) `brain/planner_cavern_wood.py` | (0.110 5.8) Cavern wood fetched while the way stands open for silk |
| (0.110.0) `lua/ai-choke.lua` | ai-choke (0.110 5.9): crossbows at the cavern way's choke |
| (0.110.0) `brain/ruler_offers.py` | Two more kinds on the ruler's menu, of what the forts have been seen to finish by themselves (0.110, package 8.6) |
| (0.110.0) `tools/death_cases.py` | (0.110, 2.6) Every death a test: the citizens' deaths of a night's journals as cases, each staged again on a real report |
| (0.110.0) `tools/replay_answers.py` | (0.110, 2.6) A replay that answers back: which rules go on ordering what never happens, or is undone again |
| (0.110.0) `brain/planner_slider_shows.py` | Sliders that showed little or nothing in a grown fort (0.110, 7.2) |
| (0.110.0) `tools/slider_replay.py` | What each slider changes in saved reports (0.110, 7.2) |
| (0.110.0) `brain/way_back.py` | Before an older version's files go back into this fort's folder |
| (0.110.0) `lua/ai-feat-way_back.lua` | ai-feat-way_back (0.110, docs/overnight.md "Back to 0.109.3") |
| (0.110.0) `brain/features/f_taverns.py` | (0.110) Who may come into the taverns, and one more dug for visitors |
| (0.110.0) `brain/planner_taverns.py` | (0.110) Who may come into the taverns: the one owner of the fort's doors wherever the Rules line "Taverns" says other than private, and the second tavern, dug for visitors |
| (0.110.0) `lua/ai-feat-taverns.lua` | ai-feat-taverns (0.110): one more tavern for visitors, by the way in, beside the fort's own |
| (0.110.0) `tools/probe_copies.py` | (0.110) The read-only probes (tools/probes/*.lua) on copies of the forts |
| (0.111) `brain/late_years.py` | What an old fort becomes (0.111, 7.3): quirks and ages of years 5 to 12 |
| (0.111) `brain/planner_gear_flasks.py` | planner_gear_flasks (0.111): a flask made is a flask carried, and no squad changes its barracks in an alarm |
| (0.111) `brain/planner_infection.py` | (0.111, 2.9) An old infection: does it grow, or does it stand still? |
| (0.111) `brain/planner_slider_deeds.py` | The upper ends of five sliders in a grown fort (0.111, 7.2) |
| (0.111) `brain/planner_stress_years.py` | (0.111, 10.1) The few who stay unhappy for years |
| (0.111) `brain/planner_wells_parts.py` | (0.111 reserve) What a new well really still lacks |
| (0.111) `lua/ai-lake-cistern-seal.lua` | (0.111) The reserve's last steps: once it is full, the way to the lake walled up from the inside |
| (0.111) `lua/ai-minds-why.lua` | ai-minds-why (0.111, 10.1): what keeps the few unhappy for years |
| (0.111) `brain/planner_missions_party.py` | (0.111 muster) Which of the squads free to go do go on a mission |
| (0.111) `brain/planner_muster_gate.py` | (0.111 muster) What comes before the fight |
| (0.111) `lua/ai-muster-call.lua` | ai-muster-call (0.111 muster): no soldier meets the enemy alone |
| (0.111) `brain/planner_glass.py` | (0.111 magma, 8.5) Glass and obsidian, on the maps that hold them |
| (0.111) `brain/planner_stone_way.py` | A passage to stone, ore and gems in a cut-off pocket of the fort (0.111) |
| (0.111) `lua/ai-cavern-apart.lua` | (0.111 5.8) Is a great beast below parted by rock from the cavern the AI's way leads to? |
| (0.111) `lua/ai-court-rooms.lua` | ai-court-rooms (0.111 6.5, for lua/ai-feat-court.lua) |
| (0.111) `lua/ai-scenario-hurry.lua` | (0.111 5.8, 5.9) The bench's hurry: the cavern scenes staged in minutes instead of a season |
| (0.111) `lua/ai-stone-way.lua` | ai-stone-way (0.111): a short passage to a pocket of the fort's own diggings that nobody can walk to any more, when boulders and rough gems lie in it |
| (0.111) `brain/ruler_dry.py` | The ruler's dry night (0.111, package 4.6) |
| (0.111) `brain/cycle_calls.py` | (0.111, 2.7) A cycle's steps to the game in few calls |
| (0.111) `brain/features/f_reuse.py` | (0.111 6.4) Empty rooms are used again before new rock is dug (lua/ai-feat-reuse.lua) |
| (0.111) `brain/planner_guests.py` | (0.111, packages 2.10 and 4.4) The guests of an open fort, counted wherever the fort's stores, guard and doors are sized |
| (0.111) `brain/planner_loop_rests.py` | (0.111) The same thing asked again while nothing came of it |
| (0.111) `brain/planner_refuse_again.py` | planner_refuse_again (0.111): a standing order of the AI's that an older save took back |
| (0.111) `brain/planner_study.py` | (0.111, package 6.1/P7) A library that writes |
| (0.111) `brain/scenario_scenes.py` | (0.111, package 2.5) The cheapest staged scene for each thing no game has shown (docs/unseen.md is the list |
| (0.111) `brain/scenario_switches.py` | (0.111) When is a switch on for one run? The bench's own answer |
| (0.111) `brain/scenario_wayback.py` | (0.111, package 1.5 of the release rules |
| (0.111) `lua/ai-feat-reuse.lua` | ai-feat-reuse (0.111 6.4, brain/features/f_reuse.py) |
| (0.111) `lua/ai-scenario-scenes.lua` | ai-scenario-scenes (0.111, package 2.5): scenes for what no game has shown yet (brain/scenario_scenes.py |
| (0.111) `lua/ai-society-study.lua` | ai-society-study (0.111): the library's scholars given time to write |
| (0.111) `tools/night_rehearsal.py` | (0.111, packages 1.3 and 1.5) A rehearsal of the night |
| (0.111) `brain/features/f_bees.py` | (0.111) Hives, honey, wax and mead: brain/planner_bees.py, lua/ai-feat-bees.lua |
| (0.111) `brain/features/f_cartline.py` | (0.111) One minecart line for deep stone |
| (0.111) `brain/features/f_potash.py` | (0.111) A small field fertilized with potash |
| (0.111) `brain/planner_bees.py` | (0.111, 9.3) Bees: two hives by the way in, honey, wax and mead |
| (0.111) `brain/planner_cartline.py` | (0.111, 9.5) One minecart line that brings stone up from a deep level to the masons |
| (0.111) `brain/planner_potash.py` | (0.111, 9.3) Potash: ash from spare wood, potash from ash, and one small field fertilized with it |
| (0.111) `lua/ai-cartline-plan.lua` | ai-cartline-plan (0.111, 9.5): the course of one minecart line from a deep level up to a stone pile, on a map given as two tests, so that it is tried on a drawn map |
| (0.111) `lua/ai-feat-bees.lua` | ai-feat-bees (0.111, 9.3): a hive or two by the way in, their colonies, honey, wax and mead |
| (0.111) `lua/ai-feat-cartline.lua` | ai-feat-cartline (0.111, 9.5): one minecart line that brings stone up from a deep level |
| (0.111) `lua/ai-feat-potash.lua` | ai-feat-potash (0.111, 9.3): one small field fertilized with potash |
| (0.111) `brain/features/f_agreements.py` | (0.111, 4.2) What the liaison is asked to bring (brain/planner_agreements.py) |
| (0.111) `brain/features/f_heirs.py` | (0.111, 4.3) Another taught before the last master is gone (brain/planner_heirs.py) |
| (0.111) `brain/features/f_homeland.py` | (0.111, 4.3) A fort whose own civilisation is gone or silent (brain/planner_homeland.py) |
| (0.111) `brain/features/f_peoples.py` | (0.111, 4.2 and 4.3) The peoples whose caravans could come (brain/planner_peoples.py) |
| (0.111) `brain/planner_agreements.py` | (0.111, 4.2) What the liaison is asked to bring |
| (0.111) `brain/planner_heirs.py` | (0.111, 4.3) Another taught before the last master is gone (lua/ai-feat-world.lua, section `heirs`) |
| (0.111) `brain/planner_homeland.py` | (0.111, 4.3) A fort whose own civilisation is gone, or no longer sends anybody (lua/ai-feat-world.lua, `homeland`) |
| (0.111) `brain/planner_peoples.py` | (0.111, 4.2 and 4.3) The peoples whose caravans could come |
| (0.111) `lua/ai-agreements.lua` | ai-agreements (0.111, 4.2): on the liaison's Requests screen, which metals and which stones |
| (0.111) `lua/ai-feat-world.lua` | ai-feat-world (0.111): who could follow the fort's last masters, and whether anybody is left at home |
| (0.111) `brain/features/f_lurkers.py` | (0.111) Thieves in sight and vampires sent away |
| (0.111) `brain/new_version.py` | (0.111, 10.4) A new Dwarf Fortress or DFHack, tried on a COPY of a game before a fort uses it |
| (0.111) `brain/planner_lurkers.py` | (0.111) A thief in sight answered by enough of the right soldiers, for a time |
| (0.111) `brain/scenario_defence.py` | (0.111) The refuge and the second line played for the first time (merged into scenario_defs, as scenario_beast is) |
| (0.111) `brain/scenario_works.py` | (0.111, package 8.1) The works bench: a water or magma work on a copy of a save, from its plan to its end, and a leak forced while its gate stands open (the game's side |
| (0.111) `brain/setup_check.py` | (0.111, 10.5) Is everything in place? What is still missing, in plain words, one thing to do after the other |
| (0.116) `lua/ai-lying-clear.lua`; `tests/test_116_bridge_lying.py` | ai-lying-clear (0.116): one of ours lying on a gate's drawbridge a danger comes to: woken when asleep; carried in where nothing else shuts that gate (`gates_lying_on`); the refuge's bridge, the cavern way's and the second line's too; never into a cell or a room cut off (`tests/test_116b_gates_lying.py`), nor within 6 tiles of an enemy, nor while the bridge could not rise all the same (`tests/test_116d_bridge_lying.py`); `beside`: who lies beside a bridge holds no raise (`tests/test_116c_barracks_beside.py`) |
| (0.115) `lua/ai-span-safe.lua` | ai-span-safe (0.115): a bridge from the pull until it has moved: a dwarf's waiting pull looked at again, who stands on it; the look before every pull is `bridge_pull_hold` in ai-gates-watch |
| (0.111) `lua/ai-gate-race.lua` | ai-gate-race (0.111): a gate about to be shut while some of the fort's own run for it ahead of the enemy |
| (0.111) `lua/ai-lurkers.lua` | ai-lurkers (0.111): who hides among the dwarves, or creeps up to them |
| (0.111) `lua/ai-scenario-works.lua` | ai-scenario-works (0.111, package 8.1): the works bench |
| (0.111) `lua/ai-waterworks-brook.lua` | ai-waterworks-brook (0.111, 8.1 and 8.2) |
| (0.111) `brain/planner_squad_life.py` | planner_squad_life (0.111; packages 1.7, 6.2, 1.8) |
| (0.111) `lua/ai-soldiers.lua` | ai-soldiers (0.111; packages 1.7, 6.2, 1.8) |
| (0.111) `tools/probes/soldier-work.lua` | soldier-work (0.111): what keeps a soldier from a civil job? READ ONLY, needs nothing but DFHack |
| (0.112) `brain/direct_line.py` | (0.112, 2.7) The game spoken to over DFHack's own port, without starting dfhack-run for every call |
| (0.112) `brain/dress_book.py` | How long a soldier waits to be dressed (0.112, 3.2 |
| (0.112) `brain/features/f_asdug.py` | (0.112 6.4) A bedrooms level is lived in as it is dug (lua/ai-feat-asdug.lua) |
| (0.112) `brain/features/f_trademore.py` | (0.112, 4.2) Clothes bought, goods kept in store to sell, each caravan written down (brain/planner_trade_more.py) |
| (0.112) `brain/planner_dress.py` | The metal a new soldier waits for (0.112, 3.2 |
| (0.112) `brain/planner_gates_stranded.py` | the citizens stranded outside or below brought in (split out of planner_gates_stuck in 0.112, moved unchanged) |
| (0.112) `brain/planner_known.py` | (0.112 4.8) Known before it is asked: what the report's section `known` (lua/ai-feat-idle.lua) says an action would answer, counted by the action's own test |
| (0.112) `brain/planner_level_needed.py` | (0.112) The level the fort needs to live |
| (0.112) `brain/planner_mission_outcomes.py` | (0.112, 4.3 and 4.2) What a mission came to |
| (0.112) `brain/planner_openfort.py` | (0.112, packages 4.4 and 2.10) What the open fort still left lying |
| (0.112) `brain/planner_people_effect.py` | (0.112, 6.1) The care for the unhappy, judged man by man by the stress itself |
| (0.112) `brain/planner_siegecraft.py` | (0.112, 5.5) An army that opens a way of its own |
| (0.112) `brain/planner_squad_names.py` | (0.112, 7.4) Every squad has a name of its own, by the fort's character |
| (0.112) `brain/planner_table.py` | (0.112) What stood between a full store and a glass or a good plate |
| (0.112) `brain/planner_trade_more.py` | (0.112, 4.2) What the caravans of the night of 23-24 Dec left on the table, and every visit written down |
| (0.112) `brain/ruler_page.py` | Three parts of the ruler's morning page (0.112, package 4.6 |
| (0.112) `brain/ruler_ready.py` | Is the ruler's live night ready? (0.112, package 4.6) What ruler_night.before adds to its list |
| (0.112) `brain/saga_news.py` | New kinds of events in the saga (0.112, 4.5) |
| (0.112) `brain/window_words.py` | Words the in-game window can show whole (0.112, 7.5) |
| (0.112) `lua/ai-army-kinds.lua` | ai-army-kinds (0.112, 5.5): who in an army on the map can open a way of their own, and where they are at it |
| (0.112) `lua/ai-berserk-party.lua` | the party that goes to a berserk one as one, the look that starts and ends it, the report |
| (0.112) `lua/ai-bridge-actions-lore.lua` | the actions that keep things in the save |
| (0.112) `lua/ai-bridge-dry.lua` | DRY_OK, the actions whose dry run changes nothing |
| (0.112) `lua/ai-bridge-state.lua` | build_state, the report built section by section |
| (0.112) `lua/ai-builder-farms-crops.lua` | what grows where: the crops' seasons, each plot's crop set, the crops' and farms' reports |
| (0.112) `lua/ai-builder-projects-start.lua` | start_project: a new project's site, its plan laid and its dig ordered |
| (0.112) `lua/ai-cavern-way-build.lua` | build_step: the cavern way's gate, lever and link, one step at a time |
| (0.112) `lua/ai-feat-asdug.lua` | ai-feat-asdug (0.112 6.4, brain/features/f_asdug.py) |
| (0.112) `lua/ai-guests.lua` | ai-guests (0.112, packages 4.4 and 2.10) |
| (0.112) `lua/ai-lake-cistern-step.lua` | the reserve's work, one step at a time, and its report row |
| (0.112) `lua/ai-scenario-people.lua` | the bench's dangers that sit in one citizen |
| (0.112) `lua/ai-society-fill.lua` | fill_shelter: which tiles of the fort the shelter's burrow covers |
| (0.112) `lua/ai-threats-cells.lua` | moon_cell: the werebeast's, the vampire's and the insane one's cells, worked through on each call |
| (0.112) `lua/ai-well-safety-rescue.lua` | the dwarves shut below a well's shaft: a stair planned and dug to them |
| (0.112) `tools/both_sides.py` | (0.112 4.8) Do the brain and the bridge speak of the same things? Read from the source of both, no game |
| (0.112) `tools/caravan_rows.py` | (0.112) Every caravan of a fort's journals as a row |
| (0.112) `tools/dress_ledger.py` | From ore to a dressed soldier, out of a fort's journals |
| (0.112) `tools/fight_odds.py` | (0.112, 5.7) What the squads' odds were worth |
| (0.112) `tools/play_forward.py` | An old fort made of a real report: played on for years without a game (0.112, 3.11 and 10.1) |
| (0.112) `tools/preset_replay.py` | How far two presets part on the same fort (0.112, 7.1) |
| (0.112) `tools/ruler_pairs.py` | Does the live ruler earn its keep? (package 10.3) Pairs of runs from one save, judged by someone who is not told what they are |
| (0.112) `brain/features/f_dryland.py` | (0.112 4.9) A land without open water (brain/planner_dryland.py) |
| (0.112) `brain/planner_dryland.py` | (0.112 4.9) A land without open water. All six forts so far had a pond or a river, so the wells' rules wait for the injured or the parched before they dig in haste, and a cavern nobody has found is opened only when the drink is down to ... |
| (0.112) `lua/ai-waterworks-pump.lua` | ai-waterworks-pump (0.112, 8.3): the pump stack's plan, and its emergency stop |
| (0.112) `brain/planner_breath_post.py` | (0.112) No squad waits at a choke for a beast no melee may face |
| (0.112) `lua/ai-stair-plug.lua` | ai-stair-plug (0.112): the way up out of a cavern under one of the AI's own wells walled inside our own rock |
| (0.113) `brain/overseer_presets.py` | --preset NAME applied once per fort, the fort's run, the switch to the Guided design, logs/rules-request.json (split out of overseer.py; what it uses is looked up there at call time) |
| (0.113) `lua/ai-bridge-actions-stores.lua` | the action handlers for disposal, world cleanup, hauling, the food store, pile links, provisions and artifacts on show (out of ai-bridge-actions-civic) |
| (0.113) `lua/ai-builder-floors-keep.lua` | what a classic level keeps out of while the floors are on: floor_keep_boxes |
| (0.113) `lua/ai-builder-sites-stairwell.lua` | a new stairwell for a district of the master plan: its cells and the search |
| (0.113) `lua/ai-camera-finds.lua` | what is worth a shot (artifacts, new levels, small scenes, legends, the slow changes) and the tour's stops |
| (0.113) `lua/ai-cavern-junctions-walls.lua` | hold_walls: our own cavern-side walls held while a dwarf is beyond them, taken down for one walled out |
| (0.113) `lua/ai-gatewatch-split.lua` | the split watch (a part of ai-feat-gates): an open door or hatch whose two sides must be one walk group; note_report |
| (0.113) `lua/ai-labor-trim.lua` | work details narrowed, widened and trimmed; plants gathered, gathering jobs cancelled |
| (0.113) `lua/ai-overseer-settings-presets.lua` | for_ai (what the AI reads: a new setting's line goes here) and the presets: list, save, load, apply, the War-hold upgrade |
| (0.113) `lua/ai-threats-weather.lua` | evil weather: the clouds, the rain, DF's own list of it, the report section and the event watch |
| (0.113) `lua/ai-waterworks-report.lua` | the works' report: each one's stage and what it waits for, and the refusals (out of ai-waterworks-steps) |
| (0.113) `lua/ai-weres-vaults.lua` | the werebeasts' vaults (a part of ai-feat-weres): a new site, the digging, the wall; the cells' locks watched |
| (0.113) `brain/features/f_freetime.py` | Feature `freetime` (0.113): brain/planner_freetime.py |
| (0.113) `brain/features/f_friends.py` | Feature `friends` (0.113): brain/planner_friends.py |
| (0.113) `brain/features/f_lone_builder.py` | (0.113) One builder called to a building nobody comes to build (lua/ai-feat-lone_builder.lua) |
| (0.113) `brain/features/f_repairs.py` | (0.113) DFHack's own repairs (lua/ai-feat-repairs.lua) |
| (0.113) `brain/planner_beast_strike.py` | (0.113) A beast whose breath, dust or webs bar melee is INSIDE the fort |
| (0.113) `brain/planner_bench_spread.py` | (0.113 hands) The work of one kind spread over its benches |
| (0.113) `brain/planner_bow_range.py` | planner_bow_range (0.113 forums): a crossbow squad trains at its range alone |
| (0.113) `brain/planner_freetime.py` | (0.113) Free time: who lacks it, and a few free days for the soldiers whose month off was a month of work |
| (0.113) `brain/planner_friends.py` | (0.113) Friends, and the captain nobody could send home |
| (0.113) `brain/planner_muster_march.py` | (0.113 armies) The fight outside as one: out together, the other gates kept, the dangerous first |
| (0.113) `brain/planner_wagon_right.py` | (0.113 nobles) May wagons come to this fort at all? |
| (0.113) `brain/scenario_found.py` | (0.113) The bench's scene `found`: a fort of seven from its first day to its first spring |
| (0.113) `lua/ai-feat-freetime.lua` | ai-feat-freetime (0.113): what keeps the dwarves busy, and a few days free of work for the soldiers whose squad rests |
| (0.113) `lua/ai-feat-friends.lua` | ai-feat-friends (0.113): who meets friends, the recreation burrow filled by who knows whom, a miserable captain relieved |
| (0.113) `lua/ai-feat-lone_builder.lua` | ai-feat-lone_builder (0.113, brain/features/f_lone_builder.py) |
| (0.113) `lua/ai-feat-repairs.lua` | ai-feat-repairs (0.113, brain/features/f_repairs.py) |
| (0.113) `lua/ai-muster-march.lua` | ai-muster-march (0.113 armies): the squads sent at an enemy outside go out as one, and stay one |
| (0.115) `lua/ai-far-rescue.lua`, `brain/planner_far_rescue.py`, `tests/test_115_lostfar_rescue.py`, `tests/test_115_round2_rescue.py` | somebody lost on a cavern's floor far from any well let up through a lock of two barriers (caverns_far_rescue_on, on trial); a mission's travellers down there said as travellers |
| (0.113) `lua/ai-stair-cut.lua` | ai-stair-cut (0.113): the stairs beside one of the AI's own cavern wells shut at their TOP, in the fort |
| (0.113) `tools/beast_inside_sim.py` | (0.113) A small sum, not a game: a beast whose breath kills is inside the fort |
| (0.113) `tools/cavern_doors.py` | (0.113) Every way from a cavern into a fort, read from its saved reports |
| (0.113) `tools/first_years.py` | A fort of seven played for two years without a game (0.113) |
| (0.113) `brain/scenario_hatch.py` | (0.113) Does a locked hatch hold against a beast that comes from below? (merged into scenario_defs, as scenario_scenes is |
| (0.113) `lua/ai-cavern-lids.lua` | ai-cavern-lids (0.113): may a beast below break this hatch, door, grate or these bars? One answer for every file |
| (0.113) `lua/ai-scenario-hatch.lua` | ai-scenario-hatch (0.113): does a locked hatch hold against a beast that comes from below? (brain/scenario_hatch.py |
| (0.115) `brain/scenario_staging.py` | (0.115) The staging check: may these scenes be staged on the save that is loaded, asked before any is played |
| (0.115) `lua/ai-scenario-reach.lua` | ai-scenario-reach (0.115): can a danger that stands on no walk area (deep water, the air) get into the fort? (the bench's own reading) |
| (0.116) `lua/ai-scenario-beyond.lua` | ai-scenario-beyond (0.116): is a citizen off the map of the fort's inside really past its gates, below the ground? A tree's shade and a fresh tunnel are not (the bench's own reading); `open_air`: is one in a tree's shade outside? (`tests/test_116c_barracks_outside.py`) |
| (0.116) `planner_industry._deep_road_level`, `ai-builder-wagonroad hurry_road`; `tests/test_116b_forts_found.py` | the Deep mine's wagon road dug sooner by the days since it was marked (level 3, after 14 days 2, after 28 days 1): `deep_depot {pri}`, `buildings.deep_depot.pri` |
| (0.116c) `brain/refused_known.py` | (0.116c) What a refusal has told, kept by the rule that asked: the well under the fort's own floors, the first shelter, a shop with no floor for it |
| (0.116) `lua/ai-swim.lua` | a danger in the water: does it swim by nature, and does a shore of its water lie on the dwarves' walk? Asked by the report's rows (`can_reach_dwarves`) and the caverns' seal watch. Tests: tests/test_116_swim_ways.py, tests/test_116d_swim_verdicts.py |
| (0.116) `lua/ai-cistern-swim.lua`, `brain/planner_cistern_swim.py`; `tests/test_116c_swimin_cistern.py`, `tests/test_116e_cistern_swim.py` | an ordinary cistern's floodgate shut while a dangerous swimmer is near in the water it is filled from, for 3 days at most, never while the fort is short of water (switch `water_swim_on`; the action `cistern_step {swim}`, the report's `water.cistern_status.swim`); on trial as long as it swims there, and the plug waits (`water_swim_hold_on`) |
| (0.116) `lua/ai-wet-ways.lua`, `planner_gates_why.wet_note`; `tests/test_116c_swimin_gates.py` | the ways into the fort that nobody walks and something can swim (deep open water, a fortification under water, a bank), found by the gate scan's own walk: `entrances.wet_ways`; told, nothing is built |
| (0.114) `brain/dig_stale.py` | (0.114) Marked digging that nobody touches (lua/ai-dig-stale.lua finds it |
| (0.114) `brain/planner_barony.py` | (0.114 barony) What the first title asks of the fort, what lacks of it, and the goods sold that would reach it |
| (0.114) `brain/planner_bolt_supply.py` | planner_bolt_supply (0.114 bolts): what the range shoots is bone and wood, and enough of it |
| (0.114) `brain/planner_ease.py` | planner_ease (0.114): an old fort takes a new version's rules one after another, not all in its first hour |
| (0.114) `brain/planner_enough.py` | (0.114 onebeast) One or two enemies: enough to win safely, the rest at home |
| (0.114) `brain/planner_guard_first.py` | (0.114) What guards the fort is built first |
| (0.114) `brain/planner_minds_moves.py` | (0.114 unhappy) What makes dwarves unhappy, counted dwarf by dwarf and week by week (lua/ai-minds-moves.lua) |
| (0.114) `brain/planner_store_watch.py` | (0.114) The stores kept for bad days, said once a game day |
| (0.114) `brain/planner_trap_moves.py` | (0.114 siegeway) Traps the enemy has seen spring stand elsewhere before the next siege |
| (0.114) `brain/planner_workforce.py` | (0.114) Who works: the one count behind the owner's rule that at least 45% of the adults do |
| (0.114) `brain/save_wait.py` | (0.114) DF saving itself is waited for, not asked into |
| (0.114) `lua/ai-dig-stale.lua` | ai-dig-stale (0.114, brain/dig_stale.py; asked through ai-feat-works_finish) |
| (0.114) `lua/ai-minds-moves.lua` | ai-minds-moves (0.114 unhappy): who grew unhappier or happier within a week, and what he felt in that week |
| (0.115) `brain/planner_children.py`, `lua/ai-children.lua`, `brain/effects/people_children.py` | (0.115) The children: kept off the hauling of bodies and refuse, let off all chores by stress and by the fort's Welfare (DF's Chores screen); what they carry, do and where |
| (0.114) `lua/ai-siege-way.lua` | ai-siege-way (0.114): one way in left open in a siege, up to a raised bridge |
| (0.114) `lua/ai-store-watch.lua` | ai-store-watch (0.114): what comes into the stores the AI keeps for bad days, and what goes out of them, and why; (0.115) has a free hauler given each of the refuge's loads, and tells a lost one's last tick; (0.116) counts what each way of sending him brought (ai-defence-audit HANDS.send) |
| (0.114) `lua/ai-trap-moves.lua` | ai-trap-moves (0.114): a trap that struck in a siege some of the enemy got away from stands elsewhere before the next |
| (0.114) `lua/ai-tree-stair.lua` | ai-tree-stair (0.114): a stair built beside a tree for a citizen who cannot climb down |
| (0.114) `lua/ai-watches.lua` | ai-watches (0.114): every look the game's side takes by itself, on one list, and what each costs |
| (0.116) `lua/ai-units-kept.lua`; `tests/test_116c_brawls_watches.py` | the places of the living, and of the great beasts, in DF's list of units (two in three of an old fort's are dead), kept while the list stands: for the fights' watch, the berserk's look and the caverns' seal |
| (0.114) `tools/siege_ways.py` | (0.114 siegeway) Where does an army of DF 53 go |
| (0.114) `tools/upgrade_replay.py` | An old fort's upgrade, played without a game (0.114) |
| (0.114) `brain/planner_fort_type.py` | (0.114) What kind of fort it is, told by its sliders |
| (0.114) `tools/fort_types.py` | The six fort types side by side: soldiers, workers and leisure at 40, 80, 120 and 200 adults, by the planner's own rules |
| (0.114) `tools/loop_sim.py` | A grown fort played for a year without a game (0.114) |
| (0.115) `lua/ai-build-hours.lua` | where the days of a building go (journal `build_hours`), and what guards the fort asked for in the game a quarter of a day (0.116) after its last part came (asked by ai-feat-finished every 300 frames; switch `finished_guard_at_once_on`), and the jobs that make their missing parts first at the bench (`finished_guard_parts_on`); `tests/test_115_latebuild_hours.py`, `_parts.py` |
| (0.115) `brain/fort_memory.py` | (0.115) What a fort takes of the PC's memory |
| (0.115) `tools/type_years.py` | The six fort types side by side, played without a game (0.115): what each builds, whom it arms, how it lives, and what breaks |
| (0.115) `tools/levels_stand.py` | What a finished level, a surface building or a training squad leaves in the report (0.115 types), for the two plays without a game |
| (0.116) `lua/ai-refuge-alarm.lua` | the refuge's pile links and the loads nobody has picked up yet, put away when the alarm goes up; the links back when it has been down for a day (asked by ai-store-watch every 50 ticks; the fill in ai-defence-audit orders and links nothing meanwhile). The links stay while they cannot be written down. Tests: tests/test_116_refuge_alarm.py, test_116b_people_counts.py |
| (0.116) `brain/planner_type_first.py` | What a fort's type shows in its first year: its own first level before the spare tombs, a War-hold's dogs and a Merchant city's goods while the fort is young (`type_first_on`) |
| (0.117) `tools/read_years.py` | read_game.py's part "FIRST YEARS": of each run of `found` its fort type, first training, training room, barracks and depot by day of the year, every deal's worth, cavern wells with their levels, the notes of meal stacks gone; `tests/test_117_pf_found_reader.py` |
| (0.116) `tools/type_played.py` | The first year of a fort type as it was really played (the scene `found`), season by season, in the words of `type_years.py --seasons`; `--model` puts the model beside it |
| (0.116) `brain/planner_trade_city.py` | What makes a Merchant city (Trade +100) sell more of what it has: meals held for sale (every fort), the deal that waits for goods on their way, goods made beside the dwarves' own trinkets (`trademore_city_on`) |
| (0.116) `brain/planner_war_drill.py`; `tests/test_116c_barracks_drill.py` | a small War-hold's guard trains (Militarism 100 and up, 8 adults left at work, food and drink there), the room first: asked by `planner_gear_train` and `f_gear.drill_ground` (`war_drill_on`) |
| (0.117) `brain/planner_bushes.py`, `lua/ai-bush-leaves.lua`; `ai-feat-farms stand_named`, `planner_stores.fields_stand`; `tests/test_117_stores_table.py` | quarry bushes threshed at the farmer's workshop: leaves for good meals, rock nuts for the fields (`bush_thresh_on`); brews asked for another plant stay asked for a week (`farms_kinds_stand_on`); booze_variety sows nothing over the season's plan |
| (0.117) `brain/planner_ban_memory.py`, `lua/ai-bans.lua` `kept_kinds`, `brain/effects/world_export_bans.py` | What a noble has asked for or forbidden within a year stays off the caravans' table (`mandates_ban_memory_on`): the kinds go with the trade's terms (`ban_kinds`) |
