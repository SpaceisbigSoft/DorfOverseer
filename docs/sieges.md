# Why no siege comes, and where one would

Written 23 Dec 2026 for region4 "Hammerstirred" (world Usnuspbuzong, site 1430, world tile 47,60; DF 53.17). The answer in one line: **the goblins at war with the fort live on another landmass, 51 tiles off and more, and an army has to walk.** No setting and no size of fort changes that here.

Marks: [seen] in our own reports, journals or the live game; [wiki] from the pages at the end; [inferred] our reading.

## The conditions, and how each stands here

| Condition | Needed | Here | Verdict |
| --- | --- | --- | --- |
| A way by land | the enemy holds a site an army can walk from [wiki] | every one of the 56 sites of the two civs at war is on another landmass [seen] | **fails** |
| Distance | about 30 world tiles, 10 for a tower [wiki] | goblins 304 "The Witch of Hardiness" 51, 314 "The Devil of Scalding" 53 [seen, 25 Nov] | **fails** |
| An enemy in reach | a civ at war, or goblins, who need no war [wiki] | those in reach (humans 21, elves 22) are at Peace or never met [seen] | **fails** |
| Raids first | 2 smaller raids by that civ before its first siege, 3 between sieges; then 25% of attacks are sieges (Normal) [wiki] | not one attack by any civ on record [seen] | never begun |
| Size | the third level: 80 dwarves, 100,000 made, 10,000 exported [wiki] | 80 dwarves from 253 on in five of the six (F: 254), 91-100 at the end; 311,000-474,000 made; exports never recorded [seen] | met by two of three |
| Attacks allowed | the settings' "civilizations can attack" [wiki] | never read in a fort | unknown |

The wiki is not of one mind on size: its token page says any one of the three levels is enough, its siege page lists the three side by side. With two of three met, exports are the one thing left that could matter, and only once an enemy can walk here.

## The causes, by evidence

1. **No land way (strong).**
   - In all six forts, in each of the 124 season reports of the 5 Dec run, `missions.sites.n_hostile` is 56 and `missions.targets` is empty. The bridge names a raid and a pillage for each hostile site on our landmass and drops the others: `targets_inaccessible` is 115-119 in 119 of the reports (62-75 in the 5 whose walk was cut short), which is 56 x 2 and a few artifacts. So all 56 are over the water.
   - DF says the same: on 14 Nov its own New mission screen called the goblin sites Doomwalked (970) and Fearseduced (92) Inaccessible.
   - `missions.raid_sites`, which lists every owner's nearest sites on our landmass, never held a goblin civ's site; its last row is 36 tiles off, so there is none nearer (hidden and ruined sites are not in that list).
2. **Too far (strong, and enough by itself).** 51 and 53 tiles against about 30. The figure of 30 is the wiki's, not measured by us.
3. **What the siege test showed (fits 1 and 2).** The army event was queued on 25 Nov for 314: DF took it and sent nobody. Its 97 armies stood about 70 tiles away; of the world's 1,583 armies none was bound for site 1430. The later test's goblins were set down by the AI, not sent by DF.
4. **Neighbours at peace (strong).** Those who could walk here have no war with us. Wars don't start by themselves often; a raid of ours could start one.
5. **Size, dice and the raids first (weak).** They can delay a siege, not hold it off: fort A had stood 14 years by 26 Nov with 99 dwarves and DF's list of invasions was empty.
6. **The settings (not known).** B's ten invasion records of 5 Dec (and C's nine in November) name no civ and are not sieges: lone thieves and the like.

**Corrected:** the Gap Checklist gives a goblin camp at 24 tiles, a dark fortress at 36 and a fortress at 41 as the nearest goblins. They are not the two civs at war (51 and 53), and the camp is on no list of sites on our landmass: over the water, hidden or ruined. "Pillage the camp at 24" is therefore no way to a siege until `siege_odds` shows a goblin civ with a `nearest_land`.

