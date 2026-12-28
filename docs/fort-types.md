# The six fort types: how they differ (0.115)

You allowed the rule "at least 45% of adults work" to change, as long as the types stay different. Now each fort has its own
**floor**: the share of adults who must be at work. Soldiers and those off work do not count as workers.

## What you would see (0.115)

**The later years are modelled, not played.** The first year of five types has been played: see below. We gave the same saved reports each type's sliders and rules and let the planner run on, in a rough copy of the game where
every order works. It can't show fights, moods, refusals or walking. (`python tools/type_years.py`)

| Type | Builds | Arms | Lives | Soldiers, year 3 (50 adults) | Year 6 (104 adults) |
|---|---|---|---|---|---|
| War-hold | cross-shaped halls; several barracks, a shooting range, a jail | axes and maces, war and hunting dogs, squads sent out | little leisure | 26 | 56 |
| Monastery | church-like halls; a temple in the first year, more later, statue gardens, no jail | a small guard; volunteers who only train | most leisure, lavish meals, doors open to all | 4 | 8, and 10 volunteers |
| Merchant city | pillared halls, large bedrooms; a market hall above ground, more storage | a paid guard | visitors welcome | 9 | 24 |
| Hermit hold | round, bare halls; most storage of all | a small guard, weapon traps | no visitors | 5 | 13 |
| Deep mine | eight-sided halls; a depot under the ground, ore dug all year | axes; the second largest army | little leisure | 10 | 33 |
| Garden fort | round halls; a garden court and a keep above ground | a small guard that stays in | herds, pastures, most field tiles; brews for half as much drink again once it is grown and well fed (0.119) | 6 | 10 |

- **Year 6** began as an old War-hold whose type was changed: its soldiers went home by six a week, and its old halls stay.
- **Which look alike:** in the first **spring** all of them, and they should: seven dwarves need the same benches and beds. From the
  first summer on they part, a little (below).
- **Later** no two are alike in more than one of the three columns. Nearest: Merchant city and Deep mine (guard and daily life),
  Hermit hold and Garden fort (guard).
- **Nothing starved:** after the first two months the least was 4.9 meals and 10.8 drinks a head. (The real first year came down to
  2.2 drinks a head in summer, so the model is kinder than the game.)

What broke, and is mended:

- A Monastery had **no guard** until 15 adults. Now two soldiers from ten adults on, as the others, and three from 15.
- A Monastery's **first temple** came 72 days after a Garden fort's, behind spare tombs. Now it comes first, once beds, hall, food
  and drink are there. The dead still go before it.
- A small guard left over from a larger army stood in **squads of one and two**, with nobody to spar with. They now join.

A test (`tests/test_115_types_apart.py`) fails when two types come out nearly alike.

## The first year, really played (0.115, 26 Dec 2026)

Five types were played for a year from the same embark. The Hermit hold was still running, so it is not in here.
(`python tools/type_played.py <run folders>`) No dwarf died in any of the five.

**In short:** they looked different and lived a little differently. What each is *for* had hardly begun after a year. The War-hold came
furthest: 8 of its 20 dwarves were soldiers, the others had 3 or 4 of about 16.

| At the end of the year | Monastery | War-hold | Garden fort | Merchant city | Deep mine |
|---|---|---|---|---|---|
| Dwarves, unhappy ones | 17, 1 | 20, 0 | 16, 1 | 15, 0 | 16, 0 |
| Soldiers | 4, not seen drilling | 8, drilling since autumn | 3, drilling since autumn | 3, drilling since autumn | 4, drilling since autumn |
| Hall | church-like | cross-shaped | round | pillared | eight-sided |
| Bedrooms, tiles across | 2 | 3 | 3 | 4 | 3, later 2 |
| Beds | 23 | 19 | 20 | 24 | 22 |
| Benches and furnaces | 10 | 15 | 13 | 12 | 15 |
| Its own thing | shrine asked for on day 44, the first; a grand temple being dug | 11 stone-fall traps, a war dog and two in training; barracks asked for on day 327, still being dug | 124 tiles of fields (others 41 to 45), 6 pastures (others 1 or 2) | only its larger bedrooms | the depot under the ground, day 262; two forges |
| Goods lying ready at most, bought from the caravan (worth) | 55, 943 | 83, 1,216 | 72, 610 | 107, 1,176 | 88, nothing (no depot yet) |
| Drink a head, food a head | 12, 14 | 12, 19 | 13, 17 | 19, 25 | 16, 21 |
| Fort's worth | 31,325 | 31,878 | 28,220 | 27,612 | 33,639 |

