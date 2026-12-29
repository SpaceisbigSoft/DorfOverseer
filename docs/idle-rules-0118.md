# The rules that never acted (0.118)

Written by `tools/idle_rules.py --md` from 662 rules, the journals of four forts of the night of 24 Dec (0.109) and of the games of 26 Dec (0.115 and 0.116: fourteen runs, six fort types). Don't edit: the reasons live in `brain/planner_waits.py`.

**262 have not acted in any game yet**; each has its reason here, and all but those only ever refused a test that makes it act. 29 of the old list acted since.

| Why | Rules |
| --- | --- |
| Its danger or lack did not come (`occasion`) | 71 |
| Its switch is off (`off`) | 43 |
| Another step must come first (`gated`) | 42 |
| All is as it wants already (`settled`) | 39 |
| These maps can't have it (`map`) | 18 |
| Another rule gets there first (`shadowed`) | 17 |
| Another fort type's (`character`) | 13 |
| Proposed, and held by the cycle's limits (`held`) | 2 |
| Can't come true in an unattended fort (`dead`) | 1 |
| Asked, and refused every time | 16 |

## Proposed for deletion (a list only: nothing goes without the owner)

| Rules | Why |
| --- | --- |
| `gate` | waits for a lever a player named "AI gate"; nobody is at the keyboard |
| `moon_cell`, `were_cells` | the two old were systems beside the vault, kept as its stand-in for 14 days of failure; 209 stays, no breakout. Only if you want no stand-in |
| `disposal_empty`, `disposal_melt_order` | each was to go if a long run of 0.110 did not wake it, and none did. The dump held 12 things at most, not the 150 it wants; the melt order follows marks that `melt_spare` now makes |
| `bait_parts`, `bait_room`, `ambush_arm`, `ambush_build`, `ambush_parts` | two of the three traps for one beast; the falling slab is the one to be finished. Only when the slab has caught a beast |
| `cartline`, `cartline_cart`, `cartline_stop` | one minecart line, off since it was made; its night has never been planned (9.5) |
| `bees_order`, `bees_place`, `bees_tend` | off since it was made; wild bees near the way in were seen in 3 of 47 reports |

## Its danger or lack did not come

