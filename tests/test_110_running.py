"""(0.110 r3, "running") What starts, closes and saves programs on the player's own PC at night does nothing on a
guess: a game whose state isn't known, a refusal of the title screen, another fort loaded, a clock that jumps, a
keeper that is still at its end. With made-up answers and this test's own processes only.

    python tests/test_110_running.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, make_test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import dfhack  # noqa: E402
import night_drill  # noqa: E402
import night_guard as G  # noqa: E402
import night_long as NL  # noqa: E402
import night_saves as S  # noqa: E402
import pin  # noqa: E402
import revive  # noqa: E402
import util  # noqa: E402

LOGS = Path(os.environ["DFAI_LOG_DIR"])
SAID: list = []
SWITCH = {"on": True}
G.on = lambda name: SWITCH["on"]


def reset():
    SAID.clear()
    SWITCH["on"] = True
    G._BEAT["at"] = float("-inf")
    for p in LOGS.glob("*"):
        if p.is_file():
            p.unlink()


test = make_test(before=reset)


def swap(*what):
    """(object, name, value)...: set, and a function that puts them back."""
    old = [(o, n, getattr(o, n)) for o, n, _ in what]
    for o, n, v in what:
        setattr(o, n, v)
    return lambda: [setattr(*x) for x in old]


def reviver(t, state="world", site="7", answer='{"ok": true}'):
    class DF:
        def run(self, *a):
            return answer[0] if isinstance(answer, list) else answer
    rv = revive.Reviver(SAID.append, dfhack=DF(), launcher=lambda c: SAID.append("LAUNCH"), clock=lambda: t[0])
    rv.state, rv.site = state, site
    rv.probe = lambda: rv.state
    rv.candidates = lambda: (["a", "b"], None)
    rv.damaged, rv.save_stamp, rv.session_ending, rv.any_df = lambda f: None, lambda f: 1.0, lambda: None, lambda: True
    rv.can_ask = lambda: True
    return rv


@test("autosaves aside: whether the game runs isn't known (or the folder can't be read): nothing is moved, nothing started")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        game = Path(tmp)
        (game / "save" / "autosave 1").mkdir(parents=True)
        S.aside(game, "r1")
        state, slept, folder = [None], [], [str(game)]

        def own():
            if folder[0] is None:
                raise ValueError("no config.json")
            return folder[0]
        back = swap((dfhack, "logs_dir", lambda: dfhack.PROJECT_ROOT / "logs"), (util, "own_df_folder", own),
                    (revive, "own_game_state", lambda *a, **k: state[0]))
        try:
            assert S.mend_own(SAID.append, slept.append, stop=lambda: len(slept) >= 40) is False
            assert not (game / "save" / "autosave 1").exists() and "can't be told" in SAID[0] and len(SAID) == 1, SAID
            slept.clear()
            folder[0] = None
            assert S.mend_own(SAID.append, slept.append, stop=lambda: len(slept) >= 40) is False
            state[0], folder[0] = False, str(game)
            assert S.mend_own(SAID.append, slept.append) is True and (game / "save" / "autosave 1").is_dir()
        finally:
            back()


@test("a refusal of the title screen wears out no save; so many of them still end the trying")
def _():
    t, answer = [1000.0], ['{"ok": false, "error": "not at the title screen"}']
    rv = reviver(t, "title", "", answer)
    for _i in range(200):
        rv.tick()
        t[0] += 60
        if len([x for x in SAID if "couldn't load 'a'" in x]) == 4:
            break
    assert not rv.tries.worn("a", 1.0) and not any("couldn't load 'b'" in x for x in SAID) and rv.tries.total == 4, SAID
    for _i in range(400):
        rv.tick()
        t[0] += 60
    assert rv.tries.total == G.TOTAL_MAX and (LOGS / G.GAVE_UP).is_file()


@test("another fort loaded is no fort that came back: the tries stand, its hours don't count; the pinned one's do")
def _():
    t = [1000.0]
    back = swap((pin, "current", lambda: {"world": "W", "site": "7", "save_dir": "a"}))
    try:
        rv = reviver(t, site="9")
        rv.tries.total, rv.tries.starts = 5, 2
        for _i in range(30):
            rv.tick()
            t[0] += 60
        assert rv.tries.total == 5 and rv.tries.starts == 2 and rv.world_since is None
        rv.site = "7"
        for _i in range(30):
            rv.tick()
            t[0] += 60
        assert rv.tries.starts == 0 and rv.world_since is not None
    finally:
        back()


@test("a fort that dies a quarter of an hour after every load is not brought back for ever; one with an hour of play begins anew")
def _():
    t = [0.0]
    tries = G.Tries(SAID.append, clock=lambda: t[0])
    n = 0
    while not tries.held(launch=True) and n < 50:
        tries.start()
        tries.load("a", 1)
        n += 1
        for _i in range(16):
            tries.state("world", 7)
            t[0] += 60
        tries.state("down", None)
    assert n == G.TOTAL_MAX, n
    for _i in range(12):
        tries.state("world", 7)                      # (by the player's hand: they have seen to it)
        t[0] += 60
    assert tries.total == 0 and not tries.held()
    tries.load("a", 1)
    tries.state("down", None)
    for _i in range(62):
        tries.state("world", 7)
        t[0] += 60
    assert tries.total == 0


@test("no second copy of a game while whether the first still runs can't be told; said, and started once it is known gone")
def _():
    t, state = [1000.0], [None]
    rv = reviver(t, "down", "")
    rv.seen_up, rv.df_running = True, lambda: state[0]
    back = swap((revive, "launch_command", lambda: "x.exe"))
    try:
        for _i in range(20):
            rv.tick()
            t[0] += 60
        assert "LAUNCH" not in SAID and sum("can't be told" in x for x in SAID) == 1, SAID
        state[0] = False
        rv.tick()
        assert "LAUNCH" in SAID, SAID
    finally:
        back()


@test("the PC sleeps, or its clock is set: no game is closed as hung for it, and after a clock set back it is still looked after")
def _():
    t, closed = [1000.0], []
    rv = reviver(t)
    rv.wall = True
    rv.close_game = lambda now, why, safe_mid_save=False: closed.append(why)
    rv.tick()
    t[0] += 60
    rv.state = "unknown"
    rv.tick()
    t[0] += 8 * 3600
    for _i in range(5):
        rv.tick()
        t[0] += 60
    assert not closed, closed
    for _i in range(30):
        rv.tick()
        t[0] += 60
    assert closed, "a game that is silent for half an hour of looking is hung"
    rv.state = "world"
    rv.tick()
    t[0] -= 5 * 3600
    rv.state, rv.df_running = "down", lambda: False
    back = swap((revive, "launch_command", lambda: "x.exe"))
    try:
        for _i in range(6):
            rv.tick()
            t[0] += 60
        assert "LAUNCH" in SAID, SAID
    finally:
        back()


@test("the guard switched off in a running keeper takes its marker away; a clock set back does not stop the beat")
def _():
    f = LOGS / "keeper-wanted.json"
    G.begin([], SAID.append)
    G._BEAT["at"] = 5000.0
    os.utime(f, (1, 1))
    G.beat(1000.0)
    assert f.stat().st_mtime > 1
    SWITCH["on"] = False
    G.beat(2000.0)
    assert not f.exists()


def common(tmp, **what):
    class C(NL.Common):
        pids = lambda self: []                       # noqa: E731
    s = C()
    s.rundir, s.info, s.proc = Path(tmp), {}, None
    for k, v in what.items():
        setattr(s, k, v)
    return s


@test("a keeper at its end (its marker gone, its folder's lock held) is waited for; one that never lets go: a real fort is neither saved nor closed under it")
def _():
    back = swap((NL, "POLL_S", 0.01), (NL, "STOP_S", 0.6))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            s = common(tmp)
            assert not s.keeper_there()
            s.stop_keeper("x")
            lock = util.folder_lock(Path(tmp))
            assert s.keeper_there(), "a run never starts a second one beside it"
            looks = []
            real = s.lock_held

            def held():
                looks.append(1)
                if len(looks) == 4:
                    lock.close()
                return real()
            s.lock_held = held
            s.stop_keeper("x")
            assert len(looks) >= 4 and not s.keeper_there()
            lock = util.folder_lock(Path(tmp))
            did = []

            class F(NL.FortRun):
                def __init__(self):
                    self.rundir, self.info, self.exe, self.proc, self.attached = Path(tmp), {}, "df", None, True
                attach = lambda self: None           # noqa: E731
                ticks = lambda self: None            # noqa: E731
                save_or_keep = lambda self: did.append("save")      # noqa: E731
                close = lambda self: did.append("close")            # noqa: E731
            r = NL.Long(F(), {"kind": "fort", "years": 1}, Path(tmp)).run(end=True)
            assert did == [] and "could not be stopped" in r["left_open"] and r["outcome"] == "broke", (did, r)

            class C(F):
                real = False
                saves_after = lambda self: did.append("put back")   # noqa: E731

                def close(self):
                    self.info["game_closed"] = True
            r = NL.Long(C(), {"kind": "fort", "years": 1}, Path(tmp)).run(end=True)
            assert "put back" not in did and r["game_closed"] is False, (did, r)
            lock.close()
    finally:
        back()


@test("a run that ends before its keeper was started closes the game it opened, and no other of that folder")
def _():
    import subprocess
    back = swap((NL, "POLL_S", 0.01))
    mine, other = (subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"]) for _ in range(2))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            s = common(tmp, proc=mine, pids=lambda: [other.pid])
            s.save_or_keep()                         # (nothing was played: no save is asked of whatever answers)
            try:
                s.close()
                raise AssertionError("not told")
            except RuntimeError as e:
                assert "left alone" in str(e)
            assert mine.poll() is not None and other.poll() is None and s.info["game_closed"] is None
            s.pids = lambda: []
            s.close()
            assert s.info["game_closed"] is True
    finally:
        back()
        for p in (mine, other):
            p.kill()
            p.wait()


@test("an overseer whose command line can't be read is still ended by its number and beginning")
def _():
    killed = []
    with tempfile.TemporaryDirectory() as tmp:
        s = common(tmp, overseer_pid=lambda: 5)
        back = swap((G, "command_line", lambda pid, run=None: None), (G, "kill", lambda pid, tree=False: killed.append(pid) or True))
        try:
            s.end_leftovers()
            G.command_line = lambda pid, run=None: "python x.py"
            s.end_leftovers()
        finally:
            back()
    assert killed == [5]


@test("a drill strikes nothing when it can't be told which game runs")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        s = common(tmp, pids=lambda: None, keeper_pid=lambda: 1, overseer_pid=lambda: 2)
        d = night_drill.Drill(s, ["game"], SAID.append)
        d.strike("game")
        assert d.now is None and d.rows[-1]["outcome"] == "void", d.rows


if __name__ == "__main__":
    finish()
