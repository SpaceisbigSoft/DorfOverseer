"""(0.118f long) The bench over hours and years: what let a run go on that nobody played, or judged it by the wrong days.

    python tests/test_118f_long_bench.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from harness import ROOT, finish, need_win32_process, test  # noqa: E402

sys.path[:0] = [str(ROOT / "brain")]
import night_guard as NG  # noqa: E402
import scenario_bench as B  # noqa: E402
import scenario_fake as F  # noqa: E402
import scenario_found as FO  # noqa: E402

DAY, ZERO = 1200, 250 * 403200 + 15000
TMP = Path(tempfile.mkdtemp())


def slot(name):
    s = B.Slot(TMP / name, TMP / name, "region1", "found")
    s.rundir.mkdir(parents=True)
    return s


@test("cycles and errors stay counted when their logs are renamed (4 MB, 2 MB): the count never falls")
def _():
    import memstore
    s = slot("tail")
    d = s.rundir / "forts" / "x"
    d.mkdir(parents=True)
    p, e = d / "perf.jsonl", s.rundir / "overseer-errors.log"
    assert s.cycles() == 0 and s.errors() == 0
    seen = []
    for i in range(60):
        memstore.cap_file(p, 900)                       # (renamed each 30 rows or so, many of them between two looks)
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"tick": i, "pad": "x" * 10}) + "\n")
        if i % 7 == 0:
            seen.append((i + 1, s.cycles()))
    assert all(a == b for a, b in seen) and s.cycles() == 60, seen
    e.write_text("--- one\nTraceback (most recent call last):\nValueError\n--- two\nTraceback (most\n", encoding="utf-8")
    assert s.errors() == 2
    e.replace(e.with_name("overseer-errors.old.log"))
    e.write_text("--- three\nTraceback (most recent\n", encoding="utf-8")
    assert s.errors() == 3 and s.errors() == 3


@test("a keeper that lives beside an overseer that never plans again: void after 20 days and a quarter of an hour, told")
def _():
    s = F.FakeSlot("found", "pass", {"cycles": False})
    p = B.Play(s, "found", clock=s.clock, sleep=s.sleep, log=lambda *_: None)
    r = p.run()
    assert r["outcome"] == "void" and "made no cycle for" in r["reasons"][0], r["reasons"]
    assert 20 < r["game_days"] < 120, r["game_days"]
    ok = F.play("found", log=lambda *_: None)
    assert ok["outcome"] == "pass", ok["reasons"]


@test("--days 1348 is judged by 1,348 days and sixteen dead; one that stopped being read after a year is no pass")
def _():
    s = F.FakeSlot("found")
    p = B.Play(s, "found", 1348)
    assert p.sc["days"] == 1348 and p.sc["rule"]["deaths_max"] == 16 and FO.SCENARIOS["found"]["days"] == 340
    assert B.Play(s, "found").sc["rule"]["deaths_max"] == 1 and B.Play(s, "found", 200).sc["rule"]["deaths_max"] == 1
    good = FO.fake_rows(True, False, ZERO, ZERO + 340 * DAY)
    assert FO.verdict(good, True)[0] == "pass" and FO.verdict(good, True, 1348)[0] == "void"


def report(**over):
    return {"dwarves": {"total": 7}, "buildings": {"workshops": {}, "other": {}}, "founding": {"stairs": True}, "trade": {"goods": 3},
            "missions": {"controllers": []}, "stocks": dict.fromkeys(("drink", *FO.EATEN), 20), **over}


@test("a section that failed is unread, not 'none': no goal missed by it, no messenger hidden or sent twice")
def _():
    f = FO.read(report(_errors={"trade": "x", "founding": "x", "missions": "x"}))
    assert f["goods"] is None and f["stairs"] is None and f["unread"] == ["founding", "missions", "trade"], f
    assert FO.read(report())["goods"] is True and "unread" not in FO.read(report())
    rows = FO.fake_rows(True, False, ZERO, ZERO + 340 * DAY)
    for r in rows:
        r["f"]["goods"] = None
    out, words = FO.verdict(rows, True)
    assert out == "void" and any("goods" in w for w in words), words
    rows = FO.fake_rows(True, False, ZERO, ZERO + 340 * DAY)
    for r in rows[5:20]:
        r["f"]["unread"] = ["missions"]
    out, words = FO.verdict(rows, True)
    assert out == "void" and any("sent away" in w for w in words), words
    rows = FO.fake_rows(True, False, ZERO, ZERO + 340 * DAY)
    for i, r in enumerate(rows[10:14]):                 # sent by a fort of twelve; two died; one row unread between
        r["f"].update(away=[] if i == 2 else [5], **({"unread": ["missions"]} if i == 2 else {}))
        r["pop"] = 12 if i < 2 else 7
    assert FO.verdict(rows, True)[0] == "pass", FO.verdict(rows, True)


@test("a meeting's ten minutes are waited out; no facts: longer while the game's own process lives")
def _():
    import overseer_loop
    assert B.STAND_S > overseer_loop.MEETING_CLOSE_S + 60

    class P:
        code = None

        def poll(self):
            return self.code
    s = F.FakeSlot("found")
    s.ask = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("busy"))
    s.proc = P()
    p = B.Play(s, "found", clock=s.clock, sleep=s.sleep)
    p.facts()
    s.t = 600
    assert p.facts() is None
    s.proc.code = 1
    try:
        p.facts()
        raise AssertionError("not void")
    except B.Void as e:
        assert "240 s" in str(e)


@test("a keeper that died leaves no overseer: the one it wrote down is ended, another program is not")
def _():
    need_win32_process()
    s = slot("orphan")
    os.environ["DFAI_LOG_DIR"] = str(s.rundir)
    here = TMP / "scenario_bench.py"
    here.write_text("import time; time.sleep(60)\n", encoding="utf-8")
    old = subprocess.Popen([sys.executable, str(here), "_overseer", "--autopilot", "--unattended"])
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        for proc, left in ((other, True), (old, False)):
            s.keeper = subprocess.Popen([sys.executable, "-c", ""])
            s.keeper.wait()
            s.console = (s.rundir / "c.txt").open("a")
            for _i in range(50):                       # (its command line is there a moment after its start)
                if str(NG.command_line(proc.pid) or "").count("python"):
                    break
            NG.note_child(proc.pid)
            s.stop_ai()
            assert (proc.poll() is None and NG.pid_alive(proc.pid)) is left, (proc.args, left)
        assert s.info["overseer_left"] == old.pid
    finally:
        for proc in (old, other):
            proc.kill()
            proc.wait()


@test("a stop file that can't be written: the keeper is ended all the same")
def _():
    s = slot("full")
    os.environ["DFAI_LOG_DIR"] = str(s.rundir)
    (s.rundir / "keeper-stop").mkdir()                 # (writing it raises OSError)
    keeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], start_new_session=os.name != "nt")
    s.keeper = keeper
    s.console = (s.rundir / "c.txt").open("a")

    def stop_owned_child(args, **kwargs):
        assert args == ["taskkill", "/F", "/T", "/PID", str(keeper.pid)]
        keeper.kill()

    try:
        if os.name == "nt":
            with patch.object(B.subprocess, "run", stop_owned_child):
                s.stop_ai()
        else:
            s.stop_ai()
        assert keeper.poll() is not None and s.info["keeper_killed"] is True
    finally:
        keeper.kill()
        keeper.wait()
        s.console.close()


finish()
