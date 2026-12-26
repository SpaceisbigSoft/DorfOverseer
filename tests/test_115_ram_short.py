"""(0.115, ram) Memory runs short while forts run: who closes, when, and how it is said. No game.

    python tests/test_115_ram_short.py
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
TMP = Path(tempfile.mkdtemp())
LOGS = TMP / "logs"
os.environ["DFAI_LOG_DIR"] = str(LOGS)
import dfhack  # noqa: E402

dfhack.CONFIG_PATH = TMP / "config.json"
import fort_memory as M  # noqa: E402
import fresh_start as fs  # noqa: E402
import keeper  # noqa: E402
import night_guard  # noqa: E402
import pin  # noqa: E402
import revive  # noqa: E402

pin.PIN_FILE, pin.LAST_FORT = LOGS / "keeper-pin.json", LOGS / "last-fort.json"
revive.LAST_FORT = pin.LAST_FORT
fs.PC_DIR = TMP / "pc" / "fresh-starts"
revive.own_game_state = revive.any_df_running = lambda *a, **k: None
revive.df_running = lambda *a, **k: False
ON = {"switches_on": ["memory_close_on"]}
T0 = 1_000_000.0


def reset():
    LOGS.mkdir(parents=True, exist_ok=True)
    for d in (fs.PC_DIR, fs.PC_DIR.parent / "fort-memory", LOGS):
        for f in d.glob("*") if d.exists() else ():
            if f.is_file():
                f.unlink()
    config({})


test = make_test(before=reset)


def config(d):
    dfhack.CONFIG_PATH.write_text(json.dumps({"dfhack_port": 5000, **d}))


def calm(now, why=(), **status):
    fs._LIVE.clear()
    fs.note_status({"in_fort": True, "paused": False, "saving": False, **status}, now=now)
    fs._LIVE.update(cycle_at=now, why=list(why), threat=bool(why))
    fs._write(now, force=True)


class RV:
    def __init__(self, since):
        self.world_since, self.loading, self.wrong_load, self.title_since, self.down_since = since, None, None, None, None
        self.planned, self.planned_since, self.asked = False, None, []

    def tick(self):
        pass

    def probe(self):
        return "down"

    def _dfhack(self):
        rv = self
        return type("D", (), {"run": lambda self, *a: rv.asked.append(a) or "ok"})()


class PC:
    """Two or more keepers on one PC, a clock, and the memory that is free."""

    def __init__(self, names=("DF-AI", "DF-AI-F"), free=10.0):
        self.now, self.free, self.said, self.g = T0, free, [], {}
        self.docs = Path(tempfile.mkdtemp(dir=TMP))
        for n in names:
            (self.docs / n / "logs").mkdir(parents=True)
            rv = RV(T0 - 3600)
            self.g[n] = M.Guard(lambda x, n=n: self.said.append(f"{n}: {x}"), rv, fs.FreshStart(lambda x: None, rv, clock=lambda: self.now, cfg={}, me=n),
                                clock=lambda: self.now, free=lambda: (self.free, 99.0), size=lambda pid: (3.0, 2.0), pids=lambda: [os.getpid()],
                                folder=self.docs / n, logs=self.docs / n / "logs")

    def run(self, minutes, words=None, who=None):
        """{name: minute it was told to close}; `words(now)` renews the overseer's word (one for both)."""
        out = {}
        for i in range(int(minutes * 4)):
            self.now += 15
            (words or calm)(self.now)
            for n, g in self.g.items():
                if n in out:
                    continue
                g.look()
                if g.due():
                    out[n] = round((i + 1) / 4, 1)
                    if who is None:
                        g.done(True)
        return out


@test("as shipped nothing closes: the least important fort says it once, and again only after memory was enough in between")
def _():
    pc = PC()
    assert pc.run(5) == {} and pc.said == []
    pc.free = 1.2
    assert pc.run(4) == {} and pc.said == [], "a short dip is no shortage"
    assert pc.run(30) == {} and len(pc.said) == 1 and pc.said[0].startswith("DF-AI-F: ALERT: memory runs short: 1.2 GB free") and "on trial" in pc.said[0], pc.said
    assert "memory runs short" in (pc.docs / "DF-AI-F" / "logs" / "alerts.txt").read_text()
    pc.free = 2.0                                            # between the marks: neither short nor over
    pc.run(3)
    pc.free = 1.2
    pc.run(10)
    assert len(pc.said) == 1
    pc.free = 6.0
    pc.run(2)
    pc.free = 1.2
    pc.run(10)
    assert len(pc.said) == 2


