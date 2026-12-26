# The ruler's catalogue: what can be chosen, and does a choice move the fort?

Research, 23 Dec 2026, for contract v2 (dev109). No production code changed. Rerun: `python tools/ruler_finished.py <reports>` (what was finished) and `python tools/ruler_levers.py --reports <reports> --out x.json` (about 13 minutes on two cores).

**How sure is each number?** [M] = measured on the 124 reports and journals of 5 Dec. [R] = replayed: today's planner run on those reports, no game. [C] = read in the code. [G] = guess.

**Measured again on 24 Dec 2026** on four forts of 0.109.0 (next section). Where the two disagree, the newer one holds; the rest of this page is the measurement of 5 Dec, kept as it was.

## 0.118: only what is his to choose

- **Missions**: why none was ever on offer. All 76 trips home in the journals up to 26 Dec were raids and pillages, the fort's own war; on this map no ruin and no lost artifact is known, and a site where DF has only "Explore" is explored by the raid itself. The tool hid it too: its cold memory knew no trip home. The row now stands only while there is a place to explore or a lost artifact to fetch, promises **one** such trip in 120 days (trips take 5 to 22), and only such trips count (`missions_seen.home_by`). On this map it stays away.
- **Bolts and suits are off the menu** (`ruler_arms_on`, false): defence is never his, and without any lease 18 of 25 promises of suits and 2 of 4 of bolts came true in time. For halls and shops: 1 of 55. Bedrooms, 4 of 8, stay: he starts a level of his own, and none while the fort digs one.
- **Works whose own switch waits for a proof** (`ruler_trial_works_on`, false): his lease used to switch on by itself the magma hall, the drawn plan, the slab over a beast and the bait room. No more; one that is begun is finished. Mist was so since 0.111.
- **The landmark** asks for 20 workers, 3 miners and no digging backlog, as the fort's own does, no longer for two idle dwarves that day: A's and C's first were begun with 0 or 1 idle. It says beforehand what its rule would wait for (food, drink, a threat lately). It could begin in 24 of 85 calm reports, before 15. **The tombs of two levels** are among its drawings: finished three times on 26 Dec (one save), about 110 days.
- **The great hall** asks for the same hands, no longer for four idle (7 of 99 calm reports). Only a plan drawn at Grandeur 0 or more keeps a place for one: none of the four old War-holds does, five of the six new fort types do, from 60 dwarves on.
- **Renewals** stood on the menu in 1 of 99 calm reports, and could not begin: the fort's own rule takes them first.
- **There is still a choice**: two kinds or more in 82 of 85 calm reports, before 83.
- **Pairs without tokens**: `python tools/ruler_pairs.py prepare --free --out ... --slot-dir ... --game-dir ... --saves ...`, then the commands in its `runs.txt`. Two runs a save of 200 days; the frozen one's plan begins with a landmark, a renewal and a (great) dining hall.

## 0.117: before the first live night

- **The cap** is 150,000 in any 20 hours in the code itself (`ruler_ask.HARD_CAP`, `WINDOW_H`): config.json can only ask for less. A call always reserves three times its estimate. Claude Code is told to end an answer at 8,000 tokens and to send a broken request again twice at most (`ruler_call.LIMITS`; not yet seen with the real program). One purse for the PC, whatever `ruler_dir` says. `check_ai.py --ruler --spend-tokens` is counted by it too.
- **Money given back** only for what surely cost nothing. A halt, "off" or "frozen" written while a call waits stops it.
- **Replayed on 52 reports** (the night of 24 Dec, the seventh game, six fort types) with 0.116's planner: every hall offered in calm sent its step, 0 survival or defence steps lost.
- **Bolts and suits** mostly come by the fort's own orders: "met" is then no work of his. Missions were never on offer in 160 reports (only raids and pillages were known); a site to explore that the rule itself knows now counts.
- Taken off: suits without fuel, a room of their own for a baby or a walled-in vampire.

## 0.111: what changed on the menu and in how works end

- **Two seats** (`ruler_beside_on`, on): one work of building and, beside it, one of bolts, suits, renewal or missions. Those take 85 to 240 days and held the only seat, so no hall could begin. The action slot stays one, shared by turns.
- **The last pieces** (`ruler_last_pieces_on`, on): a hall whose level the builders closed with pieces missing has just those ordered. 0.110 no longer called such a hall "met" (24 Dec: 11 of 13), but did nothing for it in the month it waited.
- **The great hall** (`ruler_great_hall_on`, on) takes the dining row's place, with the same measure, where the plan keeps a place for one, the fort has 60 dwarves, 120 stone and (until 0.118) 4 idle hands. Sizes stay those of the dining halls that were finished (20 to 40 tables). No site found: an ordinary dining hall. **Never seen in a game.**
- **Mist** (`ruler_mist_if_on`, on) is offered only where `mist_on` is on, which is off until a game has shown a fall; there the rules leave it to him.
- **Missions by goal** and **a landmark** of one level: as in 0.110.
- The page for the council keeps its limit of 4,000 bytes, and the instructions are no longer than before.
- **The cap** (`ruler_hard_cap_on`, on) holds for any 20 hours, so also for a night over midnight (before: 270,000 at a cap of 150,000), and a call reserves what calls really cost.
- **A dry night** without tokens: `ruler_dry` on the bench (brain/ruler_dry.py), or tests/test_111_ruler_dry.py.

