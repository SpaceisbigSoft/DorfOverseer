# Which sliders show, and which hardly do (0.110, package 7.2)

`python tools/slider_replay.py` plans saved reports with one slider at -100, 0 and +100, the others at 0, and compares
what the plan asks. Here: 38 reports (six forts, years 250 to 256), five looks over some five game weeks, 25 Dec 2026.
A report counts when an order is added, withheld or has other numbers ("asks"), or when only the style or place of a
level changes ("style"). A third of 38 is 13.

| Slider | -100: asks + style | +100: asks + style | A third at both ends |
| --- | --- | --- | --- |
| Greed | 4 + 20 | 8 + 0 | no: + |
| Outsiders | 37 + 1 | 4 + 0 | no: + |
| Caution | 4 + 20 | 21 + 10 | yes |
| Piety | 11 + 18 | 3 + 21 | yes |
| Industry | 9 + 17 | 7 + 20 | yes |
| Craft | 9 + 18 | 7 + 0 | no: + |
| Justice | 5 + 20 | 9 + 18 | yes |
| Surface vs underground | 5 + 19 | 30 + 6 | yes |
| Room size | 5 + 19 | 2 + 17 | yes, by style |
| Spacing | 4 + 20 | 4 + 20 | yes, by style |
| Depth | 4 + 20 | 4 + 20 | yes, by style |
| Grandeur | 4 + 20 | 25 + 10 | yes |
| Fortification | 4 + 20 | 36 + 1 | yes |
| Mining ambition | 14 + 12 | 33 + 3 | yes |
| Engineering | 4 + 20 | 31 + 5 | yes |
| Trade focus | 9 + 18 | 10 + 0 | no: + |
| Reserves | 14 + 15 | 31 + 3 | yes |
| Farming | 10 + 14 | 20 + 10 | yes |
| Animals | 38 + 0 | 38 + 0 | yes |
| Militarism | 37 + 1 | 37 + 1 | yes |
| Growth | 38 + 0 | 37 + 0 | yes |
| Welfare | 18 + 13 | 21 + 15 | yes |
| Noble deference | 10 + 17 | 3 + 0 | no: + |

**How to read it.** 15 of the 38 forts are young (under 40 dwarves), where survival decides and few sliders may. The fort
in a report stands still: a statue ordered is never made there, so what is placed once there is one (Craft, Piety, Outsiders and
Noble deference at +) shows less here than in a game. Much of "style" is one thing, the fort's design language, which nearly
every slider can tip: it says the forts will look different, not that this slider did it. 4 of the "asks" at many ends are only
another great hall being chosen.

## What was added in 0.110 (`saga_sliders_on`, brain/planner_slider_shows.py)

No meaning changed: each does what its words in the window say. Only in a fort of 40 or more that is fed and calm.

| Slider | Lower end | 0 | Upper end |
| --- | --- | --- | --- |
| Craft: "quantity over quality" - "fine work" | no statue kept ready | 1 | 4 |
| Piety: "ignores religion" - "temples and shrines" | temples are not dressed, by no rule | up to a worth of 400 | up to 1,600 |
| Justice: "lenient" - "harsh" | a cell has a bed and a chair | a bed | its chain alone |
| Outsiders: "closed" - "a bigger tavern" | as before | as before | the poorest tavern dressed up to 1,600 |
| Noble deference: "ignore" - "indulge them" | as before | as before | a room worth twice what the office asks |

At most six statues are put into one hall. New at 0, for a fort whose sliders were never touched: one spare statue, temples up to 400, a bed in each cell.

## What was added in 0.111 (`saga_deeds_on`, brain/planner_slider_deeds.py)

The same 38 reports, five looks; 23 of them are forts of 40 or more. At +100, 0.110 -> 0.111 (a third is 13):

| Slider | asks at +100 | What it does from +50, more at +100 |
| --- | --- | --- |
| Greed | 8 -> 20 | a coffer in each office (two); cut gems, gold and silver bought, last of all it asks a caravan for |
| Outsiders | 4 -> 19 | 4 (8) seats in the best tavern; its statue is made for it |
| Craft | 7 -> 10, **still under a third** | libraries and guildhalls dressed up to 800 (1,600); statues of a fine stone; a whole kind of gem set at a time |
| Trade focus | 10 -> 15 | 5 (10) wares a month of stone or wood to spare; at +100 twice the crafts an agreement pays for; more given over the price |
| Noble deference | 3 -> 16 | a coffer in each noble's bedroom (and a chair); its statue is made for it |

Only in a grown, fed, calm fort; each piece a week apart and counted. A slider that was moved goes before one left at 0 for the
one free statue. What a caravan brings shows in no report here: none has one at the depot.

## What was added in 0.112 (`saga_gems_on`, `saga_veins_on`, brain/planner_slider_deeds.py)