Season by season:

| End of | What set them apart | Soldiers (same order) | Beds |
|---|---|---|---|
| spring | the Garden fort's fields and pastures; kinds of traps; the Monastery's shrine almost ready | 0, 0, 0, 1, 0 | 1, 0, 0, 0, 1 |
| summer | the Monastery and the Deep mine had a hall, the others none; goods: Merchant city 102, Deep mine 0 | 1, 2, 2, 2, 2 | 8, 7, 7, 6, 7 |
| autumn | the War-hold's soldiers and dogs | 3, 7, 3, 3, 4 | 15, 13, 10, 15, 10 |
| winter | see the table above | 4, 8, 3, 3, 4 | 23, 19, 20, 24, 22 |

- **Alike in all five:** a shrine, a forge and smelter, a well, one tame herd, messengers sent out, no guest taken in for good.
- **The unhappy:** the Monastery had the most, 3 of 9 at the end of summer, though the AI gives it the most time off. The cause is not shown.
- **The Merchant city was poorest,** and bought no more than the War-hold.

### What the model had said, and what happened

| | Model, up to now | Played | Model, mended |
|---|---|---|---|
| Hall stands, day | 85 | 148 to 307 | 155 to 199 |
| A bed for each, day | 61 | 214 to 339 | 245 to 263 |
| Hospital stands, day | 159 | 278 to 330 | 211 to 229 |
| First guard, three guards, day | 181, 185 | 84 to 122, 193 to 217 | 111, 195 |
| Least drink a head | 13.7 or more | 4.8 to 6.8 | 5.3 |
| Least food a head | 9.1 to 23.8 | 7.2 to 10.5 | 8.5 to 21.4 |

- **Why it was wrong:** its levels were half as large as real ones, everything in them stood after 12 days (really the beds come one by
  one, over weeks), migrants came too few and too late, and dwarves drank three times too much. All of it is now set from the five.
- **Still wrong:** the hospital comes too early, the Garden fort eats too well, the War-hold never gets its 7 soldiers, goods are too few.
  The six dig at nearly the same pace; the played halls stood 159 days apart.

## A type's own first level (0.116)

Modelled, and checked against the five played years. Once the hall, the basic benches, food and drink are there, the first level after
them is the type's own. The empty spare tombs, which used to come there, wait until the hospital stands (112 days at most). The dead and
the wounded still go first.

- **As first built, it would have come too late.** It also asked for a bed for each dwarf. In the played years migrants came faster than
  beds: that was first true on day 253 to 339 in the four forts with such a level. By then three of the four had dug their tombs, and
  the War-hold had long passed 20 dwarves, where the rule ends: **it would never have fired there.**
- **Now** bedrooms dug for four dwarves in five will do (`type_first_rooms` 0.8); their beds are already on order.

| Type | Its own level | Could begin (played year) | What was dug in the played year |
|---|---|---|---|
| War-hold | the barracks | day 178 | spare tombs on day 183; the barracks on day 327 |
| Garden fort | a farmer's and a loom | day 180 | spare tombs on day 186; neither all year |
| Deep mine | a second mason's and a second smelter | day 166 | spare tombs on day 70; neither all year |
| Merchant city | a second craftsdwarf's and a jeweller's | day 253 | a hospital, then spare tombs on day 293; neither all year |
| Hermit hold | stores of nine rooms | not known yet | - |
| Monastery | its temple (a rule of its own) | - | a shrine on day 44 |

