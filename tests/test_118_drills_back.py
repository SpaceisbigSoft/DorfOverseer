"""(0.118, 1.5, 2.11, 10.5) What was found by following a killed game, a killed keeper and the setup guide to their ends.

  * the only game of a PC (one fort; every crash drill) stood ten minutes before it was opened again, so it could
    never be back within ten: held 300 s now, as long as Windows' shutdown of 16 Nov took and one minute more
  * a drill's look at a file Windows holds for a moment ended the whole run
  * the watchdog gave the guide's own fort (keeper --preset "Garden fort", no preset file) War-hold
  * a keeper of an older version beside an old marker looked hung to the watchdog
  * starters on a PC with one fort, and without the test runner that isn't in the project

    python tests/test_118_drills_back.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp()) / "in"      # (not in the temp folder itself: with a world.sav there it reads as a folder of saves to other tests)
TMP.mkdir()
os.environ["DFAI_LOG_DIR"] = str(TMP / "logs")
from harness import finish, skip, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import night_drill  # noqa: E402
import night_guard  # noqa: E402
import revive  # noqa: E402
import session_end  # noqa: E402
from dfhack import GameNotRunning  # noqa: E402

LAUNCH = ROOT / "tools" / "launch"
SHELL = shutil.which("powershell") or shutil.which("pwsh")
FIRST_CYCLE_S = 120          # from the start of the game to the first full cycle: fort B, 24 Dec, 06:10:05 to 06:12:02


@test("the only game on the PC is killed: opened again early enough to be back in play within ten minutes, but not while Windows may be going down")
def _():
    class Df:
        up = True

        def run(self, *_a):
            if not self.up:
                raise GameNotRunning("no")
            return "WORLD-LOADED SITE=7 DFPATH="
    for late in range(0, 61, 5):                             # (killed so long after the reviver's last look)
        t, launched, df = [10_000.0], [], Df()
        rv = revive.Reviver(lambda s: None, dfhack=df, launcher=lambda c: launched.append(t[0]), clock=lambda: t[0])
        rv.df_running, rv.any_df = (lambda: False), (lambda: False)
        rv.session_ending, rv.own_folder = (lambda: None), (lambda: None)
        was, revive.launch_command = revive.launch_command, lambda: "D:/DF-B/Dwarf Fortress.exe"
        try:
            rv.tick()
            killed, df.up = t[0] + 60 - late, False
            while not launched and t[0] < killed + 1200:
                t[0] += 5                                    # (the keeper's chores)
                rv.tick()
        finally:
            revive.launch_command = was
        gone = launched[0] - killed
        assert gone + FIRST_CYCLE_S < night_drill.BACK_S, (late, gone)
        assert gone > 240, "16 Nov: the consoles were ended four minutes after the games"
    assert session_end.all_closed_hold_s() == 300


@test("a drill goes on when a file can't be read for a moment; a torn save is torn once its holder lets go")
def _():
    class Slot:
        n = 0

        def ticks(self):
            self.n += 1
            if self.n < 4:
                raise PermissionError("held")
            return None
    d = night_drill.Drill(Slot(), ["game"], lambda s: None)
    for _i in range(5):
        d.tick()
    assert d.todo == ["game"] and d.unread == 0
    d.s.n = -1000
    try:
        for _i in range(200):
            d.tick()
        raise AssertionError("a file that never can be read is said")
    except PermissionError:
        pass

    class Held(type(Path())):
        left = 3

        def open(self, *a, **k):
            if Held.left:
                Held.left -= 1
                raise PermissionError("held")
            return super().open(*a, **k)
    sav, sleep = Held(TMP / "world.sav"), night_drill.time.sleep
    Path(TMP / "world.sav").write_bytes(b"x" * 100)
    night_drill.time.sleep = lambda s: None
    try:
        night_drill.tear(sav)
    finally:
        night_drill.time.sleep = sleep
    got = (TMP / "world.sav").read_bytes()
    assert len(got) == 100 and got.endswith(b"\0" * 50) and Held.left == 0


@test("a path with an accent: PowerShell is asked for UTF-8 and read as such, so the own game is known")
def _():
    exe, seen = "C:\\Users\\Jos\u00e9\\DF\\Dwarf Fortress.exe", []

    def run(cmd, **k):
        seen.append((cmd[-1], k.get("encoding")))
        body = exe if "|' + $_.Path" not in cmd[-1] else f"42|{exe}"
        out = body.encode("utf-8" if "OutputEncoding" in cmd[-1] else "cp850").decode(k.get("encoding") or "cp1252", "replace")
        return subprocess.CompletedProcess(cmd, 0, out, "")
    assert revive._exe_pids(exe, run) == [42] and revive.df_running(run, exe) is True
    if os.name == "nt":
        assert night_guard.command_line(5, run) == exe
    assert seen and all(e == "utf-8" and "OutputEncoding" in c for c, e in seen)


# --- the launchers, their own functions ---------------------------------------------------------------------------------

def ps(docs: Path, script: str) -> list[str]:
    if not SHELL:
        skip("no PowerShell here")
    f = docs / "ask.ps1"
    f.write_text(". (Join-Path $PSScriptRoot 'keepers-common.ps1')\n" + script, encoding="utf-8")
    r = subprocess.run([SHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(f)], capture_output=True, text=True,
                       errors="replace", timeout=120)
    assert not r.stderr.strip(), r.stderr
    return [x.strip() for x in r.stdout.splitlines() if x.strip()]


def docs(*forts) -> Path:
    d = Path(tempfile.mkdtemp(prefix="Jo Docs ")).resolve()
    shutil.copy(LAUNCH / "keepers-common.ps1", d)
    for x in forts:
        (d / x / "logs").mkdir(parents=True)
    return d


STARTS = r"""
function Get-PythonSnapshotSure { @{ Ok = $true; List = @(); Why = '' } }
function Test-Running($f) { $false }
function Start-Process { param($FilePath, $WorkingDirectory, $WindowStyle, $ArgumentList, $ErrorAction) $script:Line = $ArgumentList[-1] }
foreach ($w in $true, $false) { $did = Start-KeeperProcess $Forts[0] '' $w; "$did $($Line -replace '^python "[^"]*" ?', '' -replace ' ?2>>.*', '')" }
"""


@test("the watchdog starts a fort as its dead keeper ran, where no file names a preset; the owner's files and his own start come first")
def _():
    d = docs("DF-AI")
    mark = d / "DF-AI" / "logs" / "keeper-wanted.json"

    def went(argv) -> list[str]:
        mark.write_text(json.dumps({"pid": 5, "argv": argv} if argv is not None else {}))
        return ps(d, STARTS)
    war = 'started --revive --preset "War-hold"'
    assert went(["--revive", "--preset", "Garden fort"]) == ['started --revive --preset "Garden fort"', war]
    assert went(["--revive", "--preset=Monastery"])[0] == 'started --revive --preset "Monastery"'
    assert went(["--revive"])[0] == "started --revive", "the window's own sliders"
    assert went(["--ai", "--preset", "Garden fort"])[0] == 'started --preset "Garden fort"', "never opened by itself before; no tokens"
    assert went(None) == [war, war] and went(["--preset", 'a" & del'])[0] == war
    (d / "DF-AI" / "logs" / "fort-presets.txt").write_text("B = Monastery\n")
    assert went(["--revive", "--preset", "Garden fort"])[0].endswith('"Garden fort"')
    (d / "DF-AI" / "logs" / "fort-presets.txt").write_text("A = Deep mine\n")
    assert went(["--revive", "--preset", "Garden fort"])[0].endswith('"Deep mine"')
    (d / "DF-AI" / "logs" / "fort-presets.txt").unlink()
    (d / "DF-AI" / "logs" / "aa-preset.txt").write_text("Hermit hold\n")
    assert went(["--revive", "--preset", "Garden fort"])[0].endswith('"Hermit hold"')


@test("only the very keeper whose marker grew old can be taken for hung: not another process, nor its number begun at another time")
def _():
    d = docs("DF-AI")
    out = ps(d, r"""
$at = Get-Date
$p = @(@{ ProcessId = 5; CreationDate = $at })
foreach ($m in @(@{ pid = 5; born = $at.ToFileTimeUtc() }, @{ pid = 6; born = $at.ToFileTimeUtc() }, @{ pid = 5; born = $at.AddMinutes(-9).ToFileTimeUtc() }, @{ pid = 5 })) {
    [System.IO.File]::WriteAllText((Get-WantedFile $Forts[0]), ($m | ConvertTo-Json -Compress))
    "$(Test-MarkerIs $Forts[0] $p)"
}
"$(Test-MarkerIs $Forts[0] @())"
""")
    assert out == ["True", "False", "False", "False", "False"], out
    text = (LAUNCH / "keeper-watchdog.ps1").read_text(encoding="utf-8")
    assert text.index("Test-MarkerIs $f") < text.index("Stop-KeeperTree $f")


@test("without forts-on.txt the forts that are set up run, not six; with it, its letters")
def _():
    d = docs("DF-AI", "DF-AI-C")
    ask = "\"on $(@(Get-FortsOn) -join '')\""
    assert ps(d, ask) == ["on AC"]
    (d / "DF-AI" / "logs" / "forts-on.txt").write_text("A B\n")
    assert ps(d, ask) == ["on AB"]


@test("the watchdog's task runs at normal priority; what isn't in the project is not called")
def _():
    assert "-Priority 4" in (LAUNCH / "install-watchdog-task.ps1").read_text(encoding="utf-8"), "7, the default, is below normal, and is inherited by the game"
    assert "if ((Test-Path -LiteralPath $Runner) -and $latest" in (LAUNCH / "keeper-watchdog.ps1").read_text(encoding="utf-8")
    assert "if (Test-Path -LiteralPath $Dashboard) { & python $Dashboard" in (LAUNCH / "start-keepers.ps1").read_text(encoding="utf-8")


if __name__ == "__main__":
    finish()
