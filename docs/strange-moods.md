# What a strange mood can ask, and how the fort gets it

From DFHack 53.17's `plugins/strangemood.cpp` (its author's copy of the game's own rules). The first request is 1 to 3 of the craft's own
material; then come up to 7 others, one of each, more of them with more dwarves and more artifacts. Things are fetched in that order.
"Has not" = a map with no sand, the caverns shut, before a caravan that sells it. Night of 24 Dec: 62 moods, 8 gone mad.

| Asked | By whom | How it is got | Where it has not |
|---|---|---|---|
| hard stone; blocks | miners, masons, engravers, mechanics, stonecrafters; anyone | dug; a mason | never short |
| logs | carpenters, woodcrafters, bowyers; anyone | 5 kept; trees felled (`mood_fell`); caravans | - |
| leather | tanners, leatherworkers; anyone | 3 to 5 kept, bought leather among it (0.118); a spare animal | bought every autumn (10 to 170 on sale) |
| metal bars | smiths (one of the metals he likes that was smelted here); anyone | 3 kept; smelter; caravans | - |
| rough gems, cut gems | gem cutters and setters; anyone | 4 and 3 kept; dug, cut; caravans | - |
| bone | bonecarvers; anyone; a macabre mood (also skulls) | 4 kept; the butcher | - |
| shell | only a bonecarver who likes a shell | a fishery (`mood_shells`); no caravan sells one | **open** without water to fish in; none met yet |
| remains | macabre moods, of the very unhappy | vermin the cats bring in | not made to order; 1 of 1 got them |
| a dead dwarf | fell moods, of the very unhappy | he murders one | prevented by care alone; none met |
| plant cloth | weavers, clothiers (1 in 3, or by their liking); anyone (1 in 30 a request) | 3 kept; fibre crop, loom; caravans | - |
| yarn cloth | the same | 3 kept; shearing; caravans (10 to 60 on sale) | bought |
| **silk cloth** | the same: 9 of 62 moods asked, 5 failed | 5 wanted, 3 put by (`mood_keep`) from the first caravan on; the liaison asked first; webs by the guarded cavern way | the first caravan had 10 in B and C and in two of four new forts; none, and he fails |
| **raw green glass** | glassmakers alone, where none was ever made here; 3 of 62, all failed | 4 wanted, 2 put by; the humans' summer caravan has 0 to 3 of any glass; the liaison is asked | the glassmaker is drafted first or given a pick, so the mood is another craft's |
| raw clear or crystal glass | only once the fort has made some | not made | never asked |
| adamantine bars or cloth | smiths, weavers, once the fort holds any | the same stock | - |

What is still open: silk before any caravan has brought it (A: none on sale in four autumns; F: no deal in the first).
