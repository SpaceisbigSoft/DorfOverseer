# DF AI Overseer: the six keepers in one window (22 Nov 2026).
#
# Starts each fort's keeper (brain\keeper.py --revive --preset ...) with no
# window of its own, 3 s apart, and shows the six forts in one view (the test
# runner's dashboard.py), refreshed every 30 s. It also writes the hourly status
# (watch_tests.py --status-once: results\status, what Claude Helper's status
# reads), so the test runner's window isn't needed beside it. Keys:
#   S  stop every keeper cleanly (asks Y first; each gets logs\keeper-stop
#      saying who and why: it stops as Ctrl-C stops it, the fort left open,
#      and logs who asked). Also writes each fort's logs\keeper-owner-stop.json
#      so the watchdog (keeper-watchdog.ps1, Task Scheduler) leaves them stopped
#   R  start the keepers that aren't running (clears the owner-stop markers;
#      so does opening this window)
#   1-6  a fort's live log (A-F) in a window of its own
#   K  force-stop a keeper that won't stop: asks which fort (A-F, or 0 for all
#      still running), then Y; ends that fort's keeper and its overseer, no other
#      fort's (its fort isn't left open)
#   Q  close this window; the keepers keep running
# A keeper still running in an old console window is left alone (its lock).
# The old start-keepers.bat (six windows) still works.
#
# -StartOnly (28 Nov, for Claude Helper's Control Room button): start the
# keepers that aren't running, 3 s apart, as the window does on opening, then
# wait up to 60 s for each to take its lock, say which run, and exit (0 = all
# six running, 1 = not all). No window loop, no hourly status, no title (the
# button's find text is the window's title). The preset is keepers-common's
# (DF-AI\logs\aa-preset.txt, else War-hold).
#   powershell -NoLogo -NoProfile -ExecutionPolicy Bypass -File start-keepers.ps1 -StartOnly
#   (or "Start missing keepers.bat" beside it)

param([switch]$StartOnly)

$ErrorActionPreference = 'Continue'
# the forts, the paths, Test-Running, the start and stop of a keeper and the
# markers (F5a: shared with keeper-watchdog.ps1 and start-one-keeper.ps1)
. (Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) 'keepers-common.ps1')
if (-not $StartOnly) { $Host.UI.RawUI.WindowTitle = 'DF AI Overseer: keepers' }
$NextStatus = (Get-Date).AddMinutes(5)      # the first a few minutes in, once the keepers run
$Refresh = 30
$Held = @()

function Start-Missing {
    Clear-OwnerStop     # (F5a) the owner starts them: the watchdog may restart them again
    $first = $true
    $want = @($Forts | Where-Object { (Test-On $_) -and -not (Test-Running $_) } | ForEach-Object { $_.L })
    $fit = @(Get-FortsThatFit $want)
    $script:Held = @($want | Where-Object { $fit -notcontains $_ })     # (0.115) no memory for them
    $notes = $MemoryNotes
    foreach ($f in $Forts) {
        if (Test-Running $f) { Write-Host "  $($f.L): already running" -ForegroundColor DarkGray; continue }
        if (-not (Test-Path -LiteralPath $FortsOnFile) -and -not (Test-Path -LiteralPath (Get-Folder $f))) { continue }    # (0.118) not set up here
        if (-not (Test-On $f)) { Write-Host "  $($f.L): rests (not in DF-AI\logs\forts-on.txt)" -ForegroundColor DarkGray; continue }
        if ($Held -contains $f.L) { Write-Host "  $($notes | Where-Object { $_.StartsWith("$($f.L):") })" -ForegroundColor Yellow; continue }
        if (-not $first) { Start-Sleep -Seconds 3 }    # the games load one at a time (23 Nov: 3 s, was 10)
        # looked at again after the wait: the watchdog may have started it
        $did = Start-KeeperProcess $f
        switch ($did) {
            'started' { $first = $false; Write-Host "  $($f.L) $($f.Preset): started" -ForegroundColor Green }
            'no folder' { Write-Host "  $($f.L): no folder $(Get-Folder $f)" -ForegroundColor Red }
            'launch failed' { Write-Host "  $($f.L): Windows could not start it" -ForegroundColor Red }
            'old overseer still running' { Write-Host "  $($f.L): not started, its old overseer could not be ended (press K)" -ForegroundColor Red }
            default { Write-Host "  $($f.L): already $did" -ForegroundColor DarkGray }
        }
        if ($did -eq 'started' -and $StartNote) {
            Write-Host "  $($f.L): WARNING: started without knowing that no old overseer of it still runs ($StartNote)" -ForegroundColor Red
        }
    }
    if ($PresetNote) { Write-Host "  $PresetNote" -ForegroundColor Red }
}

