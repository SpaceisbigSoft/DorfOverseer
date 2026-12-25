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
- `moat` finds no river on region4 though its brook runs 94 tiles off: too far for it, or lost by its every-second-tile search (`CISTERN_RIVER_GOAL` in the notes of 24 Dec); not looked into.
