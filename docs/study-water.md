# Water: what three hand-built forts teach, and the mist work

23 Dec 2026 (0.109 u2). Read out of the owner's saves of 2023 with `tools/study_save.py`; two of them hold water
works (called *the pyramid* and *the lake fort* here). **Only the engineering is taken.** The AI never copies
their plan: its work gets its place, height, form and size from its own fort. The recipes say what each part
does, not where he put it.

*Seen* = on the map (tiles, depths, gates, links). *Read* = concluded from it. *Wiki* = the wiki's Flow, Pressure
and Mist pages (its Pressure page was written for 0.47 and says it may be out of date). A save shows one moment:
nothing here proves a speed.

## Seven rules
1. **Water that falls free into a full drain leaves the room above it dry.** Seen: under both waterfalls the drain
   stands at 7/7 (983 of 994 units; 3567 units in the ring) while the floor over it holds a film of 1-2.
   Read: water falling on a full tile is under pressure, and goes through the full drain to its open end at once.
2. **Pressure passes no diagonal** (*wiki*). In the simulator a fall fed straight on takes 7 units a step from the river, as
   much as one tile can carry; over a corner 1.2-1.3, a sixth. Its drain took both, but the corner leaves the margin.
3. **Two gates in series, two levers.** Either holds alone: the inner one is for every day, the outer one for repairs.
4. **The drain first, the river last.** The last tile beside the water is dug when all else stands.
5. **A level is held by a lip, not by a gate.** The pyramid's tank overflows through bars one level over its brim.
6. **Down stairs, bars and grates let water by and can be walked on.** A stairwell works as a waterfall for 65 levels.
7. **A little always splashes.** 25 of 232 floor tiles by the stairwell's foot are wet, none deeper than 2.
   So "any drop is a flood" is the wrong alarm.

## The systems, as recipes
Each: parts; levels from the top (z = the level it serves); order; start / stop; what floods when a part fails.

### 1. A dammed brook as a lake over the halls (the pyramid)
- Parts: a dam of built wall, a gate on each of 3 levels in its one gap, bars on both sides, a lever each.
- Levels: the lake fills the brook's own level and the one under it. The dam stands on three.
- Order: dam, bars, gates, levers, link, then shut the gates. Stop: open all three.
- Fails: a gate lost lets the lake run off down the old bed. A breach in a hall's roof floods the hall: the whole
  lake stands on it. *Not for the AI: its worst case is the fort.*

### 2. An intake tower in the lake (the pyramid, four alike)
- Parts: 4 gates round one opening in the lake's floor, bars outside each, one lever each in a room among them.
- Levels: z+1 gates and bars; z the chamber. The water falls in, is parted by floor bars and falls on.
- A second set stands one level down: 8 gates, two on a lever. **This is the pair in series.**
- Start: the lower set, then one upper gate at a time (the flow is set by how many stand open). Stop: the upper ones.
- Fails: an upper gate stuck open is held by the lower pair, and the other way round.

### 3. The closed round: pumps, canal, cascade, ring, tank (the pyramid)
- Parts: 2 stacks of 18 screw pumps on one shaft of gears; 16 water wheels (1600 power for 640) over their own
  small channel, which 4 more pumps keep running; a clutch with a lever for each wheel house and each stack.
- Way: tank, stacks (17 levels up), a 3-wide canal, a ring 1-2 wide round the halls, open gates into the chamber,
  down over a stepped roof, a ring of floor grates, a full ring drain, four zigzag columns, a second ring, a canal, the tank.
- Pressure is broken by the free falls, by the pumps, and by the staggered columns (depths there 1-5, not 7).
- Start: fill the tank from outside, turn the wheels, engage a stack. Stop: disengage; the water runs down into the tank.
- Fails: power lost, everything drains into the tank and rests. Tank gates shut while the pumps run: the upper ring
  floods first, the hall's grates second. That is why the lip in 4 has no gate.

### 4. The overflow (the pyramid)
- Parts: 5 bars on the tank's rim, one level over its full level; small stepped basins; a channel to the map's edge,
  whose last tile is **natural rock, smoothed and carved into a fortification**. Beside it 3 gates and levers as a dump.
- Never shut. Seen at work: full to the brim, 1 deep over the rim, 1-2 deep all the way to the edge.
- Fails: gates lost empty the tank off the map. The bars blocked: the gallery above it takes the water.

### 5. Farms (both forts, dry now)
- Parts: a basin off a canal, two gates in series for each field, all outer gates on one lever, all inner on another.
- Start: open the outer, then the inner until the soil is wet, shut the inner. Then the plots.
- Fails: one gate stuck, the other holds. Both open: the field fills, and the corridor behind its door next.
- The AI has this (`plan_irrigation`), with one gate.

### 6. Wells (both)
- The pyramid: 4 wells over small pockets a level under a full, moving ring: they never run dry while the round turns.
- The lake fort: 3 wells over a still pool 2 deep (1687 units), cut off from everything that moves.
- Fails: a well over water that can rise is a hole in the floor. The pool must be open to nothing higher.

### 7. A tall pump stack on wind (the lake fort)
- Parts: 75 pumps, one a level, from a cavern lake to a hilltop lake (6826 tiles); 20 windmills: 800 power for 752.
- Fails: 48 to spare, so two mills lost stop it. It has its own drain of 4 gates on one lever.

### 8. A waterfall down the stairwell (the lake fort)
- Parts: the hilltop lake, bars, one gate, a ring round the stair's head. The water falls through the stairs themselves.
- Foot: a ring of floor bars over a full channel, a canal of about 95 tiles, a fall into the cavern lake: a drain with no end.
- Stop: the one gate. Fails: that gate stuck open can't be stopped. The canal blocked: the stair's foot floods (tried below).

