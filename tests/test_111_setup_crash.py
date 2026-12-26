"""(0.111 setup) Crash drills and a long run, by the keeper's own code: the overseer killed is back at once, a full
disk ends nobody and tears nothing, the clock turned stops nothing, and 72 hours of the keeper's chores leave
no file open and nothing that grows. Own processes and made-up answers only: no game.

    python tests/test_111_setup_crash.py
"""

from __future__ import annotations

import errno
import gc
import os
import subprocess
import sys
import tempfile
import time
import tracemalloc
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, make_test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import backup  # noqa: E402
import keeper  # noqa: E402
import night_guard as G  # noqa: E402
import revive  # noqa: E402
import switches_off  # noqa: E402

LOGS = Path(os.environ["DFAI_LOG_DIR"])


def reset():
    for p in LOGS.glob("*"):
        if p.is_file():
            p.unlink()
    keeper.EXTRAS.update({"reviver": None, "fresh": None, "run_start": None, "last_summary": None, "check_copy": None,
                          "last_check": None, "check_thread": None, "copy_seen_at": 0.0, "pinned": None, "start_ts": None})
    switches_off._ASKED = None


test = make_test(before=reset)


def swap(*what):
    old = [(o, n, getattr(o, n)) for o, n, _ in what]
    for o, n, v in what:
        setattr(o, n, v)
    return lambda: [setattr(*x) for x in old]


@test("the first restart after an overseer that had worked waits 2 s; one that dies as it starts, or the next in a row, the old back-off")
def _():
    assert keeper.restart_wait(0, 435) == 2                      # 25 Dec: it had run 7 minutes, then waited 30 s
    assert keeper.restart_wait(0, 5) == 30 and keeper.restart_wait(1, 435) == 60 and keeper.restart_wait(9, 435) == 600
    switches_off._ASKED = ["keeper_quick_on"]
    assert keeper.restart_wait(0, 435) == 30
    assert switches_off.ELSEWHERE["keeper_quick_on"] == "keeper"


@test("an overseer killed is noticed at once, not at the next look 5 s later; off: as before")
def _():
    back = swap((keeper, "chores", lambda: None), (keeper, "fresh_due", lambda: None))
    try:
        took = []
        for off in (False, True):
            switches_off._ASKED = ["keeper_quick_on"] if off else []
            p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], stdout=subprocess.PIPE, text=True)
            import threading
            t = threading.Thread(target=keeper.pump, args=(p,), daemon=True)
            t.start()
            at = []
            threading.Timer(0.5, lambda p=p: (at.append(time.monotonic()), p.kill())).start()
            code, why = keeper._watch(p, t)
            took.append(time.monotonic() - at[0])
            assert code is not None and "stopped (exit code" in why, why
        assert took[0] < 2 < 4 < took[1], took
    finally:
        back()


@test("a closed game: looked at every 15 s once it is seen down; its minute of grace stays; the save is loaded sooner too")
def _():
    t, said, state = [0.0], [], ["world"]
    rv = revive.Reviver(said.append, launcher=lambda c: said.append(f"LAUNCH {t[0]:.0f}"), clock=lambda: t[0])
    rv.probe, rv.site = lambda: (looks.append(t[0]), state[0])[1], "7"
    rv.df_running = lambda: False
    rv.session_ending, rv.any_df, rv.can_ask = lambda: None, lambda: True, lambda: True
    looks: list = []
    back = swap((revive, "launch_command", lambda: "game.exe"), (rv.tries, "held", lambda launch=False: False))
    try:
        rv.tick()                                             # t = 0: up
        state[0] = "down"
        while t[0] < 400 and not any("LAUNCH" in x for x in said):
            t[0] += 5
            rv.tick()
        assert "LAUNCH 120" in said, said                     # seen down at 60, a minute's grace
        n = len(looks)
        t[0] += 15
        rv.tick()
        assert len(looks) == n + 1                            # its title is looked for every 15 s, not once a minute
        t[0] += 3600
        rv.tick()
        n = len(looks)
        t[0] += 15
        rv.tick()
        assert len(looks) == n, "down for an hour: once a minute again"
    finally:
        back()


@test("a nearly full disk: no planned restart (its save would be torn and the game closed on it); put off, the game runs on")
def _():
    said, free = [], [2.0]

    class FS:
        def put_off(self, now, why):
            said.append(why)

    class RV:
        def _dfhack(self):
            raise AssertionError("the game was asked to save")
    keeper.EXTRAS["fresh"], keeper.EXTRAS["reviver"] = FS(), RV()
    back = swap((G, "free_gb", lambda p: free[0]))
    try:
        assert keeper.do_fresh_start({"hours": 3.0, "how": "calm"}) is False and "2.0 GB free" in said[0], said
        free[0] = 50.0
        assert keeper.disk_full() is None
        free[0] = None
        assert keeper.disk_full() is None                    # not known: as before
    finally:
        back()


