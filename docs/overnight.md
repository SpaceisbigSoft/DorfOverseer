# The night run on 0.110.0 (four forts: A, B, C, F; 6-8 h, 26 Dec 2026)

Paste each block whole into a normal PowerShell window (not as administrator). Blocks 1, 4 and 5 only look; block 2 copies; block 3 starts. (For 0.109.1: this file at commit `c0c77379`.)

**First, the one real risk: the PC.** The last night run (0.105.152, 23 Dec) ended after 57 minutes with a blue screen (03:42), one of 19 since 22 Nov, with the CPU undervolted (-0.180 V; -0.160 V since that afternoon) and the RAM at 7000. No update to the AI changes that, and nothing below touches those settings. After a blue screen nothing starts again by itself; see "If the PC went down".

**Before block 1:** the bench of 0.110.0 has been read, and nothing in it speaks against a night (`docs/bench-0.110.0.md` says what each scenario tells; its results are not in this file). It is released into all six folders, and that was done with every game and keeper closed: the delivery itself does not check. It ends with six lines `md5 all match` and `EXIT 0`, and the verify with six lines `0 differ`. The PC's clone of the repo (`Work\DorfOverseer`) is pulled to 0.110.0: block 2 copies the launchers from it, as a delivery brings only `lua`, `brain`, `tests` and `docs`. Every Dwarf Fortress, keeper and bench is closed. SpaceBench and UltraCorps are closed (memory). No test suite runs on the PC during the night. Windows Update is paused (Settings, Windows Update).

## 1. Check (changes nothing)
```powershell
$Want = '0.110.0'
$Docs = 'C:\Users\skulr\Documents'
$run = @(Get-Process 'Dwarf Fortress' -ErrorAction SilentlyContinue).Count
"Dwarf Fortress running: $run (want 0)"
$py = @(Get-CimInstance Win32_Process -Filter "Name LIKE 'python%.exe'" | Where-Object { $_.CommandLine -match 'keeper\.py|overseer\.py|scenario_bench|study_save|run_all' }).Count
"Keepers, overseers, benches, test suites running: $py (want 0)"
foreach ($d in 'DF-AI','DF-AI-B','DF-AI-C','DF-AI-D','DF-AI-E','DF-AI-F') {
  $r = Join-Path $Docs $d; $bad = @()
  $m = Select-String -LiteralPath "$r\brain\expected_bridge.py" -Pattern '^EXPECTED_BRIDGE_VERSION = "(.+)"'
  $v = if ($m) { $m.Matches[0].Groups[1].Value } else { '?' }
  $m = Select-String -LiteralPath "$r\lua\ai-bridge.lua" -Pattern "^BRIDGE_VERSION = '(.+)'"
  $b = if ($m) { $m.Matches[0].Groups[1].Value } else { '?' }
  if ($v -ne $Want -or $b -ne $Want) { $bad += "version: Python $v, game side $b (want $Want twice)" }
  try {
    $c = Get-Content -LiteralPath "$r\config.json" -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json
    if ($null -eq $c) { throw 'empty' }
    if ($null -ne $c.game_speed_cap -and $c.game_speed_cap -ne 100) { $bad += "config.json: game_speed_cap is $($c.game_speed_cap) (take the line out)" }
    if ($c.rule_writer_tokens) { $bad += 'config.json: rule_writer_tokens is on' }
    if ($c.ruler_mode -and $c.ruler_mode -ne 'off') { $bad += "config.json: ruler_mode is $($c.ruler_mode) (want off, or no such line)" }
    if (-not $c.dfhack_port -and $d -ne 'DF-AI') { $bad += 'config.json: no dfhack_port' }
    if (-not $c.df_launch) { $bad += 'config.json: no df_launch' }
  } catch { $bad += 'config.json cannot be read' }
  try {
    $l = Get-Content -LiteralPath "$r\logs\last-fort.json" -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json
    if (-not $l.save_dir -or -not $l.world) { throw 'empty' }
    if ($l.save_dir -like 'AI Run*') { $bad += "last-fort.json names a test copy: $($l.save_dir)" }
    $fort = "$($l.world), last in '$($l.save_dir)'"
  } catch { $fort = '?'; $bad += 'last-fort.json cannot be read: tell Claude before starting' }
  foreach ($f in 'ai-window.json','rules-request.json','fallen.json','STOP') { if (Test-Path -LiteralPath "$r\logs\$f") { $bad += "logs\$f is there" } }
  if (Test-Path -LiteralPath "$r\STOP") { $bad += 'a STOP file is there' }
  if ($bad.Count) { Write-Host "$d  $fort" -ForegroundColor Yellow; $bad | ForEach-Object { Write-Host "    $_" -ForegroundColor Red } } else { Write-Host "$d  $fort  OK" -ForegroundColor Green }
}
if (Test-Path -LiteralPath "$Docs\DF-AI\logs\fort-presets.txt") { 'DF-AI\logs\fort-presets.txt is there: each fort takes its own preset from it' }
Get-PSDrive C, D | ForEach-Object { '{0}: {1:N0} GB free (want 20 or more)' -f $_.Name, ($_.Free / 1GB) }
'Memory free: {0:N1} GB' -f ((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB)
"Sleep on mains power (0x00000000 = never, as wanted):"; powercfg /query SCHEME_CURRENT SUB_SLEEP STANDBYIDLE | Select-String '0x' | Select-Object -Last 2 | Select-Object -First 1
```
Go on when all six say OK. `DF-AI` shows `logs\ai-window.json is there` in red: that is the token window of 25 Nov, long ended; it spends nothing. Anything else red: send it to Claude first.

## 2. The launchers (the old ones are kept)
```powershell
& {
$Want = '0.110.0'
$Docs = 'C:\Users\skulr\Documents'
$From = 'C:\Users\skulr\Documents\Claude Project Creation Logs\Dorf AI Overseer\Work\DorfOverseer\tools\launch'
$Keep = Join-Path $Docs ('launchers-before-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
$all = @(Get-ChildItem -LiteralPath $From -File -ErrorAction Stop)
$m = Select-String -LiteralPath (Join-Path $From '..\..\brain\expected_bridge.py') -Pattern '^EXPECTED_BRIDGE_VERSION = "(.+)"'
$clone = if ($m) { $m.Matches[0].Groups[1].Value } else { '?' }
if ($clone -ne $Want) { Write-Host "The clone holds $clone, not ${Want}: nothing copied. Ask Claude to pull it" -ForegroundColor Red }
elseif ($all.Count -lt 13) { Write-Host "Only $($all.Count) files in $From (want 13): nothing copied" -ForegroundColor Red } else {
  New-Item -ItemType Directory -Path $Keep | Out-Null
  foreach ($f in $all) { $old = Join-Path $Docs $f.Name; if (Test-Path -LiteralPath $old) { Copy-Item -LiteralPath $old -Destination $Keep } }
  foreach ($f in $all) { Copy-Item -LiteralPath $f.FullName -Destination $Docs -Force }
  $diff = @($all | Where-Object { (Get-FileHash -LiteralPath $_.FullName).Hash -ne (Get-FileHash -LiteralPath (Join-Path $Docs $_.Name)).Hash })
  if ($diff.Count) { Write-Host "Not copied: $($diff.Name -join ', ')" -ForegroundColor Red } else { Write-Host "$($all.Count) launcher files in place; the old ones are in $Keep" -ForegroundColor Green }
}
}
```
This does not install the watchdog.

## 3. Start
One fort first, for about 10 minutes: 0.110.0 has never played a real fort, nor have 0.109.1 to 0.109.5; 0.109.0 played these four the night of 24 Dec.
```powershell
& 'C:\Users\skulr\Documents\Start keeper B.bat'
```
Run block 4. When fort B shows `Connected: bridge 0.110.0` and several `proposal(s)` lines and no `Traceback` or `nothing is acted on`, start the rest (B is left running; the first time not before a day of play, one fort at a time: `docs/upgrade.md`, step 11):
```powershell
& 'C:\Users\skulr\Documents\Start keepers.bat'
```
It starts A, C and F (B runs already); D and E show "rests": `DF-AI\logs\forts-on.txt` holds the letters of the forts that run. The keepers start 3 seconds apart, then each opens its own game and loads its newest whole save (some minutes for all). Leave the window open.

