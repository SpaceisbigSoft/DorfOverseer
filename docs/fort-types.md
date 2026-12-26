# The six fort types: how they differ (0.115)

You allowed the rule "at least 45% of adults work" to change, as long as the types stay different. Now each fort has its own
**floor**: the share of adults who must be at work. Soldiers and those off work do not count as workers.

## What you would see (0.115)

**All of this is modelled, not played.** Every fort played so far was a War-hold; the one new fort of 25 December had no type.
We gave the same saved reports each type's sliders and rules and let the planner run on, in a rough copy of the game where
every order works. It can't show fights, moods, refusals or walking. (`python tools/type_years.py`)

| Type | Builds | Arms | Lives | Soldiers, year 3 (50 adults) | Year 6 (104 adults) |
|---|---|---|---|---|---|
| War-hold | cross-shaped halls; several barracks, a shooting range, a jail | axes and maces, war and hunting dogs, squads sent out | little leisure | 26 | 56 |
| Monastery | church-like halls; a temple in the first year, more later, statue gardens, no jail | a small guard; volunteers who only train | most leisure, lavish meals, doors open to all | 4 | 8, and 10 volunteers |
| Merchant city | pillared halls, large bedrooms; a market hall above ground, more storage | a paid guard | visitors welcome | 9 | 24 |
| Hermit hold | round, bare halls; most storage of all | a small guard, weapon traps | no visitors | 5 | 13 |
| Deep mine | eight-sided halls; a depot under the ground, ore dug all year | axes; the second largest army | little leisure | 10 | 33 |
| Garden fort | round halls; a garden court and a keep above ground | a small guard that stays in | herds, pastures, about three times the drink | 6 | 10 |

- **Year 6** began as an old War-hold whose type was changed: its soldiers went home by six a week, and its old halls stay.
- **Which look alike:** in the first **spring** all of them, and they should: seven dwarves need the same benches and beds. From the
  first summer on they part (0.116, below).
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

## The first year (0.116)

**Modelled, not played.** (`python tools/type_years.py --seasons`) Up to 0.115 all six dug the same levels until autumn. Now, once
everybody has a bed and the hall, the benches, food and drink are there, the first level after them is the type's own. The empty
spare tombs, which used to come there, wait until the hospital stands (112 days at most). The dead and the wounded still go first.

| Type | Only this type has it at the end of summer | Before (0.115) |
|---|---|---|
| War-hold | the barracks, day 115; two war dogs, from day 87 | barracks day 187, no dogs |
| Monastery | the temple, day 113; lavish meals | the same |
| Merchant city | a second craftsdwarf's and a jeweller's, day 135; goods to sell: 44 made, 114 by the end of the year | 24 made all year |
| Hermit hold | stores of nine rooms, not six, day 129; nothing made to sell | six rooms, day 135 |
| Deep mine | a second mason's and a second smelter, day 135; the depot under the ground | the depot |
| Garden fort | a farmer's and a loom, day 135; big fields, herds bred (milk from day 173) | farmer's and loom day 205, milk day 229 |

Things a player could check that one of two types has and the other not, the nearest pair:

| End of | 0.115 | 0.116 |
|---|---|---|
| spring | 0 | 0 |
| summer | 2 | 5 (War-hold / Hermit hold) |
| autumn, winter | 3 | 5 (the same two) |

- **Nothing they live on comes later**, for any type: benches and brewing day 45, a bed for each 61, hall 85, the gate's traps 21,
  first guard 181, three guards 185, hospital 159 (Monastery 153, Hermit hold now 153). Drink and food never fell lower.
- **What is later:** spare tombs (day 115 to 187; Hermit hold 181), and the first temple of a Merchant city (185 to 199) and a Garden
  fort (185 to 235).
- **Three soldiers in all six** is the model's: it ends its year with 13 adults. In the game of 26 December the War-hold ended it with 8 soldiers of 20, the others with 3 or 4 of 15 to 17.
- **The barracks before the soldiers** is the model's too (its fort has 9 adults until day 180). The played War-hold had two armed men on day 105, who first trained on day 196, and a barracks asked for on day 327. Now such a guard trains from ten adults on (`war_drill_on`).
- Your own sliders count, not the name: a slider at +100 or more (Outsiders: -100) does it. Switch: `type_first_on`.

A test (`tests/test_116_types_first_year.py`) plays the six first years. It fails when two types have fewer than four such things apart,
or when one of the days above comes later.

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
