# DF AI Overseer: what the keepers' window (start-keepers.ps1), the single start
# (start-one-keeper.ps1) and the watchdog (keeper-watchdog.ps1) share, so they
# never drift (F5a, 27 Nov 2026; keepers matched by their path 23 Dec 2026).
# Dot-sourced by all three: . (Join-Path $PSScriptRoot 'keepers-common.ps1')
# Lives beside them in Documents (each fort's folder is Documents\<Dir>).
#
# A fort's keeper is the python process whose command line holds that fort's
# full path <fort>\brain\keeper.py, and nothing else (the presets may all be the
# same). Every start here gives the full path; brain\keeper.py's own restarts
# and the overseer it starts carry it too.
#
# Markers, each JSON {"by": ..., "why": ..., "at": ISO time}:
#   <fort>\logs\keeper-stop                 asks that fort's keeper to stop (it logs by/why)
#   <fort>\logs\keeper-owner-stop.json      the owner stopped it: the watchdog won't start it
#   DF-AI\logs\keeper-owner-stop-A.json     fort A's own (B-F: the line above)
#   DF-AI\logs\keeper-owner-stop.json       holds all six, as it always did (made by hand)
#   <fort>\logs\keeper-wanted.json         (0.110) that fort's keeper itself: written as it starts, its time
#                                          renewed every minute, gone when it is stopped in order. Left
#                                          behind, the keeper died: only then does the watchdog start one
# A keeper-stop names the logs folder it is meant for ("logs"): copied along into
# another fort's folder it stops nothing there.
# The preset, one for all six: the first line of DF-AI\logs\aa-preset.txt (a
# line starting with # is a remark), else War-hold. A run of forts that differ
# (tools\six_forts.py writes it): DF-AI\logs\fort-presets.txt, a line a fort,
# "C = <preset>"; a fort without a line there has the shared one.
# Which forts run: DF-AI\logs\forts-on.txt, its first line their letters
# ("A B C F"; # is a remark). The others rest: neither "Start keepers" nor the
# watchdog starts them ("Start keeper D.bat" still does). No file, or a line
# with anything but A-F: all six. (23 Dec, the owner: four for now, for the RAM)

$Docs = $PSScriptRoot
if (-not $Docs) { $Docs = Split-Path -Parent $MyInvocation.MyCommand.Path }
$Forts = @(
    @{ L = 'A'; Dir = 'DF-AI' },
    @{ L = 'B'; Dir = 'DF-AI-B' },
    @{ L = 'C'; Dir = 'DF-AI-C' },
    @{ L = 'D'; Dir = 'DF-AI-D' },
    @{ L = 'E'; Dir = 'DF-AI-E' },
    @{ L = 'F'; Dir = 'DF-AI-F' }
)
$Dashboard = Join-Path $Docs 'DF-AI\_stage\testrunner\dashboard.py'
$Runner = Join-Path $Docs 'DF-AI\_stage\testrunner\watch_tests.py'
$StatusLatest = Join-Path $Docs 'DF-AI\_stage\testrunner\results\status\status-latest.txt'
$MainLogs = Join-Path $Docs 'DF-AI\logs'
$GlobalOwnerStop = Join-Path $MainLogs 'keeper-owner-stop.json'
$PresetFile = Join-Path $MainLogs 'aa-preset.txt'
$FortPresetFile = Join-Path $MainLogs 'fort-presets.txt'
$DefaultPreset = 'War-hold'
$StartNote = ''         # what a start by hand went on without knowing
$PresetNote = ''        # why the preset file wasn't used, when it is there

function Get-Folder($f) { Join-Path $Docs $f.Dir }
function Get-KeeperPath($f) { Join-Path (Get-Folder $f) 'brain\keeper.py' }
function Get-OverseerPath($f) { Join-Path (Get-Folder $f) 'brain\overseer.py' }
function Get-StopFile($f) { Join-Path (Get-Folder $f) 'logs\keeper-stop' }
function Get-OwnerStopFile($f) {
    # fort A's folder also holds the marker for all six: its own has another name
    $name = if ($f.L -eq 'A') { 'keeper-owner-stop-A.json' } else { 'keeper-owner-stop.json' }
    Join-Path (Join-Path (Get-Folder $f) 'logs') $name
}