@test("a nearly full disk: the day's copy of the save is not made, and tried again in an hour")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "save"
        (root / "region1").mkdir(parents=True)
        (root / "region1" / "world.sav").write_bytes(b"x" * 5000)
        os.utime(root / "region1" / "world.sav", (1, 1))
        os.utime(root / "region1", (1, 1))
        usage = type("U", (), {"free": 1_000_000_000})
        back = swap((backup, "BACKUP_DIR", Path(tmp) / "backups"), (backup, "STATE", Path(tmp) / "backups" / "last.json"),
                    (backup.shutil, "disk_usage", lambda p: usage))
        try:
            (Path(tmp) / "backups").mkdir()
            line = backup.maybe(root, "region1", now=1e9, force=True)
            assert "1.0 GB free" in line and not list((Path(tmp) / "backups").glob("*/*")), line
            usage.free = 90_000_000_000
            assert "a copy of the save" in backup.maybe(root, "region1", now=1e9, force=True)
        finally:
            back()


@test("a full disk: the overseer's loop says its problem and goes on (its error log raised out of the loop and ended it)")
def _():
    import overseer
    import overseer_loop
    import types
    n, real_open = [0], Path.open

    def full(self, *a, **k):
        if self.name == "overseer-errors.log":
            raise OSError(errno.ENOSPC, "No space left on device")
        return real_open(self, *a, **k)

    class Boom:
        def __init__(self):
            n[0] += 1
            raise RuntimeError("odd report")
    said: list = []
    back = swap((overseer, "Bridge", Boom), (overseer, "say", said.append), (Path, "open", full),
                (overseer_loop.time, "sleep", lambda s: None))
    try:
        args = types.SimpleNamespace(autopilot=False, ai=False, once=False, unattended=False, save_seasons=False, preset=None)
        assert overseer_loop._run(args) == 1 and n[0] == 5, (n, said[-3:])      # its own five tries, no OSError
    finally:
        back()


@test("the clock set back a day: the day's copy still comes")
def _():
    back = swap((backup, "_last", lambda: {"at": 2e9}))
    try:
        assert backup.due(2e9 - 90000) and not backup.due(2e9 + 60)
    finally:
        back()


@test("the console file: emptied in place past its size, its end kept; the one who holds it open goes on writing")
def _():
    f = LOGS / "keeper-console.txt"
    f.write_bytes(b"old\n" * 1_300_000 + b"the last word\n")
    with f.open("ab") as held:
        keeper.cap_console()
        held.write(b"after\n")
    old = LOGS / "keeper-console.old.txt"
    assert f.read_bytes() == b"after\n" and old.read_bytes().endswith(b"the last word\n") and old.stat().st_size == 500_000


@test("72 hours of the keeper's chores: no file left open, no memory kept, no log without an end")
def _():
    now, state = [time.time()], ["world"]

    class DF:
        def run(self, *a, **k):
            return '{"ok": true}'
    rv = revive.Reviver(lambda line: keeper.log(line), dfhack=DF(), launcher=lambda c: None, clock=lambda: now[0])
    rv.probe, rv.site = lambda: state[0], "7"
    rv.df_running = lambda: False
    rv.session_ending, rv.any_df, rv.can_ask = lambda: None, lambda: True, lambda: True
    rv.candidates, rv.damaged, rv.save_stamp = lambda: (["a", "b"], None), lambda f: None, lambda f: now[0] // 7200
    (LOGS / "forts" / "f1").mkdir(parents=True, exist_ok=True)
    clock = type("T", (), {**{k: getattr(time, k) for k in ("monotonic", "sleep", "perf_counter", "strftime", "localtime")},
                           "time": staticmethod(lambda: now[0])})
    back = swap((keeper, "time", clock), (keeper, "maybe_check", lambda: False), (keeper, "print", lambda *a, **k: None)
                if hasattr(keeper, "print") else (keeper, "LOG_MAX", 200_000), (revive, "launch_command", lambda: "g.exe"))
    keeper.LOG_MAX = 200_000
    out, sys.stdout = sys.stdout, open(os.devnull, "w")
    try:
        keeper.EXTRAS.update({"reviver": rv, "run_start": datetime.now()})
        G._SPACE.clear()

        def hours(n):
            for i in range(int(n * 60)):                    # (a look a minute here; every 5 s in life)
                now[0] += 60
                state[0] = "down" if i % 360 < 3 else "title" if i % 360 < 5 else "world"      # closed every six hours
                keeper.chores()
                keeper.log("  a line of the overseer's " + "x" * 80)

        def fds():
            return len(os.listdir("/proc/self/fd")) if os.path.isdir("/proc/self/fd") else 0
        tracemalloc.start()
        hours(12)
        gc.collect()

        def held():         # (without pathlib's: it keeps nothing, but its sys.intern doubles the interpreter's one table now and then, 2 MB at once)
            return sum(t.size for t in tracemalloc.take_snapshot().filter_traces([tracemalloc.Filter(False, "*pathlib*")]).statistics("filename"))
        mem, files = held(), fds()
        hours(60)
        gc.collect()
        grown = held() - mem
        assert fds() <= files, (files, fds())
        assert grown < 300_000, f"{grown} bytes more after 60 hours"
        size = sum(p.stat().st_size for p in LOGS.glob("*") if p.is_file())
        assert size < 8 * 200_000, {p.name: p.stat().st_size for p in LOGS.glob("*")}
    finally:
        tracemalloc.stop()
        sys.stdout.close()
        sys.stdout = out
        keeper.LOG_MAX = 5_000_000
        back()


if __name__ == "__main__":
    finish()
