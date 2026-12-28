"""(0.118, next) The launcher of the night after (after_games_0118.py; it lies beside the bench's other launchers, not in this repository):
its jobs, the saves of forts A and C it only reads, long runs on many_games' own terms (stopped, ended by force), what each came to.

    python tests/test_118_next_after.py            DFAI_MANY=<folder of many_games.py>
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402

REP = Path(os.environ.get("DFAI_MANY") or "/home/claude/rep118")
HERE = (REP / "after_games_0118.py").is_file() and os.name != "nt"
after_test = test if HERE else lambda name: (lambda f: f)
if HERE:
    sys.path[:0] = [str(REP), str(REP.parent / "rep117"), str(REP.parent / "plan")]
    import after_games_0118 as A
    import night_fakes as NF
    import many_games as M
    A.pack = lambda: None          # (a code zip beside the launcher is not this test's)
    import scenario_cli
    import scenario_defs
    import scenario_switches


class World:
    """Documents and D: with the saves of A, B and C."""

    def __enter__(self):
        self.t = Path(tempfile.mkdtemp(prefix="after-"))
        self.docs, self.d = self.t / "docs", self.t / "D"
        self.a = self.d / "SteamLibrary" / "steamapps" / "common" / "Dwarf Fortress"
        for game in (self.a, self.d / "DF-B", self.d / "DF-C"):
            self.save(game, "region4", 1000)
        self.said = []
        return self

    def save(self, game, name, at):
        f = game / "save" / name / "world.sav"
        f.parent.mkdir(parents=True)
        f.write_text(name)
        os.utime(f, (at, at))

    def jobs(self):
        self.said.clear()
        return {j.name: j for j in A.list_all(self.docs, self.d, self.said.append)}

    def place(self, n=2):
        return {"slot": self.docs / f"DFBench-{n}", "game": self.d / f"DF-Bench{n}", "save": self.d / "DF-B" / "save" / "region4"}

    def __exit__(self, *_a):
        shutil.rmtree(self.t, ignore_errors=True)


def files(d):
    return {str(p): (p.stat().st_mtime_ns, p.read_bytes()) for p in d.rglob("*") if p.is_file()}


@after_test("the jobs: every scene and switch is known to the bench, every long run to night_long; the saves of A and C are the newest, and only read")
def _():
    import night_long
    with World() as w:
        w.save(w.d / "DF-C", "autosave 2", 2000)
        w.save(w.d / "DF-C", "AI Run x autosave 2", 3000)
        before, jobs = files(w.d), w.jobs()
        # (0.119) the scenes of the launcher's own zip; with none beside it, dry_gate and the brook on a block's edge are told and left out
        assert {"dry_gate", "without_lastout", "brook_edge", "restart"}.isdisjoint(jobs), sorted(jobs)
        zip_ = w.t / "code-0.118-new.zip"
        with zipfile.ZipFile(zip_, "w") as z:
            for f in (ROOT / "brain").glob("scenario_*.py"):
                z.write(f, f"brain/{f.name}")
        jobs = {j.name: j for j in A.list_all(w.docs, w.d, w.said.append, zip_)}
        batch = {n for n, j in jobs.items() if "works" in n or n in ("dry_gate", "brook_edge", "reserve_beasts") or n.startswith("without")}
        assert batch == {"dry_gate", "brook_edge", "reserve_beasts", "works_forge_leak", "works_moat", *(f"works_{k}-{i}" for k in ("irrigation", "step") for i in (1, 2)),
                         *(f"without_{k}" for k in ("lastout", "seal_round", "cavern_lost", "beast_waves"))}, sorted(jobs)
        assert set(jobs) - batch == {"long-A", "long-C", "long-B-40-days", "drill", "bait", "drop", "choke", *A.MINES} | ({"trade-probe"} & set(jobs)), sorted(jobs)
        assert M.hours(list(jobs.values()), 4) < A.HOURS and sum(M.hours(list(jobs.values()), 4, h) for h in (False, True)) / 2 < A.HOURS
        for name, j in jobs.items():
            out = w.t / "out" / name
            out.mkdir(parents=True)
            cmd, env = j.command(w.place(), out)
            if name in A.MINES or name == "trade-probe":
                continue                         # (new forts, and a question of its own: no scene of the bench's battery)
            assert not env
            if cmd[3] == "gauntlet":
                assert all(x in scenario_defs.SCENARIOS for x in cmd[cmd.index("--dangers") + 1:]), cmd
                continue
            if cmd[3] == "run":
                job = json.loads((Path(cmd[4]) / "job.json").read_text())
                assert Path(cmd[4]) == out / "batch" and night_long.bad_job(job) is None, job
                want = {"long-A": w.a / "save" / "region4", "long-C": w.d / "DF-C" / "save" / "autosave 2"}.get(name, w.place()["save"])
                assert job["save"] == str(want), job
                continue
            scenario = cmd[cmd.index("--scenarios") + 1]
            assert scenario in scenario_defs.SCENARIOS
            if name == "brook_edge":
                assert scenario_cli.parse_args(cmd[cmd.index("--args") + 1]) == {"edge": True, "x": 63, "y": 127, "z": 167}
            assert cmd[cmd.index("--save") + 1] == str(w.d / "DF-C" / "save" / "autosave 2" if "moat" in name else w.place()["save"])
            if name.startswith("without_"):
                off = cmd[cmd.index("--switches-off") + 1]
                config = scenario_defs.SCENARIOS[scenario]["config"]
                assert config[off] is True
                plan, over = scenario_switches.settings(config, [], [off], {})
                assert off not in plan and over == {"switches_off": [off]}
        assert files(w.d) == before


@after_test("no save found: said, its jobs left out, the others stay; a config.json that names a game elsewhere is followed")
def _():
    with World() as w:
        shutil.rmtree(w.d / "DF-C" / "save")
        jobs = w.jobs()
        assert "long-C" not in jobs and "works_moat" not in jobs and "long-A" in jobs and "drill" in jobs
        assert any("Fort C's save is not found" in x for x in w.said), w.said
        w.save(w.t / "else", "region4", 5)
        (w.docs / "DF-AI-C").mkdir(parents=True)
        (w.docs / "DF-AI-C" / "config.json").write_text(json.dumps({"df_launch": str(w.t / "else" / "Dwarf Fortress.exe")}))
        assert "long-C" in w.jobs() and any(str(w.t / "else") in x for x in w.said)
        (w.docs / "DF-AI-C" / "config.json").write_text(json.dumps({"df_launch": "steam://rungameid/975370"}))
        assert "long-C" not in w.jobs()


@after_test("fort C's own game runs: its save is not copied, the job is not judged; fort A's goes on")
def _():
    with World() as w:
        exe = w.d / "DF-C" / "Dwarf Fortress.exe"
        exe.write_text(f"#!{sys.executable}\nimport time; time.sleep(60)\n")
        exe.chmod(0o755)
        p, jobs, out = subprocess.Popen([str(exe)]), w.jobs(), w.t / "out"
        out.mkdir()
        try:
            time.sleep(0.5)
            cmd, _env = jobs["works_moat"].command(w.place(), out)
            r = subprocess.run(cmd, capture_output=True, text=True)
            assert r.returncode == 2 and "fort C's own game" in r.stdout, (cmd, r)
            assert "night_long.py" in str(jobs["long-A"].command(w.place(), out)[0])
        finally:
            p.kill()
            p.wait()


def play(pc, name, **more):
    """One of the list's long runs over the made-up game: (its folder, the process)."""
    days, much = {n: (d, m) for n, _f, d, m, *_r in A.LONG}[name]
    out = pc.dir / "out" / name
    out.mkdir(parents=True)
    p = {"slot": pc.slot, "game": pc.game, "save": pc.game / "save" / "region4"}
    cmd, _env = A.long_run(name, days, {**much, **more}, "", (1, 2), 5).command(p, out)
    return p, out, subprocess.Popen(cmd, env=pc.env, stdout=(out / "window.log").open("w"), stderr=subprocess.STDOUT, start_new_session=True)