| Rule | Waits for | Test |
| --- | --- | --- |
| `archer_post` | besiegers or a great beast outside AND a free crossbow squad with bolts; no siege came (goblins "too_far") | `test_siege` |
| `artifact_takeout` | an artifact boxed in a bag or chest with a display job | `test_106_artifacts` |
| `barren_butcher` | a land where nothing grows and too little food for the winter: no such embark was ever played | `test_118_ground_barren` |
| `barren_herd` | a land without grass and grazers that starve: no such embark was ever played | `test_118_ground_barren` |
| `bootstrap_chair` | only a manager without a chair and no order validated for days; bed/chair made in time | `test_small_open` |
| `burial` | unburied dead with tombs closed to citizens or forbidden bodies; burial_assign and burial_others do the rest | `test_r99_bodies_dump` |
| `cages` | full cage traps; the forts have 0 cage traps built | `test_planner` |
| `cavern_scan` | a stale map of the openings with a great beast below, and no scan asked for already that cycle | `test_r35_mil` |
| `chronic_care` | a dwarf with 3+ tantrums in the window; tantrums.chronic is 0 | `test_r47_tantrums` |
| `chronic_posts` | as chronic_care | `test_106_homes` |
| `citizenship` | a resident who asks to become a citizen: Monastery and Merchant city had no such petition answered in their first year | `test_r10_p1` |
| `cleanup_items` | items unreachable for a game year; "unreachable_old_safe" is 0 | `test_r40_cleanup` |
| `cleanup_items_dry` | as cleanup_items | `test_r40_cleanup` |
| `cleanup_spatter` | spatter never over the threshold (291 blocks) | `test_r40_cleanup` |
| `cleanup_spatter_dry` | as cleanup_spatter | `test_r40_cleanup` |
| `cleanup_units` | 5 old unreachable ravens counted, under its minimum or not removable | `test_r40_cleanup` |
| `cleanup_units_dry` | as cleanup_units | `test_110_idle_rules` |
| `clothes_home` | somebody in no squad bare beside free clothes: switched off until 0.118, unplayed since | `test_111_soldiers_life` |
| `cut_off_caravan` | a merchant cut off from the depot and from the map's edge: seen once (game 8, Garden fort), before the rule was there | `test_118c_years_depot` |
| `defence_breach` | a hole in the wall with enemies near it (the scene `breach` alone) | `test_110_defence_brain` |
| `defence_trapmove` | a siege that sprang traps and got away: sprung 0 in every report | `test_114_siegeway_moves` |
| `disposal_dump` | 30+ worn or enemy junk items free; miasma_clear marks the rot instead | `test_disposal_remains` |
| `disposal_field` | 200 clothes of other races' make loose where armies fell, with the Rules at "destroy"; made after fort B's games of 27 Dec | `test_118q_oldage_field` |
| `doctor_post` | more waiting patients a doctor than allowed; 0-1 waiting | `test_r4_k1` |
| `dump` | only while the overseer calls the game slow; and "destroy" makes disposal place the dump | `test_disposal_fixes` |
| `excess_shops` | only over 2 soap makers or 2 screw presses | `test_planner` |
| `free_miners` | only when miners are kept from digging with food short | `test_1091_loops` |
| `fuel_trim` | fuel over 80 with coke orders waiting | `test_110_orders_hands` |
| `gather_twice` | plant-gathering jobs twice on one shrub; made after 1,210 of them on some 110 shrubs in game 7 | `test_118_hands_work` |
| `ghost_mason` | a ghost whose slab is blocked for want of the mason labour | `test_r35_people` |
| `ghost_masons` | a ghost and no mason's workshop | `test_fix26_orders` |
| `grove_guard` | trees marked inside the AI's grove | `test_item10` |
| `herd` | a herd over the limit with nest boxes on | `test_census` |
| `homes_ghost_slab` | ghosts while the slab order is held as stuck | `test_106_homes` |
| `infected_rest` | idle infected dwarves with a free bed; bed_rest takes them first | `test_planner` |
| `insane` | a door of the AI's own or deadly ground beside an insane dwarf; "no door of the AI's own stands between" | `test_r41_insane` |
| `jail_more` | jails nearly empty (0 of 7 restraints used) | `test_planner` |
| `jail_size` | as jail_more | `test_planner` |
| `jail_urgent` | a tantrum wave with no jail while all slots are full | `test_planner` |
| `law_swap` | a law officer who killed citizens | `test_i115_law_beatings` |
| `magma_guard` | no loose magma: nothing magma was ever dug | `test_hazards` |
| `magma_reclaim` | as magma_guard | `test_hazards` |
| `meeting` | a diplomat's meeting screen never stood open when read; the 160 journalled meetings close by themselves | `test_1091_moods` |
| `melt_now` | soldiers short of weapon-grade metal and pieces marked for melting: 0 marked | `test_110_orders_armoury` |
| `minds_pick` | a very unhappy dwarf and a digging crew of two or more; made from the week rows of games 7 and 8 | `test_118_minds_sums` |
| `mission_pets` | squads kept home only by their pets | `test_r47_raids` |
| `mood_hospital` | a strange mood that waits for cloth or thread only the hospital has | `test_item2_hospital_release` |
| `moods_glass_mine` | a glassmaker's mood ahead with no raw glass and no sand, a free pick and 20 tiles to dig | `test_118_moods_kinds` |
| `necro_corpses` | a necromancer siege; none | `test_captives` |
| `pieces_drop` | a piece of furniture out of every reach for 168 days | `test_111_mend_rest` |
| `prisoners` | caged prisoners and no cage room; 0 caged at the reads | `test_110_idle_rules` |
| `prune` | a slow game with 30,000+ items; 11,500-14,400 here | `test_census` |
| `reanimation` | no reanimating ground here | `test_110_idle_rules` |
| `seal_leak` | a beast that can walk to the dwarves though every way is locked: leak empty | `test_110_beasts_seal` |
| `seal_walls_down` | walls of a seal that is lifted: no seal of A, B or F was lifted | `test_110_beasts_seal` |
| `secrets` | no necromancer's book in the fort | `test_r95_secrets` |
| `slabs_free` | ghosts with a slab claimed elsewhere | `test_planner` |
| `soap_rush` | infected wounded, no soap and all parts ready at once | `test_109_s2_hospital` |
| `stock_look` | a heap of ore or gems counted and turned down | `test_110_orders_stock_word` |
| `stores_bins` | a full pile of single goods and 3 empty bins: never both (empty 0 in 50 reports) | `test_110_stores_plan` |
| `syndrome_quarantine` | no contagious carrier (carriers 0) | `test_syndromes` |
| `taverns_asks` | a petition for an artifact or a service | `test_112_open_fort` |
| `thief_watch` | a thief seen in a crowd of visitors | `test_k48_thieves_crowd` |
| `thresh_bushes` | new in 0.117, unplayed: B has the bushes | `test_117_stores_table` |
| `traction_rest` | nobody waits for traction | `test_small_open` |
| `tree_autochop` | DFHack's autochop found on in savage land (its switch tree_irritation_on is on); the AI leaves it off | `test_1091_tree_irritation` |
| `unsuspend` | an AI order whose job a workshop suspended | `test_planner` |
| `way_out_dig` | as way_out | `test_r47_way_out` |
| `well_rescue` | nobody fell into a well shaft | `test_r47_wellsafe` |
| `works_end` | a landmark level with nothing dug, cut off for 84 days, its landmark dug nowhere else (A 84 and B 87 on 24 Dec; the 0.110 slots free such a one sooner) | `test_118_ledger_idle` |
| `zoo_show` | a caged wild beast in the store: 0 in 50 reports | `test_110_stores_plan` |

