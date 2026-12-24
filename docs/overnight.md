# The night run on 0.109.0 (four forts: A, B, C, F; 6-8 h, 24 Dec 2026)

Paste each block whole into a normal PowerShell window (not as administrator). Blocks 1, 4 and 5 only look; block 2 copies; block 3 starts. (For 0.108.1: `Work\overnight-0.108.1.md`.)

**First, the one real risk: the PC.** The last night run (0.105.152, 23 Dec) ended after 57 minutes with a blue screen (03:42), one of 19 since 22 Nov, with the CPU undervolted (-0.180 V; -0.160 V since that afternoon) and the RAM at 7000. No update to the AI changes that, and nothing below touches those settings. After a blue screen nothing starts again by itself; see "If the PC went down".

**Before block 1:** 0.109.0 has passed its bench in the test slot (`Work\bench-0.109.0.md`). It is released into all six folders, and that was done with every game and keeper closed: the delivery itself does not check. It ends with six lines `md5 all match` and `EXIT 0`, and the verify with six lines `0 differ`. The PC's clone of the repo (`Work\DorfOverseer`) is pulled to 0.109.0: block 2 copies the launchers from it, as a delivery brings only `lua`, `brain`, `tests` and `docs`. Every Dwarf Fortress, keeper and bench is closed. SpaceBench and UltraCorps are closed (memory). No test suite runs on the PC during the night. Windows Update is paused (Settings, Windows Update).

## 1. Check (changes nothing)
```powershell
$Want = '0.109.0'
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
$Want = '0.109.0'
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
```
This does not install the watchdog.

## 3. Start
One fort first, for about 10 minutes: 0.109.0 has never played a real fort, only test copies on the bench (if that was done).
```powershell
& 'C:\Users\skulr\Documents\Start keeper F.bat'
```
Run block 4. When fort F shows `Connected: bridge 0.109.0` and several `proposal(s)` lines and no `Traceback` or `nothing is acted on`, start the rest (F is left running):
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
**It goes well when**, for each fort: the heartbeat is under about 60 s old; `Connected: bridge 0.109.0`; `loading the save`; then a line like `12 Granite y251: 18 proposal(s), 11 allowed` about every 12 seconds. The page shows A, B, C and F running.

**The first start** on a save of 0.108.1 or 0.105.152 prints nothing special: the fort goes on with its own memory. In order: `Versions: Dwarf Fortress 53.17 and this DFHack match.`, `loading the save 'autosave 3'` (or a newer one), `Connected: bridge 0.109.0, DFHack 53.17-r1`, `Unattended: announcements no longer pause the game`, `unpausing it in 30 s`, `Ledger: ... read back as saved with the game`, then `1 <month> y<year>: N proposal(s), M allowed` with 20 or so notes. The next cycles are short.

**Normal:** about every 3 hours each game saves, closes and opens again ("Fresh start"), one at a time. "Paused" for up to half a minute.

**Not well:** `nothing is acted on` (the two sides' versions differ: the AI plans nothing until its keeper is started again), `feature ... not loaded`, `holds no run id` (the save came without the AI's memory: stop that fort before it saves over the older ones), `short runs in a row`, `left at the title`, or a heartbeat older than 10 minutes. Stop with S and send Claude that fort's last lines.

## 5. Look in the morning, before stopping (changes nothing)
```powershell
foreach ($d in 'DF-AI','DF-AI-B','DF-AI-C','DF-AI-F') { Write-Host "== $d" -ForegroundColor Cyan; Get-Content -LiteralPath "C:\Users\skulr\Documents\$d\logs\unattended-status.txt" -Encoding UTF8; Get-Content -LiteralPath "C:\Users\skulr\Documents\$d\logs\soak-report.txt" -Encoding UTF8 -TotalCount 25 -ErrorAction SilentlyContinue }
```

## Stopping: S, not K
In the keepers' window press **S**, then **Y**, then a word why (or Enter). Wait for "Every keeper has stopped." (up to 90 s). The games stay open: save and close each one yourself. Then **Q** closes the window, and Ctrl-C ends the page's window.

- **K** is only for a keeper that S cannot stop. It cuts the keeper off, and that fort's gates are not opened first.
- **Q** alone, or closing the window, stops nothing: the keepers run on.

## If the PC went down
Start Windows, run block 1, then block 3. Each keeper passes over a save the crash tore (new in 0.109.0: also one where only DFHack's part, the AI's memory, is torn) and takes the newest whole one. If `last-fort.json` cannot be read, 0.109.0 finds the fort from its newest daily backup; tell Claude all the same.

## Back to the old launchers
Close the keepers' window first (S, then Q); put in the folder name block 2 printed:
```powershell
Copy-Item -Path 'C:\Users\skulr\Documents\launchers-before-PUT-THE-NUMBER-HERE\*' -Destination 'C:\Users\skulr\Documents' -Force
```

## Back to 0.108.1
Stop every keeper (S), save and close every game. Then ask Claude to deliver 0.108.1 (the runner's `deliver` with base = 0.109.0's commit, head = `517297f`, then `verify`). A delivery never removes a file: 0.109's new ones stay behind. 0.108.1 plays on with them, but says `feature ... not loaded` for nine of them, and the next release that changes one stops with "files changed by hand". This moves them aside, into each folder's `logs`:
```powershell
$Docs = 'C:\Users\skulr\Documents'
$Clone = 'C:\Users\skulr\Documents\Claude Project Creation Logs\Dorf AI Overseer\Work\DorfOverseer'
$new = @(git -C $Clone diff --name-only --no-renames --diff-filter=A 517297f main -- lua brain tests docs)
if ($LASTEXITCODE -or -not $new.Count) { Write-Host 'git gave no list: nothing moved' -ForegroundColor Red } else {
  foreach ($d in 'DF-AI','DF-AI-B','DF-AI-C','DF-AI-D','DF-AI-E','DF-AI-F') {
    $r = Join-Path $Docs $d; $n = 0
    if (-not (Select-String -LiteralPath "$r\brain\expected_bridge.py" -SimpleMatch '"0.108.1"' -Quiet)) { Write-Host "$d is not 0.108.1: nothing moved" -ForegroundColor Yellow; continue }
    foreach ($p in $new) {
      $f = Join-Path $r $p; if (-not (Test-Path -LiteralPath $f)) { continue }
      $to = Join-Path "$r\logs\files-of-0.109" $p
      New-Item -ItemType Directory -Force -Path (Split-Path $to) | Out-Null
      Move-Item -LiteralPath $f -Destination $to -Force; $n++
    }
    Write-Host "${d}: $n files moved" -ForegroundColor Green
  }
}
```
0.108.1 reads the AI's memory as 0.109.0 wrote it.