## The second measurement: 24 Dec, four forts on 0.109.0

A, B, C and F, from spring 251 to 257 (about six years each, 121 seasonal reports with the first year, which ran on 0.105). Same save, site and preset as before. Rerun: `python tools/ruler_finished.py <folder> --since 251`, `python tools/ruler_menu.py <folder> [--last | --promises]`, `python tools/ruler_replay.py --reports <folder>`.

**In short**
1. **Building still finishes**: 254 of 305 projects [M]. The library, the dining hall and the suites got faster, the temple slower. What fails is mostly never dug: of 43 given up, 32 had 0 tiles done.
2. **Some "never" rows were done**: artifacts shown (all four forts), a second forge (B, F), scholars (all four), first contact and pillage missions (all four).
3. **The hospital was never whole.** DF counts goods as there while they still wait to be carried. Really inside, thread, cloth and soap were complete in 5 of 101 reports (fort B only), with plaster in none.
4. **There is nearly always a choice now**: 75 of 77 calm reports held two different rows. A free place of the fort's own beside them: 12.
5. **A lease still gets its place and slot, and no survival or defence step was lost** [R].

### What was finished: then and now

Then = 5 Dec, 0.105.152, six forts. Now = begun since 251 on 0.109.0, four forts. Days = start to finish, median (middle half).

| Kind | Then: finished, days | Now: finished, days | Deadline then -> now |
|---|---|---|---|
| Temple | 13 of 14, 39 (31-96) | 7 of 12, 102 (85-115); 5 given up | 100 -> **130** |
| Jail | 10 of 11, 71 (51-91) | 9 of 10, 67 (55-92) | 100 -> **115** |
| Archery range | 9 of 11, 77 (39-99) | 12 of 16, 65 (55-96) | 110 |
| Library, the hall | 5 of 5, 92 (46-152) | 4 of 4, 62 (59-66) | 160 |
| Tavern | 13 of 14, 117 (84-182) | 8 of 10, 73 (48-186) | 200 |
| Dining hall | 54 of 63, 83 (54-122) | 33 of 35, 57 (47-91) | 130 |
| Bedrooms, a level | 33 of 42, 151 (99-252) | 24 of 33, 115 (81-183) | 250 |
| Workshops | 111 of 121, 36 (17-52) | 91 of 99, 49 (32-66) | 60 -> **90** |
| Hospital, the hall | 6 of 6, 82 (72-98) | 4 of 4, 60 (57-72) | no row |
| Barracks | 16 of 23, 183 (100-270) | 12 of 14, 178 (130-277) | no row |
| Suites | 12 of 13, 186 (164-270) | 7 of 7, 52 (48-64) | no row |
| Landmark, a level | 8 of 12, 110 (66-142) | 6 of 10, 83 (71-148), 3 forts; 2 open | no row |
| Tombs | 9 of 10, 92 (38-108) | 4 of 9, 174 (105-252) | no row |
| Wells | 40 of 44, 59 (37-141) | 11 of 17, 56 (31-118) | no row |
| Storage | 32 of 33, 32 (20-78) | 15 of 17, 31 (23-41); 2 open | no row |
| Memorial hall | 0 of 1 | 2 of 2, 131 and 258 | no row |

The numbers behind the lines "now" are small (4 to 16 a kind, but for workshops, dining and bedrooms): read them as a direction. The tool now reads all five journal files and leaves out what a reloaded save undid; the figures of 5 Dec were made without that.

### The "never" rows

| Row | 5 Dec | 24 Dec | On the menu? |
|---|---|---|---|
| Artifact on display | never | 15 shown, up to 5 at a time, in all four forts, and they stayed; most within 3-24 days of the order. A, C and F gave up 18 tries [M] | No: the rules do it. The wait was for the display stand and the carrying, which a lease can't hasten |
| Hospital whole | never | **Still never.** DF's count says whole in A and B; inside there were 0 and 4 of 5 bags of plaster | No |
| Hospital stores but plaster | "8 of 9 gaps closed" | By DF's count 7 of 7. **Really inside: 5 of 101 reports, B only.** Kept in 2 of 13 promises | **Taken off** (`ruler_stores_on`, false) |
| Linked feeders | 0 of 6 | 0 links in the last reports; off on purpose since 0.109 | No |
| Second forge | never | B since 253, F since 252, built in 52 and 44 days, both kept. A and C have one forge with 8 and 5 anvils in store | **Yes, new** |
| Library in use | 0 scholars, 0 books | Scholar posts filled in 93 of 98 reports; books of the fort's own: 2, in A only | The hall only, as before |
| Landmark | slow | A, B and C one each; F's first is being dug; A and B dropped a second | No: it still takes the fort's own places |
| Messenger, first contact | 0 of 31 | Contact made in 4 of 4; 55 pillages went out and came back; raids 16, and 66 more tries stopped at one site where DF offers no "Raid" (0.109.1 passes such a site over) | No: soldiers are never a lease's |
| Great hall | never seen | never begun | No |
| Garden | never | never: War-hold switches it off | No |
| Renewal (new in 0.109) | - | 7 begun, 1 ended as wished, 6 "kept: still in use". The search for old furniture failed in every report on a script error, mended in 0.109.2 | Yes, unproven |

### Are the promises true?
For every row that could begin: did its number come true by the fort's own rules, with no lease? (Seasonal reports, so good to 84 days. A low share is no fault of a hall: it is what the lease would add.)

