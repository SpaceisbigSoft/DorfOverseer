# What three hand-built forts show about architecture (0.109, u1)

Measured from the owner's saves of 2023 (`tools/study_forts.py`; tiles, buildings, zones: from the map).
"Reads as" marks our own reading. The owner, 23 Dec: *"to be clear i dont want the AI to copy my designs or
build style directly, its just to give ideas of what is possible"*. So this file keeps **means**, not
models: the drawings show what was measured, none of them is an input to the AI, and
`lua/ai-grandplan.lua` refuses a composition that comes out too like any of these floors (last section).

Signs: `#` wall, `.` floor, `X` stair, `_` open to the level below, `v` ramp top, `+` door, `s` stockpile, `W` workshop,
`b` bed, `k` cabinet, `x` chest, `t` table, `c` chair, `n` statue or coffin, `a` `r` armour stand and
weapon rack, `~` water, `G` floodgate, `=` grate, `o` other furniture.

## The numbers

| | G-volcano | waterfallpyramid | Obsidian Fortress |
| --- | --- | --- | --- |
| citizens, wealth | 100, 0.68 million | 176, 3.9 million | 192, 18.3 million |
| dug or built floor tiles | 10,992 | 80,494 | 173,309 |
| of these smooth | 90% | 59% | 36% |
| engraved tiles | 5,486 | 22,376 | 65,871 |
| built floors | 123, green glass (1,407 glass tiles in all) | 3,823 | 32,010 |
| corridors: the commonest widths | 3 (1,191 tiles), 2 (436) | 1, 3, 2 | 1, 3, 2 |
| bedrooms | 111 rooms of 3x3 | 264, 3x3 to 8x8 | 316, 3x3 and up |
| doors, statues | 115, 0 | 723, 491 | 822, 297 |
| mirror symmetry of the main floors | 0.85-0.88 left-right | nearly whole, both ways | whole in the stair tower, part elsewhere |

Every main stair is a 3x3 of five stair tiles (corners and middle). It runs 50 to 54 levels on one axis.

## Eight modules, measured

**1. A round hall about a stair, 15 across, rooms round it in a square 19 across.** Four L-shaped pillars
stand 4 tiles from the middle; a way 2 wide goes round outside the hall's four corner masses; 5 rooms of 3x3 to a side
at a pitch of 4. (G-volcano z 132, the lower half.)

```
##k..#........X#X........#..k##
##b..+........#X#........+..b##
##x..#........X#X........#..x##
######..#...##...##...#..######
##k..#..#....#...#....#..#..k##
##b..+..##...........##..+..b##
##x..#..###.........###..#..x##
######..####.......####..######
##k..#..######...######..#..k##
##b..+...................+..b##
##x..#...................#..x##
#######+###+###+###+###+#######
```

**2. A meeting hall 17 across seen from above**, its middle 7 tiles a glass floor that lets the floor below be seen. Tables in one
ring at the wall and one round the middle, four ways in on the axes. (z 133)

```
####tc.........ct####
##tc....ccc....ct##
#tc....ctttc....ct#
#tc....t...t....ct#
tc..ct.....tc..ct
....ct.......tc....
```

**3. Work floor: shops at the ways, stores outside them.** Shops are 3x3 in rows of up to 5 along both long sides of a
bay, a pile 6 to 9 tiles wide between or behind; stores of 12x32 stand on the outside of the block. Shop to nearest pile:
1 to 6 steps for most shops (middle value), 9 to 15 at the furnaces. (z 128)

```
##WWW.ssssss#....#...#....#ss.WWW##
##WWW.ssssss#...##...##...#ss.WWW##
##WWW.............X#X.........WWW##
##................#X#............##
##WWW.............X#X.........WWW##
##WWW.ssssss#...##...##...#ss.WWW##
```

**4. A work hall 29 across**, one of four, 24 shops in five rows round a 5x5 shaft, ways 1 wide between the shops, one
great store 71 across wrapped round all four halls. (waterfallpyramid z 95)

```
ssssssssss##sssssss..WWW.WWW.WWW.##s
sssssssss##.......................##
sssssssss#WWW.WWW.WWW...WWW.WWW.WWW#
sssssss#.WWW.WWW.WWW...WWW.WWW.WWW.
sssssss#...........#####...........
........WWW.WWW.WWW###_#WWW.WWW.WWW
```

