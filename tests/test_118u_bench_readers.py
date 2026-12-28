"""(0.118u, the evening's joined lanes read by Codex and Gemini) One test for each finding mended.

    python tests/test_118u_bench_readers.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

from harness import ROOT, finish, test  # noqa: E402

sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
import test_118t_squads_peace as SP  # noqa: E402
harness.test = _test
import night_guard as NG  # noqa: E402
import pin  # noqa: E402
import revive  # noqa: E402
import ruler_levers  # noqa: E402

TMP = Path(tempfile.mkdtemp())
LOGS = Path(os.environ["DFAI_LOG_DIR"])
LOGS.mkdir(parents=True, exist_ok=True)
pin.PIN_FILE, pin.LAST_FORT, revive.LAST_FORT = LOGS / "keeper-pin.json", LOGS / "last-fort.json", LOGS / "last-fort.json"


def on_training():
    s, m = SP.monastery()
    assert SP.drills(s, m) == ["Constant training"]
    m.squads_trained = [SP.SID]
    on = SP.later(s, m, 1, "Constant training")
    assert SP.drills(on, m) == []
    return s, m


@test("a peaceful fort's month of training ends early when too few are left at work, and not begun again for its whole rest")
def _():
    s, m = on_training()
    few = SP.later(s, m, 5, "Constant training")
    few["dwarves"].update(total=16, adults=7)
    unread = SP.later(few, m, 0, "Constant training")
    unread["_errors"] = {"dwarves": "x"}
    assert SP.drills(unread, m) == [], "unread is no loss"
    assert SP.drills(few, m) == ["Ready"]
    assert SP.drills(SP.later(s, m, 6, "Ready"), m) == [] and SP.drills(SP.later(s, m, 50, "Ready"), m) == []
    assert SP.drills(SP.later(s, m, 65, "Ready"), m) == ["Constant training"]


@test("... and in a crisis; not in an alarm: it is armed and together")
def _():
    s, m = on_training()
    alarm = SP.later(s, m, 5, "Constant training")
    alarm["civ_alert"] = True
    assert SP.drills(alarm, m) == []
    ill = SP.later(s, m, 6, "Constant training")
    m.crisis = {"since": SP.abs_tick(ill), "why": ["9 ghosts"]}
    assert SP.drills(ill, m) == ["Ready"], m.crisis


@test("a file gone, or unreadable, while the save's folder is looked through hides no save under way")
def _():
    d = TMP / "df" / "save" / "region4"
    d.mkdir(parents=True)
    for name in ("a.dat", "world.sav"):
        (d / name).write_text("x")
    pin.PIN_FILE.write_text(json.dumps({"world": "W", "site": "1430", "save_dir": "region4", "df_path": str(TMP / "df"), "started": 1.0}))

    def aged(age):
        for p in (d / "a.dat", d / "world.sav", d):
            os.utime(p, (time.time() - (age if p.name == "world.sav" else 600),) * 2)
    real = Path.stat, Path.iterdir
    try:
        Path.iterdir = lambda self: iter(sorted(real[1](self)))
        for error, age, want in ((PermissionError, 5, True), (PermissionError, 600, False), (FileNotFoundError, 600, True)):
            aged(age)

            def stat(self, error=error, **k):
                if self.name == "a.dat":
                    raise error(str(self))
                return real[0](self, **k)
            Path.stat = stat
            assert revive.save_written_within(180) is want, (error, age)
    finally:
        Path.stat, Path.iterdir = real


@test("a keeper whose beginning failed half way writes its own marker at the next beat, and keeps no older one young")
def _():
    f = LOGS / "keeper-wanted.json"
    f.write_text(json.dumps({"pid": 1, "born": 1}))
    real = NG.on, NG.end_orphan
    try:
        NG.on = lambda name: True
        NG.end_orphan = lambda log: (_ for _ in ()).throw(OSError("busy"))
        NG._WANTED.clear()
        NG.begin(["--revive"], lambda line: None)
        NG._BEAT["at"] = 0
        NG.beat()
        assert json.loads(f.read_text())["pid"] == os.getpid(), f.read_text()
    finally:
        NG.on, NG.end_orphan = real
        NG.end()


@test("a saved report's fort is the folder nearest to it, though the code itself lies in a DF-AI folder")
def _():
    assert ruler_levers.fort_of(Path("/home/x/DF-AI/dfai-t/tmp1/reports/DF-AI-C/states/250-winter.json")) == "DF-AI-C"
    assert ruler_levers.fort_of(Path("/x/DF-AI-B/logs/forts/f/states/250-winter.json")) == "DF-AI-B" and ruler_levers.fort_of("/x/y.json") == "?"


if __name__ == "__main__":
    raise SystemExit(finish())