| Row | Came true | Days, median (middle half) | What changed |
|---|---|---|---|
| Suits, "20 more" | 24 of 38 | 337 (253-587) | From 53 suits on only 2 of 16 came true, after 925 and 1,009 days: the forts stop at about one suit a soldier. Now **at most 5 more than the soldiers**, not offered under 5 (`ruler_suits_spare`). So: 22 of 27, 210 (168-335). Deadline 670 -> **350**, 18 of 25 in time |
| Bolts to 250 | 4 of 4 | 252 (84-672) | Gaps by report: 85 (84-251), 17 of 20 closed, 8 held a season on. Deadline 170 -> **250** |
| Bedrooms for all | 7 of 9 | 86 (84-253) | none |
| Jail; temple; tavern | 9 of 10; 7 of 10; 4 of 8 | about 420 | none |
| Dining tables | 4 of 11 | 378 (335-1,175) | none |
| A second library | 0 of 4 | - | none |
| Hospital stores, counted truly | 3 of 19 | 168 (84-588) | row off |

### How often is there a menu?

| | 5 Dec | 24 Dec |
|---|---|---|
| Calm reports with 20+ dwarves, not young | 73 | 77 |
| At least two different rows | 57 | 75 |
| At least three | 51 | 73 |
| Two different halls | 44 | 70 |
| Two rows and a building place of the fort's own free | 8 | 12 |

The two columns are not counted quite alike: 5 Dec by a hand list of rows and "no digging backlog"; 24 Dec by the code's own menu, only rows that could begin. Since a lease has its own place, the last line no longer limits it. Old forts do not run dry: 4 to 8 kinds in most reports of 256 and 257. Most often on offer: temple 60, tavern 51, jail 50, a craft shop or forge 50, bolts 45, dining 30, the whole plan 25, suits 22.

### The replay with 0.109.2's planner
105 reports since 251, with 0.109.1's changes laid over them: Militarism 124 (fewer soldiers), 3,000 smoothing jobs open (the cap), miners marked as kept. All 121 reports as saved gave the same result.

| Lease | On offer | Its step went | Lost |
|---|---|---|---|
| Temple, jail, range, library, tavern, dining, bedrooms | 275 | **218**: every one in a calm report | 0 |
| Craft shop or second forge | 57 | 50 (the rest in danger) | 0 |
| Bolts | 51 | 7 (the fort orders them itself 30 times) | 0 |
| Suits | 31 | 9 | 0 |
| Mist, whole plan, falling slab, bait room | 76 | 74 | 0 |
| The five stances | 105 each | 3 to 42 | 0 |

With a hall lease the fort's own steps were the very same in every report. In danger nothing of the ruler's went, as meant. **Not shown by a replay:** the reports were written by 0.109.0, so 0.109.1's new sections (birds, the held alarm) are not in them; and whether the extra digging slows the fort's own is still unknown until a fort runs with a lease.

### The menu in each fort now
From the last report of each, with Militarism 124. "Waits" = shown to the ruler with its reason, but can't begin.

| Fort | May begin | Waits |
|---|---|---|
| **A**, winter 257, 105 dwarves, calm | temple 3 -> 4; second library; tavern 2 -> 3; dining 56 -> 71 tables; second forge; bolts 121 -> 250; the fort drawn whole; a falling slab for a great beast | 10 more suits (no metal) |
| **B**, summer 257, 99 dwarves, calm | temple 3 -> 4; tavern 2 -> 3; dining 58 -> 73 tables; bolts 202 -> 250 | an old craft shop renewed, the fort drawn whole, the falling slab (no hands to spare) |
| **C**, summer 257, 84 dwarves, calm | jail 4 -> 6 cells; tavern 2 -> 3; second forge | temple (one is being built); bedrooms for the last 2 (being dug); the fort drawn whole, the falling slab (no hands) |
| **F**, spring 257, 100 dwarves, **a berserk dwarf loose** | after the danger: temple 2 -> 3; second library; tavern 2 -> 3; dining 55 -> 70 tables; bolts 154 -> 250 | the fort drawn whole, the falling slab (danger) |

Small decrees in all four: a room for an office holder, a name for a tavern, a temple and two squads.

## In short (5 Dec)
1. **Building is what the scripts finish**, slowly: 385 of 438 projects in about 29 fort-years, but the ladder's halls take 40-190 days and many end with pieces given up.
2. **Pushing the ladder is hollow.** "This hall first" (`raise:`) changed what was selected in 0 of 124 reports, for all nine halls. Both building places were taken in 97 of 124 reports, and two halls competed in only 3.
3. **A lease needs its own building place and its own action slot.** With both, a library was selected in 88 of 124 reports and no survival or defence step was lost. With the building place but no extra action it pushed such a step out of the four cycles in 44.
4. **The six forts cannot answer "how different are they".** All six ran the same save, site and preset (War-hold). They are six repeats of one fort.
5. **Two real choices** were there in 57 of 73 calm reports with 20+ dwarves, but almost never with a free building place (8).

## Limits of the evidence
- The reports come from the version of 5 Dec. Fixes from 0.106-0.108 (artifacts, messenger, benches, gear, cloth) are built but were not in this run, so a "never" below means "never then".
- Building dates come from the journals and are good to the day. Everything else is read once a season, so those times are good to about 84 days.
- "Finished" means the bridge closed the project. Some were closed with furniture still missing.
- The replay starts from a cold memory plus the fort's own culture and plan, runs four cycles (day 0, 1, 8, 36), and the fort does not change. It shows what the planner would send, not what dwarves would do. A step "lost" there is mostly one waiting for the action limit.

