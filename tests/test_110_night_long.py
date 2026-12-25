"""(0.110, 1.3, 1.5, 2.11) The night's long run and its crash drills over a made-up game: real processes, a real
port, the real keeper, reviver, pin and saves (tests/night_fakes.py). POSIX only.

    python tests/test_110_night_long.py
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, skip, test as _test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import night_fakes as NF  # noqa: E402

LINUX = sys.platform.startswith("linux")


def test(name):
    """Made-up games are processes read from /proc: anywhere else each test counts as skipped."""
    def wrap(fn):
        def run():
            if not LINUX:
                skip("needs /proc")
            fn()
        run.__module__ = fn.__module__            # (the harness runs only the tests of the file being run)
        return _test(name)(run)
    return wrap


def told(d):
    return (d / "log.txt").read_text()[-2500:]


@test("a long run on a copy: years played, all closed; the fort's autosaves and the source as they were, the run's kept")
def _():
    with NF.Pc() as pc:
        before = pc.saves()
        d = pc.job(years=0.2, until=time.time() + 90, preset="War-hold", config={"switches_off": ["wells_on"]})
        assert pc.start(d).wait(120) == 0, told(d)
        r = pc.result(d)
        assert r["outcome"] == "done" and "0.2 game years" in r["why"] and r["years"] >= 0.2, r
        assert not r["trouble"], r["trouble"]
        assert pc.saves() == before and r["source_untouched"] is True and r["put_back"] == ["autosave 1", "autosave 2", "autosave 3"]
        assert len(r["run_saves"]) == 1 and b"the fort's own" not in (Path(r["run_saves"][0]) / "world.sav").read_bytes(), r["run_saves"]
        assert not (pc.game / "ai-night-aside").exists() and pc.mine() == [], pc.mine()
        log = (Path(r["logs"]) / "overseers.txt").read_text()
        assert '["wells_on"]' in log, log
        assert (Path(r["logs"]) / "health-check.json").is_file() and r["ticks_s"] > 0
        assert not list((pc.fort / "logs").glob("*.json"))


@test("all five crash drills: back in play each time, the torn save passed over, one keeper and one overseer")
def _():
    with NF.Pc() as pc:
        before = pc.saves()
        d = pc.job(until=time.time() + 200, drill=["all"])
        pc.start(d).wait(220)
        r = pc.result(d)
        rows = {x["fault"]: x for x in r["drill"]}
        assert {k: v["outcome"] for k, v in rows.items()} == {k: "pass" for k in
                                                              ("second_keeper", "overseer", "keeper", "game", "torn_save")}, (rows, told(d))
        assert r["why"] == "the drill is over" and r["keepers_started_again"] == 1, r
        log = (Path(r["logs"]) / "unattended.log").read_text()
        assert "left over from a keeper that is gone" in log and "is damaged" in log, log[-3000:]
        assert pc.saves() == before and pc.mine() == [] and not r["trouble"], (r["trouble"], pc.mine())


@test("the runner and everything killed at once (the PC down): taken up again on the same copy, then all put back")
def _():
    with NF.Pc() as pc:
        before = pc.saves()
        d = pc.job(years=0.8, until=time.time() + 100)
        pc.start(d)
        assert pc.wait(lambda: (d / "run.json").is_file() and "first_tick" in (d / "run.json").read_text()), told(d)
        time.sleep(1)
        first = json.loads((d / "run.json").read_text())["first_tick"]
        while pc.mine():
            for pid, _line in pc.mine():
                os.kill(pid, 9)
            time.sleep(0.1)
        assert not list((pc.game / "save").glob("autosave*")) and (pc.game / "ai-night-aside").is_dir()
        assert pc.start(d).wait(120) == 0, told(d)
        r = pc.result(d)
        assert r["outcome"] == "done" and r.get("taken_up_again") and r["years"] >= 0.8, r
        assert json.loads((d / "run.json").read_text())["first_tick"] == first
        assert pc.saves() == before and pc.mine() == [] and not r["trouble"], r["trouble"]


@test("a game that no longer starts: three tries, an alert, the run over; nothing left behind")
def _():
    with NF.Pc() as pc:
        before = pc.saves()
        d = pc.job(until=time.time() + 100)
        p = pc.start(d)
        assert pc.wait(lambda: (d / "run.json").is_file() and "first_tick" in (d / "run.json").read_text()), told(d)
        (pc.game / "broken").write_text("")
        for pid, line in pc.mine():
            if line.rstrip().endswith("df.exe"):
                os.kill(pid, 9)
        assert p.wait(90) == 1, told(d)          # (its end, not result.json: that is written before it ends)
        r = pc.result(d)
        assert r["outcome"] == "broke" and "started 3 times" in r["why"], (r, told(d))
        assert any("nothing more is tried" in x for x in r["alerts"]), r["alerts"]
        assert pc.saves() == before and pc.mine() == [], pc.mine()


@test("asked to stop: saved and closed at once; a second run on the same slot at the same time is void and touches nothing")
def _():
    with NF.Pc() as pc:
        before = pc.saves()
        d = pc.job(until=time.time() + 100)
        p = pc.start(d)
        assert pc.wait(lambda: (d / "run.json").is_file() and "first_tick" in (d / "run.json").read_text()), told(d)
        d2 = pc.job("two", until=time.time() + 100)
        assert pc.start(d2).wait(60) == 2, told(d2)
        assert "already at work" in pc.result(d2)["why"] and p.poll() is None
        (d / "stop").write_text("")
        assert p.wait(60) == 0, told(d)
        r = pc.result(d)
        assert r["why"] == "asked to stop" and r["last_save"] == "autosave 1" and pc.saves() == before, r


@test("a fort's own keeper: played on by its own folder, saved, closed; nothing moved aside")
def _():
    with NF.Pc("DF-AI-X", bench_slot=False) as pc:
        (pc.slot / "logs" / "last-fort.json").write_text(json.dumps({"df_path": str(pc.game), "save_dir": "region4", "fort": "W#7", "world": "W"}))
        (pc.slot / "logs" / "revive-gave-up.json").write_text('{"why": "last week"}')
        d = pc.job(kind="fort", years=0.2, until=time.time() + 90)
        assert pc.start(d).wait(120) == 0, told(d)
        r = pc.result(d)
        assert r["outcome"] == "done" and r["years"] >= 0.2 and not r["trouble"], r
        assert pc.mine() == [] and not (pc.game / "ai-night-aside").exists()
        assert not (pc.slot / "logs" / "keeper-wanted.json").exists(), "stopped in order: the watchdog must not start it"


@test("a planned restart inside a long run: saved, closed, opened again by a new keeper; the run follows it and goes on")
def _():
    with NF.Pc() as pc:
        before = pc.saves()
        d = pc.job(years=0.9, until=time.time() + 150, config={"fresh_start_hours": 0.0012})
        assert pc.start(d).wait(170) == 0, told(d)
        r = pc.result(d)
        log = (Path(r["logs"]) / "unattended.log").read_text()
        assert "this keeper started again after the planned close" in log, log[-3000:]
        assert r["outcome"] == "done" and r["years"] >= 0.9 and r["keepers_started_again"] == 0, r
        assert pc.saves() == before and pc.mine() == [] and not r["trouble"], (r["trouble"], pc.mine())


@test("a real fort whose last save fails is not closed: two tries, its keeper back at work, said loudly")
def _():
    with NF.Pc("DF-AI-X", bench_slot=False) as pc:
        (pc.slot / "logs" / "last-fort.json").write_text(json.dumps({"df_path": str(pc.game), "save_dir": "region4", "fort": "W#7", "world": "W"}))
        (pc.game / "nosave").write_text("")
        d = pc.job(kind="fort", years=0.1, until=time.time() + 90)
        pc.start(d).wait(120)
        r = pc.result(d)
        assert "could not be saved" in r["left_open"] and any("STILL RUNS" in t for t in r["trouble"]), r
        assert any("save and close it by hand" in x for x in r["alerts"]), r["alerts"]
        alive = [x for _p, x in pc.mine()]
        assert any(x.rstrip().endswith("df.exe") for x in alive) and any("keeper.py" in x for x in alive), alive


@test("a copy whose last save fails is closed all the same")
def _():
    with NF.Pc() as pc:
        (pc.game / "nosave").write_text("")
        before = pc.saves()
        d = pc.job(years=0.1, until=time.time() + 90)
        assert pc.start(d).wait(120) == 0, told(d)
        assert "left_open" not in pc.result(d) and pc.mine() == [] and pc.saves() == before


@test("a marker left by a dead keeper whose number is another program's by now: never taken for the keeper, never killed")
def _():
    import subprocess
    with NF.Pc() as pc:
        other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(100)"])
        try:
            sys.path.insert(0, str(pc.slot / "brain"))
            import night_guard
            import night_long
            for name in ("keeper-wanted.json", "overseer-child.json"):
                for born in ({}, {"born": 1}):
                    (pc.dir / name).write_text(json.dumps({"pid": other.pid, **born}))
                    s = night_long.Common()
                    s.rundir, s.info = pc.dir, {}
                    assert s.keeper_pid() is None and s.overseer_pid() is None
                    s.stop_keeper("the end")
                    assert other.poll() is None
            assert night_guard.same(other.pid, night_guard.born(other.pid))
        finally:
            other.kill()
            other.wait()


@test("a job's own switches_off holds for its drills (void, nothing struck); night_guard_on can't be switched off in a run")
def _():
    with NF.Pc() as pc:
        d = pc.job(until=time.time() + 60, drill=["all"], config={"switches_off": ["crash_drill_on"]})
        assert pc.start(d).wait(60) == 2, told(d)
        r = pc.result(d)
        assert r["drill"] == [] and "crash_drill_on is off" in r["why"] and "Drill:" not in (d / "log.txt").read_text(), r
        d = pc.job("two", until=time.time() + 60, config={"switches_off": ["night_guard_on"]})
        assert pc.start(d).wait(60) == 2 and "night_guard_on can't be off" in pc.result(d)["why"]


def play(what, tmp, **job):
    """A Long over a slot that does nothing but `what`."""
    import night_long as NL

    class S(NL.FortRun):
        def __init__(self):
            self.rundir, self.info, self.again, self.exe, self.n = Path(tmp), {}, None, "df", 0
            self.proc, self.proc_keeper = object(), None

        def ticks(self):
            self.n += 1
            return self.n * 100, 5.0                 # (each cycle's time long past: the clock was set back)
        begin = stop_keeper = start_keeper = check = saves_after = lambda self, *a: None
        keeper_pid = lambda self: 1                  # noqa: E731
        deaths = lambda self, since: 0               # noqa: E731

        def save_or_keep(self):
            self.info["game_closed"] = True
        close = save_or_keep
    for k, v in what.items():
        setattr(S, k, v)
    NL.POLL_S = 0.01
    return NL.Long(S(), {"kind": "fort", "years": 0.001, **job}, Path(tmp))


@_test("no result better than what happened: a failed close, a failing drill, a hang; a clock set back hides no cycle; a silent DFHack is a fort to be saved")
def _():
    import tempfile
    import night_long as NL

    def bad(self, *_a):
        raise RuntimeError("no")
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "run.json").write_text("{}")
        r = play({}, tmp).run()
        assert r["outcome"] == "done" and "game years played" in r["why"] and r["ticks_s"] > 0, r
        for step in ("close", "saves_after", "stop_keeper"):
            r = play({step: bad}, tmp).run()
            assert r["outcome"] == "broke" and "failed" in r["why"] and r["trouble"], (step, r)
        assert play({"check": bad}, tmp).run()["outcome"] == "done"
        x = play({}, tmp)

        class D:
            finished, rows = True, [{"fault": "game", "outcome": "fail"}, {"fault": "keeper", "outcome": "pass"}]
        x.drill = D()
        assert x.over() == ("fail", "the drill is over: game fail")
        D.rows = [{"fault": "game", "outcome": "pass"}]
        assert x.over() == ("done", "the drill is over")
        for word, want in (("no sign of life for 80 minutes", "broke"), ("the night is over", "done"), ("", "done")):
            (Path(tmp) / "stop").write_text(word)
            assert x.over()[0] == want
        s = x.s
        for probe, pids, want in (("down", [5], True), ("unknown", None, True), ("title", [5], False), ("down", [], False), ("world", [5], True)):
            s.pids, s.rv = (lambda p=pids: p), type("R", (), {"probe": lambda self, p=probe: p})()
            assert NL.Common.loaded(s) is want, (probe, pids)


if __name__ == "__main__":
    finish()
