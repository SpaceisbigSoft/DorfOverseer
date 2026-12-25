"""(0.110, 1.5) The watchdog itself, tools/launch/keeper-watchdog.ps1 -DryRun, in a made-up Documents folder with
no fort of this PC in it: what it would start, and what it leaves. Windows only (needs its PowerShell); it starts,
ends and registers nothing.

    python tests/test_110_night_watchdog.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, skip, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from util import folder_lock  # noqa: E402

SHELL = shutil.which("powershell")


def docs():
    """A temporary Documents: the scripts, six fort folders with nothing running."""
    if os.name != "nt" or not SHELL:
        skip("needs PowerShell on Windows")
    t = tempfile.TemporaryDirectory()
    d = Path(t.name)
    for n in ("keeper-watchdog.ps1", "keepers-common.ps1"):
        shutil.copy(ROOT / "tools" / "launch" / n, d)
    for x in ("", "-B", "-C", "-D", "-E", "-F"):
        (d / f"DF-AI{x}" / "logs").mkdir(parents=True)
    return t, d


def look(d: Path) -> str:
    log = d / "DF-AI" / "logs" / "watchdog.log"
    log.unlink(missing_ok=True)
    for _ in range(5):                                   # (the PC's own watchdog may hold the one-at-a-time lock for a moment)
        r = subprocess.run([SHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(d / "keeper-watchdog.ps1"), "-DryRun"],
                           capture_output=True, text=True, errors="replace", timeout=120)
        if log.exists() or r.stderr.strip():
            break
        time.sleep(1)
    text = log.read_text(encoding="utf-8-sig") if log.exists() else ""
    assert "error" not in text and not r.stderr.strip(), (text, r.stderr)
    return text


def wanted(d: Path, fort: str, minutes: float) -> None:
    f = d / fort / "logs" / "keeper-wanted.json"
    f.write_text("{}")
    os.utime(f, (time.time() - 60 * minutes,) * 2)


@test("only a fort whose keeper died is started: not one stopped in order, long gone, held by the owner or resting; three times an hour at most")
def _():
    t, d = docs()
    with t:
        assert "start it" not in look(d), "nothing died: no game opens by itself"
        wanted(d, "DF-AI-B", 3)
        wanted(d, "DF-AI-C", 300)
        wanted(d, "DF-AI-D", 3)
        (d / "DF-AI-D" / "logs" / "keeper-owner-stop.json").write_text('{"by": "S", "why": "bed"}')
        wanted(d, "DF-AI-E", 3)
        (d / "DF-AI" / "logs" / "forts-on.txt").write_text("A B C D F")
        text = look(d)
        assert text.count("its keeper died: would start it") == 1 and " B War-hold: its keeper died" in text, text
        assert "D War-hold: not running, left stopped (owner stop: by S, why: bed)" in text, text
        now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
        (d / "DF-AI" / "logs" / "watchdog-starts.txt").write_text(f"{now} fort B\n" * 3)
        text = look(d)
        assert "would start it" not in text and "started 3 times within an hour" in text, text
        lock = folder_lock(d / "DF-AI-B" / "logs")
        try:
            wanted(d, "DF-AI-B", 60)
            assert "looked at again next run" in look(d)
        finally:
            lock.close()


@test("a night at work: no keeper is started; one that broke off is taken up again first; one that ended: the forts are looked after again")
def _():
    t, d = docs()
    with t:
        wanted(d, "DF-AI-B", 3)
        night = d / "DF-AI" / "logs" / "night"
        night.mkdir()
        state = {"phase": "running", "tool": str(ROOT / "tools" / "night_queue.py"), "python": sys.executable, "until_text": "x"}
        (night / "night.json").write_text(json.dumps(state))
        text = look(d)
        assert "the night broke off: would take it up again" in text and "would start it" not in text, text
        lock = folder_lock(night)
        try:
            text = look(d)
            assert "broke off" not in text and "would start it" not in text, text
        finally:
            lock.close()
        (night / "night.json").write_text(json.dumps({**state, "phase": "done"}))
        text = look(d)
        assert "broke off" not in text and "would start it" in text, text


if __name__ == "__main__":
    finish()
