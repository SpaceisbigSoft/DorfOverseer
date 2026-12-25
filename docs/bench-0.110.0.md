# The bench of 0.110.0: what each package has to show

Written by `tools/release_prep.py` from `brain/effects`. No tokens. **No result is written here yet.** How to run the scenarios and read them: `docs/bench-0.109.5.md` and the ones it names.

**Where each scenario runs.** The commands: `docs/gauntlet.md`; many jobs in a night: `docs/night-queue.md`.

| Run | Game and checkout | Save |
| --- | --- | --- |
| `gauntlet`, short, then the new dangers, then all | `D:\DF-Bench` (made once by `make-game`), `DFBench-0.110` | fort B's (60 citizens or more, over two drinks a head) |
| `ground`, 2 armies, then 8 | the same, after the gauntlet | the same |
| `cavern_open` | the same | fort B's: its way stood at the breach |
| `beast_choke`, `beast_drop`, three times each | the same, with the package in `switches_on` | the same |
| `water_reserve_on` | a long run on a copy | one whose wells freeze or stand over a cavern lake |
| `ruler_scripted` | the same | fort C's |

Never in a fort's own game: DF's quicksave writes over its autosaves.

| Package | Switch | Done when |
| --- | --- | --- |
| 1.3 The night queue | `none` | four slots work 8 hours on one start: every job in summary.md done, none broke by the queue's own doing, every source save untouched, every fort's autosaves back |
| 1.4 Speed measured, and fights at 100 | `fps_fights_on` | tools/measure_speed.py names the fastest safe cap alone and beside three games (at most 2.5 game days between looks) |
| 1.5 Never a lost night | `none` | a killed game is back in play within 10 minutes; a dead keeper within 10 (watchdog installed); no fort stands without an alert after three failed tries |
| 1.7 Every squad trains | `gear_walk_on` | No squad 28 days without a room it can walk to, and every melee squad under skill 20 gains 5 a year. |
| 1.8 An army the fort can afford | `gear_afford_on` | Soldiers within 5 of the wanted number after one season, at least 45% of the adults outside the squads, and nobody drafted within 28 days of a trim. |
| 1.9 A digging crew | `dig_crew_on` | the crew at the digging in 60% of looks (7% in 0.109.0); 1,000 or more tiles a fort in every year of six; under 5% of levels cancelled with no tile dug |
| 1.10 The game's word on stock | `orders_stock_word_on` | No material's order is given up untouched twice in a year, and a fort short of metal smelts its other ore |
| 1.11 Birds answered | `arrivals_birds_on` | at most 2 citizens killed by birds in the night (4 forts, 6 years each); the leash takes hold in 95% of its calls and strands nobody |
| 1.12 Nobody spent on a werebeast | `weres_spared_on` | 8 werebeast visits: no recruit drafted that day and no insane dwarf among the dead |
| 1.12 No patient dies of thirst, no mood of a missing cloth | `health_moods_on` | no patient dies of thirst or hunger in 24 fort-years; from year 3 on silk >= 3 and glass >= 2; under 5% of moods fail |
| 1.13 Squads away are not lost people | `missions_away_ours_on` | No 'migrants', 'young fort', 'shrunken fort' or 'fallen fort' said for a squad that left or came home. |
| 1.13 The squads' trips by turns | `missions_turns_on` | No site gone to more than twice a year, none asked again that offered no raid, under 10% of the tries stopped. |
| 1.13 Sown plots are fields | `stores_sown_on` | no new field is laid while the sown ones hold the target (0.109: about 890 needless tiles in four forts) |
| 1.13 A well is one that gives water | `water_well_truth_on` | no report says 'ready: a well' on a day when no well gives water |
| 1.13 Public dining halls not given away | `mandates_halls_on` | in six years no dining hall is given while the others have fewer tables than half the dwarves |
| 2.1 Water that stays: a sealed cistern beside the cavern lake | `water_reserve_on` | the reserve full before the first winter; a well gives water on 95% of days from the second winter; nobody dies of thirst |
| 2.1 Water notes said once | `water_said_once_on` | no water note about the same fact more than once a month (24 Dec: one 283 times in a night) |
| 2.1 A cavern well's hatch goes by how fast a beast could be there | `water_shaft_reach_on` | water on 95% of days from the second winter, and nothing ever came up a shaft |
| 2.1 Cavern wells in two layers | `water_two_layers_on` | one beast never shuts every cavern well of a fort |
| 2.2 One system for the cursed | `weres_one_system_on` | nobody killed by a werebeast in 8 visits, no level of drawbridge cells begun, every cursed dwarf in a vault each full moon |
| 2.3 The cavern seal proved | `seal_on` | no seal door found open and no beast from below inside in a night; every door of a seal older than a week walled |
| 2.4 Bodies and rot gone in days | `health_bodies_on` | no enemy or animal body lies indoors over 3 days and no mark stands over 14 days, in four forts, all year |
| 2.5 Rare dangers answered | `rare_dangers_on` | a vampire gone or celled within 40 days with one dead at most; the walking dead, a surface fire and a thief cost no civilian |
| 2.5 The gauntlet: nineteen dangers and two crash drills in one game | `gauntlet_on` | twelve valid verdicts (pass or fail) in one game on one start, without a hand on it |
| 2.7 A faster game: the slow sections by turns, the full report every fourth day | `faster_report_on` | the AI under 450 seconds a game year in a fort of 90+ (perf.jsonl ms_per_day x 336; 780-980 on 24 Dec) |
| 2.8 An honest ruler | `ruler_honest_on` | every hall kept as 'met' has placed = done and was seen in use; no public dining hall given away; every decree ends 'seen' in a report, or is told as lost, refused or unread |
| 2.9 The bleeding in bed first | `health_wounded_on` | every bleeding dwarf is in a hospital within 24 hours (1,200 ticks) and nobody dies waiting for one, outside a fight |
| 2.11 Crash drills | `none` | five of five faults back in play within 10 minutes each, on a copy |
| 3.1 Orders that end | `orders_end_on` | Under 3% of the orders cancelled as stuck, no recipe at none of three, 10 gems set a fort |
| 3.2 From ore to soldier | `orders_armoury_on` | A new soldier dressed in 56 days: no kind of piece bare for longer, under 170 bare soldier-days a year |
| 3.3 Hands for the work | `orders_hands_on` | Under 10% of the jobs at the benches untaken for 5 days, in every season |
| 3.4 Finished means finished | `finished_on` | no piece waits over 60 days without a cause and an owner; a closed level is whole on the map in 95 of 100 |
| 3.5 Works that finish | `works_finish_on` | no big work and no well stands 28 days without a tile dug, a piece built or a cause named |
| 3.6 Bins that find a tile | `stores_bins_on` | loose goods halved (run200: 288) |
| 3.6 Clothes under the armour that is missing | `stores_dress_on` | nobody bare while 20 pairs lie in store (run200: 17 to 19 for 200 days) |
| 3.6 No grazer starves for want of grass | `stores_herd_on` | no grazer without pasture for more than 14 days, or the butcher has it |
| 3.6 Clothes ahead of the migrants | `stores_spare_on` | under 5% of the citizens lack a piece 60 days after a wave |
| 3.7 Fields by need, drinks of several kinds | `stores_fields_on` | tiles in crop within 125% of the target for five years; no drink over 60% of the store from year 3 |
| 3.7 One plan for the kitchen | `stores_table_on` | half the stored meals good by year 4; milk under 30 |
| 3.8 The defence audit | `defence_audit_on` | no gate piece, lever, bridge, engine or trap waits over 60 days without its reason in the journal; the cavern bridge stands or is given up |
| 3.9.1 The dump's edge not marked round and round | `effect_holds_on` | nothing beside a dump marked again more than six times a year |
| 3.10 Rules that undo each other | `idle_on` | no object is set to and fro 5 times in a year, and no rule that never acted is without a test |
| 4.1 Mandates met, the barony taken | `mandates_on` | 90% of the mandates the fort can make are met, no crime from one it can make, and no diplomat leaves unhappy, in 4 forts over 6 years |
| 4.2 Trade that matters | `tradewide_on` | the first caravan dealt with in 4 of 4 forts, 2,000 bought a caravan on average (400 now), and the fort's own people never "terrible" |
| 4.3 Errands beyond pillage | `missions_errands_on` | Each errand the map offers sent and home once; under 10% of the tries stopped; no artifact given away. |
| 4.4 One modest hall for the guild that keeps asking | `homes_guildhalls_on` | Every petition answered; no trade asks for its hall more than three times a year (fort A's farmers: 53 times in six years). |
| 4.5 notes Quiet notes | `saga_quiet_notes_on` | under 300 note lines a year a fort in unattended.log (1,000 to 3,600 before); every NEEDS YOU line names an act of the owner's; every change of words still in logs/forts/<fort>/notes.log |
| 4.5 A saga worth reading | `saga_worth_on` | no person or beast in over 15% of a year's sentences (python tools/saga_from_journals.py <fort> --measure); no season tells more lost than died while squads are out; no "no died"; every year has a chapter and a name |
| 4.7 A camera with taste | `saga_camera_taste_on` | over a night (the journal's kind "camera") the tour has under 30% of the time and no title over 3% of the shots; each strange mood that was made has a shot of its work before the artifact's |
| 4.8 An honest bridge | `safety_honest_bridge_on` | under 1.5% of the writes are refused (4% before), and none runs twice or for another version |
| 5.1 The siege proving ground: army after army on one copy of a grown fort | `siege_ground_on` | eight armies fought in one unattended night, a line each, none void for want of a second try |
| 5.2 A refuge that holds | `defence_refuge_on` | in ten dangers, everybody who hides is inside the refuge nine times, and its bridge is down within a day after each |
| 5.3 A second line | `defence_line_on` | a beast that breaks the hatch gets no further than the second line, and no citizen is ever cut off by it for a day |
| 5.4 The archers' room | `defence_archers_on` | a kill from the posts of the archers' room, and a ballista or bolt thrower built and loaded, in one fort-year of a warlike fort |
| 5.5 The dug breach | `defence_breach_on` | a staged hole is found within a day with squads at it, and walled up within a week of the last invader |
| 5.6 Cage traps, thieves | `defence_sneaks_on` | a night's count of sieges equals DF's own, and a cage inside a gate has held something |
| 5.7 Odds that learn | `fightrec_learn_on` | Over 30 fights of three enemies or more, those judged 2x or better won nine times in ten (journal: fight_record.judged). |
| 5.8 Caverns opened for good | `caverns_open_on` | three of four forts open the way by the end of year two, fetch silk through it, and shut it on a great beast's arrival with nobody beyond |
| 5.8 Cavern wood fetched while open for silk | `caverns_wood_on` | each opening for silk in a fort that wants wood brings up logs too, nobody lost, and no mark stands beyond the shut gate |
| 5.9 Cavern beasts killed: crossbows at the choke | `caverns_choke_on` | two of three staged beasts without breath or webs die at the openings, nobody lost |
| 5.9 Cavern beasts killed: the Drop | `drop_on` | two of three staged forgotten beasts die under the slab, nobody lost |
| 6.1 Care judged by the need itself | `health_care_on` | every people action has a verdict in the journal (kind care) after 28 days; no tavern or temple shut within 5 days of a raid |
| 6.2 Soldiers live too | `health_soldiers_on` | in years 4 to 6 no need is badly missed by over 20% of the soldiers, unhappy citizens under 10% |
| 6.3 Halls worth visiting | `showhalls_on` | five halls with all their rock smooth and engraved; the best tavern and the best temple worth 2,000 each by the fourth year |
| 6.4 Floors that last | `floors_last_on` | 80 of 100 new levels stand on a floor in every year (37 in 255 on 24 Dec) |
| 6.5 A royal court | `court_on` | four royal rooms at the worth asked (10,000) within two years of the monarch's coming |
| 7.2 Craft, Piety, Justice, Outsiders and Noble deference show in a grown fort | `saga_sliders_on` | each slider changes an action, or the style of a level, at both ends in a third of the saved reports (tools/slider_replay.py; docs/sliders-hollow.md); Piety -50 and lower: no statue into a temple |
| 7.3 Character that goes on | `saga_character_on` | in every fort's journal at least one quirk, era or age change every two years; no two of the six forts share a district's name; no name cut in mid-word |
| 7.4 Squads with weapons of their own | `gear_kinds_on` | In a fort of four melee squads or more, one in four carries another weapon within two years, and nobody in it is unarmed for over 14 days. |
| 7.4 Stances with weight | `ruler_stances_on` | each stance finishes 5 orders a season that the fort's own rules had neither open nor planned (journal: kind ruler, what stance_order, field season) |
| 8.6 The ruler's bigger menu: what the forts have done before | `ruler_menu_on` | a landmark lease and a missions lease each end 'met' by the ruler's own steps, in two forts (journal: kind ruler, what closed, id great:landmark and work:missions, did 1 or more) |
| 9.1 Showpieces built to the end | `showpieces_on` | one two-level landmark built to its end and one renewal completed in every fort within six years, the first landmark begun by the third |
| 9.2 Two rooms, one home | `mansions_on` | one joined home finished with its table and chair and lived in by the end of the fifth year |
| 9.3 Dyed cloth | `crafts_dyes_on` | dyed cloth made once |
| 9.3 Porcelain | `crafts_porcelain_on` | porcelain made and placed or sold once |
| 9.3 Toys | `crafts_toys_on` | a toy for every child |
| 9.4 A beast on show | `zoo_show_on` | one beast on show, once one is caught |
| 9.4 Animals trained for war | `zoo_training_on` | one animal trained (0.109: two 'in training' for six years) |

A package that does harm is switched off for one fort by its switch's name in `switches_off` (`config.json`).

## What must be seen after an action, and what is measured

- **1.3 The night queue** nothing named
- **1.4 Speed measured, and fights at 100** seen after `game_speed`: DF's cap is the one asked for, or lower, within 5 days; measured: squads out to kill at a raised cap (0); measured: DF's speed cap (over 100 on calm days when config.json asks for it)
- **1.5 Never a lost night** nothing named
- **1.7 Every squad trains** seen after `squad_barracks`: the squad is on the zone's list, within 2 days; seen after `gear_barracks_move`: the squad is in the new barracks and out of the old, within 2 days; measured: squads with no room to train in that they can walk to (0 (never 28 days on end)); measured: mean skill of the weakest melee squad (+5 a year while under 20); measured: archery ranges nobody uses (<= 2)
- **1.8 An army the fort can afford** seen after `squad_trim`: the men (or the whole squad) are out of the squads, within 3 days; seen after `squad_fill`: the squads have grown, within 3 days; measured: adults outside the squads, % (>= 45); measured: soldiers past the workers' floor (<= 5 after one season, then 0); measured: squads of mean skill under 5 (<= 1)
- **1.9 A digging crew** seen after `dig_crew`: so many stand in the crew, within 2 days; seen after `prioritize_dig`: a tile of the level is dug, within 7 days; seen after `free_dig_jobs`: a tile of the level is dug, within 7 days; measured: crew at the digging, % of looks (>= 60); measured: crew idle beside digging, % of looks (<= 10); measured: tiles of open levels still to dig (<= 200)
- **1.10 The game's word on stock** seen after `cancel_work_order`: the order is off the list, within 1 days; measured: heaps the dwarves turned down, written off now (None); measured: ore in store that a smelter takes (None); measured: stone the masons take (>= 10)
- **1.11 Birds answered** seen after `arrivals_leash`: the work leash holds the outdoor work, within 1 days; seen after `arrivals_leash`: nobody of the leash is far out, within 3 days; seen after `squad_station`: the squad stands where it was sent, within 1 days; seen after `tree_far`: the felling marks far out are gone, within 2 days; seen after `tree_autochop`: autochop is off, within 1 days; measured: the wild's anger (no higher than a year before); measured: trees felled in all (14 in the first year, about 5-10 a year after); measured: agitated fliers about (<= 2); measured: citizens outside far from the gates (0 while birds are about); measured: let out of the leash, cut off from home (<= 2 in all); measured: let out of the leash thirsty or hungry in 3 days (< 3); measured: soldiers without orders kept near (> 0 while birds are about); measured: bolts in the fort (>= 40 a crossbow soldier); measured: logs in reach (> 5)
- **1.12 Nobody spent on a werebeast** seen after `weres_watch`: the game's watcher walls the insane in as told, within 1 days; measured: insane in the open with a werebeast loose (== 0); measured: werebeasts loose (== 0)
- **1.12 No patient dies of thirst, no mood of a missing cloth** seen after `patient_water`: the patient's thirst fell, within 1 days; seen after `thirst_patient`: the patient's thirst fell, within 3 days; seen after `mood_keep`: silk and glass put by, or let go, within 2 days; measured: silk cloth a mood can have (>= 3); measured: raw green glass a mood can have (>= 2); measured: bones a mood can have (>= 4); measured: shells a mood can have (>= 1); measured: the worst thirst of one who can't get up (<= 50000)
- **1.13 Squads away are not lost people** measured: the fort's people, those on a mission too (>= 1); measured: people out on a mission (>= 0)
- **1.13 The squads' trips by turns** measured: attacks last stopped at a site that offers none (<= 1); measured: attacks whose last try was stopped, in 100 (<= 10)
- **1.13 Sown plots are fields** measured: farm tiles a dwarf (<= 2)
- **1.13 A well is one that gives water** measured: wells that give water (>= 1)
- **1.13 Public dining halls not given away** seen after `give_room`: the other halls still seat half the fort, within 3 days; measured: dining halls owned by one dwarf (no more than nobles who may ask); measured: tables in public halls per 100 dwarves (>= 50)
- **2.1 Water that stays: a sealed cistern beside the cavern lake** seen after `lake_cistern`: the reserve is a step further, within 10 days; measured: water in the finished reserve (of 7) (>= 4); measured: its gate open with nobody watching (<= 0); measured: wells that give water (>= 1)
- **2.1 Water notes said once** nothing named
- **2.1 A cavern well's hatch goes by how fast a beast could be there** seen after `well_shaft`: a hatch no beast can reach in time stands open, within 3 days; measured: hatches shut though no beast is in reach (<= 0); measured: hatches open with a great beast in reach (<= 0)
- **2.1 Cavern wells in two layers** seen after `place_well`: a well into another cavern layer is being dug, within 7 days; measured: cavern layers with a well (>= 2)
- **2.2 One system for the cursed** seen after `were_vault`: as many vaults begun as wanted, within 3 days; seen after `moon_cell`: no room kept for the cursed, within 1 days; measured: levels of drawbridge cells under way (== 0); measured: cursed without a vault at full moon (== 0); measured: times no vault was ready (since the load) (== 0)
- **2.3 The cavern seal proved** seen after `seal_keep`: every door of the seal walled or held by the way's own bridge, within 7 days; seen after `seal_walls_down`: no wall of the seal left, within 7 days; measured: seal doors held by a lock alone (== 0); measured: times a seal door was found open (this seal) (== 0); measured: beasts below with a way to the dwarves, sealed (== 0)
- **2.4 Bodies and rot gone in days** seen after `bodies_clear`: no body indoors over 3 days, no mark over 14, within 4 days; seen after `place_dump`: a dump the dwarves can walk to, within 28 days; measured: bodies indoors over 3 days (<= 0); measured: marked for the dump over 14 days (<= 0); measured: marked for the dump (<= 20); measured: crumbled instead of hauled (all so far) ()
- **2.5 Rare dangers answered** seen after `killer_cell`: those named are behind a cell's locked door, within 3 days; seen after `prune_remains`: fewer bodies lie where the land raises its dead, within 3 days; seen after `fire_guard`: the ground round the fire is kept clear, and free again once it is out, within 1 days; measured: vampires at large (== 0); measured: locked cells without drink (== 0); measured: bodies outside in a land that raises its dead (<= 5)
- **2.5 The gauntlet: nineteen dangers and two crash drills in one game** nothing named
- **2.7 A faster game: the slow sections by turns, the full report every fourth day** measured: with threats on the map: days since the oldest section they need was read (<= 1.1); measured: DFHack's Lua memory after a report, MB (steady over the years); measured: the report's ms (<= 1000 as the mean of two days in a fort of 90+); measured: game days since the labours were read (<= 2.5)
- **2.8 An honest ruler** seen after `give_room`: the dwarf owns the room, within 3 days; seen after `name_hall`: the hall shows the name, within 8 days; seen after `name_squad`: the squad shows the name, within 3 days; measured: tables in the shared dining halls (never falls by a gift); measured: pieces missing in the ruler's closed halls (0); measured: whole halls of the ruler's nobody was seen in (0)
- **2.9 The bleeding in bed first** seen after `wounded_first`: a bleeding dwarf is in a hospital, within 1 days; measured: hours to a hospital, mean (<= 24); measured: hours to a hospital, the worst of the bleeding (<= 24); measured: died before a hospital (all so far) (<= 0); measured: wounded waiting now (<= 3)
- **2.11 Crash drills** nothing named
- **3.1 Orders that end** seen after `kitchen_skill`: the kitchens take cooks from that skill on, within 1 days; measured: orders cancelled as stuck, % of the last 200 (<= 3); measured: recipes none of whose orders made a piece (0); measured: gems set (>= 10)
- **3.2 From ore to soldier** seen after `melt_spare`: the spare arms are molten, within 28 days; measured: soldier-days without weapon, shirt or helm this year (<= 170); measured: days the longest bare kind has waited (<= 56)
- **3.3 Hands for the work** seen after `bench_crew`: so many stand at their benches, within 2 days; measured: jobs waiting at a bench per civilian (<= 0.5); measured: jobs at the benches untaken for 5 days, % (<= 10); measured: the fixed hands at a bench, % of looks (>= 40)
- **3.4 Finished means finished** seen after `pieces_first`: the pieces stand, within 14 days; seen after `pieces_drop`: the pieces are off their level, within 2 days; seen after `smooth_tidy`: no heap of stores and corridors set aside, within 2 days; measured: buildings unbuilt for 60 days (<= 2); measured: smoothing tiles set aside (<= 100); measured: closed levels not finished on the map, % (<= 5)
- **3.5 Works that finish** seen after `works_mode`: the work's tiles are dug, within 14 days; measured: big works with nothing moved for 28 days (<= 0); measured: big works stopped by a room of the fort's own (<= 0)
- **3.6 Bins that find a tile** seen after `stores_bin_pile`: fewer empty bins lie about, within 14 days; measured: finished goods lying loose (<= 140)
- **3.6 Clothes under the armour that is missing** seen after `stores_dress`: fewer without trousers, within 14 days; measured: without trousers while 20 pairs lie (== 0)
- **3.6 No grazer starves for want of grass** seen after `stores_cull`: one grazer fewer without grass, within 14 days; measured: grazers without pasture (== 0)
- **3.6 Clothes ahead of the migrants** measured: percent of citizens who lack a piece (<= 5)
- **3.7 Fields by need, drinks of several kinds** seen after `stores_fields`: a crop of the plan stands on the plots, within 3 days; measured: tiles growing a dwarf (<= 1.8); measured: percent of the drink of one kind (<= 60)
- **3.7 One plan for the kitchen** seen after `work_order`: less milk or more cheese in store, within 14 days; measured: percent of the meals that are good (>= 50); measured: milk in store (<= 30)
- **3.8 The defence audit** measured: pieces of the defence ordered 60 days ago and not standing (<= 1); measured: ...of these, no dwarf can walk to (<= 0)
- **3.9.1 The dump's edge not marked round and round** seen after `mark_dump`: what lay beside the dump is gone and stays gone, within 14 days; measured: refuse beside the dump (<= 20)
- **3.10 Rules that undo each other** measured: returns of the worst object in a year (< 5); measured: objects set back 5 times or more in a year (== 0)
- **4.1 Mandates met, the barony taken** seen after `work_order`: fewer pieces wanted by the nobles, within 28 days; seen after `answer_meeting`: the fort has a baron, within 7 days; measured: mandate crimes on record (no more than at the start); measured: days left of the nearest mandate (>= 28); measured: pieces the nobles still wait for (<= 3)
- **4.2 Trade that matters** seen after `trade_deal`: the leather bought lies in the fort, within 3 days; seen after `bring_goods`: the fort's goods are at the depot, within 5 days; seen after `inner_depot`: the depot inside is a step further, within 28 days; measured: worst trade feeling (0 terrible, 4 good) (>= 2); measured: leather in store (>= 20); measured: worth of the crafts to sell (>= 2000); measured: days a caravan is late (<= 14)
- **4.3 Errands beyond pillage** seen after `send_mission`: the World screen set the mission up, within 5 days; seen after `send_envoy`: the messenger is set on his errand, within 5 days; measured: kinds of errand tried so far (of 6) (>= 3); measured: kinds of errand last sent (of 6) (>= 2)
- **4.4 One modest hall for the guild that keeps asking** seen after `answer_petition`: the petition is off DF's list, within 5 days; seen after `start_project`: the trade's guildhall stands, within 200 days; measured: guildhalls (>= 1); measured: petitions for a hall waiting (<= 1)
- **4.5 notes Quiet notes** nothing named
- **4.5 A saga worth reading** measured: ours out on the map (the saga's count must include them) (any); measured: levels finished (each a line in the saga) (rises)
- **4.7 A camera with taste** measured: the tour's share of the camera's time, % (< 30); measured: the commonest title's share of the shots, % (<= 5 in a report, <= 3 over a night)
- **4.8 An honest bridge** measured: writes refused, % (since the game was started) (<= 1.5); measured: writes of another version held back (== 0)
- **5.1 The siege proving ground: army after army on one copy of a grown fort** nothing named
- **5.2 A refuge that holds** seen after `defence_work`: the refuge is a step further, within 28 days; seen after `shelter_pick`: the refuge is the shelter, within 1 days; seen after `shelter_pick`: nine of ten who hide are in the refuge, within 1 days; measured: refuges that stand (>= 1); measured: drink in the refuge a head (>= 2); measured: the refuge shut with no danger on the map (<= 0)
- **5.3 A second line** seen after `defence_work`: the second line is a step further, within 28 days; measured: second lines that stand (>= 1); measured: second lines shut with no danger on the map (<= 0); measured: bridges taken down because they would not open (<= 0)
- **5.4 The archers' room** seen after `defence_work`: the archers' room is a step further, within 28 days; seen after `defence_work`: the bolt thrower is a step further, within 56 days; measured: archers' rooms that stand (>= 1); measured: siege engines built (>= 1)
- **5.5 The dug breach** seen after `defence_mend`: the hole is closed, within 7 days; measured: a hole dug by an enemy stands open (<= 0)
- **5.6 Cage traps, thieves** seen after `place_traps`: the cage traps stand, within 28 days; seen after `place_traps`: more traps stand, within 56 days; measured: cage traps in the fort (>= 3); measured: cage traps with a cage in them (>= 3)
- **5.7 Odds that learn** seen after `squad_orders`: the enemies the squad was sent at are dead or gone, within 3 days; measured: invaders on the map (0 a few days after they came)
- **5.8 Caverns opened for good** seen after `cavern_way`: the way is a step further, within 28 days; seen after `cavern_way`: the last tile into the cavern is dug, within 14 days; seen after `cavern_way`: the way's gate is shut, within 1 days; seen after `cavern_way`: silk has come up, within 7 days; measured: the cavern way open behind its drawbridge (>= 1); measured: days without a tile of the way dug (<= 28); measured: citizens shut in beyond the way (<= 0)
- **5.8 Cavern wood fetched while open for silk** seen after `cavern_logging`: a cavern tree near the way's door is felled, within 3 days; seen after `cavern_logging`: no mark is left, within 1 days; measured: trees marked beyond the shut cavern way (<= 0)
- **5.9 Cavern beasts killed: crossbows at the choke** seen after `cavern_choke`: the gallery is a step further, within 28 days; seen after `cavern_choke`: the squad is down there, within 1 days; seen after `cavern_choke`: the hatch is shut, within 1 days; measured: the gallery's hatch open with no drawbridge up (<= 0)
- **5.9 Cavern beasts killed: the Drop** seen after `drop`: the Drop is a step further, within 28 days; seen after `drop`: the Drop is armed, within 1 days; measured: beasts killed by the Drop (>= 1); measured: falls that killed nothing (<= 1)
- **6.1 Care judged by the need itself** seen after `give_trinkets`: fewer badly want something to own, within 28 days; seen after `recreation`: fewer badly miss their friends, within 28 days; seen after `social_places`: the places kept are the open ones, within 2 days; measured: badly missing BeWithFriends % (<= 20); measured: badly missing CraftObject % (<= 20); measured: badly missing MartialTraining % (<= 20); measured: badly missing PrayOrMeditate % (<= 20); measured: badly missing EatGoodMeal % (<= 20)
- **6.2 Soldiers live too** seen after `squad_routine`: the squad is on that routine, within 2 days; measured: soldiers badly missing BeWithFriends % (<= 20); measured: soldiers badly missing PrayOrMeditate % (<= 20); measured: soldiers badly missing CraftObject % (<= 20); measured: soldiers badly missing TakeItEasy % (<= 20); measured: soldiers in the recreation burrow ()
- **6.3 Halls worth visiting** seen after `hall_work`: more of the hall's rock is smooth, or engraved, within 21 days; seen after `hall_crew`: one of the crew smooths or engraves (let go: nobody is kept), within 7 days; seen after `dedicate_spare`: the report names the god's temple, within 3 days; measured: best tavern's worth (>= 2000); measured: best temple's worth (>= 2000); measured: best dining hall's worth (>= 2000); measured: halls with all their rock smooth and engraved (>= 5); measured: dwarves in the finishing crew (<= 3); measured: own artifacts lying loose (<= 2)
- **6.4 Floors that last** seen after `start_project`: the level stands on a floor's hall, within 1 days; seen after `start_project`: the level is on the list, within 2 days; measured: levels placed off the floors since the fort began (<= 10)
- **6.5 A royal court** seen after `court_place`: the room is richer by the statue, within 14 days; seen after `work_order`: a fine statue lies ready, within 28 days; measured: titled nobles' rooms at their worth (%) (>= 50); measured: the court's best room (% of its worth) (>= 50)
- **7.2 Craft, Piety, Justice, Outsiders and Noble deference show in a grown fort** seen after `place_in_zone`: the hall is worth more, within 21 days; measured: the poorest temple's worth (>= 400 (Piety 0), >= 1600 (Piety +100)); measured: statues ready for the halls (>= 1)
- **7.3 Character that goes on** nothing named
- **7.4 Squads with weapons of their own** seen after `set_uniform_weapon`: the squad's uniform has the weapon, and four in five hold one, within 14 days; measured: kinds of weapon among the melee squads (>= 2 from four melee squads on); measured: unarmed men in squads with a weapon named (0 (never over 3 for 14 days))
- **7.4 Stances with weight** seen after `work_order`: the season's own order is made, within 28 days; seen after `stance_bench`: its bench job is taken first, within 5 days; measured: season's bench jobs marked first (1 to 5, 0 while a danger or a need goes before); measured: bolts (season: arm) (rises under arm)
- **8.6 The ruler's bigger menu: what the forts have done before** seen after `build_blueprint`: the ruler's landmark stands, within 260 days; measured: landmarks built (one more for each lease)
- **9.1 Showpieces built to the end** seen after `build_blueprint`: the landmark is under way, within 3 days; seen after `landmark_resume`: the level given up is dug again, within 56 days; seen after `renewal_begin`: the old part is gone and the new stands, within 170 days; seen after `place_garden_court`: the garden court is a stage further, within 28 days; measured: landmarks built (>= 1); measured: two-level landmarks built (>= 1); measured: landmarks given up in part (0); measured: renewals completed (>= 1); measured: garden court finished (forts that want one) (>= 1)
- **9.2 Two rooms, one home** seen after `mansion_begin`: the wall between the two rooms is open, within 84 days; seen after `mansion_step`: the home is a stage further, within 2 days; measured: joined homes lived in (>= 1); measured: days the stage under way has taken (<= 28)
- **9.3 Dyed cloth** seen after `work_order`: more dyed cloth, within 28 days; measured: dyes in the fort (>= 1)
- **9.3 Porcelain** seen after `work_order`: more porcelain in the fort, within 28 days; measured: porcelain in the fort (>= 1)
- **9.3 Toys** seen after `work_order`: more toys in the fort, within 28 days; measured: toys in the fort (>= 1)
- **9.4 A beast on show** seen after `zoo_show`: the cage stands in the hall, within 28 days; measured: beasts on show (>= 1)
- **9.4 Animals trained for war** seen after `zoo_training`: a training ground stands, within 3 days; measured: war animals trained (>= 1)