## The catalogue (5 Dec; its "never" rows and hospital stores are superseded above)

"Halls" durations are start to finish, median (middle half). Success = finished within 168 days, of those whose outcome is known.

| Kind | How the scripts do it | Finished: where, how often | Days | Measure in the report | Lever and measured effect | First menu? |
|---|---|---|---|---|---|---|
| Temple | `start_project temple` | 6 forts, 13 of 14; 12/14 in time [M] | 39 (31-96) | real temples in `locations.list` | own push: 49 -> 66 reports; raise: 0 [R] | **Yes** |
| Jail | `start_project jail` | 6 forts, 10 of 11; 10/10 in time [M] | 71 (51-91) | `buildings.zones.Dungeon` | own push in a free place: 0 -> 26; raise: 0 [R] | **Yes** |
| Archery range | `start_project archery` | 5 forts, 9 of 11; 7/9 [M] | 77 (39-99) | `zones.ArcheryRange` | 0 -> 25; raise: 0 [R] | **Yes**, with a crossbow squad |
| Hospital, the hall | `start_project hospital` | 6 forts, 6 of 6; 6/6 in time, 5 with pieces given up [M] | 82 (72-98) | `locations.count.HOSPITAL` | the rules already do it; lever not tested | No: a need, not a choice |
| Library, the hall | `start_project library` | 5 forts, 5 of 5; 4/5 [M] | 92 (46-152) | `locations.count.LIBRARY` | 0 -> 26 in a free place; 0 -> 88 with its own place and action [R] | **Yes**, promising the hall only |
| Library in use | paper, books, scholars | never: 0 scholars and 0 own books in 31 reports [M] | - | `paper.writing.scholars`, `.own` | none found | No |
| Tavern | `start_project tavern` | 6 forts, 13 of 14; 9/13; 9 with pieces given up [M] | 117 (84-182) | real taverns in `locations.list` | 2 -> 27; raise: 0 [R] | **Yes**, deadline 200 |
| Great hall, large dining hall | `start_project dining` (a set piece) | ordinary dining halls: 54 of 63, 6 forts, 43/62 in time; **the great hall itself: never seen** [M] | 83 (54-122) | tables; no `halls_great` number exists yet | dining 1 -> 17; `raise:great hall`: 0 [R] | Yes as "a large dining hall"; the great hall after one live proof |
| Barracks | `start_project barracks` | 6 forts, 16 of 23; only 6/20 in time; 13 with pieces given up [M] | 183 (100-270) | `zones.Barracks` | 0 -> 23; 0 -> 58 with its own place and action [R] | Only the first one, deadline 270 |
| Garden | `start_project garden` | never: War-hold switches it off [M] | - | nothing yet | 0 -> 27 [R] | No, until seen live |
| Memorial hall | `start_project memorial` | 1 begun, 0 finished by the end [M] | - | registry, `culture.memorials_built` | raise: 0 [R] | No |
| Landmark | `blueprint_sites`, `build_blueprint` | 6 forts, 8 levels of 12; 7/9 in time [M] | 110 (66-142) | `landmarks.list` status `built` | changing the wish: 0 of 124; its "hands to spare" gate was shut in 68 reports and open in 3 [R] | Yes, once a lease may pass that gate |
| Bedrooms for all | `homes_dig`, `build` | 33 of 42 levels. Everyone roomed: 11 of 13 gaps closed, 10 held; B and D never closed [M] | level 151 (99-252); gap 251 (85-420) | `homes.adults_roomless` | steer raise on building rules: 65 -> 69 [R] | **Yes**, deadline 250 |
| Noble suites | `start_project suites` | 6 forts, 12 of 13; 4/13 in time [M] | 186 (164-270) | `noble_rooms.nobles` empty: 9 of 10 closed, 504 days | steer raise: 2 -> 4 [R] | Later; slow |
| Tombs | `start_project tombs` | 6 forts, 9 of 10; 7/10 [M] | 92 (38-108) | `dead.free_tombs` | not tested | No: a need |
| Wells | `well_dig`, `place_well` | 6 forts, 40 of 44; 36/44 in time [M] | 59 (37-141); a third well 586 | `buildings.other.Well` | not tested | Later: water safety stays with the rules |
| Storage | `start_project storage` | 6 forts, 32 of 33; 32/32 [M] | 32 (20-78) | `buildings.stockpiles` | rules do it | No: dull, already done |
| Workshops | `bottleneck`, `needs_shops`, `industry` | 6 forts, 111 of 121; 110/121 [M] | 36 (17-52) | `buildings.workshops` | steer raise: 79 -> 88 [R] | **Yes**, as a named craft |
| Three craft shops | same | 5 of 5 forts that lacked them, all held [M] | 85 (84-251) | `workshops.Craftsdwarfs` | as above | **Yes** |
| A second forge | `anvil`, `arms_forge` | never: 0 of 59 reports with 50+ dwarves [M] | open 756 | `workshops.MetalsmithsForge` | not separate | No, until the new anvil rule is seen |
| Body armour | `arms`, `arms_kit`, `smelt` | 6 forts, 8 of 8 gaps closed, 6 held [M] | 420 (334-756) | `gear.kit.body` given / entries | steer raise: 67 -> 71 reports; selection changes in 66 [R] | Yes, as a step ("20 more suits") |
| Boots; gauntlets; worn armour | same | boots 1 of 7; gauntlets 0 of 6; armour worn: 4 closed, none held [M] | open 839-1,386 | `gear.kit.boots`, `.gloves`; `squads.power.armored` | same | No |
| Bolts (250) | `bolts`, `arms_bolts` | 5 forts, 9 of 11, 8 held [M] | 84 (84-167) | `gear.bolts` | steer raise: 7 -> 9 [R] | **Yes** |
| Quivers for all archers | `quivers`, `assign_quivers` | 2 of 8 gaps, none held [M] | open 882 | `gear.quivers_carried` | in the bolts figure | No |
| Shoes and clothes | `comfort`, `minds_cloth` | 4 of 9 gaps, 1 held; 13 of 86 reports good [M] | open 1,006 | `needs.clothing.without.shoes` | steer raise: 28 -> 28, nothing [R]; cloth is what lacks | No |
| Artifact on display | `artifact_show` (new since) | **0 of 80 reports**; 37 "ok" orders in one fort, no artifact ever shown [M] | - | `artifacts.counts.displayed` | steer raise: 0; its steps wait at the action limit every cycle [R] | No, until seen once |
| Hospital stores, all but plaster | `hospital_stock`, `soap` | 6 forts, 8 of 9 gaps, 7 held [M] | 85 (84-504) | `locations.list[].short` | steer raise: 25 -> 25 [R] | **Yes** |
| Hospital whole | plus a kiln for plaster | 0 of 62 reports: every fort had gypsum and a kiln and made one plaster powder, yet the hospital still lacked it at the end [M] | open 756 | same | same | No: a fault to look into |
| Linked feeders | `feeder_link` | 0 of 6: 37 links made, about 1 stood at a time [M]. Kitchens, stills and others can't be linked, and links are taken off again [C] | open 1,217 | `pile_links.feeders[].linked` | 5 -> 8 [R] | No |
| Hauling backlog under 10 | `relieve_haulers`, `barrows` | 10 of 13 gaps, 7 held [M] | 336 (85-587) | `hauling.backlog.old` | hardly any | No: a stop sign, not a goal |
| Engraving, smoothing | `polish`, `engrave_project`, `polish_room` | 59 halls ordered engraved, 60 rooms polished [M]; completion is not reported | - | (0.109.2) `halls.list[]`: `smooth`, `engraved` (percent), `value`, `state`; `halls.finished` | 2 -> 3 [R] | Later: the measure is there, unseen in a game |
| Trade wealth | caravans, crafts, gems | 52 of 53 deals went through [M] | seasonal | `wealth` (rises anyway), `trade.goods_value` | steer raise: 32 -> 37 [R] | Later: wealth grows without it |
| Messenger, first contact, raids | `send_mission` | **0 of 31** tries; 29 stopped because "Done assigning" was not found on the screen [M]. Rewritten since, unseen | - | `missions.controllers`, `world.civs` | steer raise: 1 -> 1 [R] | No |
| Named new district | `masterplan` | drawn by code at founding; a new era adds wings [C] | - | none | none | No |

