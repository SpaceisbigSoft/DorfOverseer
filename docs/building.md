# Building and digging (Phase 3)

The AI grows the fort the way most players do: **one level at a time around a
central staircase.** It decides *what* to build (bedrooms, a dining hall,
storage, workshops) and how big; the bridge decides *where*, checks every tile,
and does the work in phases with DFHack's Quickfort.

## Who decides what

| Decision | Made by |
| --- | --- |
| Which kind of level, and how many rooms | Local planner (rules), or the strategist |
| Room size | The **Room size** trait (-50 or lower: 2x2 rooms, -50 to 50: 3x3, 50 or higher: 4x4) |
| How close together | The **Spacing** trait: the length of the new corridor from the fort to a new level (-100: 0 to 8 tiles, 0: 0 to 25, +100: 10 to 25), and at +50 or higher two tiles of rock between rooms instead of one. Each siege pulls it 15 tighter (up to 45) |
| Where it goes | The bridge, never the AI: it never sends coordinates |
| Exact layout | The bridge's layout generator (`lua/ai-layouts.lua`) |

## Where a new level goes

**This is the classic placement.** Since hallway-first floors (the next
section) it is used when the Rules tab's cycle "New levels" (`floor_layout`)
says classic, for the kinds of level that never go on a floor, and as the
fallback when no floor can take a level. Nothing in it has changed.

1. **Find the staircases:** the stair columns with the most stair tiles on the
   levels where your dwarves live. The 5 most used are tried, most used first.
2. **For each staircase, try levels it already passes through**, nearest your
   dwarves first:
   - **centred on the stairs**, if the level around them is still solid rock;
   - otherwise **beside the stairs**: a corridor leads from the stairs (first
     through your existing rooms or halls, up to 15 tiles, then through new
     rock, up to 25 tiles) to where the new level fits. The new level only
     touches your existing fort where that corridor joins it.
3. **Then levels just below the staircase's bottom** (the stairs are extended
   down), never more than 15 levels.

**With the master plan (bridge 0.32+, see `brain/masterplan.py`):** each new
level comes with a hint: its district's band of elevations, the directions to
grow in, and the main stair (the spine). A first pass tries only the band, on
the spine first, for at most 40% of the search time, and extends only the
spine, by at most 3 levels. If it finds nothing, the search above runs as
always, with its own full time, skipping what was already tried. So a plan
never stops a level that would have been built without one.

**Corridor grammar (bridge 0.33+):** the hint also says how wide the corridor
is (1 to 3 tiles; the first and last tiles stay 1 wide, as doorways) and
whether it runs straight or as a dog-leg (corridors of 4+ tiles step 2 tiles
sideways half way). The door rule: "open" puts no door where the corridor
leaves the fort, "doored" one (the fort's style decides, as before),
"fortified" one there and a second where the corridor meets the level. A wide
or jogging corridor may brush a hall or the hub (the same open space) but is
refused where it would touch a room past its door.
4. **Check every tile** of the new level and corridor, plus a 1-tile border.
   Every tile must be natural rock or soil wall (not built, not dug, not
   designated), and must not be:
   - aquifer (light or heavy)
   - water or magma (any amount)
   - part of a cavern, the magma sea, the underworld, or an adamantine vein
   - open to the sky (surface)
   - warm (heated by nearby magma)
   - inside another AI project's area

   The only exception is right where the corridor joins your fort: there the
   border may be your existing (dry, connected) rooms.

   Tiles to be dug also must not have water, magma or an aquifer **directly
   above** them. DF treats such stone as "damp" and cancels digging there
   itself.
5. **Check the staircase extension** too (each new stair tile and its 8
   neighbours, same rules).
6. The first site that passes everything is used. The search stops after about
   4 seconds; if nothing passes, nothing is dug, and the planner gets a note
   saying why.

This reads the real map, including hidden tiles, so the AI won't dig into an
aquifer or a cavern you haven't discovered yet. Quickfort itself does not check
for these.

## Hallway-first floors (layout option B)

From this version a new level is no longer a block of its own somewhere near
a stair. On each **floor** (one z-level of the fort) a **3-wide main hall**
runs out from the central stair; the new level is cut into its rooms (or its
one hall) and each goes into the next free place along that main hall,
opening onto it. The level that needs more hall digs it. This is the default,
for new and running forts alike. The Rules tab's cycle "New levels" (settings
key `floor_layout`, `hallway` or `classic`; see [controls.md](controls.md))
switches it off: at `classic` every level is placed as "Where a new level
goes" describes, exactly as in 0.105.54.