- **Expect it from autumn on, not in summer:** on the mended model the levels stand on day 269 to 281 (Hermit hold 325).
- **Nothing they live on comes later** on the model: benches, beds, hall, traps, guards and hospital stand on the same days as before.
  In the game the barracks may hold up the next bedrooms by about two weeks (reckoned from their tiles).
- Things a player could check that one of two types has and the other not, the nearest pair: summer 1 (0.115) and 2 now, autumn 2 and 3,
  winter 2 and 6.
- **The barracks before the soldiers** is the model's too (its fort has 9 adults until day 180). The played War-hold had two armed men on day 105, who first trained on day 196, and a barracks asked for on day 327. Now such a guard trains from ten adults on (`war_drill_on`).
- Your own sliders count, not the name: a slider at +100 or more (Outsiders: -100) does it. Switch: `type_first_on`.

A test (`tests/test_116_types_first_year.py`) plays the six first years. It fails when two types come out too much alike, when something
they live on comes later, or when the model leaves the pace of the five played years.

## Rooms and goods before the metal level (0.119)

Your decision of 27 Dec: in year one rooms and trade goods come before smelter and forge. Modelled, not played.

- **It waits for the first of:** a bed and room for everyone, a craftsdwarf's shop and 30 goods, for three days; the first autumn caravan gone;
  1 Timber. A siege, a great beast, soldiers without a weapon, no pick or no axe left end the wait at once.
- **The War-hold doesn't wait:** its forge is asked for as before.
- **The types stay apart:** on the model the two most alike differ in 3 things in summer (2 before), 4 in autumn (5) and 6 in winter (5).
- **The Deep mine stays a mine, later:** its second mason's stands on day 195 (217 before), its first smelter and forge on day 241.
- While beds are short and bedrooms under way, a storage level waits for them, too.

| On the model, day | Forge and smelter, before / now | Hall | A bed for each | Hospital |
|---|---|---|---|---|
| War-hold | 91 / 91 | 173 / 173 | 249 / 249 | 213 / 213 |
| Monastery | 83 / 271 | 155 / 107 | 221 / 123 | 195 / 175 |
| Merchant city | 99 / 233 | 199 / 133 | 233 / 257 | 223 / 223 |
| Hermit hold | 91 / 185 | 173 / 115 | 237 / 233 | 213 / 207 |
| Deep mine | 91 / 241 | 173 / 115 | 247 / 229 | 213 / 199 |
| Garden fort | 91 / 233 | 173 / 115 | 249 / 247 | 213 / 199 |

- **The price:** soldiers outside the War-hold get metal armour a season later. The model counts no wealth and brings its migrants on fixed days, so it
  can't show the thing hoped for: a richer fort in autumn and more migrants. Games must.
- Switch: `metal_later_on`. A test: `tests/test_119_yearone_metal_later.py`.

## Why the Merchant city traded no more than the others (0.116)

Read from its played year (run 084710). It bought for 1,176 and gave goods worth 1,781.

| | What the year shows | Now |
|---|---|---|
| Goods on their way | 98 loads worth 2,519 were called to the depot; the deal was struck on day 188 with 42 there and 56 still coming; 54 were given | the city waits until nine in ten are there, never past day 12 of the visit (the merchants stay 20 days or more) |
| Meals | 25 went to the depot, but were taken off the list the same day, so none was sold. It had 138 on day 180 and 233 in winter | what is for sale stays so (every fort); the city keeps 7 meals a dwarf at home, others 10 |
| After the caravan | nothing was ordered to sell from day 188 to the end of the year: amulets for the dwarves themselves held it up | mugs are made beside them, up to 135 worth a dwarf in store (others 45) |

