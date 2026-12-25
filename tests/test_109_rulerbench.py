"""(0.109) The scenario bench's ruler set: brain/scenario_ruler.py and its places in scenario_bench.py.

No game and no model: whole made-up runs, the real ruler loop in a process of its own under the
bench's settings (tests/ruler_fake.py's fort), and the real call path with the model that hangs.

    python tests/test_109_rulerbench.py
"""

from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import scenario_bench as SB  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_health as SH  # noqa: E402
import scenario_ruler as SRU  # noqa: E402

DAY = 1200


def quiet(*_a):
    pass


def play(name, how="pass", days=None, **script):
    return SF.play(name, how, days=days, script=script, log=quiet)


# A fort of tests/ruler_fake.py under the real loop, in the process the bench would start: argv = logs, days, call_s
FORT = r'''
import json, os, sys, time
from pathlib import Path
from types import SimpleNamespace
root, logs, days, call_s = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4])
sys.path[:0] = [str(root / "brain"), str(root / "tests")]
import scenario_ruler
scenario_ruler.install(logs, root / "brain" / "scenario_bench.py")
import features, overseer_cycle, tokens, dfhack
import ruler_loop as L
from ruler_fake import World
tokens.configure_pc(dfhack.read_config())
own = features.FEATURES["ruler"]["config"]
fort = logs / "forts" / "k"
fort.mkdir(parents=True, exist_ok=True)

class Fort(World):
    dug = {1: 0, 2: 0}
    def state(self):
        s = super().state()
        day = (self.now - 250 * 403200) // 1200
        busy = day % 60 >= 30
        rows = [dict(id=1, kind="bedrooms", phase="dig", dig=dict(dug=day * 10, total=10 ** 6))]
        if busy:
            rows.append(dict(id=2, kind="temple", phase="dig", ruler=True, dig=dict(dug=day * 3, total=10 ** 6)))
        s["projects"] = {"open": rows}
        if day > 5 and os.environ.get("FORT_DANGER"):
            s["projects"]["ruler_danger"] = os.environ["FORT_DANGER"]
        ov.LAST_FORT.update(key="k", date=s["date"], acting=True)
        return s
ov = SimpleNamespace(LAST_FORT={}, fort_key=lambda s: "k", JOURNAL=fort / "journal.jsonl", STOP_FILE=logs / "STOP", say=lambda *a: None)
overseer_cycle._ov = ov
w = Fort().install()
w.cfg.update({k: v for k, v in own.items() if k.startswith("ruler_")}, ruler_call_s=call_s)
print("up", flush=True)
end = time.monotonic() + 60
for d in range(days):
    now, (_, ps) = w.now, w.day()
    with ov.JOURNAL.open("a") as f:
        for p in ps:
            f.write(json.dumps(dict(kind="decision", rule=p.rule, action=p.action, result=dict(ok=True, project_id=50 + d, ruler=True))) + "\n")
    if call_s < 100:                 # the hanging call: real seconds count
        time.sleep(0.05)
        if d > 30 and time.monotonic() > end:
            break
'''