# A name that is safe inside the start command's quotes
function Test-PresetName([string]$name) { $name -match '^[^\-"%\\\x00-\x1f][^"%\\\x00-\x1f]{0,59}$' }

# The preset for all six (read at each start, so a changed file counts at once)
function Get-SharedPreset {
    $script:PresetNote = ''
    if (-not (Test-Path -LiteralPath $PresetFile)) { return $DefaultPreset }
    try {
        $name = @([System.IO.File]::ReadAllLines($PresetFile) | ForEach-Object { $_.Trim() } |
                  Where-Object { $_ -and -not $_.StartsWith('#') })[0]
    } catch {
        $script:PresetNote = "aa-preset.txt could not be read: $DefaultPreset used"
        return $DefaultPreset
    }
    if ($name -and (Test-PresetName $name)) { return $name }
    $script:PresetNote = "aa-preset.txt holds no usable preset name: $DefaultPreset used"
    return $DefaultPreset
}

# This fort's own line in fort-presets.txt, else the shared preset
function Get-FortPreset($f) {
    $shared = Get-SharedPreset
    if (-not (Test-Path -LiteralPath $FortPresetFile)) { return $shared }
    try {
        foreach ($line in [System.IO.File]::ReadAllLines($FortPresetFile)) {
            if ($line -match '^\s*([A-Fa-f])\s*=\s*(.+?)\s*$' -and $Matches[1].ToUpper() -eq $f.L) {
                $name = $Matches[2]
                if (Test-PresetName $name) { return $name }
                $script:PresetNote = "fort-presets.txt: fort $($f.L)'s preset can't be used: $shared used"
            }
        }
    } catch { $script:PresetNote = "fort-presets.txt could not be read: $shared used" }
    return $shared
}
foreach ($f in $Forts) { $f.Preset = Get-FortPreset $f }

# The letters of the forts that run (read at each start), all six without a usable file
# (0.118) ... that are set up here: a PC with one fort has one folder, and is missing nothing
$FortsOnFile = Join-Path $MainLogs 'forts-on.txt'
function Get-FortsOn {
    $all = @($Forts | ForEach-Object { $_.L })
    if (-not (Test-Path -LiteralPath $FortsOnFile)) { return @($Forts | Where-Object { Test-Path -LiteralPath (Get-Folder $_) } | ForEach-Object { $_.L }) }
    try {
        $line = @([System.IO.File]::ReadAllLines($FortsOnFile) | ForEach-Object { $_.Trim() } |
                  Where-Object { $_ -and -not $_.StartsWith('#') })[0]
    } catch { return $all }
    if (-not $line -or $line -notmatch '^[A-Fa-f](\s*[,\s]\s*[A-Fa-f])*$') { return $all }
    return @($all | Where-Object { $line.ToUpper().Contains($_) })
}
function Test-On($f) { @(Get-FortsOn) -contains $f.L }

# (0.115) Is there memory for these forts? brain\fort_memory.py answers, by what each one's game was
# measured to take (DF-AI's copy; forts-on.txt's letters, the most important first). $started: the
# letters started a moment ago, their games not up yet. Returns the letters that may start; why the
# others may not is in $MemoryNotes. No answer (an older version, no python): all, as before 0.115.
$MemoryNotes = @()
function Get-FortsThatFit([string[]]$want, [string[]]$started = @()) {
    $script:MemoryNotes = @()
    $tool = Join-Path $Docs 'DF-AI\brain\fort_memory.py'
    if (-not $want.Count -or -not (Test-Path -LiteralPath $tool)) { return $want }
    try {
        $said = @(& python $tool fits --docs $Docs --want ($want -join ',') "--with=$($started -join ',')" 2>$null | ForEach-Object { "$_" })
        $fits = @($said | Where-Object { $_ -match '^FITS( |$)' })[0]
        if ($null -eq $fits) { return $want }
        $script:MemoryNotes = @($said | Where-Object { $_ -match '^HELD ' } | ForEach-Object { $_.Substring(5) })
        return @($want | Where-Object { @($fits.Substring(4).Trim() -split ' ') -contains $_ })
    } catch { return $want }
}