**5. A void that widens as it falls.** On one axis: 17 tiles across at z 102, 33 at z 101, 47 at z 100, 53 at
z 99, a hall under it at z 98. Bedrooms (1 wide, 4 deep) stand round the edge at a pitch of 2 and look into it, a
second row behind, stores and round halls 17 across outside, a way 2 wide round everything. Each level's floor is held by the rock
outside the void; nothing spans it but the ways on the axes. (z 99, the west side)

```
##..#.....#n.+.+.n#n.+....+....n_______
##..#.....####.#######..#######________
##..#.....#n.+.+.n#n.+..+.....n________
##..#.....####.#######.#######_________
##..#.....#n.+.+.n#n.+.+.....n_________
##..#.....####.#######.######__________
```

**6. Water led round a crossing.** Halls 17 across on the four axes, a crossing 15 across between them with four small pools behind
grates; the canal is 1 wide on the far side, 3 wide on the bends, and every way crosses it on uncut floor. (z 103)

```
#~~~~~~~~~~~~~~~~~##  #...........
#~##############~~~## ##..........
#~#            ##~~~## #k.........
#~#             ##~~~####.........
#~#              ##~~~###kk.......
#~#            #####~~~####kk.....
```

**7. Rooms cut to the land.** Along the open edge of a pit the homes step back by 3 tiles a pair, so that each has a
wall on the air; the same steps on five levels. (Obsidian Fortress z 178-184)

```
######k..#.#..kH_______
######b..+.+..bHHH_____
######x..#.#..x##H_____
.#########.######HHH___
..####k..+.....#..kH___
...##b..#####.+..bH____
```

**8. One room, many times.** Guild halls 9x9 on both sides of a way 3 wide, each with the same diamond of stands and racks.
(z 180)

```
##...r.a...#...#...a.r...#
##..r...a..#...#..a...r..#
##.r.....a.#...#.a.....r.#
##r.r...a.a#...#a.a...r.r#
##.........+...+.........#
```

## The means, free of any one of them

1. **Axes run through all floors.** Stair, void and halls keep their place from level to level, so a level is found without a map.
2. **One module, repeated and turned.** Few sizes; the pattern comes from where they stand.
3. **A void needs a ring.** A way first, rooms next: the void is worth as much as the doors that open on it.
4. **Stores lie round the work they serve**, and the way passes between the two.
5. **Levels have a purpose each** (work, homes, gathering), and those that share a void belong together.
6. **Spans and supports.** Width alone brings nothing down in the game: a floor falls when nothing joins it to rock. So a void is
   cut inside a floor whose edge stays whole.
7. **Symmetry carries the big floors and gives way to the land**: a river, a pit, a pipe bends a wing.
8. **Finish follows use**: halls and homes smooth and engraved, stores and mines rough.

## What the AI does with it: its own compositions

`grandplan_on` (off as shipped). Files: `lua/ai-grandplan.lua` (the draw, pure), `lua/ai-builder-grandplan.lua`
(place, rooms, voids), `lua/ai-grandplan-marks.lua` (the likeness marks), `brain/planner_grandplan.py` (when, and what the charter leans to).

- **Drawn from independent choices**: what lies at the heart (a well, terraces that narrow, a cloister, a pillared grove, a nave, nothing
  but a street), its shape, the symmetry (or none), how the ways run (nine kinds, spiral and branching among them), the shape of
  halls, how a level follows the one over it, which level holds what, how stores and shops stand, widths, room form, one stair or two.
  The charter and sliders weigh the choices, the fort's own seed draws, and the rock decides: the plan grows where most rock is whole, ways end and rooms are left out
  at caverns, water, magma, aquifers and old holes. It does not follow ore: the AI does not look through rock.
- **Refused**: anything cut off, any gap at a corner, a floor nothing holds, a void over rock, too few rooms, and any level that is
  58% or more alike with one of the 17 marked floors of the forts above, however turned or mirrored.
- **Dug as asked for.** Each ordinary new level of the fort takes the next free rooms of its kind from the plan, with the ways that lead to
  them. What the plan can't take goes where it went before.
- **Beds first, voids last**: rooms that need the least new way come first; the void's own floor is dug only when no level it touches is being dug or furnished. Once the floor and the floor under it are dug, the highest level first, from the middle out, a ring at a time, never in danger.

Pictures: `python tools/draw_grandplans.py <folder>`.
