"""(23 Dec 2026) The keepers' launcher with all six forts on one preset.

Until now a keeper was found by "keeper.py" and its preset: with War-hold on all
six, K ended every fort's keeper (and left the overseers alive), and one live
keeper hid the dead ones from the watchdog. Now: the fort's own full path.

The matching is checked here on command lines as Windows shows them, with the
rule written again in Python and the scripts' text checked beside it. Where
there is a PowerShell (the owner's PC; pwsh) the scripts are also parsed, and on
Windows the real functions run on made-up processes and on two small dummy keepers.

    python tests/test_106_launcher.py
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, skip  # noqa: E402

import keeper  # noqa: E402

LAUNCH = ROOT / "tools" / "launch"
DOCS = "C:\\Users\\player\\Documents"
DIRS = {"A": "DF-AI", "B": "DF-AI-B", "C": "DF-AI-C", "D": "DF-AI-D", "E": "DF-AI-E", "F": "DF-AI-F"}
SHELL = shutil.which("powershell") or shutil.which("pwsh")


def _read(name: str) -> str:
    return (LAUNCH / name).read_text(encoding="utf-8")


def _fn(text: str, name: str) -> str:
    """A function's text, to its closing brace at the line's start (or one line)."""
    at = text.index("function " + name)
    line = text[at:text.index("\n", at)]
    return line if line.rstrip().endswith("}") else text[at:text.index("\n}", at) + 2]


def _bare(text: str) -> str:
    return "\n".join(x for x in text.splitlines() if not x.lstrip().startswith("#"))


def has_path(line: str | None, path: str) -> bool:
    """keepers-common.ps1's Test-HasPath, in Python."""
    line = line or ""
    at = line.lower().find(path.lower())
    if at < 0:
        return False
    end = at + len(path)
    return (at == 0 or line[at - 1] in '" ') and (end == len(line) or line[end] in '" ')


def keeper_path(f: str) -> str:
    return f"{DOCS}\\{DIRS[f]}\\brain\\keeper.py"


def started_line(f: str, preset: str = "War-hold") -> str:
    """What Start-KeeperProcess hands to cmd for this fort, from the script's own text."""
    m = re.search(r'\$line = "(python .*)"\n', _fn(_read("keepers-common.ps1"), "Start-KeeperProcess"))
    assert m, "the start command wasn't found"
    line = m.group(1).replace('`"', '"').replace("$(Get-KeeperPath $f)", keeper_path(f)).replace("$preset", preset)
    assert "$" not in line and "`" not in line, line
    return line


@test("six keepers on one preset: each start command matches its own fort and no other")
def _():
    lines = {f: started_line(f).split(" 2>> ")[0] for f in DIRS}
    for f in DIRS:
        assert [g for g in DIRS if has_path(lines[g], keeper_path(f))] == [f], (f, lines)
    # a dead fort B beside five live ones is seen as dead
    assert not any(has_path(lines[g], keeper_path("B")) for g in DIRS if g != "B")
    # cmd keeps the quotes only while the command itself doesn't begin with one
    assert started_line("A").startswith('python "') and '--revive --preset "War-hold"' in started_line("A")


@test("the path as a whole word, letter case aside: no longer name, no backup copy, no line that is missing")
def _():
    p = keeper_path("A")
    assert has_path(f'"C:\\Python312\\python.exe" {p.upper()} --revive', p) and has_path(p, p)
    for other in (None, "", p + ".bak", "D:\\old\\" + p, f"python {p}w --revive",
                  "python brain\\keeper.py --revive --preset War-hold"):
        assert not has_path(other, p), other
    common = _fn(_read("keepers-common.ps1"), "Test-HasPath")
    assert "OrdinalIgnoreCase" in common and "-like" not in common and "-match" not in common
    assert """($at -eq 0) -or ('" '.IndexOf($line[$at - 1]) -ge 0)""" in common
    assert """($end -eq $line.Length) -or ('" '.IndexOf($line[$end]) -ge 0)""" in common


