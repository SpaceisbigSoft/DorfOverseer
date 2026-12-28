# The release plan against the code of 0.118 (26 Dec 2026, brought up to date on 27 Dec)

Each of the 80 packages of [release-plan.md](release-plan.md), held against the code of `dev-0.118`, the reports of the lanes, [unseen.md](unseen.md) and the logs.
Brought up to date on 27 Dec, 19:30, with every game since: the ninth game and the night (26 Dec 21:19 to 03:05), the day's two goes (13:42 to 16:19, 16:37 to 18:58). They played 0.117 (till 23:10) and 0.118; what was mended after each is unplayed.
Before: 20 seen, 38 built and unseen, 9 off, 7 open, 6 the owner's. After: 27, 30, 9, 8, 6.
New among the seen: 3.9, 4.1, 4.4, 5.4, 5.6, 6.3, 7.1, 7.3. Taken back: 2.4 (from seen to open: the fort's own dead, counted since 0.118, lie for months). 4.2 went from unseen to open.

| State | Packages | Which |
| --- | --- | --- |
| Seen | 27 | 1.1, 1.2, 1.6, 1.8, 1.9, 1.11, 1.13, 2.5, 2.6, 2.10, 3.4, 3.5, 3.8, 3.9, 3.10, 4.1, 4.4, 4.5, 4.8, 5.4, 5.5, 5.6, 6.1, 6.3, 6.4, 7.1, 7.3 |
| Built, unseen | 30 | 1.3, 1.4, 1.5, 1.10, 1.12, 2.2, 2.7, 2.8, 2.9, 2.11, 3.1, 3.2, 3.3, 3.7, 4.3, 4.7, 5.1, 5.7, 5.8, 6.5, 6.6, 7.4, 8.1, 8.2, 8.6, 9.1, 9.3, 9.4, 10.4, 10.5 |
| Off as shipped | 9 | 2.1, 5.2, 5.3, 5.9, 6.2, 8.3, 8.4, 9.2, 9.5 |
| Open | 8 | 1.7, 2.3, 2.4, 3.6, 3.11, 4.2, 7.5, 10.1 |
| Needs the owner | 6 | 4.6, 4.9, 7.2, 8.5, 10.2, 10.3 |

- **Seen**: what the milestone asks stands in a log, for the forts that were played (first years, and fort B in year 257). Where no game is needed, a tool or a test shows it: that is said.
- **Built, unseen**: the way from the ask to the effect is there in the code, and no log shows the milestone, or the logs missed it and the mend is newer than they are.
- **Off**: built, and shut off as shipped; the switch and its danger are named.
- **Open**: a part has no working cure, or its cause is not known.

How the way was traced: for each of the 257 kinds of action the packages promise something of, the brain sends it, the bridge has it, and the report field its check reads is written (`tools/dead_rules.py`, 0 hits; one check waited for an action nobody sends, mended; two actions the tool can't follow, `patient_water` and `dedicate_spare`, stand in the logs). Followed line by line by hand: the barony, the petitions, a squad trained in part, gems, renewals, masterpieces. For the rest I rely on the lanes, which followed their own whole.

Logs: `033830 j293` is line 293 of `journal.jsonl` of the run `scn-20261226033830-...`, `e42` line 42 of its `effects.jsonl`. "g7", "g8": the seventh and the eighth game's result folders.
Of 26 and 27 Dec the run's time alone is given (`231208 j.2:869`: line 869 of `journal.2.jsonl`; 20 to 24 hours are 26 Dec, the rest 27 Dec), and a scene's verdict by its time in `window.log`. 231208 and 134249 are the two runs of armies on fort B.

## The packages

### Release 1, 0.110: Eyes and hands

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 1.1 | Room to build side by side | seen | no game needed: `tools/merge_up.py` renews the pins; all lanes of 0.118 were joined within hours (`git log --merges`) | - |
| 1.2 | Morning report | seen | no game needed: run today on the night of 24 Dec it puts the wall tiles 1st (`fortify_post`, 1,223 times), the barracks 5th, B's cavern way 6th | - |
| 1.3 | Night queue | built, unseen | `Start a night of tests.bat` to `night_slots`, `night_queue`, `scenario_bench` `long`: four slots ran on stand-ins (rep117/nightq). Not by it: `many_games.py` kept four places busy for 3.9 hours on one start (night, many.log 23:12 to 03:05) | `Rehearse the night.bat`, then the night plan of 0.117 |
| 1.4 | Speed measured | built, unseen | no cap was ever measured: every logged game ran at 100 | `tools/measure_speed.py` on the PC: caps 100, 200, 300, alone and beside three games; one twin pair |
| 1.5 | Never a lost night | built, unseen | no start by the watchdog in any log; 300 s instead of 600 since 0.118 | watchdog installed, one `keeper.py` ended; a `drill` job |
| 1.6 | Effect ledger, first half | seen | 033830 e10 on: 1,391 seen, 75 never over the fourteen runs | - |
| 1.7 | Every squad trains | open | rooms: 033830 e42; `archers` passed at the second go (17:32:46: 305 points a man in 30 days held on training, 6.3 a bolt). Melee in two years: War-hold 7.4, Garden fort 8.6 (134355, 134501, last `army_skill`) | the Monastery's squad 569 days without a room or training (004531, last `army_skill`); B's archers lost 0.3 and 0.8 in their last season in play (231208, 173250). Next: `gear_bolts_stock_on` in a `long`; a room for a peaceful fort's few soldiers. Tonight's Monastery of four years shows the second |
| 1.8 | An army the fort can afford | seen | 033830 e163: 66 to 51 soldiers; over the type's floor in 13 of 14 runs | the Monastery had 1 of 2 guards for 114 days: mended, unseen. The War-hold had 8 of 15 wanted after two years, for want of iron (lane d-years3), mended |
| 1.9 | A digging crew | seen | crew at 76 to 91% of looks in eleven new forts (`dig_month`, middle), 1,323 tiles dug a year at the least (`tools/working_state.py`); B 57 and 64% | B in the second run of armies: 57%, 60 wanted |
| 1.10 | The game's word on stock | built, unseen | 033830 e64: refused orders let go; B smelts | fort A's other ore, the milestone: `long` on a copy of A |
| 1.11 | Birds answered | seen | g8 window.log 15:36:14 `birds: PASS`, nobody dead; the work leash holds, 040509 e30 (on 0.109 it was refused 109 of 109 times) | - |
| 1.12 | Cheap deaths | built, unseen | moods: B's silk 033830 e74; eight of 62 moods of the night failed for silk or raw glass. 26 and 27 Dec: 60 of 67 moods made something (many are the same one on copies of B); the seven others lacked bars, silk, a log, yarn, a gem, bones (212008 j:1494) | bought silk and glass now count: `found`, two autumns, `mood_keep` 3; a were: `were_visitor` |
| 1.13 | Small cures | seen | halls 051522 e669; squads away 033830 j294; no site without a raid asked again | farm tiles 3.4 a dwarf, 2 wanted |

### Release 2, 0.111: The old killers

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 2.1 | Water that stays | off | hatch by reach: seen, 040509 e14. The sealed reserve: `reserve: PASS` 21:44:26 (106 days), `reserve_destroyer` 21:52:09, `reserve_low` 21:59:55 | `water_reserve_on` off till `reserve_beasts` passes: failed twice (22:43:24, 18:06:15, the rooms' repair walled up its gallery, mended): tonight. B's well gave water in 29% of looks (134249) |
| 2.2 | One were system | built, unseen | vaults: 062648 e506, 211 stays in the night's forts, no breakout. Four visits of a wild were since: nobody dead (215530 j:759, 004531 j:797, 134249 j.1:304, 163930 j:984) | four visits more |
| 2.3 | The seal and the gates | open | a beast in the caverns 12.1 days before the seal: g8 window.log 15:42:35; `seal_round: PASS` three times (01:38:16, 16:07:23, 16:42:29) | B's seal hatch at x131 y128 stands unwalled still: the lever of its well's shaft gate at x131 y129 stopped the walls (134249 states/259-spring `seal_walls.rows`), and "3 at most" those of x134 y121. Built, not played (`seal_pocket_on`): walls round hatch and lever, up to 8 |
| 2.4 | Bodies and rot gone | open | no marked body over 3 days: 051522 e166. **The fort's own dead are another matter**, counted since 0.118 (`bodies.own`) | one of ours lies indoors in B for 710 days (231208 states/259-autumn), 100 in the Deep mine (163719), 34 in the Monastery (004531), nobody on a job for it; `tomb_no_job` 1 to 7 in B: DF gave a tomb and no job, why is not known |
| 2.5 | Gauntlet | seen | g8 window.log 15:44:29 `6 valid verdicts of 6`; more dangers in one game on 25 Dec (docs/unseen.md) | twelve valid ones in a single game: still none; the most was six |
| 2.6 | A replay that answers back | seen | no game needed: `tests/test_110_replay_answers.py` finds the barracks and the wall tiles by itself | - |
| 2.7 | A faster game | built, unseen | B with four games at once: 641 and 703 s a year over the two runs of armies, 411 to 655 in the others (`tools/read_game.py`); new forts 171 to 338; under 450 wanted | a grown fort for a year without armies, and the PC to itself |
| 2.8 | Honest ruler | built, unseen | no ruler has played since 0.109.4: no journal row of kind `ruler` | `ruler_scripted` |
| 2.9 | The wounded | built, unseen | 134249 traced one by one: of the 11 lost 8 were killed in the fight itself, 2 choked outside of their wounds, 1 bled 19 hours by the open way in at x108 y149, out of the shelter, no treatment asked till near the end; none for want of bed (5 free), water or doctor. 231208: 1 lost, choked outside. Another marksdwarf waited 215 hours, his job first seven times. 033830's eleven verdicts read unknown: only the bleeding were judged (mended in 0.118) | `breach`, `refuge_stocked`: `wounded.lost` with `cause`, `lived`, `foe`; the ledger's `why`; `reach` and `out` of one nobody carries; the note `rescue_out` "by an open way in" (0.118q) |
| 2.10 | Another kind of fort | seen | g7 found.json: Monastery `PASS` over a year, five other types beside it; six types for two years since (7.1) | - |
| 2.11 | Crash drills | built, unseen | on 25 Dec the killed overseer and keeper came back in the gauntlet; the five-fault drill never ran | a `drill` job with `["all"]` |

### Release 3, 0.112: Work gets finished

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 3.1 | Orders that end | built, unseen | stuck 0.5 to 5.4%, under 3 in 7 of 13 long runs; gems 10 and more in seven (`order_life.gems_set`, 96 in 231208). Both held in two, 004431 and 004531: 2.6% and 12, 0.5% and 23 | under 3% everywhere: hands and material are the causes; Merchant city 5.4% (163825) |
| 3.2 | From ore to soldier | built, unseen | B: 2 to 6 days (033830). New forts: 47 to 209 | `found` with a forge: `dress.days`, `army_gear` `given` |
| 3.3 | Hands for the work | built, unseen | untaken for 5 days: 7.7 to 40%, one run of 14 under 10. 26 and 27 Dec, season reports: 0 to 87%, mostly 5 to 30 (`order_hands.untaken_pct`) | one kitchen for its cook, shrubs marked once (0.118): `found`; `long` on B |
| 3.4 | Finished means finished | seen | 033830 e50; nothing unbuilt for 60 days in 13 of 14 runs, 4% of closed levels not whole | - |
| 3.5 | Works that finish | seen | 040029 e18: `dig_stale` 334 times seen, 40 never; longest untouched digging 4.5 days | - |
| 3.6 | Stores and clothes | open | clothes: B's bare went from 10 to 3 in 13 days (163930 `clothes_home`, 4 to 17 Galena), new forts have none. The jobs called off by a full hand: at most 471 at a look, not 2,516 (231208 states/258-autumn) | B's shops keep 327 to 479 goods in all 18 season reports, with 2 to 16 haul jobs, 25 to 36 pile tiles free in most and one bin in a job once: neither bins nor room are the limit; DF makes few jobs, why is not known. One to three stay bare beside free clothes |
| 3.7 | Farms and table | built, unseen | one drink 52 to 100% of the store, good meals 0 to 6%. 26 and 27 Dec: the commonest drink up to 95% (231521), under 60 in 4 of 13 long runs; good meals 0 of 13 | brews named for a week, bushes threshed (0.117), seed bans (0.118): B, 60 to 100 days |
| 3.6 | Stores and clothes | open | new forts hold. Bare men in B: up to 14% for 25 days beside 94 trousers; the cure was off till 0.118 and is unseen | B's shops keep 309 to 339 goods beside free tiles: cause unproven; `busy` could never read a bin in a job, so the bins are not ruled out (0.118f: `stores_watch.goods.filling` reads the jobs). The 2,516 jobs were no bin's: by the reports kept, one dwarf in the recreation burrow with his hands full, one cancel a tick; mended in `ai-full-hands`, unseen |
| 3.7 | Farms and table | built, unseen | one drink 52 to 100% of the store, good meals 0 to 6% | brews named for a week, bushes threshed (0.117), seed bans (0.118): B, 60 to 100 days |
| 3.8 | Defence audit | seen | 033830 j7 `defence_audit`; A's cavern bridge given up (night, A, 257-winter `bridge_given_up`) | - |
| 3.9 | Effect ledger, second half | seen | 91.4% judged over 60 runs of 26 and 27 Dec, 93.3% of the night, 92.6% of the first go by day (`tools/ledger_share.py`) | the two runs of armies alone: 88.6 and 89.3% |
| 3.10 | Idle and quarrelling rules | seen | at most four returns of one object a year; every idle rule has its reason and test (docs/idle-rules-0118.md) | - |
| 3.11 | What kills old forts | open | B played on to autumn 259, its tenth year (231208), 790 days: nine dead, eight by armies, one berserk | forts of years 8 to 12 without armies, several years: `long` on copies of C and A. Tonight's three forts of four years are young ones |

### Release 4, 0.113: The world outside, and a live ruler

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 4.1 | Mandates and barony | seen | mandates: four made, four met (212008 j:1459, 231208 j.2:291, 134249 j.1:1864, 173250 j:1581). The barony taken and given: 134249 j.1:21, 22; a baroness since. No liaison unhappy in the new forts or by day | in the night the same screen's button was not found, and a diplomat left unhappy twice (231208 j.1:224, 478; j:2073): the same code pressed "Elevate" by day, so it can fail again |
| 4.2 | Trade that matters | open | 37 deals; the most bought 3,588 (134501 j.1:2786), 2,790 (231208 j.2:389); 1,161 in a first autumn (015228 j:847) | our own people's feelings are **terrible** in B in both long runs (231208 j.2:2991, j:1788; 134249 j.2:2792), the elves' and the Saturnine humans' too by day (j.2:300, 1489); new forts lukewarm to cautious. No people rose without an envoy, eight envoyed stood at lukewarm or better, and no envoy can go to our own halls. Since 0.118 `trade.feel` reads DF's record of each caravan and more is given to our own; next: one autumn of B, journal `trade_record` |
| 4.3 | Errands beyond pillage | built, unseen | out and home: contact, raid, exploration (212008 j:1246, 1576), more trade (j:1792, 1963 "they agreed"; 31 yes, 29 no), pillage (231208 j.1:693, 1032), tribute, refused (j.2:1050, 1160) | peace: `first_peace`. Rescue, artifact: no target yet |
| 4.4 | The open fort | seen | guildhall stands: 040509 e539. DF's 2 accepts, "a guest was made a resident by it" (004531 j.1:1258, 163825 j:58): 17 residents in the Monastery; every petition answered, yes or no (463 to stay, 199 for a hall) | petitions already on DF's screen can only be declined; a guest room asked once, refused (004531 j.1:1317) |
| 4.5 | A saga worth reading, quiet notes | seen | 44 to 216 notes a year on replay, War-hold's played year 112; largest subject 13% | - |
| 4.6 | First live ruler | owner | built, checked on 52 reports without a token | his yes to the tokens (decision 7), then `ruler_night.py` |
| 4.7 | Camera and ruler in view | built, unseen | tour 14 to 25% in fifteen runs | names on halls and works on camera need a ruler: `ruler_scripted` |
| 4.8 | Honest bridge | seen | refused 0.5 to 1.9% in 13 runs, 11 under 1.5; none sent twice | War-hold's first year: 1.9 and 1.8 |
| 4.9 | Other ground | owner | thirteen lands drawn: every works planner gives a plan or a plain no | his three embark saves (docs/embark-saves-0118.md) |

### Release 5, 0.114: A fort that can be attacked

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 5.1 | Siege proving ground | built, unseen | five of eight fought in the night (02:25:27 `ground: VOID`), all won, 9 lost; six of eight by day (13:42 to 16:09), all held or cleared, 41 dead | eight with none void, under one dead an army: parleys take the rest. Mended since: the whole army counted, one gathering. Tonight `armies` |
| 5.2 | A refuge that holds | off | g8 window.log 15:58:59 `refuge: PASS`, 39 of 48 in at the end; it counts as once. Armies: 48 of 48 inside at army 3 (134241 armies table), 44 of 44 to 50 of 51 at the others | `defence_refuge_on` off till a second save, or one the fort dug itself, passes: people shut in or out |
| 5.3 | A second line | off | g7 walls.json: void, no ground on B; twice an army came in with every gate shut (14:43:09; night army 16) | `defence_line_on` off, people shut in or out: `line` on a cliff embark |
| 5.4 | The archers' room | seen | two killed from a post (night armies table, army 10), one by day (army 3). `thrower: PASS` 17:18:41, 25 bolts in it on day 2.69 with the stack the fort keeps for it; loaded for 700 looks in 134249 j.1:432 | the archers' room itself needs a rocky gate: refused at every gate of B; no kill by the thrower is known |
| 5.5 | The dug breach | seen | g8 window.log 15:32:17 `breach: PASS`: found on day 0.15, closed on day 2.15; g7 the same. Invaders inside were seen within 39 ticks (14:21:03) | who killed the five was luck: one Axe Lord |
| 5.6 | Cage traps, dogs, thieves | seen | five caught at army 3, two at army 8 (134241 armies table; window.log 14:21:03), then a cage room (134249 j.3:2116); dogs e53; the thief at night passed on 25 Dec | - |
| 5.7 | Odds that learn | built, unseen | 53 fight records of 26 and 27 Dec: at 2 to 1 and more 24 won, one lost (134249 j.1:2777), nine undecided | nine in ten of all, not of those decided; the brain counted 50 of an army of 166, mended: tonight `armies` |
| 5.8 | Caverns opened for good | built, unseen | `cavern_open: PASS` 16:58:01: the way shut on day 0.12 and stayed shut (2 dead in the first go, 21:29:19) | silk fetched by a fort of its own: `long` |
| 5.9 | Cavern beasts killed | off | `beast_choke` failed four times of four (the squad stood there from day 0.49, the beast lives: 17:04:28); the Drop: armed twice, no beast came in (21:48:13, 21:53:04), then never begun (17:30:55) | `drop_on`, `caverns_choke_on` stay off. Tonight `drop`, `choke`; if bolts can't kill, a new design |

### Release 6, 0.115: A fort worth living in

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 6.1 | Care judged by its effect | seen | 033830 j555: squad rest, prayer missed 34.8 to 19.0%, `helped`; friends' places given up on that word | - |
| 6.2 | Soldiers live too | off | half of the soldiers badly miss friends, a third prayer (fourteen runs) | the one cure left, `gear_life_share_on`, was off and on no list, so nobody could try it: on trial since today, `long` on B with and without; not on tonight's list |
| 6.3 | Halls worth visiting | seen | sixteen halls finished in one run (231208), the tavern worth 2,629 and the temple 3,563 (j.3:1817, 1855); seven in 134249 | a hall takes 105 to 148 days, two years' forts finish none to three |
| 6.4 | Floors that last | seen | 051522 e34: 83 to 100% of levels on a floor in six first years | later years, empty rooms used again: a `long` |
| 6.5 | A royal court | built, unseen | a titled noble since 27 Dec: the baroness of Hammerstirred, a bedroom worth 416 (134249 j.1:60) | no `court_suite_dig` in the 200 days after: a `long` on a copy of A (its queen), or a War-hold of four years |
| 6.6 | Craft for its own sake | built, unseen | craft need under 40% in every run; three copies in B's library (154429 state). Works of its own: 0. Masterpieces 232 in B, 2 to 30 in new forts (states, `citizens_taste`) | masterpieces: nobody counted them till today (`citizens_taste.masterpieces`); own works: two in fort A on 0.109 (night, 257), 0 in B: its scholars work all day, and a term an enemy cut short counted as a try (mended 0.118q): `long`, two years |

### Release 7, 0.116: Six different forts

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 7.1 | Six forts founded | seen | all six into their third year (676 days): War-hold 16:02:43, Garden fort 16:03:18, Hermit hold 01:34:07, Monastery 03:04:57, Merchant city 18:56:55, Deep mine 18:55:32, each `found: PASS` | the first Deep mine ran dry, 0.4 drinks a head (03:03:39): the cure is mended and unplayed, the second had soil. Tonight three types for four years |
| 7.2 | Every slider shows | owner | six ends mended on replay, unplayed; six under a third | his word on merging Craft, Depth and Farming's name (docs/sliders-hollow.md, decision 8) |
| 7.3 | Character that goes on | seen | 231208: Scholars' Hold in 257, the Age after the 17th Siege in 259 (j.3:2437, j:1402); new forts change in their third year (134501 j:624, 004531 j:1013) | older forts than ten years |
| 7.4 | Stances and squads with character | built, unseen | second weapon asked 040509 e368, five times in all. A stance: never | `long` with the ruler on, 84 days a stance |
| 7.5 | One look at the window | open | tabs drawn from saved reports, no cut text | pictures of the running window, Needs you and Camera: a fort running on his PC |

### Release 8, 0.117: Water, power, magma

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 8.1 | Works bench | built, unseen | `works_pump` 17:49:27, `works_power` 18:12:11, `works_forge` 18:18:57, `works_goods` 22:15:06 passed; one gate seen shut on a leak, 110 ticks (`works_magma` 18:43:09) | the other gates' leaks: tonight `works_irrigation_leak` (void), `works_forge_leak` (no verdict yet) |
| 8.2 | Brook works | built, unseen | the farm room flooded as designed and dried too slowly (`works_irrigation: FAIL` 18:34:05; `works_step` 18:58:06); a cistern from a laid brook reached 71 days, judged wrongly (17:01:52) | tonight `works_irrigation`, `works_step`, `brook`. The moat: void nine times, both scenes, B's gates have no room; another save |
| 8.3 | Pumps and power | off | both passed: a pump that fills (17:49:27), a windmill with 40 power for 35 (18:12:11) | `pump_stack_on` is off and may go on; "for a year" needs a `long` with it |
| 8.4 | Magma and mist | off | the forge hall stands, its gate shut (`works_forge: PASS` 18:18:57); no piece made at it in 90 days (`works_job: FAIL` 18:39:24) | `magma_pit_on` may go on (`works_magma` passed); `magma_forge_on` after tonight's `works_job`, `works_forge_leak`; `mist_on` never played |
| 8.5 | Glass and obsidian | owner | no sand and no obsidian on any map read. Three pieces of obsidian made of what the bench laid down (22:15:06) | built; his embark save with sand |
| 8.6 | The ruler's bigger menu | built, unseen | no lease of a new kind was ever closed | `ruler_scripted`, `ruler_frozen`, 200 days; on A, B, C and F only the landmark can come |

### Release 9, 0.118: Showpieces, crafts, animals

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 9.1 | Showpieces | built, unseen | a landmark of two levels stands (040509); six openings cut in the hall. Two first breweries became a memorial (231208 j.2:869, 983; 134249 j.2:1116, 1902) | renewals: seven begun on 0.109, one ended; four shops were kept `still in use`. They go before other work since 0.110: a `long` in year 5 or later |
| 9.2 | Mansions and whole-fort plans | off | a larger home finished: 040509 j1096; two lived in (231208 states/259-summer `mansions.list`) | `grandplan_on` off, digging for nothing: `long`, two years, on a fort of its second year |
| 9.3 | New crafts | built, unseen | dyed cloth and toys: 033830 e298 on; potash on a field: 134249 j.3:1783, eight times; porcelain made and used: 004531 states/252-spring (21 and 21) | a toy in a child's hand: 160344, 170433, 170628, 180616 (257-autumn). Dyed clothes: 0, B sews none beside its heap of loot clothes; honey: `bees_on` off, dwarves outside |
| 9.4 | Zoo and taming | built, unseen | war and hunting dogs trained: 062648 e703; a caught coati on show: 215922 j:155, 174929 j:1021 | one tame: none; two coatis caught, both in B, and only a Garden fort asked for taming: `zoo_tame_shown_on` (0.118q) asks in B, too |
| 9.5 | One cart line | off | never laid | `cartline_on` off: do miners climb the ramps they dig? a year on B |

### Release 10, 0.119: Long life

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 10.1 | Forts to year 20 | open | B to autumn 259, its tenth year; new forts to their third | years of play; four breaks of old age mended without a game |
| 10.2 | Idle rules out | owner | 256 rules idle, each with reason and test | his word on the deletion list (docs/idle-rules-0118.md); the old strategist waits for the first live ruler |
| 10.3 | Does the live ruler earn its keep | owner | `tools/ruler_pairs.py prepare --free` ready | free half: scripted against frozen; the live half costs tokens |
| 10.4 | The newest game | built, unseen | `new_version.py look` reads the real 53.17-r1 archive | `new_version.py try` on a copy, and a night |
| 10.5 | Set up from nothing | built, unseen | the guide followed to the keeper in an empty folder | the same with a real game |

## The working state (section 3 of the plan)

`python tools/working_state.py <run folders>` (new) reads it. The first two columns: the four real forts on 0.109 (25.6 fort-years to 24 Dec), and games 7 and 8 (7.3 fort-years, fourteen runs).
The third: thirteen long runs of the night and the day, 23.5 fort-years.

| Area | Night of 24 Dec, 0.109 | Games 7 and 8, 0.115 and 0.116 | 26 and 27 Dec, 0.118 | State |
| --- | --- | --- | --- | --- |
| Deaths | 0.98 a fort-year, 25 dead | 0.14, one (the bench's own vampire) | 2.34, 55 dead, 50 of them in the two runs of armies | missed |
| Water | two dead of thirst; a well with water in 95% of looks in one fort of four | nobody; a well with water in 95% of looks in five of seven runs of B, worst 73% | nobody; water in 95% of looks in 5 of 9 forts, worst B 29% | missed |
| Food and drink | one drink 65 to 100%, good meals 0 to 4% | 52 to 100%, 0 to 6% | the commonest up to 95%, under 60 in 4 of 13; good meals: none of 13 | missed |
| Mood | 6 to 10% in the middle, peaks to 50% | B 11 to 16%; new forts 0 to 6%, peaks to 57% | under 10% in 11 of 13, worst the Deep mine 20%, peak 29% | missed |
| Work | below the type's floor in all four | over it in 13 of 14; stuck 1.7 to 10% | over the floor in 13 of 13; stuck 0 to 5.4%, under 3 in 7 | floor holds, stuck orders miss |
| Digging | 290 to 1,070 tiles a year (the plan's own count) | 2,075 to 2,788 begun in a first year; dug tiles counted since 0.117 only | 1,323 tiles dug a year or more in 13 of 13: **holds** | holds |
| Army | within 3 of the number; the weakest squad at skill 0 | within the number everywhere; weakest 0.1 to 5; archers stand still | a squad without a room in 2 of 13; the weakest at skill 0 | missed |
| Defence | no staged army | one hole found and closed in each game, one refuge that passed; no army | eleven armies fought, 1,186 of 1,319 killed, 49 of ours lost; no fort fell | missed: 41 dead by day |
| World | 32 of 45 mandates; three crimes on A's books; 13 of 62 caravans "terrible" | no mandate; six liaisons of six; feelings cautious | four mandates of four; two of three baronies' liaisons left unhappy; own people terrible in B | missed |
| Big works | cavern wells only | the same | pump, power, magma pit, forge hall, reserve: each once | begun |
| Variety | one kind of fort | six types played for a year; sliders on replay only | six types for two years | half |
| Ruler | none | none | none | waits for the owner |
| Running | 9.2 hours without a break | no error; runs of 1.2 hours | 3.2 hours, no error of ours; two games fell over on `trade_deal` with two caravans, mended and played since | far from 72; no drill played |
| Code | 207 of 526 rules idle | 256 of 660 idle, each with a reason and a test | not counted again | holds, by its second half |

## Open, the most useful first

1. **2.4** The fort's own dead lie indoors for months with a tomb free. The next step is reading why DF makes no burial job.
2. **3.6** B's shops: 479 goods, three haul jobs. The bins and the room are ruled out; what DF asks of an item before it makes a job is next.
3. **4.2** Why B's own people feel "terrible": read what DF counts against it.
4. **2.3** The walls round B's seal hatches: built (`seal_pocket_on`), a game on a copy of B shows them.
5. **1.7** A peaceful fort's squad never trains; archers in play lose what they learned.
6. **3.11, 10.1** Old forts for years without armies.
7. **7.5** Pictures of the running window: ten minutes at his PC with a fort open.

## The five most useful things next (27 Dec)

1. **Play `armies`** (tonight): 41 dead in six fights by day is by far the largest loss. Look for "of N on their list", eight or more at the first blow.
2. **Play the three forts of four years** (tonight): War-hold, Garden fort, Monastery. No new fort is past its second year; they show 1.7, 7.1, 6.3, 3.1.
3. **Build the burials** of the fort's own dead (2.4).
4. **Build the way of B's goods** out of the shops (3.6), and with it what is sold (4.2).
5. **Play one short game** that is not on tonight's list: `seal_round`, `tree_stair`, `cavern_lost`, `beast_inside`, each with its switch off. If they fail, four switches may go on, beside `pump_stack_on` and `magma_pit_on`, whose proof is there. `works_job`, tonight, says whether a magma forge works at all.

## Mended on the way (26 Dec)

- A squad trained in part (6.2) was on no list: neither a fort's `switches_on` nor a night's job could try it. It is on trial now, off as shipped. The same fault had hidden the clothes' cure until 0.118.
- Gems set were counted in goods alone. Until 0.118 the bridge named every such order "in furniture", so the page read 0 while eight had been set.
- Masterpieces were counted nowhere (6.6). The report has them now, by kind, and 6.6 has its lines on the morning page.
- The check for "autochop is off" (1.11) waited for an action by another name.
- Nothing read section 3 of the plan from logs: `tools/working_state.py`.
