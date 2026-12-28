"""(0.119) The launcher of night 3 (next_night_0119.py with many_games_0119.py; they lie beside the bench's other launchers, not in this
repository): which code it plays, its jobs, the armies' two pairs, the memory; then whole runs with real processes on made-up places,
one to seven of them.

    python tests/test_119_next_night.py            DFAI_NIGHT3=<folder of next_night_0119.py>  DFAI_MANY=<folder of ninth_game_0117.py>
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import types
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402
import test_118c_many_games as C  # noqa: E402  (its made-up bench, game and world; its own tests run only with DFAI_MANY's many_games.py)

NIGHT = Path(os.environ.get("DFAI_NIGHT3") or "/home/claude/out/night3")
BESIDE = Path(os.environ.get("DFAI_MANY") or "/home/claude/rep118")
HERE = (NIGHT / "next_night_0119.py").is_file() and (BESIDE / "ninth_game_0117.py").is_file() and os.name != "nt"
night_test = test if HERE else lambda name: (lambda f: f)
if HERE:
    sys.path[:0] = [str(NIGHT), str(BESIDE)]
    import many_games_0119 as M
    import next_night_0119 as A
    import night_long
    import scenario_cli
    import scenario_defs
    import scenario_switches

LONG = '''
import json, sys, time
from pathlib import Path
d = Path(sys.argv[2]); time.sleep(1)
(d / "result.json").write_text(json.dumps({"outcome": "done", "why": "played", "years": 0.2, "deaths": 0, "logs": str(d)}))
'''
PROBE = '''
import json, sys
from pathlib import Path
(Path(sys.argv[4]) / "probe.json").write_text(json.dumps({"exit": 0, "why": "answered"}))
'''
DRIVER = '''
import os, sys
from pathlib import Path
t = Path(sys.argv[1]); sys.path.insert(0, str(t / "work"))
import many_games_0119 as M
import next_night_0119 as A
M.STAGGER_S, M.LOOK_S, M.TICK_S, M.CLOSE_S, M.LOST_S, M.AGAIN_MIN, M.GRACE_MIN = 0.4, 0.3, 0.1, 1, 30, 0.005, 1
A.WAIT_S = 1
class PC(M.PC):
    def rows(self):
        return [(pid, "Dwarf Fortress.exe" if line.endswith("Dwarf Fortress.exe") else name, line) for pid, name, line in super().rows()]
    def memory(self):
        return float((t / "memory").read_text()) - 4.0 * sum(M.is_game(n) and "DF-Bench" in l for _p, n, l in self.rows())
    def takes(self, pid): return 4.0
    def disk(self, p): return 500.0
sys.exit(A.main(sys.argv[2:], M.places(t / "docs", t / "D", t / "work"), PC()))
'''


def code_zip(to, at, without=(), bench=None):
    """This checkout's code as git archive packs it, its files of the date `at`; `without`: files an older build has not."""
    with zipfile.ZipFile(to, "w") as z:
        for top, what in (("brain", "*.py"), ("tools", "*.py"), ("lua", "ai-*.lua")):
            for f in (ROOT / top).glob(what):
                if f"{top}/{f.name}" not in without:
                    body = bench[f.name] if bench and f.name in bench else f.read_text(encoding="utf-8")
                    z.writestr(zipfile.ZipInfo(f"{top}/{f.name}", at), body)
        z.writestr(zipfile.ZipInfo("docs/unseen.md", at), "")
    return to


NEW, OLD = (2026, 12, 28, 19, 0, 0), (2026, 12, 28, 15, 27, 0)
LURE = "lua/ai-lure-gate.lua"


class World(C.World):
    """That world with this night's files in Work."""

    def __enter__(self):
        super().__enter__()
        w = self.t / "work"
        (w / "code-0.117-x.zip").unlink()
        for f in (NIGHT / "many_games_0119.py", NIGHT / "next_night_0119.py", NIGHT / "probe-trade-desire.lua", BESIDE / "ninth_game_0117.py", BESIDE / "short_game_0110.py"):
            shutil.copy(f, w)
        (w / "trade_probe_0118.py").write_text(PROBE)
        self.zip = code_zip(w / "code-0.119-aaaa.zip", NEW, bench={"scenario_bench.py": C.BENCH, "night_long.py": LONG})
        (self.t / "driver.py").write_text(DRIVER)
        return self

    def start(self, *args, wait=None, **env):
        p = subprocess.Popen([sys.executable, str(self.t / "driver.py"), str(self.t), *args], env={**os.environ, "MANY_S": "2", **env},
                             stdout=(self.t / "said").open("a"), stderr=subprocess.STDOUT, start_new_session=True)
        self.procs.append(p)
        return p if wait is None else p.wait(wait)

    def at_once(self):
        """The most of its games seen side by side, by the launcher's own words."""
        import re
        return max((int(n) for n in re.findall(r"most\)\. (\d+) at once", self.said)), default=0)