## All is as it wants already

| Rule | Waits for | Test |
| --- | --- | --- |
| `army_mode` | mode message only: the bridge keeps the trades' best out of the draft already | `test_110_army_size` |
| `barrow_order` | barrows needed never above those in stock | `test_r41_pile_links` |
| `berserk_hold` | mode message only: game side already has the value asked (its switch safety_hold_on is off) | `test_1071_deaths` |
| `berserk_kill` | mode message only: game side already has the value asked | `test_1094_berserk_wake` |
| `butchery_labor` | 28-29 butchers hold the labour already | `test_provisions` |
| `care_clean` | 28 cleaners hold the labour | `test_r35_people` |
| `caverns_switches` | mode message only: game side already agrees | `test_106_caverns` |
| `cleanup_dead` | 0 removable dead units counted | `test_r40_cleanup` |
| `cleanup_dead_dry` | 0 removable dead units counted | `test_110_idle_rules` |
| `crafts_toys` | 14 toys in store | `test_111_crafts_bees_potash` |
| `defence_cages` | as many traps stand inside the gate as wanted (3 a gate); 0 or 1 free mechanisms | `test_110_defence_brain` |
| `disposal_orders` | standing orders already as wanted from an earlier act | `test_disposal_remains` |
| `donow_mode` | mode message only | `test_109_donow` |
| `farms_mode` | mode message only | `test_106_farms` |
| `food_standing` | game's kitchen/butcher standing orders already on | `test_provisions` |
| `fruit_pickers` | 24 dwarves pick already | `test_item6_stress` |
| `gates_switch` | mode message only | `test_106_gates` |
| `gear_far_mode` | mode message only | `test_1091_gearout` |
| `gear_mode` | mode message only | `test_106_gear` |
| `marks_mode` | mode message only | `test_1091_moods` |
| `melt_spare` | no spare weapon or armour while the bars are short | `test_110_orders_armoury` |
| `miasma_refuse` | the refuse pile already lies outside | `test_syndromes` |
| `mood_guard` | mode message only | `test_109_moodguard` |
| `mood_opts` | mode message only | `test_106_moods` |
| `pair_chairs` | 0 lone chairs left in the taverns with chairs (4 and 20); A's oldest tavern has no chair at all | `test_item39_refusals` |
| `paper_pile` | a sheet pile exists (feeder made it) | `test_item5_sheets` |
| `renewal_switch` | mode message only | `test_109_s15_renewal` |
| `rescue_labor` | everybody rescues ("EverybodyDoesThis") | `test_threats` |
| `showpieces_calm` | only when showpieces_on is switched off with a renewal under way | `test_110_halls_showpieces` |
| `slabs_orders` | no stale or endless memorial orders | `test_item7_memorials` |
| `stores_cull` | every grazer has its grass | `test_110_stores_plan` |
| `sync_offices` | 0 offices out of step | `test_planner` |
| `tanning` | auto-tan is on and hides are 0 | `test_provisions` |
| `training_squad` | a Welfare over the floor (Monastery) and somebody stressed who longs to train: one stressed at most in its first year | `test_r47_training` |
| `tree_far` | no tree marked far from the ways in (far_lift 0) | `test_113_game4_asks` |
| `uniform_adopt` | every AI squad carries the AI's uniform | `test_planner` |
| `vault_open` | the game-side watch lets the weres out itself | `test_106_weres` |
| `weres_watch` | mode message only | `test_106_weres` |
| `zoo_catch` | the cage traps inside the gate stand | `test_112_craft_zoo` |