@contextlib.contextmanager
def slot(name, theirs=None, spend=False):
    """A slot's folder with the run's settings written as Slot.start_ai writes them."""
    import dfhack
    with tempfile.TemporaryDirectory(prefix="dfai-rb-", ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        (tmp / "DF-AI-B").mkdir()
        cfg = tmp / "DF-AI-B" / "config.json"
        cfg.write_text(json.dumps({"df_launch": "x", **(theirs or {})}), encoding="utf-8")
        s = SB.Slot(tmp / "DF-AI-B", tmp / "DF", "region4", name, spend=spend)
        s.rundir.mkdir(parents=True)
        was, dfhack.CONFIG_PATH = dfhack.CONFIG_PATH, cfg
        try:
            yield s, cfg
        finally:
            dfhack.CONFIG_PATH = was


def fort(s, days, call_s=180.0, danger="", **kw):
    env = {**os.environ, "DFAI_LOG_DIR": str(s.rundir), "HOME": str(s.slot), "LOCALAPPDATA": str(s.slot),
           "FORT_DANGER": danger}
    return subprocess.Popen([sys.executable, "-c", FORT, str(ROOT), str(s.rundir), str(days), str(call_s)], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **kw)


def judged(name, ev, days=None):
    """The judge on a calm fort's facts and this evidence."""
    base = {"year": 250, "tick": 0, "citizens": [1, 2, 3], "soldiers": [], "stock": {"drink": 30, "food": 30}, "outside": [],
            "beyond": [], "entrances": [], "staged": [], "dangers": []}
    tr = SD.Track(SD.SCENARIOS[name], None, base)
    for d in range(1, (days or SD.SCENARIOS[name]["days"]) + 1):
        tr.update({**base, "tick": d * DAY})
    return SD.judge(tr, {"cycles": 50, "errors": 0, "restarts": 0, "ruler": ev}, final=True)


# --- the settings: config.json is never written -----------------------------------------------------

@test("config.json: no run writes it; each arm's own keys reach only the run's folder; a real purse only for ruler_live")
def _():
    want = {"ruler_off": "off", "ruler_scripted": "scripted", "ruler_hang": "live", "ruler_live": "live"}
    for name, mode in want.items():
        with slot(name, {"ruler_mode": "live", "ruler_dir": "the PC's"}, spend=True) as (s, cfg):
            before = SB.stamps(cfg.parent.parent / "DF-AI-B")["config.json"], cfg.read_bytes()
            s.ruler_settings()
            assert (SB.stamps(cfg.parent)["config.json"], cfg.read_bytes()) == before
            d = SRU.read_settings(s.rundir)
            assert d["config"]["ruler_mode"] == mode, (name, d)
            own = str(s.rundir.resolve())
            if name == "ruler_live":
                assert not {"ruler_dir", "pc_token_file"} & set(d["config"]) and d["live"] and not d["hang"], d
            else:
                assert d["config"]["ruler_dir"].startswith(own) and d["config"]["pc_token_file"].startswith(own), d
            assert d["hang"] is (name == "ruler_hang"), d


@test("a scenario that is not about the ruler never runs with a live one; any other mode of yours stays; no settings: off")
def _():
    for theirs, want in (("live", {"ruler_mode": "off"}), ("scripted", {}), (None, {})):
        with slot("goblins", {"ruler_mode": theirs} if theirs else None) as (s, _cfg):
            s.ruler_settings()
            assert SRU.read_settings(s.rundir)["config"] == want, theirs
            (s.rundir / SRU.CONFIG_FILE).write_text('{"config": {"ruler_mode": "li')
            assert SRU.read_settings(s.rundir)["config"] == {"ruler_mode": "off"}


@test("the overseer killed in the middle: config.json is as you wrote it, and the next plain start reads yours")
def _():
    with slot("ruler_scripted", {"ruler_mode": "off", "ruler_max_open": 1}) as (s, cfg):
        s.ruler_settings()
        before, stamp = cfg.read_bytes(), cfg.stat().st_mtime_ns
        p = fort(s, 10 ** 6)
        assert p.stdout.readline().strip() == "up", p.stderr.read()
        while not SRU._rows(s.rundir / SRU.WATCH) and p.poll() is None:      # (a whole line, not just the file)
            time.sleep(0.02)
        p.kill()
        p.communicate()
        assert SRU._rows(s.rundir / SRU.WATCH)[0]["mode"] == "scripted"
        assert cfg.read_bytes() == before and cfg.stat().st_mtime_ns == stamp
        import dfhack
        assert dfhack.read_config()["ruler_mode"] == "off"


@test("the bench's _overseer lays the settings first: before the overseer or a feature is imported")
def _():
    with slot("ruler_scripted") as (s, _cfg):
        s.ruler_settings()
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import scenario_bench as SB, scenario_ruler as R\n"
                "real = R.install\n"
                "def install(*a):\n    assert not {'overseer', 'features', 'backup', 'planner'} & set(sys.modules); return real(*a)\n"
                "R.install = install\n"
                "import types; o = types.ModuleType('overseer'); o.PLANNER_CONFIG = {}\n"
                "def main():\n    import planner, features; print(features.FEATURES['ruler']['config']['ruler_mode']); return 7\n"
                "o.main = main\n"
                "import builtins; real_import = builtins.__import__\n"
                "def imp(name, *a, **k):\n    if name == 'overseer': return o\n    return real_import(name, *a, **k)\n"
                "builtins.__import__ = imp\n"
                "sys.exit(SB._overseer([]))")
        r = subprocess.run([sys.executable, "-c", code, str(ROOT / "brain")], capture_output=True, text=True, timeout=60,
                           env={**os.environ, "DFAI_LOG_DIR": str(s.rundir)})
        assert r.returncode == 7 and r.stdout.split() == ["scripted"], (r.stdout, r.stderr)


# --- tokens only when asked --------------------------------------------------------------------------