@test("the real keeper starts its overseer, and itself again, by the full path the launcher looks for")
def _():
    cmd = keeper.command(False, "War-hold")
    assert str(ROOT / "brain" / "overseer.py") in cmd and "--unattended" in cmd, cmd
    seen = []
    real = keeper.subprocess.Popen
    keeper.subprocess.Popen = lambda c, **kw: seen.append(c)
    try:
        keeper.respawn(["--revive", "--preset", "War-hold"])
    finally:
        keeper.subprocess.Popen = real
    assert str(ROOT / "brain" / "keeper.py") in seen[0], seen
    over = _fn(_read("keepers-common.ps1"), "Get-OverseerProcesses")
    assert "Get-OverseerPath $f" in over and "'--unattended'" in over


@test("a keeper is found by its path only: no preset in the matching, nor a wildcard on the command line")
def _():
    common = _read("keepers-common.ps1")
    for name in ("Get-KeeperProcesses", "Get-OverseerProcesses"):
        body = _bare(_fn(common, name))
        assert "Preset" not in body and "-like" not in body and "Test-HasPath $_.CommandLine $path" in body, body
    for p in LAUNCH.glob("*.ps1"):
        assert "CommandLine -like" not in _bare(p.read_text(encoding="utf-8")), p.name


@test("K: asks which fort (or all) and Y, marks first, ends keeper then overseer, and names the fort")
def _():
    kill = _fn(_read("start-keepers.ps1"), "Kill-Stuck")
    order = ["Force-stop which fort?", "$pick = [Console]::ReadKey", "-ne 'Y'", "Set-OwnerStop", "Stop-KeeperTree $f"]
    at = [kill.index(x) for x in order]
    assert at == sorted(at), at
    assert "foreach ($f in $chosen)" in kill and "foreach ($f in $left)" not in kill and "foreach ($f in $Forts)" not in kill
    assert "$pick -eq '0'" in kill and "$_.L -eq $pick" in kill
    assert 'fort $($f.L): force-stopped' in kill and "-not $did.Known" in kill and "-not $did.Clear" in kill
    tree = _fn(_read("keepers-common.ps1"), "Stop-KeeperTree")
    assert tree.index("foreach ($p in $keepers)") < tree.index("foreach ($p in $overseers)")
    assert tree.index("-not $snap.Ok") < tree.index("Clear = $true")     # no answer is never "none left"


@test("a kill: the handle held, then the creation time read again, then the kill; no other kill in the scripts")
def _():
    same = _fn(_read("keepers-common.ps1"), "Stop-SameProcess")
    order = ["GetProcessById", "$h.Handle", "Get-CimInstance", "$now.CreationDate -ne $p.CreationDate", "$h.Kill()"]
    at = [same.index(x) for x in order]
    assert at == sorted(at), at
    whole = "\n".join(_bare(p.read_text(encoding="utf-8")) for p in LAUNCH.glob("*.ps1"))
    assert whole.count(".Kill()") == 1 and "Stop-Process" not in whole and "taskkill" not in whole


@test("S: one key, Y and a reason, every fort, and no look at the process list (quick)")
def _():
    stop = _fn(_read("start-keepers.ps1"), "Stop-All")
    assert "Stop all six keepers? (Y/N)" in stop and "Read-Host 'Why (a few words, Enter to skip)'" in stop
    assert "foreach ($f in $Forts)" in stop and stop.index("Set-OwnerStop") < stop.index("Write-StopFile")
    for slow in ("Get-PythonSnapshot", "Get-KeeperProcesses", "Get-CimInstance", "Stop-KeeperTree"):
        assert slow not in stop, slow


@test("fort A's owner stop and the hold for all six are two files")
def _():
    common = _read("keepers-common.ps1")
    own = re.search(r"function Get-OwnerStopFile.*'logs\\([\w.-]+)'", common).group(1)
    every = re.search(r"\$GlobalOwnerStop = Join-Path \$MainLogs '([\w.-]+)'", common).group(1)
    assert own == "keeper-owner-stop.json" and every == "keeper-owner-stop-all.json"
    one = _read("start-one-keeper.ps1")
    assert "Remove-Item -LiteralPath (Get-OwnerStopFile $f)" in one and "Clear-OwnerStop" not in one