## Another step must come first

| Rule | Waits for | Test |
| --- | --- | --- |
| `beast_hunt` | the cavern beast SEEN, alone and the plan ready; lure rule meanwhile stands down "the squads can take it" (86 notes A,B,F): neither acts | `test_k54_beasts` |
| `cavern_logging` | wood short, but a beast unseen below stops it ("no cavern tree is marked while it lives"); also needs cavern trees in reach (0) | `test_item10` |
| `cavern_logging_stop` | undoes cavern_logging marks; none were ever made | `test_item10` |
| `cavern_way_open` | cavern way never reaches "ready": A at the bridge, B loops at the breach, C and F refused (no rock under the stair) | `test_item3_cavern_way` |
| `cavern_way_plug` | a breached cavern way whose drawbridge failed; none breached | `test_g1_cavern_plug` |
| `cavern_way_plug_now` | as cavern_way_plug | `test_g1_cavern_plug` |
| `cavern_way_shut` | shuts an opened cavern way; none ever opened | `test_item3_cavern_way` |
| `caverns_wood` | a cavern way open for silk: none was ever opened | `test_110_caverns_wood` |
| `caverns_wood_stop` | undoes caverns_wood marks | `test_110_caverns_wood` |
| `court_ore` | a titled noble's room under its worth, no bar of a precious metal and its ore in store | `test_118_halls_court` |
| `court_place` | a titled noble's room under its worth and a free statue worth 200: the best free one was 52 | `test_110_world_court` |
| `court_statue` | a titled noble's room under its worth: no baron yet | `test_110_world_court` |
| `court_suite` | a monarch or duke in the fort, or a titled noble with a room that has no floor to be worthy | `test_111_court_suite` |
| `court_suite_dig` | as court_suite | `test_111_court_suite` |
| `defence_refill` | a refuge that stands (defence_refuge_on on trial); only the bench played one | `test_112_fill_refuge` |
| `disposal_empty` | 150 items lying dumped in the zone: 0 ever arrive, though up to 403 are marked | `test_item8_dump_near` |
| `disposal_melt_order` | follows disposal_melt: 0 marked | `test_k48_a2_orders` |
| `garden_court` | Agriculture, Grandeur and Surface (Garden fort) and 20 dwarves: it had 16 | `test_r9_c1` |
| `grandeur` | Grandeur 50 or more (Monastery) and a fort no longer young (young until 20 dwarves or 40 food a head: the six found forts ended their first year at 15 to 20) | `test_item7` |
| `hall` | the field hall of a Garden fort wants 30 citizens, the market hall of a Merchant city too; both had 15 or 16 at the end of the first year | `test_construct_planner` |
| `keep` | Surface 50 or more (Garden fort) and a fort no longer young (young until 20 dwarves or 40 food a head: the six found forts ended their first year at 15 to 20) | `test_construct_planner` |
| `landmark_level` | a design level started again after a loss; landmark starts its own | `test_111_rules_idle` |
| `lure_archer` | follows lure_build | `test_lure` |
| `lure_open` | follows lure_build | `test_lure` |
| `lure_shut` | follows lure_build | `test_lure` |
| `magma_shut` | follows waterworks_magma: refused by the map | `test_hazards` |
| `potash_fed` | a field that got its potash: the rule tells of it, potash_feed did the work under its own name | `test_118_crafts_shown` |
| `prune_keep_parts` | follows prune | `test_r33_fix_gates` |
| `reserve_storage` | a high Stockpile slider (Hermit hold +60, Merchant city +40) and a fort no longer young (young until 20 dwarves or 40 food a head: the six found forts ended their first year at 15 to 20) | `test_item5_hermit` |
| `saga_wares` | a high Trade slider (Merchant city) and stone, wood or bone to spare in its first year | `test_111_sliders_deeds` |
| `siege_ammo` | a built engine | `test_siege` |
| `siege_engine` | no ballista spot: needs a carved fortification with a free 5x5 of floor behind it; carving looped, 53 notes in 4 forts | `test_siege` |
| `siege_operator` | a built engine (28 operators stand ready) | `test_siege` |
| `siege_parts` | a planned engine | `test_siege` |
| `soil_floor` | Grandeur or Craftsmanship high (Monastery, Merchant city), a finished hall on soil and the blocks for it (60 wanted, 8 free) | `test_construct_planner` |
| `tame_wild` | a high Husbandry band (Garden fort +80) or, in a middling one, a beast on show; a caged wild animal and a fort no longer young | `test_husbandry` |
| `waterworks_check` | a finished waterwork: C's farm level was retired, none finished | `test_r29_w3_water` |
| `waterworks_power` | a finished pump stack | `test_x_e3` |
| `waterworks_power_run` | a running power work | `test_x_fix` |
| `waterworks_pump_labor` | a pump stack | `test_111_rules_idle` |
| `waterworks_shut` | an open waterwork that floods | `test_waterworks` |
| `zoo_trained` | an animal trained by an order of zoo_training's: told when the order is tidied away | `test_118_crafts_shown` |

