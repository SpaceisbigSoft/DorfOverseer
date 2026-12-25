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

## The list for the owner

Nothing here is done. 23 sliders are many; these are the ones to decide on, weakest first.

| Slider | What it still does by itself | Proposal | What would be lost |
| --- | --- | --- | --- |
| **Spacing** | room between halls when a level is dug; two quirks (Warren, Hundred Stairs) | fold into Room size: "small and close" - "large and far apart" | small rooms far apart |
| **Craft** | metal furniture, statues ready, blocks for floors, one more library | fold into Grandeur: "rough and plain" - "fine work, engraved, statues" | a plain fort of masters |
| **Depth** | the plan's bands when it is first drawn; the stair past the caverns from +100 | keep; it can't be felt after the first year. Say so in the window: "set it before you embark" | - |
| **Room size** | bedrooms 2x2 to 4x4 at each new level | keep, with Spacing in it | - |
| **Noble deference** | -: mandates and rooms ignored; +: suites early, finer rooms | keep | - |
| **Justice** | the jail's size and time, convictions, its cells | keep (it was to go into Caution; it has something of its own now) | - |
| **Trade focus** | crafts for sale; petitions | keep | - |
| **Greed** | the price asked; +: gems hoarded, none set | keep, or fold into Trade focus if one of the two must go | a grasping fort that trades little |
| **Outsiders** | -: closed; +: guests, tavern | keep | - |

**The question to him:** two merges, Spacing into Room size and Craft into Grandeur, leave 21 sliders. Yes to both, to one, or to none?
If yes: saved presets and old forts keep their numbers by a rule (the merged slider takes the stronger of the two); that is a
package of its own, not begun.