@test("ruler_live: refused everywhere without --spend-tokens, before anything starts; left out of `all`")
def _():
    where = ["--slot-dir", "a", "--game-dir", "b", "--save", "c"]
    assert SB.main(["run", "--scenario", "ruler_live", *where, "--out", "x.json"]) == 3
    assert SB.main(["batch", "--scenarios", "smoke", "ruler_live", *where, "--out-dir", "x"]) == 3
    with tempfile.TemporaryDirectory() as tmp:
        slots = Path(tmp) / "slots.json"
        slots.write_text(json.dumps([{"slot_dir": "a", "game_dir": "b", "save": "c"}]))
        assert SB.main(["batch", "--scenario", "ruler_live", "--slots", str(slots), "--out-dir", "x"]) == 3
        seen = []
        real, SB.one_slot = SB.one_slot, lambda a, names, popen: seen.append(names) or 0
        try:
            for more in ([], ["--spend-tokens"]):
                assert SB.main(["batch", "--scenarios", "all", *where, "--out-dir", tmp, *more]) == 0
        finally:
            SB.one_slot = real
        assert "ruler_live" not in seen[0] and "ruler_scripted" in seen[0] and "ruler_live" in seen[1], seen
    cmd = SB.run_cmd("ruler_live", {"slot_dir": "a", "game_dir": "b", "save": "c"}, Path("o"), None, {}, True)
    assert "--spend-tokens" in cmd
    assert "--spend-tokens" not in SB.run_cmd("smoke", {"slot_dir": "a", "game_dir": "b", "save": "c"}, Path("o"), None, {}, True)
    with slot("ruler_live") as (s, _cfg):                       # and the slot itself, whoever made it
        try:
            s.start_ai()
        except SB.Void as e:
            assert "--spend-tokens" in str(e) and not (s.rundir / SRU.CONFIG_FILE).exists() and s.keeper is None
        else:
            raise AssertionError("started")


# --- the real loop under the bench -----------------------------------------------------------------------

@test("the real loop, scripted, 200 days: leases, steps, both dig paces and the cycle times read from its own logs; off: nothing")
def _():
    with slot("ruler_scripted") as (s, _cfg):
        s.ruler_settings()
        out, err = fort(s, 200).communicate(timeout=120)
        assert "Traceback" not in err, err
        ev = s.ruler()
        assert ev["modes"] == ["scripted"] and ev["cycles"] == 200, ev
        assert ev["opened"] and ev["opened"][0]["by"] == "scripted" and ev["steps"]["sent"].get("start_project"), ev
        assert [r for r in ev["closed"] if r["result"] == "met" and r["did"]], ev["closed"]
        d = ev["dig"]
        assert d["with"] == d["without"] == 10 and 2.8 <= d["ruler"] <= 3 and d["days_with"] > 60 < d["days_without"], d
        assert ev["times"]["none"]["cycles"] == 200 and ev["times"]["call"]["cycles"] == 0 and ev["tokens"] == 0, ev["times"]
        got = judged("ruler_scripted", ev)
        assert got[0] == "pass" and "met" in got[1][0], got
        assert (s.rundir / "ruler").is_dir()                 # (the spotlight's file: the run's own)
    with slot("ruler_off", {"ruler_mode": "scripted"}) as (s, _cfg):
        s.ruler_settings()
        out, err = fort(s, 60).communicate(timeout=120)
        ev = s.ruler()
        assert ev["modes"] == ["off"] and not ev["opened"] and not ev["steps"]["sent"] and ev["dig"]["without"] == 10, (ev, err)
        assert judged("ruler_off", ev)[0] == "pass", judged("ruler_off", ev)


@test("the real call path with the model that hangs: no cycle waits, the call is given up, the PC's own token file untouched")
def _():
    with slot("ruler_hang", {"strategist_backend": "api"}) as (s, cfg):
        s.ruler_settings()
        out, err = fort(s, 120, 3.0).communicate(timeout=150)
        assert "Traceback" not in err, err
        ev = s.ruler()
        assert ev["hangs"] == 1 and sum(ev["no_answer"].get(k, 0) for k in SRU.GIVEN_UP) == 1 and ev["answers"] == 0, ev
        assert ev["times"]["call"]["cycles"] > 10 and ev["times"]["call"]["gap_s_max"] < 2, ev["times"]
        ev["times"]["call"]["held_ms"] = min(ev["times"]["call"]["held_ms"], 40)          # (a busy box is no fault of the ruler's)
        assert judged("ruler_hang", ev)[0] == "pass", judged("ruler_hang", ev)
        assert json.loads((s.rundir / "ruler" / "tokens-today.json").read_text())["used"] > 0
        assert not [p for p in s.slot.rglob("tokens-today.json") if s.rundir not in p.parents]


# --- the judges ---------------------------------------------------------------------------------------------