Cancelled: 34 projects, nearly all for one of two reasons: nothing dug in 56 days, or no movement in about 98 days [M].

## Question 1: what gets finished?
- **Reliable, under a season (the best first rows):** temple, jail, archery range, a workshop, craft shops, bolts, hospital stores.
- **Finished, but slow:** library, tavern, large dining hall, landmark, bedrooms (roughly 80-150 days each), then suites and barracks (about 185).
- **Stuck in every fort for a year or more:** artifacts on display, a whole hospital, linked feeders, gauntlets, a second forge, scholars. Boots, quivers and shoes were met only now and then.
- Deadlines should be about the upper quarter in the table, not the median. A 120-day promise for a tavern would fail half the time.
- Finishing is not using: every finished library was idle. A lease should promise the hall, and the ledger should say so.

## Question 2: do the levers move the plan?

Reports of 124 in which something changed [R]. "Lost" = a survival or defence step the base selected that did not go within the four cycles.

| Lever | Proposed | Selected | Lost | Verdict |
|---|---|---|---|---|
| `season_choice raise:<hall>`, all nine | 0-2 | 0 | 0 | **Hollow** |
| `idle_share` low / high | 24 / 4 | 1 / 0 | 1 / 0 | Hollow |
| `blocks_per_dwarf` low / high | 3 / 4 | 0 / 2 | 0 | Hollow |
| `wood_per_dwarf` low / high | 35 / 21 | 19 / 16 | 4 / 6 | Small |
| `drink_per_dwarf` low / high | 67 / 78 | 64 / 74 | 45 / 57 | Moves the plan, crowds out safety steps |
| `meals_per_dwarf` low / high | 76 / 118 | 76 / 115 | 20 / 100 | Same, worse |
| Steer raise: arms, workshops | 15 / 9 | 66 / 72 | 60 / 55 | Reorders; crowds out safety steps |
| Steer raise: building | 0 | 18 | 9 | Small |
| Steer raise: display, contact | 0 | 0 | 0 | **Hollow** |
| Steer raise: clothes, links, engraving, nobles, bolts, trade, hospital | 0-1 | 1-8 | 1-6 | Nearly hollow |
| +1 / +3 actions a cycle | 32 / 72 | 120 / 124 | 0 / 0 | **Strong and safe** in the replay |
| +1 building place | 78 | 41 | 20 | Works, but wants its own action too |
| A hall pushed into a free place, at priority 1 | 16-27 | 16-27 | 5-11 | Works when a place is free, about 1 report in 5 |
| **A hall with its own place and own action** | library 118, barracks 91 | 123, 123 | **0, 0** | **The lever to build**: hall selected in 88 and 58 |
| Quirks (6 tried) | 0-12 | 0-12 | 0-10 | Mead hall 12, the others 0-2; mostly looks |
| Hall style (rounded, light, statues) | 0 | 0 | 0 | The looks of 74 plans change |
| Landmark wish (4 kinds) | 0 | 0 | 0 | Hollow behind its gate |
| Whole preset swapped | 124 | 112-124 | 88-112 | Large, but **the same kinds of halls** follow |