## The probe: `siege_odds`

`lua/ai-siege-odds.lua`, a section of the full report, read once a game week. It only reads; no rule uses it, and it is never a reason to lower a guard. By hand, with a fort loaded: `dfhack-run ai-bridge state --tier pulse --sections siege_odds`.

- `verdict`: `possible`, `blocked` or `unknown` (something it hangs on could not be read; `unread` names it).
- `blocked`, `blockers`: `attacks_off`, `no_enemy`, `no_land_way`, `too_far`, `too_small`; `why` in words.
- `levels.pop | wealth | exports`: `now`, DF's own five levels `at`, the `level` reached, and `df`, the level DF itself keeps. `met`: `any`, `all` or `none` of the three at the siege level.
- `settings`: whether civs may attack, the share of attacks that are sieges, the raids wanted first.
- `civs`: each enemy, then each neighbour in reach: `nearest`, `nearest_land` (on our landmass), `reach` (`near`, `far`, `other_land`), and its `attacks` and `sieges` so far.

Expected here: `blocked: no_land_way`, civs 304 and 314 with `reach: other_land`. If either shows a `nearest_land`, this page is wrong.

It can't see a ring of mountains round a site, a necromancer's tower (no civilisation) or bandits.

## A fort where sieges come

Another site, not another setting. A new world is the surer way: 53.01's digging trolls and new goblin beasts are promised for worlds made since then only [wiki], and region4, made on 53.16, has them already, but its goblins are over the water from here.

1. **The world.** One big landmass rather than islands, small rather than large, so that civs lie close [inferred].
2. **The site.** On the embark screen open the neighbours. Goblins must be on the list: a race that isn't can't come [wiki]. "War" beside them is best. Take a site within about 20 tiles of a dark fortress, on the same land, not on an island nor in a valley shut in by mountains. The list decides, not the count of tiles.
3. **The difficulty,** in the settings with the fort loaded. *Hard* halves the levels (siege level: 40 dwarves, 50,000 made, 5,000 exported), makes half of all attacks sieges and wants one raid between sieges [wiki]. For a test bed, *Custom*: civilizations can attack on, siege frequency 100, raids before the first siege 0, raids between 0, siege levels low (20 dwarves, 5,000, 500), the invaders' digging, building and breaking left on.
4. **Check before playing on.** Run the probe on the first day. `blocked: too_small` as the only blocker is a good site. `no_land_way`, `too_far` or `no_enemy`: embark elsewhere at once.
5. **Then** 80 dwarves (40 on Hard) and some exports: sell to each caravan until `levels.exports.level` is 3. Attacks fall at a random time in a season since 53.04 [wiki].

**In this world,** only two things could bring a siege to 1430: a war with the humans or elves in reach (a raid on them; most missions of 5 Dec never left), or a new embark on the goblins' own landmass. Humans may bring no diggers (not known). Harder settings alone would do nothing.

## Not known

- Whether an army can cross ice or water DF counts as passable; whether 30 tiles is a hard limit.
- Exports: seen first in `siege_odds.levels.exports.now`.
- What `civilizations can attack` reads in the six forts: `siege_odds.settings.attacks`.

## Sources

- https://dwarffortresswiki.org/index.php/Siege (levels, 30 tiles, islands)
- https://dwarffortresswiki.org/index.php/Difficulty (each preset's numbers, raids first)
- https://dwarffortresswiki.org/index.php/Entity_token (any one trigger)
- https://www.dwarffortresswiki.org/index.php/Embark (the neighbours list)
- https://dwarffortresswiki.org/index.php/Release_information/53.01 and /53.04 (new worlds, random times)
- https://steamcommunity.com/app/975370/discussions/0/5828254465009977440 (players: big water stops them)
- Our own: `evid/dec5/*/states/*.json`; the handoff archive (14 Nov missions, 25 Nov siege test); the Gap Checklist's "What the probes showed"