The AI still sends only *what* to build, one `start_project` as before, never
coordinates. The planner adds a hint (`floor`): which floors to try, the
district, and the numbers the sliders give (the table below). The bridge
finds the place, checks every tile and digs.

The words:

| Word | Meaning |
| --- | --- |
| level | one project, as before (bedrooms, workshops, a dining hall...) |
| floor | one z-level of the fort with its main hall |
| run | one straight stretch of main hall |
| slot | one room's (or one block's) place on one side of a run |
| unit | one room, or one hall block, cut out of a level's layout |

### The hall

- **From the stair.** The central stair is the master plan's main stair (or
  the district's own stairwell when it has one), else the most used stair;
  three stairs at most are tried. Round the stair tile is a 3x3 hub: dug with
  the first project on that floor when it is rock, or found already open. A
  second stairwell has floors and halls of its own.
- **Direction.** Before anything is placed the floor is measured: from the
  hub, how many hall columns each way are untouched rock (or the fort's own
  open floor) and clear of every standing level. A hall is begun only in a
  direction with at least 10 free columns. Among those, the district's newest
  wing comes first, then the district's own directions from the master plan,
  then the others, the longest free run first.
- **3 wide, always.** A fortified fort (Fortification 70+) starts each hall at
  the stair with a neck 1 wide and 1 long, with a door, as its corridors have
  today.
- **It is lengthened** when a slot needs more hall: the project that owns the
  slot digs the missing columns (and one more, so the last room is not at a
  dead end; none for an urgent level or a tight fort), up to the longest
  straight run the sliders allow.
- **It turns** when the run is at that length, or the next columns cannot be
  dug: a new run leaves the old one's end at a right angle. Grid forts
  alternate left and right, ring forts always turn the same way and so spiral
  round the stair, branching forts fork both ways. A grand fort digs a 5x5
  square at the turn, statues on its corners.
- **More arms.** A second, third or fourth hall leaves the stair's hub in the
  next direction: 1 hall for a deep fort, 2 for a balanced one, up to 4 for a
  wide one.
