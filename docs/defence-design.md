# How the forts should defend themselves, inside, at the gate and above ground

29 Dec 2026, second version: a proposal, nothing of it built as a whole. The first was attacked by Codex and Gemini and held against a second round of reading. The owner's words it answers to: the dwarves "can potentially bait the invaders into go into a certain area where they can be ambushed"; they "should start some types of building above the surface at some poitn as well which can be incorporated into defenses"; "not every fort should have the exact same layout or defensive plan"; forts "can have similiar features but they should be unique and formed organically alongside the forts growing history and the slider positions".

Marks: **[game]** the wiki's or the release notes' word on DF 53; **[ours]** counted in our games; **[guess]** to be tried first.

## 1. The rule above all: a fort's defence is grown, not stamped

There is no one plan. There is a **box of parts** (sections 4 to 6), a few **laws** every fort keeps (section 3), and a chooser with four voices:

| Voice | Decides | It exists already as |
| --- | --- | --- |
| The sliders | the way of war, how much is built, how open the fort is | sliders, presets, customs |
| The ground | the shape: hillside, plain, river, crag, soil | the site survey, the gates' own maps |
| **What has happened** | where the next work goes, and why | the atlas counts threats, deaths and kills at every entrance; quirks, ages, the saga |
| The fort's own seed | which of two good answers, the form, the stone, the names | leanings, the design language |

**What happens to a fort leaves something standing.** One work an event, the most pressing first, at most one new work a season; each with its reason in the fort's saga:

| It happened | The fort's answer |
| --- | --- |
| The first thief or snatcher | a dog chained at the way he came |
| Somebody dies outside at work | that work gets a wall round it: wood yard, pasture, field |
| An ambush within 20 tiles of a gate | a watch tower that looks at the place |
| Archers killed ours in the open | windows and a roofed walk at that gate |
| A flyer came in | every yard near the stairs gets a roof |
| A caravan was attacked | the wagon road walled, the depot taken inside |
| They cut or broke in somewhere | the hole closed in another stone, that level's outer rooms given up as stores, a guard room behind it |
| A gate was lost, or 10 of ours fell at it | walled up for good with a memorial, a new gate on another side |
| A long siege, thirst or hunger | a second well, deeper stores: not a tower |
| A great victory | a gate hall with the enemy's arms, a name for the gate |
| Five quiet years | nothing: the guard shrinks, a tavern moves into the empty tower |

An old fort can be read like a face. Works are built in the style of their age, as halls are now; nothing old is rebuilt to match.

### Same settings, still not the same fort

The owner, 29 Dec 16:24: "even the same settings" should give "slightly different results as well based on the progressing history of the forts save and overseer \"randomness\"", while forts "retain the same basic concepts but still grow slightly differently".

| | From the same settings |
| --- | --- |
| **Stays the same** | the laws (section 3), the first way of war, the type's character, how much is spent on defence, the safety numbers |
| **Differs a little from the first day** | the form of the gate among those that fit, which side is built first, the order of works close in worth, sizes by a tile or two, stone, names, the second way of war when two are close |
| **Differs more each year** | whatever its history asked for |

How the overseer draws its lots:

- **Only between good answers.** Works are scored first; the draw is among those within about 15 % of the best. A clearly better answer always wins, and nothing that keeps dwarves alive is ever drawn.
- **From the fort's own number and its history so far.** The number exists (`brain/fort_seed.py`, one for each fort begun, kept in its save). New: each draw also takes in what has happened up to that day, so two copies of one save part as soon as their stories do.
- **Drawn once and written down** in the save with its reason. A reload or a restart changes nothing, and the fort never wavers.
- **Tests can switch it off:** paired games are given the same number (`fort_seed` in the config), or luck would be read as the effect of a change.

This holds for all of a fort, not its defence alone: halls, levels, crafts, customs, names.

![Four forts from the same parts](img/defence-four-forts.png)

*Four examples; their histories are invented, the shapes are sketches.*

## 2. Six ways of war

A fort has one, by its sliders, and leans to a second. It changes only as eras do, after a year at least and something that calls for it.

| Way | What the fort does | Leans to it |
| --- | --- | --- |
| **Meet them** | squads out at good odds, never over a moving bridge; the gate as their way home | Militarism high (War-hold) |
| **Let them in, strike** | the ambush lane (section 4) | Militarism and Engineering or Fortification high; only once its test has passed |
| **Shoot them** | walls, towers, archers, bolt throwers; squads stay in | Fortification, Trade (paid guard: Merchant city) |
| **Shut and outlast** | few openings, doubled walls, great stores, no lane | Caution high, Outsiders low (Hermit hold) |
| **See them first** | dogs, watch posts, a short run to a keep, small guard | Husbandry, Agriculture, Welfare (Garden fort, Monastery) |
| **Go under** | almost nothing above; every level closes off, the ways to the caverns guarded as well as the gate | Mining, Verticality (Deep mine) |

## 3. The laws every fort keeps