- **Not the cause:** the depot (asked for on day 100, standing by day 169; the first caravan came on day 180), the broker (a trader stood there
  before the goods did), the benches (jobs waited 5 to 15 days for hands).
- **Gems and platinum stay home** in this type: its Greed is +80. It had 39 rough gems and 4 bars of platinum at the end of the year. Iron
  went to its soldiers.
- On the model beds, hall, guards and hospital stand on the same days; the least food is 11.3 a head, not 12.4 (100 meals sold).
- Not seen in a game yet. Switch: `trademore_city_on`.

## What held each type's purpose back (0.117)

Read from the six played years, the Hermit hold's now among them. The mends are tried on the model and on the played reports, not in a game.

**In short:** nearly all of it waited for the same thing. A fort counts as "young" until it has 20 dwarves or 40 meals a head. At the year's end
the six had 15 to 20 dwarves and 15 to 26 meals a head, and since 0.116 a small fort stores less on purpose. So in practice: until the 20th dwarf.

| Type | What it needs in years one to three | First asked for (day) | What held it back | Now |
|---|---|---|---|---|
| War-hold | drilled, armed squads | guard 105, forge 56, barracks 327 | the forge was dug on day 211, behind hall and bedrooms; no fuel on several days from 215 to the year's end; no training and no barracks | training and barracks since 0.116; more charcoal now |
| Deep mine | depth, ore, metal | ore vein 241, forge 148 | no fuel for some 50 days (292 to 341), with 24 pieces of coal in store (some 150 coke). It mined for 141 bars and smelted for 50 | both mended |
| Merchant city | goods and deals | goods 56, first deal 188 | goods still on their way, meals off the list | 0.116, see above |
| Garden fort | herd, fields, garden court | fields 18, pastures 15 | no farmer's bench or loom all year; from 0.116 the benches, but no milk, cheese or wool before the 20th dwarf | mended; the court still waits for 20 dwarves |
| Monastery | temple, shrine, library | shrine 44, grand temple 297, library 334 | after the shrine nothing of its own | the library comes after shrine and first stockpile |
| Hermit hold | to need nobody | stores 226 | no loom: 5 cloth from spring to winter for 17 dwarves, and no trade | a farmer's and a loom after its stores |

- **Bedrooms for dwarves still to come** went before a type's own level. The Garden fort had 20 beds for 16 dwarves at the year's end. Now two beds
  to spare are enough, and the type's level goes first.
- **Nothing they live on comes later** on the model: the days of `tests/test_116_types_first_year.py` hold, and the types stay as far apart as before.
- **Not mended:** the way down past the first cavern waits for 20 dwarves and eight levels (Deep mine), the garden court for 20 dwarves. Both come
  in the second year, which nobody has played yet. Monastery, War-hold and Hermit hold asked for an ore vein and were told, all but once, that none opens onto their ground.
- Switches: `type_work_on`, `type_fuel_on`.

## Year four and later (0.119)

The night of 28 Dec: once a fort has its 100 dwarves nobody lacks a bed, and nothing asked for more. The Monastery began 7 levels in its
fourth year (20 to 24 in each year before) and dug 1,031 tiles of search tunnels beside full stores. Now the free hands go on with the
rooms of their type, one at a time, about six weeks apart or more:

| Type | Goes on with |
|---|---|
| Monastery | a crypt (12 free graves for 100 dwarves), a temple for each god most follow, once six larger cells for its unhappy |
| Garden fort | statue gardens, one more round hall while there are under 60 tables for 100 dwarves |
| War-hold | a barracks for each ten soldiers, a hall for its fallen. Its armoury is in every barracks; walls and gates have rules of their own |

- **It waits** while anything needed is to be dug, 16 pieces of furniture or more are still to come, someone has no room, danger is
  about, or the masons have under 60 boulders. Pieces and boulders are named in the notes.
- **Search tunnels** come once a fortnight while ore, gems and stone are in store. The Deep mine digs on all year as before.
- Modelled, not played. Merchant city, Hermit hold and Deep mine have nothing of this kind yet. Switch: `ownworks_on`.

