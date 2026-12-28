# Great beasts: which trap answers which

Two forms are built outside the gates, the **bait room** (`bait_on`, on since 28 Dec 2026, when `beast_bait` passed; 0.109; since 0.118 a chained animal behind cage traps) and the **ambush** (`ambush_on`, off; 0.109). A third, the **Drop** (`drop_on`, 0.106), stands in the cavern way. Played on 26 Dec 2026 (0.117): no beast went into the bait room or the Drop, twice each. See the next section.

Marks: [wiki] the Dwarf Fortress wiki, read on 23 Dec 2026; several of its pages were carried over from older versions. [raws] read from the creature by the script. [untested] never seen by us in 53.17.

## What the beasts did (ninth game, 26 Dec)

Marks: [seen] in the logs; [thought] our reading of it.

- **With nothing in sight they wander** [seen]. DF's goals `SeekStation` and `MarauderMill` by turns, each time to a new spot, mostly 7 to 10 tiles off (17 at most). The Drop's Forgotten Beast crossed the cavern for 14 days so, the Cyclops the hills. `AttackBuilding` stands in no row of the 11 staged beasts whose goals were kept.
- **They go for what lives** [seen]. The Cyclops killed five tame animals in six days (two guineahens, a bull, a horse, an alpaca) and hunted the alpaca past the bait room's stair, 4 tiles off. Its table drew it at no time.
- **The Drop's bait animal drew nothing** [seen]: the beast stood 4 tiles from the way's door on day 0.4 and walked on. The animal sits six tiles behind that shut door, out of sight [thought: this is why].
- **Whether the way in could be walked was not logged.** Since 0.118 the bench reads it (`near`: distance, `way`), and DF's station of the beast. A trap never open to the beast makes the run void.
- **Staged beasts are not DF's own** [seen]: they bear `active_invader`, not `hidden_ambusher` and `invades`, which DF names MARAUDER_ACTIVE and MARAUDER_RESIDENT ("moving in all the way", df-structures). One that comes by itself may press inward more [thought].

**So the baits were wrong, the killing parts are untried.** A dead end with a table, or with an animal nobody can see, is entered by chance only.

## The living bait (0.118, built, not played)

