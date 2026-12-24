# Magma works: what two real forts show, and what the AI does with it

Sources: the maps of two forts the owner built by hand, read out of his saves (tools/study_forts.py): G-volcano (12 magma shops on one gate) and Obsidian Fortress (canals, basins, casting, traps, a pump stack). He asked on 23 Dec 2026 that the AI does **not** copy his designs. So this page keeps the engineering; the coordinates are evidence, never a tile plan. "Map" is what the tiles, buildings and links show; "reading" is an inference from them.

## What the maps show

| Question | G-volcano (map) | Obsidian Fortress (map) |
|---|---|---|
| Source | the volcano's pipe, tapped from the side at z 128, 4 levels under its top | the pipe, tapped at z 23, 113, 123, 174-176; it stands to z 176 |
| Gate | 1 iron floodgate, on the tile next to the breach | an obsidian or iron floodgate; 1 tile from the breach at z 113 and 123, 11 tiles from it under the shops |
| Channel | 1 wide, 1 level deep, some 60 tiles to the first shop | 1 wide to shops; 3 wide and 2-3 levels deep over distance |
| Shops | 12 over 123 basin tiles | 27 over 142 basin tiles, 10 more at z 24 |
| Hole | one corner tile of each shop | one corner tile (27 shops), a whole edge (10) |
| Filled | 684/861, every tile 5 or 6 deep | 816/994, every tile 5 or 6 deep |
| Gate now | shut | shut |

- **Materials.** Every gate, bridge, door and pump that touches magma (62 in the two forts) is of iron or obsidian. His zinc gates all stand on water, never on magma.
- **The breach** is one tile, and it meets the pipe diagonally in all four taps looked at. Magma goes diagonally, so that is enough. In G-volcano it is a ramp.
- **Order of work.** The maps cannot prove it. In G-volcano the gate has a lower building number than every shop over the basin, so it came first (reading). Its lever is gone; number 110, next to the gate's, is missing.
- **A full basin is kept behind a shut gate.** All the shop basins stand full with their gates shut: the shops use no magma up.

## Recipes, by function

### 1. Magma under workshops
**Parts:** 1 floodgate, 1 lever, 2 mechanisms for the link and 1 for the lever. The gate and the mechanism inside it must be magma-safe. The shops themselves need no safe stone.

**Function plan** (side view; the hall's shape is free):
```
level L+1   hall floor . . [shop: its middle on solid floor, ONE outer tile over a hole]
level L     magma | breach | gate | channel ... basin tiles under the holes     (rock all round and under)
```
**Order:** hall, holes (each leaves a ramp, the miners' way down), channel outward from the holes, gate, lever, link. Pull: seen open. Pull: seen shut. Everyone out. Breach. Watch the shut gate. Open. Wait for 4/7 under every hole. Shops. Shut.

**Overflow:** magma has no pressure unless pumped, so it never climbs from L to the hall. A channel on the pipe's level cannot overflow; only a side or a floor that is open can leak.

### 2. A long canal
Three wide and two or three levels deep, it carries far more than one tile does. Each level needs its own gate, all on one lever (lever 7107 works four gates, 7015 two). Several works hang on the canal, each behind a gate of its own, so one can be emptied or changed alone.

### 3. A trap on a way in
A basin filled to 7/7 (1027 tiles, z 111) lies under two iron bridges that are the floor of the hall above; one lever, outside the hall, works both. Its feeding gate has a lever beside it and is shut. Reading: the bridges are drawn, whatever stands on them falls in, and they are put back. The magma is never let out, so nothing has to be drained.

### 4. Casting obsidian
A hall of 35 by 22 tiles, two levels high. Water comes from a ring channel on the upper level through two zinc gates on one lever; magma from a pumped tank through one iron gate on another lever; the dwarves' way in is shut by two iron gates, one a level, on a third. Reading of the cycle: way in shut, water in, water gate shut, magma in on top, magma gate shut, cooled, way in opened, mined out. The hall is dry now, so depths and times are not known.

### 5. Lifting magma
A stack of 21 obsidian screw pumps, z 175 to 195, turned by windmills. It is fed through three gates side by side on one lever. Pumped magma has pressure: here, and only here, overflow is a danger.

## Failure cases and what holds them

| Failure | What holds it |
|---|---|
| Gate melts or jams | magma-safe gate and mechanism, checked after building |
| Lever not linked, or out of reach | the gate seen open and then shut by its lever, before the breach |
| Magma round the gate by a corner | only the breach may have magma among its 8 neighbours; past the gate nothing touches the breach |
| Leak into an old room | rock on all 8 sides of the channel and under it; the flow simulated on the real tiles |
| A miner burnt | nobody in the channel at the breach or at the opening |
| Shop with too little magma | 4/7 under the shallowest hole |
| Dig orders lost on warm stone | tiles neither dug nor designated are designated again |
| Magma on the hall's floor | gate shut at once, work held |
| Beasts out of the pipe | the holes are open only from the breach until the shops stand. **Not solved** beyond that |

## The AI's old magma workshop on these maps
Run with the player's works filled back to rock (`tools/magma_dry.py`), no game:

- **G-volcano: refused.** "the volcano magma: a deep feature (a pipe or the sea) on the way".
- **Obsidian Fortress: refused.** "no solid rock between the magma and a workshop site within reach".

The faults behind it:

1. The survey (`ai-water.lua` reach_of) calls a pipe blocked by the pipe's **own rim**, which carries the pipe's feature flag. The brain then skips the pipe and turns to the sea, 100 levels down.
2. `plan_magma` takes no flagged tile as rock, so the breach through the rim can never be planned.
3. It wants the magma **below** the fort and looks at the pipe's top. A pipe can be tapped at any height.
4. One pit of one tile for one shop, within 10 tiles of the magma; a second shop is a second gate and breach.
5. The breach is dug before the gate was ever seen to move. Its gate test comes only when the work is done.
6. The link takes any two mechanisms, so an unsafe one can end up inside the gate.
7. A dig order the game takes off warm stone is never given again.

With the switch off all this stays as it was.

## The new magma forge hall (off by default)
`magma_forge_on` (brain/planner_magma_forge.py, lua/ai-waterworks-forge.lua). There is no standard layout:

- **Shops:** what the fort needs, 1 to 6 (`magma_forge_shops_max`).
- **Form:** a row, two rows facing, a court or a single cell; the charter's hall shape asks, the rock decides.
- **Place:** near the magma for a small or careful fort, else near the fort. The channel takes its own way through dry rock.
- **Source:** pipe, volcano, pool or sea, never through a cavern.

The breach is dug by DFHack (`dig-now`), as in the AI's other water works, with the gate shut: a dwarf at that tile would stand on the magma's side.

**The flow simulation** was checked on the owner's basins, emptied and filled again through his own gates. It wets the same tiles, no more and no fewer (123, 142 and 123). At 30,000 to 60,000 steps G-volcano's mean is 5.3 to 6.0, against 5.6 in the map. Its steps are not game ticks, so it gives no filling time.

**Not seen in a game yet:** the placing of a shop over a ramp's hole by DFHack, whether still magma starts to flow after `dig-now` (`wake_flow`), and the filling time.