1. **Two closings, one behind the other, on every way to the living fort.** Stairs of archers' walks and towers too. The dearest lesson of the redrawing: with one bridge on it the archers' own stair was the cheapest way in.
2. **No wall one tile thick between them and us.** Breaking a built wall costs an army 20, cutting rock 50 a tile, a floor over a trench 5. [game] Three built or three of rock.
3. **An archer stands right beside his window, nobody can stand beside it from outside, and there is a roof over him.** [game]
4. **The wagon road is 3 wide from the map's edge to the depot, no trap on it.**
5. **Shut first, count after.** On alarm the gates close as soon as nobody is on them; whoever is still out is brought in by a side way when it is safe. (Today the gates wait for everybody.)
6. **One hand on the bridges:** the watcher in the game, no other rule, and none moves with one of ours on it or on the way to it.
7. **From the alarm on nobody fetches anything outside:** bolts, bodies and gear lie forbidden till the enemy is gone.
8. **A refuge below:** water, a month's food and drink, beds, its own bridge.
9. **No bedrooms, main stores, wells, forges or infirmary above ground, and no open shaft to the core.**

## 4. The gate: forms to choose from

| Form | Where | Whose |
| --- | --- | --- |
| Straight gate with a guard room beside it | anywhere, the first gate of all | all, at 20 dwarves |
| Bent passage: they turn twice, no ram has a run at the inner gate | crag, hillside | Hermit, Monastery |
| Yard gate: an outer wall, a yard, an inner gate | plain | Merchant, Garden |
| Bridge gate over a brook or trench | water within 20 tiles | Garden, Merchant |
| Twin gates that cover each other | a long hillside | War-hold |
| The ambush lane | level ground 40 by 30, or a shelf cut in the slope | War-hold; others at Engineering 60+ |

### The ambush lane, mended

![The lane from above](img/defence-gate-plan.png)

One square, one tile; walked by `tools/defence_gate_plan.py`. With the outer bridge down and all others up an army reaches the lane and nothing else; by DF's prices the way down into the fort costs it 85 by the depot and 88 to 106 by the stairs.

**What was wrong in the first version, and is mended:** the wall to the ambush hall was drawn 1 thick, not 3; the hall stood open to the cup, so the inner bridge's fall gave them the hall; the stairs of the archers and throwers had nothing across them; two side ways became one, with two bridges; the squads have their own stair, so they can drink; the gates shut before anybody is counted, not after.

**What the sums say** (60 and 150 invaders, by Codex and Gemini apart; the rates are guesses):

| | 60 | 150 |
| --- | --- | --- |
| Inside when the bridge is up | 16 to 40 a time | the same |
| Goes | 2 or 3 | 4 or 5, and more |
| Days | 3 to 6 | 6 to 14 |
| Bolts | 160 to 390 | 400 to 650, up to 1,400 to do it well |
| Does it hold? | perhaps | **no**: we have 500 bolts and too few fresh squads |

So the lane is a weapon for armies up to about 60 and for the first go at a larger one. **It stops itself:** after 10 dead in it (until we know what DF counts as one place), under 150 bolts, with a squad's worth of wounded, or when a flyer, a great beast, a caravan or an army that wants to talk is there. Then the fort shuts and shoots. A go: outer bridge up at the first invader 3 tiles in; shoot 300 to 500 ticks; squads out only if those present, armed and fit beat those left 1.5 to 1, else they wait and shoot again.