@test("ruler_scripted begins with works that end within its days, whatever its run id: the charter is named, not drawn")
def _():
    import ruler_catalog as cat
    import ruler_charter
    sc = SRU.SCENARIOS["ruler_scripted"]
    plan = ruler_charter.EXAMPLES[sc["ruler"]["ruler_charter"]]["plan"]
    assert all(cat.TABLE[k][3][3] <= sc["days"] / 2 and cat.TABLE[k][2] <= sc["days"] for k in plan), plan


@test("ruler_scripted: no lease, no step taken, a slowed dig, nothing kept: each a fail; nothing seen, or no lease's end: void")
def _():
    for script, how, word in (({"opened": 0}, "fail", "no lease was opened"), ({"sent": 0}, "fail", "no step"),
                              ({"dig_with": 12.0}, "fail", "slowed the fort's"), ({"result": "missed"}, "fail", "no promise was kept"),
                              ({"result": "stopped"}, "fail", "no promise"), ({"result": "danger"}, "void", "its own end"),
                              ({"result": None}, "void", "its own end"), ({"mode": "off"}, "void", "did not run as scripted"),
                              ({"drink_end": 1}, "fail", "drink"), ({"die": [(50, 20)], "cause": "THIRST"}, "fail", "neglect"),
                              ({"errors": 1}, "fail", "error"), ({"result": "met"}, "pass", "1 met")):
        r = play("ruler_scripted", **script)
        assert r["outcome"] == how and word in " ".join(r["reasons"]), (script, r["outcome"], r["reasons"])
    ev = SF.FakeSlot("ruler_scripted").ruler()
    ev["closed"][0].update(result="met", did=0)              # reached, but the everyday rules did it
    assert judged("ruler_scripted", ev)[0] == "void", judged("ruler_scripted", ev)
    assert judged("ruler_scripted", None)[0] == "void" and judged("ruler_scripted", {**ev, "cycles": 0})[0] == "void"


@test("too little digging on one side: told, not guessed")
def _():
    ev = SF.FakeSlot("ruler_scripted").ruler()
    ev["dig"]["levels"].update({"with": 1.0, "days_with": 4.0, "tiles_with": 4})
    got = judged("ruler_scripted", ev)
    assert got[0] == "pass" and "can't be told from this run alone" in " ".join(got[1]), got


@test("(0.109.3) a lease the danger held back: no refusal is sent any more, so the days and the reason come from the cycles, into the verdict")
def _():
    with slot("ruler_scripted") as (s, _cfg):
        s.ruler_settings()
        out, err = fort(s, 200, danger="a danger is about").communicate(timeout=120)
        ev = s.ruler()
        assert ev["opened"] and "start_project" not in ev["steps"]["sent"] and not ev["steps"]["refused_n"], (ev, err)
        assert list(ev["danger"]) == ["the game's side: a danger is about"] and ev["danger"][next(iter(ev["danger"]))] > 150, ev["danger"]
    told = "days for danger, most: the game's side: a danger is about"
    for sent, want in (({}, "fail"), ({"give_room": 1}, "void")):           # (a decree's step counts as one)
        ev["steps"]["sent"] = sent
        got = judged("ruler_scripted", ev)
        assert got[0] == want and told in " ".join(got[1]), got
    got = judged("ruler_scripted", {**ev, "opened": []})
    assert got[0] == "fail" and told in got[1][0], got
    ev.pop("danger")                                         # (a result of an older bench)
    assert told not in " ".join(judged("ruler_scripted", ev)[1])


@test("ruler_hang: a cycle that waited, slower cycles, a call never given up: fails; a model never asked: void")
def _():
    def run(on=None, **more):
        ev = {**SF.FakeSlot("ruler_hang").ruler(), **more}
        ev["times"]["call"].update(on or {})
        return judged("ruler_hang", ev)
    assert run()[0] == "pass", run()
    # the fault itself: the loop waits out the whole call, so hardly a cycle stands beside it
    assert run({"cycles": 2, "gap_s": 180.0, "gap_s_max": 180.0})[0] == "fail"
    assert run({"gap_s": 25.0})[0] == "fail" and run({"held_ms": 400.0})[0] == "fail"
    assert run(no_answer={})[0] == "fail" and run(answers=1)[0] == "fail"
    assert run(hangs=0)[0] == "void" and run({"cycles": 2})[0] == "void"