- **It ends** at its last room, or at a grand hall that closes it (a great
  hall or grand temple on the hall's axis, when Grandeur allows).
- **Old corridors.** A hall tile that is already the fort's own open floor
  (dry, walkable from the stair, no room, building or zone on it) is kept as
  it is and counts as hall. So the hall takes over an old storage or workshops
  level's 3-wide corridor as its first stretch and goes on from its end. A
  2-wide old corridor with rooms on it is never widened: that direction is
  simply not used.

There is no separate project for the hall and no action that digs one. The
hall's tiles belong to the level that needed them; they are listed first and
carry a higher dig priority than the rooms (3 against 4; 1 against 2 for an
urgent level), so the miners open the hall first.

### Slots

A slot is as wide and as deep as the unit put in it. Between the hall and the
room is one row of rock, the wall row, which holds only the room's door or
opening. Rooms sit on both sides of the hall, facing each other, with at
least one tile of rock between two rooms on the same side. A room never
touches anything open but its own hall.

A worked example. The stair `S` is at x = 0, y = 0 and one hall runs east.
First `bedrooms` with 4 rooms of 3x3: two north and two south, their doors on
the wall rows, the hall dug to column 11. Then `workshops` with a Masons'
shop: its stone pile room and the shop, kept together on the north side, each
with a 3-wide opening; the hall is lengthened to column 24. The second
project digs only the 39 new hall tiles and its two rooms; nothing of the
first is touched.

```
      x=321012345678901234567890123456
y= -7   ################sssss#.....###
y= -6   ################sssss#.WWW.###
y= -5   #######f.b#f.b##sssss#.WWW.###      # rock      . dug floor     S the central stair
y= -4   #######h..#h..##sssss#.WWW.###      D door      + opening (3 wide)
y= -3   #######...#...##sssss#.....###      b bed  f cabinet  h chest
y= -2   ########D###D####+++###+++####      s the Masons' stone pile     W the Masons' shop
y= -1   ##..........................##
y=  0   ##.S........................##   <- the 3-wide main hall, columns x = 2 .. 24
y=  1   ##..........................##
y=  2   ########D###D#################
y=  3   #######...#...################
y=  4   #######h..#h..################
y=  5   #######f.b#f.b################
```

### How each kind of level sits on a floor

| Kind | On a floor as | Notes |
| --- | --- | --- |
| bedrooms | a row of rooms, one slot each, both sides | doors on the hall's wall row; a dormitory is one block |
| suites | a row of rooms (bedroom and office pairs) | near the stair |
| jail | a row of cells | at the far end |
| storage | a row of stockpile rooms, 3-wide openings | near the stair, for the hauling |
| workshops | rows of 5x5 shop rooms, each shop with its own pile room(s) right beside it; 3-wide openings | by industry group; see below |
| dining, tavern, temple, library, garden | one block, opening 3 wide (1 wide with a door when the fort doors its levels) | a grand one may close the hall's end |
| memorial, hospital, barracks, archery, tombs | one block, 1-wide entry | a hospital is never within 6 tiles of the stair |

A block hangs off the main hall at a right angle and is entered where the
kind's own layout has its entry. It is today's layout with the hub cut off,
so every hall shape, motif, cloister and armoury alcove works unchanged.

**These kinds stay classic**, placed by "Where a new level goes" or their own
modules, unchanged:

- farms (they follow the soil);
- landmark levels and multi-storey openings (a floor treats their boxes as
  taken);
- wells, the cistern, galleries, ways in, stairwells, the cavern crossing and
  the deep depot;
- the surface works: the keep, surface hall, gate wings, gatehouse, garden
  court and pastures;
- levels sent to the fields (the customs `field_hall` and `field_kitchens`)
  and any level a rule keeps in its own place.

### Workshops with their pile rooms

A workshops request becomes a row along the hall, each shop beside its own
pile rooms. A shop and its piles are the unit that stays together; the whole
level need not: when one side of the run is full, the next shop (with its
piles) goes on across the hall, then onto the next run or arm of the floor.

- **Pile rooms that fit.** A shop keeps only the pile rooms that fit beside it
  on one side of a full-length run (the run less its lead, the columns kept
  ahead and a doored neck). The grammar always leaves room on a side for a
  shop and one pile room: on a short run the lead gives way first, then the
  columns kept ahead, then the gap, and the pile room is no wider than what is
  left. So the Hermit hold's mason gets his stone pile, not a second one.

- **A pile room for each material its shops use**, right beside the shops,
  unless that industry's stretch of hall already has one: stone for the
  mason, crafts and smelter, wood for the carpenter, bowyer and wood furnace,
  bars for the forge, food for the kitchen and still, and cloth, thread and
  leather.
- **Then an output pile**, if the budget allows (1 pile room a request, 2
  with high Reserves): furniture after the mason and carpenter, bars after
  the smelter, goods after the craftsdwarf and clothier, food after the
  kitchen and still.
- **By industry group.** Shops of one group (smithing, crafts, food, cloth,
  soap) go next to that group's last slot on the floor, so each grows as its
  own stretch of hall.
- **Linked at once.** When the project finishes, each pile is booked as its
  shop's feeder. For the shops that take one material (mason, carpenter, wood
  furnace, leatherworks, loom, clothier) the pile is linked to the shop, if
  the Rules switch `link_feeders` allows and links are on. (0.109) They are off
  (`LINKS_ON` in `ai-pile-links`, `feeder_links_on` in the config): a workshop
  takes the nearest material by itself, a link only forbids it
  the rest. The planner takes the AI's old links off, one a cycle.
- The pile is within 4 tiles of its shop, so the old "place a feeder pile"
  rule sees it and asks for no second one.
- **A free room in a standing workshops level is still used first** (nothing
  is dug); only growth goes to the floor.

### Which floor a level goes to

The master plan gives every kind a district, a role and a place along the
hall. A district keeps its band of elevations; its levels are dealt to its
roles, nearest the band's target first, and a full floor passes its role to
the next level in the band.

| Kind | District | Role (floor) | Along the hall |
| --- | --- | --- | --- |
| dining, suites | homes | common | near the stair |
| tavern | homes | common | middle |
| hospital | homes | common | far end |
| bedrooms (and dormitories) | homes | sleeping | anywhere, from the stair outward |
| temple | halls | worship | far end (the axis, when grand) |
| library, garden | halls | worship | middle |
| memorial | halls | worship | far end |
| tombs | halls | crypt | far end |
| storage | storage | stores | near the stair |
| workshops: crafts, cloth, soap | industry | crafts | middle, by group |
| workshops: smithing | industry | forges | middle |
| workshops: food | industry | kitchens | middle |
| barracks | defence (halls when the plan has no defence district) | guard | near the stair |
| archery, jail | defence (halls when none) | guard | far end |

A level whose place a custom or the Deep mine already fixed (cells, the deep
hall, the market gate, the gate barracks, the band under the cavern crossing)
gets its floors from that band and stair. Before the fort has a master plan,
the bridge puts the level on a floor near the dwarves.

### Which slider does what on a floor