What this means for `push`:
- Give the lease one building place beside the two, and one action slot beside the cycle's own. An average of 11 steps a cycle already waited at the action limit. An action taken from the fort's own three is what crowds out safety steps.
- The game side must agree: the bridge refuses an ordinary start with "already 2 unfinished building projects" (66 of the refused starts). The replay used the existing `urgent` flag; whether an extra place slows the other digs is **not known**, since diggers are shared. That needs a live test.
- Count `did` only from actions really sent, as the contract says.

**How often is there a menu?** Rows counted: seven first halls, landmark, rooms, body armour, bolts, craft shops, wells, hospital stores, noble rooms.

| Of 73 calm reports with 20+ dwarves, not young | Reports |
|---|---|
| At least one row | 67 |
| At least two different rows | 57 |
| At least three | 51 |
| Two different halls | 44 |
| Two rows, with a building place free and no digging backlog | 8 |

The menu shrinks with age: in the last year C had one row or none, and E two at most. After about five years only repeatable rows (a second hall, a landmark, a craft) keep it alive.

## Question 3: how different are the forts?
All six are Hammerstirred, `region4-1430`, preset War-hold, with the same sliders and the same seven founders [M]. In winter 254:

| | Taverns | Temples | Library | Barracks | Ranges | Cells | Bedrooms | Workshops | Landmarks |
|---|---|---|---|---|---|---|---|---|---|
| A | 4 | 3 | 1 | 4 | 2 | 6 | 98 | 29 | Shield Hall |
| B | 3 | 2 | 0 | 1 | 0 | 6 | 48 | 31 | Shield Hall, Chronicle Hall |
| C | 3 | 2 | 1 | 4 | 1 | 6 | 102 | 30 | Shield Hall |
| D | 3 | 2 | 1 | 3 | 2 | 6 | 50 | 30 | Shield Hall |
| E | 3 | 2 | 1 | 2 | 1 | 5 | 97 | 30 | Shield Hall |
| F | 3 | 2 | 1 | 2 | 1 | 2 | 72 | 30 | Shield Hall, Deep Tombs |

- One hall shape (cruciform, ring motif) in every styled hall of all six; the same first landmark; 21 workshop kinds shared by all.
- The scripted season choice picked "barracks first" in 113 of 124 seasons. By question 2 that did nothing anyway.
- So a watcher saw one fort six times, differing by luck: rooms built, books, a second landmark. Today's `seasons_on` is meant to vary the choice, but the choice itself stays hollow.

**What would make forts visibly different** (replayed or computed; how it looks on screen is a guess):
1. **Style and design language.** For the six presets, code gives cruciform, nave, pillared, round, octagonal and round halls, with different motifs, stone and first landmarks [C]. This is the strongest visible lever, and it costs no safety step.
2. **Landmark order**, once a lease can pass the "hands to spare" gate.
3. **Order of halls** through the lease's own place: a library in year 2 instead of year 5.
4. **Room size and spacing:** the plans' looks change in 51 and 105 reports.
5. Swapping presets changes farms, trade, gear and gates a lot, but the kinds of halls selected in the replay stayed almost the same (temple 48-49, workshops 76-85, bedrooms 14-19).

## Decrees: done and visible within about 10 days?

| Decree | Can the scripts do it today? | Seen when | Verdict |
|---|---|---|---|
| Honour a dwarf with a room (`give_room`) | Yes: 80 of 80 accepted [M]. It gives an existing free room, so one must be free. Built for office holders; for any other dwarf the picking has to be written | At once in the zone data. The dwarf's use of it was not measured | **Yes** |
| Memorial slab (`engrave_memorials`, `place_slabs`) | Yes, for the fort's own dead: 15 and 13 orders accepted [M] | Time to standing not measured; likely 10 days if a blank slab is ready [G] | **Yes, if there is a dead dwarf and a blank slab** |
| Memorial **hall** | 0 finished [M] | Months | No: a row, not a decree |
| Name a hall | New gardens, memorials and landmarks take a name at the start [C]. No action renames a standing hall; the same code already writes names onto gates and levers, so it is a small new action | At once [G] | **After a small build** |
| Name a squad | No. The code reads a squad's name but never writes it [C] | At once, if built [G] | **After a small build**; check that nothing finds squads by name |
| Display an artifact | 0 successes ever [M]; new code not seen live | Unknown | **Not yet** |
| Engraving theme | No. Scripts choose where to engrave, never what [C] | - | **No.** "Engrave this hall" is possible, but slower than 10 days unless it is already smooth [G] |

So two decrees now, two after a small build. That is thin for a list of four.

