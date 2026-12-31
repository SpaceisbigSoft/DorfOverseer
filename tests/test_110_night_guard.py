"""(0.110, 1.5) The night guard's own parts: the marker of a wanted keeper and who a process is, an orphan
overseer, the tries, the disk alarm, stop files of other folders, a fort's autosaves put back before anything starts.
Runs everywhere; the processes are this test's own.

    python tests/test_110_night_guard.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, make_test, need_win32_process  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import keeper  # noqa: E402
import night_guard as G  # noqa: E402
import night_saves as S  # noqa: E402
import revive  # noqa: E402
import util  # noqa: E402

LOGS = Path(os.environ["DFAI_LOG_DIR"])
SAID: list = []
SWITCH = {"on": True}
G.on = lambda name: SWITCH["on"]


def reset():
    SAID.clear()
    SWITCH["on"] = True
    for p in LOGS.glob("*"):
        if p.is_file():
            p.unlink()


test = make_test(before=reset)


def sleeper(*args):
    return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)", *args], stdout=subprocess.DEVNULL)


@test("a process is its number and its beginning: the same twice, gone once it ended, and no number alone will do")
def _():
    p = sleeper()
    try:
        b = G.born(p.pid)
        assert isinstance(b, int) and G.born(p.pid) == b and G.same(p.pid, b)
        assert not G.same(p.pid, None) and not G.same(p.pid, b + 1) and not G.same(None, None)
    finally:
        p.kill()
        p.wait()
    assert not G.same(p.pid, b) and G.born(-1) is None


@test("wanted: written as a keeper begins, renewed, gone at an orderly end; switched off: none, an old one taken away")
def _():
    f = LOGS / "keeper-wanted.json"
    G.begin(["--revive"], SAID.append)
    assert G.marked("keeper-wanted.json") == os.getpid() and json.loads(f.read_text())["argv"] == ["--revive"]
    os.utime(f, (1, 1))
    G._BEAT["at"] = 0
    G.beat(5.0)
    assert f.stat().st_mtime == 1, "once a minute"
    G.beat(100.0)
    assert time.time() - f.stat().st_mtime < 60
    G.end()
    assert not f.exists()
    f.write_text("{}")
    SWITCH["on"] = False
    G.begin([], SAID.append)
    assert not f.exists()


@test("an old overseer of this folder is ended; one that is another program by now is left; one that can't be ended keeps a second away")
def _():
    need_win32_process()                    # (the real kill is what is tested: skipped only where Windows denies it)
    here = str(ROOT / "brain" / "overseer.py")
    p, q = sleeper(here, "--unattended"), sleeper(here)
    line, kill = G.command_line, G.kill
    G.command_line = lambda pid, run=None: {p.pid: f"python {here} --unattended", q.pid: f"python {here} --dry-run"}.get(pid)
    try:
        G.note_child(q.pid)
        assert G.orphan() is None and G.orphan_left(SAID.append) is None and q.poll() is None, "a dry run by hand is no keeper's"
        (LOGS / "overseer-child.json").write_text(json.dumps({"pid": p.pid, "born": 1}))
        assert G.orphan() is None and p.poll() is None, "the number alone"
        G.note_child(p.pid)
        read, G.command_line = G.command_line, lambda pid, run=None: None
        assert G.orphan() == p.pid, "its line can't be read: its number and beginning tell"
        G.command_line = read
        G.kill = lambda pid, tree=False: False
        assert "no second one is started" in G.orphan_left(SAID.append)
        started = []
        code, why = keeper.run_once(False, popen=lambda *a, **k: started.append(a))
        assert not started and code is None and "no second one" in why, (started, why)
        G.kill = kill
        p2 = p.pid
        assert G.end_orphan(SAID.append) and p.wait(10) is not None and any("ended first" in x and str(p2) in x for x in SAID), SAID
        assert G.orphan_left(SAID.append) is None
    finally:
        G.command_line, G.kill = line, kill
        for x in (p, q):
            x.kill()
            x.wait()


@test("tries: the third start that reaches its title still loads; three starts without a load end it; so do eight loads; a fort up ten minutes clears all")
def _():
    now = [0.0]
    t = G.Tries(SAID.append, clock=lambda: now[0])
    for _i in range(3):
        assert not t.held(launch=True)
        t.start()
    assert not t.held(), "at the title: the load is due"
    assert t.held(launch=True) and (LOGS / G.GAVE_UP).is_file() and sum("nothing more is tried" in x for x in SAID) == 1
    assert t.held(launch=True) and sum("nothing more is tried" in x for x in SAID) == 1, "said once"
    t.state("world", 7)
    now[0] = 601
    t.state("world", 7)
    assert not t.held(launch=True) and not (LOGS / G.GAVE_UP).exists()
    for i in range(8):
        assert not t.held(), i
        assert t.worn("a", 1) is (i >= 3)
        t.load("a", 1)
    assert not t.worn("a", 2), "written again since: a new save" 
    assert t.held()
    SWITCH["on"] = False
    assert not t.held() and not t.worn("a", 1)


@test("the disk alarm: low, nearly full, each said once; two marks each way, so that it never flickers; an unread disk is no alarm")
def _():
    gb = [50.0]
    s = G.Space(SAID.append, places=[LOGS], free=lambda p: gb[0])
    said = []
    for i, (v, level) in enumerate([(50, 0), (9.9, 1), (10.5, 1), (9.5, 1), (2.9, 2), (3.5, 2), (4.5, 1), (12.5, 0), (9.0, 1), (None, 1)]):
        gb[0] = v
        assert s.look(i * G.SPACE_EVERY_S) == level, (i, v, s.level)
        said.append(len(SAID))
    assert said == [0, 1, 1, 1, 2, 2, 2, 2, 3, 3], (said, SAID)
    assert "make room now" in SAID[1] and (LOGS / "alerts.txt").read_text(encoding="utf-8").count("GB free") == 3
    gb[0] = 0.5
    assert s.look(9 * G.SPACE_EVERY_S + 1) == 1 and len(SAID) == 3, "looked at every ten minutes only"


@test("a stop file written for another folder's keeper is taken away and not obeyed, also as a new keeper takes over after a planned restart")
def _():
    import fresh_start
    other = json.dumps({"by": "S", "logs": str(LOGS / "elsewhere")})
    keeper.STOP_FILE.write_text(other, encoding="utf-8")
    keeper.stop_asked()
    assert not keeper.STOP_FILE.exists()
    old = fresh_start.read_mark, keeper.command, keeper.run_once
    ran = []
    fresh_start.read_mark = lambda now=None: {"closed_at": time.time(), "folder": "x"}
    keeper.run_once = lambda *a, **k: (ran.append(1), (0, "ended"))[1]
    real = revive.Reviver, keeper.after_fresh, fresh_start.FreshStart
    try:
        class R:
            planned = planned_since = None
        revive.Reviver, keeper.after_fresh = lambda log: R(), lambda mark: None
        fresh_start.FreshStart = lambda *a, **k: (_ for _ in ()).throw(ValueError("not here"))
        for text, runs in ((other, 1), (json.dumps({"by": "S", "logs": str(LOGS)}), 0), ("stop", 0)):
            ran.clear()
            keeper.STOP_FILE.write_text(text, encoding="utf-8")
            assert keeper.main(["--revive"], sleep=lambda s: None, max_runs=1) == 0
            assert len(ran) == runs and not keeper.STOP_FILE.exists(), (text, ran)
    finally:
        fresh_start.read_mark, keeper.command, keeper.run_once = old
        revive.Reviver, keeper.after_fresh, fresh_start.FreshStart = real
        keeper.EXTRAS.clear()


def _pc(tmp):
    game = Path(tmp) / "game"
    for i in (1, 2):
        d = game / "save" / f"autosave {i}"
        d.mkdir(parents=True)
        (d / "world.sav").write_text(f"own {i}")
    return game


@test("autosaves of the fort put back before its keeper starts anything, switch or no switch; while the game runs or a file is held it waits and says so once")
def _():
    import dfhack
    with tempfile.TemporaryDirectory() as tmp:
        game = _pc(tmp)
        assert S.aside(game, "run1") == ["autosave 1", "autosave 2"]
        (game / "save" / "autosave 1").mkdir()
        (game / "save" / "autosave 1" / "world.sav").write_text("the copy's")
        old = dfhack.logs_dir, util.own_df_folder, revive.own_game_state, S.put_back
        dfhack.logs_dir, util.own_df_folder = lambda: dfhack.PROJECT_ROOT / "logs", lambda: str(game)
        state, slept = [True], []
        revive.own_game_state = lambda *a, **k: state[0]
        SWITCH["on"] = False                                 # (the reviewers' case: the guard's own switch off)
        try:
            assert S.mend_own(SAID.append, slept.append, stop=lambda: len(slept) >= 70) is False
            assert len(SAID) == 1 and "its game runs" in SAID[0] and not (game / "save" / "autosave 2").exists(), SAID
            state[0], n = False, []

            def once(g):
                n.append(1)
                if len(n) == 1:
                    raise PermissionError("held")
                return old[3](g)
            S.put_back = once
            assert S.mend_own(SAID.append, slept.append) is True and len(n) == 2 and "PermissionError" in SAID[1], SAID
            assert [(game / "save" / f"autosave {i}" / "world.sav").read_text() for i in (1, 2)] == ["own 1", "own 2"]
            assert (game / "old-saves" / "run1" / "autosave 1" / "world.sav").read_text() == "the copy's"
            assert S.mend_own(lambda x: (_ for _ in ()).throw(AssertionError(x))) is True, "nothing aside: silent"
        finally:
            dfhack.logs_dir, util.own_df_folder, revive.own_game_state, S.put_back = old


@test("starting points: a whole copy with its sum, never written again; a changed one is refused; a copy into a game under a run's name only")
def _():
    import save_check
    old, save_check.damage = save_check.damage, lambda p: None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            game, store = _pc(tmp), Path(tmp) / "store"
            src = game / "save" / "autosave 1"
            (src / "sub").mkdir()
            (src / "sub" / "x.dat").write_bytes(b"1" * 5000)
            p = S.add(store, "year6", src, 6, "note")
            assert p["year"] == 6 and S.find(store, "year6") == store / "year6" and S.total(src) == p["md5"]
            for bad in (lambda: S.add(store, "year6", src), lambda: S.add(store, "../x", src), lambda: S.add(store, "n", game),
                        lambda: S.add(src / "in", "n", src), lambda: S.find(store, "none"), lambda: S.copy_into(store, "year6", game, "region1")):
                try:
                    bad()
                except ValueError:
                    continue
                raise AssertionError("not refused")
            to = S.copy_into(store, "year6", game, "AI Run x")
            assert S.total(to) == p["md5"]
            (store / "year6" / "sub" / "x.dat").write_bytes(b"2" * 5000)
            assert S.find(store, "year6", sure=False)
            try:
                S.find(store, "year6")
                raise AssertionError("a changed point was given out")
            except ValueError as e:
                assert "not as it was" in str(e)
            import subprocess as sp
            r = sp.run([sys.executable, str(ROOT / "tools" / "starting_points.py"), "check", "--store", str(store)], capture_output=True, text=True)
            assert r.returncode == 1 and "BAD" in r.stdout and "year6" in r.stdout, (r.stdout, r.stderr)
    finally:
        save_check.damage = old


if __name__ == "__main__":
    finish()