| Slider | On a floor |
| --- | --- |
| Spacing | the rock between two rooms (1 tile; 2 at +50, 3 at +100); the extra rock between two different kinds of room (none at -50 or lower, then 1, 3, 5); the bare hall between the stair and the first room (0, 2, 4, 6). At +150 rooms go on one side only. A tight fort's rooms start at the stair and touch wall to wall; a spread-out fort's stand in separate blocks along a long hall |
| Room size | the rooms themselves, as before (bedrooms 2x2, 3x3 or 4x4; storage rooms 5 or 7); the workshops' pile rooms (5 wide, 7 at +50); the straight run, 15% longer for each step up (+50, +100), shorter for each step down |
| Depth | deep (40+): one role a floor, 1 hall, runs of 20 columns (14 at 100+): a tall, narrow fort. Balanced: 2 halls, runs of 30. Wide (-40 or lower): every district on the heart's floors, each on its own arm, up to 4 halls, runs of 44 (60 at -100): one great floor |
| Grandeur | 40+: a grand hall may close a hall's end. 60+: a 5x5 square with statues where a hall turns |
| Fortification | 50+: runs 0.6 as long, so the hall turns sooner. 70+: the doored neck at the stair |
| Reserves | 50+: a second pile room with a workshops request |

The layout pattern and the design language act too. The pattern (grid, rings,
branching, stacked) picks how a full floor grows. The language's symmetry
balances the arms and lines rooms up, its aspect stretches or shortens runs,
and its pillar rhythm (3 to 6) becomes the room rhythm: after that many rooms
on a side, one more column of rock. Each fort's own seed picks how far the
two sides are staggered (0, 2 or 3 columns) and each room's mirror. Presets
change sliders and Rules only, so they shift floors through the lines above;
no preset turns hallways off.

### Old levels

Nothing of an old level is moved or dug again. On each placement the bridge
gathers, from the saved project records, the boxes of every project on that
z-level that is not the floor's own, and no slot or hall may meet them.
Whatever else is open there (your own rooms, a mined vein) is caught by the
tile check, which accepts only untouched rock.

On the same z-level as an old level, the floor uses the same stair and hub.
Its hall leaves the hub in a direction the old level does not fill, or takes
over the old level's 3-wide corridor and goes on past its end; the first
slots start past the old level's box. Where an old level leaves no direction
free, that level has no hall: it is marked, stays classic, and the next floor
in the list is tried. In the six running forts that is 3 to 5 levels each, so
their new floors will mostly be fresh levels or the free sides of used ones.

### The checks, and the fallback

Every tile the hall or a room would dig, and its border, goes through the
same check as in "Where a new level goes": water, magma, aquifer, damp stone
above, a cavern, open sky, warm stone, the map's edge, adamantine's
neighbours and any tile no longer untouched rock all refuse the place. A
refused slot is tried further along; a hall that cannot go on turns; a floor
with nowhere left is marked full for that district and the next floor in the
list is tried. A level that would not fit even an empty run of the floor's
grammar answers `no room (too big for a run)` and marks nothing: the floor is
not full, the level is only too big for it. Nothing is designated until the
whole request has a place.

Inside one `start_project`, in this order:

1. a free room in a standing workshops level (workshops only);
2. the floors: a few of them at most, for at most 1.5 seconds;
3. **the fallback**: the whole classic placement of "Where a new level goes",
   with its own time.

So a floor never stops a level that would have been built without one. The
answer then says `not_on_floor` and why, the count of fallbacks goes up in
the report's `floors` section, and the planner says so in its notes for 3
days. A floor marked full for a district is offered again after 28 days (a
vein mined out, a project cancelled). An error inside the floor code is a
fallback too, never a refusal of the level.

### After the place is found

Furnishing, finishing, engraving and cancelling work as before (Phases,
below). The level's style smooths its own rooms and its own stretch of hall;
a grand level engraves that stretch. The hall is painted as high traffic.
A cancelled level's slots stay taken: a half-dug room is never dug over.

A floor project only digs. It builds no wall, floor or hatch, and its only
doors are ordinary unlocked ones. Every tile it digs is reached from tiles
nearer the stair: the hub, then the hall outward, then each room through its
opening. So no dwarf is walled in.

## Phases

| Phase | What happens | Moves on when |
| --- | --- | --- |
| `dig` | rooms, corridors and stairs are designated | every tile is dug out |
| `furnish` | doors, beds, tables, workshops, stockpiles, room zones; smoothing designated | everything placed is built (a storage level, with only stockpiles, finishes at once) |
| `decorate` | (only if the style engraves) waits for the smoothing, read from the tiles (0.109.2: DF clears a mark once it has made the job); no longer takes a building slot | every tile of its rock is smooth, then the halls are engraved; after 60 days what is smooth is engraved and the rest waited for, three times at most |
| `done` | nothing more to do | |

