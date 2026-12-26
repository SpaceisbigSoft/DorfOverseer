"""(0.117) A night of tests on one start: the plan docs/night-plan-0117.json as the queue would check it, a plan's slips told
before the night and not by a void job, the slots made ready, four games side by side of which one hangs, one crashes and one
never opens, and the morning page that says which fort was which. Linux for the four games.

    python tests/test_117_nightq_night.py
"""

from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path, PureWindowsPath

from harness import ROOT, finish, skip, test

sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools"), str(ROOT / "tests")]
import morning  # noqa: E402
import morning_night  # noqa: E402
import night_plan  # noqa: E402
import night_queue as Q  # noqa: E402
import night_slots  # noqa: E402

PLAN = json.loads((ROOT / "docs" / "night-plan-0117.json").read_text(encoding="utf-8"))


@contextlib.contextmanager
def pc(plan):
    """The plan on a made-up PC: the same folder names below a temporary one, forts D and E, B's save, DFBench-0.110 as it is."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp, p = Path(tmp).resolve(), copy.deepcopy(plan)

        def at(v):
            w = PureWindowsPath(v)
            return tmp / w.drive[0] / Path(*w.parts[1:])
        p["out"] = str(at(p["out"]))
        for s in p["slots"]:
            for k in ("slot_dir", "game_dir", "save", "from"):
                if s.get(k):
                    s[k] = str(at(s[k]))
        (at("D:\\DF-B\\save\\region4")).mkdir(parents=True)
        (at("D:\\DF-B\\save\\region4") / "world.sav").write_bytes(b"x")
        for letter, port in (("D", 5030), ("E", 5040)):
            fort, game = at(f"C:\\Users\\skulr\\Documents\\DF-AI-{letter}"), at(f"D:\\DF-{letter}")
            for d in (fort / "lua", fort / "logs", game / "prefs", game / "save" / "autosave 1", game / "dfhack-config"):
                d.mkdir(parents=True)
            (fort / "lua" / "ai-bridge.lua").touch()
            (game / "prefs" / "portable.txt").touch()
            (game / "df.exe").touch()
            (game / "dfhack-config" / "script-paths.txt").write_text(f"+{fort / 'lua'}\n")
            (fort / "config.json").write_text(json.dumps({"df_launch": str(game / "df.exe"), "dfhack_port": port}))
        g = p["slots"][0]
        for d in (Path(g["slot_dir"]) / "logs", Path(g["game_dir"]) / "prefs", Path(g["game_dir"]) / "dfhack-config"):
            d.mkdir(parents=True)
        (Path(g["game_dir"]) / "prefs" / "portable.txt").touch()
        (Path(g["slot_dir"]) / "config.json").write_text(json.dumps({"df_launch": str(Path(g["game_dir"]) / "df.exe"), "dfhack_port": 5090}))
        yield tmp, p


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        return fn(*a, **k), out.getvalue()


@test("the plan of this night: its slots are made out of nothing, twice over; then the queue's own check finds nothing wrong in it")
def _():
    with pc(PLAN) as (tmp, p):
        f = tmp / "plan.json"
        f.write_text(json.dumps(p))
        forts = {x: x.read_bytes() for x in tmp.rglob("*") if x.is_file() and "DFBench" not in str(x) and "DF-Night" not in str(x) and x != f}
        assert any("no config.json" in w for w in Q.check_plan(p)), "before: three slots are not there"
        code, said = quiet(night_slots.main, [str(f), "--look"])
        assert code == 0 and not Path(p["slots"][1]["slot_dir"]).exists(), said
        code, said = quiet(night_slots.main, [str(f)], look=lambda: [(1, "Dwarf Fortress.exe", "")])
        assert code == 2 and "a game runs" in said and not Path(p["slots"][1]["slot_dir"]).exists(), said
        for _ in range(2):
            code, said = quiet(night_slots.main, [str(f)], look=lambda: [])
            assert code == 0, said
            assert Q.check_plan(p) == [], Q.check_plan(p)
        assert all(x.read_bytes() == b for x, b in forts.items()), "nothing of a fort's was written"
        cfg = [json.loads((Path(s["slot_dir"]) / "config.json").read_text()) for s in p["slots"]]
        assert [c["dfhack_port"] for c in cfg] == [5090, 5030, 5040, 5097] and [c.get("bench_slot") for c in cfg] == [None, True, True, None]
        assert not list((Path(p["slots"][3]["game_dir"]) / "save").iterdir()), "no save of the fort's went along"


@test("the plan of this night: copies of fort B, nothing that waits for the owner's word, every job begins, every sign looked for is one the AI writes")
def _():
    from switches_off import TRIAL
    code = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in (ROOT / "brain").rglob("*.py") if p.name != "morning_night.py")
    seen = set()
    for s in PLAN["slots"]:
        assert s["save"] == "D:\\DF-B\\save\\region4"
        said = night_plan.length(s["jobs"], 480)               # (begun at 23:30)
        assert "would not begin" not in said and "not played" not in said and "stands still" not in said and "cut short" not in said, said
        for j in s["jobs"]:
            on = (j.get("config") or {}).get("switches_on") or []
            assert j["kind"] == "long" and set(on) <= set(TRIAL) - {"caverns_far_rescue_on"} and set(j.get("config") or {}) <= {"switches_on"}, j
            assert not seen & set(on), "one job a switch"
            seen |= set(on)
            for k in j["look"]:
                assert f'"{k}"' in code, k
    assert len(seen) >= 12 and {j.get("preset") for s in PLAN["slots"] for j in s["jobs"]} == {None, "Monastery", "Hermit hold", "Garden fort", "Merchant city", "Deep mine"}


@test("a slip in a plan is told by the check: a switch beside config, one misspelt, on and off at once, no such fort type, two games on one port")
def _():
    with pc(PLAN) as (tmp, p):
        (tmp / "plan.json").write_text(json.dumps(p))
        assert quiet(night_slots.main, [str(tmp / "plan.json")], look=lambda: [])[0] == 0
        s = p["slots"][1]

        def said(**job):
            s["jobs"] = [{"kind": "long", "days": 60, **job}]
            return "; ".join(Q.check_plan(p))
        assert said() == "" and said(config={"switches_off": ["gear_afford_on", "wild_fliers_on"]}) == ""
        assert 'inside "config"' in said(switches_on=["mist_on"])
        assert "no package on trial" in said(config={"switches_on": ["mists_on"]}) and "no package on trial" in said(config={"switches_on": ["convict_on"]})
        assert "no such switch" in said(config={"switches_off": ["army_aford_on"]})
        assert "on and off at once" in said(config={"switches_on": ["mist_on"], "switches_off": ["mist_on"]})
        assert "a list of names" in said(config={"switches_on": "mist_on"})
        assert "no fort type" in said(preset="Warhold") and "not together with years" in said(years=1) and "days" in said(days=0)
        one = Path(s["slot_dir"]) / "config.json"
        cfg = json.loads(one.read_text())
        one.write_text(json.dumps({**cfg, "dfhack_port": 5090}))
        assert "same dfhack_port (5090) as slot G" in said()
        one.write_text(json.dumps({k: v for k, v in cfg.items() if k != "bench_slot"}))
        assert "loads the lua of" in said()
        one.write_text(json.dumps(cfg))
        (Path(s["slot_dir"]) / "STOP").touch()
        assert "STOP file" in said()


@test("the slots: a fort's folder is never written into, a game's copy that broke off is never taken for a resting fort's game")
def _():
    with pc(PLAN) as (tmp, p):
        g, d, _e, n = p["slots"]
        assert night_slots.todo({**d, "slot_dir": d["from"]})[0] == "wrong" and night_slots.todo({**g, "slot_dir": d["from"], "jobs": [{"kind": "fort"}]})[0] == "none"
        shutil.copytree(Path(d["game_dir"]), n["game_dir"])
        assert night_slots.todo(n)[0] == "wrong" and "broke off" in night_slots.todo(n)[1]
        shutil.rmtree(n["game_dir"])
        assert "GB free" in night_slots.make(n, free=lambda _p: 3.0) and not Path(n["game_dir"]).exists()


@test("days stand for years in the job the runner gets; the length is told, and what the night never reaches")
def _():
    s = {"slot_dir": "x", "game_dir": "y"}
    assert Q.long_job(s, {"kind": "long", "days": 168}, 5, "r")["years"] == 0.5 and "days" not in Q.long_job(s, {"kind": "long", "days": 168}, 5, "r")
    J = lambda **k: {"kind": "long", **k}      # noqa: E731
    assert "job 3 would not begin" in night_plan.length([J(days=600), J(days=900), J()], 480)
    assert "job 1 has no days" in night_plan.length([J(), J(days=60)], 480) and "stands still" in night_plan.length([J(years=1)], 480)
    assert night_plan.length([{"kind": "batch"}, J()], 480) is None


@test("the morning page: each fort by its job's name, its switches and type; what was not switched on; jobs that never played; what was seen")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        runs = []
        for i, (on, preset) in enumerate((("mist_on, drop_on", "Monastery"), (None, None))):
            r = tmp / f"scn-{i}"
            fort = r / "forts" / f"run-scn-{i}-7"
            fort.mkdir(parents=True)
            day = lambda n: {"year": 250, "tick": n * 1200}      # noqa: E731
            rows = [{"time": "2026-12-26T23:00:00", "kind": "decision", "rule": "captain_relief", "date": day(1), "action": {"type": "x"}, "result": {"ok": True}},
                    {"time": "2026-12-26T23:09:00", "kind": "decision", "rule": "well", "date": day(9), "action": {"type": "dig"}, "result": {"ok": False, "error": "no"}},
                    {"time": "2026-12-26T23:10:00", "kind": "friends", "date": day(30)}]
            (fort / "journal.jsonl").write_text("\n".join(map(json.dumps, rows)))
            (r / "unattended.log").write_text(f"[2026-12-26 23:00:00] On trial in this fort (config.json switches_on): {on}.\n" if on else "")
            (r / "bench-config.json").write_text(json.dumps({"config": {"switches_off": ["gear_afford_on"] if i else []}}))
            if preset:
                (r / "keeper-preset.json").write_text(json.dumps({"W#7": {"name": preset}}))
            runs.append(str(r))
        look = {"captain_relief": "a captain relieved", "dig": "a well", "friends": "friends", "mood": "moods"}
        jobs = [{"kind": "long", "name": "Quiet house", "days": 60, "preset": "Monastery", "config": {"switches_on": ["mist_on"]}, "look": look},
                {"kind": "long", "name": "Second", "preset": "Deep mine", "config": {"switches_on": ["drop_on"], "switches_off": ["gear_afford_on"]}},
                {"kind": "long", "name": "Never"}]
        rows = [{"slot": "A", "job": i + 1, "kind": "long", "outcome": o, "why": w, "years": y, "deaths": 0, "logs": x}
                for i, (o, w, y, x) in enumerate((("done", "", 60 / 336, [runs[0]]), ("broke", "no new cycle for 60 minutes", 0.1, [runs[1]]),
                                                  ("void", "the game closed while it loaded the copy", None, [])))]
        (tmp / "summary.json").write_text(json.dumps({"rows": rows, "plan": {"slots": [{"name": "A", "jobs": jobs}]}}))
        got = morning.run(runs, night=str(tmp))
        md = got["md"]
        assert [f["label"] for f in got["forts"]] == ["A1 Quiet house", "A2 Second"] and got["said"] == [], got["said"]
        assert "3 jobs, 1 of them played as planned" in md and "**A3 Never** (void): the game closed while" in md
        line = lambda s: next(x for x in md.splitlines() if x.startswith(s))      # noqa: E731
        assert line("| A1 Quiet house | done |") == "| A1 Quiet house | done | 60 of 60 | 0 | Monastery | mist_on | - |"
        two = line("| A2 Second | broke |")
        assert "NOT switched on: drop_on" in two and "never seen to take Deep mine" in two and "without gear_afford_on" in two
        assert "| A1 Quiet house | a captain relieved | captain_relief | 1 | - |" in md and "| moods | mood | 0 | - |" in md and "| friends | friends | 1 | - |" in md
        assert "| gear_afford_on | none |" in line("| A2 Second | ?"), "the fort's own row reads the run's settings"
        # not one journal in the whole night: the page still says what became of the jobs
        assert quiet(morning.main, ["--night", str(tmp), "--out", str(tmp / "out")])[0] == 0 and "**A3 Never**" in (tmp / "out" / "morning.md").read_text(encoding="utf-8")
        assert morning_night.read(tmp)[0]["wanted"] == 60
        assert "name" not in Q.summary_text(json.loads((tmp / "summary.json").read_text()) | {"started": "a", "ended": "b", "hours": 1}).split("Quiet house")[0].split("| A |")[-1]


@test("four games on one start: one hangs, one crashes, one never opens, one plays well; each ends only its own job, with its own switches and type")
def _():
    if not sys.platform.startswith("linux"):
        skip("needs /proc")
    import night_fakes as NF
    from test_110_night_queue import queue
    with contextlib.ExitStack() as st:
        well, hung, dies, shut = pcs = [st.enter_context(NF.Pc()) for _ in range(4)]
        before = [p.saves() for p in pcs]
        for p, name, old, new in ((hung, "night_long.py", "\nHANG_S = 3600", "\nHANG_S = 8"), (shut, "scenario_bench.py", "\nUP_S = ", "\nUP_S = 3  # ")):
            f = p.slot / "brain" / name
            text = f.read_text(encoding="utf-8")
            assert old in text, old
            f.write_text(text.replace(old, new), encoding="utf-8")
        (shut.game / "broken").touch()
        J = lambda **k: {"kind": "long", "days": 20, **k}      # noqa: E731
        jobs = {"W": [J(name="Quiet house", preset="Monastery", config={"switches_on": ["mist_on"]}), J(config={"switches_off": ["gear_afford_on"]})],
                "H": [J(days=9000), J(preset="Deep mine")], "D": [J(days=150)], "S": [J(), J()]}
        (well.dir / "plan.json").write_text(json.dumps({"hours": 0.1, "out": str(well.dir / "out"), "stagger_s": 0, "memory_gb_per_game": 0.1, "memory_reserve_gb": 0.1,
            "slots": [{"name": n, "slot_dir": str(p.slot), "game_dir": str(p.game), "save": "region4", "jobs": jobs[n]} for n, p in zip("WHDS", pcs)]}))
        q = queue(well, "run")
        told = lambda: (well.dir / "queue.txt").read_text()[-3000:]      # noqa: E731
        run = lambda n: next(iter((well.dir / "out").glob(f"*/{n}-1-long/run.json")), None)      # noqa: E731
        playing = lambda n: run(n) and "first_tick" in run(n).read_text()      # noqa: E731
        game = lambda p: [pid for pid, line in p.mine() if line.split()[1:2] == [str(p.exe)]]      # noqa: E731
        assert well.wait(lambda: playing("H") and playing("D"), 90), told()
        os.kill(game(hung)[0], signal.SIGSTOP)
        os.kill(game(dies)[0], signal.SIGKILL)
        assert q.wait(400) == 0, told()
        night = next((well.dir / "out").glob("*-night"))
        rows = {f"{r['slot']}{r['job']}": r for r in json.loads((night / "summary.json").read_text())["rows"]}
        assert {k: r["outcome"] for k, r in rows.items()} == {"W1": "done", "W2": "done", "H1": "broke", "H2": "done", "D1": "done", "S1": "void", "S2": "void"}, (rows, told())
        assert "no new cycle" in rows["H1"]["why"] and "title screen" in rows["S1"]["why"] and rows["D1"]["years"] >= 150 / 336, rows
        for k, on, off, preset in (("W1", ["mist_on"], None, "Monastery"), ("W2", None, ["gear_afford_on"], None), ("H2", None, None, "Deep mine"), ("D1", None, None, None)):
            logs = Path(rows[k]["logs"][0])
            a = json.loads((logs / "overseer-args.txt").read_text())
            assert a["on"] == on and (a["argv"][a["argv"].index("--preset") + 1] if "--preset" in a["argv"] else None) == preset, (k, a)
            assert json.loads((logs / "overseers.txt").read_text().splitlines()[0].split(" ", 1)[1]) == off, k
        assert [p.saves() for p in pcs] == before and [p.mine() for p in pcs] == [[]] * 4
        page = (night / "morning.md").read_text(encoding="utf-8")
        assert "7 jobs, 4 of them played as planned" in page and "**S1 long** (void)" in page and "W1 Quiet house" in page, page[:1500]


if __name__ == "__main__":
    finish()