## The five stances
Tested as bundles of existing sliders (moved 30-80 points from War-hold), adjustments and a hall first:

| Stance | Bundle tried | Selected changes | Lost | What changes |
|---|---|---|---|---|
| build | Grandeur +60, Craftsmanship +40, Mining +30, blocks 10 | 4 | 1 | Looks of 56 plans, almost no work |
| arm | Militarism +60, Fortification +40, barracks first | 27 | 15 | Weapons (17), drafting (9), armour (8) |
| craft | Craftsmanship +60, Trade +60, Industriousness +40, idle 0.2 | 1 | 1 | **Hollow** |
| comfort | Welfare +80, Militarism -40, meals 12, drink 15, tavern first | 105 | 94 | Food (64), hospital beds (32), smaller squads (21) |
| grow | Growth +80, Agriculture +60, meals 12 | 124 | 75 | Population cap (121), farms and food (63-64) |

- **Arm, comfort and grow can be bundles.** Build and craft cannot, with what exists. All five gave different plans in only 3 of 124 reports.
- Leave meals and drink out: with sliders alone, comfort changes 56 reports (52 lost) and grow 122 (11 lost). Comfort also shrinks squads, which must not go under the fixed minimum.
- War-hold is a hard test, as its Militarism was already 150 (124 since 0.109.1). Other presets were not tried.
- For build and craft, let the stance choose **what the extra slot is spent on** (halls and engraving; crafts, gems and benches). That is the lever shown to work above, but it is untested as a stance.
- The population cap change is a setting, not something a watcher sees.

### Measured again: 24 Dec, through the ruler's own slot (0.109.2)
The table above moved sliders. Since 0.109 a stance only steers the ruler's slot (`ruler_stance_sliders` is off), so it is measured by what that slot sent. 56 seasonal reports (A, B, C, F; 14 each, every second season, autumn or winter 250 to spring or summer 257; 46 of them calm), planned as in `tools/ruler_replay.py`: four cycles, day 0, 1, 8 and 36, no lease. "New" = a step the fort itself sends in none of the four cycles; "sooner" = one it sends in a later cycle anyway.

| Stance | 5 Dec: selected changes, lost (of 124, sliders) | 24 Dec, before: reports with a step; with a new one | After | Lost | Which rules |
|---|---|---|---|---|---|
| build | 4, 1 | 3; **0** | 30; **27** | 0 | `noble_value` (sooner); new: statues for the halls |
| arm | 27, 15 | 1; **0** | the same | 0 | `arms` (sooner) |
| craft | 1, 1 | 19; **10** | the same | 0 | `encrust`, `gem_cutting` (19 new orders), `trinket_orders` |
| comfort | 105, 94 | 5; **0** | the same | 0 | `furniture`, `noble_value` (sooner) |
| grow | 124, 75 | 3; **0** | the same | 0 | `furniture` (sooner) |

- **(0.109.4) A stance slept while any lease was open** (`ruler_push.push`): on the bench of 24 Dec a lease was open on nearly all of about 190 days, so "craft" could send nothing. Now it has the slot whenever the open lease has no step to send (`ruler_stance_beside_on`). Replayed beside a hall lease on 20 reports: build sent a step in 10 (0 before), craft 5, comfort 5, grow 2, arm 0; no step of the fort's was lost. "New" was not counted apart here.
- **Craft works** since its rules got the slot. **Build was hollow and now dresses the halls** (`ruler_push._dress_hall`, `ruler_dress_on`): a statue in the temple, tavern, library or guildhall worth least, one each `ruler_dress_days` (14: six a season), three carved when none is free. Never beside a statue step of the fort's own. In the replay 23 reports sent the carving and 4 the placing: a saved report never shows the carved statues.
- Evidence for statues: all 55 orders to carve some were taken in the four forts' journals, and free ones lay in A, B and C. Of 11 put in nobles' rooms (A 10, B 1) 6 stood within a season or two (one office 78 -> 320 in worth, 1 to 6 statues); 5 waited one to four years, all in rooms with smoothing marks still open. The marks under waiting furniture were mended in 0.109.1; not yet seen in a long run, nor has a hall yet been dressed in a game.
- **Engraving is not the lever.** The bridge had a hall to smooth or engrave in most reports, but the hands are what lack: 56 of the forts' 76 engrave orders found "nothing there could be engraved" weeks after the smoothing was asked for, and on the 0.109.2 bench 526-620 jobs lay open or set aside in the rooms people use, against a limit of about 120. More orders only make that heap bigger.
- **Arm, comfort and grow do nothing new without their sliders**, and with them they cost safety steps. Tried in the replay, not built: arm with `smelt`, `steel` and `fuel` sent a step in 18 reports, new in 3; grow with `dairy`, `shearing` and `milking` in 21, new in 4; comfort with `recreation` and trinkets in 33, new in 0. Proposed: take the three off the ruler's list, or give them work of their own.

### Three stances with orders of their own (0.110, package 7.4; `ruler_stances_on`, on)
Build, craft and arm are left. An older "comfort" goes on as build, "grow" as craft (`brain/ruler_stance.py`).

| Stance | Its own small orders (2 to 4 pieces) | Only when |
|---|---|---|
| build | statues, blocks, spare doors, tables, chairs, cabinets, chests; a ready statue goes into the least worthy hall first | 15 usable stones stay |
| craft | stone jewellery, mugs, trinkets of wood and bone, gems set | 15 stones, 40 logs (60 more for trinkets) stay |
| arm | spare armour, bolts to 60 an archer, iron smelted, quivers, flasks | armour: every soldier is known to be clad, 10 bars; 12 fuel stay |

