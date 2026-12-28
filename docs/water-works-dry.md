# Water and magma works planned dry (0.110, release 8.1)

Made by `python tools/works_dry.py` on 25 Dec 2026 (nine works, five maps, one run): every work planned by the AI's own Lua on maps read out of saves, no game.
A plan here is no proof that it can be built. A refusal is the planner's own words. `region4` (the night forts' map) has the real cavern piece and the real levels, but its ground and brook are drawn from the survey; `brook`, `hill` and `volcano` hold no cavern lake at all, so "the survey knows no fresh cavern lake" says nothing of the real maps there.

| work | brook | hill | volcano | cavern | region4 |
|---|---|---|---|---|---|
| reserve | no | no | no | **plan** | **plan** |
| cistern | **plan** | no | no | no | no |
| irrigation | no | **plan** | no | no | no |
| moat | no | no | no | no | no |
| pump | no | no | no | no | no |
| power | no | no | no | no | no |
| mist | **plan** | no | no | no | no |
| magma | no | no | no | no | no |
| forge | no | **plan** | **plan** | no | no |

## The words

### brook

- **reserve** (0.0 s): no: the survey knows no fresh cavern lake
- **cistern** (518.5 s): PLAN: from the underground pool, room at level 103, tunnel 47
- **irrigation** (0.2 s): no: no still, fresh water beside solid rock under a fort level within reach
- **moat** (0.2 s): no: no diggable ground for a channel from the river to the trench
- **pump** (0.1 s): no: no still water under the fort outside the caverns (cavern water is not tunnelled to)
- **power** (0.1 s): no: the pump stack is not done yet (its floodgate built and its reservoir filled once): no power for it
- **mist** (7.2 s): PLAN: 25 tiles to dig
- **magma** (0.2 s): no: no magma found near the fort (or the survey is older than 0.105.0)
- **forge** (0.3 s): no: no magma found outside the caverns (or an old survey)

### hill

- **reserve** (0.0 s): no: the survey knows no fresh cavern lake
- **cistern** (131.3 s): no: the surface water reachable is too small (it dries up and freezes) (the nearest still water on a cistern's levels is 57 tiles from a fort floor; a tunnel reaches 89)
- **irrigation** (0.4 s): PLAN: 27 tiles to dig
- **moat** (0.2 s): no: no river or brook near the fort
- **pump** (0.2 s): no: no still water under the fort outside the caverns (cavern water is not tunnelled to)
- **power** (0.2 s): no: the pump stack is not done yet (its floodgate built and its reservoir filled once): no power for it
- **mist** (0.2 s): no: no river or brook on the map: only running water is let fall (a pool or a cistern would run dry)
- **magma** (0.2 s): no: the magma is not below the fort
- **forge** (0.4 s): PLAN: 92 tiles to dig, feed 37

### volcano

- **reserve** (0.0 s): no: the survey knows no fresh cavern lake
- **cistern** (0.0 s): no: no still, fresh water near the fort within reach of a cistern under a fort level (the nearest surface pond is 51 tiles off (x169 y71 elevation 116), not on a level 0-8 over a cistern under a fort floor)
- **irrigation** (0.2 s): no: no still, fresh water beside solid rock under a fort level within reach
- **moat** (0.1 s): no: no river or brook near the fort
- **pump** (0.1 s): no: no still water under the fort outside the caverns (cavern water is not tunnelled to)
- **power** (0.1 s): no: the pump stack is not done yet (its floodgate built and its reservoir filled once): no power for it
- **mist** (0.2 s): no: no level of the fort lies 2 to 40 levels under the river
- **magma** (0.2 s): no: the magma is not below the fort
- **forge** (1.2 s): PLAN: 132 tiles to dig, feed 77

### cavern

- **reserve** (0.1 s): PLAN: well at level 152, room 16 levels under it, tunnel 7, gallery 3
- **cistern** (0.0 s): no: no still, fresh water near the fort within reach of a cistern under a fort level (the nearest cavern water is 13 tiles off (x52 y37 elevation 136), not on a level 0-8 over a cistern under a fort floor)
- **irrigation** (0.2 s): no: no still, fresh water beside solid rock under a fort level within reach
- **moat** (0.2 s): no: no river or brook near the fort
- **pump** (0.2 s): no: no still water under the fort outside the caverns (cavern water is not tunnelled to)
- **power** (0.2 s): no: the pump stack is not done yet (its floodgate built and its reservoir filled once): no power for it
- **mist** (0.1 s): no: no river or brook on the map: only running water is let fall (a pool or a cistern would run dry)
- **magma** (0.2 s): no: no magma found near the fort (or the survey is older than 0.105.0)
- **forge** (0.1 s): no: no magma found outside the caverns (or an old survey)

### region4

- **reserve** (0.1 s): PLAN: well at level 152, room 16 levels under it, tunnel 7, gallery 3
- **cistern** (0.0 s): no: no still, fresh water near the fort within reach of a cistern under a fort level (the nearest cavern water is 13 tiles off (x112 y127 elevation 136), not on a level 0-8 over a cistern under a fort floor)
- **irrigation** (0.2 s): no: no still, fresh water beside solid rock under a fort level within reach
- **moat** (0.2 s): no: no river or brook near the fort
- **pump** (0.2 s): no: no still water under the fort outside the caverns (cavern water is not tunnelled to)
- **power** (0.2 s): no: the pump stack is not done yet (its floodgate built and its reservoir filled once): no power for it
- **mist** (0.3 s): no: no way through whole rock from the river to the fall
- **magma** (0.2 s): no: no magma found near the fort (or the survey is older than 0.105.0)
- **forge** (0.2 s): no: no magma found outside the caverns (or an old survey)

## What it shows

- On the night forts' map only two works out of nine have a way: the reserve (planned), and wells into the cavern (not in this table). The old cistern can't: the lake lies 16 levels under the lowest fort floor, and it wants its water 0-8 levels over a room.
- The old cistern's plan on `brook` took 518 s of search here (this tool allows 600 s; the game's calls are cut far shorter), so a fort there may never be told of it.
- `power` is refused everywhere because no pump stack stands, and the pump is refused everywhere: neither has a map in this set.
- (0.111) `moat` on `brook`: the refusal is a tree beside the one bank tile the survey names. With `moat_banks_on` and a gate 20 tiles from the brook a moat is planned there; at the fort's own gate (52 tiles off) it stays out of reach (40).
- `moat` finds no river on region4 though its brook runs 94 tiles off: too far for it, or lost by its every-second-tile search (`CISTERN_RIVER_GOAL` in the notes of 24 Dec); not looked into.