@test("switched on: after five minutes the last letter of forts-on.txt closes, one alone, and the next only when it is still short long after")
def _():
    config(ON)
    pc = PC(("DF-AI", "DF-AI-B", "DF-AI-C"))
    (pc.docs / "DF-AI" / "logs" / "forts-on.txt").write_text("C A B")
    pc.run(5)
    pc.free = 1.2
    got = pc.run(14)
    assert list(got) == ["DF-AI-B"] and 5 <= got["DF-AI-B"] <= 6.5, got
    assert "stays closed" in (pc.docs / "DF-AI-B" / "logs" / "alerts.txt").read_text()
    del pc.g["DF-AI-B"]
    got = pc.run(20)
    assert list(got) == ["DF-AI"], got
    del pc.g["DF-AI"]
    assert pc.run(30) == {} and "Only this one runs" in pc.said[-1], pc.said


@test("nearly nothing left: a minute is enough; two minutes under the mark and back is nothing")
def _():
    config(ON)
    pc = PC()
    pc.run(5)
    pc.free = 1.2
    assert pc.run(2) == {}
    pc.free = 5.0
    assert pc.run(5) == {}
    pc.free = 0.5
    got = pc.run(4)
    assert list(got) == ["DF-AI-F"] and got["DF-AI-F"] <= 2.5, got


@test("never one in a siege, with a gate shut, paused, or while DF saves: it is said, and the first calm stretch does it")
def _():
    config(ON)
    for words in (lambda t: calm(t, ["3 invader(s) on the map (a siege or a raid)"]), lambda t: calm(t, ["the AI's gates are shut"]),
                  lambda t: calm(t, saving=True), lambda t: calm(t, paused=True), lambda t: fs.calm_file().unlink(missing_ok=True)):
        reset()
        config(ON)
        pc = PC(free=0.5)
        assert pc.run(40, words) == {} and len(pc.said) == 1 and "none can be closed now" in pc.said[0], pc.said
        assert list(pc.run(5)) == ["DF-AI-F"]


@test("the least important in a siege: the next one that is calm closes instead")
def _():
    config(ON)
    pc = PC(free=1.2)
    real = fs.read_calm
    turn = {"n": None}
    for n, g in pc.g.items():
        look, due = g.look, g.due
        g.look = lambda look=look, n=n: (turn.update(n=n), look())
        g.due = lambda due=due, n=n: (turn.update(n=n), due())[1]
    fs.read_calm = lambda now=None, path=None: (False, ["a siege"], True) if turn["n"] == "DF-AI-F" else (True, [], False)
    try:
        assert list(pc.run(10)) == ["DF-AI"]
    finally:
        fs.read_calm = real


@test("a close that failed: the claim is given back, this fort is let be for half an hour, another may")
def _():
    config(ON)
    pc = PC(free=1.2)
    got = pc.run(8, who="no")
    assert list(got) == ["DF-AI-F"], "nobody else while that close is under way"
    assert "plays on" in pc.g["DF-AI-F"].done(False) and not M.closing(pc.now)
    pc.run(1)
    assert pc.g["DF-AI-F"].word["may_close"] is False


@test("two keepers at the same moment: one claim")
def _():
    M._write(M.books_dir() / "x.json", {})
    assert M.claim("a", T0) is True and M.claim("b", T0 + 1) is False
    assert M.claim("b", T0 + M.CLOSING_MAX_S + 1) is True, "its keeper is gone"


@test("the measure is written: the book, a row every ten minutes with what may have grown")
def _():
    pc = PC(("DF-AI",))
    logs = pc.docs / "DF-AI" / "logs"
    (logs / "forts" / "x").mkdir(parents=True)
    (logs / "forts" / "x" / "perf.jsonl").write_text(json.dumps({"tick": 5, "units": {"all": 570, "dead": 384}, "lua_mb": [190.0, 262.0], "pop": 99}) + "\n")
    pc.run(35)
    rows = M.rows(logs)
    assert len(rows) in (3, 4) and rows[0]["units"] == 570 and rows[0]["dead"] == 384 and rows[0]["lua_mb"] == 262.0 and rows[0]["free_gb"] == 10.0, rows
    b = M.book(pc.docs / "DF-AI")
    assert M.need(b)[1] is True and b["loads"][0]["hours"] > 1.5 and night_guard.same(b["pid"], b["born"])


