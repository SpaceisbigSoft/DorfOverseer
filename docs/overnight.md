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
  if ($diff.Count) { Write-Host "Not copied: $($diff.Name -join ', ')" -ForegroundColor Red } else { Write-Host "13 launcher files in place; the old ones are in $Keep" -ForegroundColor Green }
}
}
```
This does not install the watchdog.

## 3. Start
One fort first, for about 10 minutes: 0.110.0 has never played a real fort, nor have 0.109.1 to 0.109.5; 0.109.0 played these four the night of 24 Dec.
```powershell
& 'C:\Users\skulr\Documents\Start keeper F.bat'
```
Run block 4. When fort F shows `Connected: bridge 0.110.0` and several `proposal(s)` lines and no `Traceback` or `nothing is acted on`, start the rest (F is left running):
```powershell
& 'C:\Users\skulr\Documents\Start keepers.bat'
```
It starts A, B and C (F runs already); D and E show "rests": `DF-AI\logs\forts-on.txt` holds the letters of the forts that run. The keepers start 3 seconds apart, then each opens its own game and loads its newest whole save (some minutes for all). Leave the window open.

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

**New on the first days, and right** (the four forts' memory and last seasonal reports through the new planner; not seen in a game):
- **The smoothing:** the oldest jobs over 4 a grown dwarf are set aside, 800 a game day at most: about 6 days for F (4,294 open). They are in the save, marked again later. A short stop may show at each.
- **A:** the green squad 211 becomes a second crossbow squad at once (a flock of 5 birds was there).
- **C:** a field of 30 tiles under the sky, more kinds of drink planted, paper bound into quires. **F:** quires.
- Old beds, doors and workshops get built, 20 a day at most: the smoothing marks under them are cleared.
- The work leash is no longer asked for (it failed in every fort); `"arrivals_leash_on": true` in a fort's `config.json` turns it on.
- With birds about, work near the gates rather than shut gates.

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
python "$R\brain\ruler_night.py" before --want 0.110.0 --hours 9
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

**The tokens:** the ruler may use 90% of the cap, 135,000 **a calendar day**, so a night over midnight can use two days' worth. The whole fort plays on when they are gone.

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

## Back to 0.109.1
0.109.1's planner reads the AI's memory as 0.109.2 wrote it: tried with the four forts' memory and seasonal reports (of 0.109.0's night), no crash, nothing lost. 0.109.1's Lua was tried on what 0.109.2 leaves in a save, on made-up forts only. Two things it would not take back, so they are undone first, with 0.109.2 still in place. Neither was in any of the four forts after the night of 24 Dec (no killer in a cell, no cistern): most likely there is nothing to undo.

1. Stop every keeper (S). **Leave the games open.** Nobody berserk and no alarm up: let either end first, with the game running. The shelter tiles painted round people then come out by themselves, within 25 ticks of his end (saved before that, they stay until 0.109.1 draws the shelter anew).
2. Ask Claude to run the way back. In each open fort, through the bridge (`act`), in this order:
   - Only with a cistern whose floodgate is open (`water.cistern_status`: `gate` open; not at `stage` opening): `{"type":"cistern_step","shut":true}`. A lever linked anew stands the wrong way round: 0.109.1's first emergency pull would answer "shut" and leave the water running. Refused with "no cistern lever linked now": `{"type":"cistern_step","relink":true}`, again until it is linked, then the shut. 0.109.1 opens it again by itself when it wants water.
   - Only with a killer in a cell (`killers.cells`), **last, the game paused, and saved at once after**: `{"type":"killer_cell","units":[]}`. **Not to be left out there:** 0.109.2 gives a cell two piles, linked to the AI's food piles. 0.109.1 counts one of them only (it reads "no meals" and opens the doors for more), and when it frees the cell it leaves the meals' pile behind and the food piles linked to a pile that is gone; what DF does with such a link is not known, a crash is possible. The act **lets the killers out**; 0.109.1 locks them up again.
3. Save and close every game yourself.
4. Ask Claude to deliver 0.109.1 (the runner's `deliver` with base = 0.110.0's commit, head = `c0c77379`, then `verify`).
5. A delivery never removes a file: 0.110.0's new ones stay behind (0.109.2 was never installed: its files count among them). 0.109.1 plays on with them, but says `feature decor not loaded`, and the next release that changes one stops with "files changed by hand". This moves them aside, into each folder's `logs`:
```powershell
& {
$Back = '0.109.1'; $Commit = 'c0c77379'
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
- `brain`: `character.py`, `dig_owner.py`, `effect_ledger.py`, `effects/__init__.py`, `effects/_defence.py`, `effects/_ways.py`, `effects/army_1_7.py`, `effects/army_1_8.py`, `effects/army_5_7.py`, `effects/army_7_4.py`, `effects/beasts_one_were.py`, `effects/beasts_rare_dangers.py`, `effects/beasts_seal_proof.py`, `effects/beasts_weres_spared.py`, `effects/birds_answered.py`, `effects/caverns_choke.py`, `effects/caverns_drop.py`, `effects/caverns_open.py`, `effects/caverns_wood.py`, `effects/defence_3_8.py`, `effects/defence_5_2.py`, `effects/defence_5_3.py`, `effects/defence_5_4.py`, `effects/defence_5_5.py`, `effects/defence_5_6.py`, `effects/dig_crew.py`, `effects/dig_finished.py`, `effects/dig_floors.py`, `effects/dig_works.py`, `effects/errands_1_13_away.py`, `effects/errands_1_13_turns.py`, `effects/errands_4_3.py`, `effects/errands_4_4.py`, `effects/gauntlet_2_5.py`, `effects/gauntlet_5_1.py`, `effects/halls_mansions.py`, `effects/halls_show.py`, `effects/halls_showpieces.py`, `effects/health_bodies.py`, `effects/health_care.py`, `effects/health_cheap_deaths.py`, `effects/health_soldiers.py`, `effects/health_wounded.py`, `effects/idle_3_10.py`, `effects/idle_4_8.py`, `effects/loop_dump.py`, `effects/night_drill.py`, `effects/night_guard.py`, `effects/night_queue.py`, `effects/orders_1_10.py`, `effects/orders_3_1.py`, `effects/orders_3_2.py`, `effects/orders_3_3.py`, `effects/report_base.py`, `effects/report_second.py`, `effects/ruler_honest.py`, `effects/ruler_menu.py`, `effects/ruler_stances.py`, `effects/speed_faster_report.py`, `effects/speed_fights_at_100.py`, `effects/stores_bins.py`, `effects/stores_crafts_dyes.py`, `effects/stores_crafts_porcelain.py`, `effects/stores_crafts_toys.py`, `effects/stores_dress.py`, `effects/stores_fields.py`, `effects/stores_herd.py`, `effects/stores_sown.py`, `effects/stores_spare.py`, `effects/stores_table.py`, `effects/stores_zoo_show.py`, `effects/stores_zoo_training.py`, `effects/story_4_5_notes.py`, `effects/story_4_5_saga.py`, `effects/story_4_7_camera.py`, `effects/story_7_2.py`, `effects/story_7_3.py`, `effects/water_reserve.py`, `effects/water_said_once.py`, `effects/water_shaft_reach.py`, `effects/water_two_layers.py`, `effects/water_well_truth.py`, `effects/world_court.py`, `effects/world_mandates.py`, `effects/world_public_halls.py`, `effects/world_trade.py`, `features/f_court.py`, `features/f_crafts.py`, `features/f_decor.py`, `features/f_defence.py`, `features/f_dig_crew.py`, `features/f_fightrec.py`, `features/f_finished.py`, `features/f_floors_last.py`, `features/f_health.py`, `features/f_idle.py`, `features/f_mandates.py`, `features/f_mansions.py`, `features/f_parley.py`, `features/f_seal.py`, `features/f_showhalls.py`, `features/f_showpieces.py`, `features/f_stores.py`, `features/f_tradewide.py`, `features/f_water.py`, `features/f_works_finish.py`, `features/f_zoo.py`, `fort_people.py`, `morning_read.py`, `morning_report.py`, `night_drill.py`, `night_guard.py`, `night_long.py`, `night_saves.py`, `planner_armoury.py`, `planner_army_size.py`, `planner_barracks_left.py`, `planner_bench_crew.py`, `planner_care_effect.py`, `planner_carry.py`, `planner_cavern_choke.py`, `planner_cavern_wood.py`, `planner_crafts.py`, `planner_defence.py`, `planner_defence_audit.py`, `planner_errands.py`, `planner_fight_record.py`, `planner_flips.py`, `planner_fuel_now.py`, `planner_gate_fails.py`, `planner_health_switch.py`, `planner_lake_cistern.py`, `planner_mandates.py`, `planner_missions_base.py`, `planner_missions_follow.py`, `planner_missions_stops.py`, `planner_missions_way.py`, `planner_off_duty.py`, `planner_one_were.py`, `planner_order_hands.py`, `planner_order_life.py`, `planner_parley.py`, `planner_petitions.py`, `planner_scribe.py`, `planner_seal_doors.py`, `planner_seal_proof.py`, `planner_shaft_reach.py`, `planner_siege_hold.py`, `planner_siege_spot.py`, `planner_slider_shows.py`, `planner_squad_arms.py`, `planner_squads_train.py`, `planner_stock_word.py`, `planner_stone_word.py`, `planner_stores.py`, `planner_trade_wide.py`, `planner_waits.py`, `planner_water_said.py`, `planner_well_truth.py`, `planner_wells_layers.py`, `planner_zoo.py`, `quiet_notes.py`, `ruler_honest.py`, `ruler_hurry.py`, `ruler_night.py`, `ruler_offers.py`, `ruler_stance.py`, `saga_tales.py`, `save_first.py`, `scenario_caverns.py`, `scenario_dangers.py`, `scenario_gauntlet.py`, `scenario_ground.py`, `scenario_long.py`, `scenario_siegerun.py`
- `lua`: `ai-action-book.lua`, `ai-army.lua`, `ai-barony.lua`, `ai-berserk-coming.lua`, `ai-berserk-near.lua`, `ai-berserk-wake.lua`, `ai-bodies.lua`, `ai-breach-watch.lua`, `ai-camera-taste.lua`, `ai-carry.lua`, `ai-cavern-open.lua`, `ai-cavern-site.lua`, `ai-choke.lua`, `ai-defence-audit.lua`, `ai-defence-breach.lua`, `ai-defence-plans.lua`, `ai-defence-works.lua`, `ai-depot-spot.lua`, `ai-feat-bench_crew.lua`, `ai-feat-court.lua`, `ai-feat-crafts.lua`, `ai-feat-decor.lua`, `ai-feat-defence.lua`, `ai-feat-dig_crew.lua`, `ai-feat-finished.lua`, `ai-feat-health.lua`, `ai-feat-idle.lua`, `ai-feat-mansions.lua`, `ai-feat-parley.lua`, `ai-feat-ruler-stance.lua`, `ai-feat-seal.lua`, `ai-feat-showhalls.lua`, `ai-feat-showpieces.lua`, `ai-feat-stores.lua`, `ai-feat-water.lua`, `ai-feat-works_finish.lua`, `ai-feat-zoo.lua`, `ai-lake-cistern.lua`, `ai-leash.lua`, `ai-mandates.lua`, `ai-mission-send-errands.lua`, `ai-mood-keep.lua`, `ai-scenario-dangers.lua`, `ai-scenario-how.lua`, `ai-scenario-siege.lua`, `ai-seal-doors.lua`, `ai-shaft-reach.lua`, `ai-shop-first.lua`, `ai-siege-wild.lua`, `ai-spare-melt.lua`, `ai-stock-word.lua`, `ai-unit-kinds.lua`, `ai-wounded.lua`
- `docs`: `bench-0.109.2.md`, `bench-0.109.3.md`, `bench-0.109.4.md`, `bench-0.109.5.md`, `bench-0.110.0.md`, `clear-out-plan.md`, `gauntlet.md`, `night-plan-example.json`, `night-queue.md`, `peaceful-fort.md`, `release-plan.md`, `sliders-hollow.md`, `water-works-dry.md`; `tests`: `berserk_hunts.json`, `berserk_hunts.py`, `berserk_replay.py`, `defence_world.py`, `fixtures/army_run200.json`, `fixtures/errands_screens.json`, `fixtures/f1072/a-y257-winter.json.gz`, `fixtures/f110/answers.json.gz`, `fixtures/f110/deaths.json`, `fixtures/f110/health_run200.json`, `fixtures/f110/known-loops.json`, `fixtures/f110/night-actions.json`, `fixtures/f110/night-notes.json.gz`, `fixtures/f110/night-sagas.json.gz`, `fixtures/f110/ruler-257-winter.json.gz`, `fixtures/f110/ruler-258-summer.json.gz`, `fixtures/f110/states/a-y252-autumn.json.gz`, `fixtures/f110/states/a-y254-winter.json.gz`, `fixtures/f110/states/a-y256-autumn.json.gz`, `fixtures/f110/states/b-y253-winter.json.gz`, `fixtures/f110/states/c-y251-winter.json.gz`, `fixtures/f110/states/c-y254-winter.json.gz`, `fixtures/f110/states/f-y253-summer.json.gz`, `fixtures/f110/states/f-y256-autumn.json.gz`, `fixtures/f110/stores-run200.json`, `fixtures/morning_night_24dec.json.gz`, `fixtures/ruler_pace_runs.json`, `fixtures/snapshots/REC.json`, `night_fakes.py`, `test_first_place.py` and the new `test_110_*.py`, `test_1092_*.py`, `test_1093_*.py`, `test_1094_*.py`, `test_1095_*.py`

**May be left as it is:**
- "Do now" flags on carrying jobs: 0.109.1 takes them over and off again when the job is done, or after two weeks. A job moved to the front of its shop's list stays there. (Only if somebody turned `orders_first_rivals_on` on, off as shipped: first `{"type":"donow_mode","on":true,"rivals":false}`, or the jobs it holds stay suspended.)
- Smoothing marks, on walls too: the dwarves finish them. What was set aside is on the same record and comes back. 0.109.1 again goes by age, and orders a hall engraved two weeks after its smoothing, smooth or not.
- A relinked lever: 0.109.1 works it. One toppled later is not linked again.
- Workshops put in a hall, corner coffins (with 40 or more on record, the full ones too, 0.109.1 plants no more), links of the cavern way, the inbox's stale entries.
- Settings: `config.json` needs no change. A 0.109.2 name in `switches_off` gets a warning line and is passed over.

## Further back, to 0.109.0
The version these forts last played. Its planner reads 0.109.2's memory too (tried the same way). Steps 1 and 2 above, with these acts before the cell's: `{"type":"gear_far_mode","far":false,"rescue":false}`; `{"type":"set_uniform","squad_id":<id>,"kind":"metal"}` for the second crossbow squad (**not to be left out**; `second` under `ext.birds` in the memory); `{"type":"free_miners"}`; `{"type":"arrivals_leash","on":false}` where the leash was on; a copy of `timeline.csv`. Why, and what may be left out: this file at commit `c0c77379`. Then head = `f01f755a`, and in the block `$Back = '0.109.0'; $Commit = 'f01f755a'`.

**What 0.109.3 adds to a save** (read in the code, not tried): one more entry in the AI's memory (`ext.fightrec`), one in the ruler's book (`dressed`), and nothing in the game's own. 0.109.1 has no use for them. The tries named above were made with 0.109.2.

**What 0.109.5 adds** (read in the code, not tried): entries in the AI's memory (`ext.stone_word`, `ext.caverns.doors_told`, the ruler's `hurry`, `go` and `worn` in `holdfast.siege`), and nothing new in the game's own save. A ruler's hall being dug at priority 2 stays there: with the ruler off that is worth a look. Squads given a barracks again keep it; 0.109.1 would move them, and lose it, again.

**What 0.110.0 adds** to a save has not been read yet: look before a way back is taken.
