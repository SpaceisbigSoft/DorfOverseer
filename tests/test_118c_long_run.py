"""(0.118, 10.1 and the 72 hours) What only a run of days meets: a date that stands, a PC that would sleep, two folders on
one game, logs that must still hold the first hour on the third day.

    python tests/test_118c_long_run.py
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, make_test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import dfhack  # noqa: E402
import fresh_start as fs  # noqa: E402
import keeper  # noqa: E402
import memstore  # noqa: E402
import morning_read  # noqa: E402
import night_guard  # noqa: E402
import overseer  # noqa: E402
import soak_report  # noqa: E402

LOGS = Path(os.environ["DFAI_LOG_DIR"])
SAID: list = []
dfhack.CONFIG_PATH = LOGS / "config.json"
fs.PC_DIR = LOGS / "pc" / "fresh-starts"
HERE = LOGS / "DF-B"


def reset():
    SAID.clear()
    LOGS.mkdir(parents=True, exist_ok=True)
    for p in LOGS.glob("*"):
        if p.is_file():
            p.unlink()
    HERE.mkdir(exist_ok=True)
    fs._LIVE.clear()
    dfhack.CONFIG_PATH.write_text(json.dumps({"df_launch": str(HERE / "Dwarf Fortress.exe").replace("/", os.sep)}), encoding="utf-8")


test = make_test(before=reset)


class RV:
    def __init__(self):
        self.world_since, self.loading, self.wrong_load, self.own = 1.0, None, None, True
        self.calls, self.closed, self.may = [], [], True

    def _own_fort(self):
        return self.own

    def _dfhack(self):
        return self

    def run(self, *a):
        self.calls.append(a)
        return ""

    def close_game(self, now, why):
        self.closed.append(why)
        return self.may


class Game:
    """`minutes` of the overseer's polls and the keeper's looks; the date moves only when told."""

    def __init__(self):
        import long_run
        self.rv, self.t, self.tick = RV(), 0.0, 100
        self.wall0 = time.time()
        self.still = long_run.Still(SAID.append, self.rv, clock=lambda: self.t, wall=lambda: self.wall0 + self.t)

    def go(self, minutes, moves=False, **st):
        for _ in range(int(minutes)):
            self.t += 60
            self.tick += 1200 if moves else 0
            now = self.wall0 + self.t
            fs.note_status({"in_fort": True, "paused": False, "saving": False, "date": {"year": 251, "tick": self.tick}, **st},
                           halted=bool(st.get("halted")), now=now)
            fs._write(now, force=True)
            self.still.look()


@test("a date that stands for an hour: asked to save, ten minutes later closed by the reviver; one that moves never")
def _():
    g = Game()
    g.go(200, moves=True)
    g.go(58)
    assert not g.rv.calls and not g.rv.closed
    g.go(4)
    assert g.rv.calls == [("quicksave",)] and not g.rv.closed, (g.rv.calls, g.rv.closed)
    g.go(11)
    assert len(g.rv.closed) == 1 and "has not moved for" in g.rv.closed[0], g.rv.closed
    assert sum("ALERT" in x for x in SAID) == 1 and "date has not moved" in (LOGS / "alerts.txt").read_text(encoding="utf-8")
    g.go(30)
    assert len(g.rv.closed) == 1, "counted anew from the close"


@test("the save it asked for helped, or somebody came: nothing is closed")
def _():
    g = Game()
    g.go(63)
    assert g.rv.calls
    g.go(1, moves=True)
    g.go(50)
    assert not g.rv.closed


@test("paused counts too (the overseer could not unpause it); halted, saving, no fort, another's fort, a load under way, STOP: never")
def _():
    g = Game()
    g.go(80, paused=True)
    assert len(g.rv.closed) == 1
    for st in ({"halted": True}, {"saving": True}, {"in_fort": False}):
        g = Game()
        g.go(200, **st)
        assert not g.rv.calls and not g.rv.closed, st
    for name, v in (("own", False), ("world_since", None), ("loading", ("autosave 1", 0.0))):
        g = Game()
        setattr(g.rv, name, v)
        g.go(200)
        assert not g.rv.calls and not g.rv.closed, name


@test("a PC that slept for a night, an overseer that says nothing: no date that stands; switched off: nothing")
def _():
    g = Game()
    g.go(5)
    g.t += 12 * 3600
    g.go(5)
    assert not g.rv.calls
    for _i in range(200):                      # the overseer's word grows old
        g.t += 60
        g.still.look()
    assert not g.rv.calls and not g.rv.closed
    cfg = json.loads(dfhack.CONFIG_PATH.read_text(encoding="utf-8"))
    dfhack.CONFIG_PATH.write_text(json.dumps({**cfg, "long_still_on": False}), encoding="utf-8")
    g.go(200)
    assert not g.rv.calls and not g.rv.closed


@test("the planned restart alone never came to a game that stands: the overseer's word of the fort is old by then")
def _():
    g = Game()
    fs._LIVE.update(cycle_at=g.wall0, why=[], threat=False)
    g.go(60)
    assert fs.read_calm(g.wall0 + g.t)[0] is None


@test("awake: Windows is told once a minute, by the keeper's own chores; switched off, the word is taken back")
def _():
    import long_run
    told = []
    long_run._AWAKE["at"] = float("-inf")
    assert long_run.keep_awake(lambda: 0.0, told.append) and told == [0x80000001]
    assert not long_run.keep_awake(lambda: 30.0, told.append) and long_run.keep_awake(lambda: 61.0, told.append) and len(told) == 2
    dfhack.CONFIG_PATH.write_text(json.dumps({"long_awake_on": False}), encoding="utf-8")
    assert long_run.keep_awake(lambda: 200.0, told.append) and told[-1] == 0x80000000
    real, seen = long_run.keep_awake, []
    long_run.keep_awake = lambda: seen.append(1)
    keeper.EXTRAS.update(reviver=None, fresh=None, memory=None, run_start=None, still=None)
    try:
        keeper.chores()
    finally:
        long_run.keep_awake = real
    assert seen


@test("two folders with one game: the second keeper refuses and says whose it is; it runs once the first is gone; no game known, none refused")
def _():
    import long_run

    class Proc:
        def __init__(self):
            self.stdout, self.returncode, self.pid = iter(()), 0, None

        def poll(self):
            return 0

        def kill(self):
            pass

    may, held = long_run.game_lock(SAID.append)
    assert may and held is not None
    started = []

    def go():
        return keeper.main([], popen=lambda *a, **k: started.append(a) or Proc(), sleep=lambda s: None, max_runs=1)
    try:
        assert go() == 1 and not started
        text = keeper.LOG.read_text(encoding="utf-8")
        assert "already plays this folder's game" in text and "Needs you" in text, text
        assert not (LOGS / "keeper-wanted.json").exists(), "the watchdog has nothing to start"
        assert keeper.single_instance() is not None, "the folder's own lock is let go"
    finally:
        held.close()
    assert go() == 0 and len(started) == 1
    may, again = long_run.game_lock(SAID.append, tries=1)
    assert may and again is not None, "let go at the keeper's end"
    again.close()
    dfhack.CONFIG_PATH.write_text("{}", encoding="utf-8")
    assert long_run.game_lock(SAID.append) == (True, None)


@test("three days are kept whole: the keeper's log, the journal and the season reports, at the rates measured on 24 Dec")
def _():
    assert keeper.LOG_OLD_KEPT == soak_report.LOG_OLD_KEPT
    assert keeper.LOG_OLD_KEPT * keeper.LOG_MAX >= 72 * 0.95e6                       # fort B: 0.95 MB an hour at most
    assert memstore.JOURNAL_KEEP * memstore.JOURNAL_MAX_BYTES >= 72 * 1.1e6          # fort A: 1.1 MB an hour
    assert overseer.STATES_KEPT >= 4 * 72 / 1.25                                     # a year in an hour and a quarter


@test("the run's report reads every turned-over log, from the first hour on, and says so when it can't reach back that far")
def _():
    now = datetime(2026, 12, 29, 12, 0, 0)
    log = LOGS / "unattended.log"
    names = [log] + [log.with_suffix(".old.log")] + [log.with_suffix(f".old{i}.log") for i in range(2, 13)]
    for i, p in enumerate(names):
        t = now - timedelta(hours=6 * i + 1)
        p.write_text(f"[{t:%Y-%m-%d %H:%M:%S}] Restarting the overseer in 2 s (restart {i}).\nno stamp\n", encoding="utf-8")
        os.utime(p, (t.timestamp(),) * 2)
    got = soak_report.log_lines(now - timedelta(hours=72), log)
    assert len(got) == 12 and "(restart 11)" in got[0] and "(restart 0)" in got[-1], got
    assert len(soak_report.log_lines(now - timedelta(hours=7, microseconds=-1), log)) == 1
    assert [p.name for p in morning_read._logs(LOGS)][0] == "unattended.old12.log" and len(morning_read._logs(LOGS)) == 13
    old, soak_report.LOGS = soak_report.LOGS, LOGS
    try:
        assert not any("it begins only at" in x for x in soak_report.report(73.25, now))
        for p in names[3:]:
            p.unlink()
        assert any("it begins only at 28 Dec 23:00" in x for x in soak_report.report(72, now)), soak_report.report(72, now)
    finally:
        soak_report.LOGS = old


finish()
