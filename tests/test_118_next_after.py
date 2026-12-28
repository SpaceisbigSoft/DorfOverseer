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
        assert {"dry_gate", "without_lastout", "brook_edge", "stair_trolls", "long-C", *A.MINES}.isdisjoint(jobs), sorted(jobs)
        zip_ = w.t / "code-0.118-new.zip"
        with zipfile.ZipFile(zip_, "w") as z:
            for f in (ROOT / "brain").glob("scenario_*.py"):
                z.write(f, f"brain/{f.name}")
        jobs = {j.name: j for j in A.list_all(w.docs, w.d, w.said.append, zip_)}
        batch = {n for n, j in jobs.items() if "works" in n or n in ("dry_gate", "brook_edge", "stair_trolls", "reserve_beasts") or n.startswith("without")}
        assert batch == {"dry_gate", "brook_edge", "stair_trolls", "reserve_beasts", "works_forge_leak", "works_moat", *(f"works_{k}-{i}" for k in ("irrigation", "step") for i in (1, 2)),
                         *(f"without_{k}" for k in ("lastout", "seal_round", "cavern_lost", "beast_waves"))}, sorted(jobs)
        assert set(jobs) - batch == {*A.ARMIES, "4years-monastery", "long-A", "long-B-40-days", "drill", "restart", "bait", "drop", "choke"} | ({"trade-probe"} & set(jobs)), sorted(jobs)
        assert set(jobs) <= set(A.ORDER) and list(jobs)[:3] == ["armies", "armies_groups", "choke"], list(jobs)
        assert sum(A.hours(list(jobs.values()), 4, h) for h in (False, True)) / 2 < A.HOURS
        jobs.update((n, A.long_run(n, 1, {}, "", (1, 2), 5, A.save_of("C", w.docs, w.d)[0])) for n in ("long-C",))
        for name, j in jobs.items():
            out = w.t / "out" / name
            out.mkdir(parents=True)
            cmd, env = j.command(w.place(), out)
            if name == "4years-monastery":
                assert env == {"DFAI_BENCH_PRESET": "Monastery", "DFAI_BENCH_YEARS": "4"}
                continue
            if name in A.ARMIES:
                off = cmd[cmd.index("--switches-off") + 1:] if "--switches-off" in cmd else []
                assert cmd[3] == "ground" and off == (["army_round_on", "stair_wall_on"] if name == "armies_groups" else ["stair_wall_on"]) and scenario_switches.unknown([], off) == []
                assert cmd[cmd.index("--save") + 1] == str(w.place()["save"])
                continue
            if name == "trade-probe":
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


def no_save():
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


@after_test("no save found: said, its jobs left out, the others stay; a config.json that names a game elsewhere is followed")
def _():
    A.NAMED.add("long-C")
    try:
        no_save()
    finally:
        A.NAMED.discard("long-C")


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
            assert "long-C" not in w.jobs() and any("--jobs long-C" in x for x in w.said) and any("--jobs mine-with-1" in x for x in w.said)
            A.NAMED.update(["long-C", "mine-with-1"])
            assert {"long-C", "mine-with-1"} <= set(w.jobs()) and "mine-with-2" not in w.jobs()
    finally:
        M.say, A.bench_begin = was
        A.NAMED.clear()