## The farm room and the moat, tried with running water (0.111)

`lua/ai-waterworks-brook.lua` lets the water run through `ai-watersim` before a tile is dug, and again over what was
really dug before the plug goes; then a watcher in the game shuts the gate with no dwarf and no brain. All of this is
calculated on drawn maps (`tests/test_111_brook_*.py`); no game has shown it yet.

| Switch | Default | What it does |
|---|---|---|
| `works_watch_on` | ON | Shuts a work's gate at a leak or with a dwarf in the water; the farm room's once its floor is wet; pulls again until the gate reads shut; moves off what jams it |
| `works_trial_on` | ON | Refuses a plan whose water passes the shut gate, or leaves the planned tiles with the gate stuck open |
| `irrigation_short_only_on` | ON | A farm room only while the plots are short, or drink is (fort B asked with 321 tiles) |
| `works_step_on` | OFF | Water that stands higher than the farm room is taken round one corner. First `works_step` |
| `moat_banks_on` | OFF | Other places on the river's bank are tried. First `works_moat` |

What the drawn maps taught:

- A pond one level higher than the farm room fills it to the brim within moments, and full water never dries: no field,
  28 days lost. Two levels higher, it comes up the stair into the hall. Both are refused now, once, as facts of the map.
- A river that stands two levels or more higher upstream is pushed over the moat's own gate, which is open to the sky.
- A gate takes about 100 ticks. A second pull in that time opened it again: two shut orders in a row left it open.

## The works bench (0.111, release 8.1)

One work on a marked copy, from its plan to its end: the bench sets the pool and the parts and digs; the plan, the
steps, the levers and the watcher are the fort's own. Same command as every scene:

    python brain\scenario_bench.py batch --scenarios works_irrigation_leak,works_irrigation,works_moat --slot-dir ... --game-dir ... --save ...