### 9. Canals ruled by two master levers (the lake fort)
- Every branch has two gates in series: the first of each pair on one lever, the second on another. Two pulls shut the fort off.

## What the AI has

| Work | In code | Against the above |
| --- | --- | --- |
| Moat, magma shop, farm room | `ai-waterworks-plans` | one gate each; the dry run walks where water may go, not how deep it stands |
| Pump stack, its power | `-plans`, `-power` | 6 levels at most, by hand, then a wheel or a windmill; no overflow |
| Cistern, wells | `ai-builder-cistern*`, `ai-builder-wells*` | the corner against pressure is there; one gate |
| Running water in a hall, a drain | none | the mist work below |

By the brief none of the big works has run in a game, and this study found no run that shows otherwise.

## The simulator and its proof
`lua/ai-watersim.lua` is a small copy of the water's rules; `tools/water_bed.py` runs it on the three cases below.
Units are 1/7 tiles; "wet" on the map is 1/7 or more, foretold a mean over 0.25.

| Case | Begun | Level | Map | Foretold |
| --- | --- | --- | --- | --- |
| Stairwell and its drain | dry | drain, 65 levels down | 983 units, 139 full tiles | 981 units, 138 full |
| | | floor over it | 27 units on 25 tiles | 3 units on 3 tiles |
| Cascade, ring, columns | dry | ring drain | 3567 units, 493 full | 3550 units, 494 full |
| | | the columns, 4 levels | 133, 26, 34, 32 | 121, 22, 20, 23 |
| | | the grates over the ring | 93 units on 80 tiles | 12 units on 2 tiles |
| Tank with its overflow | full to the brim | tank | 3461 units | 3463 units |
| | | over the rim | 215 units on 199 tiles | 239 units on 476 tiles |
| Stairwell, its canal stopped | dry | floor | (dry in the game) | 206 of 232 tiles wet |

Good: which parts fill and which stay clear, and the depth of what is full. Weak: **it shows too little of the thin film**
where water splashes, because less water comes in than in his forts. The tank case proves little: it began at the answer, with a
trickle chosen by hand (with the canal at full pressure the simulator overfilled it). It gives no speeds: a step is not a tick.

## The mist work (`mist_on`, off by default)
`lua/ai-waterworks-mist.lua`, asked for by `brain/planner_mist.py`, a step at a time through the `water_work` action.

    river | plug | grate | gate A | . | gate B | feed ....... corner | shaft of stairs
                                                                     | the fall, 2-40 levels
    hall floor | openings (down stairs) | landing | openings
    one level down: the wells, dry          two down: their foot and the drain, full ..... the map's edge, carved open

- **From the site**: a whole rock wall beside a wide floor near the most dwarves; the fall from the river's level.
- **Form** by the shape of the fort's halls (its charter), then its seed: *fall* (one stream), *curtain* (2-4),
  *basin* (a shallow pool), *run* (the water led off along the hall under openings). Size by Grandeur. A court with wells is not built:
  a well needs still water, and this never stands still.
- **Parts**: 1 stone grate, 2 floodgates, 2 levers, 6 mechanisms. No pump, no power.
- **Only from a river or brook.** It would empty a pool or the cistern the dwarves drink from.
- **Order**: niche and wells; drain; edge smoothed and carved; shaft; feed up to the plug; grate; gate A, linked and opened;
  gate B (so nobody has to pass a shut gate); both shut; plug; A open with B holding; B open; two days watched; both levers tried.
- **Refused** unless the trial shows: under 13 hall tiles with a film and none deeper than 2; the drain taking 4 units a step and
  twice the inflow; the wells under 3 deep; each gate alone holding.
- **Stop**: a watcher looks every 25 ticks. Water over 2 deep or on more than 12 hall tiles, half the wells full, or a
  citizen in deep water, twice running: both gates shut at once with no dwarf (in the test 75 steps after the drain was
  blocked, 4 hall tiles with a film). What stands in the feed, some 200 units, still drips off.
- **A pull that fails** is made good: shut, held or retired, the watcher pulls again until both gates are shut, and nothing
  is opened before. The ground is asked again before every phase: a way opened beside the work holds it.
- **Switched off** it shuts both gates. A half-built one stands still.

If one part fails: *gate A or B stuck*: the other holds. *The drain blocked*: the wells fill first and the watcher shuts it
(in the trials the hall would flood after some 350-550 steps). *Both gates stuck and the drain blocked*: nothing of its own stops it, and the hall floods.
*River frozen*: the fall stops and waits. *A lever out of reach for 28 days*: held, then retired by the AI, shut.

Tried on real ground: on the pyramid's embark, with its brook, it found a place by itself: a fall of 7 levels, a feed of 100 tiles, a
drain of 24, 1.1 a step in and out, dry at 4 a step.

### The benefit
The report's row `works.mist.benefit`: passes a day with the water on and off, how many of them within a tile of real mist, how
many citizens had a waterfall thought in 28 days (and before it opened). The note in the plan says it in words.

### Still to be seen in a game
- `works.mist.trial` against the real depths: is the hall as dry as foretold?
- `benefit.on.in_mist` over 0: does the mist reach the hall's floor?
- the edge tile smoothed and carved (`phase`); the owner's forts show it can be, no AI job has done it;
- `gate_b_held` and `gate_proven` in the row; the game's speed with it on and off.
