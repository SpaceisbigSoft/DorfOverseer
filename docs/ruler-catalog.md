# The ruler's catalogue: what can be chosen, and does a choice move the fort?

Research, 23 Dec 2026, for contract v2 (dev109). No production code changed. Rerun: `python tools/ruler_finished.py <reports>` (what was finished) and `python tools/ruler_levers.py --reports <reports> --out x.json` (about 13 minutes on two cores).

**How sure is each number?** [M] = measured on the 124 reports and journals of 5 Dec. [R] = replayed: today's planner run on those reports, no game. [C] = read in the code. [G] = guess.

## In short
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

## The catalogue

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

## Proposed first menu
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

A lease over: nothing begun, the switch is off at once; half done, it is finished; a water work still being dug after 168 days (or at the owner's word, or when the fort needs a water work to live) is retired by the bridge. A finished fall, ambush, bait room or plan keeps its switch, for its upkeep. All of this holds with the ruler off too.