# A keeper holds a lock on logs\keeper.lock while it runs (brain\util.py
# folder_lock), in the window's way, the watchdog's or an old console window.
function Test-Running($f) { Test-LockHeld (Join-Path (Get-Folder $f) 'logs\keeper.lock') }

function Test-LockHeld([string]$lock) {
    if (-not (Test-Path $lock)) { return $false }
    # the keeper locks the file's first byte (msvcrt.locking): try that byte,
    # sharing the file, so a keeper opening it meanwhile is never blocked
    try { $s = [System.IO.File]::Open($lock, 'Open', 'ReadWrite', 'ReadWrite') } catch { return $true }
    try {
        $s.Lock(0, 1)
        $s.Unlock(0, 1)
        return $false
    } catch {
        return $true
    } finally {
        $s.Close()
    }
}

# Every python process (not an editor such as pycharm64.exe), in one look. Ok is
# $false when Windows didn't answer, or hid the command line of one in this
# session (it may be a keeper): then "none found" means unknown, not gone. List
# holds what could be read either way; Why says what was missing.
function Get-PythonSnapshot {
    try {
        $all = @(Get-CimInstance Win32_Process -ErrorAction Stop `
                     -Filter "Name LIKE 'python%.exe' OR Name = 'py.exe' OR Name = 'pyw.exe'")
        $mine = [System.Diagnostics.Process]::GetCurrentProcess().SessionId
        $hidden = @($all | Where-Object { -not $_.CommandLine -and $_.SessionId -eq $mine })
        $why = if ($hidden.Count) { "the command line of python process $($hidden[0].ProcessId) can't be read" } else { '' }
        return @{ Ok = ($hidden.Count -eq 0); List = @($all | Where-Object { $_.CommandLine }); Why = $why }
    } catch {
        return @{ Ok = $false; List = @(); Why = 'Windows did not list the processes' }
    }
}

# The same, looked at again for a few seconds while the answer isn't whole
# (a process that is just ending has no command line for a moment)
function Get-PythonSnapshotSure {
    $snap = Get-PythonSnapshot
    for ($i = 0; $i -lt 3 -and -not $snap.Ok; $i++) {
        Start-Sleep -Seconds 2
        $snap = Get-PythonSnapshot
    }
    return $snap
}

# This python runs this very script: the program, its own options (-u, -X utf8),
# then the full path, literally, letter case aside. A path given to another
# script as an argument doesn't count.
function Test-RunsScript([string]$line, [string]$path) {
    $p = [regex]::Escape($path)
    $line -match ('^\s*(?:"[^"]+"|[^"\s]+)(?:\s+-[XW]\s+\S+|\s+-[^\s"]+)*\s+(?:"' + $p + '"|' + $p + ')(?=\s|$)')
}

# This fort's keeper processes, by its keeper.py's full path only (more than one
# for a moment while a fresh start hands over).
function Get-KeeperProcesses($f, $snap = $null) {
    if ($null -eq $snap) { $snap = Get-PythonSnapshot }
    $path = Get-KeeperPath $f
    @($snap.List | Where-Object { Test-RunsScript $_.CommandLine $path })
}

# The overseer this fort's keeper started (brain\keeper.py command(): the full
# path and --unattended; a dry run by hand has no --unattended and is left alone).
function Get-OverseerProcesses($f, $snap = $null) {
    if ($null -eq $snap) { $snap = Get-PythonSnapshot }
    $path = Get-OverseerPath $f
    @($snap.List | Where-Object { (Test-RunsScript $_.CommandLine $path) -and
                                  ($_.CommandLine -match '\s--unattended(?=\s|$)') })
}

# Ends one process of a snapshot, only if it is still that very process: its
# handle is held first (Windows can't give its number to another meanwhile), then
# its creation time and command line are read again.
# Returns 'ended', 'gone', 'another process now' or 'could not be ended'.
function Stop-SameProcess($p) {
    $h = $null
    try { $h = [System.Diagnostics.Process]::GetProcessById([int]$p.ProcessId) } catch { return 'gone' }
    try {
        if ($null -eq $h.Handle) { return 'could not be ended' }
        $now = Get-CimInstance Win32_Process -Filter "ProcessId = $($p.ProcessId)" -ErrorAction Stop
        if ($null -eq $now) { return 'gone' }
        if (($null -eq $now.CreationDate) -or ($now.CreationDate -ne $p.CreationDate) -or
            ($now.CommandLine -ne $p.CommandLine)) { return 'another process now' }
        $h.Kill()
        if ($h.WaitForExit(5000)) { return 'ended' }
        return 'could not be ended'
    } catch {
        return 'could not be ended'
    } finally {
        $h.Dispose()
    }
}

# K: this fort's keeper ended, then its overseer (that order: a live keeper starts
# its overseer again), looked at again until none is left. No other fort's is touched.
# While its lock is still held the overseer waits: a keeper that has no path (an old
# console one) is alive, and would only start another.
# Returns @{ Clear = none left; Known = every process could be seen; Why; Lines = what was done }.
function Stop-KeeperTree($f) {
    $lines = @()
    for ($round = 0; $round -lt 6; $round++) {
        if ($round) { Start-Sleep -Milliseconds 500 }
        $snap = Get-PythonSnapshot
        $keepers = @(Get-KeeperProcesses $f $snap)
        $overseers = @(Get-OverseerProcesses $f $snap)
        if ($snap.Ok -and ($keepers.Count + $overseers.Count) -eq 0) {
            return @{ Clear = $true; Known = $true; Why = ''; Lines = $lines }
        }
        foreach ($p in $keepers) { $lines += "keeper (process $($p.ProcessId)): $(Stop-SameProcess $p)" }
        if (Test-Running $f) { continue }
        foreach ($p in $overseers) { $lines += "its overseer (process $($p.ProcessId)): $(Stop-SameProcess $p)" }
    }
    return @{ Clear = $false; Known = $snap.Ok; Why = $snap.Why; Lines = $lines }
}

# Starts one fort's keeper: hidden, through cmd so an error before the keeper's
# own log (a bad delivery, a crash at start) lands in logs\keeper-console.txt.
# Not when it runs or is starting (or handing over: its lock comes). An overseer
# left over from a keeper that is gone is ended first: two would fight over the fort.
# When the processes can't all be seen, even after a few seconds: a start by hand
# goes on and says so ($StartNote); the watchdog's ($watchdog) does not.
# Returns 'started', 'running', 'starting', 'no folder', 'launch failed', 'old
# overseer still running', or for the watchdog only 'unknown' and 'held' (the
# owner stopped it meanwhile).
function Start-KeeperProcess($f, [string]$preset = '', [bool]$watchdog = $false) {
    $script:StartNote = ''
    $dir = Get-Folder $f
    if (-not (Test-Path -LiteralPath $dir)) { return 'no folder' }
    if (Test-Running $f) { return 'running' }
    $snap = Get-PythonSnapshotSure
    if ($watchdog -and (Get-OwnerStop $f)) { return 'held' }
    if (@(Get-KeeperProcesses $f $snap).Count) { return 'starting' }
    if (-not $snap.Ok) {
        $script:StartNote = $snap.Why
        if ($watchdog) { return 'unknown' }
    }
    if (Test-Running $f) { return 'running' }      # it may have come while this looked
    foreach ($p in @(Get-OverseerProcesses $f $snap)) {
        if ((Stop-SameProcess $p) -eq 'could not be ended') { return 'old overseer still running' }
    }
    # (0.118) nobody named a preset in a file: the dead keeper's own goes on, not the default over it
    $was = if ($watchdog -and -not $preset -and -not (Test-PresetNamed $f)) { Get-WantedArgs $f } else { $null }
    if ($was) { $preset = $was.Preset } elseif (-not $preset) { $preset = Get-FortPreset $f }
    $f.Preset = $preset
    New-Item -ItemType Directory -Force -Path (Join-Path $dir 'logs') | Out-Null
    # a stop asked of the keeper that is gone would stop the new one
    if (-not $watchdog) { Clear-StopFile $f; Clear-Starts "fort $($f.L)" }
    $line = "python `"$(Get-KeeperPath $f)`" --revive --preset `"$preset`" 2>> logs\keeper-console.txt"
    if ($was -and -not $was.Preset) { $line = $line.Replace(' --preset ""', '') }
    if ($was -and -not $was.Revive) { $line = $line.Replace(' --revive', '') }
    # S may have been pressed since the first look
    if ($watchdog -and (Get-OwnerStop $f)) { return 'held' }
    try {
        Start-Process -FilePath 'cmd.exe' -WorkingDirectory $dir -WindowStyle Hidden `
            -ArgumentList @('/d', '/c', $line) -ErrorAction Stop | Out-Null
    } catch { return 'launch failed' }
    return 'started'
}

# the hourly status, hidden, in the background (it takes a few seconds)
function Start-StatusOnce {
    if (-not (Test-Path $Runner)) { return $false }
    Start-Process -FilePath 'python' -ArgumentList @("`"$Runner`"", '--status-once') `
        -WorkingDirectory (Split-Path $Runner) -WindowStyle Hidden | Out-Null
    return $true
}

function New-StopNote([string]$by, [string]$why) {
    if (-not $why) { $why = 'no reason given' }
    [ordered]@{ by = $by; why = $why; at = (Get-Date).ToString('yyyy-MM-ddTHH:mm:sszzz') } |
        ConvertTo-Json -Compress
}

# UTF-8 with no BOM (the keeper reads either way)
function Write-NoteFile([string]$path, [string]$json) {
    New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
    [System.IO.File]::WriteAllText($path, $json, (New-Object System.Text.UTF8Encoding($false)))
}

function Write-StopFile($f, [string]$by, [string]$why) {
    $note = [ordered]@{ by = $by; why = $(if ($why) { $why } else { 'no reason given' })
                        at = (Get-Date).ToString('yyyy-MM-ddTHH:mm:sszzz'); logs = (Join-Path (Get-Folder $f) 'logs') }
    Write-NoteFile (Get-StopFile $f) ($note | ConvertTo-Json -Compress)
}
function Set-OwnerStop($f, [string]$by, [string]$why) { Write-NoteFile (Get-OwnerStopFile $f) (New-StopNote $by $why) }

# A stop request left for a keeper that no longer runs (only the owner's own
# starts and K take it away; the watchdog never does)
function Clear-StopFile($f) { Remove-Item -LiteralPath (Get-StopFile $f) -Force -ErrorAction SilentlyContinue }

# R and the window's start: the owner wants them running again
function Clear-OwnerStop {
    foreach ($f in $Forts) { Remove-Item -LiteralPath (Get-OwnerStopFile $f) -Force -ErrorAction SilentlyContinue }
    Remove-Item -LiteralPath $GlobalOwnerStop -Force -ErrorAction SilentlyContinue
}

# The owner-stop marker that holds this fort (its own, else the global one), or $null
function Get-OwnerStop($f) {
    foreach ($p in @((Get-OwnerStopFile $f), $GlobalOwnerStop)) {
        if (Test-Path -LiteralPath $p) { return Get-Item -LiteralPath $p }
    }
    return $null
}

# --- (0.110) what the watchdog goes by

function Get-WantedFile($f) { Join-Path (Get-Folder $f) 'logs\keeper-wanted.json' }

# Minutes since this fort's keeper was last alive, by its own marker; $null when
# it was stopped in order (or never started): then nobody starts it but the owner.
function Get-WantedAge($f) {
    $p = Get-WantedFile $f
    if (-not (Test-Path -LiteralPath $p)) { return $null }
    return ((Get-Date) - (Get-Item -LiteralPath $p).LastWriteTime).TotalMinutes
}

# Minutes since that keeper began, by its marker's own word; 0 when it can't be told
function Get-WantedSince($f) {
    try {
        $d = [System.IO.File]::ReadAllText((Get-WantedFile $f)) | ConvertFrom-Json
        return ((Get-Date) - [datetime]$d.since).TotalMinutes
    } catch { return 0 }
}

# (0.118) How that keeper was started, by its marker: @{ Preset ('' = none); Revive }; $null when it can't be told
function Get-WantedArgs($f) {
    try { $d = [System.IO.File]::ReadAllText((Get-WantedFile $f)) | ConvertFrom-Json } catch { return $null }
    if ($null -eq $d -or $null -eq $d.argv) { return $null }
    $a = @($d.argv)
    $preset = ''
    for ($i = 0; $i -lt $a.Count; $i++) {
        if ($a[$i] -eq '--preset' -and $i + 1 -lt $a.Count) { $preset = [string]$a[$i + 1] }
        elseif ([string]$a[$i] -like '--preset=*') { $preset = ([string]$a[$i]).Substring(9) }
    }
    $preset = $preset.Trim()
    if ($preset -and -not (Test-PresetName $preset)) { return $null }
    return @{ Preset = $preset; Revive = ($a -contains '--revive') }
}

# Does a file of the owner's name this fort's preset (fort-presets.txt its line, or aa-preset.txt)?
function Test-PresetNamed($f) {
    if (Test-Path -LiteralPath $PresetFile) { return $true }
    if (-not (Test-Path -LiteralPath $FortPresetFile)) { return $false }
    try { return @([System.IO.File]::ReadAllLines($FortPresetFile) | Where-Object { $_ -match ('^\s*' + $f.L + '\s*=\s*\S') }).Count -gt 0 }
    catch { return $true }
}

# (0.118) Is one of these processes the very keeper whose marker grew old? An older version's keeper renews none:
# beside a marker left from before, it is at work and must not be ended.
function Test-MarkerIs($f, $procs) {
    try {
        $d = [System.IO.File]::ReadAllText((Get-WantedFile $f)) | ConvertFrom-Json
        if (-not $d.pid -or -not $d.born) { return $false }
        return @($procs | Where-Object { $_.ProcessId -eq $d.pid -and $_.CreationDate -and
            [Math]::Abs($_.CreationDate.ToFileTimeUtc() - [long]$d.born) -lt 20000000 }).Count -gt 0
    } catch { return $false }
}

# The watchdog's count of its own starts of $what (keeper-watchdog.ps1 Test-MayStart) begun anew
$StartsFile = Join-Path $MainLogs 'watchdog-starts.txt'
function Clear-Starts([string]$what) {
    if (-not (Test-Path -LiteralPath $StartsFile)) { return }
    try {
        $all = @([System.IO.File]::ReadAllLines($StartsFile))
        $keep = @($all | Where-Object { $_.Length -gt 20 -and $_.Substring(20) -ne $what -and $_.Substring(20) -ne "$what said" })
        if ($keep.Count -ne $all.Count) { [System.IO.File]::WriteAllLines($StartsFile, [string[]]$keep) }
    } catch { }
}

# The night queue (tools\night_queue.py; DF-AI\logs\night\night.json, its lock beside it).
# Returns 'none', 'at work' or 'broken off' (it never ended, and nobody holds the lock), and the state read.
# One whose time is up meanwhile is only closed up: saves put back, the summary written.
$NightDir = Join-Path $MainLogs 'night'
$NightFile = Join-Path $NightDir 'night.json'
function Get-Night {
    if (-not (Test-Path -LiteralPath $NightFile)) { return @{ Is = 'none'; State = $null } }
    if (Test-LockHeld (Join-Path $NightDir 'keeper.lock')) { return @{ Is = 'at work'; State = $null } }
    try { $d = [System.IO.File]::ReadAllText($NightFile) | ConvertFrom-Json } catch { return @{ Is = 'none'; State = $null } }
    if ($null -eq $d -or $d.phase -ne 'running') { return @{ Is = 'none'; State = $null } }
    return @{ Is = 'broken off'; State = $d }
}

# The night taken up again: hidden, its words in DF-AI\logs\night\resume.txt
function Start-NightAgain($state) {
    if (-not (Test-Path -LiteralPath $state.tool)) { return $false }
    $env:DFAI_NIGHT_STATE = $NightFile
    $line = "`"`"$($state.python)`" -u `"$($state.tool)`" resume >> `"$(Join-Path $NightDir 'resume.txt')`" 2>&1`""
    Start-Process -FilePath 'cmd.exe' -WorkingDirectory $NightDir -WindowStyle Hidden -ArgumentList @('/d', '/s', '/c', $line) | Out-Null
    return $true
}
