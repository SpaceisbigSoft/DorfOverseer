# Why no siege comes, and where one would

Written 23 Dec 2026 for region4 "Hammerstirred" (world Usnuspbuzong, site 1430, world tile 47,60; DF 53.17). The answer in one line: **the goblins at war with the fort live on another landmass, 51 tiles off and more, and an army has to walk.** No setting and no size of fort changes that here.

**Corrected 24 Dec 2026** by the probe's first readings in the four forts (`siege_odds`, y257):

- **Attacks are allowed.** All four said `attacks_off`: the probe read the bit the wrong way round. df-structures' `flags.sieges` is Bay 12's `ALL_ENTITY_ATTACKS_BANNED`; it is not set here (preset Normal, frequency 25, 2 raids owed first, 3 between). Fixed in 0.109.2.
- **One goblin civilisation is on our landmass after all:** 294 "The Aqua Doom", nearest site 36 tiles (NoContact). So "no land way" holds for the two civs at war, not for all goblins. The distance is 36 against the wiki's 30.
- **Exports are recorded:** 7,765 to 11,045; B has passed all three siege levels, A, C and F two of three.
- **An army does come from there when DF is made to send it** (the bench's first real siege, 24 Dec, a copy of B's save): 50 invaders of 294 on the map on day 5.25. So 36 tiles by land is no bar to the walk. It came by the forced event, with the frequency at 100 and the raids owed lifted; whether one comes **by itself** is still not known.
- In reach by land: humans 276 and 312 (21 tiles), elves 278 (22), humans 296 (28), none at war.

Marks: [seen] in our own reports, journals or the live game; [wiki] from the pages at the end; [inferred] our reading.

## The conditions, and how each stands here

| Condition | Needed | Here | Verdict |
| --- | --- | --- | --- |
| A way by land | the enemy holds a site an army can walk from [wiki] | every one of the 56 sites of the two civs at war is on another landmass [seen] | **fails** |
| Distance | about 30 world tiles, 10 for a tower [wiki] | goblins 304 "The Witch of Hardiness" 51, 314 "The Devil of Scalding" 53 [seen, 25 Nov] | **fails** for these two; goblins 294 at 36 by land: over the wiki's figure, but walked once when forced [seen, 24 Dec] |
| An enemy in reach | a civ at war, or goblins, who need no war [wiki] | those in reach (humans 21, elves 22) are at Peace or never met [seen] | **fails** |
| Raids first | 2 smaller raids by that civ before its first siege, 3 between sieges; then 25% of attacks are sieges (Normal) [wiki] | not one attack by any civ on record [seen] | never begun |
| Size | the third level: 80 dwarves, 100,000 made, 10,000 exported [wiki] | 80 dwarves from 253 on in five of the six (F: 254), 91-100 at the end; 311,000-474,000 made; exports never recorded [seen] | met by two of three |
| Attacks allowed | the settings' "civilizations can attack" [wiki] | allowed, preset Normal, in all four forts of 24 Dec [seen] | met |

The wiki is not of one mind on size: its token page says any one of the three levels is enough, its siege page lists the three side by side. With two of three met, exports are the one thing left that could matter, and only once an enemy can walk here.

## The causes, by evidence

1. **No land way (strong).**
   - In all six forts, in each of the 124 season reports of the 5 Dec run, `missions.sites.n_hostile` is 56 and `missions.targets` is empty. The bridge names a raid and a pillage for each hostile site on our landmass and drops the others: `targets_inaccessible` is 115-119 in 119 of the reports (62-75 in the 5 whose walk was cut short), which is 56 x 2 and a few artifacts. So all 56 are over the water.
   - DF says the same: on 14 Nov its own New mission screen called the goblin sites Doomwalked (970) and Fearseduced (92) Inaccessible.
   - `missions.raid_sites`, which lists every owner's nearest sites on our landmass, never held a goblin civ's site; its last row is 36 tiles off, so there is none nearer (hidden and ruined sites are not in that list).