**Bolts first.** Bolt throwers eat them (the game's maker ran out of iron; players saw their forts stop work to load them). 1,000 at least, 100 kept for each thrower, before a second thrower is built.

## 5. Above the ground

What goes up has a daily use; the defence is in its walls. A roofed house on the surface also keeps its people used to the light: a guard that lives there does not fight sick. [game]

| Building | Daily use | In a siege |
| --- | --- | --- |
| Gatehouse | guard room, the gate's levers | the first closing; windows over the road |
| Shooting range | the archers practise, 20 tiles from their windows | its outer wall is the gate's flank |
| Barracks by the gate | drill, drink, gear | squads there in 100 ticks, not 600 |
| Market hall, warehouse, depot | trade | thick back walls; between two gates |
| Tavern, guest house | visitors stay out of the deep fort | emptied and shut |
| Chapel or field hall | prayer, meals in the light | a wall of the yard |
| Sun court, garden | dwarves lose their fear of the sun | shut; its own closing |
| Walled fields, pasture, wood yard | food, herds, logs | nobody is 100 tiles away when the alarm goes |
| Watch tower, 3 levels | a post in turns | sees ambushers and the far slope; windows on the 2nd and 3rd level |

**How it grows** (guide figures; each fort takes what its way of war and history ask):

| Dwarves | Stands | Blocks, all together |
| --- | --- | --- |
| 20 | a stone gatehouse, the depot between two closings, a dog | 100 to 220 |
| 50 | the first yard wall, one building of the fort's own kind, the first walled work place | 600 to 700 |
| 80 | a second and third building closing the yard, the first tower | 1,300 to 1,700 |
| 100+ | walls 3 thick on the side they come from, a roofed walk, a second gate or tower | 1,900 to 2,200 (some 550 boulders) |

Built from the safe side outward, the core's closing first, one piece at a time, in years without war. The yard's outline comes from the ground and the buildings, not from a square: round, long, or a string of courts, as the fort's halls are.

**Walls and climbers.** Two levels high, blocks not rough stone, a floor sticking out one tile at the top. Most players say that stops climbers; one bug report says it does not. No tree within 3 tiles. **Against their builders height is nothing:** a stair costs them 5 a level. So the yard is ground we may lose, never the last line, and what stands in it is roofed and shuts by itself.

**By type:** War-hold: range, barracks, kennels, towers at both gates, no tavern. Merchant city: market town, wide road, guest house, paid guard on the wall. Garden fort: fields, pasture, court and field hall inside low walls, a keep over the stair. Monastery: chapel, cloister, sun court, pilgrims' house, a bent gate. Hermit hold: a spy hole and a doubled wall, no more. Deep mine: a small stout shaft house and a wood yard; its walls go to the caverns.

## 6. Inside

- **Behind each gate a room where we stand round their way out**, 7 by 7 or in the fort's own hall form.
- **One main stair, two bridges across it.** Forts of the second gate have a second stair that joins below the second bridge.
- **Each level can be shut off.** On the upper levels no living room within 3 tiles of any open slope, slantwise too.
- **The refuge**, with one squad that never goes to the front.
- **A hole in the side:** that level's people go down, it is shut off, two squads wait 3 tiles behind, a plain wall after.

Laid out by the fort's own way: the Monastery's levels ring its cloister, the Deep mine's hang on the shaft, the Hermit's ways wind.

## 7. In which order, and what is to be found out

| | Build | It stays if |
| --- | --- | --- |
| 1 | Bolt throwers fire (enemies out there, gates shut, none of ours outside); 1,000 bolts | enemies die by it, none of ours |
| 2 | Shut first, one hand on the bridges, nobody fetches | no more of ours dead on or before a gate; fewer shut out than now |
| 3 | **Test A:** does an army walk into an open lane that ends at a raised bridge, and when does it leave? | it does; else no fort gets the lane |
| 4 | The chooser: way of war, event and answer, one work a season | three forts with the SAME sliders on one site, three years: all of one way of war and all laws kept, yet each pair differs in at least three works, each with its reason |
| 5 | Built windows and roofed walks at every gate that wants them | archers' share of kills from 0.5 % to 10 % |
| 6 | Above ground: gatehouse, first yard, the fort's own first building | wagons come, work goes on, no more dead outside than before |
| 7 | Towers, second buildings, levels that shut off, the refuge | a staged hole costs no civilian |
| 8 | The ambush lane, where test A allows | three pairs of army games, fewer of ours dead in each |

**Tests that change most:** A, above, with every death's tile written down. **B:** how many get over the bridge between the order and its rising, and what becomes of one who stands under it. **C:** one loaded gallery and thrower against 30: how many fall in 300 ticks, how many bolts, who is hit. All three are bench scenes, a few hours beside other games.

**Not known:** whether DF's army takes the bait; what counts as "a place" for the dead; whether a bolt thrower shoots down from a level above; whether built windows hold back fire and dust; how rams choose.

## 8. Left out, and why

Long trap corridors (they learn them; ten dead turn them to the rock). A dwarf as bait. A water moat alone (they bridge it, it freezes). The bridge as a hammer (2 kills in 4,747, and it killed 25 of ours). Catapults and ballistae for now. Flooding or burning the lane. A second lane: the same ten archers and bolts for twice the wall, until test A says that a fresh lane draws them again.

## What it stands on

Of 4,747 enemies killed in the army games of 28 and 29 Dec 73 % fell in the field, 21 % at a gate, 4 % inside, 1 % in cages, 0.5 % to archers at posts, 7 by traps, 2 by bridges. [ours]

Wiki: [Difficulty](https://dwarffortresswiki.org/index.php/Difficulty) (prices), [Siege](https://dwarffortresswiki.org/index.php/Siege), [Siege engine](https://dwarffortresswiki.org/index.php/Siege_engine), [Fortification](https://dwarffortresswiki.org/Fortification), [Climber](https://dwarffortresswiki.org/Climb), [Cave adaptation](https://dwarffortresswiki.org/Cave_adaptation), [Light](https://dwarffortresswiki.org/index.php/Light). The maker on bolts: [interview](https://www.blindirl.com/developing-battle-magic-in-dwarf-fortress-tarn-adams-interview/). Players: [too few bolts](https://steamcommunity.com/app/975370/discussions/0/680733951028038422/), [overhangs](https://steamcommunity.com/app/975370/discussions/0/5828254465012166522), [climbed all the same](https://bay12games.com/dwarves/mantisbt/view.php?id=11516), [how invaders dig](https://steamcommunity.com/app/975370/discussions/0/686367559407178863/). Castles: [bent entrance](https://en.wikipedia.org/wiki/Bent_entrance). Ours: `docs/sieges.md`, `docs/beasts.md`, `docs/culture.md`. The outside designs and reviews in full: `Work\plan-0.118\defdesign`.

DF 53.18 came out on 17 Dec 2026; ours is 53.17. Nothing in its notes touches sieges; no update before the tests are over.