In a second PowerShell window, the page with the forts (this PC only):
```powershell
python 'C:\Users\skulr\Documents\DF-AI\brain\watch_page.py' --serve --open
```

## 4. After about 15 minutes (changes nothing)
```powershell
foreach ($d in 'DF-AI','DF-AI-B','DF-AI-C','DF-AI-F') {
  $g = "C:\Users\skulr\Documents\$d\logs"
  $h = Get-Item -LiteralPath "$g\heartbeat" -ErrorAction SilentlyContinue
  $age = if ($h) { [int]((Get-Date) - $h.LastWriteTime).TotalSeconds } else { 'none' }
  Write-Host "== $d  heartbeat $age s ago" -ForegroundColor Cyan
  Get-Content -LiteralPath "$g\unattended.log" -Tail 4000 -Encoding UTF8 | Select-String -Pattern 'Connected: bridge|loading the save|proposal\(s\)|nothing is acted on|Traceback|short runs|left at the title|failed cycle' | Select-Object -Last 4 | ForEach-Object { $s = $_.Line; $s.Substring(0, [Math]::Min(170, $s.Length)) }
}
```
**It goes well when**, for each fort: the heartbeat is under about 60 s old; `Connected: bridge 0.110.0`; `loading the save`; then a line like `12 Granite y251: 18 proposal(s), 11 allowed` about every 12 seconds. The page shows A, B, C and F running.

**The first start** on a save of 0.109.0: the fort goes on with its own memory. In order: `Versions: Dwarf Fortress 53.17 and this DFHack match.`, `Switched off for this fort (config.json switches_off): ...` where that line is used, `loading the save 'autosave 3'` (or a newer one), `Connected: bridge 0.110.0, DFHack 53.17-r1`, `Unattended: announcements no longer pause the game`, `unpausing it in 30 s`, `Ledger: ... read back as saved with the game`, then `1 <month> y<year>: N proposal(s), M allowed`. The next cycles are short.

**New on the first days, and right** (from the saved reports through the new planner; not seen in a game):

| You see | Because |
| --- | --- |
| Soldiers go back to work, green squads whole, until 45% of the adults are workers | `gear_afford_on` |
| 2 to 6 miners do nothing but dig; a level that stands gets a named cause | `dig_crew_on` |
| Outdoor work stays near the gates; no squad runs after birds in the air | `arrivals_birds_on` |
| Few trees felled, more things of stone, caravans asked for logs | `arrivals_birds_on` |
| Bodies and rot carried off, some taken away after days (never the fort's own dead without a memorial) | `health_bodies_on` |
| Halls smoothed one at a time by a small crew; the old heap of marks dropped | `showhalls_on`, `finished_on` |
| Walls at the cavern seal's doors after a day | `seal_on` |
| Full report every 4th calm day; fewer notes; new words in the saga | `faster_turns_on`, `saga_quiet_notes_on` |
| "ordered, but never seen done: rests" | `effect_holds_on` |

The first ten minutes of the first fort: `Connected: bridge 0.110.0`, proposals, no `Traceback`, no `feature ... not loaded`; nobody drafted in heaps; food and drink orders still placed; the gates as they were.
In the morning, from the clone's folder: `python tools\morning.py "C:\Users\skulr\Documents\DF-AI-F" --hours 9` (all forts' folders in one line give one page: what was ordered and never happened, deaths, stalls).

**Off as shipped, on in one test fort only:** `config.json` takes `"switches_on": ["water_reserve_on"]`; also `defence_refuge_on`, `defence_line_on`, `caverns_choke_on`, `drop_on`. No other name works there.

**One switch off in one fort:** its `config.json` takes `"switches_off": ["wild_fliers_on"]`, any of the AI's settings that end in `_on` (the new ones: `docs/code-map.md`, `brain/planner_config*.py`, `brain/features/`). It is read when the overseer starts: stop that keeper and start it again. A name the AI doesn't know is said in a warning line and passed over; what is off stands in the log at the start and in each season's report. A comma missing in `config.json` makes the whole file unreadable: run block 1 after a change.

**Normal:** about every 3 hours each game saves, closes and opens again ("Fresh start"), one at a time, and keeps a copy of that save in `backups` (the last 5); sooner when that game alone has slowed. "Paused" for up to half a minute.

**Not well:** `nothing is acted on` (the two sides' versions differ: the AI plans nothing until its keeper is started again), `feature ... not loaded`, `holds no run id` (the save came without the AI's memory: stop that fort before it saves over the older ones), `short runs in a row`, `left at the title`, or a heartbeat older than 10 minutes. Stop with S and send Claude that fort's last lines.

## 5. Look in the morning, before stopping (changes nothing)
```powershell
foreach ($d in 'DF-AI','DF-AI-B','DF-AI-C','DF-AI-F') { Write-Host "== $d" -ForegroundColor Cyan; Get-Content -LiteralPath "C:\Users\skulr\Documents\$d\logs\unattended-status.txt" -Encoding UTF8; Get-Content -LiteralPath "C:\Users\skulr\Documents\$d\logs\soak-report.txt" -Encoding UTF8 -TotalCount 25 -ErrorAction SilentlyContinue }
```

## One fort with the live ruler (only when you have chosen it; it spends subscription tokens)
Only after both ruler benches (`ruler_scripted`, `ruler_hang`) passed. One fort, one night; the others run as above. Fort F stands for the one you choose: change the letter in `$R`, and use that fort's own "Start keeper" file.

1. In claude.ai, Settings: "extra usage" is off. No program here can see that.
2. That fort's keeper is stopped (S, Y). Open its `config.json` in Notepad and put these four lines in (each once; a comma between lines), then save as plain UTF-8, not "UTF-8 with BOM":
```
"ruler_mode": "live",
"strategist_backend": "subscription",
"pc_token_cap": 150000,
"ruler_works_rows": 0
```
3. Block 1 above. For this fort it now shows `ruler_mode is live` **in red: expected, for this one fort only**. In any other fort it is wrong.
4. The check, free, no tokens. It says GO, or names what is missing. `--hours`: how long the night is.
```powershell
$R = 'C:\Users\skulr\Documents\DF-AI-F'
python "$R\brain\ruler_night.py" before --hours 9
```
   If it says the sign-in ends before the night does: `claude`, then `/login`, and the check again. Whether the sign-in renews by itself is not known. When it does not, the ruler falls silent and the fort plays on.
5. Once, before the first such night: `python "$R\brain\check_ai.py" --ruler --spend-tokens`. This one **spends a little**: it asks each of the ruler's two models one line.
6. Start that fort's keeper, block 4, then the rest. The ruler's first word can take some minutes; the Fort Watch page has its card.
7. In the morning, before or after stopping:
```powershell
$R = 'C:\Users\skulr\Documents\DF-AI-F'
python "$R\brain\ruler_night.py" after
```
   One page: calls, tokens against the cap, each promise with what was measured and whose work it was, the decrees, the dead, and the survival steps the game refused meanwhile. It looks 24 hours back (`--hours 12` for less). For a bench run: `--logs "<the run's folder in logs\scenario-runs>"`.

