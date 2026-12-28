# The release plan against the code of 0.118 (26 Dec 2026)

Each of the 80 packages of [release-plan.md](release-plan.md), held against the code of `dev-0.118`, the reports of the lanes, [unseen.md](unseen.md) and the logs.
No game has played 0.117 or 0.118. What is "seen" was seen on 0.115 (game 7) or 0.116 (the first parts of game 8), or on 0.109 (the night of 24 Dec) where that is said.

| State | Packages | Which |
| --- | --- | --- |
| Seen | 20 | 1.1, 1.2, 1.6, 1.8, 1.9, 1.11, 1.13, 2.4, 2.5, 2.6, 2.10, 3.4, 3.5, 3.8, 3.10, 4.5, 4.8, 5.5, 6.1, 6.4 |
| Built, unseen | 38 | 1.3, 1.4, 1.5, 1.10, 1.12, 2.2, 2.7, 2.8, 2.9, 2.11, 3.1, 3.2, 3.3, 3.7, 3.9, 4.1, 4.2, 4.3, 4.4, 4.7, 5.1, 5.6, 5.7, 5.8, 6.3, 6.5, 6.6, 7.1, 7.3, 7.4, 8.1, 8.2, 8.6, 9.1, 9.3, 9.4, 10.4, 10.5 |
| Off as shipped | 9 | 2.1, 5.2, 5.3, 5.9, 6.2, 8.3, 8.4, 9.2, 9.5 |
| Open | 7 | 1.7, 2.3, 3.6, 3.11, 5.4, 7.5, 10.1 |
| Needs the owner | 6 | 4.6, 4.9, 7.2, 8.5, 10.2, 10.3 |

- **Seen**: what the milestone asks stands in a log, for the forts that were played (first years, and fort B in year 257). Where no game is needed, a tool or a test shows it: that is said.
- **Built, unseen**: the way from the ask to the effect is there in the code, and no log shows the milestone, or the logs missed it and the mend is newer than they are.
- **Off**: built, and shut off as shipped; the switch and its danger are named.
- **Open**: a part has no working cure, or its cause is not known.