| Slider | What it does | On the 38 reports, five looks |
| --- | --- | --- |
| Craft | from +50: cut gems lying idle (20 to 85 in 20 of 23 grown forts) set into the fort's furniture, 3 a fortnight, 6 at +100; six stay for the moods; not where Greed hoards them | +100 changes an order in 18: **over a third** |
| Mining ambition | from +100: a vein of ore or gems a week beside the levels being dug | the Deep mine asked for one in 2 of 8 grown forts, now in over half |

## The six presets on the same reports (0.112, `python tools/preset_replay.py`)

Each preset plans the same report for five game weeks. 0: the same orders; 1: none in common. Eight grown forts and three young, before the two
additions above. No two presets ask the very same in any report; the everyday work of a fort is most of what they share.

- Nearest: Hermit hold and Deep mine 0.20, War-hold and Deep mine 0.21 (by kind of order 0.11), Deep mine and Garden fort 0.23. **The Deep mine
  was like everybody**: its own ore came last, behind every level's digging.
- Furthest: Monastery and Hermit hold 0.34, Monastery and War-hold 0.34.
- What one preset alone asks: the Garden fort breeders, pastures, plots, a keep, a garden court; the Merchant city a market hall, chests, wares for
  sale; the Hermit hold weapon traps; the Monastery temple statues and lavish meals. The War-hold alone almost nothing (its army shows
  in amounts); the Deep mine ore.
- The next level dug is the same in all six (workshops in 5 of 8): the fort's needs decide it. The halls' shape differs in all six.

## The silent ends (0.118, `saga_ends_on`, brain/planner_slider_ends.py)

40 reports, 25 of them forts of 40 and more (a third: 9), five looks, 26 Dec 2026. Counted: grown forts in which an order is added, withheld or
has other numbers; blueprints and leisure, which any slider tips, left out. **Six lower ends changed nothing at all** in 0.117.

| End | 0.117 | 0.118 | What it does |
| --- | --- | --- | --- |
| Greed -100 | 0 | 13 | idle cut gems set into the fort's furniture, six left for the moods |
| Caution -100 | 0 | 22 | one cage trap against thieves fewer behind a gate; a vein beside the levels being dug (6 of the 22) |
| Engineering -100 | 1 | 18 | a wheelbarrow for 10 dwarves (7 at -100), not for 15 |
| Grandeur -100 | 0 | 15 | withheld: statues kept ready, pedestals, idle polishing |
| Fortification -100 | 0 | 20 | 2 cage traps against thieves behind a gate, 1 at -100, not 3 |
| Surface -100 | 1 | 9 | withheld: the grove on the surface |
| Justice -100 | 1 | 6, **under a third** | the bed and the chair a cell lacks are made (none ever lay ready) |
| Piety +100 | 2 | 8, **just under** | two statues more kept ready while a temple is under its worth |

**Still under a third in orders:** Piety -100 6, Justice +100 7, Craft -100 8, Industry 6 and 5, Farming -100 2 (it withholds fields, mostly in young forts),
Room size 2 and 2. **None in orders:** Spacing and Depth at both ends: they, like Room size, change the shape of the next level dug, in 33 of 40 reports.
Both an addition and a withholding at the same end: only Fortification, Caution, Militarism, Growth, Outsiders, Reserves and Mining come near it.
Industry works through leisure and stores, Farming through the size of the fields: months, which a replay can't show.

**For him to decide (nothing done):** Depth can't be felt after the first year: keep it with "set it before you embark", or drop it. Farming's lower
end, "hunt and gather", hunts and gathers no more than 0 does: give it that, or reword it. Spacing and Room size stay apart.

## The list for the owner

Nothing here is done. 23 sliders are many; these are the ones to decide on, weakest first.

| Slider | What it still does by itself | Proposal | What would be lost |
| --- | --- | --- | --- |
| **Spacing** | room between halls when a level is dug; two quirks (Warren, Hundred Stairs) | decided (26 Dec): stays apart from Room size | - |
| **Craft** | metal furniture, statues ready, blocks for floors, one more library; since 0.112 gems in the furniture | it shows now: keep, or fold into Grandeur: "rough and plain" - "fine work, engraved, statues" | a plain fort of masters |
| **Depth** | the plan's bands when it is first drawn; the stair past the caverns from +100 | keep; it can't be felt after the first year. Say so in the window: "set it before you embark" | - |
| **Room size** | bedrooms 2x2 to 4x4 at each new level | keep | - |
| **Noble deference** | -: mandates and rooms ignored; +: suites early, finer rooms | keep | - |
| **Justice** | the jail's size and time, convictions, its cells | keep (it was to go into Caution; it has something of its own now) | - |
| **Trade focus** | crafts for sale; petitions | keep | - |
| **Greed** | the price asked; +: gems hoarded, none set | keep, or fold into Trade focus if one of the two must go | a grasping fort that trades little |
| **Outsiders** | -: closed; +: guests, tavern | keep | - |

**The question to him:** one merge is left, Craft into Grandeur (22 sliders). Yes or no? Since 0.112 Craft shows by itself.
If yes: saved presets and old forts keep their numbers by a rule (the merged slider takes the stronger of the two); that is a
package of its own, not begun.
