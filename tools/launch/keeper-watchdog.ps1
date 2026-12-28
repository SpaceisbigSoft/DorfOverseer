# DF AI Overseer: the keepers' watchdog (F5a, 27 Nov 2026).
#
# Run by Task Scheduler every 5 minutes in the player's own logged-in session
# (Steam needs it; install-watchdog-task.ps1 registers it). Each run, once:
#   - each of the six forts whose keeper isn't running (its logs\keeper.lock
#     free and no python process with that fort's own keeper.py path: another
#     fort's keeper never counts, whatever its preset) is started exactly as the
#     keepers' window starts it (keepers-common.ps1 Start-KeeperProcess: hidden,
#     --revive --preset ...), 3 s apart, unless an owner-stop marker holds it
#     (<fort>\logs\keeper-owner-stop.json, fort A's keeper-owner-stop-A.json: the
#     window's S and K write them, R and opening it clear them;
#     DF-AI\logs\keeper-owner-stop.json holds all six)
#     (0.110) ... and only a fort whose keeper DIED: its logs\keeper-wanted.json
#     is still there and was renewed within the last 2 hours. A fort stopped in
#     order, or never started, is left alone: with the watchdog installed no game
#     opens by itself on an ordinary day. (0.118) A keeper that ended because Windows
#     restarted was not stopped by the owner: it is started again (long_restart_on)
#   - (0.110) a keeper that holds its lock but has not renewed its marker for 45
#     minutes, seen twice, hangs: ended with its overseer, then started
#   - (0.110) at most 3 starts of one fort without its keeper once living for an
#     hour (of one night: 3 in an hour, 8 in all); then it is said and left, until
#     the owner starts that fort (a night: "night_queue.py resume")
#   - (0.110) a night of tools\night_queue.py that broke off (a blue screen) is
#     taken up again; while a night is at work, or was cut short, no other keeper
#     is started: the games are the night's
#   - the hourly status (watch_tests.py --status-once) when
#     results\status\status-latest.txt is older than 55 minutes, so the status
#     doesn't die with the keepers' window
# One line per action in DF-AI\logs\watchdog.log. Nothing here stops a keeper that
# works, or any game; an overseer whose keeper is gone is ended before the new start.
# (0.118) A fort no preset file names goes on with the preset its dead keeper had.
#   -DryRun  says what it would do (in the log and on screen), starts nothing

param([switch]$DryRun)

$ErrorActionPreference = 'Continue'
. (Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) 'keepers-common.ps1')

$WatchLog = Join-Path $MainLogs 'watchdog.log'
$StatusAsked = Join-Path $MainLogs 'watchdog-status-asked'    # when this asked for the status last
$StatusMaxMin = 55
$RunEveryMin = 5
$WantedMaxMin = 120           # the keeper last alive longer ago than this: the owner has moved on
$HangMin = 45                 # longer than any planned restart (a save waited for, at most 15 min)
$StartsMax = 3                # ... of one fort since its keeper last lived for $GoodMin
$GoodMin = 60
$NightHourMax = 3             # one night taken up again: in an hour
$NightMax = 8                 # ... and in all

# A start of $what now? Counted in DF-AI\logs\watchdog-starts.txt ("<time> <what>"),
# from which a keeper that lived for an hour, or a start by the owner, takes its
# fort's lines (Clear-Starts). Until 0.110 r3 only the last hour counted: a keeper
# that died at every start was started three times an hour for ever.
function Test-MayStart([string]$what, [int]$max, [int]$hourMax = 0) {
    $p = $StartsFile
    $keep = @()
    if (Test-Path -LiteralPath $p) { $keep = @([System.IO.File]::ReadAllLines($p) | Where-Object { $_.Length -gt 20 }) }
    if ($keep.Count -gt 200) { $keep = @($keep | Select-Object -Last 200) }
    $mine = @($keep | Where-Object { $_.Substring(20) -eq $what })
    $n = $mine.Count
    if ($hourMax) {
        $from = (Get-Date).AddMinutes(-60).ToString('yyyy-MM-ddTHH:mm:ss')
        if (@($mine | Where-Object { [string]::CompareOrdinal($_.Substring(0, 19), $from) -ge 0 }).Count -ge $hourMax -and $n -lt $max) { return $false }
    }
    if ($n -ge $max) {
        if (-not @($keep | Where-Object { $_.Substring(20) -eq "$what said" }).Count) {
            Write-WatchLog "${what}: started $n times and gone again each time: left alone from now on. Needs you: look at its logs, then start it yourself"
            if (-not $DryRun) { [System.IO.File]::WriteAllLines($p, [string[]]($keep + ((Get-Date).ToString('yyyy-MM-ddTHH:mm:ss') + " $what said"))) }
        }
        return $false
    }
    if (-not $DryRun) { [System.IO.File]::WriteAllLines($p, [string[]]($keep + ((Get-Date).ToString('yyyy-MM-ddTHH:mm:ss') + " $what"))) }
    return $true
}