- Two orders open at most, five days between two. One a month old is taken back. Never a recipe the fort has open or plans itself.
- Its bench jobs come first among small work (`stance_bench`, class `stance` of ai-feat-donow, the last rank). That place is a loan of 8 days, asked for again every 3: with the ruler off it lapses, in danger it is given back at once.
- (0.118, `ruler_stance_poor_on`) Measured on 26 grown reports, a season each, every order made in six days: five orders and more in 22 (build), 26 (craft) and 14 (arm); with orders for a fort short of stone (wooden pieces) or iron (copper smelted, copper bolts, mechanisms) in 26, 26 and 24. The stores stand still in such a replay: it says there is something to order, not that it gets made.
- An order counts as made only when the game said "... (3) has been completed." (section `ruler_stance.filled`). One gone without that word is told as unsure and not counted.
- **Replay, 25 Dec:** 41 saved reports (forts A to F, years 250 to 258), four cycles each (`tools/ruler_replay.py --stances on` / `off`). A stance here is compared with the same fort under a ruler who sends nothing: against a fort without one, a report with his level under way showed a "lost" `dig_first` step that had only changed its name.

| Stance | Steps sent, of them new: 0.109's five | The three | Reports with a survival or defence step lost |
|---|---|---|---|
| build | 25, 17 | 54, 53 | 0 |
| craft | 26, 8 | 50, 45 | 0 |
| arm | 6, 1 | 19, 17 | 0 |

- **Arm stays thin.** It sent something in 10 of the 41 reports, craft in 25, build in 29. A fort without a forge, metal or archers has nothing to arm with that its own rules are not already making. "Five orders a season" is to be hoped for in a grown fort only.
- Unproven: no game has run these orders yet. The replay shows what is sent, not what is made.

## Proposed first menu (5 Dec; since 0.109.2 without hospital stores, with a second forge)
Temple, jail, archery range, library (hall only), tavern, a large dining hall, a named craft or workshop, bedrooms for all, bolts, hospital stores. Then landmark and "20 more suits of armour". All need the lease's own place or action first; without it a choice is advice the planner ignores.

## Gaps
- No live proof that a third building place gets finished sooner instead of slowing the other two.
- Great hall, garden, memorial hall and display have no finished example.
- Wells, tombs, hospital and suites were not pushed as leases.
- Whether 0.106-0.108 fixed any of the stuck chains: unknown until a long run on it.
- Forts with different presets were only replayed on War-hold's reports, never compared as real forts.

## The great works (added with 0.109 w3; brain/ruler_works.py)
Unproven: none has been seen finished in a real fort, so their deadlines are guesses. Two rows at a time at most (`ruler_works_rows`); `ruler_works_on` False takes them all off.

| Kind | Switched on by the lease | Offered only with | Done when the report shows | Days |
|---|---|---|---|---|
| mist | `mist_on` | running water over a level with dwarves, 40+ people, no other water work | `waterworks.works.mist.stage` done, not shut | 300 |
| magma | `magma_forge_on` | a plain forge, smelter or glass furnace, magma outside the caverns within a stair's reach, 30+ | a hall (`style` hall) at stage done | 350 |
| nature | `ruler_nature` | Design at Guided or Architect, a feature by the first stair, a library hall not yet tried | the landmark built (`stairsite.nature.hall` stands) | 250 |
| plan | `grandplan_on` | no plan yet, 30+ | two rooms of the plan in use or being dug | 350 |
| depot | `depot_where` inside | a fort whose own rules leave the market outside | `inner_depot.step` done | 350 |
| ambush, bait | `ambush_on`, `bait_on` | every way in shuts, quiet outside, 30+ / 25+ | `state` ready (or armed) | 300 / 200 |

**(0.110, package 8.6; `ruler_menu_on`)** Two kinds the forts have been seen to finish, `brain/ruler_menu.py`:

| Kind | What the lease does | Offered only with | Kept when | Days |
|---|---|---|---|---|
| landmark | a library hall of his choice in his own place and slot (`ruler_landmark`) | Design at Guided or Architect, a one-level hall in the rock not yet tried, no landmark under way | one landmark more is built, and all its pieces stand | 260 |
| missions | the sort he names goes first when there are several (`ruler_mission_first`); a rescue always before it, never one that can start a war | the fort sends missions and one came home before | two more came home; his own only if one of his sort went | 330 |

- Seen on 24 Dec: 20, 18, 17 and 15 missions home (A, B, C, F, six years); a one-level landmark built in A, B and C in 77 to 149 days. As a **lease** neither has run in a game.
- Both stand on the menu whatever `ruler_works_rows` says: they are not the unproven works that number is for.
- Not offered, for want of proof: a landmark of two levels (A and B: the lower hall 0 of 247 tiles in 337 days), a guildhall for a petition (107 asked, all answered no). Mist, bait and the others stay in the table above, counted by `ruler_works_rows`.

A lease over: nothing begun, the switch is off at once; half done, it is finished; a water work still being dug after 168 days (or at the owner's word, or when the fort needs a water work to live) is retired by the bridge. A finished fall, ambush, bait room or plan keeps its switch, for its upkeep. All of this holds with the ruler off too.