@night_test("the code: a zip without tonight's scenes, a damaged one and 0.118's are never played, whatever their dates; of two the newer code")
def _():
    t = Path(tempfile.mkdtemp(prefix="night3-"))
    try:
        old = code_zip(t / "code-0.119-old.zip", (2027, 1, 1, 0, 0, 0), without=(LURE,))
        (t / "code-0.119-zz.zip").write_bytes(b"half a zi")
        code_zip(t / "code-0.118-new.zip", NEW)
        os.utime(old, (4e9, 4e9))
        assert A.pack(t) is None and set(A.packs(t)[1]) == {"code-0.119-old.zip", "code-0.119-zz.zip"}
        a, b = code_zip(t / "code-0.119-b.zip", OLD), code_zip(t / "code-0.119-a.zip", NEW)
        os.utime(a, (3e9, 3e9))                                      # (copied here last, but older code)
        os.utime(b, (1e9, 1e9))
        assert A.pack(t) == b and LURE in A.packs(t)[1]["code-0.119-old.zip"]
    finally:
        shutil.rmtree(t)


@night_test("the jobs: every scene and switch known to the bench, the pair differs by its one switch, the old stair closed in both; the rest only when named")
def _():
    t, said = Path(tempfile.mkdtemp(prefix="night3-")), []
    place = {"slot": t / "docs" / "DFBench-2", "game": t / "D" / "DF-Bench2", "save": t / "D" / "DF-B" / "save" / "region4"}
    try:
        for g in ("DF-C", "SteamLibrary/steamapps/common/Dwarf Fortress"):
            f = t / "D" / g / "save" / "region4" / "world.sav"
            f.parent.mkdir(parents=True)
            f.write_text("w")
        first = [j.name for j in A.list_all(t / "docs", t / "D", said.append)]
        assert first == list(A.ORDER) and len(first) == 13, first
        assert any("--jobs" in x and "long-A" in x for x in said) and not any("save" in x for x in said), said
        A.NAMED.update(A.EXTRA)
        jobs = {j.name: j for j in A.list_all(t / "docs", t / "D", said.append)}
        assert set(jobs) == {*A.ORDER, *A.EXTRA}, set(A.EXTRA) ^ set(jobs)
        off = {}
        for name, j in jobs.items():
            assert j.kind in M.PEAKS and 0 < j.mins[0] < j.mins[1] < j.limit
            out = t / "out" / name
            out.mkdir(parents=True)
            cmd, env = j.command(place, out)
            off[name] = cmd[cmd.index("--switches-off") + 1:][:1] if "--switches-off" in cmd else []
            assert scenario_switches.unknown([], off[name]) == []
            if j.embark:
                assert env["DFAI_BENCH_YEARS"] == ("2" if name in A.MINES else "4") and "first-save" in str(cmd)
            elif cmd[3] == "run":
                assert night_long.bad_job(json.loads((Path(cmd[4]) / "job.json").read_text())) is None
            elif cmd[3] == "gauntlet":
                assert all(x in scenario_defs.SCENARIOS for x in cmd[cmd.index("--dangers") + 1:]), cmd
            elif cmd[3] == "batch":
                assert cmd[cmd.index("--scenarios") + 1] in scenario_defs.SCENARIOS
            if name == "brook_edge":
                assert scenario_cli.parse_args(cmd[cmd.index("--args") + 1]) == {"edge": True, "x": 63, "y": 127, "z": 167}
        assert off["armies"] == [] and off["armies_groups"] == ["army_round_on"]
        assert json.loads((t / "out" / A.STAIR / "batch" / "job.json").read_text())["years"] * 336 == 75
        assert jobs["stair_trolls"].mins == (12, 30) and jobs[A.WARHOLD].command(place, t)[1]["DFAI_BENCH_PRESET"] == "War-hold"
    finally:
        A.NAMED.clear()
        shutil.rmtree(t)


