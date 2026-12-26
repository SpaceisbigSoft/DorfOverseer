"""(0.111) The night's rehearsal (tools/night_rehearsal.py): what is in the way in plain words, a plan the night queue takes,
going on after a stop and after a crash, one page anybody can read. No game: the queue is a small stand-in.

    python tests/test_111_bench_rehearsal.py
"""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

from harness import ROOT, finish, test

sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]
import night_queue as Q  # noqa: E402
import night_rehearsal as R  # noqa: E402


class Look:
    lines: list = []

    def rows(self):
        return self.lines

    def memory(self):
        return 20.0

    def free(self, p):
        return 100.0

    def recording(self):
        return False


class Pc:
    """Documents and D: in a folder of their own; `night` plays instead of the queue."""

    def __init__(self):
        self.dir = Path(tempfile.mkdtemp(prefix="dfai-111-reh-"))
        self.docs, self.d, self.work = self.dir / "Documents", self.dir / "D", self.dir / "Work"
        slot, game = self.docs / "DFBench-0.110", self.d / "DF-Bench"
        for x in (slot / "brain", slot / "logs", game, self.d / "DF-B" / "save" / "region4", self.work):
            x.mkdir(parents=True)
        for f in ("scenario_bench.py", "scenario_long.py", "night_long.py"):
            shutil.copy2(ROOT / "brain" / f, slot / "brain" / f)
        (game / "df.exe").write_text("")
        (game / "prefs").mkdir()
        (game / "prefs" / "portable.txt").touch()
        (slot / "config.json").write_text(json.dumps({"df_launch": str(game / "df.exe"), "dfhack_port": 5090}))
        (self.d / "DF-B" / "save" / "region4" / "world.sav").write_bytes(b"x")
        self.p = R.places(self.docs, self.d, self.work)
        self.cmds, self.story = [], []

    def night(self, cmd, env, told=None):
        """story: one entry a start: {"played": {danger: outcome}, "long": result | None, "broke": bool}"""
        self.cmds.append(cmd)
        if "check" in cmd or "-Check" in cmd:
            return 0
        s, state = self.story.pop(0), Path(env["DFAI_NIGHT_STATE"])
        if "resume" in cmd:
            d = json.loads(state.read_text())
            self.until_left = d["until"] - time.time()
        else:
            plan = json.loads(Path(cmd[-1]).read_text())
            folder = Path(plan["out"]) / f"2026-{len(self.cmds):04d}-night"
            folder.mkdir(parents=True)
            d = {"phase": "running", "dir": str(folder), "until": time.time() + plan["hours"] * 3600, "plan": plan, "slots": {}}
        self.plan, folder = d["plan"], Path(d["dir"])
        if s.get("played"):
            g = folder / "T-1-gauntlet"
            g.mkdir(exist_ok=True)
            if (g / "bench.json").is_file():
                (g / "bench.json").replace(g / "bench-before.json")
            (g / "bench.json").write_text(json.dumps({"parts": [{"name": k, "outcome": v, "reasons": [f"why {k}"], "deaths": []} for k, v in s["played"].items()],
                                                      "reasons": s.get("reasons", [])}))
        if s.get("long"):
            (folder / "T-2-long").mkdir()
            (folder / "T-2-long" / "result.json").write_text(json.dumps(s["long"]))
        d["phase"] = "running" if s.get("broke") else "done"
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps(d))
        return 0

    def go(self, *argv, lines=()):
        out, look = io.StringIO(), Look()
        look.lines = list(lines)
        with contextlib.redirect_stdout(out):
            code = R.main(["--no-open", *argv], self.p, look, self.night)
        return code, out.getvalue()

    def page(self):
        return (self.p["out"] / R.PAGE).read_text(encoding="utf-8")


ALL = ["shut_out", "goblins", "wounded_out", "overseer_killed", "way_back"]
LONG = {"outcome": "done", "why": "its time was over", "years": 0.1, "deaths": 0, "game_closed": True, "source_untouched": True}
R.make_older = lambda p: "(no older version in this test)"


@test("in the way: said in plain words, nothing started; --check starts nothing either; no test game yet: what to do")
def _():
    pc = Pc()
    code, out = pc.go(lines=[(1, "Dwarf Fortress.exe", "x"), (2, "python.exe", "python keeper.py"), (3, "python.exe", "python scenario_bench.py run")])
    assert code == 3 and "Save and close every Dwarf Fortress window" in out and "press S, then Y" in out and "Another test or night" in out, out
    assert not pc.cmds and not (pc.p["out"] / "rehearsal.json").exists()
    assert pc.go("--check")[0] == 4 and not pc.cmds
    shutil.rmtree(pc.docs / "DFBench-0.110")
    pc.p = R.places(pc.docs, pc.d, pc.work)
    code, out = pc.go()
    assert code == 3 and "Start the first short game" in out, out