- **Bait room** (`lua/ai-bait.lua`): an open passage on flat ground, four tiles long, walled with eleven fortifications (seen through, not walked through); cage traps on its first three tiles, a tame animal on a chain at its end. Nothing is dug. No way to the animal misses the first trap. For beasts that spring traps only. It takes three mechanisms, three cages, a rope or chain, eleven stones and an animal to spare.
- **Drop** (`lua/ai-drop.lua`): the way's door is kept open while the Drop is armed (its flag and timer held by the watcher), so that the animal two tiles from the stair can be seen from the cavern through the tunnel; the raised drawbridge stays the barrier. Let go, the door is shut and locked again. Only a beast in line with the tunnel can see in: a one-wide tunnel shows little to a cavern [thought].
- **Ambush: not changed, and not to be played.** Its pit lies four levels under the ground, so no animal in it can be seen from above. An open form needs a slab over ground a beast walks in the open: a cliff four levels high beside the mouth, or a fall of one level, and neither is proven. `beast_prey` comes first.
- **The bench** sets the beast down where the map shows it a free line to the animal, and tells at each look whether it still has one (`sees`, our own reading; DF's own rule of sight is in no source). Never in sight: void. `beast_bait`: a Cyclops or the like, caught in ten days? `beast_prey`: a titan or forgotten beast at the same passage, does it come for the animal in eight days? If it doesn't, neither the Drop nor any slab with living bait is worth more work.

### What the game of 27 Dec showed (0.118 at b484f1a2)

- **Living prey draws** [seen]: a savanna titan, 14 tiles off with the animal in sight, stood on the room's second trap tile some 880 ticks later and killed the chained cat. The cat was its last, not its first: before it came two dwarves outside, a gosling, a bull, a goose, an alpaca and a guineahen, up to 27 tiles off. It hunts what lives, one after the other; the bait's turn comes once the rest is dead or shut in [thought].
- **Is a Cyclops caught? Not tested, twice** [seen]: both were set down 4 tiles from an open gate with dwarves 4 and 1 tiles off, and were dead after some 140 ticks, 14 and 16 tiles from the animal, never on a trap. Three traps stood loaded and a Cyclops can be caged. No squad was sent: axe lords off duty outside killed them where they met.
- So (0.118d) the scenes `beast_bait` and `beast_prey` fetch everybody of ours in and shut every surface gate, and only then set the beast down, where the animal is the nearest living thing to it if there is such a place.
- **The fort's rule** (`brain/planner_bait_leave.py`, `bait_leave_on`; idle while `bait_on` and `drop_on` are off): no squad goes at a beast that is on its way to the ready room, or is the armed Drop's. It ends when one of ours it can walk to is within 14 tiles, when it has killed a citizen, or after three days. A soldier who meets it outside still fights: that is DF's.

### What the games of 28 Dec showed (0.118 at 6de5493b), and the scenes since (0.119)

- **The bait room caught a Cyclops** [seen, not judged]: set down 9 tiles from the animal, in a cage by day 1.2, on the room's own ground. At that look 2 of the room's 3 traps were loaded and none read as full (25 Galena). The bench said "caged, but not in the bait room": void. The full cage is not among the trap's own items any more; a catch is now read by where the caged one is.
- **The second try was never staged**: gate 3 stood booked as being opened, its bridge up, from 11 Limestone on, and the bench refused for six days. A scene that judges no gate now takes such a gate as shut.
- **The Drop: not tested, twice** [seen]: the beast was set down at 120,149, seven tiles beside the line of the one-wide tunnel. No look of 10 and 13 had the animal in sight. Now the bench looks for a tile in the line nearer than 8 tiles too, and the beast stands there until the Drop is armed. In play the narrow sight stays: a beast that comes by itself is seldom in that line [thought].

All three stay off.

### The crossbows' gallery (`caverns_choke_on`), 27 Dec

- **A beast does come to it, and is hit** [seen]. A forgotten beast of 1,018,757 (scales, no pain, no breath) was set down 9 tiles from the way's door. Some 1,300 ticks later, two shooters in the gallery, it had the door open and stood in the tunnel, 2 tiles inside (x110). 300 ticks on it was out again, with three wounds where it had none. Nobody else could reach it: the drawbridge was up [thought: so they were bolts].
- **Then the post was given up** [seen]: the first cycle it was more than 25 tiles from the door (day 2; in the second run day 1.2) the squad was called up, or sent after it with no way to it. It came within 22 tiles again on day 9; the hatch opened, and it was gone before the squad was asked.
- So (0.118d) the squad stays while the beast lives in that cavern, up to seven days after it was last within 25 tiles, but for its drink. (That the shooters are bait enough was thought here; 28 Dec says no.)
- **28 Dec, two runs: it never came** [seen]. 7 and 8 shooters at most, at 150 of 169 and 91 of 135 looks; the beast, set down 9 tiles from the door, wandered off. No cavern tile sees into the gallery, the way's door open or not (reckoned on the drawing): the shooters are no bait. So (0.119) the scene sets the beast before the openings itself; what would draw one there is open.
- **Open: can bolts kill it?** Three wounds in one visit are few. If the next game has the squad there throughout and the beast before the openings, and it lives, the gallery is worth no more work: then the squads' sally at good odds (`hunt`) is the answer to such a beast.

## What works on a beast that avoids traps

| Way | Verdict | Why |
|---|---|---|
| Cage traps | no | Forgotten beasts, titans, demons, night trolls and changed werebeasts carry TRAPAVOID [wiki] |
| Webbed cage traps | not built | A web lifts the immunity, but not for a beast that spins webs itself [wiki]. It needs a caught giant cave spider, or webs laid afresh: no script here can keep that up |
| Drawbridge as a crusher | no | A creature of size 1,200,000 or more stops a bridge; lowered on one, the bridge falls apart [wiki]. Forgotten beasts are far larger |
| Crossbows behind fortifications | help, no answer | Dwarves must stand in its sight. Webs and fire pass through fortifications, and only skilled shots fire through from a distance [wiki]. Stone and metal bodies hardly mind bolts |
| Flooding, magma | no | Forgotten beasts don't breathe and swim [wiki]; it also takes a pump or a river, and can drown the fort |
| A pit to fall in | no | Doubtful at that size, and a retracting bridge has the size limit too |
| **A falling slab** | **built: the ambush** | Whatever stands under it dies, whatever its size or stuff [wiki, untested] |

## The ambush

A stair in open ground 12-24 tiles from a way in, four levels down to a dead end six tiles long, a table on its last tile. Over the three tiles before the table hangs a slab held by one support, on a lever inside the fort. The drawing is at the head of `lua/ai-ambush.lua`.

- **Before:** all of it is dug and built in quiet times. A danger within 40 tiles stops the work. The table is set before the slab is cut free.
- **During:** no dwarf is needed. The bridge's watcher looks every 5 ticks while a great beast is within 40 tiles. The beast on one of the three tiles and nobody of the fort's in the pit: the lever is sprung by script (`lever pull --instant`, as the gates' levers are). A purist may call that a cheat: no dwarf walks to the lever.
- **After:** three days nobody goes in, then a new slab of built floors, a new support and link. Three falls that kill nothing, or pulls that drop nothing, and no more are built.
- **Caverns:** a place is refused when any tile of it, beside it, over its rooms or two levels under it is a cavern's, open, wet or warm. That ground is read again before each step, arming and pull, and the AI's own digs are kept off it. If it has opened, the work stops for good and the report says `spoilt`. The pit is not filled in.
- **Switched off, or no brain:** it stands down by itself after three days.

### What it should answer

- Forgotten beasts and titans that walk the surface, of any body (flesh, stone, steel): the fall does not ask. This is the case the bait room can't hold.
- Beasts with deadly dust, webs, fire or poisonous blood, better than a fight: nobody is near when it dies. Its remains and the dust stay in the pit, but the pit is open to the sky and a cloud can come up the stair.
- Dragons, hydras, colossi, cyclopes, giants, ettins, minotaurs too. Where cage traps take them (the `killzones` section reads the flag from the raws) the bait room keeps them alive and costs less.

### What it can't

- **A beast in the caverns.** The ambush opens nothing toward them. There the seal, the lure pocket and the Drop are the means.
- **A beast that sees a dwarf or an animal.** It leaves furniture for creatures [wiki]: with people outside or a gate open it goes for them. The gates and the alarm come first.
- **A beast that breaks no buildings**, for it has no use for the table. Forgotten beasts and titans do break them [wiki].
- **Fliers:** unproven. They can come down a stair, but may have no wish to.
- **Demons in numbers, a siege, more than one beast:** one slab, one fall.
- **A fort on an aquifer, or with a cavern or water right under the ground:** no place is found, and the report says why.

## What a game has to show

`python brain/scenario_bench.py list` has `beast_ambush`: the AI builds and arms the pit on a marked copy, then one of the world's own walking titans or forgotten beasts is set down 15-25 tiles off. If the world has none, a cyclops or the like stands in: `avoids_traps` in the staging's reply is then false, and the run is void (0.117). The scene has the pit dug and built at once, and no squad goes out at the beast.

- The journal's `ambush` lines: `state` going `building`, `ready`, `armed`, `fired`, `resting`.
- `fired.result` = `killed`, with `cause` (`CAVEIN` expected; without it the bench calls the run void), `fell_ticks` (pull to fall) and `killed_ticks`. `missed`: it fell and the beast lived. `no fall`: the lever did nothing.
- The run's reason "never went into the pit": the table does not draw it in 53.17. (The bait room's table did not on 26 Dec: this scene waits for another form, see "The living bait".)

## One comes up into the fort (0.113)

A forgotten beast whose breath, dust or webs bar melee, on the fort's own ground. `brain/planner_beast_strike.py`; the sum is `tools/beast_inside_sim.py`.

Marks: [B] seen in fort B, 28 Slate 258 (33 of 99 dead). [Nov] the 38 bursts of 28-29 November (`Work/fb-round/forensics.md`). [raws], [wiki] as above. [unproven] nobody has seen it.

| Means | Does it help? | Mark |
|---|---|---|
| The civilians on a far level | Yes: it goes for the nearest dwarf, from one to the next | [Nov]; that a burrow holds them in time: [unproven] |
| Doors, hatches | Hardly: every forgotten beast breaks them. A locked one shuts our own in, so none is locked for this | [raws], [Nov] |
| A drawbridge raised, a wall | Holds it, walker or flier, if every other way is shut too. It must be up before the beast is on it; a bridge under a beast of 1,200,000 or more doesn't move (Smoxspu: 1,150,000) | [wiki] |
| A flier | No pit and no gap stops it; stairs and wells serve it as well as a corridor | [raws], [Nov] |
| Cage, weapon and stone traps | Nothing: all some 214 of a world avoid traps. Good for giants, ettins, cyclopes, hydras, dragons | [raws] |
| A cage trap under a web | Takes one that spins no webs; the fort has no webs to lay | [wiki, unproven] |
| Crossbows from behind fortifications or over a drop | The wiki advises them. Dust may pass the slits; B's ten had 52 against 346. From the open: never | [wiki]; the slits [unproven] |
| Water | Nothing: they breathe it | [raws] |
| A falling slab | Kills by the wiki, but has to be there before (`ambush_on`, `drop_on`) | [wiki, unproven] |
| Cleaning the dust off | Too late for who was touched: five were cleaned, and 28 bled to death some 300-500 ticks after the touch. It spares the next: nobody fell sick after the last clean | [B] |
| A doctor | None in time | [B] |
| Melee | Kills it: one good blow ends nearly every burst, by whoever stands there. The cost is what differs | [B], [Nov] |

**How to fight it.** The sum draws at random what is not known and keeps only the draws that give B's stair back (some 450 of 2,500). B's 99 dwarves, 51 of them soldiers, ten days, all squads taken as equally good:

| Answer | Dead, mean | Median | One time in ten | Civilians among them | Beast dead |
|---|---|---|---|---|---|
| 0.112: squads far off, no word to the civilians | 19.8 | 12 | 53 | 6.9 | 94% |
| the civilians away, nobody sent | 16.9 | 10 | 46 | 2.5 | 94% |
| all in the stair (0.111) | 28.7 | 28 | 51 | 0.0 | 71% |
| everybody at once, in a hall | 27.6 | 27 | 54 | 2.6 | 79% |
| five at a time | 15.6 | 10 | 44 | 1.6 | 94% |
| ten at a time | 15.2 | 10 | 43 | 0.8 | 94% |
| twenty at a time | 20.9 | 17 | 51 | 0.5 | 88% |

- Everybody at once is no better than the stair was: eight can strike at a time, and the cloud touches all who crowd round.
- One full squad at a time, the next when half of it is down, loses about half of that. With 15 soldiers the gain is smaller, and one time in three the beast outlives them.
- It rests on ONE fight. In every set tried one squad at a time lost less than all at once; the numbers themselves are no forecast.
- Left alone for three days (0.112) it costs about as much as the squads do, for it is mostly met by soldiers then too. Left alone for longer, more. So: a day's wait when nobody is hurt and the civilians are away, else the squads.

**What is built**
- `beast_short_shelter_on`, ON: no level holds the civilians for a siege, so the farthest one they reach before the beast, two days at most, by a burrow. Nobody is sent past it. A barracks' level is taken last.
- `beast_waves_on`, OFF: the squads one at a time, the best armed first; not on a stair while it can wait; never the crossbows. OFF for it spends soldiers and no game has shown it. The bench's `beast_inside` is its test.
- One whose breath is fire goes by `planner_firebreath`, titans by the squads' own rules: neither is changed.

## Behind the seal (0.119)

A great beast in the caverns, held for a season or longer: `brain/planner_beast_below.py`.

- **Judged unseen** [seen, 28 Dec]: the hunt report has the body and attacks of one nobody has seen. The kill plan read the thin list and took every one of nine for 18 to beat; by their facts it was 66 to 446. Now it reads the facts.
- **Fort B's Alu**: a flier, 162 to beat, the one crossbow squad worth 0.16 to 0.35 of that (1.25 needed), once nothing. It lives in Cavern2, the fort's way leads to Cavern1. So it is left, archers are asked for, and the reason is told once a season.
- **Gened, a walker in Cavern1, is the other case**: held 525 days, the squads at 3.4 to 4.7 times its strength, and the way not dug through because a great beast lives there.
- **The sally is not built.** Neither the seal's opening (it unlocks every door, wells' too) nor the way's gate as it is will do: its watcher raises the drawbridge once a danger is within 12 tiles of the door, with the squads outside. It needs: the last tile dug (or the way ready) with the beast 25 tiles off; every other way shut; only the way's own door unlocked; the drawbridge down for the squads alone and up behind them; down again only for them, with no beast near; a squad always left at home. For walkers without webs, dust or fire.
- **The scene that would prove it** (`beast_sally`, to be written with it): B's copy with the way ready, a walking forgotten beast of 60 to 130 set down 30 tiles from the way's door. Pass: dead below, nothing of it inside the drawbridge, the bridge up at the end, the squads in. Fail: it is inside, or a squad stays shut out for a day.
