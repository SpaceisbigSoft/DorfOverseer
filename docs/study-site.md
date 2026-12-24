# How three long-played forts sit in their land (u4-site, 23 Dec 2026)

Source: the owner's three saves of 2023, read tile by tile (tools/study_forts.py, study_ground.py). O = Obsidian Fortress (volcano on
a high hillside, 192 dwarves, year 148), G = G-volcano (100, year 107), W = waterfallpyramid (flat ground, a brook, 176, year 119).
**These are ideas of what is possible, not a style to copy** (the owner, 23 Dec). No weight in our code was fitted to his sites.
"Seen in N of 3" is counted on the map. Lines marked *reading* are my guess at the reason.

## Principles

| # | what | numbers | seen in |
|---|---|---|---|
| 1 | One main stair, a plus of 5 stairs in a 3x3, 50+ levels in one piece | 54, 50 (three of them), 51 levels | 3 of 3 |
| 2 | The stair stands beside the land's great feature, not on it | O 18-22 tiles, G 38 from the volcano; W's stair is 66 from the brook, but its water is led to it | 2 of 3 |
| 3 | Not hugging the map's edge | nearest edge 36, 24, 82 tiles | 3 of 3 |
| 4 | Hillsides are used: ground within 16 tiles of the stair rises or falls | O 4 levels, G 13-27, W 0 | 2 of 3 |
| 5 | The depot is near the way in; roofed in two | 85, 44, 116 steps from the edge; O has a wagon way of 90 tiles, the other two no 3-wide way now | 3 of 3; roof 2 of 3 |
| 6 | Caverns shut where they meet the MAP'S EDGE, not at the stair: every natural floor tile of the outermost row built up | O first cavern 381 wall tiles, second 37; W first 142 (about 4 natural floor tiles left). O's third is open. G never opened one | 2 of 3 |
| 7 | Long narrow approach over a gap that a lever takes away | O 14 + 23 tiles across the crater, two more of 31; W 18, 13, 13, 10 over water | 2 of 3 |
| 8 | Each long bridge has a lever of its own; no burrow anywhere | O 34 of 38 bridges on levers, W 5 of 6 | 2 of 3; no burrow 3 of 3 |
| 9 | Traps massed at one level, not spread | O: 72 weapon + 31 stone-fall on z73, 75 stone-fall on the two entry levels; W and G none | 1 of 3 |
| 10 | Barracks on the entry level or round the main stair | O all 8 military rooms on the crater bridge's level; W 4 round the central stair, 1 on top | 2 of 3 |
| 11 | Every way in open in peace | a stranger could walk to every bed today | 3 of 3 |
| 12 | More own bedrooms than dwarves, 5x5 zones | O 316 for 192, G 111 for 100, W 264 for 176 | 3 of 3 |
| 13 | Homes packed on few levels by the stair | W 262 of 316 beds on one level; G two levels; O 27-39 a level on 8 levels | 3 of 3 |
| 14 | Farms small and mostly under cover | tiles a dwarf: O 0.7, G 0.9, W 4.9 (watered); 34 of 41 plots under a roof | 3 of 3 |
| 15 | Store beside or right over the shop | median steps to a pile, commonest shops: O 1-8, G 1-13, W 1-9; far only for fish, metal (30) and wood (28-48) | 3 of 3 |
| 16 | A coarse exploratory grid on several levels | O 7 levels in a row (z165-171), tunnels 14-23 apart, also z23, 29, 78, 79: galena, tetrahedrite, cassiterite, native silver and gold in the walls; W z79-81, 8-13 apart: magnetite, hematite, coal | 2 of 3 |

Not known from a save: in what order things were built, what a wall was built against, where the wagon stood.

## The stair survey on this ground
The works were taken off the maps (guessed ground: O 37%, G 5%, W 29% of the columns) and the survey run from the middle of each map
and from three other wagons. Places passing the minimum, before and after:

| map | before | after | what turned good ground away |
|---|---|---|---|
| hill (O) | 20 | 38 | the sky beside a slope read as "open space under the first rock" |
| volcano (G) | 9 | 25 | the same, and one tree in the 11x11 or on the way out |
| brook (W) | 59 | 64 | nothing much |

From one of those wagons on G nothing was found and the stair went by the old search; with more nodes tried a square there is one place.
Now: the ground 8 tiles off may lie up to 6 levels lower (`fall`; `dry` counts only the levels all corners share), a trunk counts
as room when its foot stands on whole ground (`gate.trees` says how many to fell), a node no stair fits into no longer uses up a look. New want `fire`: open magma near,
never within 12 tiles. Switch `stairsite_rough`. Twelve seeds give at least 4 places 12 or more tiles apart on each map.

## The land in the design
`founding.site.nature` lists the volcano, river, brook, lake or cliff within 80 tiles of the stair, only what lies under the open
sky. brain/nature.py draws one for the fort (seed, and the charter's attitude to danger), gives it a name and lets ONE hall in the
rock lie on the side facing it and carry the name. No such site: no name. The charter's seeds mention the land.
Shapes stay the fort's own design language. Switch `stairsite_nature`. A fort founded before 0.109 has no list, so nothing changes.
Not built: a viewing gallery with windows or a gap towards magma; it needs its own safety work.

## Closing a cavern part: the recipe
Our seal shuts the fort's way (door, drawbridge, plug): cheap, and stays the defence. Point 6 is the other way round:
1. Choose the part: `cavern_garden_plan {x, y, z}` (a seen cavern floor tile) walks outwards and gives the ring of tiles that closes
   in the most floor for its walls, plus the map-edge tiles inside it. Read only. On O with his walls and mined-out pillars put back as they were: 48 walls close in 1741 tiles (73 tiles of open air stay for fliers).
2. Clear it: no beast inside, soldiers at the ring, workers called up at once when one shows.
3. Build from the inside, narrowest gap last. A wall needs dry ground: `wet` says where a swimmer could still come.
4. Fliers: `air` counts the open tiles over the walls, `drops` the open air at a cliff's edge; each needs a wall or a floor too.
   `ways` are tiles that lead on into the fort's own diggings: each must be a gate, or walled.
5. Look again (the plan from the same tile must say whole, 0 walls, no ways) before the fort's own seal is ever left open for it.
Whether the game still sends beasts to a cavern without an open edge tile is not known from a save: the seal must stay.
No rule asks for this action yet: building the ring in game is the next step, on a test copy.