def note(out, code, stopped=None):
    (out / "beside.json").write_text(json.dumps({"exit": code, "stopped": stopped}))
    return A.verdict(out)


@after_test("the drill as many_games plays it: five of five back, the source untouched, every process of the place gone")
def _():
    with NF.Pc() as pc:
        before = pc.saves()
        _p, out, run = play(pc, "drill", years=20)
        code = run.wait(200)
        settled, good, words = note(out, code)
        assert code == 0 and settled and good and words.count(" pass (") == 5, words + (out / "window.log").read_text()[-2000:]
        assert pc.saves() == before and pc.mine() == []


@after_test("planned restarts: counted by the run's own log; told to stop by many_games' word (batch/stop), saved and closed; none seen is no verdict")
def _():
    with NF.Pc() as pc:
        _p, out, run = play(pc, "restart", years=50, config={"fresh_start_hours": 0.0012})
        assert pc.wait(lambda: list(pc.slot.glob("logs/scenario-runs/*/unattended.log")) and
                       "Fresh start: done" in list(pc.slot.glob("logs/scenario-runs/*/unattended.log"))[0].read_text(), 90)
        (out / "batch" / "stop").write_text("stopped by hand")
        code = run.wait(90)
        assert code == 0 and pc.mine() == [], (out / "window.log").read_text()[-2000:]
        assert note(out, code)[:2] == (True, True) and note(out, code, "stopped by hand")[0] is False
        for f in pc.slot.glob("logs/scenario-runs/*/unattended*.log"):
            f.unlink()
        assert note(out, code)[:2] == (False, None)