@night_test("the two pairs: the same sign twice settles it, one or none doesn't; the first pair is read from its own folders")
def _():
    was, t = (A.folders, A.first_pair), Path(tempfile.mkdtemp(prefix="night3-"))

    def pair(night, new, old):
        fs = []
        for name, dead in (("armies", new), ("armies_groups", old)):
            f, logs = t / night / name, t / night / "logs" / name / "forts" / "x"
            shutil.rmtree(t / night / name, ignore_errors=True)
            f.mkdir(parents=True)
            logs.mkdir(parents=True, exist_ok=True)
            (logs / "timeline.csv").write_text("day,unhappy_pct\n1,14\n")
            (f / f"{name}.json").write_text(json.dumps({"logs": str(logs.parent.parent), "parts": [
                {"kind": "held", "variant": "plain", "army": 100, "killed": 90, "lost": dead, "days_shut": 1} for _ in range(8)]}))
            (f / "beside.json").write_text(json.dumps({"exit": 0, "stopped": None}))
            fs.append(f)
        return fs

    def both(a, b):
        one, two = pair("new", *a), pair("old", *b) if b else []
        A.folders, A.first_pair = lambda since=None: one, lambda: two
        return A.army_both()[-1]
    try:
        assert "BOTH PAIRS FOR" in both((2, 4), (1, 4))
        assert "BOTH PAIRS AGAINST" in both((6, 4), (7, 4)) and "goes off" in both((6, 4), (7, 4))
        assert "NOT SETTLED" in both((2, 4), (4, 4)) and "NOT SETTLED" in both((2, 4), (6, 4)) and "NOT SETTLED" in both((2, 4), None)
        assert "NOT closed" in A.verdict(A.folders()[0])[2]
    finally:
        A.folders, A.first_pair = was
        shutil.rmtree(t)


@night_test("the old stair closed with no season's report after it: the map of the ways in says whether there is a way out")
def _():
    t = Path(tempfile.mkdtemp(prefix="night3-"))
    fort = t / "forts" / "x"
    fort.mkdir(parents=True)

    def judged(*ways, stranded=0, tick=206301):
        shut = {"kind": "gates", "event": "stair_wall", "date": {"year": 257, "tick": 206300, "day": 4, "month": "Limestone"},
                "text": "the old stair at x133 y127 is closed for good, from the inside"}
        scan = {"kind": "decision", "rule": "entrances", "date": {"year": 257, "tick": tick}, "action": {"type": "scan_entrances"},
                "result": {"action": "scan_entrances", "scanned": True, "stranded_total": stranded, "entrances": [{"kind": "surface", "x": x, "y": y, "closed": c} for x, y, c in ways]}}
        (fort / "journal.jsonl").write_text(json.dumps(shut) + "\n" + json.dumps(scan) + "\n")
        return A.stair_words(t)[0]
    try:
        assert judged((137, 123, False), (108, 149, False)) is True
        assert judged((137, 123, True)) is False and judged((137, 123, False), stranded=2) is False
        assert judged((133, 127, False), (137, 123, False)) is False       # (the stair is on the map again)
        assert judged((137, 123, False), tick=200000) is None              # (a map older than the closing)
    finally:
        shutil.rmtree(t)


def many(gb, jobs, running=()):
    """A Many over a made-up PC: `running` [(job, minutes up, GB now)]."""
    pc = types.SimpleNamespace(memory=lambda: gb, rows=lambda: [], disk=lambda p: 500.0, takes=lambda pid: None)
    m = M.Many([], jobs, None, None, Path("/nowhere/x"), pc, 7, None, None, "0.119")
    m.playing = lambda: [types.SimpleNamespace(job=j, began=time.monotonic() - up * 60, gb=now) for j, up, now in running]
    m.places = [types.SimpleNamespace(made=True, p={"slot": Path(f"/s{n}"), "game": Path(f"/g{n}")}) for n in range(7)]
    return m


@night_test("memory: 4 GB stay free, what the running ones grow by while the next plays is set aside; a long job isn't overtaken for ever by short ones")
def _():
    jobs = {j.name: j for j in A.list_all(Path("/nowhere"), Path("/nowhere"), lambda _x: None)}
    a, b, w, g = (jobs[n] for n in ("armies", "armies_groups", A.WARHOLD, "gate_beast"))
    n = [len(M.at_start(many(gb, list(jobs.values())), gb, 7, 500)) for gb in (9, 12, 20, 24, 29.2, 34, 39, 60)]
    assert n == sorted(n) and n[0] == 1 and n[4] == 5 and n[-1] == 7, n
    # two armies up for 100 minutes at 5.4 each: 0.5 GB more each; a scene takes 4.7
    run = [(a, 100, 5.4), (b, 100, 5.4)]
    assert many(9.8, [g], run).next_job()[0] is g and many(9.6, [g], run).next_job()[0] is None
    # just begun, 3 GB each: 2 more each in the scene's time
    assert many(12.8, [g], [(a, 1, 3.0), (b, 1, 3.0)]).next_job()[0] is g and many(12.6, [g], [(a, 1, 3.0), (b, 1, 3.0)]).next_job()[0] is None
    # the War-hold lacks what one scene holds: nothing overtakes it; it would lack even without scenes: the scene goes
    held = [(a, 200, 5.9), (jobs["reserve_beasts"], 5, 4.0)]
    assert many(9.7, [w, g], held).next_job()[0] is None and many(9.7, [w, g], [(a, 200, 5.9), (b, 200, 5.9)]).next_job()[0] is g
    assert many(None, [g]).next_job() == (None, None)