How the way was traced: for each of the 257 kinds of action the packages promise something of, the brain sends it, the bridge has it, and the report field its check reads is written (`tools/dead_rules.py`, 0 hits; one check waited for an action nobody sends, mended; two actions the tool can't follow, `patient_water` and `dedicate_spare`, stand in the logs). Followed line by line by hand: the barony, the petitions, a squad trained in part, gems, renewals, masterpieces. For the rest I rely on the lanes, which followed their own whole.

Logs: `033830 j293` is line 293 of `journal.jsonl` of the run `scn-20261226033830-...`, `e42` line 42 of its `effects.jsonl`. "g7", "g8": the seventh and the eighth game's result folders.

## The packages

### Release 1, 0.110: Eyes and hands

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 1.1 | Room to build side by side | seen | no game needed: `tools/merge_up.py` renews the pins; all lanes of 0.118 were joined within hours (`git log --merges`) | - |
| 1.2 | Morning report | seen | no game needed: run today on the night of 24 Dec it puts the wall tiles 1st (`fortify_post`, 1,223 times), the barracks 5th, B's cavern way 6th | - |
| 1.3 | Night queue | built, unseen | `Start a night of tests.bat` to `night_slots`, `night_queue`, `scenario_bench` `long`: four slots ran on stand-ins (rep117/nightq) | `Rehearse the night.bat`, then the night plan of 0.117 |
| 1.4 | Speed measured | built, unseen | no cap was ever measured: every logged game ran at 100 | `tools/measure_speed.py` on the PC: caps 100, 200, 300, alone and beside three games; one twin pair |
| 1.5 | Never a lost night | built, unseen | no start by the watchdog in any log; 300 s instead of 600 since 0.118 | watchdog installed, one `keeper.py` ended; a `drill` job |
| 1.6 | Effect ledger, first half | seen | 033830 e10 on: 1,391 seen, 75 never over the fourteen runs | - |
| 1.7 | Every squad trains | open | rooms: 033830 e42, no squad without one in 12 of 14 runs; melee gains 1.3 to 4.8 a season | the archers: +0 to 0.2 a season with 105 to 162 bolts shot (0.116 code). That is what so few bolts teach: about 128 a man are a level (planner_bow_dose). Scene `archers`, then `gear_bolts_stock_on` (on trial) |
| 1.8 | An army the fort can afford | seen | 033830 e163: 66 to 51 soldiers; over the type's floor in 13 of 14 runs | the Monastery had 1 of 2 guards for 114 days: mended, unseen |
| 1.9 | A digging crew | seen | 062648 e26: digging at 79 to 92% of looks in new forts, 2,075 to 2,788 tiles of levels begun in a year | fort B only 45 to 61%: 0.118's hands lane, `long` on B, `dig_crew.harvest.set`; dug tiles themselves: `dig_month` |
| 1.10 | The game's word on stock | built, unseen | 033830 e64: refused orders let go; B smelts | fort A's other ore, the milestone: `long` on a copy of A |
| 1.11 | Birds answered | seen | g8 window.log 15:36:14 `birds: PASS`, nobody dead; the work leash holds, 040509 e30 (on 0.109 it was refused 109 of 109 times) | - |
| 1.12 | Cheap deaths | built, unseen | moods: B's silk 033830 e74; eight of 62 moods of the night failed for silk or raw glass | bought silk and glass now count: `found`, two autumns, `mood_keep` 3; a were: `were_visitor` |
| 1.13 | Small cures | seen | halls 051522 e669; squads away 033830 j294; no site without a raid asked again | farm tiles 3.4 a dwarf, 2 wanted |

### Release 2, 0.111: The old killers

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 2.1 | Water that stays | off | hatch by reach: seen, 040509 e14. The sealed reserve: `water_reserve_on` | off for flood, or a beast up the well: `reserve reserve_destroyer reserve_low`, then `reserve_beasts` |
| 2.2 | One were system | built, unseen | vaults: 062648 e506, 211 stays in the night's forts, no breakout | no wild were's visit since 0.109: `were_visitor` on B and F, or eight visits |
| 2.3 | The seal and the gates | open | g8 window.log 15:42:35: a forgotten beast 12.1 days before the seal; one wall 152938 e164 | B's seal hatch at x131 y128 was never walled in 13 season reports; which building stands beside it is written since 0.118 (`seal_walls.rows[].why`). `seal_round_on` off: scene `seal_round` |
| 2.4 | Bodies and rot gone | seen | 051522 e166: no marked body over 3 days, no mark over 14, in all fourteen runs | the fort's own dead first (0.118): `long`, one dead inside |
| 2.5 | Gauntlet | seen | g8 window.log 15:44:29 `6 valid verdicts of 6`; more dangers in one game on 25 Dec (docs/unseen.md) | twelve valid ones in a single game: I found no log of it here |
| 2.6 | A replay that answers back | seen | no game needed: `tests/test_110_replay_answers.py` finds the barracks and the wall tiles by itself | - |
| 2.7 | A faster game | built, unseen | report every fourth day: seen; 401 to 480 s a year at 99 dwarves (0.115), under 450 wanted | 0.117's cuts: `refuge` or `long` on B, `perf.jsonl` `ms_per_day` x 336 |
| 2.8 | Honest ruler | built, unseen | no ruler has played since 0.109.4: no journal row of kind `ruler` | `ruler_scripted` |
| 2.9 | The wounded | built, unseen | all eleven verdicts of `wounded_first` read unknown (033830 e153); care of one: Monastery, healed | any fight: `breach`, `refuge_stocked`; carries counted since 0.118 |
| 2.10 | Another kind of fort | seen | g7 found.json: Monastery `PASS` over a year, five other types beside it | every night from here: only as copies on the bench |
| 2.11 | Crash drills | built, unseen | on 25 Dec the killed overseer and keeper came back in the gauntlet; the five-fault drill never ran | a `drill` job with `["all"]` |

### Release 3, 0.112: Work gets finished

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 3.1 | Orders that end | built, unseen | stuck: 1.7 to 10%, under 3 in 3 of 12 runs. Gems: eight set (040509 j653, j820; 043404 j752; 154429 j761), and the page read 0: mended here | 0.117's fuel and picks, 0.118's hands: `found`, `order_life.stuck_pct` |
| 3.2 | From ore to soldier | built, unseen | B: 2 to 6 days (033830). New forts: 47 to 209 | `found` with a forge: `dress.days`, `army_gear` `given` |
| 3.3 | Hands for the work | built, unseen | untaken for 5 days: 7.7 to 40%, one run of 14 under 10 | one kitchen for its cook, shrubs marked once (0.118): `found`; `long` on B |
| 3.4 | Finished means finished | seen | 033830 e50; nothing unbuilt for 60 days in 13 of 14 runs, 4% of closed levels not whole | - |
| 3.5 | Works that finish | seen | 040029 e18: `dig_stale` 334 times seen, 40 never; longest untouched digging 4.5 days | - |
| 3.6 | Stores and clothes | open | new forts hold. Bare men in B: up to 14% for 25 days beside 94 trousers; the cure was off till 0.118 and is unseen | B's shops keep 309 to 339 goods beside free tiles: cause unproven; `busy` could never read a bin in a job, so the bins are not ruled out (0.118f: `stores_watch.goods.filling` reads the jobs). The 2,516 jobs were no bin's: by the reports kept, one dwarf in the recreation burrow with his hands full, one cancel a tick; mended in `ai-full-hands`, unseen |
| 3.7 | Farms and table | built, unseen | one drink 52 to 100% of the store, good meals 0 to 6% | brews named for a week, bushes threshed (0.117), seed bans (0.118): B, 60 to 100 days |
| 3.8 | Defence audit | seen | 033830 j7 `defence_audit`; A's cavern bridge given up (night, A, 257-winter `bridge_given_up`) | - |
| 3.9 | Effect ledger, second half | built, unseen | 89.7% judged over fourteen runs (`tools/ledger_share.py`) | 39 checks more (0.118), some 95% reckoned: any long run |
| 3.10 | Idle and quarrelling rules | seen | at most four returns of one object a year; every idle rule has its reason and test (docs/idle-rules-0118.md) | - |
| 3.11 | What kills old forts | open | no log is past year 7. Four causes found by growing a saved state, mended | forts of years 8 to 12 played on: `long` on copies of C and A, several years |

### Release 4, 0.113: The world outside, and a live ruler

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 4.1 | Mandates and barony | built, unseen | liaisons ended 6 of 6 (110939 j801 to j808). Mandates: 32 of 45 on 0.109, none in games 7 and 8 | `long` on A; a barony wants a fort of 20 with 10,000 sold |
| 4.2 | Trade that matters | built, unseen | first caravan met in 5 of 6 types (051522 j927); 375 to 1,216 bought a deal, 2,000 wanted; feelings cautious, none terrible | `long`, two autumns of a grown fort: `trade_deal`, the goodwill |
| 4.3 | Errands beyond pillage | built, unseen | out and home: contact 033830 j239, j444; raid j293; one exploration on 25 Dec. More trade, peace, tribute: never sent | `found`, a trading type: `improve_trade`; `first_peace`. Rescue, artifact: no target in 166 reports |
| 4.4 | The open fort | built, unseen | guildhall stands: 040509 e539. No resident ever: DF's 1 asks and was taken for yes | `found` as Monastery: row `petition_code`, `residents_n` over 0 |
| 4.5 | A saga worth reading, quiet notes | seen | 44 to 216 notes a year on replay, War-hold's played year 112; largest subject 13% | - |
| 4.6 | First live ruler | owner | built, checked on 52 reports without a token | his yes to the tokens (decision 7), then `ruler_night.py` |
| 4.7 | Camera and ruler in view | built, unseen | tour 23 to 25% in five played first years (062648 j61 on) | names on halls and works on camera need a ruler: `ruler_scripted` |
| 4.8 | Honest bridge | seen | refused 0.5 to 1.9% in 13 runs, 11 under 1.5; none sent twice | War-hold's first year: 1.9 and 1.8 |
| 4.9 | Other ground | owner | thirteen lands drawn: every works planner gives a plan or a plain no | his three embark saves (docs/embark-saves-0118.md) |

### Release 5, 0.114: A fort that can be attacked

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 5.1 | Siege proving ground | built, unseen | never played | `Start the night of armies.bat` (`ground --armies 8`) |
| 5.2 | A refuge that holds | off | g8 window.log 15:58:59 `refuge: PASS`, 39 of 48 in at the end; it counts as once | `defence_refuge_on` off till a second save, or one the fort dug itself, passes: people shut in or out |
| 5.3 | A second line | off | g7 walls.json: void, no ground on B | `defence_line_on` off, people shut in or out: `line` on a cliff embark |
| 5.4 | The archers' room | open | the bolt thrower stands (033830 e242). Room: refused at every gate of B, no rock beside it | the thrower was never loaded in up to 68 days: the squads' claim and hands that never come fit alike; the scene `thrower` (ten days) tells which. A room needs a rocky gate |
| 5.5 | The dug breach | seen | g8 window.log 15:32:17 `breach: PASS`: found on day 0.15, closed on day 2.15; g7 the same | who killed the five was luck: one Axe Lord |
| 5.6 | Cage traps, dogs, thieves | built, unseen | traps 040509 e324, dogs e53; the thief at night passed on 25 Dec | no cage has held anything: all cages at once since 0.118; `ground`, or a `long` with visitors |
| 5.7 | Odds that learn | built, unseen | fight records 033830 j107; at 2 to 1 six won, four undecided | over 30 fights: `ground --armies 8` |
| 5.8 | Caverns opened for good | built, unseen | on 0.109 fort B marked the last tile 39 times and it was never dug (journal.2 j18); not played since the mend | `cavern_open`; on B every season waits for Alu and two bare well shafts |
| 5.9 | Cavern beasts killed | off | never played | `drop_on`, `caverns_choke_on`, off for the slab on dwarves and a squad beside a beast: `beast_drop`, `beast_choke` |

### Release 6, 0.115: A fort worth living in

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 6.1 | Care judged by its effect | seen | 033830 j555: squad rest, prayer missed 34.8 to 19.0%, `helped`; friends' places given up on that word | - |
| 6.2 | Soldiers live too | off | half of the soldiers badly miss friends, a third prayer (fourteen runs) | the one cure left, `gear_life_share_on`, was off and on no list, so nobody could try it: on trial since today, `long` on B with and without |
| 6.3 | Halls worth visiting | built, unseen | tavern 1,520 to 1,702, temple the same (B); no hall finished; artifacts stay shown | one hall at a time to the end (0.118): `long` on B, 82 tiles smooth in 25 days |
| 6.4 | Floors that last | seen | 051522 e34: 83 to 100% of levels on a floor in six first years | later years, empty rooms used again: a `long` |
| 6.5 | A royal court | built, unseen | no titled noble in any game | `long` on a copy of A (its queen): `court_suite_dig`, `court_statue` |
| 6.6 | Craft for its own sake | built, unseen | craft need under 40% in every run; three copies in B's library (154429 state). Works of its own: 0 | masterpieces: nobody counted them till today (`citizens_taste.masterpieces`); own works: `long`, two years |

### Release 7, 0.116: Six different forts

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 7.1 | Six forts founded | built, unseen | g7: six types, a year each, four passed, two mended since | to year 3: no scene goes that far; `long` of 672 days on the end of a `found` |
| 7.2 | Every slider shows | owner | six ends mended on replay, unplayed; six under a third | his word on merging Craft, Depth and Farming's name (docs/sliders-hollow.md, decision 8) |
| 7.3 | Character that goes on | built, unseen | the night's forts on 0.109: nothing new after year 253 or 254 | holds on replay for twelve years: any fort of five years |
| 7.4 | Stances and squads with character | built, unseen | second weapon asked 040509 e368, five times in all. A stance: never | `long` with the ruler on, 84 days a stance |
| 7.5 | One look at the window | open | tabs drawn from saved reports, no cut text | pictures of the running window, Needs you and Camera: a fort running on his PC |

### Release 8, 0.117: Water, power, magma

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 8.1 | Works bench | built, unseen | never played | `gauntlet --dangers water`, then the leaks |
| 8.2 | Brook works | built, unseen | the night's B and C began a farm room (B journal.1 j997), neither saw water | `works_irrigation`; the moat needs a brook: his save |
| 8.3 | Pumps and power | off | never played | `pump_stack_on`, off: the old layout could not lift a drop: `works_pump`, `works_power` |
| 8.4 | Magma and mist | off | never played | `magma_forge_on`, `mist_on`, off for magma and flood in the fort: `works_forge`, `works_mist` (B has magma, no brook) |
| 8.5 | Glass and obsidian | owner | no sand and no obsidian on any map read | built; his embark save with sand |
| 8.6 | The ruler's bigger menu | built, unseen | no lease of a new kind was ever closed | `ruler_scripted`, `ruler_frozen`, 200 days; on A, B, C and F only the landmark can come |

### Release 9, 0.118: Showpieces, crafts, animals

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 9.1 | Showpieces | built, unseen | a landmark of two levels stands (040509); six openings cut in the hall | renewals: seven begun on 0.109, one ended; four shops were kept `still in use`. They go before other work since 0.110: a `long` in year 5 or later |
| 9.2 | Mansions and whole-fort plans | off | a larger home finished: 040509 j1096 | `grandplan_on` off, digging for nothing: `long`, two years, on a fort of its second year |
| 9.3 | New crafts | built, unseen | dyed cloth and toys: 033830 e298 on | potash on a field: B, 120 days; porcelain: A, 60 days; `bees_on` off, dwarves outside |
| 9.4 | Zoo and taming | built, unseen | war and hunting dogs trained: 062648 e703 | on show: no beast was ever caught |
| 9.5 | One cart line | off | never laid | `cartline_on` off: do miners climb the ramps they dig? a year on B |

### Release 10, 0.119: Long life

| # | Package | State | What a log or a test shows | What is missing, and what shows it |
| --- | --- | --- | --- | --- |
| 10.1 | Forts to year 20 | open | no log is past year 7; the brain's time per day is steady from year 4 on | years of play; four breaks of old age mended without a game |
| 10.2 | Idle rules out | owner | 256 rules idle, each with reason and test | his word on the deletion list (docs/idle-rules-0118.md); the old strategist waits for the first live ruler |
| 10.3 | Does the live ruler earn its keep | owner | `tools/ruler_pairs.py prepare --free` ready | free half: scripted against frozen; the live half costs tokens |
| 10.4 | The newest game | built, unseen | `new_version.py look` reads the real 53.17-r1 archive | `new_version.py try` on a copy, and a night |
| 10.5 | Set up from nothing | built, unseen | the guide followed to the keeper in an empty folder | the same with a real game |

## The working state (section 3 of the plan)

`python tools/working_state.py <run folders>` (new) reads it. Two columns: the four real forts on 0.109 (25.6 fort-years to 24 Dec), and games 7 and 8 (7.3 fort-years, fourteen runs).

| Area | Night of 24 Dec, 0.109 | Games 7 and 8, 0.115 and 0.116 | State |
| --- | --- | --- | --- |
| Deaths | 0.98 a fort-year, 25 dead | 0.14, one (the bench's own vampire) | missed; the new figure rests on 7.3 of the 24 fort-years wanted |
| Water | two dead of thirst; a well with water in 95% of looks in one fort of four | nobody; a well with water in 95% of looks in five of seven runs of B, worst 73% | missed |
| Food and drink | one drink 65 to 100%, good meals 0 to 4% | 52 to 100%, 0 to 6% | missed |
| Mood | 6 to 10% in the middle, peaks to 50% | B 11 to 16%; new forts 0 to 6%, peaks to 57% | missed |
| Work | below the type's floor in all four | over it in 13 of 14; stuck 1.7 to 10% | floor holds, stuck orders miss |
| Digging | 290 to 1,070 tiles a year (the plan's own count) | 2,075 to 2,788 begun in a first year; dug tiles counted since 0.117 only | not proven |
| Army | within 3 of the number; the weakest squad at skill 0 | within the number everywhere; weakest 0.1 to 5; archers stand still | missed |
| Defence | no staged army | one hole found and closed in each game, one refuge that passed; no army | not begun: `ground --armies 8` |
| World | 32 of 45 mandates; three crimes on A's books; 13 of 62 caravans "terrible" | no mandate; six liaisons of six; feelings cautious | not proven |
| Big works | cavern wells only | the same | not begun |
| Variety | one kind of fort | six types played for a year; sliders on replay only | half |
| Ruler | none | none | waits for the owner |
| Running | 9.2 hours without a break | no error; runs of 1.2 hours | far from 72; no drill played |
| Code | 207 of 526 rules idle | 256 of 660 idle, each with a reason and a test | holds, by its second half |

## Open, the most useful first

1. **3.6** B's shops keep over 300 goods. The next `refuge` or `long` on B tells whether the bins, each in one job at a time, are the limit (`stores_watch.goods`), and whether `farms_watch.full_hands` ends the cancel storms.
2. **1.7** Archers don't learn. Three mends changed nothing: read `bolts_season` of the next `long`, then a new design, or crossbows only as posts.
3. **5.4** The bolt thrower is never loaded. The scene `thrower` names the cause in ten days; any `long` tells the broken link (`siege.engines[].chain`, journal `thrower`).
1. **3.6** B's shops keep over 300 goods while 2,516 jobs could not reach a bin. The next `refuge` or `long` on B names the bin and the reason; then a small mend.
2. **1.7** The archers' range gets a tenth of the bolts a level costs. Scene `archers` (30 days, 800 bolts given) says whether more bolts teach; a pass: `gear_bolts_stock_on` in a `long`; a fail: crossbows only as posts.
3. **5.4** The bolt thrower is never loaded. The next `long` says who holds the bolts (`siege.engines[].load`).
4. **2.3** The building beside B's seal hatch: named by the next game on B.
5. **3.11, 10.1** Nothing is known past year 7. They need the queue's nights: copies of C and A for years.
6. **7.5** Pictures of the running window: ten minutes at his PC with a fort open.

## Mended on the way

- A squad trained in part (6.2) was on no list: neither a fort's `switches_on` nor a night's job could try it. It is on trial now, off as shipped. The same fault had hidden the clothes' cure until 0.118.
- Gems set were counted in goods alone. Until 0.118 the bridge named every such order "in furniture", so the page read 0 while eight had been set.
- Masterpieces were counted nowhere (6.6). The report has them now, by kind, and 6.6 has its lines on the morning page.
- The check for "autochop is off" (1.11) waited for an action by another name.
- Nothing read section 3 of the plan from logs: `tools/working_state.py`.