@after_test("a long run's keeper, overseer and runner are the place's own: found with the game, nobody else's")
def _():
    with NF.Pc() as pc:
        p, _out, run = play(pc, "long-B-40-days", years=50)
        assert pc.wait(lambda: any("_overseer" in line for _pid, line in pc.mine()), 60)
        rows = [(pid, "python.exe" if "night_long" in line else "Dwarf Fortress.exe", line) for pid, line in pc.mine() if "night_long" in line or "df.exe" in line]
        got = {pid for _o, pid, _n in A.of_place(p, rows)}
        assert {pid for pid, line, in ((r[0], r[2]) for r in rows)} == got and len(got) >= 4, (got, rows)
        assert A.of_place({**p, "slot": pc.dir / "DFBench-Z", "game": pc.dir / "DF-Z"}, rows) == []
        run.kill()
        run.wait()


@after_test("a counter-run: a fail is wanted, a pass is not; both settle it, a void doesn't")
def _():
    with World() as w:
        out = w.t / "without_seal_round"
        (out / "batch" / "x-batch").mkdir(parents=True)
        (out / "batch" / "x-batch" / "batch.json").write_text(json.dumps({"runs": [{"reasons": ["the seal kept its lock"]}]}))
        assert note(out, 1) == (True, True, "failed without its switch, as wanted: the seal kept its lock")
        assert note(out, 0)[:2] == (True, False) and note(out, 2)[:2] == (False, None)


@after_test("(0.118y) a counter-run the bench calls void since the thing ended by itself all the same is an answer: settled, no proof for the switch; fort C's moat has time for a winter")
def _():
    with World() as w:
        for name, why, good in (("without_beast_waves", "the beast died, but no squad was ever seen with an order on it: no wave was sent", False),
                                ("without_tree_stair", "he came down without a stair that was ever finished: 3 levels up", None)):
            out = w.t / name
            (out / "batch" / "x-batch").mkdir(parents=True)
            (out / "batch" / "x-batch" / "batch.json").write_text(json.dumps({"runs": [{"reasons": [why]}]}))
            assert note(out, 2)[:2] == (True, good) and why in note(out, 2)[2]
            assert note(out, 2, "stopped by hand")[0] is False and note(out, 1)[:2] == (True, True)
        assert all(j.limit >= 150 for n, j in w.jobs().items() if "moat" in n)


@after_test("a long run cut off by its own time is told and not begun again; one stopped by hand is; what is settled is left out of the next go")
def _():
    was = A.folders, A.list_all
    with World() as w:
        out = w.t / "long-A"
        (out / "batch").mkdir(parents=True)
        (out / "batch" / "result.json").write_text(json.dumps({"outcome": "done", "years": 2.4, "deaths": 3}))
        assert note(out, 0, "stopped by hand")[0] is False
        settled, good, words = note(out, 0, "its 480 minutes are over")
        assert settled and good is None and "2.4 years, 3 dead" in words
        try:
            jobs = list(w.jobs().values())
            A.folders, A.list_all = lambda since=None: [out], lambda: jobs
            assert sorted(j.name for j in A.list_after()) == sorted(j.name for j in jobs if j.name != "long-A")
        finally:
            A.folders, A.list_all = was


@after_test("(0.118y) a void tells why and what the drill had come to; a restart that waits for a calm moment goes within the run's year")
def _():
    with World() as w:
        out = w.t / "drill"
        (out / "batch").mkdir(parents=True)
        (out / "batch" / "result.json").write_text(json.dumps({
            "outcome": "void", "why": "1.5 game years played, the drill is not over", "years": 1.5, "deaths": 0,
            "drill": [{"fault": "game", "outcome": "pass", "back_s": 170}]}))
        settled, good, words = note(out, 2)
        assert settled is False and good is None and "the drill is not over" in words and "game pass (170 s)" in words, words
        much = {n: m for n, _f, _d, m, *_r in A.LONG}["restart"]["config"]
        assert much["fresh_start_hours"] + much["fresh_start_max_wait_hours"] <= 1, much


@after_test("(0.119) eight hours: what would end later is not begun and told; planned restarts are played when named")
def _():
    from types import SimpleNamespace as N
    was, said, begun = (M.say, A.bench_begin), [], []
    try:
        M.say, A.bench_begin = said.append, lambda self: begun.append([j.name for j in self.todo])
        many = N(todo=[N(name="long", mins=(270, 380)), N(name="short", mins=(5, 15))])
        A.begin(many)
        assert begun == [["long", "short"]] and not said
        many.since -= (A.HOURS - 1) * 3600
        A.begin(many)
        assert begun[-1] == ["short"] and len(said) == 1 and "long" in said[0], (begun, said)
        with World() as w:
            assert "restart" not in w.jobs() and any("--jobs restart" in x for x in w.said)
            A.NAMED.add("restart")
            assert "restart" in w.jobs()
    finally:
        M.say, A.bench_begin = was
        A.NAMED.discard("restart")


if __name__ == "__main__":
    finish()
