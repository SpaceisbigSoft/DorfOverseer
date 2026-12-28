"""(0.118p, the evening's joined code read by Codex and Gemini) One test for each finding mended: the bench, the reviver, the watchdog's marker.

    python tests/test_118p_bench_readers.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace as NS

from harness import ROOT, finish, test  # noqa: E402

sys.path[:0] = [str(ROOT / "brain")]
import backup  # noqa: E402
import dfhack  # noqa: E402
import night_guard as NG  # noqa: E402
import pin  # noqa: E402
import revive  # noqa: E402
import scenario_bench as B  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as F  # noqa: E402
import scenario_firsts as SF  # noqa: E402
import scenario_found as FO  # noqa: E402
import scenario_tail  # noqa: E402
import setup_check  # noqa: E402

DAY, ZERO = 1200, 250 * 403200 + 15000
TMP = Path(tempfile.mkdtemp())
LOGS = Path(os.environ["DFAI_LOG_DIR"])
LOGS.mkdir(parents=True, exist_ok=True)
pin.PIN_FILE, pin.LAST_FORT, revive.LAST_FORT = LOGS / "keeper-pin.json", LOGS / "last-fort.json", LOGS / "last-fort.json"


def save(root, name, age=600):
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "world.sav").write_text("x")
    for p in (d / "world.sav", d):
        os.utime(p, (time.time() - age,) * 2)
    return d


def pinned(df, folder="region4", **more):
    pin.PIN_FILE.write_text(json.dumps({"world": "W", "site": "1430", "save_dir": folder, "df_path": str(df), "started": 1.0, **more}))


@test("a log's older part beside an empty new file is read once, not at every look")
def _():
    p = TMP / "a.jsonl"
    p.write_text("")
    p.with_name("a.old.jsonl").write_text("1\n2\n")
    t = scenario_tail.Tail(p)
    assert [len(t.lines()) for _ in range(3)] == [2, 0, 0]
    p.write_text("3\n")
    assert t.lines() == [b"3"] and t.lines() == []


@test("a log renamed whose new file begins with the same line: nothing is lost")
def _():
    p = TMP / "b.log"
    p.write_text("same\none\ntwo\n")
    t = scenario_tail.Tail(p)
    assert len(t.lines()) == 3
    with p.open("a") as f:
        f.write("three\n")
    p.replace(p.with_name("b.old.log"))
    p.write_text("same\nx\n")
    assert t.lines() == [b"three", b"same", b"x"]


@test("a save being written is seen beside a file dated ahead, and in the pinned fort's folder though another was played last")
def _():
    df = TMP / "dfA"
    d = save(df / "save", "region4", 5)
    (d / "ahead.dat").write_text("x")
    os.utime(d / "ahead.dat", (time.time() + 3600,) * 2)
    pinned(df)
    revive.LAST_FORT.write_text(json.dumps({"df_path": str(df), "save_dir": "region4"}))
    assert revive.save_written_within(180) is True
    (d / "ahead.dat").unlink()
    os.utime(d, (time.time() - 5,) * 2)
    save(TMP / "dfB" / "save", "region9")
    revive.LAST_FORT.write_text(json.dumps({"df_path": str(TMP / "dfB"), "save_dir": "region9"}))
    assert revive.save_written_within(180) is True
    assert revive.save_written_within(1) is False


def restoring(df, copy, run):
    real = backup.copies_of, NG.free_gb
    copy.mkdir(parents=True, exist_ok=True)
    (copy / "world.sav").write_text("x")
    copy.with_name(copy.name + ".fort.json").write_text(json.dumps({"world": "W", "site": "1430", "run": run}))
    backup.copies_of = lambda *a, **k: [copy] if copy.is_dir() else []
    return lambda: (setattr(backup, "copies_of", real[0]), setattr(NG, "free_gb", real[1]))


def undamaged():
    import save_check
    real, save_check.damage = save_check.damage, lambda c: None
    return lambda: setattr(save_check, "damage", real)


@test("a restore says itself which run's it is: no other run loads it when the copy it came from is gone")
def _():
    import shutil
    df, copy = TMP / "dfC", TMP / "bk" / "2026-12-20 1200"
    save(df / "save", "region4")
    back, whole = restoring(df, copy, "run-old"), undamaged()
    try:
        pinned(df, run="run-old")
        name = revive.restore_from_backup()
        assert name == "AI restore 2026-12-20 1200"
        shutil.rmtree(copy)
        assert name in revive.load_candidates()[0]
        pinned(df, run="run-new")
        assert revive.load_candidates()[0] == ["region4"], revive.load_candidates()
    finally:
        back(), whole()


@test("a full disk wears out no backup: once there is room it is restored; said once")
def _():
    df, copy, logs = TMP / "dfD", TMP / "bk" / "2026-12-21 1200", []
    save(df / "save", "region4")
    pinned(df, run="r")
    back, whole = restoring(df, copy, "r"), undamaged()
    free = NG.free_gb
    try:
        NG.free_gb = lambda p: 0.0
        for _i in range(5):
            try:
                revive.restore_from_backup(logs.append)
                raise AssertionError("no CopyFailed")
            except revive.CopyFailed:
                pass
        assert len(logs) == 1 and "no room" in logs[0], logs
        NG.free_gb = free
        assert revive.restore_from_backup(logs.append) == "AI restore 2026-12-21 1200"
    finally:
        back(), whole()


@test("whether a process has gone can't be told: not gone; taskkill's 'no such process' with it gone: closed")
def _():
    alive = NG.pid_alive
    try:
        NG.pid_alive = lambda pid: (_ for _ in ()).throw(OSError("no answer"))
        assert revive._gone(77, 0) is False
        NG.pid_alive = lambda pid: False
        assert revive._gone(77, 0) is True
    finally:
        NG.pid_alive = alive
    real = revive.kill_command, revive.subprocess.run, revive.os.name, revive._gone, revive.save_written_within
    rv = revive.Reviver(lambda s: None, dfhack=object(), clock=lambda: 1e6)
    revive.kill_command, revive.save_written_within = lambda: ["taskkill", "/F", "/PID", "77"], lambda *a, **k: False
    try:
        for code, gone, want in ((128, True, True), (128, False, False), (1, True, False)):
            rv.last_kill = float("-inf")
            revive.subprocess.run = lambda *a, code=code, **k: NS(returncode=code, stdout="", stderr="ERROR")
            revive._gone = lambda pid, gone=gone: gone
            revive.os.name = "nt"
            got = rv._close_game(1e6, "hung")
            revive.os.name = real[2]
            assert got is want, (code, gone, got)
    finally:
        revive.kill_command, revive.subprocess.run, revive.os.name, revive._gone, revive.save_written_within = real


@test("a keeper whose marker could not be written keeps no older keeper's marker young: it writes its own at the next beat")
def _():
    wanted, real = LOGS / "keeper-wanted.json", NG._write
    wanted.write_text(json.dumps({"pid": 1, "argv": ["old"]}))

    def refused(*a):
        raise PermissionError("in use")
    NG._write = refused
    try:
        NG.begin(["--revive"], lambda s: None)
    finally:
        NG._write = real
    NG.beat(time.time() + 120)
    assert json.loads(wanted.read_text())["argv"] == ["--revive"], wanted.read_text()
    NG.end()


@test("a keeper that can't be ended does not keep its overseer from being ended")
def _():
    s = B.Slot(TMP / "s", TMP / "s", "region1", "found")
    s.rundir.mkdir(parents=True)
    (s.rundir / "keeper-stop").mkdir()
    ended = []
    s.keeper, s.console = NS(poll=lambda: None, pid=1), (s.rundir / "c.txt").open("a")
    s.end_keeper = lambda: (_ for _ in ()).throw(PermissionError("denied"))
    s.end_overseer = lambda: ended.append(1)
    try:
        s.stop_ai()
        raise AssertionError("not told")
    except PermissionError:
        pass
    assert ended == [1] and "denied" in s.info["keeper_left"] and s.console.closed


@test("a save of 800 s is no game that stood still; one that stands after it is")
def _():
    s = F.FakeSlot("found")
    s.proc = NS(poll=lambda: None)
    p = B.Play(s, "found", clock=lambda: now[0], sleep=lambda _s: None)
    now, still, fails = [0.0], {"ok": True, "year": 250, "tick": 15000, "halted": False}, [False]

    def ask(*a, **k):
        if fails[0]:
            raise RuntimeError("busy")
        return dict(still)
    s.ask = ask
    assert p.facts()
    fails[0] = True
    for now[0] in (300.0, 799.0):
        assert p.facts() is None
    fails[0], now[0] = False, 800.0
    assert p.facts(), "void at the first answer"
    try:
        for t in range(810, 1700, 10):
            now[0] = float(t)
            p.facts()
        raise AssertionError("never void")
    except B.Void as e:
        assert "stood still" in str(e)


def facts(day, folk):
    t = ZERO + int(day * DAY)
    return {"ok": True, "year": t // 403200, "tick": t % 403200, "halted": False, "paused": False, "citizens": list(folk),
            "soldiers": [], "dangers": [], "outside": []}


@test("a long run at whose end nobody is seen and one is lost from sight is no pass; with one citizen left it is")
def _():
    sc = FO.for_days(FO.SCENARIOS["found"], 1348)
    good = FO.fake_rows(True, False, ZERO, ZERO + 1348 * DAY)
    good += [{**good[-1], "tick": ZERO + d * DAY} for d in range(347, 1349, 7)]
    good[0]["f"].update(dict.fromkeys(("stairs", "shops", "beds", "depot", "goods"), False))
    ev = {"cycles": 9, "errors": 0, "restarts": 0, "first": {"start": good[0], "good": good, "blind": 0, "unread": None}}
    for left, want in (([], "void"), ([6], "pass")):
        tr = SD.Track(sc, None, facts(0, range(8)))
        for d in range(5, 1346, 5):
            tr.update(facts(d, range(8)))
        tr.fates([{"id": i, "dead": True, "name": "x", "cause": "OLD_AGE"} for i in range(6)])
        tr.update(facts(1348, left))
        tr.unknown = {7}
        got = SD.judge(tr, ev, True)
        assert got[0] == want, (left, got)


@test("a staircase unread on the first day and there at the first look that read it: no fresh fort; read as none then: one")
def _():
    for first, want in ((True, "void"), (False, "pass")):
        good = FO.fake_rows(True, False, ZERO, ZERO + 340 * DAY)
        good[0]["f"]["stairs"], good[1]["f"]["stairs"] = None, first
        tr = NS(more=NS(first={"start": good[0], "good": good, "blind": 0}), last={"citizens": [1]}, deaths=[], unknown=set(),
                now=good[-1]["tick"], missions=set(), gone=set())
        got = SF._first(tr, FO.SCENARIOS["found"]["rule"], True)
        assert got[0] == want, (first, got)


@test("sent while the missions were unread, ten at the look before and one dead since: not known, no fail; sent by nine in sight: a fail")
def _():
    for dark, want in ((True, "void"), (False, "fail")):
        rows = FO.fake_rows(True, False, ZERO, ZERO + 340 * DAY)
        for i, r in enumerate(rows):
            r["pop"] = 10 if i < 11 else 8
            r["f"]["away"] = [5] if i >= 12 else []
        rows[11]["f"].update({"unread": ["missions"]} if dark else {})
        got = FO.verdict(rows, True)
        assert got[0] == want and any("sent away" in w for w in got[1]), got


@test("the years are told by the days asked for, whatever the environment says")
def _():
    rows = FO.fake_rows(True, False, ZERO, ZERO + 340 * DAY)
    rows += [{**rows[-1], "tick": ZERO + d * DAY} for d in range(347, 1349, 7)]
    said = [w for w in FO.verdict(rows, True, 1348)[1] if w.startswith("year ")]
    assert len(said) >= 4 and said[0].startswith("year 1:"), said
    assert "year 1:" in FO.so_far({"start": rows[0], "good": rows})[0]
    assert not any(w.startswith("year ") for w in FO.verdict(rows[:49], True, 340)[1])


@test("setup: a game not heard on a port of its own that it does not know itself is not sent to be started by hand")
def _():
    from bridge import Bridge
    root, real = TMP / "setup", Bridge.handshake
    root.mkdir()
    (root / "x").write_text("")
    (root / "config.json").write_text(json.dumps({"dfhack_port": 5001, "dfhack_run": str(root / "x")}))
    game = TMP / "setup-game"
    game.mkdir()
    Bridge.handshake = lambda self: (_ for _ in ()).throw(dfhack.GameNotRunning("no"))
    env = os.environ.pop("DFHACK_PORT", None)
    try:
        c = setup_check.Check(root, None, game, False)
        c.live(game)
        assert "keeper" in c.rows[-1][1] and "Steam" not in c.rows[-1][1], c.rows
        (game / "dfhack-config").mkdir()
        (game / "dfhack-config" / "remote-server.json").write_text('{"port": 5001}')
        c = setup_check.Check(root, None, game, False)
        c.live(game)
        assert "Steam" in c.rows[-1][1], c.rows
    finally:
        Bridge.handshake = real
        if env is not None:
            os.environ["DFHACK_PORT"] = env


finish()