**The tokens:** the ruler may use 90% of the cap, 135,000, **in any 20 hours** (0.111: not a calendar day, so a night over midnight has one day's worth). The whole fort plays on when they are gone.

**Switching it off:** write `"ruler_mode": "off"` in that `config.json` and save. New calls stop at once; one already out ends within about 3 minutes, and its answer is still used. The undertaking that is open and its steps go on until that keeper is stopped (S) and started again: only then is the ruler gone. Do this in the morning too, or the next night has a ruler again.

## Stopping: S, not K
In the keepers' window press **S**, then **Y**, then a word why (or Enter). Wait for "Every keeper has stopped." (up to 90 s). The games stay open: save and close each one yourself. Then **Q** closes the window, and Ctrl-C ends the page's window.

- **K** is only for a keeper that S cannot stop. It cuts the keeper off, and that fort's gates are not opened first.
- **Q** alone, or closing the window, stops nothing: the keepers run on.

## If the PC went down
Start Windows, run block 1, then block 3. Each keeper passes over a save the crash tore (also one where only DFHack's part, the AI's memory, is torn) and takes the newest whole one. If `last-fort.json` cannot be read, the keeper finds the fort from its newest backup; tell Claude all the same.

## Back to the old launchers
Close the keepers' window first (S, then Q); put in the folder name block 2 printed:
```powershell
Copy-Item -Path 'C:\Users\skulr\Documents\launchers-before-PUT-THE-NUMBER-HERE\*' -Destination 'C:\Users\skulr\Documents' -Force
```

## Back to 0.109.3
The version the forts had before. Read in the code and tried on made-up forts only: no game has gone back yet. Take a copy of the save first.

1. Stop every keeper (S). **Leave the games open**, with no alarm up and nobody berserk.
2. In each fort, let go what 0.110.0 holds in it. The first line only shows; the second does it, and lets the game run up to 10 days:
```powershell
python "C:\Users\skulr\Documents\DF-AI-F\brain\way_back.py"
python "C:\Users\skulr\Documents\DF-AI-F\brain\way_back.py" --go
```
   It ends with "Nothing is left". With a great beast behind the cavern seal add `--keep-walls`. Through the bridge it is `{"type":"way_back","dry_run":true}`, then `{"type":"way_back"}`.
3. Save and close every game yourself.
4. Ask Claude to deliver 0.109.3 (the runner's `deliver` with base = 0.110.0's commit, head = `6b0f949a`, then `verify`).
5. A delivery never removes a file: 0.110.0's new ones stay behind, and a feature file 0.109.3 doesn't know gets a "not loaded" line. This moves them aside, into each folder's `logs`:
```powershell
& {
$Back = '0.109.3'; $Commit = '6b0f949a'
$Docs = 'C:\Users\skulr\Documents'
$Clone = 'C:\Users\skulr\Documents\Claude Project Creation Logs\Dorf AI Overseer\Work\DorfOverseer'
$new = @(git -C $Clone diff --name-only --no-renames --diff-filter=A $Commit main -- lua brain tests docs)
if ($LASTEXITCODE -or -not $new.Count) { Write-Host 'git gave no list: nothing moved' -ForegroundColor Red } else {
  foreach ($d in 'DF-AI','DF-AI-B','DF-AI-C','DF-AI-D','DF-AI-E','DF-AI-F') {
    $r = Join-Path $Docs $d; $n = 0
    if (-not (Select-String -LiteralPath "$r\brain\expected_bridge.py" -SimpleMatch "`"$Back`"" -Quiet)) { Write-Host "$d is not ${Back}: nothing moved" -ForegroundColor Yellow; continue }
    foreach ($p in $new) {
      $f = Join-Path $r $p; if (-not (Test-Path -LiteralPath $f)) { continue }
      $to = Join-Path "$r\logs\files-of-0.110.0" $p
      New-Item -ItemType Directory -Force -Path (Split-Path $to) | Out-Null
      Move-Item -LiteralPath $f -Destination $to -Force; $n++
    }
    Write-Host "${d}: $n files moved" -ForegroundColor Green
  }
}
}
```
`main` in the clone must still be 0.110.0. The list it finds:
- `brain`: `blend.py`, `blueprint_halls.py`, `character.py`, `cycle_calls.py`, `dig_owner.py`, `dig_stale.py`, `direct_line.py`, `dress_book.py`,
  `effect_ledger.py`, `effects/__init__.py`, `effects/_defence.py`, `effects/_ways.py`, `effects/armies_113.py`, `effects/army_1_7.py`,
  `effects/army_1_8.py`, `effects/army_5_7.py`, `effects/army_7_4.py`, `effects/armycap_workers.py`, `effects/barony_goods.py`,
  `effects/beastin_inside.py`, `effects/beasts_one_were.py`, `effects/beasts_rare_dangers.py`, `effects/beasts_seal_proof.py`,
  `effects/beasts_weres_spared.py`, `effects/birds_answered.py`, `effects/bolts_supply.py`, `effects/bridge_more.py`, `effects/brook_works.py`,
  `effects/cavern_far.py`, `effects/caverns_choke.py`, `effects/caverns_drop.py`, `effects/caverns_open.py`, `effects/caverns_wood.py`,
  `effects/cavopen_lost.py`, `effects/clothes_home.py`, `effects/court_grandplan.py`, `effects/craft_sake.py`, `effects/craft_sliders.py`,
  `effects/craft_squad_names.py`, `effects/crafts_bees.py`, `effects/crafts_cartline.py`, `effects/crafts_potash.py`, `effects/crafts_table.py`,
  `effects/defence_3_8.py`, `effects/defence_5_2.py`, `effects/defence_5_3.py`, `effects/defence_5_4.py`, `effects/defence_5_5.py`,
  `effects/defence_5_6.py`, `effects/dig_crew.py`, `effects/dig_finished.py`, `effects/dig_floors.py`, `effects/dig_works.py`, `effects/dress_3_2.py`,
  `effects/dress_3_2_metal.py`, `effects/errands_112_outcomes.py`, `effects/errands_1_13_away.py`, `effects/errands_1_13_turns.py`,
  `effects/errands_4_3.py`, `effects/errands_4_4.py`, `effects/floors_asdug.py`, `effects/floors_reuse.py`, `effects/food_113.py`,
  `effects/forums_bow_range.py`, `effects/freetime_soldiers.py`, `effects/friends_table.py`, `effects/gatekeep_111.py`, `effects/gauntlet_2_5.py`,
  `effects/gauntlet_5_1.py`, `effects/ground_other.py`, `effects/halls_mansions.py`, `effects/halls_show.py`, `effects/halls_showpieces.py`,
  `effects/hands_3_3.py`, `effects/hands_spread.py`, `effects/hatch_lids.py`, `effects/health_bodies.py`, `effects/health_care.py`,
  `effects/health_cheap_deaths.py`, `effects/health_old_forts.py`, `effects/health_soldiers.py`, `effects/health_wounded.py`, `effects/idle_3_10.py`,
  `effects/idle_4_8.py`, `effects/ledger_118.py`, `effects/loop_dump.py`, `effects/loops_2_6.py`, `effects/lurkers.py`, `effects/magma_works.py`,
  `effects/muster_111.py`, `effects/night_drill.py`, `effects/night_guard.py`, `effects/night_queue.py`, `effects/nobles_wagons.py`,
  `effects/oldstairs_cut.py`, `effects/onebeast_enough.py`, `effects/openfort.py`, `effects/orders_1_10.py`, `effects/orders_3_1.py`,
  `effects/orders_3_2.py`, `effects/orders_3_3.py`, `effects/people_children.py`, `effects/people_unhappy.py`, `effects/refdig_114.py`,
  `effects/report_base.py`, `effects/report_second.py`, `effects/ruler_honest.py`, `effects/ruler_menu.py`, `effects/ruler_stances.py`,
  `effects/ruler_works_111.py`, `effects/shorewell_lone_builder.py`, `effects/shorewell_repairs.py`, `effects/siegeway_114.py`,
  `effects/sliders_4_5.py`, `effects/sliders_7_2.py`, `effects/sliders_7_2_ends.py`, `effects/sliders_7_3.py`, `effects/soldiers_life.py`,
  `effects/speed_direct_line.py`, `effects/speed_faster_report.py`, `effects/speed_fights_at_100.py`, `effects/speed_save_wait.py`,
  `effects/stone_reach.py`, `effects/storeroom_room.py`, `effects/stores_bins.py`, `effects/stores_crafts_dyes.py`,
  `effects/stores_crafts_porcelain.py`, `effects/stores_crafts_toys.py`, `effects/stores_dress.py`, `effects/stores_fields.py`,
  `effects/stores_herd.py`, `effects/stores_sown.py`, `effects/stores_spare.py`, `effects/stores_table.py`, `effects/stores_zoo_show.py`,
  `effects/stores_zoo_training.py`, `effects/story_4_5_notes.py`, `effects/story_4_5_saga.py`, `effects/story_4_7_camera.py`, `effects/story_7_2.py`,
  `effects/story_7_3.py`, `effects/table_barrels.py`, `effects/taverns.py`, `effects/thrower_guard_first.py`, `effects/trade_more.py`,
  `effects/treefall_stair.py`, `effects/water_reserve.py`, `effects/water_said_once.py`, `effects/water_shaft_reach.py`,
  `effects/water_two_layers.py`, `effects/water_well_truth.py`, `effects/world_agreements.py`, `effects/world_court.py`,
  `effects/world_export_bans.py`, `effects/world_heirs.py`, `effects/world_homeland.py`, `effects/world_mandates.py`, `effects/world_peoples.py`,
  `effects/world_public_halls.py`, `effects/world_trade.py`, `features/f_agreements.py`, `features/f_alarm_test.py`, `features/f_asdug.py`,
  `features/f_barren.py`, `features/f_bays.py`, `features/f_beastbelow.py`, `features/f_beastgate.py`, `features/f_bees.py`, `features/f_cartline.py`,
  `features/f_cells.py`, `features/f_court.py`, `features/f_crafts.py`, `features/f_defence.py`, `features/f_dig_budget.py`, `features/f_dig_crew.py`,
  `features/f_dorm_reuse.py`, `features/f_dryland.py`, `features/f_finished.py`, `features/f_fire_deck.py`, `features/f_floors_last.py`,
  `features/f_flush_roof.py`, `features/f_freetime.py`, `features/f_friends.py`, `features/f_giveway.py`, `features/f_guest_way.py`,
  `features/f_habits.py`, `features/f_halls_forms.py`, `features/f_health.py`, `features/f_heirs.py`, `features/f_homeland.py`, `features/f_idle.py`,
  `features/f_inner_bridge.py`, `features/f_inner_core.py`, `features/f_library.py`, `features/f_links.py`, `features/f_lone_builder.py`,
  `features/f_lurkers.py`, `features/f_mandates.py`, `features/f_mansions.py`, `features/f_memorial_row.py`, `features/f_nofarm.py`,
  `features/f_ore_budget.py`, `features/f_ownworks.py`, `features/f_parley.py`, `features/f_peoples.py`, `features/f_potash.py`,
  `features/f_quarryway.py`, `features/f_quiet_beds.py`, `features/f_receiving.py`, `features/f_repairs.py`, `features/f_reuse.py`,
  `features/f_seal.py`, `features/f_seats.py`, `features/f_showhalls.py`, `features/f_showpieces.py`, `features/f_shrine.py`, `features/f_stages.py`,
  `features/f_stairs.py`, `features/f_stores.py`, `features/f_taverns.py`, `features/f_tradefeel.py`, `features/f_trademore.py`,
  `features/f_tradewide.py`, `features/f_wagon_way.py`, `features/f_walled_yards.py`, `features/f_wards.py`, `features/f_warway.py`,
  `features/f_water.py`, `features/f_water_safe.py`, `features/f_wonder.py`, `features/f_work_places.py`, `features/f_works_finish.py`,
  `features/f_zoo.py`, `fort_memory.py`, `fort_people.py`, `habit_events.py`, `habits.py`, `landmarks/chronicle_hall_2.json`,
  `landmarks/god_hall_2.json`, `landmarks/great_hall_2.json`, `late_years.py`, `long_run.py`, `lots.py`, `morning_night.py`, `morning_read.py`,
  `morning_report.py`, `new_version.py`, `night_drill.py`, `night_guard.py`, `night_long.py`, `night_plan.py`, `night_saves.py`,
  `overseer_presets.py`, `planner_agreements.py`, `planner_alarm_walled.py`, `planner_archers.py`, `planner_armoury.py`, `planner_army_round.py`,
  `planner_army_size.py`, `planner_bait_leave.py`, `planner_ban_memory.py`, `planner_barony.py`, `planner_barracks_left.py`, `planner_barren.py`,
  `planner_bays.py`, `planner_beast_below.py`, `planner_beast_gate.py`, `planner_beast_strike.py`, `planner_bees.py`, `planner_bench_crew.py`,
  `planner_bench_spread.py`, `planner_bolt_store.py`, `planner_bolt_supply.py`, `planner_bow_dose.py`, `planner_bow_range.py`,
  `planner_breach_lids.py`, `planner_breath_post.py`, `planner_bushes.py`, `planner_care_effect.py`, `planner_cartline.py`, `planner_cavern_choke.py`,
  `planner_cavern_wood.py`, `planner_cells.py`, `planner_children.py`, `planner_cistern_swim.py`, `planner_crafts.py`, `planner_defence.py`,
  `planner_defence_audit.py`, `planner_design_review.py`, `planner_dig_budget.py`, `planner_dormuse.py`, `planner_dress.py`, `planner_dryland.py`,
  `planner_ease.py`, `planner_enough.py`, `planner_errands.py`, `planner_far_rescue.py`, `planner_fire_deck.py`, `planner_flips.py`,
  `planner_flush_roof.py`, `planner_fort_type.py`, `planner_free_squad.py`, `planner_freetime.py`, `planner_friends.py`, `planner_fuel_now.py`,
  `planner_fuel_share.py`, `planner_gates_stranded.py`, `planner_gear_flasks.py`, `planner_glass.py`, `planner_guard_first.py`, `planner_guests.py`,
  `planner_habits.py`, `planner_hall_links.py`, `planner_halls_forms.py`, `planner_health_switch.py`, `planner_heirs.py`, `planner_held_thirst.py`,
  `planner_homeland.py`, `planner_idle_brake.py`, `planner_infection.py`, `planner_inner_bridge.py`, `planner_inner_core.py`, `planner_jail_small.py`,
  `planner_known.py`, `planner_lake_cistern.py`, `planner_landmark_report.py`, `planner_lastout.py`, `planner_led_on.py`,
  `planner_level_needed.py`, `planner_library_one.py`,
  `planner_loop_rests.py`, `planner_lurkers.py`, `planner_magma_orders.py`, `planner_mandates.py`, `planner_memorial_row.py`,
  `planner_metal_later.py`, `planner_minds_moves.py`, `planner_minds_pick.py`, `planner_minds_worn.py`, `planner_mission_outcomes.py`,
  `planner_missions_base.py`, `planner_missions_follow.py`, `planner_missions_party.py`, `planner_missions_stops.py`, `planner_missions_way.py`,
  `planner_muster_gate.py`, `planner_muster_march.py`, `planner_newfields.py`, `planner_nofarm.py`, `planner_off_duty.py`, `planner_one_were.py`,
  `planner_openfort.py`, `planner_order_hands.py`, `planner_order_life.py`, `planner_ore_budget.py`, `planner_ownworks.py`, `planner_parley.py`,
  `planner_peace_drill.py`, `planner_people_effect.py`, `planner_peoples.py`, `planner_petition_code.py`, `planner_petitions.py`,
  `planner_pieces_wait.py`, `planner_potash.py`, `planner_quarry_way.py`, `planner_quiet_beds.py`, `planner_recall_hold.py`, `planner_receiving.py`,
  `planner_refuse_again.py`, `planner_scribe.py`, `planner_seal_doors.py`, `planner_seal_proof.py`, `planner_seats.py`, `planner_shaft_reach.py`,
  `planner_shrine.py`, `planner_shut_in.py`, `planner_siege_hold.py`, `planner_siegecraft.py`, `planner_slider_deeds.py`, `planner_slider_ends.py`,
  `planner_slider_shows.py`, `planner_squad_arms.py`, `planner_squad_life.py`, `planner_squad_names.py`, `planner_squads_train.py`,
  `planner_stair_wall.py`, `planner_stairs_wide.py`, `planner_stock_word.py`, `planner_stone_way.py`, `planner_stone_word.py`,
  `planner_store_watch.py`, `planner_stores.py`, `planner_stress_years.py`, `planner_study.py`, `planner_table.py`, `planner_tables_ahead.py`,
  `planner_taverns.py`, `planner_trade_city.py`, `planner_trade_feel.py`, `planner_trade_more.py`, `planner_trade_wide.py`, `planner_trap_moves.py`,
  `planner_type_first.py`, `planner_type_work.py`, `planner_unforbid.py`, `planner_wagon_right.py`, `planner_waits.py`, `planner_walled_yards.py`,
  `planner_war_drill.py`, `planner_war_works.py`, `planner_wards.py`, `planner_water_said.py`, `planner_well_truth.py`, `planner_wells_layers.py`,
  `planner_wells_parts.py`, `planner_work_places.py`, `planner_workforce.py`, `planner_zoo.py`, `quiet_notes.py`, `refused_known.py`, `ruler_dry.py`,
  `ruler_honest.py`, `ruler_hurry.py`, `ruler_offers.py`, `ruler_page.py`, `ruler_ready.py`, `ruler_stance.py`, `saga_known.py`, `saga_news.py`,
  `saga_tales.py`, `save_wait.py`, `scenario_archers.py`, `scenario_brook.py`, `scenario_caverns.py`, `scenario_dangers.py`, `scenario_defence.py`,
  `scenario_dry.py`, `scenario_fetch.py`, `scenario_found.py`, `scenario_gauntlet.py`, `scenario_ground.py`, `scenario_hatch.py`, `scenario_lane.py`,
  `scenario_long.py`, `scenario_pace.py`, `scenario_scenes.py`, `scenario_short.py`, `scenario_staging.py`, `scenario_stair.py`,
  `scenario_switches.py`, `scenario_tail.py`, `scenario_thrower.py`, `scenario_waited.py`, `scenario_wayback.py`, `scenario_works.py`,
  `setup_check.py`, `stages_why.py`, `war_answers.py`, `war_events.py`, `war_ways.py`, `way_back.py`, `window_words.py`, `wonder.py`
- `lua`: `ai-action-book.lua`, `ai-agreements.lua`, `ai-archers.lua`, `ai-army-kinds.lua`, `ai-army.lua`, `ai-barony.lua`, `ai-bays.lua`,
  `ai-berserk-coming.lua`, `ai-berserk-party.lua`, `ai-berserk-wake.lua`, `ai-blueprints-halls.lua`, `ai-bodies-own.lua`, `ai-bodies.lua`,
  `ai-bolt-store.lua`, `ai-breach-lids.lua`, `ai-breach-watch.lua`, `ai-bridge-actions-lore.lua`, `ai-bridge-actions-stores.lua`, `ai-bridge-dry.lua`,
  `ai-bridge-state.lua`, `ai-build-hours.lua`, `ai-builder-cistern-ground.lua`, `ai-builder-farmlast.lua`, `ai-builder-farms-crops.lua`,
  `ai-builder-floors-keep.lua`, `ai-builder-floors-levels.lua`, `ai-builder-giveway.lua`, `ai-builder-halllinks.lua`, `ai-builder-halls-wide.lua`,
  `ai-builder-projects-start.lua`, `ai-builder-quarryway.lua`, `ai-builder-shafts.lua`, `ai-builder-sites-stairwell.lua`,
  `ai-builder-stages-reload.lua`, `ai-builder-stages.lua`, `ai-builder-stairs-second.lua`, `ai-builder-stairs-wide.lua`, `ai-builder-workplace.lua`,
  `ai-bush-leaves.lua`, `ai-cage-catch.lua`, `ai-camera-finds.lua`, `ai-camera-taste.lua`, `ai-cartline-plan.lua`, `ai-cavern-apart.lua`,
  `ai-cavern-junctions-walls.lua`, `ai-cavern-lids.lua`, `ai-cavern-news.lua`, `ai-cavern-open.lua`, `ai-cavern-site.lua`, `ai-cavern-way-build.lua`,
  `ai-cell-stock.lua`, `ai-cells.lua`, `ai-children.lua`, `ai-choke.lua`, `ai-cistern-drain.lua`, `ai-cistern-swim.lua`, `ai-core-plan.lua`,
  `ai-core.lua`, `ai-court-rooms.lua`, `ai-defence-audit.lua`, `ai-defence-breach.lua`, `ai-defence-plans.lua`, `ai-defence-works.lua`,
  `ai-depot-spot.lua`, `ai-dig-stale.lua`, `ai-far-rescue.lua`, `ai-farmfield.lua`, `ai-feat-asdug.lua`, `ai-feat-beastgate.lua`, `ai-feat-bees.lua`,
  `ai-feat-bench_crew.lua`, `ai-feat-cartline.lua`, `ai-feat-cells.lua`, `ai-feat-court.lua`, `ai-feat-crafts.lua`, `ai-feat-defence.lua`,
  `ai-feat-dig_crew.lua`, `ai-feat-dormuse.lua`, `ai-feat-finished.lua`, `ai-feat-fire_deck.lua`, `ai-feat-flush_roof.lua`, `ai-feat-freetime.lua`,
  `ai-feat-friends.lua`, `ai-feat-halls_forms.lua`, `ai-feat-health.lua`, `ai-feat-idle.lua`, `ai-feat-inner_bridge.lua`, `ai-feat-inner_core.lua`,
  `ai-feat-links.lua`, `ai-feat-lone_builder.lua`, `ai-feat-mansions.lua`, `ai-feat-memorial_row.lua`, `ai-feat-parley.lua`, `ai-feat-potash.lua`,
  `ai-feat-receiving.lua`, `ai-feat-repairs.lua`, `ai-feat-reuse.lua`, `ai-feat-ruler-stance.lua`, `ai-feat-seal.lua`, `ai-feat-seats.lua`,
  `ai-feat-showhalls.lua`, `ai-feat-showpieces.lua`, `ai-feat-shrine.lua`, `ai-feat-stages.lua`, `ai-feat-stairs.lua`, `ai-feat-stores.lua`,
  `ai-feat-taverns.lua`, `ai-feat-walled_yards.lua`, `ai-feat-wards.lua`, `ai-feat-water.lua`, `ai-feat-water_safe.lua`, `ai-feat-way_back.lua`,
  `ai-feat-work_places.lua`, `ai-feat-works_finish.lua`, `ai-feat-world.lua`, `ai-feat-zoo.lua`, `ai-field-clothes.lua`, `ai-fire-deck.lua`,
  `ai-floorhabit.lua`, `ai-floorlinks-find.lua`, `ai-floorlinks.lua`, `ai-flush-roof.lua`, `ai-full-hands.lua`, `ai-gate-first.lua`,
  `ai-gate-race.lua`, `ai-gate-soldier.lua`, `ai-gate-were.lua`, `ai-gates-links.lua`, `ai-gatewatch-split.lua`, `ai-giveway.lua`,
  `ai-glass-draft.lua`, `ai-goods-jobs.lua`, `ai-goods-piles.lua`, `ai-guests.lua`, `ai-hallforms.lua`, `ai-held-thirst.lua`, `ai-held-watch.lua`,
  `ai-inner-bridge.lua`, `ai-inner-game.lua`, `ai-inner-plan.lua`, `ai-inner-watch.lua`, `ai-killers-hold.lua`, `ai-labor-trim.lua`,
  `ai-lake-cistern-seal.lua`, `ai-lake-cistern-step.lua`, `ai-lake-cistern.lua`, `ai-leash.lua`, `ai-lure-gate.lua`, `ai-lurkers.lua`,
  `ai-lying-clear.lua`, `ai-magma-orders.lua`, `ai-mandates.lua`, `ai-meal-stacks.lua`, `ai-memorial-row.lua`, `ai-minds-ledger.lua`,
  `ai-minds-moves.lua`, `ai-minds-why.lua`, `ai-mine-branch-game.lua`, `ai-mine-branch.lua`, `ai-mine-breach-game.lua`, `ai-mine-breach.lua`,
  `ai-mine-egress.lua`, `ai-mine-recall-game.lua`, `ai-mine-recall.lua`, `ai-mission-send-errands.lua`, `ai-mood-keep.lua`, `ai-muster-call.lua`,
  `ai-muster-march.lua`, `ai-overseer-settings-presets.lua`, `ai-quiet.lua`, `ai-receiving-plan.lua`, `ai-receiving.lua`, `ai-refuge-alarm.lua`,
  `ai-scenario-beyond.lua`, `ai-scenario-brook.lua`, `ai-scenario-dangers.lua`, `ai-scenario-dry.lua`, `ai-scenario-fetch.lua`,
  `ai-scenario-hatch.lua`, `ai-scenario-how.lua`, `ai-scenario-hurry.lua`, `ai-scenario-lane.lua`, `ai-scenario-people.lua`, `ai-scenario-prey.lua`,
  `ai-scenario-reach.lua`, `ai-scenario-scenes.lua`, `ai-scenario-short.lua`, `ai-scenario-stair.lua`, `ai-scenario-thrower.lua`,
  `ai-scenario-waited.lua`, `ai-scenario-works.lua`, `ai-seal-doors.lua`, `ai-seats.lua`, `ai-shaft-reach.lua`, `ai-shafts.lua`, `ai-shrine.lua`,
  `ai-siege-way.lua`, `ai-siege-wild.lua`, `ai-society-fill.lua`, `ai-society-study.lua`, `ai-soldiers.lua`, `ai-span-safe.lua`, `ai-spare-melt.lua`,
  `ai-stages-book.lua`, `ai-stages-ways.lua`, `ai-stages.lua`, `ai-stair-cut.lua`, `ai-stair-plug.lua`, `ai-stair-wall.lua`, `ai-stock-word.lua`,
  `ai-stone-way.lua`, `ai-store-watch.lua`, `ai-swim.lua`, `ai-threats-cells.lua`, `ai-threats-weather.lua`, `ai-thrower-feed.lua`,
  `ai-thrower-fire.lua`, `ai-thrower-hand.lua`, `ai-thrower.lua`, `ai-trade-choose.lua`, `ai-trade-feel.lua`, `ai-trap-moves.lua`,
  `ai-tree-stair.lua`, `ai-unit-kinds.lua`, `ai-units-kept.lua`, `ai-wagon-way.lua`, `ai-walled-yards.lua`, `ai-wards.lua`, `ai-watches.lua`,
  `ai-water-drain.lua`, `ai-water-safe-works.lua`, `ai-water-safe.lua`, `ai-water-second-gate.lua`, `ai-waterworks-brook.lua`,
  `ai-waterworks-pump.lua`, `ai-waterworks-report.lua`, `ai-well-safety-rescue.lua`, `ai-well-safety-seal.lua`, `ai-weres-vaults.lua`,
  `ai-wet-ways.lua`, `ai-wild-folk.lua`, `ai-worksteps.lua`, `ai-wounded.lua`
- `docs`: `bench-0.109.4.md`, `bench-0.109.5.md`, `bench-0.110.0.md`, `clear-out-plan.md`, `community.md`, `defence-design.md`,
  `embark-saves-0118.md`, `fort-types.md`, `gauntlet.md`, `idle-rules-0118.md`, `img/defence-four-forts.png`, `img/defence-gate-plan.png`,
  `img/defence-section.png`, `img/spaces-hallways.png`, `img/spaces-levels.png`, `img/spaces-mix.png`, `img/spaces-stairs.png`,
  `inbox-marks-0117.json`, `inbox-triage-0117.md`, `install-0118.md`, `layout-build-plan.md`, `layout-research-plan.md`, `layout-rules.md`,
  `night-check.md`, `night-plan-0117.json`, `night-plan-example.json`, `night-queue.md`, `peaceful-fort.md`, `plan-state-0118.md`, `probes.md`,
  `release-plan.md`, `sliders-hollow.md`, `spaces-design.md`, `strange-moods.md`, `unseen.md`, `upgrade.md`, `water-works-dry.md`; `tests`:
  `berserk_hunts.json`, `berserk_hunts.py`, `brook_world.py`, `deaths117_util.py`, `defence_world.py`, `embark_gates.lua`, `embark_world.py`,
  `fixtures/army_run200.json`, `fixtures/df_probe_fields_53_17.json`, `fixtures/errands_screens.json`, `fixtures/f1072/a-y257-winter.json.gz`,
  `fixtures/f110/answers.json.gz`, `fixtures/f110/deaths.json`, `fixtures/f110/health_run200.json`, `fixtures/f110/known-loops.json`,
  `fixtures/f110/night-actions.json`, `fixtures/f110/night-notes.json.gz`, `fixtures/f110/night-sagas.json.gz`,
  `fixtures/f110/ruler-257-winter.json.gz`, `fixtures/f110/ruler-258-summer.json.gz`, `fixtures/f110/states/a-y252-autumn.json.gz`,
  `fixtures/f110/states/a-y254-winter.json.gz`, `fixtures/f110/states/a-y256-autumn.json.gz`, `fixtures/f110/states/b-y253-winter.json.gz`,
  `fixtures/f110/states/c-y251-winter.json.gz`, `fixtures/f110/states/c-y254-winter.json.gz`, `fixtures/f110/states/f-y253-summer.json.gz`,
  `fixtures/f110/states/f-y256-autumn.json.gz`, `fixtures/f110/states/g-y257-autumn.json.gz`, `fixtures/f110/states/g-y257-summer.json.gz`,
  `fixtures/f110/stores-run200.json`, `fixtures/f111/crafts-game1.json`, `fixtures/f111/magma-b-y257-water.json`,
  `fixtures/f112/alarms_six_years.json`, `fixtures/f112/report_shape.json.gz`, `fixtures/f113/benches.json`,
  `fixtures/f114/states/game4-y257-autumn.json.gz`, `fixtures/f114_upgrade/a-memory.json.gz`, `fixtures/f114_upgrade/a-report.json.gz`,
  `fixtures/f114_upgrade/b-memory.json.gz`, `fixtures/f114_upgrade/b-report-0.110.json.gz`, `fixtures/f114_upgrade/b-report-0.118.json.gz`,
  `fixtures/f114_upgrade/b-report.json.gz`, `fixtures/f114_upgrade/c-memory.json.gz`, `fixtures/f114_upgrade/c-report.json.gz`,
  `fixtures/f114_upgrade/config-0.109.3.json`, `fixtures/f114_upgrade/f-memory.json.gz`, `fixtures/f114_upgrade/f-report.json.gz`,
  `fixtures/f115/found-y251-spring.json.gz`, `fixtures/f116/found-250-summer.json`, `fixtures/f116/found-mine-y250-autumn.json.gz`,
  `fixtures/f116/found-warhold-y250-autumn.json.gz`, `fixtures/f116/merchant-084710.json.gz`, `fixtures/f117/b-y255-summer.json.gz`,
  `fixtures/f117/c-y253-spring.json.gz`, `fixtures/f117/cistern-0116.lua.gz`, `fixtures/f117/deaths.json`, `fixtures/f117/library_night.json`,
  `fixtures/f118/acted-rules.json`, `fixtures/f118/farmless_mine_winter250.json.gz`, `fixtures/f118/moods_night.json`,
  `fixtures/f119/odds_army6.json`, `fixtures/f120/brook1.embark.json.gz`, `fixtures/f120/goblins1.embark.json.gz`,
  `fixtures/f120/links-streets.json.gz`, `fixtures/f120/oldb.embark.json.gz`, `fixtures/f120/region4.embark.json.gz`,
  `fixtures/f120/volcano1.embark.json.gz`, `fixtures/lurkers_game2.json`, `fixtures/morning_night_24dec.json.gz`, `fixtures/ruler_pace_runs.json`,
  `g1_surface.lua`, `inner_world.py`, `night_fakes.py`, `power_world.py`, `probe_pc.py`, `probe_world.py`, `test_116b_beast_beyond.py`,
  `test_116b_forts_found.py`, `test_116b_gates_lying.py`, `test_116b_hatch_scenes.py`, `test_116b_likeness_played.py`, `test_116b_meals_rot.py`,
  `test_116b_people_counts.py`, `test_116b_refuge_send.py`, `test_116b_ways_watch.py`, `test_116c_barracks_beside.py`, `test_116c_barracks_drill.py`,
  `test_116c_barracks_outside.py`, `test_116c_brawls_watches.py`, `test_116c_digs_turn.py`, `test_116c_late_food.py`, `test_116c_merchant_goods.py`,
  `test_116c_refusals_known.py`, `test_116c_slow_pace.py`, `test_116c_swimin_cistern.py`, `test_116c_swimin_gates.py`, `test_116d_bridge_lying.py`,
  `test_116d_people_counts.py`, `test_116d_refuge_findings.py`, `test_116d_stores_goods.py`, `test_116d_swim_verdicts.py`,
  `test_116e_cavern_verdicts.py`, `test_116e_cistern_swim.py`, `test_116e_refuge_findings.py`, `test_116e_works_findings.py`,
  `test_117b_bench_read.py`, `test_117b_economy_fuel.py`, `test_117b_people_lanes.py`, `test_117b_works_between.py`, `test_117c_mendA_bench.py`,
  `test_117c_mendA_core.py`, `test_117c_mendB_reads.py`, `test_117d_mendC_bench.py`, `test_117d_mendC_core.py`, `test_117d_mendD_brain.py`,
  `test_117d_mendD_lua.py`, `test_118b_building_order.py`, `test_118b_core_reviews.py`, `test_118b_defence_porch.py`, `test_118b_people_joined.py`,
  `test_118b_work_counts.py`, `test_118b_work_crew.py`, `test_118c_beds_first.py`, `test_118c_launch_whole.py`, `test_118c_long_run.py`,
  `test_118c_many_games.py`, `test_118c_plan_state.py`, `test_118c_replay_short_play.py`, `test_118c_tables_turns.py`, `test_118c_tables_way.py`,
  `test_118c_trace_scenes.py`, `test_118c_weight_limit.py`, `test_118c_years_depot.py`, `test_118d_bait_alone.py`, `test_118d_brook_mechanisms.py`,
  `test_118d_brook_shaft.py`, `test_118d_choke_hold.py`, `test_118d_drop_waydoor.py`, `test_118d_siege_army.py`, `test_118d_siege_breach.py`,
  `test_118d_siege_gather.py`, `test_118d_years3_brain.py`, `test_118d_years3_shaft.py`, `test_118d_years3_sheet.py`, `test_118e_leak_scene.py`,
  `test_118e_mood_jail.py`, `test_118e_mood_spoil.py`, `test_118e_step_gate.py`, `test_118e_wirrig_drying.py`, `test_118e_wjob_magma_orders.py`,
  `test_118e_wreserve_gallery.py`, `test_118f_dead_whole.py`, `test_118f_long_bench.py`, `test_118f_long_keeper.py`, `test_118f_merchant_pool.py`,
  `test_118f_merchant_trade.py`, `test_118f_up_memory.py`, `test_118f_up_restart.py`, `test_118g_fight_asks.py`, `test_118g_fight_gallery.py`,
  `test_118g_fight_scenes.py`, `test_118g_fight_told.py`, `test_118g_fight_way_watch.py`, `test_118g_flow_bench.py`, `test_118g_flow_feeder.py`,
  `test_118g_flow_replan.py`, `test_118g_lever_first.py`, `test_118g_lever_hatch.py`, `test_118g_lure_door.py`, `test_118g_lure_reads.py`,
  `test_118g_sites_brook.py`, `test_118g_sites_tree.py`, `test_118g_sites_works.py`, `test_118h_armies_march.py`, `test_118h_armies_orders.py`,
  `test_118h_armies_scene.py`, `test_118h_armies_silk.py`, `test_118h_beds2_crew.py`, `test_118h_beds2_pool.py`, `test_118h_crash_two_caravans.py`,
  `test_118h_mine_field.py`, `test_118h_mine_gather.py`, `test_118h_range_feed.py`, `test_118h_years2_meal_place.py`,
  `test_118h_years2_pieces_orders.py`, `test_118h_years2_well_search.py`, `test_118i_choose_freed.py`, `test_118i_choose_line.py`,
  `test_118i_prey_room.py`, `test_118m_bench_judges.py`, `test_118m_building_mends.py`, `test_118m_core_readers.py`, `test_118m_defence_readers.py`,
  `test_118m_people_findings.py`, `test_118m_work_readers.py`, `test_118n_bench_judges.py`, `test_118n_building_mends.py`,
  `test_118n_core_readers.py`, `test_118n_defence_readers.py`, `test_118n_people_findings.py`, `test_118n_work_readers.py`,
  `test_118o_bench_judges.py`, `test_118o_bench_scenes.py`, `test_118o_building_mends.py`, `test_118o_core_cut_off.py`, `test_118o_core_feed.py`,
  `test_118o_core_sky.py`, `test_118o_defence_kill_list.py`, `test_118o_people_mends.py`, `test_118o_thrower_chain.py`, `test_118o_work_mends.py`,
  `test_118p2_seal_pocket.py`, `test_118p2_trade_feel.py`, `test_118p_bench_readers.py`, `test_118p_brain.py`, `test_118p_building.py`,
  `test_118p_core_readers.py`, `test_118p_people.py`, `test_118p_shaft.py`, `test_118p_sheet.py`, `test_118p_work_memory.py`,
  `test_118p_work_orders.py`, `test_118q_a_defence.py`, `test_118q_a_works.py`, `test_118q_b_scenes.py`, `test_118q_court_title.py`,
  `test_118q_crafts_ends.py`, `test_118q_halls_small.py`, `test_118q_oldage_field.py`, `test_118q_ore.py`, `test_118q_speed_watches.py`,
  `test_118q_wounded_fate.py`, `test_118s_court.py`, `test_118s_crafts_readers.py`, `test_118s_halls_beside.py`, `test_118s_hands_readers.py`,
  `test_118s_oldage.py`, `test_118s_ore.py`, `test_118s_wounded_read.py`, `test_118t_dig.py`, `test_118t_food_read.py`, `test_118t_gates_readers.py`,
  `test_118t_people_readers.py`, `test_118t_squads_bolts.py`, `test_118t_squads_peace.py`, `test_118t_squads_rooms.py`, `test_118t_trade_readers.py`,
  `test_118u_bench_readers.py`, `test_118u_building.py`, `test_118u_core.py`, `test_118u_defence_readers.py`, `test_118u_people_readers.py`,
  `test_118u_work_readers.py`, `test_118v_artifacts_moods_and_halls.py`, `test_118v_beasts_mends.py`, `test_118v_bench_goes_on.py`,
  `test_118v_bench_verdicts.py`, `test_118v_bridge_effect.py`, `test_118v_camera_panel.py`, `test_118v_camera_sees.py`, `test_118v_gear_waits.py`,
  `test_118v_growth_room.py`, `test_118v_layout_depotway.py`, `test_118v_layout_retries.py`, `test_118v_offence_home.py`,
  `test_118v_offence_targets.py`, `test_118v_supervise_unseen.py`, `test_118w_caverns_mends.py`, `test_118w_cycle_holds.py`,
  `test_118w_dead_readers.py`, `test_118w_messenger_twice.py`, `test_118w_siege_holdfast.py`, `test_118w_stores_keep.py`, `test_118w_water_waits.py`,
  `test_118w_world_outside.py`, `test_118x_army.py`, `test_118y_after-long_verdicts.py`, `test_118y_after_scenes_verdicts.py`,
  `test_118y_alarm_length.py`, `test_118y_buckets_tank.py`, `test_118y_building_dining.py`, `test_118y_building_waits.py`,
  `test_118y_callsoldier_gate.py`, `test_118y_cavernfetch_scene.py`, `test_118y_choosing_holds.py`, `test_118y_corner_gate.py`,
  `test_118y_defence_brokengate.py`, `test_118y_defence_readers.py`, `test_118y_farrescue_lock.py`, `test_118y_farrescue_tree.py`,
  `test_118y_fights_small.py`, `test_118y_furniture_place.py`, `test_118y_gates_pocket.py`, `test_118y_gates_slow_beast.py`,
  `test_118y_gates_ways.py`, `test_118y_idlecraft_brake.py`, `test_118y_industry_hauls.py`, `test_118y_keeper_ways.py`, `test_118y_plug_root.py`,
  `test_118y_r-army_whole.py`, `test_118y_r-caverns_mends.py`, `test_118y_r-dead_joined.py`, `test_118y_r-goods_dump.py`,
  `test_118y_r-water_links.py`, `test_118y_rescue_tree.py`, `test_118y_rescue_ways.py`, `test_118y_sickness_poison.py`, `test_118y_skill_quiver.py`,
  `test_118y_society_burial.py`, `test_118y_society_readers.py`, `test_118y_wells_rescue.py`, `test_118y_wells_winter.py`,
  `test_118y_y-visitors_beds.py`, `test_118y_y-visitors_thieves.py`, `test_118y_y-waterworks_waits.py`, `test_118z_below_plug.py`,
  `test_118z_danger_joined.py`, `test_118z_danger_pocket.py`, `test_118z_goods_together.py`, `test_118z_water_joined.py`, `test_c4_memorial_row.py`,
  `test_e1_library_choice.py`, `test_e1_library_loader.py`, `test_e2_hall_check.py`, `test_e3_tall_halls.py`, `test_f1_fire_deck.py`,
  `test_f2_walled_yards.py`, `test_f3_flush_roof.py`, `test_g1_bench_depot_occupancy.py`, `test_g1_mine_seam.py`, `test_g1_shrine_memorial.py`,
  `test_g1_surface.py`, `test_mine_branch.py`, `test_mine_breach.py`, `test_mine_recall.py` and the new `test_110_*.py`, `test_111_*.py`,
  `test_112_*.py`, `test_113_*.py`, `test_114_*.py`, `test_115_*.py`, `test_116_*.py`, `test_117_*.py`, `test_118_*.py`, `test_119_*.py`,
  `test_120_*.py`, `test_1094_*.py`, `test_1095_*.py`

- Round 2 `lua`: `ai-dry-front-claims.lua`, `ai-dry-front-plan.lua`, `ai-feat-siege_aftermath.lua`, `ai-ore-monument.lua`.
- Round 3 brain: `features/f_apron_canopy.py`, `features/f_cottage_court.py`, `features/f_dry_front.py`,
  `features/f_ore_monument.py`, `features/f_prayer_access.py`, `features/f_sheltered_hives.py`, `features/f_slow_years.py`,
  `planner_apron_canopy.py`, `planner_cottage_court.py`, `planner_dry_front.py`, `planner_ore_monument.py`,
  `planner_ready_bolts.py`, `planner_sheltered_hives.py`, `planner_slow_years.py`, `planner_trade_siege_lane.py`.
- Round 3 lua: `ai-apron-canopy.lua`, `ai-builder-live-rock.lua`, `ai-cottage-court.lua`, `ai-dry-front-game.lua`,
  `ai-dry-front.lua`, `ai-feat-apron_canopy.lua`, `ai-feat-cottage_court.lua`, `ai-feat-dry_front.lua`,
  `ai-feat-ore_monument.lua`, `ai-feat-sheltered_hives.lua`, `ai-ready-bolts.lua`, `ai-sheltered-hives.lua`,
  `ai-trade-siege-lane.lua`, `probes/probe-infant-carriers.lua`.
- Round 3 probe brain: `scenario_p3.py`, `scenario_p4.py`, `scenario_pr1.py`, `scenario_pr2.py`, `scenario_pr6.py`,
  `scenario_pr7.py`, `scenario_probe.py`, `scenario_probe_fake.py`, `scenario_probe_ground.py`, `scenario_probe_services.py`,
  `scenario_probe_trade.py`.
- Round 3 probe lua: `ai-scenario-p3.lua`, `ai-scenario-p4.lua`, `ai-scenario-pr1.lua`, `ai-scenario-pr2.lua`,
  `ai-scenario-pr5-defence.lua`, `ai-scenario-pr5-ground.lua`, `ai-scenario-pr5.lua`, `ai-scenario-pr6.lua`,
  `ai-scenario-pr7-ground.lua`, `ai-scenario-pr7-read.lua`, `ai-scenario-pr7-views.lua`, `ai-scenario-pr7.lua`,
  `ai-scenario-probe-services.lua`, `ai-scenario-probe.lua`.
- F28 `lua`: `ai-trade-legal.lua`.
- A3 and F28 `tests`: `test_a3_pr6_custody.py`, `test_f28_trade_legal.py`.
- Round 2 `tests`: `test_blueprint_preview.py`, `test_dry_front_claims.py`, `test_dry_front_plan.py`, `test_event_atlas.py`,
  `test_m2_gear_inventory.py`, `test_m3_report_ammo.py`, `test_preflight.py`, `test_round2_announcement_tail.py`,
  `test_round2_bird_citizens.py`, `test_round2_bone_counts.py`, `test_round2_bridge_logging.py`, `test_round2_ghost_reader.py`,
  `test_round2_ore_reservation.py`, `test_siege_aftermath.py`.

**What 0.110.0 adds** to a fort, and what lets it go:

| Held in the fort | Left as it is, 0.109.3 | Undone by |
| --- | --- | --- |
| Digging, halls and bench crews: dwarves on "only assigned jobs", other labours taken off | doesn't know the halls and bench crews: those dwarves would do nothing else for good | `way_back` |
| Soldiers on free days: all their labours off (0.113) | nothing gives them back | `way_back` |
| A soldier's own order to a place inside a gate (0.111, 0.113); a squad whose barracks is lent (0.111) or of which a part trains (0.111) | he stands there for good; the squad trains less or nowhere | `way_back` |
| Children let off chores (0.115) | they stay so | `way_back` |
| The work leash (a burrow) | has it off as shipped, and its members stay in | `way_back` |
| Silk, glass and shells forbidden until a mood | never lets them go | `way_back` |
| Zones asleep under an opening being dug; a shop shut for its renewal | they stay shut | `way_back` |
| Walls at the seal's doors | the caverns stay shut behind them | `way_back` (masons, some days) |
| The lake cistern's floodgate open; bucket tanks left empty | **nobody shuts the gate** | `way_back` |
| Refuge and second line raised, the gallery's hatch open (all off as shipped) | people cut off, or a hole open | `way_back` |
| Squads with maces or spears | hands them the fort's weapon again when enough lie spare | nothing |
| A vampire in a cell | not tried: look at `killers.cells` first | ask Claude |
| Kitchen skill, bin and clothing settings, trees marked, joined rooms, archers' room, bolt thrower, gatehouse cages, statues | stand and do no harm | nothing |
| (0.118) "Only farmers harvest", kept while the digging crew works | nobody else ever harvests again | `way_back`, with the crew |
| (0.118) An order tied to one magma shop; a stack of bolts kept for the bolt thrower; an animal chained in the bait room outside | stand and do no harm | nothing |
| Records (`ai-overseer/...` in the save, `ext` in the AI's memory) | passed over | nothing |

"Do now" flags, smoothing marks and moved benches: 0.109.3 has them too.

## Further back
To 0.109.1 (`c0c77379`) or 0.109.0 (`f01f755a`): first back to 0.109.3 as above, then this file at commit `6b0f949a`, which has their steps. The acts it needs, each still one of the bridge's: `{"type":"cistern_step","shut":true}`, `{"type":"killer_cell","units":[]}` (last, paused, saved at once), `{"type":"free_miners"}`, `{"type":"arrivals_leash","on":false}`.