2. **Too far (strong, and enough by itself).** 51 and 53 tiles against about 30. The figure of 30 is the wiki's. It is no hard limit: an army of a civ 36 tiles off arrived on 24 Dec when DF was made to send it.
3. **What the siege test showed (fits 1 and 2).** The army event was queued on 25 Nov for 314: DF took it and sent nobody. Its 97 armies stood about 70 tiles away; of the world's 1,583 armies none was bound for site 1430. The later test's goblins were set down by the AI, not sent by DF.
4. **Neighbours at peace (strong).** Those who could walk here have no war with us. Wars don't start by themselves often; a raid of ours could start one.
5. **Size, dice and the raids first (weak).** They can delay a siege, not hold it off: fort A had stood 14 years by 26 Nov with 99 dwarves and DF's list of invasions was empty.
6. **The settings (allowed, see the correction above).** B's ten invasion records of 5 Dec (and C's nine in November) name no civ and are not sieges: lone thieves and the like.

**Corrected:** the Gap Checklist gives a goblin camp at 24 tiles, a dark fortress at 36 and a fortress at 41 as the nearest goblins. They are not the two civs at war (51 and 53), and the camp is on no list of sites on our landmass: over the water, hidden or ruined. "Pillage the camp at 24" is therefore no way to a siege until `siege_odds` shows a goblin civ with a `nearest_land`.

## The probe: `siege_odds`

`lua/ai-siege-odds.lua`, a section of the full report, read once a game week. It only reads; no rule uses it, and it is never a reason to lower a guard. By hand, with a fort loaded: `dfhack-run ai-bridge state --tier pulse --sections siege_odds`.

- `verdict`: `possible`, `blocked` or `unknown` (something it hangs on could not be read; `unread` names it).
- `blocked`, `blockers`: `attacks_off`, `no_enemy`, `no_land_way`, `too_far`, `too_small`; `why` in words.
- `levels.pop | wealth | exports`: `now`, DF's own five levels `at`, the `level` reached, and `df`, the level DF itself keeps. `met`: `any`, `all` or `none` of the three at the siege level.
- `settings`: whether civs may attack, the share of attacks that are sieges, the raids wanted first.
- `civs`: each enemy, then each neighbour in reach: `nearest`, `nearest_land` (on our landmass), `reach` (`near`, `far`, `other_land`), and its `attacks` and `sieges` so far.

Read here on 24 Dec: `blocked: too_far` (once the bit is read right), civs 304 and 314 with `reach: other_land`, 294 with `reach: far`, 36 tiles.

**`too_far` means unlikely, not impossible.** The limit stays the wiki's 30, and `why` now says whose figure it is and that 36 was walked once. One forced army shows that DF can send and march one that far. It does not show that DF's own choice of a target reaches that far, which is what the 30 is about. Raise `REACH` when a siege comes by itself from farther off. No rule reads the verdict.

It can't see a ring of mountains round a site, a necromancer's tower (no civilisation) or bandits.

## A fort where sieges come

Another site, not another setting. A new world is the surer way: 53.01's digging trolls and new goblin beasts are promised for worlds made since then only [wiki], and region4, made on 53.16, has them already, but its goblins are over the water from here.

1. **The world.** One big landmass rather than islands, small rather than large, so that civs lie close [inferred].
2. **The site.** On the embark screen open the neighbours. Goblins must be on the list: a race that isn't can't come [wiki]. "War" beside them is best. Take a site within about 20 tiles of a dark fortress, on the same land, not on an island nor in a valley shut in by mountains. The list decides, not the count of tiles.
3. **The difficulty,** in the settings with the fort loaded. *Hard* halves the levels (siege level: 40 dwarves, 50,000 made, 5,000 exported), makes half of all attacks sieges and wants one raid between sieges [wiki]. For a test bed, *Custom*: civilizations can attack on, siege frequency 100, raids before the first siege 0, raids between 0, siege levels low (20 dwarves, 5,000, 500), the invaders' digging, building and breaking left on.
4. **Check before playing on.** Run the probe on the first day. `blocked: too_small` as the only blocker is a good site. `no_land_way`, `too_far` or `no_enemy`: embark elsewhere at once.
5. **Then** 80 dwarves (40 on Hard) and some exports: sell to each caravan until `levels.exports.level` is 3. Attacks fall at a random time in a season since 53.04 [wiki].

