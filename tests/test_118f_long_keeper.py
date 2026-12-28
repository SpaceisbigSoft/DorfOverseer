"""(0.118f long) The keeper over 72 hours: what ended or wore out a run nobody looks at.

    python tests/test_118f_long_keeper.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace as NS

from harness import ROOT, finish, test  # noqa: E402

sys.path[:0] = [str(ROOT / "brain")]
TMP = Path(tempfile.mkdtemp())
LOGS = Path(os.environ["DFAI_LOG_DIR"])
LOGS.mkdir(parents=True, exist_ok=True)

import backup  # noqa: E402
import keeper  # noqa: E402
import memstore  # noqa: E402
import night_guard as NG  # noqa: E402
import pin  # noqa: E402
import revive  # noqa: E402
import session_end  # noqa: E402
import util  # noqa: E402
from dfhack import DFHackError, NoAnswer  # noqa: E402

pin.PIN_FILE, pin.LAST_FORT = LOGS / "keeper-pin.json", LOGS / "last-fort.json"
revive.LAST_FORT = LOGS / "last-fort.json"
keeper.LOG_DIR, keeper.LOG, keeper.STATUS = LOGS, LOGS / "unattended.log", LOGS / "unattended-status.txt"
WANTED = LOGS / "keeper-wanted.json"


def game(name="df", age=600):
    root = TMP / name / "save"
    (root / "region4").mkdir(parents=True, exist_ok=True)
    f = root / "region4" / "world.sav"
    f.write_text("x")
    for p in (f, f.parent):
        os.utime(p, (time.time() - age,) * 2)
    pin.PIN_FILE.write_text(json.dumps({"world": "W", "site": "1430", "save_dir": "region4", "df_path": str(TMP / name), "started": 1.0}))
    return root


class DF:
    """`state`: title, map, half (a world, no fort), hung."""
    def __init__(self, state):
        self.state, self.load = state, '{"ok": true, "folder": "region4"}'

    def run(self, *a):
        if self.state == "hung":
            raise NoAnswer("no")
        if a[0] == "lua":
            return {"title": "NO-WORLD SITE= DFPATH=", "map": "WORLD-LOADED SITE=1430 DFPATH=", "half": "WORLD-LOADED SITE= DFPATH="}[self.state]
        if a[1] == "status":
            return "{}"
        if isinstance(self.load, Exception):
            raise self.load
        return self.load


def reviver(state):
    t, logs, closed = [1e6], [], []
    rv = revive.Reviver(logs.append, dfhack=DF(state), launcher=lambda c: None, clock=lambda: t[0])
    rv.own_folder, rv.df_running, rv.any_df, rv.session_ending = lambda: None, lambda: False, lambda: True, lambda: None
    rv.candidates, rv.damaged, rv.save_stamp = lambda: (["region4"], "W"), lambda f: None, lambda f: 1.0
    rv.restore = None
    rv.close_game = lambda now, why, **k: closed.append((now - 1e6, why)) or True

    def go(minutes):
        for _ in range(int(minutes * 4)):
            rv.tick()
            t[0] += 15
    return rv, logs, closed, go


def signal(words, metrics=None):
    calls, real, ending = [], session_end.install, session_end.windows_ending
    session_end.install, session_end.windows_ending = lambda cb: calls.append(cb) or True, lambda *a: bool(metrics)
    try:
        keeper.close_handler("x")
        calls[0](words)
    finally:
        session_end.install, session_end.windows_ending = real, ending


@test("Windows restarting is no owner's stop: the marker stays; the window closed is one; the switch off: as before")
def _():
    for words, ending, left in ((session_end.CTRL_NAMES[6], False, True), (session_end.CTRL_NAMES[5], False, True),
                                (session_end.CTRL_NAMES[2], False, False), (session_end.CTRL_NAMES[2], True, True)):
        NG.begin(["--revive"], lambda s: None)
        signal(words, ending)
        assert WANTED.exists() is left, (words, ending)
    real, NG.CONFIG["long_restart_on"] = NG.CONFIG["long_restart_on"], False
    try:
        signal(session_end.CTRL_NAMES[6])
        assert not WANTED.exists()
    finally:
        NG.CONFIG["long_restart_on"] = real


@test("a marker that is gone while the keeper is wanted is written again; after its end it is not")
def _():
    NG.begin(["--revive"], lambda s: None)
    WANTED.unlink()
    NG.beat(time.time() + 120)
    assert json.loads(WANTED.read_text())["argv"] == ["--revive"]
    NG.end()
    NG.beat(time.time() + 240)
    assert not WANTED.exists()


@test("a torn last-fort.json is written anew, and does not hide a save under way; a clock set back is no save")
def _():
    root = game(age=5)
    revive.LAST_FORT.write_text("\0\0\0")
    assert revive.save_written_within(180) is True
    revive.write_last_fort(str(TMP / "df"), "region4", "region4#1430")
    assert json.loads(revive.LAST_FORT.read_text())["save_dir"] == "region4"
    assert revive.save_written_within(180) is True
    assert revive.save_written_within(180, clock=lambda: time.time() - 7200) is False
    for p in (root / "region4" / "world.sav", root / "region4"):
        os.utime(p, (time.time() - 600,) * 2)
    assert revive.save_written_within(180) is False


@test("a game that hung before this keeper ever heard it is closed after 30 minutes; one that brought up a world and no fort too, if a load of ours did")
def _():
    game()
    rv, logs, closed, go = reviver("hung")
    go(25)
    assert not closed
    go(10)
    assert closed and "hung" in closed[0][1], logs
    rv, logs, closed, go = reviver("half")
    go(120)
    assert not closed, "a player choosing where to embark"
    rv, logs, closed, go = reviver("title")
    go(4)
    assert rv.loading, logs
    rv.df.state = "half"
    go(20)
    assert not closed
    go(15)
    assert closed and "no fort" in closed[0][1], logs


@test("a title script that always fails ends in 'given up' and an alert; a fort up again takes 'given up' back")
def _():
    game()
    rv, logs, closed, go = reviver("title")
    rv.df.load = DFHackError("ai-title: no such script")
    go(60 * 5)
    assert (LOGS / NG.GAVE_UP).exists() and any("ALERT" in x for x in logs), logs[-3:]
    n = sum("couldn't load" in x for x in logs)
    go(60 * 5)
    assert n == sum("couldn't load" in x for x in logs) == NG.TOTAL_MAX
    t = [0.0]
    tries = NG.Tries(lambda s: None, lambda: t[0])
    tries.give_up("no save of this fort is left to load")
    for _ in range(3):
        tries.state("world", "1430")
        t[0] += 700
    assert not tries.said and not (LOGS / NG.GAVE_UP).exists()


@test("a backup that can't be copied is tried three times, leaves no half copies, and gives way to an older one; none on a full disk")
def _():
    root = game("dfC")
    copies = []
    for n in ("2026-12-27 1200", "2026-12-26 1200"):
        c = TMP / "bk" / n
        c.mkdir(parents=True)
        (c / "world.sav").write_text(n)
        copies.append(c)
    import save_check
    import shutil
    saved = backup.copies_of, revive.save_root, save_check.damage, shutil.copytree, NG.free_gb
    backup.copies_of, revive.save_root, save_check.damage = lambda *a, **k: copies, lambda *a, **k: root, lambda c: None
    old = root.parent / revive.OLD_FOLDER

    def broken(src, dst, **k):
        if Path(src).name == copies[0].name:
            Path(dst).mkdir(parents=True)
            raise OSError("sharing violation")
        return saved[3](src, dst, **k)
    shutil.copytree = broken
    try:
        for _ in range(3):
            try:
                revive.restore_from_backup(lambda s: None)
                raise AssertionError("made")
            except revive.CopyFailed:
                pass
        assert not list(old.glob("*")), list(old.glob("*"))
        NG.free_gb = lambda p: NG.BAD_GB
        try:
            revive.restore_from_backup(lambda s: None)
            raise AssertionError("made on a full disk")
        except revive.CopyFailed as e:
            assert "GB free" in str(e)
        NG.free_gb = saved[4]
        assert revive.restore_from_backup(lambda s: None) == "AI restore 2026-12-26 1200"
    finally:
        backup.copies_of, revive.save_root, save_check.damage, shutil.copytree, NG.free_gb = saved


@test("taskkill refused, or the process still there: not closed, and asked again in ten minutes, not in an hour")
def _():
    real = revive.kill_command, revive.subprocess.run, revive.os.name, revive._gone, revive.save_written_within
    logs = []
    rv = revive.Reviver(logs.append, dfhack=DF("map"), clock=lambda: 1e6)
    revive.kill_command, revive.save_written_within = lambda: ["taskkill", "/F", "/PID", "77"], lambda *a, **k: False
    try:
        for code, gone, want in ((1, True, False), (0, False, False), (0, True, True)):
            rv.last_kill = float("-inf")
            revive.subprocess.run = lambda *a, code=code, **k: NS(returncode=code, stdout="", stderr="Access is denied.")
            revive._gone = lambda pid, gone=gone: gone
            revive.os.name = "nt"
            got = rv._close_game(1e6, "hung")
            revive.os.name = real[2]
            assert got is want and rv.last_kill == (1e6 if want else 1e6 - revive.HUNG_KILL_EVERY_S + revive.REFUSED_AGAIN_S), (code, gone, got)
    finally:
        revive.kill_command, revive.subprocess.run, revive.os.name, revive._gone, revive.save_written_within = real


@test("a log someone holds open: forty tries at renaming it drop one old copy at most, and it is renamed once it is let go")
def _():
    d = TMP / "rot"
    d.mkdir()
    p, names = d / "journal.jsonl", [d / f"journal.{i}.jsonl" for i in range(1, 41)]
    p.write_text("live")
    for i, n in enumerate(names, 1):
        n.write_text(str(i))
    real = Path.replace

    def held(self, to):
        if self == p:
            raise PermissionError("WinError 32")
        return real(self, to)
    Path.replace = held
    try:
        for _ in range(45):
            assert util.rotate(p, names) is False
    finally:
        Path.replace = real
    assert [n.read_text() for n in names[1:]] == [str(i) for i in range(1, 40)] and p.read_text() == "live"
    assert util.rotate(p, names) and names[0].read_text() == "live" and names[39].read_text() == "39"
    memstore.append_journal(p, {"a": 1})
    assert p.exists()


@test("the kind of memory that can't be written goes behind the others: all of those reach the save, and it is said")
def _():
    class Bridge:
        version, got = {"bridge_version": "9.0.0"}, set()

        def save_memory(self, payload):
            if "atlas" in payload["kinds"]:
                raise DFHackError("too large")
            self.got |= set(payload["kinds"])
            return True
    real, n, said = memstore.texts_of, [0], []
    memstore.texts_of = lambda *a: {k: k + ("" if k == "atlas" else str(n[0])) for k in memstore.KINDS}
    b, m = Bridge(), NS(_texts={"save": {}, "logs": {}})
    try:
        assert "atlas" in memstore.KINDS
        for n[0] in range(8 * len(memstore.KINDS)):
            out = memstore.save("x#1", m, None, b, limit=1)
            said += [out["save_failed"]] if out.get("save_failed") else []
    finally:
        memstore.texts_of = real
    assert b.got == set(memstore.KINDS) - {"atlas"}, b.got
    assert said and "'atlas'" in said[0], said


@test("a window that takes no more output holds the keeper two seconds, once; the log file has every line")
def _():
    class Stuck:
        def __init__(self):
            self.free = threading.Event()

        def write(self, s):
            self.free.wait(20)

        def flush(self):
            pass
    out, real, console = Stuck(), sys.stdout, keeper.CONSOLE
    keeper.CONSOLE = keeper.Console(room=5)
    keeper.CONSOLE.WAIT_S = 0.3
    keeper.LOG.unlink(missing_ok=True)
    began = time.monotonic()
    sys.stdout = out
    try:
        for i in range(30):
            keeper.log(f"line {i}")
    finally:
        sys.stdout = real
        out.free.set()
        keeper.CONSOLE = console
    assert time.monotonic() - began < 3 and keeper.LOG.read_text().count("line ") == 30


@test("a look that fails is said at once and an alert each hour after; one that works again begins anew")
def _():
    t, logs, real = [0.0], [], (keeper.time, keeper.log, NG.alert)
    alerts = []
    keeper.time, keeper.log = NS(monotonic=lambda: t[0]), logs.append
    NG.alert = lambda text, log=None, folder=None: alerts.append(text)
    keeper.EXTRAS.pop("chores_failed", None)
    try:
        for _ in range(3 * 720 + 1):
            keeper.chore_failed("still", "the look", ValueError("x"))
            t[0] += 5
        assert len(logs) == 1 and len(alerts) == 3, (logs, alerts)
        t[0] += 3600
        keeper.chore_failed("still", "the look", ValueError("x"))
        assert len(logs) == 2 and len(alerts) == 3
    finally:
        keeper.time, keeper.log, NG.alert = real


@test("an overseer ended is seen to be gone before anything else is done")
def _():
    import subprocess
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], stdout=subprocess.PIPE)
    th = threading.Thread(target=lambda: p.stdout.read(), daemon=True)
    th.start()
    keeper.stop_overseer(p, th)
    assert p.returncode is not None and not th.is_alive()


finish()
