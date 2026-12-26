"""(0.110, 1.3) The night queue: its plan and what stands in the way, its clock, its memory, jobs that hang, die or
refuse, a night that broke off, whose game may be closed. With a made-up clock and made-up jobs (everywhere), and
once whole, with real processes over the made-up game of tests/night_fakes.py (Linux).

    python tests/test_110_night_queue.py
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, make_test, skip  # noqa: E402

sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "brain")]
import night_guard  # noqa: E402
import night_queue as Q  # noqa: E402
import night_saves  # noqa: E402

LINUX = sys.platform.startswith("linux")
test = make_test()
T0 = datetime(2026, 1, 5, 22, 0).timestamp()          # (past: a folder made now counts as made during the job)
KILLED: list = []


class Proc:
    """A made-up job: `plan` says how long it lives and what it leaves."""
    n = 990000

    def __init__(self, pc, cmd, plan):
        Proc.n += 1
        self.pid, self.pc, self.cmd, self.code = Proc.n, pc, cmd, None
        self.kind = next((k for k in ("gauntlet", "ground", "batch", "run", "end") if k in cmd), "command")
        self.folder = Path(cmd[-1]) if self.kind in ("run", "end") else Path(cmd[cmd.index("--out") + 1]).parent if "--out" in cmd else \
            Path(cmd[cmd.index("--out-dir") + 1]) if "--out-dir" in cmd else pc.tmp
        self.ends, self.result, self.exit, self.hears = plan.get("ends"), plan.get("result"), plan.get("exit", 0), plan.get("hears", True)
        self.pulse, self.slow = plan.get("pulse", True), plan.get("slow", 60)
        self.began, self.asked = pc.now, None
        if plan.get("game"):
            pc.games.append(self.pid + 5000)
        self.leaves = plan.get("leaves", False)
        pc.touch(self.folder / "log.txt")                   # (opened by the queue just now: by the made-up clock)

    def poll(self):
        if self.code is not None:
            return self.code
        t = self.pc.now
        if self.pulse:
            self.pc.touch(self.folder / "log.txt")
        if self.hears and self.asked is None and (self.folder / "stop").exists():
            self.asked = t
        if self.ends is not None and t - self.began >= self.ends or self.asked is not None and t - self.asked >= self.slow:
            self.end(self.exit)
        return self.code

    def end(self, code):
        self.code = code
        if self.result is not None:
            (self.folder / ("result.json" if self.kind in ("run", "end") else "bench.json")).write_text(json.dumps(self.result))
        if not self.leaves and self.pid + 5000 in self.pc.games:
            self.pc.games.remove(self.pid + 5000)

    def wait(self, _s=None):
        return self.code


class Pc:
    """One or more slots, a clock that `sleep` moves, games that are numbers."""

    def __init__(self, tmp, slots=1):
        self.tmp, self.now, self.games, self.procs, self.plans, self.gb = Path(tmp), T0, [], [], [], 50.0
        self.slots = []
        for i in range(slots):
            slot, game = self.tmp / f"slot{i}", self.tmp / f"game{i}"
            (slot / "logs").mkdir(parents=True)
            (game / "save" / "region1").mkdir(parents=True)
            (game / "save" / "region1" / "world.sav").write_bytes(b"x" * 100)
            (slot / "brain").mkdir()
            for n in ("night_long.py", "scenario_bench.py", "scenario_long.py"):
                shutil.copy(ROOT / "brain" / n, slot / "brain" / n)
            text = (slot / "brain" / "scenario_long.py").read_text(encoding="utf-8")
            (slot / "brain" / "scenario_long.py").write_text(re.sub(r'(_on": )False', r"\1True", text), encoding="utf-8")
            (slot / "config.json").write_text(json.dumps({"df_launch": str(game / "df.exe"), "dfhack_port": 5101 + i}))
            (game / "prefs").mkdir()
            (game / "prefs" / "portable.txt").touch()          # (0.117: the check asks for both)
            self.slots.append({"name": "CDEF"[i], "slot_dir": str(slot), "game_dir": str(game), "save": "region1", "jobs": []})
        self.dir = self.tmp / "night"
        self.dir.mkdir()
        self.state = self.tmp / "state" / "night.json"
        self.state.parent.mkdir()

    def touch(self, p):
        if p.parent.is_dir():
            p.touch()
            os.utime(p, (self.now, self.now))

    def popen(self, cmd, **_k):
        p = Proc(self, [str(x) for x in cmd], self.plans.pop(0) if self.plans else {"ends": 60, "result": {"outcome": "done", "why": "ok"}})
        self.procs.append(p)
        return p

    def plan(self, **more):
        return {"hours": 8, "out": str(self.tmp / "out"), "slots": self.slots, "stagger_s": 120, **more}

    def night(self, hours=8, slots=None, stopping=None, until=None, **more):
        pc = self

        class N(Q.Night):
            games = staticmethod(lambda spec: list(pc.games))
            kill = staticmethod(lambda pid: pc.kill(pid))
            kill_one = staticmethod(lambda pid: pc.kill(pid, one=True))
            alive = staticmethod(lambda job: any(p.pid == job["pid"] and p.poll() is None for p in pc.procs))

            def morning(self):
                pass
        n = N(self.plan(**more), until or self.now + hours * 3600, self.dir, self.state, slots, self.now, clock=lambda: self.now, sleep=self.sleep,
              popen=self.popen, memory=lambda: self.gb, stopping=stopping)
        for s in n.slots:
            type(s).watched_real = True
        return n

    each = None

    def sleep(self, s):
        self.now += s
        if self.each:
            self.each()
        assert self.now < T0 + 3 * 86400, "the night never ends"

    def kill(self, pid, one=False):
        KILLED.append((pid, one))
        if pid in self.games:
            self.games.remove(pid)
        for p in self.procs:
            if p.pid == pid:
                p.code = -9
        return True


def long(**k):
    return {"kind": "long", "years": 2, **k}


def rows(pc):
    return json.loads((pc.dir / "summary.json").read_text())["rows"]


def with_pc(slots=1):
    def deco(fn):
        def run():
            KILLED.clear()
            same, born = night_guard.same, night_guard.born
            night_guard.born = lambda pid: 7 if isinstance(pid, int) else None
            with tempfile.TemporaryDirectory() as tmp:
                pc = Pc(tmp, slots)
                night_guard.same = lambda pid, was: was == 7 and (pid in pc.games or any(p.pid == pid and p.code is None for p in pc.procs))
                try:
                    fn(pc)
                finally:
                    night_guard.same, night_guard.born = same, born
        run.__module__ = fn.__module__
        return run
    return deco


# --- the plan --------------------------------------------------------------------------------

@test("the clock: hours, a time of day (tomorrow's when it is past), a date; nonsense, both, neither, the past are refused")
def _():
    at = datetime(2026, 12, 25, 23, 30).timestamp()
    assert Q.end_time({"hours": 8}, at) == at + 8 * 3600
    assert Q.end_time({"until": "07:30"}, at) == datetime(2026, 12, 26, 7, 30).timestamp()
    assert Q.end_time({"until": "23:45"}, at) == at + 900
    assert Q.end_time({"until": "2026-12-26T09:00"}, at) == datetime(2026, 12, 26, 9).timestamp()
    for bad in ({}, {"hours": 8, "until": "07:30"}, {"hours": 0}, {"hours": True}, {"hours": 200}, {"until": "25:00"}, {"until": "x"},
                {"until": "2026-12-25T10:00"}):
        try:
            Q.end_time(bad, at)
        except ValueError:
            continue
        raise AssertionError(bad)


@test("the plan's faults are all told before anything starts: folders, saves, kinds, scenarios, switched-off benches, tokens")
@with_pc(2)
def _(pc):
    a, b = pc.slots
    a["jobs"] = [long(), {"kind": "batch", "scenarios": ["goblins"]}, {"kind": "gauntlet"}, {"kind": "ground", "args": ["--armies", 2]}]
    b["jobs"] = [{"kind": "command", "command": ["{python}", "x.py"]}, {"kind": "drill"}]
    assert Q.check_plan(pc.plan()) == [], Q.check_plan(pc.plan())

    def one(job, **slot):
        p = pc.plan()
        p["slots"] = [{**a, "jobs": [job], **slot}]
        return "; ".join(Q.check_plan(p))
    for job, word in ((long(save="none"), "no save at"), ({"kind": "dance"}, "kind must be"), (long(years=0), "years must be"),
                      (long(config={"ruler_mode": "live"}), "spends no tokens"), (long(config={"df_launch": "x"}), "config takes only"),
                      (long(config={"switches_off": ["night_guard_on"]}), "can't be off"),
                      ({"kind": "batch", "scenarios": ["no_such"]}, "no_such"), ({"kind": "batch", "scenarios": ["ruler_live"]}, "ruler_live"),
                      ({"kind": "batch", "scenarios": []}, "needs scenarios"), ({"kind": "command"}, "a list of words"),
                      ({"kind": "gauntlet", "args": ["--spend-tokens"]}, "spends no tokens"), (long(save="point:x"), 'no "store"'),
                      ({"kind": "fort", "config": {"switches_off": []}, "drill": ["all"]}, "never drilled")):
        assert word in one(job), (job, one(job))
    assert "not in" in one(long(), game_dir=b["game_dir"]) and "needs slot_dir" in one(long(), slot_dir=None)
    p = pc.plan()
    p["slots"] = [a, {**a, "name": "D"}]
    assert "the same folder or game" in "; ".join(Q.check_plan(p))
    sl = Path(a["slot_dir"]) / "brain" / "scenario_long.py"
    sl.write_text(sl.read_text(encoding="utf-8").replace('"gauntlet_on": True', '"gauntlet_on": False'), encoding="utf-8")
    assert "gauntlet_on is off" in one({"kind": "gauntlet"})
    (Path(a["slot_dir"]) / "config.json").write_text(json.dumps({"df_launch": str(Path(a["game_dir"]) / "df.exe"), "switches_off": ["siege_ground_on"]}))
    assert "siege_ground_on is off" in one({"kind": "ground"})


@test("the example plan in docs/night-queue.md and docs/night-plan-example.json is a plan (but for its folders)")
def _():
    p = json.loads((ROOT / "docs" / "night-plan-example.json").read_text(encoding="utf-8"))
    wrong = Q.check_plan(p)
    assert wrong and all("no config.json" in w for w in wrong), wrong
    assert {j["kind"] for s in p["slots"] for j in s["jobs"]} <= set(Q.KINDS)
    assert "night-plan-example.json" in (ROOT / "docs" / "night-queue.md").read_text(encoding="utf-8")


@test("the bench's commands as the queue writes them are taken by the bench's own arguments; tools/morning.py's too")
@with_pc()
def _(pc):
    import scenario_bench
    import scenario_long
    pc.slots[0]["jobs"] = [{"kind": "gauntlet", "args": ["--dangers", "goblins"]}, {"kind": "ground", "args": ["--armies", 2]},
                           {"kind": "batch", "scenarios": ["goblins", "mood"], "days": 3}]
    pc.plans = [{"ends": 60, "result": {"outcome": "pass", "reasons": [], "ended": "x"}}] * 2 + [{"ends": 60}]
    pc.night().run()
    g, r, b = (p.cmd for p in pc.procs)
    a = scenario_long.parser("gauntlet").parse_args(g[4:])
    assert a.dangers == ["goblins"] and a.out.endswith("bench.json") and 400 < a.minutes < 480 and a.save == "region1", a
    assert scenario_long.parser("ground").parse_args(r[4:]).armies == 2
    assert scenario_long.main([g[3], *g[4:], "--dry-run", "pass"], scenario_bench) in (0, 1, 2, 3)      # (the whole line taken; off: 3)
    seen, old = [], scenario_bench.one_slot
    scenario_bench.one_slot = lambda a, names, popen: seen.append((a, names)) or 0
    try:
        assert scenario_bench.main(b[3:]) == 0
    finally:
        scenario_bench.one_slot = old
    assert seen[0][1] == ["goblins", "mood"] and seen[0][0].days == 3 and seen[0][0].out_dir == str(pc.dir / "C-3-batch")
    cmds, run = [], subprocess.run
    logs = pc.tmp / "logs"
    logs.mkdir()
    n = pc.night()
    n.slots[0].d["rows"] = [{"logs": [str(logs)]}]
    subprocess.run = lambda cmd, **k: cmds.append(cmd) or run([sys.executable, "-c", "pass"])
    try:
        Q.Night.morning(n)
    finally:
        subprocess.run = run
    r = run([str(x) for x in cmds[0]], capture_output=True, text=True, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert r.returncode == 0 and "0 forts" in r.stdout and "3 jobs" in r.stdout, (r.stdout, r.stderr)      # (0.117: no fort, but the jobs are told)


@test("in the way: a game, a keeper, a bench, a suite, an unreadable PC, little memory, a full disk; not this queue's own launcher")
@with_pc(2)
def _(pc):
    me = os.getpid()
    own = [(me, "python.exe", "python night_queue.py run p.json"), (os.getppid(), "powershell.exe", "x"), (5, "py.exe", "py night_queue.py run p.json")]
    assert Q.busy(own) == []
    for row, word in (((9, "Dwarf Fortress.exe", ""), "a game runs"), ((9, "python.exe", r"python C:\x\brain\keeper.py --revive"), "keeper.py"),
                      ((9, "python.exe", "python tests/run_all.py"), "run_all.py"), ((9, "python.exe", "python night_queue.py run other.json"), "night_queue.py"),
                      ((9, "pythonw.exe", "scenario_bench.py batch"), "scenario_bench.py")):
        assert word in "; ".join(Q.busy([*own, row])), row
    assert Q.busy([*own, (9, "python.exe", "python -m http.server"), (10, "notepad.exe", "keeper.py")]) == []
    assert "can't be told" in Q.busy(None)[0]
    plan, free = pc.plan(), night_guard.free_gb
    try:
        night_guard.free_gb = lambda p: 100
        assert Q.in_the_way(plan, own, 12.1) == [] and "2 games need 12" in Q.in_the_way(plan, own, 11.9)[0]
        assert "can't be told" in Q.in_the_way(plan, own, None)[0]
        night_guard.free_gb = lambda p: 4
        assert "only 4.0 GB free" in Q.in_the_way(plan, own, 50)[0]
    finally:
        night_guard.free_gb = free
    assert Q.processes() is not None or os.name == "nt"


# --- the night ----------------------------------------------------------------------------------

@test("jobs one after another, slots side by side and staggered; every job told in summary.md; nothing killed")
@with_pc(2)
def _(pc):
    a, b = pc.slots
    a["jobs"], b["jobs"] = [long(), long()], [long()]
    pc.plans = [{"ends": 3600, "result": {"outcome": "done", "why": "2 game years played", "years": 2.0, "deaths": 3}},
                {"ends": 1800, "result": {"outcome": "done", "why": "x", "years": 1}}, {"ends": 60, "result": {"outcome": "void", "why": "y"}}]
    assert pc.night().run() == 0
    assert [p.folder.name for p in pc.procs] == ["C-1-long", "D-1-long", "C-2-long"]
    assert pc.procs[1].began - pc.procs[0].began >= 120 and pc.procs[2].began >= T0 + 3600
    r = rows(pc)
    assert [(x["slot"], x["job"], x["outcome"]) for x in r if x["slot"] == "C"] == [("C", 1, "done"), ("C", 2, "void")] and len(r) == 3
    assert "3.0 game years" in (pc.dir / "summary.md").read_text(encoding="utf-8") and KILLED == []
    assert json.loads(pc.state.read_text())["phase"] == "done"
    job = json.loads((pc.dir / "C-1-long" / "job.json").read_text())
    assert job["until"] == T0 + 8 * 3600 - Q.END_BEFORE_S and job["save"] == "region1" and job["years"] == 2


@test("the night's end: a long run is asked to stop, waited for as long as two saves take; what is left is told as not run")
@with_pc()
def _(pc):
    pc.slots[0]["jobs"] = [long(), long()]
    pc.plans = [{"slow": 2000, "result": {"outcome": "done", "why": "asked to stop"}}]
    pc.night(hours=2).run()
    r = rows(pc)
    assert r[0]["outcome"] == "done" and r[1]["outcome"] == "not run" and "no time" in r[1]["why"] and KILLED == [], (r, KILLED)
    assert T0 + 2 * 3600 + 2000 <= pc.now < T0 + 2 * 3600 + 2300


@test("a job that hangs: asked, then ended with what it left running, and the next one starts; one that only the PC's sleep made quiet is left")
@with_pc()
def _(pc):
    pc.slots[0]["jobs"] = [long(), long()]
    pc.plans = [{"pulse": False, "hears": False, "game": True}, {"ends": 60, "result": {"outcome": "done", "why": "ok"}}]
    pc.night().run()
    hung = pc.procs[0]
    r = rows(pc)
    assert r[0]["outcome"] == "broke" and "no sign of life for 75 minutes" in r[0]["why"] and r[1]["outcome"] == "done", r
    assert KILLED == [(hung.pid, False), (hung.pid + 5000, False)] and pc.procs[1].began - T0 > 75 * 60 + Q.GRACE_LONG_S
    KILLED.clear()
    pc.procs.clear()
    pc.plans = [{"ends": 9000, "pulse": False, "result": {"outcome": "done", "why": "ok"}}] * 2
    slept = []

    def nap():
        if pc.now > start + 600 and not slept:
            slept.append(1)
            pc.now += 5000
    start, pc.each = pc.now, nap
    pc.night().run()
    assert all(x["outcome"] == "done" for x in rows(pc)) and KILLED == [], (rows(pc), KILLED)


@test("little memory: the job waits, is said once, and starts when there is some")
@with_pc()
def _(pc):
    pc.slots[0]["jobs"] = [long()]
    pc.gb = 6.9

    def later():
        if pc.now > T0 + 1000:
            pc.gb = 7.1
    pc.each = later
    pc.night().run()
    assert T0 + 1000 < pc.procs[0].began < T0 + 1000 + 2 * Q.MEMORY_AGAIN_S and rows(pc)[0]["outcome"] == "done"


@test("the owner's own game in a slot is never touched: running before the job, or opened so that the job refuses")
@with_pc()
def _(pc):
    pc.slots[0]["jobs"] = [long(), long()]
    pc.games.append(77)
    pc.night().run()
    assert pc.procs == [] and all("did not start it: left alone" in x["why"] for x in rows(pc)) and KILLED == []
    pc.games.clear()

    def owner():                                            # (opened in the moment between the queue's look and the runner's)
        if pc.procs and 77 not in pc.games:
            pc.games.append(77)
    pc.each = owner
    pc.plans = [{"ends": 5, "exit": 2, "result": {"outcome": "void", "why": "the slot's game is already running"}}]
    pc.night().run()
    assert rows(pc)[0]["outcome"] == "void" and KILLED == [] and pc.games == [77] and len(pc.procs) == 1


@test("a copy's runner that dies: its keeper ended before its marker goes, its game closed; what can't be ended holds the slot, the saves stay aside")
@with_pc()
def _(pc):
    pc.slots[0]["jobs"] = [long(), long()]
    logs = pc.tmp / "slot0" / "logs" / "scenario-runs" / "r1"
    (logs / "forts").mkdir(parents=True)

    def runs():
        for p in pc.procs:
            if p.code is None and not (p.folder / "run.json").exists():
                (p.folder / "run.json").write_text(json.dumps({"run_id": "r1", "logs": str(logs)}))
                (logs / "keeper-wanted.json").write_text(json.dumps({"pid": 4444, "born": 7}))
                pc.games.append(4444)                       # (a number that lives; the keeper)
    pc.each = runs
    pc.plans = [{"ends": 600, "exit": -11, "game": True, "leaves": True}, {"ends": 600, "exit": -11}]
    pc.night().run()
    r = rows(pc)
    assert (4444, False) in KILLED and (pc.procs[0].pid + 5000, False) in KILLED and not (logs / "keeper-wanted.json").exists(), KILLED
    assert r[0]["outcome"] == "broke" and "-11" in r[0]["why"] and len(pc.procs) == 2, r
    pc.procs.clear()
    KILLED.clear()
    pc.games.clear()
    shutil.rmtree(pc.dir)
    pc.dir.mkdir()
    night_saves.aside(pc.slots[0]["game_dir"], "r1")
    pc.each = lambda: (night_saves.aside(pc.slots[0]["game_dir"], "r1"), runs())
    pc.kill = lambda pid, one=False: KILLED.append((pid, one)) and False
    pc.plans = [{"ends": 600, "exit": -11}]
    pc.night().run()
    r = rows(pc)
    assert len(pc.procs) == 1 and "could not be ended" in r[1]["why"] and r[1]["outcome"] == "not run", r
    assert (logs / "keeper-wanted.json").exists() and night_saves.pending(pc.slots[0]["game_dir"])


@test("a real fort is never ended by force: a dead or hanging runner's fort is saved and closed by another; can't it be, it is left and the slot rests")
@with_pc()
def _(pc):
    pc.slots[0]["jobs"] = [{"kind": "fort", "years": 2}, long()]
    pc.plans = [{"ends": 600, "exit": -9, "game": True, "leaves": True}, {"ends": 300, "result": {"outcome": "broke", "why": "ended in order", "game_closed": True}}]
    old = pc.popen

    def popen(cmd, **k):
        p = old(cmd, **k)
        if "end" in p.cmd:
            pc.games.clear()                                # (the one that ends it in order closes the game)
        return p
    pc.popen = popen
    pc.night().run()
    assert [p.cmd[-2] for p in pc.procs] == ["run", "end", "run"] and KILLED == [], ([p.cmd for p in pc.procs], KILLED)
    assert [x["outcome"] for x in rows(pc)] == ["broke", "done"]
    pc.popen = old
    pc.procs.clear()
    pc.plans = [{"hears": False, "pulse": False, "game": True}, {"ends": 300, "exit": 1}]
    pc.night().run()
    game = pc.procs[0].pid + 5000
    r = rows(pc)
    assert KILLED == [(pc.procs[0].pid, True)] and pc.games == [game] and len(pc.procs) == 2, (KILLED, pc.games)
    assert r[1]["outcome"] == "not run" and "save and close it by hand" in r[1]["why"], r
    KILLED.clear()
    pc.games.clear()
    pc.procs.clear()
    pc.plans = [{"ends": 300, "game": True, "leaves": True, "result": {"outcome": "done", "why": "x", "left_open": "it could not be saved"}}]
    pc.night().run()
    assert KILLED == [] and len(pc.games) == 1 and "could not be saved" in rows(pc)[1]["why"]


def broken_off(pc, **job):
    """The state file of a queue that died with a job of slot C at work."""
    n = pc.night()
    n.slots[0].step(pc.now)
    n.slots[0].proc = None
    d = json.loads(pc.state.read_text())
    d["slots"]["C"]["job"].update(job)
    return d


@test("a night taken up again: a job that lives is watched on; a dead one goes on on its own copy, whose saves stay aside; one that ended is told")
@with_pc()
def _(pc):
    pc.slots[0]["jobs"] = [long()]
    pc.plans = [{"ends": 3000, "result": {"outcome": "done", "why": "ok"}}]
    d = broken_off(pc)
    n = pc.night(slots=d["slots"])
    n.take_up()
    n.run()
    assert len(pc.procs) == 1 and rows(pc)[0]["outcome"] == "done" and KILLED == []
    game = pc.slots[0]["game_dir"]
    (Path(game) / "save" / "autosave 1").mkdir()
    pc.procs.clear()
    pc.plans = [{"game": True, "leaves": True}]
    d = broken_off(pc)
    d["slots"]["C"]["job"]["games"] = [[pc.procs[0].pid + 5000, 7]]
    pc.procs[0].code = -9
    (pc.procs[0].folder / "run.json").write_text(json.dumps({"run_id": "r1", "logs": str(pc.tmp / "none")}))
    night_saves.aside(game, "r1")
    n = pc.night(slots=d["slots"])
    n.take_up()
    assert KILLED == [(pc.procs[0].pid + 5000, False)], "the very game it had seen"
    assert [b.name for b in night_saves.pending(game)] == ["r1"], "the run's own saves are what it goes on from"
    assert len(pc.procs) == 2 and pc.procs[1].cmd[-2] == "run" and n.slots[0].d["job"]["again"] is True
    KILLED.clear()
    n.run()
    assert rows(pc)[0]["outcome"] == "done" and not night_saves.pending(game) and (Path(game) / "save" / "autosave 1").is_dir()


@test("taken up after the owner has opened the game again: it is not the night's, so it is left, and so are the saves aside")
@with_pc()
def _(pc):
    pc.slots[0]["jobs"] = [long(), long()]
    d = broken_off(pc)
    pc.procs[0].code = -9
    night_saves.aside(pc.slots[0]["game_dir"], "r1")
    pc.games.append(77)
    n = pc.night(slots=d["slots"])
    n.take_up()
    n.run()
    r = rows(pc)
    assert KILLED == [] and len(pc.procs) == 1 and r[1]["outcome"] == "not run" and "still aside" in r[1]["why"], r
    assert night_saves.pending(pc.slots[0]["game_dir"])


@test("resume: a stop asked meanwhile holds, so does one the old queue had heard, and the switch off: nothing new starts, the night ends")
@with_pc()
def _(pc):
    pc.slots[0]["jobs"] = [long(), long()]
    seen, old, on = [], Q.Night, night_guard.on

    class N(old):
        def take_up(self):
            seen.append(self.stopping)

        def run(self):
            return 0
    try:
        for ask, stopping, switch, word in ((True, None, True, "asked to stop"), (False, "stopped by hand", True, "by hand"),
                                            (False, None, False, "switched off"), (False, None, True, None)):
            d = broken_off(pc)
            d["stopping"] = stopping
            Q.write_json(pc.state, d)
            if ask:
                pc.state.with_name("night-stop").write_text("x")
            Q.Night, night_guard.on = N, lambda name: switch
            assert Q.cmd_resume(pc.state) == 0 and not pc.state.with_name("night-stop").exists()
            assert (word in seen[-1]) if word else seen[-1] is None, (word, seen)
            Q.Night, night_guard.on = old, on
        pc.procs.clear()
        d = broken_off(pc)
        pc.procs[0].code = -9
        n = pc.night(slots=d["slots"], stopping="the night queue was switched off")
        n.take_up()
        n.run()
        assert len(pc.procs) == 1 and json.loads(pc.state.read_text())["phase"] == "done", "the watchdog looks after the forts again"
        assert [x["outcome"] for x in rows(pc)] == ["broke", "not run"]
    finally:
        Q.Night, night_guard.on, Q.LOG[0] = old, on, None


@test("a bench run that dies half way is 'broke', not the 'void: still running' it had written; a stop reaches a bench by a file it looks for")
@with_pc()
def _(pc):
    pc.slots[0]["jobs"] = [{"kind": "gauntlet"}, {"kind": "gauntlet"}]
    pc.plans = [{"ends": 600, "exit": -9, "result": {"outcome": "void", "reasons": ["still running"], "parts": [1, 2]}}, {"pulse": True, "hears": False}]
    run = pc.tmp / "slot0" / "logs" / "scenario-runs" / "scn-1"

    def go():
        if len(pc.procs) == 2 and not run.exists():
            run.mkdir(parents=True)
            os.utime(run, (pc.now, pc.now))
        if len(pc.procs) == 2 and (run / "stop-run").exists() and pc.procs[1].code is None:
            pc.procs[1].result = {"outcome": "void", "reasons": ["broke off: stopped by hand"], "ended": "x"}
            pc.procs[1].end(2)
    pc.each = go
    pc.night(hours=2, until=T0 + 7200).run()
    r = rows(pc)
    assert r[0]["outcome"] == "broke" and "parts played: 2" in r[0]["why"], r[0]
    assert "stopped by hand" in r[1]["why"] and (pc.procs[1].pid, False) not in KILLED, (r[1], KILLED)
    import scenario_bench as SB

    class S:
        rundir = run

        def ai_alive(self):
            return True
    p = SB.Play(S(), "goblins")
    try:
        p.facts()
        raise AssertionError("played on")
    except KeyboardInterrupt:
        pass


@test("a batch taken up again plays only what was not told yet")
@with_pc()
def _(pc):
    pc.slots[0]["jobs"] = [{"kind": "batch", "scenarios": ["goblins", "mood"]}]
    d = broken_off(pc)
    pc.procs[0].code = -9
    out = pc.procs[0].folder / "20261225-220000-batch"
    out.mkdir()
    (out / "batch.json").write_text(json.dumps({"runs": [{"scenario": "goblins", "outcome": "pass"}]}))
    n = pc.night(slots=d["slots"])
    row = n.slots[0].row(n.slots[0].d["job"], 1)
    assert row["outcome"] == "broke" and "never told of: mood" in row["why"], row
    n.take_up()
    c = pc.procs[1].cmd
    assert c[c.index("--scenarios") + 1:c.index("--slot-dir")] == ["mood"], c
    n.run()


@test("a look at the processes that fails is tried again; a summary that can't be written, or a state that can't be read, still ends the night")
@with_pc()
def _(pc):
    pc.slots[0]["jobs"] = [long()]
    n, looks = pc.night(), []
    ask, kept = pc.state.with_name("night-stop"), []
    real_unlink = Path.unlink

    def held(self, *a, **k):                                 # (the stop file still open in the one that wrote it)
        if self.name == "night-stop" and not kept:
            kept.append(1)
            raise PermissionError(32, "in use")
        return real_unlink(self, *a, **k)
    pc.each = lambda: pc.now > T0 + 200 and pc.procs and not kept and ask.write_text("x")
    Path.unlink = held
    n.games = lambda spec: None if len(looks) < 3 and not looks.append(1) else []
    old = Q.summary_text
    Q.summary_text = lambda d: 1 / 0
    try:
        assert n.run() == 0
    finally:
        Q.summary_text, Path.unlink = old, real_unlink
    assert kept and n.stopping and not ask.exists() and len(pc.procs) == 1 and pc.procs[0].began >= T0 + 180 and json.loads(pc.state.read_text())["phase"] == "done"
    Q.write_json(pc.state, {"phase": "running", "dir": str(pc.dir)})
    try:
        assert Q.cmd_resume(pc.state) == 1 and json.loads(pc.state.read_text())["phase"] == "broken"
    finally:
        Q.LOG[0] = None


# --- whole, over the made-up game --------------------------------------------------------------------

def real(name, *made):
    def wrap(fn):
        def run():
            if not LINUX:
                skip("needs /proc")
            import night_fakes as NF
            with NF.Pc(*made) as pc:
                fn(pc)
        run.__module__ = fn.__module__
        return test(name)(run)
    return wrap


def queue(pc, *args):
    """The queue itself, its waits shortened."""
    f = pc.slot / "tools" / "night_queue.py"
    if not f.exists():
        f.parent.mkdir()
        shutil.copy(ROOT / "tools" / "morning.py", f.parent)
        text = (ROOT / "tools" / "night_queue.py").read_text(encoding="utf-8")
        for a, b in ((r"^POLL_S = 10\.0", "POLL_S = 0.3"), (r"^END_BEFORE_S = 900", "END_BEFORE_S = 2"), (r"^SHORT_S = 600", "SHORT_S = 5"),
                     (r"^GAMES_AGAIN_S = 120", "GAMES_AGAIN_S = 0.5"), (r"now \+ 30", "now + 0.5"), (r"^BUSY = .*", 'BUSY = re.compile("no such")')):
            text, n = re.subn(a, b, text, flags=re.M)
            assert n, a
        f.write_text(text, encoding="utf-8")
    plan = pc.dir / "plan.json"
    log = (pc.dir / "queue.txt").open("a")
    return subprocess.Popen([sys.executable, "-u", str(f), *args, *([str(plan)] if args[0] in ("run", "check") else [])], env=pc.env, stdout=log, stderr=log,
                            stdin=subprocess.DEVNULL, start_new_session=True)


def write_plan(pc, *jobs, hours=0.1):
    (pc.dir / "plan.json").write_text(json.dumps({"hours": hours, "out": str(pc.dir / "out"), "stagger_s": 0, "memory_gb_per_game": 0.1, "memory_reserve_gb": 0.1,
                                                  "slots": [{"name": "T", "slot_dir": str(pc.slot), "game_dir": str(pc.game), "save": "region4", "jobs": list(jobs)}]}))


def text_of(pc):
    return (pc.dir / "queue.txt").read_text()[-3500:]


@real("the queue whole: two long runs one after another on one start, all closed, the saves as they were, the summary written")
def _(pc):
    before = pc.saves()
    write_plan(pc, {"kind": "long", "years": 0.1}, {"kind": "long", "years": 0.1, "preset": "War-hold"})
    assert queue(pc, "run").wait(200) == 0, text_of(pc)
    d = json.loads(next((pc.dir / "out").glob("*/summary.json")).read_text())
    assert [r["outcome"] for r in d["rows"]] == ["done", "done"] and all(r["years"] >= 0.1 for r in d["rows"]), (d["rows"], text_of(pc))
    assert pc.saves() == before and pc.mine() == [], pc.mine()
    out = next((pc.dir / "out").glob("*-night"))
    assert (out / "night.log").is_file() and "Traceback" not in (out / "morning-log.txt").read_text(), (out / "morning-log.txt").read_text()


@real("the PC down in the middle of a night: resume goes on with the same copy to its years, then all is put back")
def _(pc):
    before = pc.saves()
    write_plan(pc, {"kind": "long", "years": 0.6}, hours=0.08)
    queue(pc, "run")
    run = lambda: next(iter((pc.dir / "out").glob("*/T-1-long/run.json")), None)      # noqa: E731
    assert pc.wait(lambda: run() and "first_tick" in run().read_text(), 60), text_of(pc)
    time.sleep(1)
    first = json.loads(run().read_text())
    while pc.mine():
        for pid, _line in pc.mine():
            os.kill(pid, signal.SIGKILL)
        time.sleep(0.1)
    assert (pc.game / "ai-night-aside").is_dir()
    assert queue(pc, "resume").wait(280) == 0, text_of(pc)
    d = json.loads(next((pc.dir / "out").glob("*/summary.json")).read_text())["rows"]
    assert len(d) == 1 and d[0]["outcome"] == "done" and d[0]["years"] >= 0.6, (d, text_of(pc))
    now = json.loads(run().read_text())
    assert (now["run_id"], now["first_tick"]) == (first["run_id"], first["first_tick"]), "the same copy, not a new one"
    assert pc.saves() == before and pc.mine() == [] and not (pc.game / "ai-night-aside").exists()


@real("a real fort's runner killed in the night: its keeper and game play on, another runner saves and closes it, all told", "DF-AI-X", False)
def _(pc):
    (pc.slot / "logs" / "last-fort.json").write_text(json.dumps({"df_path": str(pc.game), "save_dir": "region4", "fort": "W#7", "world": "W"}))
    write_plan(pc, {"kind": "fort"}, hours=0.06)
    q = queue(pc, "run")
    assert pc.wait(lambda: list((pc.slot / "logs").glob("forts/*/perf.jsonl")), 60), text_of(pc)
    for pid, line in pc.mine():
        if "night_long.py run" in line:
            os.kill(pid, signal.SIGKILL)
    assert q.wait(280) == 0, text_of(pc)
    d = json.loads(next((pc.dir / "out").glob("*/summary.json")).read_text())["rows"]
    r = json.loads(next((pc.dir / "out").glob("*/T-1-fort/result.json")).read_text())
    assert len(d) == 1 and "ended in order by another" in d[0]["why"] and r["last_save"].startswith("autosave") and r["game_closed"] is True, (d, r)
    assert pc.mine() == [], pc.mine()


if __name__ == "__main__":
    finish()
