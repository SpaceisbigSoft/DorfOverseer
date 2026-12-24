# The night run on 0.108.1 (four forts: A, B, C, F; 6-8 h, 23 Dec 2026)

Paste each block whole into a normal PowerShell window (not as administrator). Blocks 1, 4 and 5 only look; block 2 copies; block 3 starts.

**First, the one real risk: the PC.** Last night ended after 57 minutes with a blue screen (03:42), one of 19 since 22 Nov, with the CPU undervolted (-0.180 V) and the RAM at 7000. No update to the AI changes that. If you can, put the CPU voltage and the RAM back to their standard settings before the night: your decision, and nothing below does it for you. After a blue screen nothing starts again by itself; see "If the PC went down".

**Before block 1:** 0.108.1 is released into all six folders. Every Dwarf Fortress, keeper and bench is closed. SpaceBench and UltraCorps are closed (memory). No test suite runs on the PC during the night. Windows Update is paused (Settings, Windows Update).

## 1. Check (changes nothing)
```powershell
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
  if ($v -ne '0.108.1' -or $b -ne $v) { $bad += "version: Python $v, game side $b (want 0.108.1 twice)" }
  try {
    $c = Get-Content -LiteralPath "$r\config.json" -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json
    if ($null -eq $c) { throw 'empty' }
    if ($null -ne $c.game_speed_cap -and $c.game_speed_cap -ne 100) { $bad += "config.json: game_speed_cap is $($c.game_speed_cap) (take the line out)" }
    if ($c.rule_writer_tokens) { $bad += 'config.json: rule_writer_tokens is on' }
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
Get-PSDrive C, D | ForEach-Object { '{0}: {1:N0} GB free (want 20 or more)' -f $_.Name, ($_.Free / 1GB) }
'Memory free: {0:N1} GB' -f ((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB)
"Sleep on mains power (0x00000000 = never, as wanted):"; powercfg /query SCHEME_CURRENT SUB_SLEEP STANDBYIDLE | Select-String '0x' | Select-Object -Last 2 | Select-Object -First 1
```
Go on when all six say OK. `DF-AI` shows `logs\ai-window.json is there` in red: that is the token window of 25 Nov, long ended; it spends nothing. Anything else red: send it to Claude first.

## 2. The launchers (the old ones are kept)
```powershell
$Docs = 'C:\Users\skulr\Documents'
$From = 'C:\Users\skulr\Documents\Claude Project Creation Logs\Dorf AI Overseer\Work\DorfOverseer\tools\launch'
$Keep = Join-Path $Docs ('launchers-before-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
$all = @(Get-ChildItem -LiteralPath $From -File -ErrorAction Stop)
if ($all.Count -lt 13) { Write-Host "Only $($all.Count) files in $From (want 13): nothing copied" -ForegroundColor Red } else {
  New-Item -ItemType Directory -Path $Keep | Out-Null
  foreach ($f in $all) { $old = Join-Path $Docs $f.Name; if (Test-Path -LiteralPath $old) { Copy-Item -LiteralPath $old -Destination $Keep } }
  foreach ($f in $all) { Copy-Item -LiteralPath $f.FullName -Destination $Docs -Force }
  $diff = @($all | Where-Object { (Get-FileHash -LiteralPath $_.FullName).Hash -ne (Get-FileHash -LiteralPath (Join-Path $Docs $_.Name)).Hash })
  if ($diff.Count) { Write-Host "Not copied: $($diff.Name -join ', ')" -ForegroundColor Red } else { Write-Host "13 launcher files in place; the old ones are in $Keep" -ForegroundColor Green }
}
```
This does not install the watchdog.

## 3. Start
One fort first, for about 10 minutes: 0.108 has not run in a real game yet (the test bench ran 0.107.0).
```powershell
& 'C:\Users\skulr\Documents\Start keeper F.bat'
```
Run block 4. When fort F shows `Connected: bridge 0.108.1` and several `proposal(s)` lines and no `Traceback` or `nothing is acted on`, start the rest (F is left running):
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
**It goes well when**, for each fort: the heartbeat is under about 60 s old; `Connected: bridge 0.108.1`; `loading the save`; then a line like `12 Granite y251: 18 proposal(s), 11 allowed` about every 12 seconds. The page shows A, B, C and F running.

**Normal:** about every 3 hours each game saves, closes and opens again ("Fresh start"), one at a time. "Paused" for up to half a minute.

**Not well:** `nothing is acted on` (a version mismatch), `short runs in a row`, `left at the title`, or a heartbeat older than 10 minutes. Stop with S and send Claude that fort's last lines.

## 5. Look in the morning, before stopping (changes nothing)
```powershell
foreach ($d in 'DF-AI','DF-AI-B','DF-AI-C','DF-AI-F') { Write-Host "== $d" -ForegroundColor Cyan; Get-Content -LiteralPath "C:\Users\skulr\Documents\$d\logs\unattended-status.txt" -Encoding UTF8; Get-Content -LiteralPath "C:\Users\skulr\Documents\$d\logs\soak-report.txt" -Encoding UTF8 -TotalCount 25 -ErrorAction SilentlyContinue }
```

## Stopping: S, not K
In the keepers' window press **S**, then **Y**, then a word why (or Enter). Wait for "Every keeper has stopped." (up to 90 s). The games stay open: save and close each one yourself. Then **Q** closes the window, and Ctrl-C ends the page's window.

- **K** is only for a keeper that S cannot stop. It cuts the keeper off, and that fort's gates are not opened first.
- **Q** alone, or closing the window, stops nothing: the keepers run on.

## If the PC went down
Start Windows, run block 1, then block 3. Each keeper passes over a save the crash tore and takes the newest whole one. If `last-fort.json` cannot be read, 0.108.1 finds the fort from its newest daily backup; tell Claude all the same.

## Back to the old launchers
Close the keepers' window first (S, then Q); put in the folder name block 2 printed:
```powershell
Copy-Item -Path 'C:\Users\skulr\Documents\launchers-before-PUT-THE-NUMBER-HERE\*' -Destination 'C:\Users\skulr\Documents' -Force
```