@test("one preset for all six: aa-preset.txt, else War-hold; no other list of presets anywhere")
def _():
    common = _read("keepers-common.ps1")
    assert "'aa-preset.txt'" in common and "$DefaultPreset = 'War-hold'" in common
    for p in LAUNCH.iterdir():
        t = p.read_text(encoding="utf-8")
        for name in ("Monastery", "Hermit hold", "Deep mine", "Garden fort"):
            assert name not in t, (p.name, name)
    rx = re.compile(re.search(r"\$name -match '([^']+)'", common).group(1))
    for good in ("War-hold", "Merchant city", "Père's fort & co"):
        assert rx.match(good), good
    for bad in ("", "-x", 'a" & del', "%PATH%", "a\\", "x" * 61):
        assert not re.fullmatch(rx.pattern.rstrip("$"), bad), bad


@test("the watchdog and the single start use the shared functions; nothing pending can block a start")
def _():
    dog, one = _read("keeper-watchdog.ps1"), _read("start-one-keeper.ps1")
    assert "Start-KeeperProcess $f '' $true" in dog and "$did -eq 'unknown'" in dog
    assert dog.index("Get-OwnerStop $f") < dog.index("Get-KeeperProcesses $f") < dog.index("Start-KeeperProcess $f")
    assert "keepers-common.ps1" in one and "Start-KeeperProcess $f $Preset" in one and "function " not in _bare(one)
    start = _fn(_read("keepers-common.ps1"), "Start-KeeperProcess")
    assert start.index("Test-Running $f") < start.index("Get-KeeperProcesses") < start.index("Get-OverseerProcesses") \
        < start.index("Start-Process")
    for p in LAUNCH.glob("*.ps1"):
        assert "pending" not in p.read_text(encoding="utf-8").lower(), p.name


@test("what Claude Helper calls is as it was: -Fort and -Preset, -StartOnly, and the exit codes")
def _():
    one, win = _read("start-one-keeper.ps1"), _read("start-keepers.ps1")
    assert "[ValidateSet('A', 'B', 'C', 'D', 'E', 'F')][string]$Fort" in one and "[string]$Preset = ''" in one
    assert "param([switch]$StartOnly)" in win and "if ($StartOnly) {" in win
    assert "exit 0" in one and "exit 1" in one and "exit 0" in win and "exit 1" in win


@test("for Windows PowerShell 5.1: plain ASCII, no newer syntax, no \"$name:\" read as a drive")
def _():
    for p in LAUNCH.glob("*.ps1"):
        text = p.read_bytes().decode("ascii")       # with no BOM 5.1 reads other letters wrong
        code = _bare(text)
        for new in ("??", "&&", "||", "?.", "-Parallel"):
            assert new not in code, (p.name, new)
        for m in re.finditer(r"\$(\w+):", code):
            assert m.group(1) in ("script", "env"), (p.name, m.group(0))