## What each type gets

Soldiers / at work / workers at leisure, for a calm, healthy fort (from `python tools/fort_types.py`; reckoned, not played):

| Type | Floor | 40 adults | 80 adults | 120 adults | 200 adults |
|---|---|---|---|---|---|
| War-hold | 36% | 21 / 16 / 3 | 43 / 33 / 4 | 64 / 51 / 5 | 108 / 87 / 5 |
| Monastery | 54% | 3 / 28 / 9 | 6 / 59 / 15 | 9 / 93 / 18 | 15 / 167 / 18 |
| Merchant city | 53% | 7 / 26 / 7 | 15 / 53 / 12 | 22 / 85 / 13 | 36 / 151 / 13 |
| Hermit hold | 45% | 4 / 33 / 3 | 8 / 66 / 6 | 12 / 101 / 7 | 21 / 172 / 7 |
| Deep mine | 47% | 10 / 27 / 3 | 20 / 55 / 5 | 29 / 85 / 6 | 49 / 145 / 6 |
| Garden fort | 57% | 3 / 30 / 7 | 7 / 62 / 11 | 11 / 97 / 12 | 18 / 170 / 12 |

Before, all six had 45%, and Merchant city, Hermit hold and Deep mine were the same fort here: 8 / 60 / 12 of 80.

- "At leisure" is time with friends and study at the library. Soldiers have their own: months off duty and free days.
- **Presets changed:** the Merchant city now has Militarism 25 (a paid guard) and the Deep mine 45 (caverns bite).
  A fort already founded keeps its sliders until you load the preset again.
- Outside the War-hold the floor is a reserve: calm peaceful forts have far more at work than it asks.

## Which sliders move it

- **Floor:** 50% with all sliders in the middle. Militarism lowers it; Trade, Industry and Farming raise it. It moves
  smoothly and stays between **30%** and 60%, whatever you set. In small forts at least 12 dwarves stay out of the squads.
- **Leisure:** Welfare, Piety and Outsiders raise it; Industry and Farming lower it.

## The children (0.115)

No child hauls bodies or refuse in any fort. Beyond that the Welfare slider decides:

| Fort | Let off all chores | Also not sent for logs, animals or the wounded |
|---|---|---|
| War-hold (Welfare under -30) | the very unhappy | no |
| Merchant city, Hermit hold, Deep mine | the unhappy | yes |
| Garden fort, Monastery (Welfare 30 and more) | every child | yes |

Rotten food indoors is cleared after a day; a War-hold leaves it two.

A chore you give back in the game's Chores screen, or a child you send back to work there, stays as you set it. Switch: `health_children_on`.

## Why 36% for a War-hold

From six years each of forts A, B, C and F. No share was a cliff:

| At work | What we saw |
|---|---|
| under 26% | orders given up: 9 a season, not 6; wealth grew about a third as fast (only six seasons) |
| up to 35% | the oldest thing waiting to be carried had waited about 170 days |
| 36 to 47% | about 40 days (few reports, all from newer versions) |

Food and drink did not follow the share. Digging and late buildings showed no clear link either. All these forts were
War-holds, so the other types' floors are a choice, not a finding.

## Your old forts

Their last full reports in our files, all short even of the new floor: A 29 at work (needs 35), B 30 (34), C 28 (34), F 22 (35).

- Extra soldiers go home until the army is about 52 in 100: at most ten in a week, recruits and the greenest squad first.
- Veterans go only while the fort is under its floor. A fort with nothing but veterans keeps more soldiers.
- Nobody goes home during an alarm, a fight, a berserk dwarf or while a threat is on the map.
- In a replay of an old fort, 69 soldiers became 55 within nine days.

The season report says it under "At work": how many work, and whether this fort's floor is kept.
To go back to 45% for all: switch `gear_floor_by_type_on` off.