## Another fort type's

| Rule | Waits for | Test |
| --- | --- | --- |
| `animal_trainer` | only at a high Husbandry band with wild animals to tame, or war animals wanted; War-hold has neither | `test_husbandry` |
| `court_meeting` | follows garden_court: none built | `test_r9_c1` |
| `disposal_melt` | keep_enemy_gear True (War-hold) leaves no gear counted as meltable, while soldiers lack greaves for want of bars (278 notes) | `test_disposal_remains` |
| `expel` | only in Growth "shrink" mode; goal here is expand | `test_planner` |
| `herd_cull` | only at a low Husbandry band with autobutcher off | `test_husbandry` |
| `location_value` | an agreed temple or guildhall petition; all 122 petitions declined | `test_planner` |
| `petition_retarget` | as petition_build | `test_planner` |
| `pit_prisoners` | prisoners "keep" in the Rules; caged list empty | `test_captives` |
| `prisoner_pit` | as pit_prisoners | `test_captives` |
| `saga_barrows` | Engineering -50 or less in a grown, calm fort with fewer than a wheelbarrow for ten dwarves | `test_118_sliders_ends` |
| `saga_cell_parts` | Justice -50 or less and a cell without its bed or chair, none lying ready | `test_118_sliders_ends` |
| `saga_gems` | Craftsmanship high, cut gems in store, a jeweller: Monastery and Merchant city had no jeweller's shop and one cut gem at most in their first year | `test_112_craft_sliders` |
| `saga_vein` | Mining 100 or more (Deep mine) and three miners free of digging: it had 182 to 335 tiles to dig | `test_112_craft_sliders` |

## These maps can't have it

