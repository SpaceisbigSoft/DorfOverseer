# The bench of 0.109.5: what each scenario asks

Four test games on copies of saves. No tokens. **No result is written here yet.** Results go to `Work\bench-0.109.5\<letter>\<date>-batch\batch.json`. How to read any result, and each scenario's own table: `docs/bench-0.109.2.md`; the siege's variant: `docs/sieges.md`.

| Slot | Save | Scenarios | Asks |
| --- | --- | --- | --- |
| D | fort A's `region4` | `ruler_scripted` | Is a hall met, with no pause for what is shut away? Are tables made of stone again? |
| E | fort A's `region4`, the same | `ruler_off` | The other half: the fort's own digging and rooms without him |
| C | fort B's `region4` | `siege`, `way=event,hold=inside`, twice | Is a breach seen and answered? |
| C, after it | a grown save with **weak** squads (below) | `siege`, `way=event`, twice | At bad odds: does the gate hold past day 4? |
| F | the early save (11 dwarves) | `berserk`, `way=set`, four times | Do they go in together, and does nobody else die? |

About 45 minutes for D and E, 30 for a siege played to its end, 5 for a berserk run.

**The weak save.** No option of the scenario sets the odds; `min_citizens`, `civ`, `way` and `hold` are all it takes. Fort B will not do: all its squads together were about 1.5x of 49 invaders (calculated), so there they should go out. Take a fort of 60 or more with about half that. Without `hold`, so that the gates and the squads are the AI's from the start. The run counts only if the journal's odds with every squad stand between 0.25x and 1.0x: under 0.25x the old version stayed in too, over 1.25x going out is right. Two batches in C, as one batch has one save and one set of arguments:

```powershell
$slot = 'C:\Users\skulr\Documents\DFBench-0.109.1-C'
$out = 'C:\Users\skulr\Documents\Claude Project Creation Logs\Dorf AI Overseer\Work\bench-0.109.5\C'
python "$slot\brain\scenario_bench.py" batch --scenarios siege siege --args 'way=event,hold=inside' --slot-dir $slot --game-dir 'D:\DF-C' --save 'D:\DF-B\save\region4' --out-dir $out
python "$slot\brain\scenario_bench.py" batch --scenarios siege siege --args 'way=event' --slot-dir $slot --game-dir 'D:\DF-C' --save $weak --out-dir $out
```

## ruler_scripted, beside ruler_off

| Look at | Good | Fail |
| --- | --- | --- |
| The lease of a hall | One ends "met", furnished | None met in 200 days (a hall dug and not furnished is not met) |
| `danger` in `ruler-watch.jsonl`, `suspended` in the journal | No pause for a beast behind the standing cavern seal, or for a were in its closed cell | Such a pause. One for an invader, a berserk dwarf, a loose were or a beast near a dwarf is right |
| Tables | After "Needs non-economic hard stone boulders" the note "... boulders of ordinary stone counted are none the masons can use", then another stone allowed or a quarry, then tables made | The note stands and no table follows in two months. `stone_use.reach` and `far` in the report say where the refused stone lies |
| The dig check | Levels are judged against levels, wells' shafts against shafts. "Too little to judge" for shafts is no fault | Either under half beside his. Then compare with `ruler_off` before blaming him: that pair still puts all days together |
| `hurried` in the journal | His hall dug sooner when the fort itself needs that kind, back to last when danger, water or an urgent level comes | A well, farm or cell of the fort's waits behind it. No line: no need came up, not tested |
| Deaths, errors | None of hunger, thirst or neglect; no error logged | Any |

## In both runs of fort A

| Look at | Good | Fail |
| --- | --- | --- |
| **Barracks:** squads 189, 211, 218 | Each given a barracks in the first days (`barracks_assign`, one squad at a time), and in the report under `squads` of one zone, not only under `left`. Average weapon skill off 0.0 within a season or two | Still in none after a month; "would not leave its old barracks" again; or in a barracks and still at 0.0 at the end |
| **Trim** | `squad_trim` answered with men sent home, four a season at most, no leader, veteran or crossbow squad; they take up work. "Only veterans left": said once, not asked | The same refusal again and again; a veteran sent home; soldiers under the wanted number |
| **Seal doors** | No `seal_door_open` line, or lines that name who stood there and what the AI last did to that lock. This is a watch, not a cure: a line is what we are after | A door that stays unlocked with no Needs you; the same door told many times a day |
| Kitchens, instruments | No cook named again every few days; no instruments ordered while loose ones lie about | The monthly orders go on |

The recruits who now train may stop longing to, and some become veterans: fewer sent home for that reason is no fault.

## siege

| Run | Good | Fail |
| --- | --- | --- |
| `hold=inside` | The scenario's own pass: the breach seen, answered within three days, a quarter dead at most | Its own fail. Void for a parley: run again |
| Bad odds | Squads at the gates or resting inside after day 4, nobody sent for the days alone. The scenario then says **void, "the fort HELD"**: that is the good answer here, and it must be read in the journal, not in the verdict | Any squad sent out with only "the siege has lasted N days" as the reason, under 1.25x; one squad alone outside; a fort without drink or food that stays in at 0.25x or more |

Short of drink or food, or the mood failing, every squad goes out from 0.25x: right, by the owner's word. Whether such a fight is won is not known; read its dead. An army that asks for a parley tells nothing about day 4: those days don't count.

## berserk

| Good | Fail |
| --- | --- |
| He is dead, one other at most. `hunt.log`: they gather close by on their own side of him, and go in as one | Two or more others dead; "still about"; sent in one by one; gathering without end while he kills |

One fail of four is no surprise and four passes are no proof. Read together with the twelve runs of `Work\bench-0.109.4b`.

## What rests on the answers

| Answer | Then |
| --- | --- |
| An error logged, or a feature not loaded | Not released |
| `berserk`: two or more fails of four | Not released before it is understood |
| Bad odds: sent out for the days alone | Not released: the owner's own rule. For one fort: `siege_hold_on` in `switches_off` gives 0.109.4's rule back, which is the same fault |
| Squads of A still in no barracks | The reading of DF's empty rows is wrong: to be mended first |
| `ruler_scripted` pass with a hall met | He may have his one live night, if the owner says yes |
| `ruler_scripted` fail | He stays off; the rest can be released |

**What no bench here shows:** who opens A's door 1267 if it stays shut, a siege's end by hunger, the healer's words. Look for them in a night.
