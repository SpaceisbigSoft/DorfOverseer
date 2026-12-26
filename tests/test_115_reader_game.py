"""(0.115) tools/read_game.py on small made-up games: whole, stopped in the middle, and with nothing in it."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from harness import finish, test

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import read_game as R  # noqa: E402

RUN, ALONE = "scn-20261225183543-aaaa", "scn-20261225190626-bbbb"


def lines(path: Path, rows, tail="") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows) + tail, encoding="utf-8")


def decision(rule, action, **result):
    return {"time": "2026-12-25T18:40:00", "kind": "decision", "mode": "autopilot", "rule": rule, "action": action, "result": result}


def death(uid, name, tick, time, **more):
    return {"time": time, "kind": "event", "event": {"kind": "death", "unit_id": uid, "name": name, "own_civ": True, "animal": False, "hostile": False, "cause": "STRUCK_DOWN",
                                                      "killer": "a goblin", "x": 1, "y": 2, "z": 3, "tick": tick, "year": 257, **more}}


def part(name, outcome, why, **more):
    return {"name": name, "outcome": outcome, "reasons": [why], **more}


CAVERN = part("beast_cavern", "pass", "the danger is shut out and nobody is out with it", days=12.0, at_day=30, deaths=[], chain={"placed": 0.0, "sealed": 11.5},
              staged={"tick": 200000, "year": 257})
REFUGE = part("refuge", "void", "the danger was gone before it was the bridge's turn", days=0.5, at_day=50, deaths=[], chain={"placed": 0.0},
              staged={"tick": 230000, "year": 257}, how={"refuge": {"most": 45, "of": 48}}, first_go={"outcome": "void", "reasons": ["the same"]})
WINDOW = """[18:35:46] Copying a save
[18:37:03] --- 1 of 4: vampire
[18:38:00] Staged vampire: somebody [7]
[18:44:46] vampire: FAIL: still walks about
[18:44:46] --- 2 of 4: beast_cavern
[18:46:00]   day 11.5: sealed
[18:47:00] beast_cavern: PASS: shut out
[18:47:00] --- 3 of 4: refuge
[18:48:00] Staged refuge: Minotaur [9]
[18:48:20]   day 0.41: death, id 12, name Udil, Planter, cause STRUCK_DOWN
[18:49:00] refuge: VOID: gone too soon
"""


def whole(top: Path, **told) -> Path:
    out = top / "20261225-183543-sixth"
    out.mkdir(parents=True)
    vampire = part("vampire", "fail", "still walks about", days=20.0, at_day=10, deaths=[], chain={"placed": 0.0}, staged={"tick": 170000, "year": 257},
                   alone={"outcome": "pass", "reasons": ["behind doors"], "run_id": ALONE, "deaths": []})
    (out / "dangers.json").write_text(json.dumps({"scenario": "gauntlet", "outcome": "fail", "reasons": ["2 valid"], "run_id": RUN,
                                                  "parts": [vampire, {**CAVERN, **told}, REFUGE], "logs": "C:\\nowhere\\" + RUN}, indent=1), encoding="utf-8")
    (out / f"dangers-vampire-alone-{RUN}.json").write_text(json.dumps({"scenario": "vampire", "outcome": "pass", "reasons": ["behind doors"], "run_id": ALONE,
                                                                       "shut_out_days": 3.2, "played_days": 12.5, "deaths": [], "chain": {"sealed": 9.0}}), encoding="utf-8")
    (out / "window.log").write_text(WINDOW + "[18:49:00] --- 4 of 4: refuge (a second go)\n[18:50:00] refuge: VOID: gone too soon\n", encoding="utf-8")
    fort = top / "runs" / RUN / "forts" / "run-x"
    brew = {"type": "farms_brew_kinds"}
    lines(fort / "journal.jsonl", [
        decision("farms_kinds", brew, ok=False, error="no job of 14 waits"), decision("farms_kinds", brew, ok=False, error="no job of 15 waits"),
        decision("farms_kinds", brew, ok=True), decision("defence_mend", {"type": "defence_mend"}, ok=False, waiting=True, error="1 wall being built"),
        decision("defence_refill", {"type": "defence_refill"}, ok=True),
        *[decision("labor", {"type": "assign_labor", "job": "fishing"}, ok=True, assigned=["Kadol"])] * 4,
        death(11, "Rith, Woodworker", 175000, "2026-12-25T18:40:00"), death(11, "Rith, Woodworker", 175000, "2026-12-25T18:41:00"),
        death(12, "Udil, Planter", 228000, "2026-12-25T18:48:40"), death(13, "Goblin", 228000, "2026-12-25T18:48:40", hostile=True, own_civ=False)], '{"time": "2026')
    lines(fort / "effects.jsonl", [{"kind": "effect", "action": "gear_flasks", "what": "more flasks", "verdict": v, "asked": 1, "rule": "gear_flasks", "class": "works"}
                                   for v in ("seen", "never", "undone")])
    lines(fort / "perf.jsonl", [{"days": 1.0, "ai_ms": 1000, "wait_ms": 100, "sections": [["labor", 100.0], ["deep", 300.0]]},
                                {"days": 3.0, "ai_ms": 5000, "wait_ms": 300, "sections": [["labor", 50.0]]}])
    (fort / "notes.log").write_text("[10 Timber y257] AI refuge drink: 136 to 94 drink in a day; went 42 drunk there; loads: 3 ordered, 1 came\n", encoding="utf-8")
    run = top / "runs" / RUN
    (run / "unattended.log").write_text("[2026-12-25 18:36:15]   [18:36:15] Overseer starting in AUTOPILOT.\n[2026-12-25 18:40:15] Traceback (most recent call last):\n"
                                        '[2026-12-25 18:40:15]   File "x.py", line 3\n[2026-12-25 18:40:15] ValueError: 3 is wrong\n'
                                       '[2026-12-25 18:41:15]   [18:41:15]   NEEDS YOU: door 14 stays open\n[2026-12-25 18:42:15]   [18:42:15]   NEEDS YOU: door 15 stays open\n', encoding="utf-8")
    (run / "bridge.log").write_text('2026-12-25 18:40:04,491 ERROR status -> DFHack did not answer within 10.0s\n'
                                    '2026-12-25 18:40:20,806 INFO version -> {"actions": []} (7629 ms)\n'
                                    '2026-12-25 18:41:20,806 WARNING act {"type":"polish"} -> {"error": "hack/scripts/ai-x.lua:12: attempt to index a nil value", "ok": false} (3 ms)\n'
                                    '2026-12-25 18:42:20,806 WARNING act {"type":"gear_bow"} -> {"error": "still there: Cannot write field (global).f(): complex object.", "ok": false} (3 ms)\n',
                                    encoding="utf-8")
    lines(top / "runs" / "scn-20261224000000-old0" / "forts" / "run-y" / "journal.jsonl", [death(99, "Another game's", 1, "2026-12-24T00:01:00")])
    return out


def read(top: Path, out) -> tuple[dict, str]:
    g = R.read(out, [top / "runs"])
    json.dumps(g, default=str)
    return g, R.page(g)


def scene(g, name):
    return next(s for s in g["scenes"] if s["name"] == name)


@test("each scene has its verdict, its reason, its key figures, and what it did alone; void is not fail")
def _():
    with tempfile.TemporaryDirectory() as t:
        g, words = read(Path(t), whole(Path(t)))
        assert [(s["name"], s["outcome"]) for s in g["scenes"]] == [("vampire", "fail"), ("beast_cavern", "pass"), ("refuge", "void")], g["scenes"]
        a = scene(g, "vampire")["alone"]
        assert a["outcome"] == "pass" and a["shut_out"] == {"days": 3.2, "how": "told"}, a
        assert scene(g, "refuge")["first_go"]["outcome"] == "void" and "45 of 48 hidden" in words
        assert "loads: 3 ordered, 1 came" in words and "can't be told" not in words, words
        assert "Verdicts: fail 1, pass 1, void 1" in words, words


@test("beast_cavern: a seal made just before the end is said to be worth little; a count in the file goes before the bound")
def _():
    with tempfile.TemporaryDirectory() as t:
        g, words = read(Path(t), whole(Path(t)))
        assert scene(g, "beast_cavern")["shut_out"] == {"days": 0.5, "how": "at most"}
        assert "shut_out_days 0.5 AT MOST" in words and "WORTH LITTLE" in words, words
    with tempfile.TemporaryDirectory() as t:
        g, words = read(Path(t), whole(Path(t), shut_out_days=8.0))
        assert scene(g, "beast_cavern")["shut_out"] == {"days": 8.0, "how": "told"} and "WORTH LITTLE" not in words


@test("every death once, with cause, place and scene; the first go's dead are not lost with it; another game's run is left out")
def _():
    with tempfile.TemporaryDirectory() as t:
        g, words = read(Path(t), whole(Path(t)))
        assert [(d["id"], d["scene"]) for d in g["deaths"]] == [(11, "vampire"), (12, "refuge, first go")], g["deaths"]
        assert g["deaths"][0]["at"] == [1, 2, 3] and "x1 y2 z3" in words
        assert [r["id"] for r in g["runs"]] == [RUN]
        assert any(ALONE in m for m in g["missing"]), g["missing"]


@test("asks, refusals and waits apart; promises; tracebacks, Lua errors, answers that never came; speed over all rows")
def _():
    with tempfile.TemporaryDirectory() as t:
        g, words = read(Path(t), whole(Path(t)))
        r = next(x for x in g["refusals"] if x["action"] == "farms_brew_kinds")
        assert (r["asked"], r["done"], r["refused"], r["waits"], r["in_a_row"]) == (3, 1, 2, 0, 2) and r["why"] == [["no job of 14 waits", 2]], r
        w = next(x for x in g["refusals"] if x["action"] == "defence_mend")
        assert (w["refused"], w["waits"]) == (0, 1), w
        assert g["promises"] == {"seen": 1, "never": 1, "undone": 1} and g["broken_promises"][0]["never"] == 1
        q = g["runs"][0]
        assert q["tracebacks"] == {"ValueError: # is wrong": 1} and len(q["no_answer"]) == 1, q
        assert list(q["lua_errors"]) == ["ai-x.lua:12: attempt to index a nil value", "gear_bow: Cannot write field (global).f(): complex object."], q["lua_errors"]
        assert q["needs_you"] == [["door 14 stays open", 2]] and "2x door 14 stays open" in words, q["needs_you"]
        assert [(x["to"], x["n"]) for x in q["same"]] == [('["Kadol"]', 4)] and "DONE OVER AND OVER" in words, q["same"]
        assert g["speed"]["s_a_year"] == 504 and g["speed"]["sections"][0]["section"] == "deep", g["speed"]      # 6 s in 4 days
        assert g["speed"]["slow_calls"][0]["call"] == "version"
        assert any("journal.jsonl: 1 line(s) cut off" in m for m in g["missing"]), g["missing"]


@test("rows of docs/unseen.md: shown, played void, switch off; nothing said of the rest")
def _():
    with tempfile.TemporaryDirectory() as t:
        top = Path(t)
        out = whole(top)
        p = top / "unseen.md"
        p.write_text("## Switches that are off\n\n| Switch | Danger | Scene |\n| --- | --- | --- |\n| `a_on` | x | `vampire` |\n| `b_on` | x | `refuge` |\n| `c_on` | x | `line` |\n\n"
                     "## Built and on, never seen\n\n| What | Look |\n| --- | --- |\n| A cell | `vampire` |\n| The fill | `refuge`: `defence_refill` |\n| Refills | `defence_refill` |\n",
                     encoding="utf-8")
        rows = {r["row"]: r for r in R.read(out, [top / "runs"], p)["unseen"]}
        assert {k: r["shown"] for k, r in rows.items()} == {"a_on": False, "b_on": False, "A cell": True, "The fill": False, "Refills": True}, rows
        assert rows["a_on"]["note"] == "its switch was off" and rows["The fill"]["note"] == "played void"


@test("a stopped game: a file cut off in the middle gives its whole parts, the window the rest; the page says what is missing")
def _():
    with tempfile.TemporaryDirectory() as t:
        top = Path(t)
        out = whole(top)
        p = out / "dangers.json"
        s = p.read_text(encoding="utf-8")
        p.write_text(s[:s.index('"refuge"')], encoding="utf-8")
        (out / "window.log").write_bytes(("\ufeff" + WINDOW.split("[18:49:00]")[0]).encode("utf-16-le"))        # (as PowerShell's Tee writes)
        g, words = read(top, out)
        assert [(s["name"], s["outcome"]) for s in g["scenes"]][:2] == [("vampire", "fail"), ("beast_cavern", "pass")], g["scenes"]
        assert scene(g, "refuge")["outcome"] == "no verdict"
        told = "\n".join(g["missing"])
        for x in ("dangers.json: cut off in the middle, 2 whole parts", "walls.json: not in", "found.json: not in", "hatch: not in", "refuge was begun at 18:47 and has no verdict",
                  "ended after 3 of its 4 scenes"):
            assert x in told, (x, told)


@test("nothing there, nothing but rubbish, runs alone: a page all the same, exit code 0")
def _():
    with tempfile.TemporaryDirectory() as t:
        top = Path(t)
        whole(top)
        (top / "empty").mkdir()
        bad = top / "20270101-000000-bad"
        (bad / "hatch").mkdir(parents=True)
        for n, s in (("dangers.json", "[1, 2]"), ("walls.json", '{"parts": [null, 3, {"name": null, "reasons": 4, "chain": [], "how": 7}]}'), ("found.json", "")):
            (bad / n).write_text(s, encoding="utf-8")
        (bad / "window.log").write_bytes(b"\xff\x00[99:99:99] --- x\n[18:00:00] --- 1 of 2: birds\n")
        fort = top / "scn-20270101000100-cccc" / "forts" / "x"
        fort.mkdir(parents=True)
        for n in ("journal", "effects", "perf"):
            (fort / f"{n}.jsonl").write_text('[1]\n{"kind": "decision", "action": 3, "result": {}}\n{"kind": "event", "event": null}\n{"days": "x", "verdict": null, "kind": "effect"}\n{"day',
                                              encoding="utf-8")
        (fort.parent.parent / "bridge.log").write_bytes(b"\x00\xff\n2026-12-25 1")
        for args in ([top / "empty"], [top / "no such"], [bad, top], [top / "runs"], [top / "runs" / RUN], [fort.parent.parent]):
            r = subprocess.run([sys.executable, "-I", str(ROOT / "tools" / "read_game.py"), *map(str, args), "--out", str(top / "to")], capture_output=True, timeout=60)
            assert r.returncode == 0 and b"MISSING" in r.stdout, (args, r.stdout[-600:], r.stderr[-1500:])
            json.loads((top / "to" / "game-read.json").read_text(encoding="utf-8"))


@test("a gauntlet's part keeps shut_out_days from now on")
def _():
    sys.path.insert(0, str(ROOT / "brain"))
    import scenario_long as SL
    from scenario_defs import SCENARIOS, Track

    class P:
        name, slot, track = "beast_cavern", None, None
    p = P()
    p.track = tr = Track(SCENARIOS["beast_cavern"], None, {"year": 257, "tick": 1000})
    tr.shut_out, tr.about = 3000, 4200
    long = SL.Long.__new__(SL.Long)
    long.clock, long.first_tick, long.people = lambda: 0.0, None, set()
    long.bench = type("B", (), {"by_cause": staticmethod(lambda d, j: {})})
    p.slot = type("S", (), {"journal": staticmethod(lambda: [])})
    row = SL.Long.told(long, p, "pass", ["x"], 0.0)
    assert row["shut_out_days"] == 2.5 and row["about_days"] == 3.5, row


if __name__ == "__main__":
    finish()