function Stop-All {
    # (F5a) asked first (26 Nov 15:39: all six stopped at once, nobody knew why)
    Write-Host ''
    Write-Host 'Stop all keepers? (Y/N) ' -ForegroundColor Yellow -NoNewline
    if ([Console]::ReadKey($true).KeyChar.ToString().ToUpper() -ne 'Y') { Write-Host 'N: nothing stopped.'; Start-Sleep 1; return }
    Write-Host 'Y'
    $why = Read-Host 'Why (a few words, Enter to skip)'
    $by = 'keepers window key S'
    # the owner-stop markers first, so the watchdog never starts one meanwhile
    foreach ($f in $Forts) { if (Test-Path (Get-Folder $f)) { Set-OwnerStop $f $by $why } }
    # every fort, running or not: one that hands over (a fresh start) has no lock for a moment
    $late = @()
    foreach ($f in $Forts) {
        if (-not (Test-Path (Get-Folder $f))) { continue }
        if (-not (Test-Running $f)) { $late += $f }
        Write-StopFile $f $by $why
    }
    # one just started takes its lock in the next seconds, and drops a stop file older than itself
    $watch = (Get-Date).AddSeconds($(if ($late.Count) { 10 } else { 0 }))
    Write-Host ''
    Write-Host 'Asked every keeper to stop (each leaves its fort open). Waiting up to 90 s...' -ForegroundColor Yellow
    $until = (Get-Date).AddSeconds(90)
    while ((Get-Date) -lt $until) {
        $left = @($Forts | Where-Object { Test-Running $_ })
        if ($left.Count -eq 0 -and (Get-Date) -ge $watch) { break }
        foreach ($f in @($late | Where-Object { Test-Running $_ })) {
            if (-not (Test-Path -LiteralPath (Get-StopFile $f))) { Write-StopFile $f $by $why }
        }
        if ($left.Count) { Write-Host ("  still running: " + (($left | ForEach-Object { $_.L }) -join ' ')) -ForegroundColor DarkGray }
        Start-Sleep -Seconds $(if ($left.Count) { 5 } else { 2 })
    }
    $left = @($Forts | Where-Object { Test-Running $_ })
    if ($left.Count -eq 0) { Write-Host 'Every keeper has stopped.' -ForegroundColor Green }
    else { Write-Host ("Still running: " + (($left | ForEach-Object { $_.L }) -join ' ') +
                       " (an old console keeper: close its window; a stuck hidden one: press K)") -ForegroundColor Red }
    Start-Sleep -Seconds 3
}

# (verifier) a stuck hidden keeper has no window to close: its python process is
# found by its keeper.py's full path and ended, with its overseer. The fort isn't
# left open this way (S does that); only for one that won't stop.
function Kill-Stuck {
    Write-Host ''
    $snap = Get-PythonSnapshot
    # a dead keeper's overseer counts too: it still acts on its fort
    $left = @($Forts | Where-Object { (Test-Running $_) -or @(Get-KeeperProcesses $_ $snap).Count -or
                                      @(Get-OverseerProcesses $_ $snap).Count })
    if (-not $snap.Ok) { Write-Host "Not every process could be seen ($($snap.Why)): a keeper or overseer may be missing here." -ForegroundColor Red }
    if ($left.Count -eq 0) { Write-Host 'No keeper found running.' -ForegroundColor Green; Start-Sleep 2; return }
    $names = ($left | ForEach-Object { $_.L }) -join ' '
    Write-Host "Force-stop which fort? Running: $names. Its letter, or 0 for all of these (another key: none) " `
        -ForegroundColor Yellow -NoNewline
    $pick = [Console]::ReadKey($true).KeyChar.ToString().ToUpper()
    if ($pick -eq '0') { $chosen = $left } else { $chosen = @($left | Where-Object { $_.L -eq $pick }) }
    if ($chosen.Count -eq 0) { Write-Host 'none: nothing stopped.'; Start-Sleep 1; return }
    $names = ($chosen | ForEach-Object { $_.L }) -join ' '
    Write-Host $names
    Write-Host "Force-stop fort ${names}? It isn't left open this way (S does that). Y to go on: " `
        -ForegroundColor Yellow -NoNewline
    if ([Console]::ReadKey($true).KeyChar.ToString().ToUpper() -ne 'Y') { Write-Host 'N: nothing stopped.'; Start-Sleep 1; return }
    Write-Host 'Y'
    # (F5a) the watchdog leaves a force-stopped keeper stopped too (R starts it):
    # every marker first, so it never starts one meanwhile
    foreach ($f in $chosen) { Set-OwnerStop $f 'keepers window key K' 'force-stopped (would not stop)' }
    foreach ($f in $chosen) {
        $did = Stop-KeeperTree $f
        foreach ($x in $did.Lines) { Write-Host "  fort $($f.L): $x" -ForegroundColor Yellow }
        if (Test-Running $f) {
            Write-Host "  fort $($f.L): its keeper still runs (an old console keeper has no path to find it by: close its window; else try K again)" -ForegroundColor Red
        } elseif (-not $did.Known) {
            Write-Host "  fort $($f.L): its keeper is gone, but not known whether its overseer is ($($did.Why)): try K again" -ForegroundColor Red
        } elseif (-not $did.Clear) {
            Write-Host "  fort $($f.L): something of it still runs, try K again" -ForegroundColor Red
        } else {
            Clear-StopFile $f
            Write-Host "  fort $($f.L): force-stopped" -ForegroundColor Green
        }
    }
    Start-Sleep -Seconds 3
}

