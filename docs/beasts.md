# Great beasts: which trap answers which

Two forms are built outside the gates, both off by default: the **bait room** (`bait_on`, 0.109) and the **ambush** (`ambush_on`, 0.109). A third, the **Drop** (`drop_on`, 0.106), stands in the cavern way. None has met a beast in a running game yet. The bench's `beast_bait` and `beast_ambush` are the tests.

Marks: [wiki] the Dwarf Fortress wiki, read on 23 Dec 2026; several of its pages were carried over from older versions. [raws] read from the creature by the script. [untested] never seen by us in 53.17.

## What works on a beast that avoids traps

| Way | Verdict | Why |
|---|---|---|
| Cage traps | no | Forgotten beasts, titans, demons, night trolls and changed werebeasts carry TRAPAVOID [wiki] |
| Webbed cage traps | not built | A web lifts the immunity, but not for a beast that spins webs itself [wiki]. It needs a caught giant cave spider, or webs laid afresh: no script here can keep that up |
| Drawbridge as a crusher | no | A creature of size 1,200,000 or more stops a bridge; lowered on one, the bridge falls apart [wiki]. Forgotten beasts are far larger |
| Crossbows behind fortifications | help, no answer | Dwarves must stand in its sight. Webs and fire pass through fortifications, and only skilled shots fire through from a distance [wiki]. Stone and metal bodies hardly mind bolts |
| Flooding, magma | no | Forgotten beasts don't breathe and swim [wiki]; it also takes a pump or a river, and can drown the fort |
| A pit to fall in | no | Doubtful at that size, and a retracting bridge has the size limit too |
| **A falling slab** | **built: the ambush** | Whatever stands under it dies, whatever its size or stuff [wiki, untested] |

## The ambush

A stair in open ground 12-24 tiles from a way in, four levels down to a dead end six tiles long, a table on its last tile. Over the three tiles before the table hangs a slab held by one support, on a lever inside the fort. The drawing is at the head of `lua/ai-ambush.lua`.

- **Before:** all of it is dug and built in quiet times. A danger within 40 tiles stops the work. The table is set before the slab is cut free.
- **During:** no dwarf is needed. The bridge's watcher looks every 5 ticks while a great beast is within 40 tiles. The beast on one of the three tiles and nobody of the fort's in the pit: the lever is sprung by script (`lever pull --instant`, as the gates' levers are). A purist may call that a cheat: no dwarf walks to the lever.
- **After:** three days nobody goes in, then a new slab of built floors, a new support and link. Three falls that kill nothing, or pulls that drop nothing, and no more are built.
- **Caverns:** a place is refused when any tile of it, beside it, over its rooms or two levels under it is a cavern's, open, wet or warm. That ground is read again before each step, arming and pull, and the AI's own digs are kept off it. If it has opened, the work stops for good and the report says `spoilt`. The pit is not filled in.
- **Switched off, or no brain:** it stands down by itself after three days.

### What it should answer

- Forgotten beasts and titans that walk the surface, of any body (flesh, stone, steel): the fall does not ask. This is the case the bait room can't hold.
- Beasts with deadly dust, webs, fire or poisonous blood, better than a fight: nobody is near when it dies. Its remains and the dust stay in the pit, but the pit is open to the sky and a cloud can come up the stair.
- Dragons, hydras, colossi, cyclopes, giants, ettins, minotaurs too. Where cage traps take them (the `killzones` section reads the flag from the raws) the bait room keeps them alive and costs less.

### What it can't

- **A beast in the caverns.** The ambush opens nothing toward them. There the seal, the lure pocket and the Drop are the means.
- **A beast that sees a dwarf or an animal.** It leaves furniture for creatures [wiki]: with people outside or a gate open it goes for them. The gates and the alarm come first.
- **A beast that breaks no buildings**, for it has no use for the table. Forgotten beasts and titans do break them [wiki].
- **Fliers:** unproven. They can come down a stair, but may have no wish to.
- **Demons in numbers, a siege, more than one beast:** one slab, one fall.
- **A fort on an aquifer, or with a cavern or water right under the ground:** no place is found, and the report says why.

## What a game has to show

`python brain/scenario_bench.py list` has `beast_ambush`: the AI builds and arms the pit on a marked copy, then one of the world's own walking titans or forgotten beasts is set down 15-25 tiles off. If the world has none, a cyclops or the like stands in: `avoids_traps` in the staging's reply is then false, and the run says nothing of titans.

- The journal's `ambush` lines: `state` going `building`, `ready`, `armed`, `fired`, `resting`.
- `fired.result` = `killed`, with `cause` (`CAVEIN` expected; without it the bench calls the run void), `fell_ticks` (pull to fall) and `killed_ticks`. `missed`: it fell and the beast lived. `no fall`: the lever did nothing.
- The run's reason "never went into the pit": the table does not draw it in 53.17. Then the bait has to change, for the bait room too.