def _powershell(folder: Path, body: str) -> list[str]:
    driver = folder / "driver.ps1"
    driver.write_text(body, encoding="ascii")
    r = subprocess.run([SHELL, "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(driver)],
                       capture_output=True, text=True, errors="replace", timeout=120, stdin=subprocess.DEVNULL)
    assert r.returncode == 0, (r.stdout, r.stderr)
    return [x.strip() for x in r.stdout.splitlines() if x.strip()]


@test("PowerShell itself parses every script")
def _():
    if not SHELL:
        skip("no PowerShell here")
    with tempfile.TemporaryDirectory() as t:
        out = _powershell(Path(t), f"""
foreach ($p in Get-ChildItem -LiteralPath '{LAUNCH}' -Filter *.ps1) {{
    $tok = $null; $err = $null
    [System.Management.Automation.Language.Parser]::ParseFile($p.FullName, [ref]$tok, [ref]$err) | Out-Null
    foreach ($e in $err) {{ "BAD $($p.Name) line $($e.Extent.StartLineNumber): $($e.Message)" }}
    "read $($p.Name)"
}}
""")
    assert not [x for x in out if x.startswith("BAD")], out
    assert len(out) == len(list(LAUNCH.glob("*.ps1"))), out


@test("on Windows, the real functions: the preset file, and one shared preset with B dead")
def _():
    if not SHELL or os.name != "nt":
        skip("needs PowerShell on Windows")
    with tempfile.TemporaryDirectory() as t:
        docs = Path(t).resolve()
        (docs / "DF-AI" / "logs").mkdir(parents=True)
        shutil.copy(LAUNCH / "keepers-common.ps1", docs)
        out = _powershell(docs, r"""
. (Join-Path $PSScriptRoot 'keepers-common.ps1')
"preset1 $(Get-SharedPreset)"
Set-Content -LiteralPath $PresetFile -Value @('# all six', 'Merchant city')
"preset2 $(Get-SharedPreset)"
Set-Content -LiteralPath $PresetFile -Value 'bad"name'
"preset3 $(Get-SharedPreset)"
$made = @($Forts | Where-Object { $_.L -ne 'B' } | ForEach-Object {
    @{ ProcessId = 1; CommandLine = "python `"$((Get-KeeperPath $_).ToUpper())`" --revive --preset `"War-hold`"" } })
$made += @{ ProcessId = 2; CommandLine = $null }
$snap = @{ Ok = $true; List = $made }
foreach ($f in $Forts) { "$($f.L) $(@(Get-KeeperProcesses $f $snap).Count)" }
""")
    assert out == ["preset1 War-hold", "preset2 Merchant city", "preset3 War-hold",
                   "A 1", "B 0", "C 1", "D 1", "E 1", "F 1"], out


DUMMY = """import subprocess, sys, time
from pathlib import Path
here = Path(__file__).resolve().parent
if Path(__file__).name == "keeper.py":
    subprocess.Popen([sys.executable, str(here / "overseer.py"), "--autopilot", "--unattended"])
for _ in range(900):
    (here / (Path(__file__).stem + ".alive")).write_text(str(time.time()))
    time.sleep(0.1)
"""


@test("on Windows, K's own function: B's dummy keeper and overseer ended, C's (the same preset) run on")
def _():
    if not SHELL or os.name != "nt":
        skip("needs PowerShell on Windows")
    docs = Path(tempfile.mkdtemp()).resolve()
    procs = {}

    def beats(d: str) -> list[bool]:
        """Is this fort's keeper, and its overseer, still writing?"""
        files = [docs / d / "brain" / f"{n}.alive" for n in ("keeper", "overseer")]
        for p in files:
            p.unlink(missing_ok=True)
        time.sleep(3)
        return [p.exists() for p in files]
    try:
        shutil.copy(LAUNCH / "keepers-common.ps1", docs)
        for d in ("DF-AI-B", "DF-AI-C"):
            brain = docs / d / "brain"
            brain.mkdir(parents=True)
            for n in ("keeper.py", "overseer.py"):
                (brain / n).write_text(DUMMY, encoding="utf-8")
            procs[d] = subprocess.Popen([sys.executable, str(brain / "keeper.py"), "--preset", "War-hold"])
        until = time.time() + 20
        while time.time() < until and not all((docs / d / "brain" / "overseer.alive").exists() for d in procs):
            time.sleep(0.2)
        out = _powershell(docs, r"""
. (Join-Path $PSScriptRoot 'keepers-common.ps1')
$did = Stop-KeeperTree $Forts[1]
"clear $($did.Clear)"
$did.Lines
""")
        assert out[0] == "clear True", out
        assert any(x.startswith("keeper ") and x.endswith("ended") for x in out), out
        assert any(x.startswith("its overseer ") and x.endswith("ended") for x in out), out
        assert beats("DF-AI-B") == [False, False] and beats("DF-AI-C") == [True, True], out
    finally:
        for d in procs:         # the dummies end by themselves after 90 s at most
            procs[d].kill()
        shutil.rmtree(docs, ignore_errors=True)


if __name__ == "__main__":
    finish()
