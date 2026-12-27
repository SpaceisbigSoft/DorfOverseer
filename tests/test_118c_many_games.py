"""(0.118, many) Several test games side by side: the launcher many_games.py (it lies beside the bench's other launchers, not in this
repository) with real processes on made-up places: four places, a stand-in bench and stand-in games. One hangs, one crashes and leaves its
game, another program plays in place 1 at first, a foreign game must live through all of it. And Slot.ours() beside a game that can't be read.

    python tests/test_118c_many_games.py            DFAI_MANY=<folder of many_games.py>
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
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402

import scenario_bench as SB  # noqa: E402

REP = Path(os.environ.get("DFAI_MANY") or "/home/claude/rep118")
BESIDE = [REP, REP.parent / "rep117", REP.parent / "plan"]
HERE = (REP / "many_games.py").is_file() and os.name != "nt"
many_test = test if HERE else lambda name: (lambda f: f)

GAME = r'''#!/usr/bin/env python3
import os, socket, sys, time
s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind(("127.0.0.1", int(os.environ["DFHACK_PORT"]))); s.listen()
time.sleep(600)
'''

BENCH = r'''
import json, os, signal, subprocess, sys, time
from datetime import datetime
from pathlib import Path
if sys.argv[1:2] == ["_keeper"]:
    signal.signal(signal.SIGINT, signal.SIG_IGN); time.sleep(600)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from util import folder_lock
a = sys.argv
v = lambda k: a[a.index(k) + 1]
slot, game = Path(v("--slot-dir")), Path(v("--game-dir"))
name = v("--scenarios") if "--scenarios" in a else v("--dangers") if "--dangers" in a else a[1]
out = Path(v("--out")) if "--out" in a else Path(v("--out-dir")) / "x-batch" / f"1-{name}.json"
lock = folder_lock(slot / "logs")
if lock is None:
    print("a run is already at work here", flush=True); sys.exit(2)
rid = f"scn-{datetime.now():%Y%m%d%H%M%S}-{os.getpid():04x}"
run = slot / "logs" / "scenario-runs" / rid; run.mkdir(parents=True)
cfg = json.loads((slot / "config.json").read_text())
g = subprocess.Popen([cfg["df_launch"]], env={**os.environ, "DFHACK_PORT": str(cfg["dfhack_port"])}, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
k = subprocess.Popen([sys.executable, __file__, "_keeper"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print(f"--- 1 of 1: {name}", flush=True)
if name in os.environ.get("MANY_CRASH", "").split(","):
    time.sleep(2); os._exit(9)
if name in os.environ.get("MANY_HANG", "").split(","):
    signal.signal(signal.SIGINT, signal.SIG_IGN); time.sleep(600)
end, why, said = time.time() + float(os.environ.get("MANY_S", "3")), "pass", "fine"
while time.time() < end:
    if g.poll() is not None:
        why, said = "void", "the game closed"; break
    if (run / "stop-run").exists():
        why, said = "void", "stopped by hand"; break
    time.sleep(0.1)
k.kill(); g.kill(); g.wait()
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({"scenario": name, "outcome": why, "reasons": [said], "run_id": rid, "logs": str(run)}))
print(f"{name}: {why.upper()}: {said}", flush=True)
sys.exit({"pass": 0, "void": 2}[why])
'''

DRIVER = r'''
import json, os, sys
from pathlib import Path
t = Path(sys.argv[1]); sys.path[:0] = json.loads(sys.argv[2])
import many_games as M
M.STAGGER_S, M.LOOK_S, M.TICK_S, M.CLOSE_S, M.LOST_S, M.AGAIN_MIN = 0.6, 0.4, 0.1, 1, 30, 0.01
M.GRACE_MIN = float(os.environ.get("MANY_GRACE", "0.05"))
class PC(M.PC):
    def rows(self):
        out = []
        for pid, name, line in super().rows():
            out.append((pid, "Dwarf Fortress.exe" if line.endswith("Dwarf Fortress.exe") else name, line))
        return out
    def memory(self): return float((t / "memory").read_text())
    def takes(self, pid): return 4.0
    def disk(self, p): return 500.0
real = M.list_0117
def jobs():
    out = real()
    for j in out: j.limit = float(os.environ.get("MANY_LIMIT", "1"))
    return out
M.LISTS["0.117"] = jobs
sys.exit(M.main(sys.argv[3:], M.places(t / "docs", t / "D", t / "work"), PC()))
'''


class World:
    def __enter__(self):
        self.t = t = Path(tempfile.mkdtemp(prefix="many-"))
        (t / "memory").write_text("40")
        self.save = t / "D" / "DF-B" / "save" / "region4"
        for d in (self.save, t / "D" / "DF-B" / "first-save" / "region4", t / "D" / "DF-B" / "old-saves" / "x" / "y"):
            d.mkdir(parents=True)
            (d / "world.sav").write_text("w")
        self.game(t / "D" / "DF-B")
        self.game(t / "D" / "DF-F")
        self.game(t / "D" / "DF-Bench")
        for slot, game, port in (("DF-AI-B", "DF-B", 5001), ("DFBench-0.110", "DF-Bench", 5090)):
            (t / "docs" / slot / "logs").mkdir(parents=True)
            (t / "docs" / slot / "lua").mkdir()
            (t / "docs" / slot / "lua" / "ai-bridge.lua").write_text("")
            (t / "docs" / slot / "config.json").write_text(json.dumps({"dfhack_run": "x", "dfhack_port": port, "df_launch": str(t / "D" / game / "Dwarf Fortress.exe")}))
        (t / "D" / "DF-Bench" / "dfhack-config").mkdir()
        (t / "D" / "DF-Bench" / "dfhack-config" / "script-paths.txt").write_text(f"+{t / 'docs' / 'DFBench-0.110' / 'lua'}\n")
        (t / "work").mkdir()
        with zipfile.ZipFile(t / "work" / "code-0.117-x.zip", "w") as z:
            for top in ("brain", "tools"):
                for f in (ROOT / top).glob("*.py"):
                    z.writestr(f"{top}/{f.name}", BENCH if f.name == "scenario_bench.py" else f.read_text(encoding="utf-8"))
            z.writestr("lua/ai-bridge.lua", "")
            z.writestr("docs/unseen.md", "")
        (t / "driver.py").write_text(DRIVER)
        self.procs = []
        return self

    def game(self, d):
        (d / "prefs").mkdir(parents=True)
        (d / "prefs" / "portable.txt").write_text("")
        (d / "Dwarf Fortress.exe").write_text(GAME)
        (d / "Dwarf Fortress.exe").chmod(0o755)

    def start(self, *args, wait=None, **env):
        p = subprocess.Popen([sys.executable, str(self.t / "driver.py"), str(self.t), json.dumps([str(b) for b in BESIDE]), "--list", "0.117", *args],
                             env={**os.environ, **env}, stdout=(self.t / "said").open("a"), stderr=subprocess.STDOUT, start_new_session=True)
        self.procs.append(p)
        return p if wait is None else p.wait(wait)

    def foreign(self, folder, port):
        p = subprocess.Popen([str(self.t / "D" / folder / "Dwarf Fortress.exe")], env={**os.environ, "DFHACK_PORT": str(port)}, start_new_session=True)
        self.procs.append(p)
        return p

    @property
    def said(self):
        return (self.t / "said").read_text(errors="replace")

    def out(self):
        return sorted(p for p in (self.t / "work" / "many-games").iterdir() if p.is_dir())[-1]

    def left(self):
        """Every process of this world still there: (pid, line)."""
        got = []
        for p in Path("/proc").glob("[0-9]*"):
            try:
                line = (p / "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
                state = (p / "stat").read_text().rpartition(")")[2].split()[0]
            except OSError:
                continue
            if str(self.t) in line and state != "Z":
                got.append((int(p.name), line.strip()))
        return got

    def until(self, what, s=40):
        end = time.time() + s
        while time.time() < end:
            if what():
                return True
            time.sleep(0.1)
        raise AssertionError("waited in vain\n" + self.said[-3000:])

    def __exit__(self, *a):
        for pid, _l in self.left():
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        for p in self.procs:
            p.wait(10)
        shutil.rmtree(self.t, ignore_errors=True)


@many_test("four places: a hung one is ended, a crashed one's game too and it is played again; place 1 joins after the other program; the foreign game lives")
def _():
    with World() as w:
        fifth = w.foreign("DF-F", 5005)
        (w.t / "work" / "eighth_game_0116.py").write_text("import time; time.sleep(9)")
        eighth = subprocess.Popen([sys.executable, str(w.t / "work" / "eighth_game_0116.py")])
        w.procs.append(eighth)
        p = w.start(MANY_CRASH="works_power", MANY_HANG="reserve", MANY_LIMIT="0.15")
        w.until(lambda: "Place 1:" in w.said and "waiting" in w.said.split("Place 1:")[-1] or eighth.poll() is not None)
        assert eighth.poll() is not None and "===== Place 1" not in w.said, w.said
        code = p.wait(180)
        said, out = w.said, w.out()
        assert code == 2, (code, said[-3000:])
        assert fifth.poll() is None, "the foreign game was closed"
        assert [x for x in w.left() if x[0] != fifth.pid] == [], w.left()
        assert "===== Place 1:" in said and "4 at once" in said, said
        assert (out / "works_power-again" / "window.log").is_file() and "ended by force" in (out / "reserve" / "window.log").read_text()
        assert "already at work here" not in said and "Traceback" not in said, said
        page = (out / "game-read.txt").read_text()
        assert "works_leak" not in page and re.search(r"cavern +place \d .*passed", page) and "others" not in page.split("\n")[0], page[:2000]
        for n in (2, 3, 4):
            g = w.t / "D" / f"DF-Bench{n}"
            assert not (g / "first-save").exists() and not (g / "old-saves").exists() and list((g / "save").iterdir()) == []
            assert json.loads((w.t / "docs" / f"DFBench-{n}" / "config.json").read_text())["dfhack_port"] == 5089 + n
            assert not (w.t / "docs" / f"DFBench-{n}" / "logs" / "many-own.json").exists()
        beside = json.loads((out / "cavern" / "beside.json").read_text())
        assert beside["games_at_once"]["others_most"] >= 1 and beside["games_at_once"]["ours_most"] >= 2, beside


@many_test("Ctrl+C and the stop file: every game of its own is closed, the page written, the foreign game lives")
def _():
    with World() as w:
        fifth = w.foreign("DF-F", 5005)
        for how in ("key", "file"):
            (w.t / "said").write_text("")
            p = w.start("--games", "2", MANY_S="60", MANY_GRACE="1")
            w.until(lambda: w.said.count("===== Place") >= 2)
            time.sleep(1.5)
            assert w.said.count("===== Place") == 2, w.said
            if how == "key":
                p.send_signal(signal.SIGINT)
            else:
                assert w.start("--stop", wait=30) == 4
            assert p.wait(60) == 2, w.said
            assert fifth.poll() is None and [x for x in w.left() if x[0] != fifth.pid] == [], (how, w.left())
            page = (w.out() / "game-read.txt").read_text()
            assert "stopped by hand" in page and page.count("NOT PLAYED") >= 10, page[:1500]


@many_test("memory: what the running games will still take is set aside; the next begins when there is more")
def _():
    with World() as w:
        (w.t / "memory").write_text("9.5")
        p = w.start(MANY_S="8")
        w.until(lambda: "is what the memory holds now" in w.said)
        assert w.said.count("===== Place") == 1, w.said
        (w.t / "memory").write_text("40")
        w.until(lambda: w.said.count("===== Place") >= 3)
        p.send_signal(signal.SIGINT)
        p.wait(60)


@many_test("a window that was closed: the next start ends what was written down then, and nothing else in place 1")
def _():
    with World() as w:
        p = w.start(MANY_S="60")
        w.until(lambda: w.said.count("===== Place") >= 2)
        book = w.t / "docs" / "DFBench-0.110" / "logs" / "many-own.json"
        w.until(lambda: any(len(json.loads(b.read_text())) == 3 for b in w.t.glob("docs/*/logs/many-own.json")))
        os.killpg(p.pid, signal.SIGKILL)
        p.wait(10)
        for pid, line in w.left():                                     # place 1: another program's game now, its number not in the book
            if "/DF-Bench/" in line or "DFBench-0.110" in line:
                os.kill(pid, signal.SIGKILL)
        other = w.foreign("DF-Bench", 5095)
        book.write_text(json.dumps([[other.pid, 1, "Dwarf Fortress.exe"]]))      # (a number given again: another beginning)
        (w.t / "said").write_text("")
        p = w.start(MANY_S="60")
        w.until(lambda: w.said.count("===== Place") >= 2)
        assert "left by an earlier start" in w.said and other.poll() is None, w.said
        p.send_signal(signal.SIGINT)
        p.wait(60)
        assert other.poll() is None and "===== Place 1" not in w.said, w.said


@many_test("stopped while a place is being copied: the next start takes the half copy away and makes it whole; a folder nobody knows is not touched")
def _():
    with World() as w:
        half, unknown = w.t / "D" / "DF-Bench2", w.t / "D" / "DF-Bench3"
        for d in (half, unknown):
            d.mkdir()
            (d / "x").write_text("")
        (w.t / "docs" / "DFBench-2").mkdir()
        (w.t / "docs" / "DFBench-2" / "many-being-made.json").write_text("{}")
        assert w.start("--jobs", "slabs", "cavern", MANY_S="1", wait=100) == 0, w.said
        assert not (half / "x").exists() and (half / "Dwarf Fortress.exe").is_file(), w.said
        assert (unknown / "x").exists() and not (unknown / "Dwarf Fortress.exe").exists(), w.said


@many_test("--check writes nothing and says how many")
def _():
    with World() as w:
        before = sorted(str(p) for p in w.t.rglob("*") if p.name != "said")
        assert w.start("--check", wait=60) == 4, w.said
        assert "4 game(s) would play at once now, of 15 jobs" in w.said, w.said
        assert sorted(str(p) for p in w.t.rglob("*") if p.name != "said") == before


class Proc:
    pid = 77

    def poll(self):
        return None


def ours(pids, port):
    s = SB.Slot.__new__(SB.Slot)
    s.proc, s.pids, s.listener = Proc(), lambda: pids, lambda: port
    was, SB.time.sleep = SB.time.sleep, lambda n: None
    try:
        s.ours()
        return True
    except SB.Void:
        return False
    finally:
        SB.time.sleep = was


@test("ours(): another place's game that can't be read (it hangs in its error window) doesn't void this one's run; any other doubt still does")
def _():
    assert ours(None, 77) and ours([77], 77)
    assert not ours(None, 78) and not ours(None, None) and not ours([77, 78], 77) and not ours([77], 78) and not ours([], 77)


if __name__ == "__main__":
    finish()