@after_test("(0.119) the armies pair, by the rule written beforehand: for, against, not shown, void; only the battles both fought; the bench's own battles aren't held ones")
def _():
    kinds, was = ("plain", "inside", "plain", "reload", "plain", "inside", "plain", "reload"), A.folders
    with World() as w:
        def game(name, dead, n=8, killed=90, shut=1.0, unhappy=14):
            f = w.t / name
            (w.t / "logs" / name / "forts" / "x").mkdir(parents=True, exist_ok=True)
            (w.t / "logs" / name / "forts" / "x" / "timeline.csv").write_text(f"day,unhappy_pct\n1,{unhappy}\n2,{unhappy}\n3,\n")
            f.mkdir(exist_ok=True)
            parts = [{"kind": "held", "variant": kinds[i], "army": 100, "killed": killed, "lost": dead, "days_shut": shut} for i in range(n)]
            (f / f"{name}.json").write_text(json.dumps({"parts": [{"kind": "void"}, *parts], "logs": str(w.t / "logs" / name)}))
            note(f, 0)
            return f

        def said(new, old):
            fs = [game("armies", **new), game("armies_groups", **old)]
            A.folders = lambda since=None: fs
            return A.army_pair()
        try:
            got = said({"dead": 2}, {"dead": 4})
            assert "sign FOR" in got[-1] and "720 of 800 killed (90%), 16 of ours dead, 8 days shut in, 6 of 6 battles held, 14% unhappy" in got[2], got
            assert "sign AGAINST" in said({"dead": 6}, {"dead": 4})[-1]
            assert "NOT SHOWN" in said({"dead": 3}, {"dead": 4})[-1]
            assert "NOT SHOWN" in said({"dead": 2, "unhappy": 20}, {"dead": 4})[-1] and "NOT SHOWN" in said({"dead": 2, "shut": 3}, {"dead": 4})[-1]
            assert "sign AGAINST" in said({"dead": 4, "shut": 4}, {"dead": 4})[-1] and "sign AGAINST" in said({"dead": 4, "killed": 78}, {"dead": 4})[-1]
            got = said({"dead": 2, "n": 7}, {"dead": 5})
            assert "first 7 battles" in got[2] and "35 of ours dead" in got[3], got
            assert "VOID" in said({"dead": 2, "n": 5}, {"dead": 5})[-1]
            fs = [game("armies", 1)]
            A.folders = lambda since=None: fs
            assert "nothing to compare" in A.army_pair()[-1]
            assert "of ours dead" in A.verdict(fs[0])[2]
        finally:
            A.folders = was


@after_test("(0.119) long-B's look at the old stair: closed, the way out open, nobody stranded: good; nobody built it: no verdict, a fact about DF; else said why")
def _():
    with World() as w:
        fort = w.t / "logs" / "forts" / "x"
        (fort / "states").mkdir(parents=True)
        out = w.t / "long-B-40-days"
        (out / "batch").mkdir(parents=True)
        (out / "batch" / "result.json").write_text(json.dumps({"outcome": "done", "why": "played", "years": 0.12, "deaths": 0, "logs": str(w.t / "logs")}))

        def judged(rows, state=None):
            (fort / "journal.jsonl").write_text("".join(json.dumps(x) + "\n" for x in rows))
            (fort / "states" / "257-summer.json").write_text(json.dumps(state or {}))
            return note(out, 0)

        def day(n):
            return {"year": 257, "tick": n * 1200, "day": n % 28 + 1, "month": "Galena"}
        ask = {"kind": "decision", "rule": "stair_wall", "date": day(150), "result": {"ok": False, "error": "a caravan is here"}}
        shut = {"kind": "gates", "event": "stair_wall", "date": day(152), "text": "the old stair at x133 y127 is closed for good, from the inside: nothing leads up to its hatch any more"}
        state = {"date": day(168), "way_out": {"open": True}, "entrances": {"stranded_total": 0}}
        settled, good, words = judged([ask, shut], state)
        assert settled and good is True and "from the inside" in words and "way out open: True" in words and "2.0 days after" in words, words
        assert judged([ask])[1] is None and "NOT closed" in judged([ask])[2] and "a caravan is here" in judged([ask])[2]
        assert judged([ask, shut])[1] is None and "not read after it" in judged([ask, shut])[2]
        assert judged([shut], {**state, "way_out": {"open": False}})[1] is False and judged([shut], {**state, "entrances": {"stranded_total": 2}})[1] is False
        vain = {**shut, "text": "the old stair at x133 y127 stays as it was, under its hatch: nobody built it within three days"}
        assert judged([ask, vain], state)[:2] == (True, None) and "a fact about DF" in judged([ask, vain], state)[2]
        assert judged([ask, vain, {**shut, "date": day(160)}], state)[1] is True
        late = {"kind": "decision", "rule": "stranded", "date": day(160), "reason": "4 citizens shut outside"}
        assert judged([shut, late], state)[1] is False and judged([{**late, "date": day(100)}, shut], state)[1] is True


if __name__ == "__main__":
    finish()