@test("ruler_live: the tokens are in the verdict and the numbers; no answer: void with the reason")
def _():
    r = play("ruler_live", tokens=9300)
    assert r["outcome"] == "pass" and "9,300 tokens in 2 answer(s) (council 9,300)" in " ".join(r["reasons"]), r["reasons"]
    assert r["health"]["tokens"] == 9300 and "tokens its answers cost" in SH.table(r["health"])
    ev = {**SF.FakeSlot("ruler_live").ruler(), "answers": 0, "no_answer": {"daily budget": 3}}
    assert judged("ruler_live", ev) == ("void", ["no answer of the model came: daily budget"])


def row(day, *open_):
    return {"tick": day * DAY, "open": [dict(zip(("id", "phase", "dug", "total", "ruler"), p)) for p in open_]}


@test("the dig's pace: a level furnished since counts whole; days without a dig, a jump back and a long gap don't count")
def _():
    rows = [row(0, (1, "dig", 0, 100, False)), row(1, (1, "dig", 10, 100, False)), row(1, (1, "dig", 10, 100, False)),
            row(2, (1, "dig", 30, 100, False), (9, "dig", 0, 50, True)), row(4, (1, "dig", 40, 100, False), (9, "dig", 8, 50, True)),
            row(5, (1, "furnish", None, None, False), (9, "dig", 9, 50, True)), row(6, (9, "dig", 9, 50, True)),
            row(20, (2, "dig", 0, 60, False)), row(19, (2, "dig", 50, 60, False)), {"tick": None}]
    d = SRU.pace(rows)
    assert (d["without"], d["days_without"]) == (15.0, 2.0), d
    assert (d["with"], d["days_with"]) == (23.3, 3.0), d        # 10 in two days, then the last 60
    assert d["ruler"] == round(9 / 4, 1) and d["ruler_days"] == 4.0, d


@test("the steps: refused, dry and the fort's own apart; a start that the game did not mark as the ruler's is not its level")
def _():
    def j(rule, a, **res):
        return {"kind": "decision", "rule": rule, "action": a, "result": res}
    start, end = {"type": "start_project"}, {"type": "finish_project"}
    got = SRU.steps([j("ruler", start, ok=True, project_id=5, ruler=True), j("ruler", start, ok=True, project_id=6, ruler=False),
                     j("ruler", start, ok=False, error="a danger is about"), j("ruler", dict(start, dry_run=True), ok=True),
                     j("build", start, ok=True, project_id=7), j("project", {**end, "project_id": 5}, ok=True),
                     j("project", {**end, "project_id": 6}, ok=True), j("project", {**end, "project_id": 7}, ok=True)])
    assert got["sent"] == {"start_project": 2} and got["refused"] == {"start_project: a danger is about": 1}, got
    assert (got["ruler_finished"], got["fort_finished"]) == (1, 2), got


# --- the pair -------------------------------------------------------------------------------------------------

def result(name, health=None, **script):
    r = play(name, **script)
    r.update(source_md5="m", played_days=200)
    r["health"].update(health or {})
    return r


@test("compare: the pair side by side in either order, and what was lost with the ruler; no pair, no such words")
def _():
    off, on = result("ruler_off"), result("ruler_scripted")
    for a, b in ((off, on), (on, off)):
        c = SH.compare(a, b)
        text = SH.compare_text(c)
        assert c["pair"]["verdict"] == "nothing lost" and "nothing lost with the ruler" in text, text
        assert "two different scenarios" not in text and "tiles a day the fort's own digs moved" in text, text
        assert "ruler_off" in text.splitlines()[0] and "1 lease(s), 1 part; 4 step(s) taken" in text, text
    c = SH.compare(off, result("ruler_scripted", {"dig_day": 20.0, "drink_per_head": 1.0}))
    assert c["pair"]["verdict"] == "lost" and len(c["pair"]["lost"]) == 2, c["pair"]
    c = SH.compare(off, dict(on, source_md5="other"))
    assert c["pair"]["verdict"] == "not known", c["pair"]
    c = SH.compare(off, result("ruler_scripted", {"dig_day": None}))
    assert c["pair"]["verdict"] == "not known" and "tiles a day" in c["pair"]["unread"][0], c["pair"]
    plain = SH.compare(play("grow"), play("grow"))
    assert "pair" not in plain and "ruler" not in SH.compare_text(plain)
    with tempfile.TemporaryDirectory() as tmp:
        paths = [Path(tmp) / n for n in ("off.json", "on.json", "c.json")]
        for p, r in zip(paths, (off, on)):
            p.write_text(json.dumps(r), encoding="utf-8")
        assert SB.main(["compare", str(paths[0]), str(paths[1]), "--out", str(paths[2])]) == 0
        assert json.loads(paths[2].read_text())["pair"]["verdict"] == "nothing lost"


if __name__ == "__main__":
    finish()
