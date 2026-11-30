# DF AI Overseer: start ONE fort's keeper (29 Nov 2026, the owner: "a way to
# start each individual fort", beside "Start keepers.bat").
#
#   powershell -NoLogo -NoProfile -ExecutionPolicy Bypass -File start-one-keeper.ps1 -Fort C
#   powershell ... -File start-one-keeper.ps1 -Fort C -Preset "Merchant city"
#   (or "Start keeper C.bat" beside it)
#
# Self-contained (it needs no other script of the window's): the keeper is started
# the way the keepers' window starts one (hidden, through cmd, in the fort's own
# folder, `python brain\keeper.py --revive --preset "<preset>"`, errors before the
# keeper's own log into logs\keeper-console.txt). The preset: -Preset if given,
# else the one this fort's keeper last ran with (logs\keeper-preset.json, the
# newest entry), else War-hold. Refuses when that fort's keeper already runs
# (its logs\keeper.lock is held). Clears only this fort's owner-stop marker and
# a stale logs\keeper-stop (meant for a keeper that is no longer running), then
# waits up to 60 s for the keeper to take its lock. Exit 0 = running, 1 = not.
# Lives beside Start keepers.bat in Documents (each fort's folder is Documents\<Dir>).

param(
    [Parameter(Mandatory = $true)][ValidateSet('A', 'B', 'C', 'D', 'E', 'F')][string]$Fort,
    [string]$Preset = ''
)

$ErrorActionPreference = 'Continue'
$Docs = Split-Path -Parent $MyInvocation.MyCommand.Path
$Dirs = @{ A = 'DF-AI'; B = 'DF-AI-B'; C = 'DF-AI-C'; D = 'DF-AI-D'; E = 'DF-AI-E'; F = 'DF-AI-F' }
$Dir = Join-Path $Docs $Dirs[$Fort]
$Logs = Join-Path $Dir 'logs'
$Lock = Join-Path $Logs 'keeper.lock'
$Host.UI.RawUI.WindowTitle = "DF AI Overseer: start keeper $Fort"

# the keeper locks the first byte of logs\keeper.lock while it runs (brain\util.py folder_lock)
function Test-Running {
    if (-not (Test-Path -LiteralPath $Lock)) { return $false }
    try { $s = [System.IO.File]::Open($Lock, 'Open', 'ReadWrite', 'ReadWrite') } catch { return $true }
    try { $s.Lock(0, 1); $s.Unlock(0, 1); return $false } catch { return $true } finally { $s.Close() }
}

# the preset this fort's keeper last ran with (the newest "at" in keeper-preset.json)
function Get-LastPreset {
    $p = Join-Path $Logs 'keeper-preset.json'
    if (-not (Test-Path -LiteralPath $p)) { return $null }
    try {
        $j = Get-Content -LiteralPath $p -Raw -Encoding UTF8 | ConvertFrom-Json
        $rows = @($j.PSObject.Properties | ForEach-Object { $_.Value } | Where-Object { $_.name })
        if ($rows.Count -eq 0) { return $null }
        return ($rows | Sort-Object { [string]$_.at } | Select-Object -Last 1).name
    } catch { return $null }
}

if (-not (Test-Path -LiteralPath $Dir)) {
    Write-Host "Fort ${Fort}: no folder $Dir" -ForegroundColor Red
    exit 1
}
if (Test-Running) {
    Write-Host "Fort ${Fort}: its keeper is already running (logs\keeper.lock held): nothing started." -ForegroundColor Yellow
    exit 0
}
if (-not $Preset) { $Preset = Get-LastPreset }
if (-not $Preset) { $Preset = 'War-hold' }

New-Item -ItemType Directory -Force -Path $Logs | Out-Null
# this fort only: the owner wants it running (the watchdog may restart it again)
Remove-Item -LiteralPath (Join-Path $Logs 'keeper-owner-stop.json') -Force -ErrorAction SilentlyContinue
# a stop request left for a keeper that is no longer running would stop the new one
Remove-Item -LiteralPath (Join-Path $Logs 'keeper-stop') -Force -ErrorAction SilentlyContinue

$line = "python brain\keeper.py --revive --preset `"$Preset`" 2>> logs\keeper-console.txt"
Start-Process -FilePath 'cmd.exe' -WorkingDirectory $Dir -WindowStyle Hidden -ArgumentList @('/d', '/c', $line) | Out-Null
Write-Host "Fort ${Fort} ($Preset): keeper started (hidden); waiting for it to take its lock..." -ForegroundColor Cyan

$until = (Get-Date).AddSeconds(60)
while ((Get-Date) -lt $until) {
    if (Test-Running) {
        Write-Host "Fort ${Fort}: keeper running. Its game opens (or is picked up) by itself; log: $Logs\unattended.log" -ForegroundColor Green
        exit 0
    }
    Start-Sleep -Seconds 2
}
Write-Host "Fort ${Fort}: not running after 60 s (see logs\keeper-console.txt and logs\unattended.log)" -ForegroundColor Red
exit 1