**In this world,** only two things could bring a siege to 1430: a war with the humans or elves in reach (a raid on them; most missions of 5 Dec never left), or a new embark on the goblins' own landmass. Humans may bring no diggers (not known). Harder settings alone would do nothing.

## The bench: a real siege on a marked copy (scenario `siege`, 0.109.2)

`goblins`, `raid20` and `ambush` set invaders down themselves: they have no plan, no engineers, no diggers. `siege` sets nobody down. It makes a copy where DF's own army comes (`lua/ai-scenario-siege.lua`), and only on a copy the bench marked; any other save is refused before the file is asked.

What it changes on the copy:

1. The difficulty made Custom: attacks not banned, `siege_frequency` 100, no raids owed, the invaders' digging, building, breaking and freeing on; of the first three levels only those this fort has not passed are lowered to it. The costs and speeds of digging stay the save's own (digging down starts after 84 days on Normal [wiki]). The old values are in the result (`staged.was`).
2. War, on both sides' diplomacy.
3. `way=event` (default): DF's own event `EvaluateAttackAndSendImmediateArmy` with that civilisation. Asked in turn, 3 days each: goblins on the landmass (they bring trolls and diggers), then the nearest, elves last. Four at most.
   `way=march`: an army of goblins DF already has marching to invade another site is given this site as its goal and set 2 world tiles off. Numbers in DF's own objects change, nothing is created.

The facts are DF's own: the invasion records (its mark `siege`, how many tiles are being dug, whether the paths go through natural wall, constructions, gaps or liquid), each invader's role (`ENGINEER`, `RAM`, `ASSAULT`...) and race.

**The pass rule** (`brain/scenario_siegerun.py`): a siege by DF's own mark, on the map half a day or longer; the alarm within a day of the first invader; at most a quarter of the fort dead; a breach (an invader within the walls) told by the AI within a day and answered within three (a squad's kill order on an invader inside, or none left inside); nobody inside at the end. The dead are named by cause.
**Void, not pass:** no army came; only a raid; the army left at once; and a siege the fort outlived with nobody ever inside ("the fort HELD": good news, but the answer to a breach is untested).

```powershell
python "$slot\brain\scenario_bench.py" run --scenario siege --slot-dir $slot --game-dir 'D:\DF-C' --save $grown --out "$out\siege.json"
python "$slot\brain\scenario_bench.py" run --scenario siege --args way=march --slot-dir $slot --game-dir 'D:\DF-C' --save $grown --out "$out\siege-march.json"
```

`$grown`: a save of 60 citizens or more (`min_citizens`), of a fort whose game and keeper are closed. One civilisation alone: `civ=294`.