@test("the keeper: the overseer stopped, the game saved and closed, no new keeper, no marker for the watchdog, the status says why; put off, it plays on")
def _():
    for saved in ("region1", None):
        reset()
        config(ON)
        now = time.time()
        rv, procs, closed = RV(now - 3600), [], []
        calm(now)
        real = revive.Reviver, M.Guard
        guards = []

        class G(M.Guard):
            def __init__(self, *a):
                super().__init__(*a, pids=lambda: [os.getpid()], size=lambda p: (3.0, 2.0), free=lambda: (1.0, 1.0), folder=TMP / "DF-AI-F")
                self.short_since = self.calm_since = now - 900
                guards.append(self)
        other = {"folder": str(TMP / "DF-AI"), "at": now, "rank": 0, "gb": 3.0, "may_close": False, "calm": True,
                 "pid": os.getpid(), "born": night_guard.born(os.getpid())}          # (a fort counts while its very game runs)
        M._write(M._file(TMP / "DF-AI"), other)
        revive.Reviver, M.Guard = (lambda log, *a, **k: rv), G

        class Proc:
            pid, stdout = None, iter([])

            def __init__(self):
                self.dead = len(procs) > 0

            def poll(self):
                return 0 if self.dead else None

            def kill(self):
                self.dead = True
        slept = []

        def naps(_s):
            slept.append(1)
            assert len(slept) < 5000, "the keeper plays on for ever"
        keeper.FRESH_HOOKS.update(wait_saved=lambda asked: saved, close=lambda r, log: closed.append(r) or True, respawn=lambda argv: 1 / 0)
        keeper.LOG.unlink(missing_ok=True)
        try:
            code = keeper.main(["--revive"], popen=lambda *a, **k: procs.append(Proc()) or procs[-1], sleep=naps, max_runs=2)
        finally:
            revive.Reviver, M.Guard = real
            keeper.FRESH_HOOKS.update(wait_saved=None, close=None, respawn=None)
            keeper.EXTRAS["memory"] = None
        text, status = keeper.LOG.read_text(encoding="utf-8"), keeper.STATUS.read_text(encoding="utf-8")
        assert code == 0 and ("quicksave",) in rv.asked, text
        if saved:
            assert len(procs) == 1 and closed == [rv] and "it stays closed" in text and "ran short" in status, (text, status)
            assert not (LOGS / "keeper-wanted.json").exists() and M.closing(time.time())
            assert "saved and closed" in (LOGS / "alerts.txt").read_text()
            assert fs.others_busy("another", time.time()) == [], "(0.117) nobody waits for a keeper that ended"
        else:
            assert len(procs) == 2 and closed == [] and "it plays on" in text and not M.closing(time.time()), text


@test("(0.117) stopped by hand while it saves to be closed: the claim is given back, the others may close at once")
def _():
    reset()
    config(ON)
    now, done = time.time(), []
    rv = RV(now - 3600)
    keeper.EXTRAS.update(reviver=rv, fresh=fs.FreshStart(lambda x: None, rv, cfg={}, me="x"), memory=type("G", (), {"done": lambda self, c: done.append(c)})())
    real = fs.wait_saved

    def stopped(*a, **k):
        raise keeper.StopAsked()
    fs.wait_saved = stopped
    try:
        for info, want in (({"hours": 1.0, "how": "h", "memory": True}, [False]), ({"hours": 1.0, "how": "h"}, [False])):
            try:
                keeper.do_fresh_start(info)
                raise AssertionError("the stop was lost")
            except keeper.StopAsked:
                assert done == want, done
    finally:
        fs.wait_saved = real
        keeper.EXTRAS.update(memory=None, fresh=None, reviver=None)


@test("on trial and off as shipped; the measure is on and can be named")
def _():
    import switches_off
    from planner_config import PLANNER_CONFIG
    assert "memory_close_on" in switches_off.TRIAL and PLANNER_CONFIG["memory_close_on"] is False and M.close_on() is False
    assert switches_off.ELSEWHERE["memory_check_on"] == "fort_memory" and M.check_on() is True
    config({**ON, "switches_off": ["memory_close_on"]})
    assert M.close_on() is False


if __name__ == "__main__":
    finish()
