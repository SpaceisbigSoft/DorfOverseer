"""(0.118y keeper) A hung load that comes up late as no fort or as another one, a limit of the speed that never went up again, a
popup's minutes counted as play, a game closed that nobody can open.

    python tests/test_118y_keeper_ways.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

from harness import ROOT, finish, test  # noqa: E402

sys.path[:0] = [str(ROOT / "brain")]
TMP = Path(tempfile.mkdtemp())
LOGS = Path(os.environ["DFAI_LOG_DIR"])
LOGS.mkdir(parents=True, exist_ok=True)

import bridge  # noqa: E402
import dfhack  # noqa: E402
import game_speed as gs  # noqa: E402
import keeper  # noqa: E402
import long_run  # noqa: E402
import pin  # noqa: E402
import revive  # noqa: E402
import util  # noqa: E402
from dfhack import NoAnswer  # noqa: E402

pin.PIN_FILE, pin.LAST_FORT = LOGS / "keeper-pin.json", LOGS / "last-fort.json"
revive.LAST_FORT = LOGS / "last-fort.json"
keeper.LOG_DIR, keeper.LOG, keeper.STATUS = LOGS, LOGS / "unattended.log", LOGS / "unattended-status.txt"


class DF:
    def __init__(self):
        self.state = "title"

    def run(self, *a):
        if self.state == "hung":
            raise NoAnswer("no")
        if a[0] == "lua":
            return {"title": "NO-WORLD SITE= DFPATH=", "half": "WORLD-LOADED SITE= DFPATH=", "own": "WORLD-LOADED SITE=1430 DFPATH=",
                    "other": "WORLD-LOADED SITE=77 DFPATH=", "early": "WORLD-LOADED SITE=-1 DFPATH="}[self.state]
        return "{}" if a[1] == "status" else '{"ok": true, "folder": "region4"}'


def hung_load():
    (TMP / "df" / "save" / "region4").mkdir(parents=True, exist_ok=True)
    pin.PIN_FILE.write_text(json.dumps({"world": "W", "site": "1430", "save_dir": "region4", "df_path": str(TMP / "df"), "started": 1.0}))
    t, logs, closed = [1e6], [], []
    rv = revive.Reviver(logs.append, dfhack=DF(), launcher=lambda c: None, clock=lambda: t[0])
    rv.own_folder, rv.df_running, rv.any_df, rv.session_ending = lambda: None, lambda: False, lambda: True, lambda: None
    rv.candidates, rv.damaged, rv.save_stamp, rv.restore = lambda: (["region4"], "W"), lambda f: None, lambda f: 1.0, None
    rv.close_game = lambda now, why, **k: closed.append(why) or True

    def go(minutes):
        for _ in range(int(minutes * 4)):
            rv.tick()
            t[0] += 15
    go(4)
    assert rv.loading, logs
    rv.df.state = "hung"
    go(20)
    assert rv.loading is None and rv.load_fails and not closed, logs
    return rv, logs, closed, go


@test("a load that hung past its time and then brings up a world and no fort: closed after half an hour, as one that never hung")
def _():
    rv, logs, closed, go = hung_load()
    rv.df.state = "half"
    go(20)
    assert not closed
    go(15)
    assert closed and "no fort" in closed[0], logs


@test("... and one that brings up another fort is closed, its save not tried again; the own fort late: forgiven, as before")
def _():
    rv, logs, closed, go = hung_load()
    rv.df.state = "other"
    go(2)
    assert closed and "another fort" in closed[0] and rv.load_fails["region4"] >= revive.LOAD_FAILS_MAX, logs
    rv, logs, closed, go = hung_load()
    rv.df.state = "own"
    go(60)
    assert not closed and not rv.load_fails, logs


@test("back at the title after the hung load, what comes up then is the player's: left alone")
def _():
    for what in ("half", "other"):
        rv, logs, closed, go = hung_load()
        rv.df.state = "title"
        rv.tries.held = lambda launch=False: True             # (no load of the keeper's own meanwhile)
        go(2)
        rv.df.state = what
        go(60)
        assert not closed, (what, closed)


@test("a load looked at while the map is there and its site is not (-1): no other fort, waited for")
def _():
    rv, logs, closed, go = hung_load()
    rv.late_load, rv.late_hung, rv.loading, rv.load_fails = None, False, ("region4", rv.clock()), {}
    rv.df.state = "early"
    go(3)
    assert rv.loading and not rv.wrong_load and not closed and not rv.load_fails, logs
    rv.df.state = "own"
    go(3)
    assert rv.loading is None and rv.world_since and not rv.load_fails, logs


@test("the speed's own limit at 100 goes up again once the AI follows; while it does not, and for DF's own 100, nothing")
def _():
    def think(cap, days, n, t, ours=True):
        for _ in range(n):
            t += int(days * util.DAY_TICKS)
            gs.keep_pace(t, float(cap), ours)
            gs.LAST.update(cap=float(cap), tick=t)
        return t
    gs.reset()
    t = think(300, 9.0, 7, 1)
    assert gs.LAST["pace_cap"] == gs.DANGER_CAP
    t = think(100, 3.0, 8, t)
    assert gs.LAST["pace_cap"] == gs.DANGER_CAP
    t = think(100, 1.1, 12, t)
    assert gs.LAST["pace_cap"] > gs.DANGER_CAP, gs.LAST["pace_cap"]
    for known in (None, 200):                                 # no limit, or one above: 100 is a danger's, and says nothing of the pace
        gs.reset()
        gs.LAST["pace_cap"] = known
        think(100, 1.1, 12, 1)
        assert gs.LAST["pace_cap"] == known
    gs.reset()


@test("a timed run goes on after a popup of nearly five minutes; one the game really crawls through still breaks off")
def _():
    t = [0.0]
    b = bridge.Bridge.__new__(bridge.Bridge)
    b.log, b.pause = bridge._setup_logger(), lambda: None
    real = bridge.time
    bridge.time = type("T", (), {"monotonic": staticmethod(lambda: t[0]), "sleep": staticmethod(lambda s: t.__setitem__(0, t[0] + s))})

    def played(tick_at, end):
        def status(*a):
            n = tick_at(t[0])
            return {"in_fort": True, "paused": n >= end, "date": {"year": 1, "tick": n}}
        t[0] = 0.0
        b.status = status
        return b.wait_for_run(1200)
    try:
        assert played(lambda s: int(s * 100) if s < 3 else 300 if s < 295 else int((s - 292) * 100), 1200)["paused"]
        try:
            played(lambda s: int(s / 4), 1200)
            raise AssertionError("a crawl never broken off")
        except bridge.BridgeError as e:
            assert "in time" in str(e)
    finally:
        bridge.time = real


@test("no df_launch: no planned restart is begun (it closed a game nobody could open again); with one: as before")
def _():
    import fresh_start
    saved = dfhack.CONFIG_PATH, long_run.game_lock
    dfhack.CONFIG_PATH = TMP / "config.json"
    long_run.game_lock = lambda *a, **k: (True, None)

    class Done:
        stdout, pid = iter(()), None

        def poll(self):
            return 1

        def kill(self):
            pass
    try:
        for launch, has in ((None, False), ("Z:/none/Dwarf Fortress.exe", True)):
            dfhack.CONFIG_PATH.write_text(json.dumps({"df_launch": launch} if launch else {}), encoding="utf-8")
            keeper.EXTRAS.pop("fresh", None)
            keeper.main(["--revive"], popen=lambda *a, **k: Done(), sleep=lambda s: None, max_runs=1)
            fs = keeper.EXTRAS["fresh"]
            fs.rv.world_since, fs.offset, fs.me = time.time() - 4 * 3600, 0, "y"
            fresh_start.PC_DIR = TMP / "pc"
            fs.pace.slow, fresh_start.read_calm = lambda now: None, lambda now=None: (True, [], False)
            assert (fs.check() is not None) is has, launch
    finally:
        dfhack.CONFIG_PATH, long_run.game_lock = saved


finish()
