# DF AI Overseer: start ONE fort's keeper (29 Nov 2026, the owner: "a way to
# start each individual fort", beside "Start keepers.bat").
#
#   powershell -NoLogo -NoProfile -ExecutionPolicy Bypass -File start-one-keeper.ps1 -Fort C
#   powershell ... -File start-one-keeper.ps1 -Fort C -Preset "Merchant city"
#   (or "Start keeper C.bat" beside it)
#
# Needs keepers-common.ps1 beside it (23 Dec 2026: the start, the lock and the
# path matching are the window's own). The keeper is started hidden, by its full
# path, errors before the keeper's own log into logs\keeper-console.txt. The
# preset: -Preset if given, else the shared one (DF-AI\logs\aa-preset.txt, else
# War-hold), as the window and the watchdog use. Refuses when that fort's keeper
# already runs (its logs\keeper.lock is held). Clears only this fort's owner-stop
# marker and a stale logs\keeper-stop (meant for a keeper that is no longer
# running), then waits up to 60 s for the keeper to take its lock. Exit 0 =
# running, 1 = not.
# Lives beside Start keepers.bat in Documents (each fort's folder is Documents\<Dir>).

param(
    [Parameter(Mandatory = $true)][ValidateSet('A', 'B', 'C', 'D', 'E', 'F')][string]$Fort,
    [string]$Preset = ''
)

$ErrorActionPreference = 'Continue'
$Common = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) 'keepers-common.ps1'
if (-not (Test-Path -LiteralPath $Common)) {
    Write-Host "Not found: $Common (copy it beside this file first)" -ForegroundColor Red
    exit 1
}
. $Common
$Host.UI.RawUI.WindowTitle = "DF AI Overseer: start keeper $Fort"
$f = @($Forts | Where-Object { $_.L -eq $Fort })[0]
$Logs = Join-Path (Get-Folder $f) 'logs'

if ($Preset -and -not (Test-PresetName $Preset)) {
    Write-Host "Fort ${Fort}: that preset name can't be used: nothing started." -ForegroundColor Red
    exit 1
}
if (-not (Test-Path -LiteralPath (Get-Folder $f))) {
    Write-Host "Fort ${Fort}: no folder $(Get-Folder $f)" -ForegroundColor Red
    exit 1
}
if (Test-Running $f) {
    Write-Host "Fort ${Fort}: its keeper is already running (logs\keeper.lock held): nothing started." -ForegroundColor Yellow
    exit 0
}

# this fort only: the owner wants it running (the watchdog may restart it again)
Remove-Item -LiteralPath (Get-OwnerStopFile $f) -Force -ErrorAction SilentlyContinue
if (Test-Path -LiteralPath $GlobalOwnerStop) {
    Write-Host "All six are held by $GlobalOwnerStop (left there): the watchdog won't restart this one." -ForegroundColor Yellow
}

# (0.115) asked for by name, so it starts all the same: only said
if (@(Get-FortsThatFit @($f.L)) -notcontains $f.L) {
    Write-Host "WARNING: little memory: $($MemoryNotes -replace ' not started, too little memory:', '') It starts because you asked for it." -ForegroundColor Yellow
}
$did = Start-KeeperProcess $f $Preset
if ($PresetNote -and -not $Preset) { Write-Host $PresetNote -ForegroundColor Red }
if ($did -eq 'started') {
    Write-Host "Fort ${Fort} ($($f.Preset)): keeper started (hidden); waiting for it to take its lock..." -ForegroundColor Cyan
    if ($StartNote) {
        Write-Host "Fort ${Fort}: WARNING: started without knowing that no old overseer of it still runs ($StartNote)" -ForegroundColor Red
    }
} elseif ($did -eq 'starting' -or $did -eq 'running') {
    Write-Host "Fort ${Fort}: its keeper is already ${did}: no second one; waiting for its lock..." -ForegroundColor Yellow
} else {
    Write-Host "Fort ${Fort}: not started ($did)" -ForegroundColor Red
    exit 1
}

$until = (Get-Date).AddSeconds(60)
while ((Get-Date) -lt $until) {
    if (Test-Running $f) {
        Write-Host "Fort ${Fort}: keeper running. Its game opens (or is picked up) by itself; log: $Logs\unattended.log" -ForegroundColor Green
        exit 0
    }
    Start-Sleep -Seconds 2
}
Write-Host "Fort ${Fort}: not running after 60 s (see logs\keeper-console.txt and logs\unattended.log)" -ForegroundColor Red
exit 1
