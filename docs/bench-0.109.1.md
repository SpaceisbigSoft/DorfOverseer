# Benching 0.109.1 (test slots on closed forts' games)

The third bench (what is still open, 24 Dec afternoon) comes first; then the new five; then the whole order, times and commands.

## Read so far (24 Dec, two benches)

| Scenario | Result |
| --- | --- |
| `own_order` | pass: **own**, both rounds, 9 of 9 others at the squad's place |
| `leash` | pass, 11 days: work outside left, nobody stranded, 202 tiles dug, the call 73 ms |
| `irritation` | tree +100 (3 of 3), fish 0 (4 of 4), new year -500 (the setting's decay), plant not read. By the rule as it is now: pass |
| `goblins`, `were_inside`, `two`, `beast_gate` | pass |
| `berserk` | `way=set`: pass 3 of 3. The real mood: void 5 of 6 (another madness), fail once |
| `do_now` | fail, settled: the flag has no effect (0 of 5) |
| `birds` | no fair run yet: the bench itself, an Agitated Raven of the map's own (3), then ended after 630-790 ticks with 0 or 1 cycle of the AI and no bird nearer than 28 tiles (3) |

Why nobody took a job in 4 of `do_now`'s 10 rounds: the worker was off on 1 to 4 other jobs in each of those four, while in the
four rounds without other work he took one after 100 ticks. Two took "far 1": idle, he had strolled off, so the far shop
was no longer the far one. Now his other labours and hauling are off, he is set back when he strolls, and a round without a taker is
played again (`busy=true` leaves his other work to him). Which other jobs they were was not kept; it is now.

## The fourth bench

`birds` three times, fort C and its keeper closed: about 15 to 20 min (four to six each, more if it waits for people to go out).

```powershell
& {
  $slot = "$HOME\Documents\DFBench-0.109.1-C"
  $late = 'D:\DF-F\old-saves\2026-11-25-F\region4'
  if (-not (Test-Path "$late\world.sav")) { Write-Host "No save at '$late': stop here"; return }
  git -C $slot pull --ff-only                    # the slot must hold the new code
  if ($LASTEXITCODE) { Write-Host "$slot was not brought up to date: stop here"; return }
  python "$slot\brain\scenario_bench.py" batch --scenarios birds birds birds --slot-dir $slot --game-dir 'D:\DF-C' --save $late --out-dir "$HOME\Documents\Claude Project Creation Logs\Dorf AI Overseer\Work\bench-0.109.1-fourth\C"
}
```

## The third bench (played)

`birds` three times, `berserk` with `way=set` three times, `do_now` once. The forts and keepers of C, D and F closed. About 12 to 16 min.
`--args` goes to every run of a batch, so a batch with it may name one scenario only, as often as wanted.

```powershell
& {
  $out = "$HOME\Documents\Claude Project Creation Logs\Dorf AI Overseer\Work\bench-0.109.1-third"
  $early = 'D:\DF-B\save\AI Run goblins 20261223-223337 autosave-3'
  $late = 'D:\DF-F\old-saves\2026-11-25-F\region4'
  foreach ($s in $early, $late) { if (-not (Test-Path "$s\world.sav")) { Write-Host "No save at '$s': stop here"; return } }
  $plan = @(
    @('C', $late, 'birds birds birds', ''),
    @('D', $early, 'berserk berserk berserk', '--args way=set'),
    @('F', $late, 'do_now', ''))
  foreach ($p in $plan) {
    $slot = "$HOME\Documents\DFBench-0.109.1-$($p[0])"
    git -C $slot pull --ff-only                    # the slots must hold the new code
    if ($LASTEXITCODE) { Write-Host "$slot was not brought up to date: stop here"; return }
    Start-Process python -ArgumentList "`"$slot\brain\scenario_bench.py`" batch --scenarios $($p[2]) $($p[3]) --slot-dir `"$slot`" --game-dir `"D:\DF-$($p[0])`" --save `"$($p[1])`" --out-dir `"$out\$($p[0])`""
    Start-Sleep 30
  }
}
```

## The new five

Group `orders`: `brain/scenario_orders.py` (rules, judge), `lua/ai-scenario-orders.lua` (staging, measuring).
**Never run in a game yet: proven on fakes only.** They play on a copy of a save, never on the save. No tokens.

`solo`: no overseer is started, because its orders and labours would be in the way. The game asks itself every 5-10 ticks.

| Scenario | Staged | pass | fail | void |
| --- | --- | --- | --- | --- |
| `own_order` (solo) | A squad of 3+ without orders set on open ground. In one tick: the squad ordered 30 tiles west, one member 30 tiles east by his own order. Read at 300 and 600 ticks, then the sides swapped | He goes to his own place in both rounds (**own**) | He goes to the squad's place in both (**squad**) | **unclear**: one of each, neither, or fewer than half of the others went to the squad's place |
| `do_now` (solo) | One dwarf alone allowed in the two stoneworker's shops farthest apart, 3 table jobs in each, he stands at the near one and has no other work. In turn: the farther shop's last job flagged, not flagged. Until 5 rounds of each had a taker | That job is taken first in 4 of 5 with the flag and in at most 1 of 5 without | At most 1 of 5 with the flag | In between; taken first without the flag too; under 4 rounds of a kind in which a job was taken |
| `first_place` (solo; after 0.109.1) | The same worker, shops and job, four rounds each: as it stands; moved to the front of its shop's list; that and flagged; that and the near shop's jobs suspended. `on_board`: which jobs stood on DF's job board before a taker came | Taken first in 3 of 4 of an arm: the first arm that does it is named | At most 1 of 4 in every arm: `lua/ai-shop-first.lua` is of no use, take it out | In between; taken first as it stands too; under 3 rounds with a taker in an arm |
| `irritation` (solo) | 3 trees and 3 shrubs marked, three dwarves may fish. `plotinfo.outdoor_irritation` beside each act. Last of all the date is set to the year's eve, and the counter read over the new year | A tree felled alone raised it; a plant or a fish not seen alone is told as "not read" | A tree was felled and the counter did not rise (it counts in savage country only) | No tree was read; or the tree raised nothing but the counter rose with no act beside it |
| `birds` (overseer on) | The map's own threats taken off the copy first, then six agitated giant birds, 30-60 tiles from the citizens outside (5+ civilians). Seven days, played whole; ends early only when no bird is left for half a day, or 3 citizens were killed by them. **The danger** begins when a bird is within 30 tiles of a citizen outside, bites, or three are within 60 | The alarm up within 1200 ticks of the danger or by the AI's second cycle since, whichever is later; one citizen at most killed by the birds; none after the alarm went down with a bird within 60; nobody shut out for a day | Any of these broken | No bird came near; under two cycles of the AI after the danger and no alarm; the alarm was up before they came; a fail while a danger that is no agitated wildlife was about |
| `leash` (overseer on) | Nothing. The leash ships OFF (`arrivals_leash_on`); this run alone switches it on, from 20 dwarves. 10 days (`--days 28`: a month) | On within 4 days and for 80% of the time after; under 2% of the leashed dwarves' looks at work outside it; nobody outside with no way in for a day; digging (if any is wanted) and hauling seen; the call at most 1000 ms | Any of these broken; the call failed: its reason is told | It stood down by its own rules (low drink or plants, too many cancelled jobs, a danger): the journal's note says which; on too short a time |

Before the birds come, on the copy only: agitated or hostile wildlife, invaders and other visible dangers are taken off the map as
DFHack's `exterminate -m disintegrate` does it (`removed`). What is hidden or sealed under the ground with no way up stays (`below`). Wild animals still
there after three tries do not stop the test (`not_removed`); a raider or great beast does. First of all the irritation counter is set to 0
(`irritation_was`): on 24 Dec cardinals came at once for the raven taken off, and deer for the falcon. Agitated birds that come all the same count with
the six (`guests`, `flock`). An alarm still up is waited down, two days at most; for five civilians outside it waits up to six.
`looks` has a row every 100 ticks: the nearest bird to a citizen outside, how many within 60, the alarm, the near-gates burrow, the squads out and their orders, the dead.

`birds` also tells, without judging: when the alarm dropped with birds alive, the squads sent and their weapons, every
gate change, and `melee_hits_in_air`: **yes**, **no** (a melee squad was on them a day or more, no such hit) or
**not seen**. A wound counts as "in the air" only when the bird was over open space at two looks 10 ticks apart.
A crossbow with bolts counts as a shot, so a blow with its stock would be told as a shot.

The leash is OFF as shipped; the scenario switches it on for its own run (`arrivals_leash_on`, over whatever the slot's
config.json says). A fort gets it by `"arrivals_leash_on": true` in its config.json and a new start of its overseer.

`leash` on 0.109.0 would have failed at once: every night call ended in "the burrow command failed" (24 Dec, all four forts).

## The whole bench for 0.109.1, in this order

Times: the first five as measured on 0.109.0 (24 Dec, a fort of 11, one game alone); the others are reckoned,
at 100 ticks a second, and at the 60 of a grown fort (four at once, night of 24 Dec). Start and end included.

| # | Scenario | Save | Real min | Slot |
| --- | --- | --- | --- | --- |
| 1 | `berserk` | early | 2 to 5, with each repeat again | D |
| 2 | `goblins` | early | 4 | D |
| 3 | `were_inside` | early | 13 | E |
| 4 | `two` | early | 8 | E |
| 5 | `beast_gate` | early | 5 | D |
| 6 | `birds` | late | 4 to 5 | C |
| 7 | `leash` | late | 5 to 6 | C |
| 8 | `own_order` | late | 3 | F |
| 9 | `do_now` | late | 5 to 6, at most | F |
| 10 | `irritation` | late | 5 to 6, at most | F |

One slot, one after another: about 55 to 60 min. Four slots at once: about 21 to 25 min, the length of E's two.

(The third bench plays `way=set` instead: five of six real moods ended in another madness.)

**`berserk` comes first: it decides whether the rest is worth playing before a release.** It fails a real mood now
(`way=mood`), and the game chooses the madness. Another madness than berserk is void, "run it again": play it again
until it is pass or fail (step 3). Raving and melancholy tell nothing about the soldiers.
`--args way=set` writes the mood as the old bench did: quick, but no stand-in for the real one.

**Side by side.** Each game needs its own slot folder, made from its own fort (its keeper lock and its port).
Two runs in one slot or on one game are void. With about 27 GB free and 4.8 GB a game:

| Games at once | Memory | Left |
| --- | --- | --- |
| 4 | 19 GB | 8 GB: **the most to run**, as many as last night |
| 5 | 24 GB | 3 GB: too little beside Windows |

All four forts must be closed, keepers too: C's and F's games are borrowed. Then no fort plays beside the bench.
Runs beside each other are slower than the first table's; how much is not measured.

## The saves

- **Early:** `D:\DF-B\save\AI Run goblins 20261223-223337 autosave-3`, as for 0.109.0 (11 dwarves). It is there (looked up 24 Dec).
  Do not run `clean --delete` on `D:\DF-B`: it would take this copy too.
- **Late:** a grown fort with a squad of 3+ without orders, two stoneworker's shops and people outside. The first line of
  `firsts --saves`: by its code F's of 5 Dec, 99 dwarves, 7 squads. Its workshops are not in the saved report:
  if `do_now` says "no two finished stoneworker's shops", take the next one, or a closed fort's `D:\DF-F\save\autosave 2`
  (100 dwarves, 3 such shops by its season report).

## Steps

1. The slots (once): one for each letter. Needs `merge0.109.1` pushed.

```powershell
& {
  $ErrorActionPreference = 'Stop'
  foreach ($x in 'D', 'E', 'C', 'F') {
    $slot = "$HOME\Documents\DFBench-0.109.1-$x"
    if (Test-Path $slot) { Write-Host "$slot is there already: left alone"; continue }
    git clone --branch merge0.109.1 --single-branch https://github.com/SpaceisbigSoft/DorfOverseer.git $slot
    if ($LASTEXITCODE) { Write-Host 'The clone failed: stop here'; return }
    if (-not (Test-Path "$slot\brain\scenario_orders.py")) { Write-Host 'This branch has no group orders: stop here'; return }
    python "$slot\brain\scenario_bench.py" make-slot --from "$HOME\Documents\DF-AI-$x"
    if ($LASTEXITCODE) { Write-Host "No slot was made for ${x}: see the line above"; return }
    # the same learned lessons as the bench of 0.109.0, for a fair comparison
    Copy-Item "$HOME\Documents\DF-AI-B\logs\player-memory.json" "$slot\logs\"
  }
}
```

2. The four forts and their keepers closed. Four windows open, 30 s apart; each closes when its batch is done.
   Ctrl+C once in a window stops that one cleanly (a minute or two).

```powershell
& {
  $out = "$HOME\Documents\Claude Project Creation Logs\Dorf AI Overseer\Work\bench-0.109.1"
  $early = 'D:\DF-B\save\AI Run goblins 20261223-223337 autosave-3'
  $line = python "$HOME\Documents\DFBench-0.109.1-D\brain\scenario_bench.py" firsts --saves --game-dir 'D:\DF-D' | Select-Object -First 1
  $late = ($line -split '  ')[-1].Trim()
  foreach ($s in $early, $late) { if (-not (Test-Path "$s\world.sav")) { Write-Host "No save at '$s': stop here"; return } }
  Write-Host "Late save: $late"
  $plan = @(
    @('D', $early, 'berserk goblins beast_gate'),
    @('E', $early, 'were_inside two'),
    @('C', $late, 'birds leash'),
    @('F', $late, 'own_order do_now irritation'))
  foreach ($p in $plan) {
    $slot = "$HOME\Documents\DFBench-0.109.1-$($p[0])"
    Start-Process python -ArgumentList "`"$slot\brain\scenario_bench.py`" batch --scenarios $($p[2]) --slot-dir `"$slot`" --game-dir `"D:\DF-$($p[0])`" --save `"$($p[1])`" --out-dir `"$out\$($p[0])`""
    Start-Sleep 30
  }
}
```

   One after another instead: leave three of the four lines of `$plan` out, wait for its window, then the next.

3. `berserk` again while it is void (three runs in a row, 6 to 16 min):

```powershell
& {
  $slot = "$HOME\Documents\DFBench-0.109.1-D"
  python "$slot\brain\scenario_bench.py" batch --scenarios berserk berserk berserk --slot-dir $slot --game-dir 'D:\DF-D' --save 'D:\DF-B\save\AI Run goblins 20261223-223337 autosave-3' --out-dir "$HOME\Documents\Claude Project Creation Logs\Dorf AI Overseer\Work\bench-0.109.1\D"
}
```

4. Read each `batch.json`, then each result's `outcome`, `reasons` and, for 6 to 10, `orders.answer` (`orders.facts` holds every
   reading). Each result must show `"lua": "...DFBench-0.109.1-<letter>\lua"` and `"borrowed_from"`, or it did not test this code.

5. Undo, with no bench and none of these games running:

```powershell
foreach ($x in 'D', 'E', 'C', 'F') { python "$HOME\Documents\DFBench-0.109.1-$x\brain\scenario_bench.py" clean --game-dir "D:\DF-$x" }
# the list looks right: the same line with --delete at its end. Then the four slot folders can go.
```

A month of the leash by itself: `--scenarios leash --days 28`, 8 to 12 min. The places written on the PC are those of
`Work\bench-0.109.0.md`, once for each letter; C's and F's own saves are only guarded, never written.

## What rests on the answers

| Answer | Then |
| --- | --- |
| `own_order` squad (it was **own**: nothing to change) | `ai-feat-muster` (the unarmed stay inside) and `ai-past-beast` give single soldiers orders that do nothing while their squad has one: those must go by squads. (The mood guard takes only soldiers of squads without orders) |
| `do_now` fail | `ai-feat-donow` gains nothing for brews, gates and moods: they need another way (an own dwarf for the shop) |
| `irritation` | the price of a tree, a plant and a fish, for the rules that cut, gather and fish |
| `birds`: melee hits in the air "no" | melee squads sent at flying birds only wait below them |

## What may go wrong in the first run

- The new year by a set date gave -500, the fort's own decay setting: it works.
- The map's own threats do vanish (24 Dec). That the six birds come and attack, no game has shown yet: in 790 ticks none did.
- Labours are set on the dwarves directly; DF may take them off or on again by its work details. `do_now` tells it by `other_jobs`.
- `own_order` and `do_now` are void at once, with the reason, when the save lacks what they need. Any error in the measuring is void too.