function Show-Log($i) {
    $f = $Forts[$i]
    $log = Join-Path (Get-Folder $f) 'logs\unattended.log'
    $cmd = "`$Host.UI.RawUI.WindowTitle = 'Keeper $($f.L): live log'; " +
           "Get-Content -Path '$log' -Encoding UTF8 -Tail 40 -Wait"
    Start-Process -FilePath 'powershell' -ArgumentList @('-NoLogo', '-NoProfile', '-Command', $cmd) | Out-Null
}

# the hourly status, hidden, in the background (it takes a few seconds)
function Write-Status { Start-StatusOnce | Out-Null }

function Show-View {
    # the view clears the window and its scrollback itself (a taller-than-window
    # screen scrolled and left the Keepers line twice)
    if (Test-Path -LiteralPath $Dashboard) { & python $Dashboard --keepers }
    else {
        # (0.118) without the test runner (it is not in the project): each keeper's own last word
        Clear-Host
        foreach ($f in $Forts) {
            $said = Join-Path (Get-Folder $f) 'logs\unattended-status.txt'
            if (Test-Path -LiteralPath $said) { Write-Host "$($f.L): $(@(Get-Content -LiteralPath $said -Encoding UTF8) -join ', ')" }
        }
    }
    $run = ($Forts | ForEach-Object { if (Test-Running $_) { "$($_.L) on" } elseif (Test-On $_) { "$($_.L) off" } else { "$($_.L) rests" } }) -join '   '
    Write-Host ''
    Write-Host "Keepers:  $run" -ForegroundColor Cyan
    if (Test-Path -LiteralPath $Runner) { Write-Host ("Hourly status (alerts, Claude Helper's status): next " + $NextStatus.ToString('HH:mm')) -ForegroundColor DarkGray }
    Write-Host '[S] stop all (asks)  [R] start stopped  [1-6] live log A-F  [K] force-stop one  [Q] close (keepers run on)' -ForegroundColor DarkGray
}

if ($StartOnly) {
    Write-Host 'DF AI Overseer: starting the keepers that aren''t running (3 s apart; -StartOnly)...'
    Start-Missing
    # a keeper takes its lock a few seconds after its start
    $until = (Get-Date).AddSeconds(60)
    while ((Get-Date) -lt $until) {
        $off = @($Forts | Where-Object { (Test-On $_) -and -not (Test-Running $_) -and $Held -notcontains $_.L })
        if ($off.Count -eq 0) { break }
        Start-Sleep -Seconds 2
    }
    $off = @($Forts | Where-Object { (Test-On $_) -and -not (Test-Running $_) -and $Held -notcontains $_.L })
    $run = ($Forts | ForEach-Object { if (Test-Running $_) { "$($_.L) on" } elseif (Test-On $_) { "$($_.L) off" } else { "$($_.L) rests" } }) -join '   '
    Write-Host "Keepers:  $run"
    if ($Held.Count) { Write-Host "Not started for want of memory: $($Held -join ' ') (close programs, then R; or fewer letters in DF-AI\logs\forts-on.txt)" }
    if ($off.Count -eq 0 -and $Held.Count -eq 0) { Write-Host 'Every keeper that should run is running.'; exit 0 }
    if ($off.Count -eq 0) { exit 1 }
    Write-Host ('Not running after 60 s: ' + (($off | ForEach-Object { $_.L }) -join ' ') +
                ' (see that fort''s logs\keeper-console.txt and logs\unattended.log)')
    exit 1
}

Clear-Host
Write-Host 'DF AI Overseer: starting the keepers that aren''t running (3 s apart)...' -ForegroundColor Cyan
Start-Missing
Start-Sleep -Seconds 2

while ($true) {
    if ((Get-Date) -ge $NextStatus) {
        Write-Status
        $NextStatus = (Get-Date).AddHours(1)
    }
    Show-View
    $until = (Get-Date).AddSeconds($Refresh)
    $key = $null
    while ((Get-Date) -lt $until -and -not $key) {
        if ([Console]::KeyAvailable) { $key = [Console]::ReadKey($true).KeyChar.ToString().ToUpper() }
        else { Start-Sleep -Milliseconds 200 }
    }
    switch ($key) {
        'S' { Stop-All }
        'K' { Kill-Stuck }
        'R' { Clear-Host; Write-Host 'Starting the stopped keepers...' -ForegroundColor Cyan; Start-Missing; Start-Sleep 2 }
        'Q' { exit }
        { $_ -in '1', '2', '3', '4', '5', '6' } { Show-Log ([int]$_ - 1) }
    }
}