# ... and one that came to nothing (not known what runs, stopped meanwhile) taken off the count again
function Undo-Start([string]$what) {
    try {
        $all = @([System.IO.File]::ReadAllLines($StartsFile))
        for ($i = $all.Count - 1; $i -ge 0; $i--) {
            if ($all[$i].Length -gt 20 -and $all[$i].Substring(20) -eq $what) {
                $all[$i] = ''
                [System.IO.File]::WriteAllLines($StartsFile, [string[]]@($all | Where-Object { $_ }))
                return
            }
        }
    } catch { }
}

function Write-WatchLog([string]$text) {
    $line = (Get-Date).ToString('yyyy-MM-dd HH:mm:ss') + ' ' + $(if ($DryRun) { '(dry run) ' } else { '' }) + $text
    try {
        New-Item -ItemType Directory -Force -Path $MainLogs | Out-Null
        if ((Test-Path $WatchLog) -and (Get-Item $WatchLog).Length -gt 1MB) {
            Move-Item -LiteralPath $WatchLog -Destination "$WatchLog.1" -Force
        }
        Add-Content -LiteralPath $WatchLog -Value $line -Encoding UTF8
    } catch { }
    if ($DryRun -or [Environment]::UserInteractive) { Write-Host $line }
}

# "by ..., why: ..." from a marker (fail soft: its file name)
function Get-NoteText($item) {
    try {
        $j = Get-Content -LiteralPath $item.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
        $t = @()
        if ($j.by) { $t += "by $($j.by)" }
        if ($j.why) { $t += "why: $($j.why)" }
        if ($j.at) { $t += "at $($j.at)" }
        if ($t.Count) { return ($t -join ', ') }
    } catch { }
    return $item.FullName
}

