# DF AI Overseer: the night queue, one start (0.110).
#
#   "Start the night.bat"                        the plan night-plan.json beside this file
#   start-night.ps1 -Plan D:\other.json          another plan
#   start-night.ps1 -Check                       only looks: what would be played, what is in the way
#   start-night.ps1 -Stop                        ends the running night: every game saved and closed
#
# It lives in Documents, beside the DF-AI folders. The queue's code is the plan's
# "tool" (a full path to a tools\night_queue.py), else DF-AI's own. Ctrl+C once
# ends the night in order; closing this window doesn't: the runs go on by themselves
# until their time, and the watchdog takes the queue up again.

param([string]$Plan = '', [switch]$Check, [switch]$Stop)

$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $Plan) { $Plan = Join-Path $Here 'night-plan.json' }
$Tool = Join-Path $Here 'DF-AI\tools\night_queue.py'
if (Test-Path -LiteralPath $Plan) {
    try {
        $named = ([System.IO.File]::ReadAllText($Plan) | ConvertFrom-Json).tool
        if ($named) { $Tool = $named }
    } catch { Write-Host "The plan can't be read: $Plan" -ForegroundColor Red; exit 3 }
} elseif (-not $Stop) {
    Write-Host "There is no plan: $Plan" -ForegroundColor Red
    exit 3
}
if (-not (Test-Path -LiteralPath $Tool)) { Write-Host "Not found: $Tool" -ForegroundColor Red; exit 3 }
$env:DFAI_NIGHT_STATE = Join-Path $Here 'DF-AI\logs\night\night.json'
if ($Stop) { & python -u $Tool stop; exit $LASTEXITCODE }
$Host.UI.RawUI.WindowTitle = 'DF AI Overseer: the night'
if ($Check) { & python -u $Tool check $Plan } else { & python -u $Tool run $Plan }
exit $LASTEXITCODE