def words(w):
    out = w.out()
    return (out / "after.txt").read_text(), (out / "game-read.txt").read_text()


@night_test("--check: says the zip, seven places, how many now; writes no result, makes no place")
def _():
    with World() as w:
        code_zip(w.t / "work" / "code-0.119-older.zip", OLD, without=(LURE,))
        (w.t / "memory").write_text("29.2")
        assert w.start("--check", wait=90) == 4, w.said
        assert "The code: code-0.119-aaaa.zip" in w.said and "code-0.119-older.zip is not played" in w.said, w.said
        assert "Place 7:" in w.said and "port 5096" in w.said and "5 game(s) would play at once now, of 13 jobs" in w.said, w.said
        assert not (w.t / "work" / "many-games").exists() and not (w.t / "D" / "DF-Bench2").exists()
        os.remove(w.zip)
        assert w.start("--check", wait=60) == 3 and "Not started: no code-0.119" in w.said


@night_test("a whole run on seven places: all 13 jobs, seven at once, each place its own port; after.txt; the next start plays nothing twice")
def _():
    with World() as w:
        (w.t / "memory").write_text("80")
        fifth = w.foreign("DF-F", 5005)
        code = w.start(MANY_S="14", MANY_CRASH="stair_trolls", wait=400)
        after, page = words(w)
        assert w.at_once() == 7 and "Traceback" not in w.said and "already at work" not in w.said, w.said[-3000:]
        for n in range(2, 8):
            assert json.loads((w.t / "docs" / f"DFBench-{n}" / "config.json").read_text())["dfhack_port"] == 5089 + n
        for name in A.ORDER:
            assert f"\n{name}: " in after or f"\n{name}-again: " in after, (name, after)
        assert "stair_trolls-again: no verdict" in after and "How the armies pair is read" in after and "NOT PLAYED" not in page, after
        assert code == 2 and fifth.poll() is None and [x for x in w.left() if x[0] != fifth.pid] == [], (code, w.left())
        (w.t / "said").write_text("")
        w.start("--check", wait=60)
        assert "of 1 jobs" in w.said and "Now: stair_trolls" in w.said, w.said          # (the one that crashed twice)


@night_test("one to six at once: --games N holds, and with little memory one plays alone")
def _():
    with World() as w:
        (w.t / "memory").write_text("80")
        short = ["gate_beast", "dry_gate", "reserve_beasts", "beast_choke", "brook_edge", "works_forge_leak", "works_step"]
        for n in range(1, 7):
            (w.t / "said").write_text("")
            shutil.rmtree(w.t / "work" / "many-games", ignore_errors=True)
            code = w.start("--games", str(n), "--jobs", *short[:n + 1], MANY_S="9" if n > 3 else "4", wait=200)
            assert code == 0 and w.at_once() == n, (n, code, w.at_once(), w.said[-2500:])
        (w.t / "said").write_text("")
        shutil.rmtree(w.t / "work" / "many-games", ignore_errors=True)
        (w.t / "memory").write_text("9.5")
        assert w.start("--jobs", *short[:3], wait=200) == 0 and w.at_once() == 1 and "is what the memory holds now" in w.said, w.said


@night_test("the games before still play, in either window: it waits for both, then begins; Ctrl+C closes only its own")
def _():
    with World() as w:
        (w.t / "memory").write_text("80")
        hold = "import sys, time; sys.path.insert(0, sys.argv[1]); import util; from pathlib import Path; f = util.folder_lock(Path(sys.argv[2])); print(bool(f), flush=True); time.sleep(600)"
        others = []
        for base in ("many-games", "more/many-games"):
            (w.t / "work" / base).mkdir(parents=True)
            others.append(subprocess.Popen([sys.executable, "-c", hold, str(ROOT / "brain"), str(w.t / "work" / base)], stdout=subprocess.PIPE, text=True))
            assert others[-1].stdout.readline().strip() == "True"
        w.procs += others
        p = w.start(MANY_S="60")
        w.until(lambda: "still at play" in w.said)
        others[0].kill()
        time.sleep(3)
        assert "=====" not in w.said, w.said
        others[1].kill()
        w.until(lambda: w.said.count("===== Place") >= 2)
        third = subprocess.run([sys.executable, "-c", hold.replace("time.sleep(600)", ""), str(ROOT / "brain"), str(w.t / "work" / "more/many-games")], capture_output=True, text=True)
        assert third.stdout.strip() == "False"                         # (places 5 to 7 are this window's now)
        p.send_signal(signal.SIGINT)
        assert p.wait(90) == 2 and w.left() == [], w.left()
        assert "stopped by hand" in words(w)[1]


if __name__ == "__main__":
    finish()