Furniture is placed through DFHack's **buildingplan**, so missing beds or doors
don't make the plan vanish: the buildings wait for materials, and the planner
orders what's missing. The planner turns buildingplan on if it's off.

## Level types

Each is built around a 3x3 hub: centred on the staircase, or at the end of a
corridor from it. The descriptions below are of a level as drawn; since 0.33
each level gets a seeded orientation (as drawn, mirrored east-west, turned so
"east" becomes south, or a quarter turn) and its pillars a seeded rhythm
(every 3 to 6 tiles), so two levels of the same kind needn't look alike.

- **bedrooms**: two corridors (east and west) with rooms on both sides. Each
  room has a door, a bed, and (3x3 or larger) a cabinet and a chest, plus a
  bedroom zone. Up to 32 rooms per level.
- **dining**: a hall east of the hub with tables and chairs and a dining zone.
- **storage**: stockpile rooms for food, stone, wood, furniture, bars and
  blocks, finished goods.
- **workshops**: a corridor of 5x5 rooms, one workshop in each (only the
  workshops the fort is missing).
- **farms** (too few farm tiles and no free soil floor): 5x3 farm plots on
  dug soil; see Farm plots below.
- **hospital** (a fort of 20+ without one): beds along both walls, a table and
  chests for supplies, and a hospital zone. More beds with higher Welfare.
- **tombs** (fewer free tombs than needed): coffins along both walls, each in
  its own tomb zone.
- **tavern** (15+ citizens, no tavern): tables with chairs, chests, a tavern zone.
- **library** (40+ citizens, no library): bookcases, reading tables, a library zone.
- **barracks** (Militarism 50+, no barracks yet): beds with an armor stand
  beside each, weapon racks, and a barracks zone; assign squads to it in game.
- **temple** and **memorial** halls come from the fort's culture; see
  [culture.md](culture.md).

The planner builds, in order of need: bedrooms, a dining hall, basic
workshops, tombs, storage, a hospital, a tavern, a library, barracks,
memorials, a temple. A workshop a strange mood needs comes first of all.

## Limits

- At most **2 unfinished projects** at a time, and the planner starts at most
  one every 5 in-game days.
- Projects only ever dig rock; they never channel, remove floors, or dig up.
- The AI can cancel only its own projects, and only while they're being dug.
  Cancelling removes the dig designations on the project's own tiles (anything
  you designated on those same tiles goes too); dug tiles stay dug, and stairs
  are never removed.
- If designating fails part-way, everything that call designated is taken back.
- Each project saves the exact cells it designated, so later versions of the
  layouts never change what an existing project thinks it dug.
- If the game cancels some designations anyway (for example damp stone found
  while digging): when at most 1 tile in 5 is affected, the level is furnished as
  dug, with those spots left as rock; otherwise the level is cancelled and built
  elsewhere (a memorial hall stays owed).
- If Quickfort is set to marker (blueprint) mode, designations are made but
  dwarves won't dig them; the planner notes this instead of waiting forever.
- Dry run, autopilot and the STOP file work exactly as for everything else.

## Culture

Each new level is built in the fort's style: hall shapes, smoothing and
engraving, statues, doors, signature stone, plus temple and memorial levels.
See [culture.md](culture.md).

## Farm plots

The AI lays out farm plots itself (the planner decides how many tiles; see
[local-planner.md](local-planner.md)). Crops need soil, or stone that water
has muddied.

1. **Existing floor first.** On the levels where most dwarves are, within 20
   tiles of them, it looks for free floor that is soil or muddy and:
   - inside (not open to the sky), not in a cavern, no water or magma on it
   - walkable from where the dwarves are
   - not under a building, stockpile or zone (a soil-floored bedroom or
     dining hall stays what it is), not designated, not in an AI project
   Plots are rectangles from 2x2 to 6x6 (never a 1-wide corridor), no bigger
   than what's still wanted. Each plot is checked with a Quickfort dry run
   first, then placed. No digging, no materials needed.
2. **Then a farm level.** If that isn't enough, and a project slot is free,
   it digs a **farms** level like any other (same site search and safety
   checks), with one more rule: every tile under a plot must be natural
   soil. The level is a field east of the hub with 5x3 plots in two rows
   either side of a walkway, up to 12 plots. It is not smoothed (soil can't
   be). Plots are placed when it is furnished.

DFHack's `autofarm` is switched on once there are plots, so they get crops.

## Wells