| Rule | Waits for | Test |
| --- | --- | --- |
| `alloy` | no tin, zinc or bismuth bars ever; needs n>0 of a metal pair (stops at that test in every state read) | `test_r41_alloys` |
| `cavern_openings` | a cavern entrance with a door spot; openings are stairs and well shafts, where walls and doors cannot stand | `test_item7` |
| `cistern` | "no still, fresh water within reach of a cistern under a fort level" (36 notes, 4 forts) | `test_1092_water` |
| `cistern_parts` | follows cistern: no site | `test_1092_water` |
| `cistern_shut` | follows cistern: no site | `test_1092_water` |
| `crafts_porcelain` | kaolinite and a kiln | `test_110_stores_plan` |
| `crossing` | crossings.crossings is empty: no water cuts the site | `test_planner` |
| `flood` | 2+ wet dwarves beside an open cistern; no cistern | `test_r35_mil` |
| `frost_water_zone` | zones never all frozen without a bank; winter_water and ice_zones cover it | `test_1062_logs` |
| `gate_cut` | a too-wide or refused surface opening; both openings are 1 wide and gated | `test_army` |
| `glass` | no sand layer on this site | `test_planner` |
| `killzone` | entrance 1: "the 1-wide stretch 2 tiles in is only 2 long (3 wanted)"; entrance 2 has the gatehouse's corridor | `test_106_caverns` |
| `killzone_parts` | follows killzone | `test_111_rules_idle` |
| `lure_build` | "no cavern door of the AI's has room behind it for a lure pocket" (117 notes A,B,F); else stands down for beast_hunt | `test_k54_beasts` |
| `obsidian` | 12 boulders of obsidian: none on these maps | `test_planner` |
| `second_way_shut` | the second way's gate can't be walled: "a stair up, which walls and doors can't stand on" (second_way_gate refused 6 of 8) | `test_110_idle_rules` |
| `stone_way` | 8 boulders or more where nobody can walk: the one pocket found held 5 | `test_111_stone_reach` |
| `waterworks_pump` | wells exist, so no pump is wanted | `test_x_e3` |

## Its switch is off