@test("all of it well: the night's own check first, one slot, the page says so without the bench's words; the next start is a new one")
def _():
    pc = Pc()
    pc.story = [{"played": dict.fromkeys(ALL, "pass"), "long": LONG}]
    code, out = pc.go()
    assert code == 0, out
    assert ("check" in pc.cmds[0] or "-Check" in pc.cmds[0]) and "run" in pc.cmds[1] and len(pc.cmds) == 2
    assert len(pc.plan["slots"]) == 1 and [j["kind"] for j in pc.plan["slots"][0]["jobs"]] == ["gauntlet", "long"]
    a = pc.plan["slots"][0]["jobs"][0]["args"]
    assert a[a.index("--dangers") + 1:] == ALL and int(a[a.index("--minutes") + 1]) == 30, a
    t = pc.page()
    assert "All of it went well" in t and "went well" in t and "Two soldiers locked out" in t and "The next step is a real night" in t
    assert R.PLAIN.keys() >= set(ALL)
    pc.story = [{"played": dict.fromkeys(ALL, "pass"), "long": LONG}]
    assert pc.go()[0] == 0 and json.loads((pc.p["out"] / "rehearsal.json").read_text())["starts"] == 1


@test("the plan is one the night queue takes, and the bench takes its arguments")
def _():
    pc = Pc()
    pc.story = [{"played": {}, "long": LONG}]
    pc.go()
    assert Q.check_plan(pc.plan) == [], Q.check_plan(pc.plan)
    import scenario_long
    cmd = Q.SlotRun(Q.Night(pc.plan, time.time() + 3600, pc.dir, pc.dir / "s.json"), pc.plan["slots"][0]).command(pc.plan["slots"][0]["jobs"][0], pc.dir, 57, False)
    a = scenario_long.parser("gauntlet").parse_args(cmd[cmd.index("gauntlet") + 1:])
    assert a.dangers == ALL and a.minutes == 30 and Path(a.save) == pc.p["save"], a


@test("stopped by hand: the next start plays only what is left, in the time that is left")
def _():
    pc = Pc()
    pc.story = [{"played": {"shut_out": "fail", "goblins": "pass", "wounded_out": "not played"}}]
    code, out = pc.go()
    assert code == 2 and "Not finished: 3 of 5" in out and "Double-click" in pc.page() and "not played yet" in pc.page(), out
    st = json.loads((pc.p["out"] / "rehearsal.json").read_text())
    (pc.p["out"] / "rehearsal.json").write_text(json.dumps({**st, "used": 20}))
    pc.story = [{"played": dict.fromkeys(ALL[2:], "pass"), "long": LONG}]
    code, out = pc.go()
    a = pc.plan["slots"][0]["jobs"][0]["args"]
    assert a[a.index("--dangers") + 1:] == ALL[2:] and abs(pc.plan["hours"] - 40 / 60) < 0.01, (a, pc.plan["hours"])
    assert code == 1 and "The fort did badly in 1 of 5 tests" in pc.page(), out


@test("broken off (the PC went down): taken up by the queue's own resume, its end moved on, the played ones left out")
def _():
    pc = Pc()
    pc.story = [{"played": {"shut_out": "pass"}, "broke": True}]
    code, out = pc.go()
    assert code == 1 and "did not hold" in pc.page(), out
    state = pc.p["out"] / "state" / "night.json"
    d = json.loads(state.read_text())
    import os
    old = time.time() - 9 * 3600
    d["until"] = old + 1800
    state.write_text(json.dumps(d))
    for f in [state, *Path(d["dir"]).rglob("*")]:
        os.utime(f, (old, old))
    pc.story = [{"played": dict.fromkeys(ALL[1:], "pass"), "long": LONG}]
    code, out = pc.go()
    assert "resume" in pc.cmds[-1] and 1700 < pc.until_left <= 1801, pc.until_left
    a = pc.plan["slots"][0]["jobs"][0]["args"]
    assert a[a.index("--dangers") + 1:] == ALL[1:], a
    assert code == 0 and "All of it went well" in pc.page(), out


@test("a danger that failed in the worn fort and passed alone is told so and is no fault; a changed source save is a big one")
def _():
    pc = Pc()
    pc.story = [{"played": {**dict.fromkeys(ALL, "pass"), "goblins": "fail"}, "reasons": ["failed here, passed alone: goblins"], "long": LONG}]
    assert pc.go()[0] == 0 and "well when tried again alone" in pc.page()
    pc.story = [{"played": dict.fromkeys(ALL, "pass"), "long": {**LONG, "source_untouched": False}}]
    assert pc.go()[0] == 1 and "HAS CHANGED" in pc.page() and "No real night" in pc.page()


@test("the older version out of the clone's own history: a whole test folder, or a plain reason why not")
def _():
    import importlib
    import subprocess
    real = importlib.reload(R).make_older
    R.make_older = lambda p: ""
    t = Path(tempfile.mkdtemp(prefix="dfai-111-old-"))
    p = {"older": t / "DFBench-0.109.3", "slot": t / "none"}
    if subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", R.OLDER[1]], capture_output=True).returncode:
        assert "not in this clone's history" in real(p)
        return
    said = real(p)
    assert (p["older"] / "brain" / "scenario_bench.py").is_file() and "names no game" in said, said       # (no bench folder to stand on here)
    assert "was never finished" in real(p)


if __name__ == "__main__":
    finish()