With no well, the AI makes one itself. It looks on the levels where most
dwarves are, within 20 tiles of them, for a **natural floor** (built floors
can't be channelled) that is inside, walkable from the dwarves, free (no
building; no zone except a dining or meeting hall, where a well is welcome),
with a **straight open drop to clean water** under it, at most 30 levels:

- water at least 3/7 deep, or any water over a full 7/7 tile
- never in a cavern (the hole would let cavern creatures in), never magma,
  stagnant or salt water, never open to the sky
- never water that fills the space right under the floor: it may be under
  pressure and would flood up through the hole

It prefers a dining or meeting hall, then the middle of the fort on the
busiest level. The spot is channelled (a one-tile project, using a project
slot), and once the hole is dug the well is placed through buildingplan. It
needs a block, a bucket, a mechanism (the AI orders these) and a rope or
chain, which the AI can't order: after 3 days of waiting, Needs you says so.
If the game won't place the well over the hole, the project ends and Needs
you says why; the AI doesn't dig a second hole. Nowhere suitable: Needs you,
with the reasons it found (for example, the only water is in a cavern).

**Far water (0.105.3).** Hammerstirred (2 Nov) had no well in either fort:
its water was all further off than the AI looked. Three paths now reach
further, each still bounded and with the same safety checks:

- *Cavern well by a gallery.* When no fort floor stands over the cavern lake,
  the AI digs a one-tile gallery (up to `cavern_well_gallery` = 80 tiles) on a
  fort level, through solid rock only (no aquifer, water, warm stone or open
  space beside it, rock under it, a wall or floor over it), out to a column
  over the lake round the survey's nearest cavern water; then the usual shaft,
  the stair column beside it and the shaft gate. Nothing moves water. Set it
  to 0 to switch galleries off.
- *The breach (0.105.4 review).* Every cavern well (gallery or not) is dug
  down to the level above the cavern and stops there: the shaft's last level
  and the stair step beside it stay undug until the gate's lever stands and a
  hatch cover and 2 mechanisms are in store. Only then is that level dug, and
  the hatch goes on the opening straight after. A cavern no dwarf has found
  yet is opened only when the Rules tab's "Cavern well into an unfound
  cavern" is "Always", or, at "AI decides" (the default), when the AI
  decides the fort is short of water and has armed soldiers for what comes
  out (never at "Never"): the
  first breach brings cavern creatures and forgotten beasts. The cavern and gallery searches take at most 1.5 s of
  the game's time, and a "no spot" answer is kept until the next water survey
  (or 28 days).
- *Cistern tunnel.* The cistern's tunnel to still water may be up to
  `cistern_tunnel_max` = 70 tiles (30 before); a stagnant pool is still taken
  when it is the only source (it scores worse than fresh water).
- *Shore well.* A pond up to `well_shore_reach` = 60 tiles from a surface gate
  (40 before) gets a well on its bank, searched only round the survey's
  nearest surface water (the 3 nearest ponds at most, one time limit for all).

Each refusal says how far the water was, so the log shows what limited it.

(0.105.38) **The whole map.** The water survey reads every x and y, from
the surface down to the magma sea's top, a slice of blocks a call (0.15 s
at most), and lists every body it finds (river, brook, lake, pond, pool,
sea, cavern, aquifer, magma by kind: pipe, volcano, a cavern's pool, the
sea) with its nearest tile, its highest tile, and a reach estimate: the
length of a dig from the fort's middle through safe rock, or why there is
none (`opens_cavern`, `aquifer`). The keys above stay the near reach, tried
first as before; when nothing near will do, each work weighs the far bodies
by the dig's length (cheapest first; a magma pipe before the magma sea):
a water wheel's long axle run, a farm room's
long tunnel, a cistern tunnel out to a far pool, a well on a far bank the
dwarves can walk to, a magma workshop over a far pipe (a tunnel joins its
stair to the fort). Every safety rule holds along the whole length (no
cavern, aquifer or magma on the way; the floodgate at the source's end; the
dry run, walked again before each segment of a long dig, and the next
segment's own rock checked again; no dug tile with an aquifer or other
liquid beside or over it). The survey's reach estimate only sorts the
bodies: the planned dig itself is walked. A way that opens a cavern only
with the cavern switch's leave (Never / Always / AI decides: for magma, only
when no other way to magma is left). The moat keeps to a near river (its
feed is 40 tiles at most); magma deeper than a stair reaches (60 levels) is
left out, and a refused magma workshop is tried again a season on.
- `mist_on` = false: river water let fall beside a hall, for the dwarves who pass
  (0.109; docs/study-water.md).