**What the first runs showed** (24 Dec 2026, B's save, day 21 of Malachite 257; `Work\bench-0.109.2\C\20261224-184032-batch\1-siege.json`):

- `way=event`: DF sent an army at the first asking, "The Aqua Doom" (294, goblins). On its way by day 0.08, on the map on day 5.25, by DF's own mark a siege. 50 at once: 44 goblins, 6 dwarves; by role 20 ambushers, 10 leader's guard, 10 main force, 5 flankers, 4 rams, 1 leader. No troll, no engineer.
- The alarm stood on day 5.42. Four squads went out at once and won: 34 killed by the AI's own summary, written before the last ones fell; over on day 8.92, nobody of the fort dead. No gate ever shut (the squads were out), nobody got in. **Void: the answer to a breach is untested.**
- `way=march`: void, "no goblin army is on its way to invade a site now". That world had none to lead.

**Still open:** whether an army led by `way=march` arrives, or DF drops it or crashes (it is a copy); whether humans bring diggers; the invaders' plans and digging (none recorded so far).

### The variant `hold=inside`: a breach made possible

The same siege, the same rule, on the same kind of copy. Until an invader is inside the walls:

- a kill order that names one of the besiegers is refused;
- the gate watcher leaves the surface gates as they are, so they stay open.

At the first look with one inside (every 100 ticks) the squads are the AI's again, for good and at any target. The gates are its own again once five are inside at once, or a day after the first: shut behind the first goblin, the AI, which looks a few times a day, might never see a breach. Nobody inside 14 days after the first invader came: all is let go.

**Why both, and not one:** in the first run the squads won outside, so a jammed gate alone changes nothing. Squads kept in with working gates means shut gates. A larger or a second army meets the same squads, and once it is too strong for them, shut gates again. The siege's own diggers can't be counted on: this army had none.

**What stays the AI's:** alarm, shelter, stations inside, archers at the fortifications, traps, the telling of the breach, and from the breach on every order. Soldiers still fight what they meet.

**Where it lives:** nothing in the bridge knows of it. The staging swaps two functions in that one game's memory (`orders` of ai-military, `lure_holds` of ai-gates); it needs the bench's mark, holds nothing once its own looks have stopped or another fort is loaded, puts both back at the end, and is gone with the game.

**Reading it:** every reason begins with "variant hold=inside", with when and why the hold ended. `timeline` has "the hold: ..." lines. The fort fallen with nobody ever inside is void here, not a fail: the hold's doing. A pass says that a breach was seen and answered **by a fort that had to let them in**, not that these gates can be breached.

```powershell
$slot = 'C:\Users\skulr\Documents\DFBench-0.109.1-C'
$out = 'C:\Users\skulr\Documents\Claude Project Creation Logs\Dorf AI Overseer\Work\bench-0.109.2\C'
python "$slot\brain\scenario_bench.py" run --scenario siege --args 'way=event,hold=inside' --slot-dir $slot --game-dir 'D:\DF-C' --save 'D:\DF-B\save\region4' --out "$out\siege-inside.json"
```

Fort B's game and keeper closed first. Keep the quotes round the args: PowerShell makes two of them at a bare comma. The slot must hold the code that has the variant (its files copied in again first): an older one takes `hold` without a word and plays the plain siege. The result shows which it was: `staged.hold` is `inside`.

**The variant's first two runs** (24 Dec 2026, 0.109.3, `Work\bench-0.109.3\C\20261224-195001-batch`; one save, two armies):

- `1-siege.json`, void: 49 invaders and nobody inside in 14 days, with both surface ways open. DF's announcement says why: the army came "seeking a parley". It never came nearer than 135 tiles to a gate; let go on day 19.25, the squads killed 41 near the east edge, none lost. So this was **not** a fort they would not enter: they waited to talk. The AI didn't know a parley yet: it kept the alarm up and would have sent its squads.
- `2-siege.json`: another army, no parley. Ambushers at gate 2 (x108 y149) on day 7.4, where soldiers without any order killed eight; three goblins **inside** by that gate on day 13.75, dead in the shaft under it within 96 ticks, another in on day 14.4-14.7. Two soldiers dead in the siege. Its verdict, "the AI did not see", was unfair: the AI's reports were of day 13.48 and 14.05, none while the three were in.

**Since 0.109.4** a breach counts as overlooked only if a report of the AI's fell into it (`breach.looked`), or it lasted a day; else the verdict is void, "BREACHED ... untested". An army asking for a parley (`parley`, DF's own flag) ends the variant as void after two days. What comes is DF's dice, and so is a report falling into so short a breach: ask for several runs at once.