# a single run at a time (a slow run and the next one never both start keepers)
$mutex = New-Object System.Threading.Mutex($false, 'Local\DFAI-keeper-watchdog')
if (-not $mutex.WaitOne(0)) { exit 0 }
try {
    # --- the night
    $night = Get-Night
    if ($night.Is -eq 'broken off' -and (Test-MayStart "the night $($night.State.dir)" $NightMax $NightHourMax)) {
        if ($DryRun) { Write-WatchLog 'the night broke off: would take it up again' }
        elseif (Start-NightAgain $night.State) { Write-WatchLog "the night broke off: taken up again (until $($night.State.until_text))" }
        else { Write-WatchLog "the night broke off, but $($night.State.tool) is not there" }
    }

    # --- the keepers
    $first = $true
    $begun = @()
    foreach ($f in $Forts) {
        if ($night.Is -eq 'at work' -or $night.Is -eq 'broken off') { break }     # the games are the night's
        $dir = Get-Folder $f
        if (-not (Test-Path $dir)) { continue }      # a fort not set up on this PC: nothing to say each run
        $age = Get-WantedAge $f
        $hung = Join-Path $dir 'logs\watchdog-hung'
        if (Test-Running $f) {
            if (-not $DryRun -and $null -ne $age -and $age -lt $HangMin -and (Get-WantedSince $f) -gt $GoodMin) { Clear-Starts "fort $($f.L)" }
            if ($null -eq $age -or $age -lt $HangMin) { Remove-Item -LiteralPath $hung -Force -ErrorAction SilentlyContinue; continue }
            # seen twice, at least 4 minutes apart (after the PC slept every marker is old for a moment)
            if (-not (Test-Path -LiteralPath $hung) -or (Get-Item -LiteralPath $hung).LastWriteTime -lt (Get-Date).AddMinutes(-30)) {
                if (-not $DryRun) { Set-Content -LiteralPath $hung -Value (Get-Date).ToString('o') -Encoding ascii }
                Write-WatchLog "$($f.L): its keeper holds its lock but gave no sign for $([int]$age) min: looked at again next run"
                continue
            }
            if ((Get-Item -LiteralPath $hung).LastWriteTime -gt (Get-Date).AddMinutes(-4)) { continue }
            # none of its own processes: a bench or a night's run holds its folder beside an old marker
            # (0.118) nor another one than the marker's (an older version's keeper, which renews no marker)
            if (-not (Test-MarkerIs $f @(Get-KeeperProcesses $f))) { continue }
            # ... nor one begun since the marker's age was read
            if ((Get-WantedAge $f) -lt $HangMin) { continue }
            if ($DryRun) { Write-WatchLog "$($f.L): its keeper hangs: would end and start it"; continue }
            Remove-Item -LiteralPath $hung -Force -ErrorAction SilentlyContinue
            $end = Stop-KeeperTree $f
            Write-WatchLog "$($f.L): its keeper hung for $([int]$age) min: $(@($end.Lines) -join '; ')"
            if (-not $end.Clear) { continue }
        }
        elseif ($null -eq $age) { continue }         # stopped in order, or never started
        elseif ($age -gt $WantedMaxMin) { continue }
        if (-not (Test-On $f)) { continue }          # it rests (forts-on.txt)
        $hold = Get-OwnerStop $f
        if ($hold) {
            # said once, the first run after the marker was written (not every 5 minutes)
            if ($hold.LastWriteTime -gt (Get-Date).AddMinutes(-($RunEveryMin + 1))) {
                Write-WatchLog "$($f.L) $($f.Preset): not running, left stopped (owner stop: $(Get-NoteText $hold))"
            }
            continue
        }
        # its keeper is there without the lock: starting, or handing over (a fresh start)
        $procs = @(Get-KeeperProcesses $f)
        if ($procs.Count) {
            $old = @($procs | Where-Object { $_.CreationDate -lt (Get-Date).AddMinutes(-10) })
            if ($old.Count -eq $procs.Count) {
                Write-WatchLog "$($f.L): its keeper (process $($procs[0].ProcessId)) runs without its lock for over 10 min: left alone (the window's K ends it)"
            }
            continue
        }
        # (0.115) no memory for its game: looked at again each run; said once an hour, and no start counted
        $noRoom = Join-Path $dir 'logs\watchdog-memory'
        if (@(Get-FortsThatFit @($f.L) $begun) -notcontains $f.L) {
            if (-not (Test-Path -LiteralPath $noRoom) -or (Get-Item -LiteralPath $noRoom).LastWriteTime -lt (Get-Date).AddMinutes(-60)) {
                if (-not $DryRun) { Set-Content -LiteralPath $noRoom -Value (Get-Date).ToString('o') -Encoding ascii }
                Write-WatchLog "its keeper died, but $($MemoryNotes -join ' ')"
            }
            continue
        }
        if (-not $first) { Start-Sleep -Seconds 3 }  # the games load one at a time, as the window does
        $first = $false
        if (-not (Test-MayStart "fort $($f.L)" $StartsMax)) { continue }
        if ($DryRun) { Write-WatchLog "$($f.L) $($f.Preset): its keeper died: would start it"; continue }
        $did = Start-KeeperProcess $f '' $true
        if ($did -in 'unknown', 'held', 'running', 'starting') { Undo-Start "fort $($f.L)" }
        if ($did -eq 'started') { $begun += $f.L }
        if ($did -eq 'started') { Write-WatchLog "$($f.L) $($f.Preset): its keeper died: started again" }
        elseif ($did -eq 'unknown') { Write-WatchLog "$($f.L): not running, but not started: an old overseer of it may still run ($StartNote): tried again next run" }
        elseif ($did -eq 'held') { Write-WatchLog "$($f.L): left stopped (the owner stopped it meanwhile)" }
        elseif ($did -ne 'running' -and $did -ne 'starting') { Write-WatchLog "$($f.L): not running and could not be started ($did)" }
        if ($PresetNote) { Write-WatchLog $PresetNote }
    }

    # --- the hourly status
    $old = (Get-Date).AddMinutes(-$StatusMaxMin)
    $latest = if (Test-Path $StatusLatest) { (Get-Item $StatusLatest).LastWriteTime } else { [datetime]::MinValue }
    $asked = if (Test-Path $StatusAsked) { (Get-Item $StatusAsked).LastWriteTime } else { [datetime]::MinValue }
    # asked at most once in 55 minutes (a status that fails to write isn't asked for every 5)
    # (0.118) no test runner on this PC (it is not in the project): no such status, and no word of it every 5 minutes
    if ((Test-Path -LiteralPath $Runner) -and $latest -lt $old -and $asked -lt $old) {
        $age = if ($latest -eq [datetime]::MinValue) { 'none yet' } else { "$([int]((Get-Date) - $latest).TotalMinutes) min old" }
        if ($DryRun) { Write-WatchLog "hourly status: last ${age}: would write it" }
        elseif (Start-StatusOnce) {
            try { Set-Content -LiteralPath $StatusAsked -Value (Get-Date).ToString('o') -Encoding ascii } catch { }
            Write-WatchLog "hourly status: last ${age}: writing it (watch_tests.py --status-once)"
        } else { Write-WatchLog "hourly status: last ${age}, but no $Runner" }
    }
} catch {
    Write-WatchLog "error: $($_.Exception.Message)"
} finally {
    $mutex.ReleaseMutex()
    $mutex.Dispose()
}