| Scene | Passes when | Unlocks |
|---|---|---|
| `works_irrigation` | half the floor under farm plots within 60 days, gate shut (0.118e: the last wet tile takes DF some 50 days) | the farm room |
| `works_irrigation_leak` | gate shut within 400 ticks of a wet leak (0.118e: its dose is held off, half a day at most, till the leak is wet) | the watcher |
| `works_step` | as the first, from a pond three levels high, the hall dry | `works_step_on` |
| `works_moat` | filled, gate tried, then shut within 400 ticks of a leak | the moat |
| `works_moat_banks` (0.118) | the same, from another bank than the one the survey names | `moat_banks_on` |
| `works_magma` | the one-pit forge built, then the leak shut | the old magma workshop |
| `works_forge` | gate proven, breached, forge built, gate shut | `magma_forge_on`, with the next |
| `works_forge_leak` | gate shut within 400 ticks of the leak | |
| `works_job` (0.112) | the hall done, one iron craft made with all charcoal and coke forbidden; (0.118e) ordered as the planner orders, at the magma forge | |
| `works_pump` (0.112) | a pool under the fort lifted by hand to 4/7, the fort dry | `pump_stack_on`, with the next |
| `works_power` (0.112) | the same, then a wheel or a windmill: power over need for a day | |
| `works_mist` (0.112) | the fort's own river falls through its hall; void where the fort finds no place | `mist_on` |
| `works_goods` (0.112) | something made of thirty boulders of obsidian, the fort's own goods forbidden (it orders none while it has two a head); glass counted beside it | |

In each, nobody may die or stand in deep water or magma. A scene whose pool finds no rock is void, not failed. Play them
from spring to autumn: `works_moat` is refused in winter.

## Which save each scene needs (0.117)

Read from fort B's reports of the seventh game (region4, year 257, 99 citizens): Cavern1 known, its lake 4,446 tiles at level
135-136, 25 levels under the lowest fort floor (161); the brook 104 tiles off and 10 levels down; no sand; over the magma sea
only single tiles of magma. "Can" = nothing known stands against it; whether the ground allows it the scene says in its first minute.

| Scene | Needs | Fort B |
|---|---|---|
| `reserve`, `reserve_beasts`, `reserve_low`, `reserve_destroyer` | a grown fort 3-60 levels over a fresh cavern lake, rock beside the lake | **can**; `gauntlet --dangers water` builds one for three, `reserve_beasts` apart |
| `works_irrigation`, `works_irrigation_leak`, `works_step` | whole rock or soil a level under a fort floor (own pool) | **can** (a farm room was given up there once; after a second one none is begun) |
| `works_moat`, `works_moat_banks` | a gate with no gatehouse and seven free tiles across, four out from it (the trench); seven by seven tiles of flat open ground near it (own pool); 40 days before winter | its main gate can't: the gatehouse and the siege lane stand where the trench goes; its second gate only if the depot's road, the well and the hill leave room (the refusal names what is in the way) |
| `works_magma`, `works_forge`, `works_forge_leak`, `works_job` | whole rock 3-9 levels under the lowest floor (own magma) | **can** |
| `works_pump`, `works_power` | whole rock under the lowest floor (own pool); power: wind or a river | can; power: void or fail where no wind blows |
| `cistern_brook` (0.118) | whole rock 3 wide, 3 high and 32 long, 12-40 tiles from the fort's middle, at one of its six busiest levels or up to four over it (own brook) | can, if such rock is left there |
| `works_goods` | a craftsdwarf's shop | can: obsidian only, no sand for glass |
| `works_mist` | a brook or river 2-40 levels over a hall, within reach | **no**: no way through whole rock from the brook. Waits for the owner's brook embark |

(0.118) `water_brook_on` and `moat_banks_on` have scenes now, on water the bench lays itself: they show the plan, the digging, the filling and
the gate, not a river's own push. That, and glass, a wheel on a river, a real moat and a real volcano's forge, wait for the owner's embark saves.

(0.117) In `reserve` the bench digs what the AI marks (B's five miners left 36 tiles undug for 99 days), as the works' bench does.

## The pump stack (0.112, release 8.3)

A screw pump draws from one level under the tile beside its input, and gives to the tile beside its output. The stack
planned before 0.112 had only the pumps' own two tiles a level: none could have drawn a drop, and its stair was locked, so
nobody could have worked them. On the drawn map it stands at 0/7 after 28 days. The new one has four tiles a level, as
DFHack's own `pump_stack.csv` (`lua/ai-waterworks-pump.lua`; the drawing is at its top). `pump_stack_on` is OFF until
`works_pump` and `works_power` have passed; while it is off no stack is begun.

`tests/power_world.py` draws the machines by the game's rules and knows nothing of the plan; `tests/test_112_power_*.py` let
every work meet a stuck gate, an empty lever, lost power, winter, a dwarf in the channel, an overseer gone for forty days
and a step broken off.