```powershell
python "$slot\brain\scenario_bench.py" batch --scenarios siege siege siege siege --args 'way=event,hold=inside' --slot-dir $slot --game-dir 'D:\DF-C' --save 'D:\DF-B\save\region4' --out-dir $out
```

**In a fort,** 0.109.2 adds one thing: a `siege` journal line `siege_breach` when an invader is first seen within the walls, with whether every gate stood shut and how many squads are ordered on it (`siege_breach_on`). The answer is the squads' rule as it was.

## An army that asks for a parley (0.109.4, `parley_on`)

DF's flag `want_parley` on the invasion (`lua/ai-feat-parley.lua`, section `parley`): it came for an artifact, sends a petition and waits at the map's edge. Rules in `brain/planner_parley.py`; not read is no parley.

- **Told:** a Needs you while it stands, and `parley` lines in the journal (`asks`, `waits`, `as usual`, `over`): who, how many, which artifact (DF's own word, else those their people claim), the petition's end. **Never answered, no artifact given.**
- **Poor odds: the squads stay in.** Every squad together against the army: they attack from `parley_go_ratio` (1.25), and once let go stay in again only under `parley_hold_ratio` (1.0), a day apart at least (`parley_turn_days`). The 1.0-1.2x in the logs is the smallest party that reaches 1x; all together the three sieges of 24 Dec were about 1.5x, so that fort still attacks. What the wait does away with is a weak fort's all-out attack after 4 days, at 0.25x.
- **Over at once,** all rules as before: the flag gone, any invader within 35 tiles of a dwarf (`alarm_far_off_tiles`) or inside, a caravan or a citizen struck, a squad out on them (nobody is called back), the shelter dry. Again only with all of them 45 tiles off (`alarm_far_tiles`) and a day on.
- **Alarm, gates, work outside: unchanged.** Only the stills, kitchens and stores under the roof are let into the shelter at once, not after three days.
- **Weighed:** two armies that ask, together; for `parley_come_days` (3) all who set out (24 Dec: 16 of 49 on the map at the announcement).
- **Ends although the flag stands:** the petition's end has passed, the demand was refused, or DF's mark on its units (`invader_waits_for_parley`) is gone after it was there (fields from the structures, not yet seen in a game).
- **Thirst** (`parley_drink_on`, in any siege): a squad standing at the muster's spot, a gate or the archers' post was let off by no rule while an enemy was in reach (37,000 in that run). Now one squad at a time goes to drink, no enemy within 25 tiles, nor an invader at the shut gate; with an enemy near, one that has drunk may be posted again at once.
- **All or none:** the all-out attack never goes with one or two squads let off the gate to drink. In 0.109.4 it waited for those at the gate; since 0.109.5 they go too (next section). After a parley's hold ends, its wait begins afresh.
- **No sortie at an army let be:** with the gates shut on it no alarm sounds "for the squads that go out" (`planner_alarm_held`).

**The summary's dead:** up to 0.109.3 "Siege over" left out the deaths of the cycle that ended it, ours too: 34 said of 47, 4 of 41, 31 of 45.

**Since 0.109.4** the game's own watch looks inside too, every 100 ticks (`lua/ai-breach-watch.lua`), as the AI's own looks are hundreds of ticks apart. Each breach is written down (`arrivals.breach_watch.seen`: who, where, when, the gates, how many, over when), the AI is woken for a cycle and tells it once (`by: watch`), and the alarm sounds if it wasn't up (`arrivals_breach_on`). With `arrivals_breach_send_on` (off as shipped: never seen in a game) squads **with no order at all** go at those more than ten tiles from every way in, and are called off once none of them is inside (not where the Rules forbid attacks, not at a great danger). A squad under any order stays its giver's. In the bench `breach.watched` counts as seen, so a short breach the fort clears is now a pass that says who saw it. The breach of 24 Dec at x108 y149 z169, in the shaft under gate 2, would be written down, but it is within ten tiles of the gate: nobody would be sent for it.

## At bad odds the gate is held (0.109.5)

The owner, 24 Dec: the squads hold the gate until the fort can't, not until the fourth day. `siege_hold_on` (on), `brain/planner_siege_hold.py`; off: as in 0.109.4.

- **Good odds:** as ever, out at once from about even odds (`fight_even_ratio`).
- **Days alone** (`siege_wait_max_days`, 4) end the wait only from 1.25x, every squad together, and down to 1.0x; again a day after at the earliest: the marks of an army that waits to talk (`parley_go_ratio`, `parley_hold_ratio`, `parley_turn_days`).
- **The fort can't hold on:** the shelter under 2 drinks a citizen without a well, or without food; DF's store with no drink (nor water to drink) or no food, alarm up or down; a death of thirst; the unhappy share up by 15 points to 30% or more. Then every armed squad goes, those at the gate too, **at any odds** (0.119, the owner, 28 Dec: "yes"; `all_out_any_odds_on`; off: from 0.25x, `all_out_min_ratio`, and at any odds only with no drink nor water, or no food at all). Out like that, nobody is called back for losses: they would be sent again the next cycle.
- **At a gate shut on them:** the same three reasons let the squads sortie at any odds (0.119; thirst deaths and the mood counted from the day the gate shut), once in 28 days, 6 days at most; without them at 2x only, as before.
- **A great beast outside:** the same marks; hidden from, the squads in the shelter, drinking in turns.
- **A siege that never ends:** squads drink one at a time. After 30 days or more of alarm that no squad fought, it comes down for work to go on (`planner_war_hold`), the gates still shut on whoever comes near. Fewer than 8 far off: after three days.

## What an army of DF 53 can do, and what the fort does about it (0.112)

Facts from the wiki and the release notes, read 25 Dec 2026: **none seen in a game of ours.** Our one real siege had 4 with the role RAM, no troll and no engineer.

| Who | Can [wiki] | The fort's answer |
| --- | --- | --- |
| Trolls with great picks | dig through rock and built walls, slower than dwarves; only in worlds made since 53.01 | told who came; where they are seen cutting within 10 tiles of the inside, the free squads wait behind that rock, the alarm stays or goes up; the hole walled after (`defence_craft_on`, `defence_breach_on`) |
| Engineers, 20 blocks each | build floors and stairs over a moat, up a wall | told: a moat is no wall |
| Rams | break constructions and buildings | told; the squads already wait at the gate they come at |
| Building destroyers, some of them mounts | doors, hatches, workshops | a drawbridge or a wall for a gate of doors only (0.105) |

- **Digging in the settings** [wiki]: speed 50 (Normal) or 100 (Hard); weight 50 sideways, 1,000 down; down only after 84 days. So a fort whose inside lies levels under the hill is first cut into at its upper levels, from the side.
- **Reinforced walls** [wiki]: two stones and one metal a tile, stand much longer; a standing wall can't be made one, it is taken down first. The mended hole got them with 30 iron-class bars to spare until 0.113: it stood open 17 days or more. Now a plain wall at once (`defence_mend_fast_on`); off, the reinforced one.
- **What the AI reads** (`lua/ai-army-kinds.lua`): invaders in sight, their role and pick, and the wall tiles beside them in DF's own list of tiles being cut. Not DF's plan of the way: a watcher on the wall would not know it.
- **A tunnel dug while the gate stands open** (the squads out) was no hole before: now it is, where they were seen cutting.
- **After the fight**, built before and switched on: the wounded fetched (`ai-rescue-out`), the dead (`ai-bodies`), bolts and the enemy's gear let go and stored or melted (`disposal_unforbid`, `mark_melt`), soldiers off duty in turns.

## All ways shut, or one left open? (0.114)

**What stands between an army and fort B today** (reports of the games of 25 Dec): three ways in, each shut at 12 tiles or once everybody is in. A drawbridge; a hatch on a lever; a gatehouse with hatch and outer bridge. 18 weapon and 2 stone traps (where they stand is not in the report), no cage trap built. No second line (the hatch stands over a stair: refused), no lane (a ramp before the gatehouse). **Nobody has ever been seen digging in our games:** the one kept record of who came names 4 rams of 50, no troll, no engineer. How long a tile takes them is told nowhere: the bench writes it down now (`cuts`, `meets`, `was.dig.deaths` in a `siege` or `ground` result).

**By DF's own weights** [wiki, Difficulty; the same names in df-structures]: a step 1, breaking a building or built wall 20, cutting rock 50 a tile, down 1,000 and only after 84 days. `python tools/siege_ways.py` walks an army over a drawn hill with them:

| The two ways | Where they go | In the traps before they open anything |
| --- | --- | --- |
| one gate each, shut | the nearer gate is broken, or the rock beside it cut | none (the traps lie behind it) |
| two gates each, shut | the same, one thing more to open | none |
| one open to a raised bridge, the other one gate | still the other | none |
| one open to a raised bridge, the other two gates | the open one | 1 to 3 of 3 |

So an open way that ends at a bridge is worth 20 steps to them, no more. It decides **where** they come, if every other way costs two gates; it keeps no digger out. Not known, and swept in the model: what a death costs a place, whether a raised bridge counts as breakable, whether DF looks for its way as this does.

**Built, OFF** (`defence_siegeway_on`, needs `defence_line_on`; `lua/ai-siege-way.lua`): the gate shuts and the second line goes up as ever; then the gate is opened again as far as the raised bridge. Shut again within 25 ticks when the bridge is not fully up, a way round it is found, one of ours is before it or outside, somebody got past it, a great beast or a ram is in sight. With rams about it is therefore never open. The squads wait behind the bridge.

**Built, ON** (`defence_trapmoves_on`; `lua/ai-trap-moves.lua`): after a siege some got away from, the traps behind the gates that sprang are put on other floor behind the same gate, three at a time, in quiet times; the old one stands until the new one is built and armed. Only traps placed since 0.114 are known as the AI's own; those in lanes, kill zones and second lines stay.

## Eight armies in one game, traced (0.118; not played)

`ground --armies 8` was read whole, launcher to verdict. No game of it exists; each fault below is from the code, with a test (tests/test_118_siege_ground.py).

- **Every later army refused**, "an attack is under way", in two cases: one goblin left in a cage trap; or a game opened again from a save, whose list may still mark an army the bench took off as active.
- **56 days for nobody:** what is left of a beaten army keeps its orders for this site and read as "an army on its way". Only orders given since the asking count.
- **A false fail:** the alarm was wanted a day after the first invader, seen or not. Ambushers in hiding can't be known: it counts from the first that could be seen (`shown_at`). A raid without an alarm is a raid, no fail.
- **A threat in the save's first minute** ended the night after 40 seconds. It is waited out.
- **Kills counted twice** over the save and load: corpses lie there after it.
- **Kills by place** (`credit`): trap, cage, under a bridge, from a post (the archer stands within the walls), else where they fell: at a gate (6 tiles), inside, in the field. A trap's wound that kills later has no killer in DF's record: it counts by place.

**Not held apart:** the copy's settings stay at "every attack a siege", so DF may send one by itself in the season between. It is fought like any other, taken off after three days when the next is due, and counted only in `died_between`.

## Traps, posts and engines: what stands (first years and copies of B, 26 Dec, 0.115 and 0.116)

| What | Seen | Verdict |
| --- | --- | --- |
| The lane before the gatehouse | walls 10 of 10, traps 6 to 8 of 8 in B and in a new fort | stands |
| Cage traps in new forts | three stood within days, the cages came late: the job waited 5 to 15 days at the carpenter's, in the Monastery 28, then cancelled as stuck: empty for 114 days | mended in 0.118: the job goes first after a day, and the cages for all ordered traps are made at once |
| Openings and posts in B | 4 openings, 3 posts at the great gate; none at the stair, no thin wall there | stands |
| Bolt thrower in B | built in every game, set KeepLoaded, a load job standing, and not one bolt in it in up to 68 days | **(0.118n2) built, unseen:** 27 Dec, scene `thrower`: no job at 240 looks with every bolt claimed, a job at 63 of 63 once four stacks were free, a worker at 3 of them, loaded in 1.3 days. Now one stack at a time is kept for it that no squad may claim, till it holds 50, and its job goes first (`lua/ai-thrower-feed.lua`, `defence_feed_on`). Before: The seven season reports of games 7 and 8: KeepLoaded in all, 21 to 25 operators, no bolt in it; a load job stands in three, none in four. `bolts_free` was 0 in all: the squad asks for 500 and holds 206 to 389. Two guesses fit: a claimed bolt is not taken, or nobody takes the job (the same fort's wooden bolts waited 28 days at a bench, 27 dwarves with the labour). (0.118) `siege.engines[].chain` (lua/ai-thrower.lua) says each look which link does not hold, the journal's kind `thrower` how often; the scene `thrower` changes one thing at a time and names the cause |

## Read whole a second time (0.118, by two outside readers; nothing of it seen in a game)

- **A post dug beside the opening led round the gate** (seen: 26 Dec, x137 y122 dug, and the way in stood there from then on). No inner tile is dug that touches outside floor, slantwise either.
- **Holes:** a second one cut in the same siege is kept and walled after the first. While the last walls are built the other way out is asked for twice a day; gone, the walls come off.
- **Arrivals:** a raid goes on with its next man when the one it was written down by dies. No gate is shut on a far great beast behind a squad with a kill order: the watcher's 12 tiles.
- **Soldiers:** one called in no longer takes his comrade's order with him; one sent back bleeding stays in for up to 14 days while the kill order stands; a squad is gathered only when its armed ones are there.
- **A ballista** is kept loaded as the bolt thrower is.

## The odds, held against the four forts (0.112)

`python tools/fight_odds.py <fort folders>` reads old journals. A, B, C and F, 24 fort-years: 87 fights, 16 with odds in their order. Judged 2x or better: 11, 7 won, none lost, 4 undecided (birds that flew off). 1x to 2x: 5, none won, 1 lost. All but a few against single beasts and birds: **no ordinary invader among them, so they teach the factor nothing.** What is proven is the arithmetic: thirty made-up armies of a race 0.5 to 3 times as strong as reckoned bring the factor there, it never leaves 0.5 to 3, and fights judged 2x or better are then won nine times in ten (tests/test_112_siege_odds.py). A race over three times as strong is still judged too weak. `judged` in the journal counts undecided fights apart.

## Not known

- What an army that seeks a parley does when nobody comes for longer than 14 days, or is refused.
- Whether DF sets `want_parley` in such a siege, when it drops, and whether `unit.status.parleys` names the artifact before a yes (from the structures; no game has shown it).
- Whether an army can cross ice or water DF counts as passable; whether DF by itself sends an army from more than 30 tiles (made to, it sent one from 36).
- Exports: seen first in `siege_odds.levels.exports.now`.

## Sources

- https://dwarffortresswiki.org/index.php/Siege (levels, 30 tiles, islands)
- https://dwarffortresswiki.org/index.php/Difficulty (each preset's numbers, raids first)
- https://dwarffortresswiki.org/index.php/Entity_token (any one trigger)
- https://www.dwarffortresswiki.org/index.php/Embark (the neighbours list)
- https://dwarffortresswiki.org/index.php/Release_information/53.01 and /53.04 (new worlds, random times)
- https://steamcommunity.com/app/975370/discussions/0/5828254465009977440 (players: big water stops them)
- Our own: `evid/dec5/*/states/*.json`; the handoff archive (14 Nov missions, 25 Nov siege test); the Gap Checklist's "What the probes showed"