- `water_far_reach` = -1: a far source this many tiles off at most (-1:
  the map's width; 0: far sources off).
- `water_job_max` = 600: tiles a far work digs and builds in all at most
  (0: no far work).
- `water_dig_segment` = 40: a long dig designated this many tiles a step.

## Pastures

Grazers eat living grass (dead grass doesn't feed them; eaten grass grows
back). Each animal needs about 20000 / its GRAZER value tiles of grass, DF's
own rule of thumb: a cow about 38, a horse 33, a llama 16, a sheep or goat 6.

- **Existing pastures first.** Waiting grazers go into the pasture with the
  most room left (its area minus what the animals already in it need), big
  animals first, and only where they fit.
- **Then a new pasture.** If no pasture has room, the AI makes one on living
  grass near the fort's surface entrances (or the top of the main staircase,
  before the entrances are mapped), within 40 tiles and 2 levels: free grass
  the dwarves can walk to, no water, building or zone, and never within 3
  tiles of an entrance (that's where its gate goes). Nearest grass first, in
  rectangles from 3x3 to 15x15, up to 4 of them. It is sized for the waiting
  herd, +25%, and more at a higher Husbandry (x2 at +100: room for the herd
  to grow). The zones are named "AI pasture", and the waiting animals go in
  straight away.
- Nowhere: Needs you, with the reason. The Rules tab's "Put grazing animals
  in a pasture" switch turns all of this off.

## The trade depot inside (0.109)

Most forts move their depot behind a gate (`brain/planner_depot.py`,
`lua/ai-feat-depot.lua`; switch `depot_on`, place `depot_where` auto, inside or
outside). The first depot still goes up outside in the first summer. From 20
dwarves, in quiet times, one step a call:

1. **Road and hall.** The deep depot's search (`ai-builder-deepdepot`): a
   3-wide way to the map's edge, ramps down 1-3 levels, a 9x9 hall; and rock
   for a passage from the hall to the fort, or no road is dug.
2. **Gate.** A raising bridge 3 wide across the road before the hall, its lever
   where the dwarves are, linked. Lowered, wagons roll over it.
3. **Raised once**, with nobody in the hall, no caravan and no danger near. Not
   seen to rise: nothing more is dug.
4. **Passage and door**, behind the raised bridge: dug from the fort to one tile
   short of the hall, a door in it, and only then that last tile. The passage
   never touches the road before the gate.
5. **Scan.** The gates must list the road as an entrance that this bridge
   closes; only then is it lowered. From here every gate, siege, alarm and
   werebeast rule works it as any entrance, and it is the fort's second way to
   the surface (that rule waits while it is dug, 84 days at most).
6. **The depot outside goes** once the wagons are proven (the game's
   `accessible`; a wagon that unloaded with the way still clear; or our wagon
   check clear for a year, 28 days where the game's flag can't be read), a
   caravan has traded at the one inside (0.119; or 168 days after it was joined) and none is about. Should one
   come while the order stands, the order is called off. With several depots outside none is taken down.

A guard looks every 100 ticks, with or without the brain: when the bridge, its
lever or the link is lost, or the gates don't know the bridge yet, the passage's
door is locked at once.

In an alarm the bridge goes up when any gate would. Merchants in the hall wait
it out there; those outside go home. A caravan's wagon on the bridge holds the
raise for a look, but not with an enemy within 60 tiles. Traps go in the passage
only. If the bridge is lost the passage's door is the gate until it is rebuilt.

It stays outside for an open merchant fort (Trade and Outsiders 60+,
Fortification and Caution under 40) and a hidden hold, unless the charter's
danger is `hides` or `holds`.

## Not yet

- Grand design above ground: towers, second storeys, surface houses, a walled
  town (left to the future AI agent; the keeper's fixed pieces are below)

## Since 0.98: the plan keeps acting, set pieces, the weighted ladder

- **The weighted ladder.** After the levels a fort needs to live (workshops, storage, bedrooms, dining, tombs, hospital), every optional level whose time has come is scored (`planner.ladder_score`): its old place (jail 9.5, suites 9, tavern 8.5, library 8, barracks 7.5, archery 7, memorial 6.5, temple 6, garden 5.5, great hall 5), plus the sliders that care for it (Militarism +100 adds 2.5 to barracks, Piety +100 adds 3 to the temple, Grandeur +100 adds 2.5 to the great hall ...), plus 2 when dwarves are distracted by the need it meets, plus half the fort's own leanings on those sliders as a tie-breaker. Neutral sliders keep the old order. The notes show the top four scores.
- **Set pieces.** The plan's places kept for a great hall, a temple and memorials are filled by those levels (and shown as built). The great hall is a dining hall of up to 90 tables among the halls, raised in good times once the fort has 60 dwarves and a first dining hall. The inner keep's place (Last Stand) has no builder yet.
- **The plan keeps acting.** A new era's wings take their direction from the layout the engine picks today (and say so when it changed), and a deep fort (Depth +40) reaches each district a level deeper. New levels' corridors follow today's Grandeur, Spacing and Fortification, not the founding ones.

## Construction (0.105.30)

Until 0.105.29 the only constructions the AI placed were bedroom wall repairs
(`repair_rooms`); the keep was refused 130+ times in C and F for want of open
ground, and the gates are hatches over stairs. 0.105.30 adds a fixed,
small vocabulary. Every piece goes through quickfort `build` mode and waits on
buildingplan; finished constructions are map tiles and cost no FPS, so at most
about 100 planned tiles stand at once (one stage at a time).

- **Surface hall** (`lua/ai-builder-halls.lua`, brain `planner_construct._hall_rule`).
  One per fort, a 9x7 footprint with a 7x5 dining interior. `field_hall` by the
  surface farms (Garden fort), `market_hall` 6-15 tiles from the depot and off
  the wagon road (Merchant city). The site is flat open ground under the sky,
  no zone, building or liquid within 2, no channel within 2 (cave-ins), clear
  of every way in and within 30 tiles of one. Stages: `clearing` (fell trees),
  `walls` (a ring, one door toward the way in, glass windows on the long sides
  with Grandeur 40+), `floor` (block floor on soil, Craftsmanship 40+), `roof`
  (z+1 over the interior and windows, with a corner stair while `ROOF_STAIR`),
  `furnish` (3 tables, 3 chairs, a statue with Grandeur 40+), `zone` (a dining
  hall zone), `done`. It waits while the keep is between `clearing` and `roof`,
  but goes ahead when the keep has failed 3 times.
- **The keep** counts blocks first in its material check, and gets a `stair`
  stage before `roof` if its roof jobs turn out to be unreachable.
- **Gate wings** (`ai-gates.lua plan_wings`/`build_wings`, brain
  `planner_gates._wings_rule`): War-hold, once a gatehouse stands. The arms are
  added to the gate's pieces, so removing the gate takes them down.
- **Soil floors** (`ai-builder-rooms.lua floor_soil_rooms`, the project step
  `floor` after `finish`): soil and sand can't be smoothed, so finished halls
  on soil get block floors, at most 60 tiles a call, never under a building,
  stair, door or farm plot.
- **Sealed cavern openings** (gate style `sealed`): the Hermit hold walls small
  cavern openings instead of locking doors on them.
- **Blocks** (`planner_construct._construction_blocks_rule`): the sum of what
  the open pieces still need, plus 10%, ordered as `stone_blocks` (up to 10
  jobs) when the masons have usable stone; the idle-hands cap of 500 does not
  apply.
- **The shelter** leaves out roofed surface tiles (inside but not
  subterranean), so civilians never shelter in a hall outside the gate.

**Reporting.** `lua/ai-constructions.lua survey()` counts finished
constructions by shape, by item (blocks, boulder, log, bar), above and below
ground, the roofed surface tiles, the planned ones waiting, and the AI's own by
registry. It is the report section `constructions` (cached 3 days) and part of
the census. The digest shows it as one line:
`BUILT 40 walls, 70 floors (80% blocks), 60 above ground; 12 waiting | roofed surface 35 | keep roof (9 left), field hall walls (20 left)`.

**Scorecard** (`brain/scorecard.py`, measure keys in brackets):

| Slider | Line | Should win | Should lose |
| --- | --- | --- | --- |
| Surface | constructed tiles above ground (`built_up`) | Garden, Merchant | Deep mine, Hermit |
| Surface | roofed surface tiles (`roofed_up`) | Garden, Merchant | Deep mine, Hermit |
| Fortification | gate walls and wings (`gate_walls`) | War-hold | |
| Fortification | cavern openings walled (`cavern_walls`) | Hermit | |
| Craftsmanship | constructions of blocks, % (`block_pct`) | Merchant, Monastery | |
| Grandeur | soil floors finished (`soil_floors`) | Garden, Monastery | War-hold |

A report without the `constructions` section (an older bridge) reads "no data"
on these lines, not 0. `soil_floors` comes from the survey's `ai.soil_floors`
when it has one, else from the tiles the journal's `floor_rooms` placed.

**Left out on purpose:** towers and spires (no preset has both Verticality and
Surface), roofed gatehouses (the gate finds its lid hatch by the open sky),
surface cottages (dwarves would sleep outside the gate), rebuilding rough rock
walls in blocks, the Merchant's surface tavern (phase 2), second storeys.
