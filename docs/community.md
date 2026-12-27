# What players and other tools say about our hard problems

Read 25 Dec 2026 (0.113 lane forums): 60 searches and pages, and the source of DFHack's scripts (tag 53.17-r1), df-structures and df-ai. Ideas only, nothing copied.

**How sure:** `code` = read in DFHack's source or its map of DF's data. `wiki` = one wiki page (many were carried over from 0.47 and say so). `n players` = that many said it in the thread read. **Us:** confirms / contradicts / adds, and where.

**Could not be read:** the wiki's Trade depot and Maximizing framerate pages (the site's robots rule), Reddit, one Lemmy thread. Bay12's forum turned up in no search. Steam threads show their first 15 posts. Few threads are about 53.x: most are of 2022-23.

## 1. Deadly dust and breath beasts

| Claim | How sure | Us |
|---|---|---|
| A cave-in kills anything but a ghost between the fall and where it lands; for some poisonous beasts it may be the only way ([Cave-in](https://dwarffortresswiki.org/index.php/Cave-in)) | wiki | confirms `ai-ambush`, `ai-drop` (both off, no beast met yet) |
| Trap-avoiders are caught only when webbed or knocked out ([Trap design](https://dwarffortresswiki.org/index.php/Trap_design), [thread](https://steamcommunity.com/app/975370/discussions/0/3727323242813420347)) | wiki, 1 player | confirms docs/beasts.md. The dust of a cave-in does not knock trap-avoiders out: no help |
| Furniture draws a building destroyer, and it spends no dust on furniture; an artifact piece can't be broken, so the bait lasts (Trap design) | wiki; **not so in our ninth game** (docs/beasts.md: ten days, twice, a table never gone for) | was the ground of `ai-bait` (0.118: a living animal now), `ai-ambush`; adds the artifact idea, against the owner's care for artifacts: not advised |
| It must be able to walk to the building's own level, or stand on a ramp or stair right under it ([Building destroyer](https://dwarffortresswiki.org/index.php/Building_destroyer)): so a hatch over a STAIR is in reach from below, one over open air is said not to be; one player thinks so too, untested ([thread](https://steamcommunity.com/app/975370/discussions/0/5792223132451892115)). Against it: a player who made flying beasts "smash upward through a locked floor hatch" (DF's tracker, [3391](https://dwarffortressbugtracker.com/view.php?id=3391), 0.31 to 0.34) | wiki, 1 player for; 1 player against, old | (0.113) `ai-cavern-ways` called such a hatch safe, `ai-cavern-feet` breakable. Both ask `ai-cavern-lids` now: breakable, until the scenes `hatch` and `hatch_stair` have been played. **Never seen in 53** |
| Walls, floors, stairs built by dwarves, wells, bridges and levers are not broken by it (same page) | wiki | confirms the plug and the walled stair feet; adds: a well itself is no loss, its open shaft is the question |
| A flier through a grate or bars | the tracker's 3391: they are targets like statues, broken slowly from beside; from below nobody found | scene `hatch_grate` (26 Dec: held, but it was set there by the scene: no answer) |
| Fire and breath pass through fortifications (thread above) | 1 player | confirms docs/beasts.md's doubt |
| Atom smasher: works on "most things", not the big ones; a bridge can't move under a great beast (wiki, 1 player) | wiki | confirms docs/beasts.md and `planner_cavern_ways.bridge_can_move` |
| Wall the beast off and leave it: the commonest advice ([thread](https://steamcommunity.com/app/975370/discussions/0/5992658048660696009)) | 5 players in two threads | confirms the seal |

## 2. Friends and family

| Claim | How sure | Us |
|---|---|---|
| A friend is a relationship with `love` 50 or more, and each keeps the date of the last meeting (df-structures `df.history_figure.xml`) | code | adds: a dwarf without one can't meet the need by tavern time alone. `planner_society` answers "a tavern" for all. Lane friends builds this now |
| Any talk that is no quarrel meets the need; the family need is given to dwarves with no family too ([Need](https://dwarffortresswiki.org/index.php/Need)) | wiki | adds: "misses family" can be beyond help: don't count those |
| Need levels 1, 2, 5, 10 must be met about every two years, one year, six and three months ([Talk:Need](https://www.dwarffortresswiki.org/index.php/Talk:Need), June 2026) | 1 player with a script; another's model is close | adds: one meeting a season is enough even for the strongest |
| Dwarves talk only side by side; chairs back to back between tables make more talk ([thread](https://steamcommunity.com/app/975370/discussions/0/3727324491574082033)) | 3 players, wiki on adjacency | adds: our tavern counts tables, not neighbours |
| Unmet needs cost focus first; mood follows thoughts (same thread) | 1 player, wiki | confirms judging stress and needs apart |

## 3. Soldiers' stress

| Claim | How sure | Us |
|---|---|---|
| Rest after long duty; the peaceful and mothers of babies out of the squads ([thread](https://steamcommunity.com/app/975370/discussions/0/3761104049341843083)) | 4 players | confirms `planner_off_duty`, `planner_leisure`, the swaps |
| Uniform only under orders calmed one at once (same) | 1 player | confirms the civilian months (`month_dressed`) |
| A squad with no barracks, on all year, as therapy: they seek out what they miss ([Stress](https://dwarffortresswiki.org/index.php/Stress)) | wiki, one tester | adds; close to our recreation burrow, which is freer. No need |
| One or two months of squad life a year left 93% with good lasting memories (same) | wiki, one tester | confirms the training squad; DFHack's `autotraining` does the same |
| A Train order on top of constant training stops sparring ([thread](https://steamcommunity.com/app/975370/discussions/0/5792223132449269478)) | 2 players | we give no such order: nothing to mend |

## 4. Wagons and depots inside

| Claim | How sure | Us |
|---|---|---|
| Three tiles wide all the way from natural ground at the map's edge; no trap, plate, door, hatch, statue, track or rough boulder ([Wagon](https://dwarffortresswiki.org/index.php/Wagon)) | wiki, 5 players ([a](https://steamcommunity.com/app/975370/discussions/0/3716062978731126562), [b](https://steamcommunity.com/app/975370/discussions/0/597394233225144046)); one needed 5 | confirms `ai-builder-wagonroad`, `ai-builder-deepdepot` |
| Dry pool and river beds stop a wagon until floored; a ramp may lead up or down but a row of ramps can't be crossed on the level (Wagon) | wiki | both are in the road's check already (`wagon_ground`, `wagon_tile`); no pool or river bed in any log of ours, so no floor-laying was built |
| Since 50.05 wagons need a baron, count or duke at the fort (or the monarch) and a civilisation that has them (Wagon) | wiki (Wagon, Baron), 2 players in one [thread](https://steamcommunity.com/app/975370/discussions/0/4415298705121193009) | **likely, not proven by us.** B, C, F: no title in six years, 0 wagons with every caravan counted (only those that stayed past their leaving are counted). B's road clear by our check. A: the queen lives there since summer 253, still 0 wagons, but whether its depot (the one outside: the hall's was refused by the game for years) can be reached was never read; since 0.114 `trade.wagon_way` reads it for any depot. `depot_wagon_right_on` clears nothing for wagons without a title; a wagon seen, or DF's "bypassed" message (dropped by our reports until 0.113), overrules it |
| A barony: the liaison offers it, the player picks the holder; refused, it is offered again next year; a dead holder is never replaced and the wagons stop ([Baron](https://dwarffortresswiki.org/index.php/Baron)); the old raw thresholds are obsolete since 0.44.11 ([Entity token](https://dwarffortresswiki.org/index.php/Entity_token)) | wiki, part of it old | B was offered it in 255 and 256 (some 96-99 dwarves, wealth 385,000-425,000), C and F never at the same size. **What decides (0.114): goods sold.** Asked are 20 dwarves, 100,000 made, 10,000 sold ([Noble](https://dwarffortresswiki.org/index.php/Noble); DF's own numbers: difficulty settings `land_holder_*_trigger`, read by `ai-barony` `asked`). The goods given, added up: B 7,794 in autumn 254 (no offer), 10,442 in autumn 255 (offer); A 9,280, C 8,851, F 7,253 at their last caravan, never asked. `mandates_barony_goods_on` lets the deals give what lacks. The AI takes it (`mandates_on`, unattended); its holder screen was never seen in a game |

## 5. Crossbows

| Claim | How sure | Us |
|---|---|---|
| A crossbow squad that also has a barracks drills there and hardly shoots ([guide](https://dwarffortresswiki.org/Advanced_marksdwarf_training_guide)); the range only ([thread](https://steamcommunity.com/app/975370/discussions/0/3757725080157724879)) | wiki, 1 player; another doubts his other advice | **contradicts `planner_military`: every squad got a barracks.** In all 22 kept reports (forts A and B) the crossbow squad has both; B's ten went 5.8 to 6.6 in 280 days. **Built** (`gear_bow_range_on`) |
| One dwarf a target at a time (guide) | wiki | our two ranges a squad may be too few for ten |
| A single stack of practice bolts kept them from shooting; mended by 53.01 (DFHack `fix/archery-practice`) | code | nothing to do on 53.17 |
| Bolts out of bins, near the range (same thread, [another](https://steamcommunity.com/app/975370/discussions/0/6490302633976131444)) | 3 players | adds: we set no bins only for the defence pile |
| A bone gives 5 bolts, a log or a bar 25 ([Bolt](https://dwarffortresswiki.org/index.php/Bolt)) | wiki, and B's stock: 351, two lots, 361 | the AI counted 25 for each until 0.114 (`gear_bolt_supply_on`) |
| With an empty quiver they run at the enemy and jump off walls (second thread) | 2 players | confirms the reserve (`split_bolts`) and "never from the open" |

## 6. The Siege Update (53.x)

| Claim | How sure | Us |
|---|---|---|
| Stairs and floors built, natural walls dug, rams, traps remembered and avoided ([53.01](https://dwarffortresswiki.org/index.php/Release_information/53.01)) | release notes | confirms `planner_siegecraft` |
| Diggers with great picks only in worlds made since ([thread](https://steamcommunity.com/app/975370/discussions/0/725769023703336396/)) | release notes | ours was made on 53.16: they can come |
| They dig or build when the ordinary way is shut, trapped or much longer ([thread](https://steamcommunity.com/app/975370/discussions/0/686367559407178863/)) | 1 player | **adds: a sealed fort invites digging.** One way left open into a killing ground may hold better. 0.114: by DF's weights it only decides where they come (docs/sieges.md); built, off |
| Built walls last by their stuff; reinforced ones (two blocks, one bar) much longer ([53.01](https://dwarffortresswiki.org/index.php/Release_information/53.01), [Siege](https://dwarffortresswiki.org/index.php/Siege)) | release notes, wiki | we put up plain ones since 0.113 for speed: right in the breach, not for a gate's flank |
| Bolt throwers, cage traps and a trapped passage held one siege (thread above) | 1 player | confirms the bolt thrower; traps lose worth with each survivor: move them between sieges (Siege): since 0.114, those behind the gates |
| Kill the leader and they may go; four goblins carry a ram | 1 player | adds the leader as a target; rams: lane armies |
| How anybody holds a fort against diggers for years | nothing found | open |

## 7. Jobs nobody takes

| Claim | How sure | Us |
|---|---|---|
| Building, smoothing, engraving, hauling to the dump left alone in big forts while the tavern fills; a small burrow round the job, or "only selected", gets it done ([bug 12966](https://dwarffortressbugtracker.com/view.php?id=12966), 50.12-13, open) | 1 report; [similar](https://steamcommunity.com/app/975370/discussions/0/3727323242822787575), 3 more | **adds: fits B's shore well, 97 days, nobody came.** Built, off: `lone_builder_on`. The well did get built in two of five games; in game 2 the near-gates burrow kept 47 civilians from it |
| Suspended sites, an item in the way, the trade not given ([thread](https://steamcommunity.com/app/975370/discussions/0/3716062978728199924)) | 7 players | confirms `suspendmanager`, `ai-labor` |
| Water left in dropped buckets keeps them from use and can clog a well; emptying them makes DF look again at who needs help (`fix/dry-buckets`) | code | adds: DFHack runs it weekly unless switched off. since 0.113 emptied at once when a patient waits (`f_repairs`) |
| Seeds that lose a mark make everyone try and fail to plant (`fix/general-strike`) | code | adds; daily by default |
| Patients drink water only, from a clean source ([thread](https://steamcommunity.com/app/975370/discussions/0/3727323242806454016)) | 7 players | confirms the wells |

## 8. Taverns

| Claim | How sure | Us |
|---|---|---|
| Keepers pour too much; three cut to one made brawls fewer and milder; performers pour too ([thread](https://steamcommunity.com/app/975370/discussions/0/3716062978746986829), [Tavern](https://dwarffortresswiki.org/tavern)) | 1 player counted, 4 agree on the pouring, 1 never had a brawl | confirms: our reports show one keeper a tavern. `STAFF_MAX` allows two: leave it at one |
| Friends and kin join in; soldiers make it deadly (Tavern) | wiki | confirms `planner_tantrums`, `ai-fights` |

## 9. Pumps, magma, frost

| Claim | How sure | Us |
|---|---|---|
| Magma stacks are slow; a 3x3 chamber at each outlet cuts that to about a fifteenth; no gain for water ([Screw pump](https://dwarffortresswiki.org/Screw_pump)) | wiki, one builder | adds, for the magma work (off) |
| Screw, block and pipe all magma-safe; power from the top; hang the stack from a gear so that one lost pump does not take down all above (same) | wiki | adds the last one |
| Frost | the page has nothing | open |

## 10. Speed

| Claim | How sure | Us |
|---|---|---|
| Creatures cost over 60% of the time, pathfinding under a tenth of that; sight is the slowest, and pairs over 26 tiles apart are skipped ([Lag](https://dwarffortresswiki.org/index.php/Lag)) | wiki | adds: several halls far apart beat one great one; walls between, not doors |
| Animals butchered or caged; items under some 10,000; blood cleaned (same) | wiki | confirms `autobutcher`, `ai-cleanup`, `deteriorate` |
| `timestream` moves the calendar up to 9 ticks a step and leaves water and marching armies behind | code | **not for us:** our timings, wells and sieges are measured in ticks |

## 11. Other automation

| Tool | What it does | We lack |
|---|---|---|
| DFHack control panel | thirteen repairs on by default: buckets, seeds, prayer, room owners, lost squads, instruments and more (code) | the look: section `repairs`, journal `dfhack_repairs` once a season (0.113 shorewell) |
| `fix/stuck-squad` | a squad lost on the world map comes home with the next one out | said since 0.113 (`f_repairs`), and run at once with others on their way home |
| `preserve-rooms` | keeps the rooms of those away on raids and gives office rooms to the new holder | we re-give rooms after the fact |
| `autotraining`, `idle-crafting`, `tailor` | needs met by turns | nothing (`planner_training`, both used) |
| `immortal-cravings` | food and drink for those who need none but crave it | only for a goblin or vampire among the citizens |
| df-ai (to 2022) | one layout, an ordered list of what to dig next, a tenth of the people's checks at a time, a share of the people as soldiers; no word on stress or needs | nothing new since docs/prior-art.md |

## The insane, asked again (26 Dec 2026)

The owner asked whether one gone stark raving mad should be locked in a room with food and drink, if players hold that for best. They don't:

- The insane eat, drink and sleep no more, whatever stands beside them ([wiki, Insane](https://dwarffortresswiki.org/index.php/Insane)). There is no cure, and the raving attack nobody.
- What players do is lock the door or wall one in who happens to be in a room, so that he dies out of the way ([wiki](https://dwarffortresswiki.org/index.php/DF2014:Insanity), [Steam](https://steamcommunity.com/app/975370/discussions/0/3874844466812221757/)). Nobody was found who keeps one alive that way.
- So no room is built. The AI goes on as the owner decided on 26 November: their thirst and hunger are set back through DFHack (`insane_water`), and its own doors between them and deep water, magma or a drop are locked while they are near (`brain/planner_insane.py`).

## Strange moods (read 26 Dec 2026)

| Claim | How sure | Us |
|---|---|---|
| The mood is of the highest moodable skill, a tie by lot; other skills don't count ([Strange mood](https://dwarffortresswiki.org/Strange_mood)) | wiki, code (DFHack's strangemood) | adds: a glassmaker who becomes the better miner asks for stone (`glass_mine`) |
| A cloth kind the fort never made is asked all the same: keep a few bolts of each (same page) | wiki, code | confirms the kit |
| Raw glass bought does not count as made here, so clear and crystal are not asked for because of it (same page) | wiki, code | confirms: only green is bought |
| Soldiers on duty have no moods, recruits do; one off duty may (same page) | wiki; DFHack goes by the profession alone | in doubt: `moods_glass_draft_on` makes the mood rarer at most |
| The countdown begins anew with each thing fetched (same page) | wiki, our clocks | confirms `mood_timeout` |
| Whether bought cloth will do: the page doesn't say | - | our logs: it does, 14 of 14 fetched |
