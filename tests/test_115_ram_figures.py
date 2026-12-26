"""(0.115, ram) What a fort takes of the memory: the measure, the figure out of it, the start checks that go by it.

    python tests/test_115_ram_figures.py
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
from harness import finish, skip, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tools"))
TMP = Path(tempfile.mkdtemp())
import dfhack  # noqa: E402

dfhack.CONFIG_PATH = TMP / "config.json"
import fort_memory as M  # noqa: E402
import fresh_start  # noqa: E402
import night_guard  # noqa: E402

fresh_start.PC_DIR = TMP / "pc" / "fresh-starts"
SHELL = shutil.which("powershell") or shutil.which("pwsh")


def load(peak, hours=3.0, first=None, last=None):
    return {"born": 1, "hours": hours, "first": peak if first is None else first, "last": peak if last is None else last, "peak": peak}


def docs(measured: dict, on: str | None = None) -> Path:
    """A Documents with six forts, and the books of those in `measured`."""
    d = Path(tempfile.mkdtemp(dir=TMP))
    for name, x in M.LETTERS.items():
        (d / name / "logs").mkdir(parents=True)
        f = M._file(d / name)
        f.unlink(missing_ok=True)
        if x in measured:
            M._write(f, {"folder": str(d / name), "loads": measured[x]})
    if on:
        (d / "DF-AI" / "logs" / "forts-on.txt").write_text(on)
    return d


def shut(folder, run):
    return 0.0


@test("the measure is of this very process: what it asks for shows, and the PC's free memory can be told")
def _():
    was = M.process_gb(os.getpid())
    block = bytearray(os.urandom(1024)) * 200_000           # 0.2 GB, written to
    now = M.process_gb(os.getpid())
    assert 0.15 < now[0] - was[0] < 0.3 and now[1] >= was[1], (was, now, len(block))
    assert M.process_gb(None) is None and M.process_gb(2 ** 30) is None
    assert 0 < M.free_gb() < 10_000


@test("a figure: 5 GB until an hour was seen (more if it took more), then the highest peak and a tenth, and the growth the load never got to")
def _():
    assert M.need({}) == (5.0, False) and M.need({"loads": "x"}) == (5.0, False)
    assert M.need({"loads": [load(2.9, 0.5)]}) == (5.0, False), "half an hour proves no small figure"
    assert abs(M.need({"loads": [load(6.0, 0.5)]})[0] - 6.6) < 1e-6
    gb, sure = M.need({"loads": [load(2.9), load(3.1)]})
    assert sure and abs(gb - 3.41) < 1e-6, gb
    gb, _s = M.need({"loads": [load(4.0, 1.25, first=3.0, last=4.0)]})
    assert abs(gb - (4.0 + 1.75) * 1.1) < 1e-6, gb
    assert abs(M.need({"loads": [load(4.0, 3.5, first=3.0, last=4.0)]})[0] - 4.4) < 1e-6, "seen for the whole period: nothing to add"


@test("the looks put together: a new game a new load, a keeper started again goes on with the old one")
def _():
    x = M.note_load([], 7, 0.0, 2.0)
    x = M.note_load(x, 7, 0.3, 2.8)
    x = M.note_load(x, 7, 2.0, 3.5)
    x = M.note_load(x, 7, 0.1, 3.2)
    assert len(x) == 1 and (x[0]["first"], x[0]["last"], x[0]["peak"], x[0]["hours"]) == (2.8, 3.2, 3.5, 2.0), x
    for i in range(20):
        x = M.note_load(x, 100 + i, 0.0, 1.0)
    assert len(x) == M.LOADS_KEPT


@test("the start check: with 27 GB free six forts of 5 don't fit and the last of forts-on.txt stays out; measured at 3 all six do")
def _():
    d = docs({}, "A B C F D E")
    ok, said = M.fits(d, list("ABCDEF"), free=26.5, held=shut)
    assert ok == ["A", "B", "C", "F"] and [s[0] for s in said] == ["D", "E"] and "careful guess" in said[0], (ok, said)
    d = docs({x: [load(3.0)] for x in "ABCDEF"})
    ok, said = M.fits(d, list("ABCDEF"), free=26.5, held=shut)
    assert ok == list("ABCDEF") and said == []


@test("the forts that run keep room for what they have not taken yet; one started a moment ago for all of it; an open game counts what it holds")
def _():
    d = docs({x: [load(4.0)] for x in "ABCDEF"})
    (d / "DF-AI" / "logs" / "keeper-wanted.json").write_text(json.dumps({"pid": os.getpid(), "born": night_guard.born(os.getpid())}))
    held = {"DF-AI": 1.4, "DF-AI-C": 4.0}
    look = lambda f, run: held.get(f.name, 0.0)  # noqa: E731
    assert M.fits(d, ["B"], free=9.5, held=look)[0] == ["B"]                 # 9.5 - 2 - 3 (A's rest) = 4.5, B takes 4.4
    assert M.fits(d, ["B"], free=9.0, held=look)[0] == []
    assert M.fits(d, ["B"], ["D"], free=9.5, held=look)[0] == [], "D was started a moment ago"
    assert M.fits(d, ["C"], free=5.5, held=look)[0] == ["C"], "its game is open and holds its share: a keeper costs nothing"


@test("what can't be told, or the switch off, holds nobody back")
def _():
    d, real = docs({}), M.free_gb
    M.free_gb = lambda: None
    try:
        assert M.fits(d, ["A", "B"]) == (["A", "B"], [])
    finally:
        M.free_gb = real
    try:
        dfhack.CONFIG_PATH.write_text(json.dumps({"switches_off": ["memory_check_on"]}))
        assert M.fits(d, ["A", "B"], free=0.1, held=shut) == (["A", "B"], [])
    finally:
        dfhack.CONFIG_PATH.unlink()


@test("the night queue: a slot's own measured figure, 5 where none is, the plan's word before both")
def _():
    import night_queue as Q
    d = docs({"B": [load(3.0)]})
    plan = {"out": str(TMP), "slots": [{"slot_dir": str(d / x), "game_dir": str(d)} for x in ("DF-AI-B", "DF-AI-C")]}
    say = lambda gb, p=plan: [x for x in Q.in_the_way(p, [], gb) if "of memory" in x]  # noqa: E731
    assert say(10.4) == [] and "need 10.3" in say(10.2)[0], say(10.2)
    M._write(M._file(d / "DF-AI-E"), {"folder": str(d / "DF-AI-E"), "loads": [load(4.0)]})
    assert "need 11.4" in say(10.4)[0], "a slot plays copies of any fort: the largest measured counts"
    assert say(3.0, {**plan, "memory_gb_per_game": 0.1, "memory_reserve_gb": 0.1}) == []


@test("setup_check says it as a note: too little memory is no fault of the setup")
def _():
    import setup_check
    real = M.free_gb
    try:
        for free, level in ((3.0, setup_check.NOTE), (30.0, setup_check.OK)):
            M.free_gb = lambda free=free: free
            c = setup_check.Check(root=docs({}) / "DF-AI", roots=[])
            c.memory()
            assert c.rows[0][0] == level and "5.0 GB" in c.rows[0][1], c.rows
    finally:
        M.free_gb = real


@test("what grew with it: a line a load, an hour's growth beside units and Lua")
def _():
    rows = [{"time": "t", "load": 1, "hours": h, "game_gb": 2.5 + h / 10, "units": 500 + 40 * h, "lua_mb": 200} for h in (0.0, 0.5, 1.5, 2.5)]
    got = M.growth(rows + [{"time": "u", "load": 2, "hours": 0.1, "game_gb": 2.0}])
    assert len(got) == 2 and "2.55 -> 2.75 GB" in got[0] and "+0.10 an hour" in got[0] and "units 520 -> 600" in got[0] and "too short" in got[1], got


@test("keepers-common.ps1 asks it: who fits, why the other does not; no answer means everyone, as before")
def _():
    if not SHELL:
        skip("needs PowerShell")
    d = docs({"A": [load(1.0)], "B": [load(90_000.0)]})
    shutil.copy(ROOT / "tools" / "launch" / "keepers-common.ps1", d)
    ask = (f". '{d / 'keepers-common.ps1'}'; $r = @(Get-FortsThatFit @('A','B') @('C')); Write-Output \"R=$($r -join ' ')\"; "
           "Write-Output \"N=$($MemoryNotes -join '|')\"")
    env = {**os.environ, "LOCALAPPDATA": str(TMP / "local"), "HOME": str(TMP / "home")}

    def go():
        r = subprocess.run([SHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ask], capture_output=True, text=True, errors="replace", timeout=120, env=env)
        assert not r.stderr.strip(), r.stderr
        return r.stdout
    assert "R=A B" in go(), "no brain in that folder: an older version"
    (d / "DF-AI" / "brain").mkdir()
    at = "fort_memory.free_gb = lambda: 50.0; fresh_start.PC_DIR = r'%s'" % fresh_start.PC_DIR
    (d / "DF-AI" / "brain" / "fort_memory.py").write_text(
        f"import sys; sys.path.insert(0, r'{ROOT / 'brain'}')\nimport fort_memory, fresh_start\n{at}\nsys.exit(fort_memory.main())\n")
    got = go()
    assert "R=A\n" in got.replace("\r", "") and "N=B: not started, too little memory: it takes 99000.0 GB (measured)" in got, got
    (d / "DF-AI" / "brain" / "fort_memory.py").write_text("raise SystemExit(1)")
    assert "R=A B" in go()


if __name__ == "__main__":
    finish()
