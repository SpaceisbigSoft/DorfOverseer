# Benching 0.109.1's open questions (test slot on a resting fort's game)

Five scenarios, group `orders`: `brain/scenario_orders.py` (rules, judge), `lua/ai-scenario-orders.lua` (staging, measuring).
**Never run in a game yet: proven on fakes only.** They play on a copy of a save, never on the save. No tokens.
All forts whose game is borrowed must be closed; the other forts may play (they slow it down).

## What each asks

`solo`: no overseer is started, because its orders and labours would be in the way. The game asks itself every 5-10 ticks.

| Scenario | Staged | pass | fail | void |
| --- | --- | --- | --- | --- |
| `own_order` (solo) | A squad of 3+ without orders set on open ground. In one tick: the squad ordered 30 tiles west, one member 30 tiles east by his own order. Read at 300 and 600 ticks, then the sides swapped | He goes to his own place in both rounds (**own**) | He goes to the squad's place in both (**squad**) | **unclear**: one of each, neither, or fewer than half of the others went to the squad's place |
| `do_now` (solo) | One dwarf alone allowed in the two stoneworker's shops farthest apart, 3 table jobs in each, he stands at the near one. In turn: the farther shop's last job flagged, not flagged. 5 rounds of each | That job is taken first in 4 of 5 with the flag and in at most 1 of 5 without | At most 1 of 5 with the flag | In between; taken first without the flag too; under 4 rounds of a kind in which a job was taken |
| `irritation` (solo) | 3 trees and 3 shrubs marked, three dwarves may fish. `plotinfo.outdoor_irritation` beside each act. Last of all the date is set to the year's eve, and the counter read over the new year | A tree, a plant and a fish were each read alone, and the tree raised it | A tree was felled and the counter did not rise (it counts in savage country only) | One of the three was not seen alone; the message names it, `answer` holds the rest |
| `birds` (overseer on) | Six giant birds, `flags4.agitated_wilderness_creature` set (the bit `dfhack.units.isAgitated` reads), 30-90 tiles from the depot, 3+ civilians outside. 7 days | Alarm within 600 ticks, one dead at most, nobody shut out for a day, nobody killed by a bird after the alarm went down | Any of these broken | The birds flew off within half a day; a fail while another danger was about |
| `leash` (overseer on) | Nothing. The leash's switch on from 20 dwarves for this run. 10 days (`--days 28`: a month) | On within 4 days and for 80% of the time after; under 2% of the leashed dwarves' looks at work outside it; nobody outside with no way in for a day; digging (if any is wanted) and hauling seen; the call at most 1000 ms | Any of these broken; never on: the reason is told | On too short a time; mostly off with a danger about |

`birds` also tells, without judging: when the alarm dropped with birds alive, the squads sent and their weapons, every
gate change, and `melee_hits_in_air`: **yes**, **no** (a melee squad was on them a day or more, no such hit) or
**not seen**. A wound counts as "in the air" only when the bird was over open space at two looks 10 ticks apart.
A crossbow with bolts counts as a shot, so a blow with its stock would be told as a shot.

The leash is OFF as shipped; the scenario switches it on for its own run (`arrivals_leash_on`, over whatever the slot's
config.json says). A fort gets it by `"arrivals_leash_on": true` in its config.json and a new start of its overseer.

`leash` on 0.109.0 would have failed at once: every night call ended in "the burrow command failed" (24 Dec, all four forts).

## Time

Reckoned at 100 ticks a second, start included; in brackets at the 60 a grown fort made on the night of 24 Dec:
`own_order` 2.9 min (3.3), `do_now` 4.7 (6.3) at most, `irritation` 4.7 (6.3) at most, `birds` 3.9 (5), `leash` 4.5 (6).
The solo three end as soon as they have their answer. `leash --days 28`: 8 to 12 min, so it is not the default.

## The saves

The five need a grown fort: a squad of 3+ without orders, two stoneworker's shops, people outside.

- `firsts`' late fort, the first line of `firsts --saves`: by its code F's of 5 Dec, 99 dwarves, 7 squads, year 255, 1 Granite.
  Its workshops are not in the saved report: if `do_now` says "no two finished stoneworker's shops", use the next one.
- or a fort of the night of 24 Dec, only while that fort is closed: `D:\DF-F\save\autosave 2` or `D:\DF-B\save\autosave 1`
  (99-100 dwarves, 3 such shops, 8 squads each by their season reports).
- Not B's `autosave 3` or its copies, which the bench used so far: 11 dwarves and no squad.

## Steps

1. A slot with the merged 0.109.1 (once). Set `$branch` to the branch that holds it.

```powershell
& {
  $ErrorActionPreference = 'Stop'
  $branch = 'dev-0.109.1'
  $slot = "$HOME\Documents\DFBench-0.109.1"
  if (Test-Path $slot) { Write-Host "$slot is there already: nothing done"; return }
  git clone --branch $branch --single-branch https://github.com/SpaceisbigSoft/DorfOverseer.git $slot
  if ($LASTEXITCODE) { Write-Host 'The clone failed: stop here'; return }
  if (-not (Test-Path "$slot\brain\scenario_orders.py")) { Write-Host 'This branch has no group orders yet: stop here'; return }
  python "$slot\brain\scenario_bench.py" make-slot --from "$HOME\Documents\DF-AI-D"
}
```

2. Fort D's game closed. The five, about 21 to 27 real minutes. Ctrl+C once stops cleanly.

```powershell
& {
  $slot = "$HOME\Documents\DFBench-0.109.1"
  $line = python "$slot\brain\scenario_bench.py" firsts --saves --game-dir "D:\DF-D" | Select-Object -First 1
  $save = ($line -split '  ')[-1].Trim()
  if (-not (Test-Path "$save\world.sav")) { Write-Host "No old save found ($line): set `$save by hand"; return }
  Write-Host "Save: $save"
  python "$slot\brain\scenario_bench.py" batch --scenarios own_order do_now irritation birds leash --slot-dir $slot --game-dir "D:\DF-D" --save $save --out-dir "$HOME\Documents\Claude Project Creation Logs\Dorf AI Overseer\Work\bench-0.109.1"
}
```

3. Read each result's `outcome`, `reasons` and `orders.answer`. `orders.facts` holds every reading. Each must show `"lua": "...DFBench-0.109.1\lua"`.

4. Undo as in `Work\bench-0.109.0.md`, step 3, with this slot's name. The same places are written on the PC, no others.

## What rests on the answers

| Answer | Then |
| --- | --- |
| `own_order` squad | `ai-feat-muster` (the unarmed stay inside) and `ai-past-beast` give single soldiers orders that do nothing while their squad has one: those must go by squads. (The mood guard takes only soldiers of squads without orders) |
| `do_now` fail | `ai-feat-donow` gains nothing for brews, gates and moods: they need another way (an own dwarf for the shop) |
| `irritation` | the price of a tree, a plant and a fish, for the rules that cut, gather and fish |
| `birds`: melee hits in the air "no" | melee squads sent at flying birds only wait below them |

## What may go wrong in the first run

- The new year by a set date is a guess: DF may do nothing or more than a real year's end. It comes last, so the three acts stand.
- Labours are set on the dwarves directly; DF may take them off again by its work details. Then `irritation` tells "fish: none seen alone".
- `own_order` and `do_now` are void at once, with the reason, when the save lacks what they need. Any error in the measuring is void too.