| Rule | Waits for | Test |
| --- | --- | --- |
| `ambush_arm` | ambush_on False until the bench's beast_ambush passes | `test_109_ambush` |
| `ambush_build` | ambush_on False | `test_109_ambush` |
| `ambush_parts` | ambush_on False | `test_109_ambush` |
| `bait_parts` | bait_on False until beast_bait passes | `test_109_beast_bait` |
| `bait_room` | bait_on False | `test_109_beast_bait` |
| `bees_order` | bees_on False: no game has shown a hive placed | `test_111_crafts_bees_potash` |
| `bees_place` | bees_on False | `test_111_crafts_bees_potash` |
| `bees_tend` | bees_on False | `test_111_crafts_bees_potash` |
| `bench_free` | orders_turns_work_on on trial (docs/unseen.md) | `test_111_hands_work` |
| `bench_turn` | orders_turns_work_on on trial | `test_111_hands_work` |
| `cartline` | cartline_on False: no game has shown a cart led up a carved ramp | `test_111_crafts_cartline` |
| `cartline_cart` | cartline_on False | `test_111_crafts_cartline` |
| `cartline_moved` | cartline_on False: no stone ever came up by a cart | `test_118_crafts_shown` |
| `cartline_stop` | a cart on the line while cartline_on is off: none was ever laid | `test_118_ledger_idle` |
| `caverns_choke_build` | caverns_choke_on on trial (scene beast_choke) | `test_110_caverns_choke` |
| `caverns_choke_open` | caverns_choke_on on trial | `test_110_caverns_choke` |
| `caverns_choke_post` | caverns_choke_on on trial | `test_110_caverns_choke` |
| `caverns_choke_shut` | caverns_choke_on on trial | `test_110_caverns_choke` |
| `chronic_convict` | chronic cases, and conviction is switched off (convict_on False) | `test_r9_f3` |
| `convict` | convict_on False (guards' beatings killed patients) | `test_planner` |
| `deep_descent` | deep_descent switch False in settings and config | `test_r47_descent_reserves` |
| `drop_ambush` | drop_on False until a staged beast passes | `test_106_drop` |
| `drop_arm` | drop_on False | `test_106_drop` |
| `drop_build` | drop_on False | `test_106_drop` |
| `drop_keep` | drop_on False | `test_106_drop` |
| `drop_parts` | drop_on False | `test_106_drop` |
| `grand_plan` | grandplan_on False | `test_109_grandplan` |
| `invite_beast` | the owner's test switch, off | `test_r142_beast_invite` |
| `invite_siege` | the owner's test switch, off | `test_r29_siege` |
| `lone_builder` | lone_builder_on on trial | `test_113_shorewell_builder` |
| `ruler` | no ruler: a live one waits for the owner's word (4.6), the scripted one plays on the bench | `test_109_s15_renewal` |
| `ruler_hurry` | came in 0.109.5: newer than every run read (0.109.0 and 0.109.4) | `test_1095_ruler_hurry` |
| `ruler_step` | as ruler | `test_1095_ruler_hurry` |
| `squad_share` | gear_life_share_on on trial (docs/unseen.md) | `test_111_soldiers_life` |
| `taverns_drink` | the Rules line Taverns: private; follows taverns_public | `test_110_taverns_public` |
| `taverns_goblets` | as taverns_drink | `test_110_taverns_public` |
| `taverns_public` | the Rules line Taverns: private (as founded) | `test_110_taverns_public` |
| `taverns_rooms` | follows taverns_public: no guest room | `test_112_open_fort` |
| `water_reserve` | new in 0.119: a cavern lake beside the fort, its place free | `test_110_water_reserve` |
| `water_reserve_parts` | as water_reserve | `test_111_reserve_seal` |
| `water_tanks` | fills the bucket tanks again when the reserve is switched off: none was ever dug | `test_110_water_reserve` |
| `waterworks_mist` | mist_on False until a game has shown it | `test_109_mist` |
| `wells_two_layers` | asleep by a fault till 0.118: it waited for the word "no reserve can be dug" of a reserve that is switched off. water_layers_alone_on (on trial) lets it act alone | `test_118_ledger_idle` |

## Another rule gets there first

| Rule | Waits for | Test |
| --- | --- | --- |
| `coffins` | coffin jobs waiting at an idle bench; burial_coffins orders them first | `test_planner` |
| `disposal_place_dump` | a dump zone exists from miasma_dump | `test_r99_bodies_dump` |
| `fat_ban` | meal_drink shares its cooldown; needs soap low and fat in store with infected at once | `test_109_s2_hospital` |
| `frost_well` | wells freeze but winter_water and ice_shore_well come first | `test_hazards` |
| `gate_doors` | openings are stairs: door_spots 0; hatch, lever and gatehouse close them | `test_planner` |
| `gear_ore` | `ore` mines the vein first while there is no crisis | `test_112_dress_metal` |
| `instrument_orders` | over 3 unbegun instrument orders; stuck_order cancels them first | `test_r4_k1` |
| `kitchen` | kitchen ban flag flips only when drink is short; meal_drink does the cooking ban (143 done) | `test_k48_cycle_guards` |
| `leather_gear` | every soldier place wanted in metal; leather kept for moods | `test_item10` |
| `minds_silk` | a silk web supply with cloth short; homes_sew and minds_cloth use plant cloth | `test_1072_minds` |
| `moon_cell` | the walled vaults are the one were system (weres_one_system_on); this one only when they fail for 14 days | `test_item14_were_moon` |
| `quick_temple` | a real temple was dug first (homes_temple); quick_tavern acted | `test_planner` |
| `recovery_migrants` | recovery ends or waves come first; migrant_call and migrant_drought made the 12 calls | `test_106_trade` |
| `showhalls_statue` | smoothing and engraving first; `grandeur` and the statues of the halls take the free ones | `test_110_halls_show` |
| `stores_cheese` | `dairy` makes the cheese order (207 in the night forts); this one raises its number | `test_110_stores_plan` |
| `surface_farm` | drink short, no surface plot and 50 surface seeds; farms and farm_crops act first | `test_planner` |
| `were_cells` | as moon_cell | `test_item14_were_moon` |

## Proposed, and held by the cycle's limits

| Rule | Waits for | Test |
| --- | --- | --- |
| `export` | held at the cycle's action limit when proposed on 24 Dec; mostly no caravan agreement asks for a makeable good | `test_world` |
| `gems` | wants a Jeweler's level; lost its slot when proposed, mood_reserve built the Jeweler's in all four forts | `test_f4_read_guard` |

## Can't come true in an unattended fort

| Rule | Waits for | Test |
| --- | --- | --- |
| `gate` | a lever the player named "AI gate": never in an unattended fort (the AI's own levers are the gate watcher's) | `test_r33_planner` |

## Asked, and refused every time

| Rule | Refusals | What the game said |
| --- | --- | --- |
| `calm_burrow` | 1 | no free bedroom with drink in reach, for one in a tantrum |
| `captain_relief` | 18 | "nobody else in the squad": the captain of a squad of one. `squad_merge` puts him into another squad five days later: right |
| `care_feed` | 6 | "everybody already does this" (0.109; not asked since) |
| `cave_in_dig_out` | ? | no open ground of theirs to come up to, for one walled in (0.110) |
| `cavern_farm` | 1 | "not where the citizens can walk": sealed caverns |
| `cleanup` | 4 | "that gate is under rock: part of the fort, kept" |
| `cups_home` | 23 | "no indoor finished goods pile with room" (0.109, 23 times; not asked since) |
| `defence_line` | 2 | "the narrow place behind it is a stair": fort B can't have one; the bench alone asks |
| `food_store_level` | 1 | "already 5 unfinished building projects" |
| `mission_way` | 1 | that gate was not shut by the AI |
| `mood_shells` | 2 | "no workshop hall has a free 3x3 for a Fishery" |
| `slaughter` | 4 | "no spare tame animal" (three or more of a kind), for soap |
| `tantrum_soldier` | 1 | "the squad is out on orders" |
| `waterworks_magma` | 8 | "no solid rock between the magma and a workshop site": the map |
| `waterworks_moat` | 5 | "the river's water is not one level under the ground": the map |
| `way_in` | 119 | "nobody can stand at ..." (0.109, 118 times; not asked since) |

## Acted since the list was first made

| Rule | What it did | Test |
| --- | --- | --- |
| `arms_near` | weapons given to 2 soldiers cut off outside | `test_109_gear_away` |
| `care_diagnose` | the best civilian given the diagnosing (Merchant city) | `test_110_health_people` |
| `construct_blocks` | 40 blocks for the soil floors of a Garden fort | `test_construct_fixes` |
| `destroyer_gate` | a drawbridge at the end of a walled corridor, second year of three found forts | `test_g3_lid_gatehouse` |
| `disposal_move_dump` | the garbage dump moved to a tile whose ramps do not stop the haulers (Deep mine) | `test_item8_dump_near` |
| `envoy` | the messenger sent to improve trade | `test_106_missions` |
| `farms_field` | 24 tiles sown under the sky | `test_1091_society` |
| `fire_guard` | 2,935 tiles restricted round a fire | `test_110_idle_rules` |
| `fruit_pause` | the fruit zones paused at 21 food a dwarf, 13 times | `test_item6_stress` |
| `fruit_resume` | ...and set going again at 14, 10 times | `test_item6_stress` |
| `gate_dogs` | plain dogs penned inside the main gate | `test_planner` |
| `gate_guard` | two squads at the gate the goblins came to | `test_r29_siege` |
| `hauling_back` | hauling given back to one without a key post | `test_1094_haulers` |
| `herd_breeders` | a yak and three cows kept from the butcher (Garden fort) | `test_item39_refusals` |
| `killer` | the vampire locked in a cell | `test_fix148_society` |
| `landmark_step` | the next step of a hall of the chronicle, 6 times | `test_111_rules_idle` |
| `mission_opts` | the sender's switches set | `test_106_missions` |
| `near_gates_refresh` | newcomers taken into the burrow | `test_1063_beast` |
| `patient_water` | a patient's thirst set back through DFHack | `test_1092_patient_water` |
| `petition_build` | a guildhall for the craftsmen begun | `test_planner` |
| `redig` | a landmark's lost mark set again | `test_110_idle_rules` |
| `residency` | petitions to stay put to the player's screen (Monastery, Merchant city) | `test_r2_h9` |
| `shelter_flee` | the civilians to another level, a forgotten beast inside | `test_h5_shelter_plan` |
| `siege_cages` | cages made for the cage traps that stood empty, 17 times | `test_1072_siege` |
| `siege_lane` | ten walls along the way to the gatehouse | `test_1072_siege` |
| `siege_traps` | a trap on each tile of that lane, 27 times | `test_1072_siege` |
| `tavern_chest` | a chest for the goblets (Deep mine) | `test_planner` |
| `way_out` | the AI's own hatch opened, the fort sealed in | `test_r47_way_out` |
| `wood_axe_back` | the one axe back from the squads to the woodcutters (Deep mine) | `test_1074_review_army` |
