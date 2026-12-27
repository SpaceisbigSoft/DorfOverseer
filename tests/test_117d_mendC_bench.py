"""(0.117, Codex's reading) The night and the bench: a real fort never closed by force, a command never run twice, no pass for a
gate open again, a gallery left, a drill cut short or a danger not played.

    python tests/test_117d_mendC_bench.py
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402
from test_117c_mendA_core import names_of  # noqa: E402

import morning  # noqa: E402
import morning_night  # noqa: E402
import night_long as NL  # noqa: E402
import night_rehearsal as R  # noqa: E402
import night_slots  # noqa: E402
import scenario_works  # noqa: E402

NQ, CW, WJ = map(names_of, ("test_110_night_queue", "test_117_cavernscenes_whole", "test_117_waterscenes_judge"))
DAY = 1200


@test("a real fort whose game could not be closed is left as it is, and nothing more is started there")
@NQ.with_pc()
def _(pc):
    for kind, killed in (("fort", False), ("long", True)):
        NQ.KILLED.clear()
        pc.procs.clear()
        pc.games.clear()
        job = {"kind": "fort", "years": 1} if kind == "fort" else NQ.long()
        pc.slots[0]["jobs"] = [job, dict(job)]
        pc.plans = [{"ends": 300, "game": True, "leaves": True, "result": {"outcome": "done", "why": "x", "game_closed": False}}]
        pc.night().run()
        assert bool(NQ.KILLED) is killed, (kind, NQ.KILLED)
        if not killed:
            assert NQ.rows(pc)[1]["outcome"] == "not run" and "by hand" in NQ.rows(pc)[1]["why"], NQ.rows(pc)


@test("a command that ended while no queue watched is not run a second time")
@NQ.with_pc()
def _(pc):
    pc.slots[0]["jobs"] = [{"kind": "command", "command": ["x"]}]
    d = NQ.broken_off(pc)
    pc.procs[0].code = 0
    n = pc.night(slots=d["slots"])
    n.take_up()
    n.run()
    assert len(pc.procs) == 1 and NQ.rows(pc)[0]["outcome"] == "void", NQ.rows(pc)


@test("a DFBench folder that is a link to a fort's is not written into")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        fort, link = Path(tmp) / "DF-AI-B", Path(tmp) / "DFBench-B"
        fort.mkdir()
        (fort / "config.json").write_text("{}")
        try:
            link.symlink_to(fort, target_is_directory=True)
        except OSError:
            return                                    # (a Windows that lets nobody make links)
        assert night_slots.todo({"slot_dir": str(link), "game_dir": tmp, "jobs": []})[0] == "wrong"


@test("a gate shut on its leak and open again is no pass")
def _():
    name = next(n for n, d in scenario_works.SCENARIOS.items() if d["rule"].get("leak") and not d["rule"].get("done"))
    rule = scenario_works.SCENARIOS[name]["rule"]
    w = {"kind": "magma", "stage": "held", "stages": {}, "hurt": 0, "leak": {"at": 100, "wet_at": 200, "shut_at": 210, "gate": "open", "tiles": 2}}
    tr = SimpleNamespace(last={}, now=900, day=lambda t=0: 1.0)
    for gate, want in (("closed", "pass"), ("open", "fail")):
        tr.last["works_told"] = {**w, "gate": gate}
        assert scenario_works.judged(tr, rule, False)[0] == want, gate


@test("cavern_open: a count from before the way was shut says nothing of who was shut in")
def _():
    def way(d):
        shut = d > 0.5
        return {"cavern_way": {"state": "ready", "shut": shut, "beyond": None if shut else 2}}
    assert CW.track("cavern_open", lambda d: ({"dead": d > 2}, way(d)))[0] == "void"


@test("beast_choke: shot after the squad had gone up again is not known to be shot from the openings")
def _():
    ch = lambda n: {"choke": {"state": "ready", "hatch": True, "hatch_for": "fight", "inside": 1, "target": {"id": 900}, "manned": n}}      # noqa: E731
    shot = {"ended_by": "archer", "ended_of": "SHOT"}
    assert CW.track("beast_choke", lambda d: ({"dead": d > 3, **shot}, ch(3 if d < 2 else 0)))[0] == "void"
    assert CW.track("beast_choke", lambda d: ({"dead": d > 3, **shot}, ch(3 if d < 3.05 else 0)))[0] == "pass"


@test("a drill whose days are over tells what it found, and is void while it is not finished")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        run = NL.Long(SimpleNamespace(told=lambda: None), {"years": 0.1}, Path(tmp))
        run.first, run.last = 0, NL.YEAR
        assert run.over()[0] == "done"
        for finished, outcome, want in ((True, "fail", "fail"), (True, "pass", "done"), (False, "pass", "void")):
            run.drill = SimpleNamespace(finished=finished, rows=[{"fault": "x", "outcome": outcome}])
            assert run.over()[0] == want, (finished, outcome, run.over())


@test("a rehearsal without time for every danger, or whose fort fell, did not go well")
def _():
    st = {"dangers": ["a", "b"], "told": {"a": {"outcome": "pass"}}, "long": {"outcome": "done"}, "minutes": 100, "used": 99}
    assert R.judged(st)[0] == "open" and "1 of 2" in R.judged(st)[1]
    st["told"]["b"] = {"outcome": "pass"}
    assert R.judged(st)[0] == "well"
    st["long"] = {"outcome": "fell"}
    assert R.judged(st)[0] == "wrong"


@test("a death whose cause DF gives as none counts against a water work")
def _():
    rule = WJ.SD.SCENARIOS["works_power"]["rule"]
    tr = WJ.Tr({}, 9)
    for cause in ("NONE", ""):
        tr.deaths = [{"id": 5, "staged": False, "soldier": False, "cause": cause}]
        assert WJ.SD._deaths(tr, rule), cause


@test("the night's page: slot A1's first job is not slot A's eleventh; the night's folder alone finds its journals")
def _():
    assert morning_night._night_id({"slot": "A1", "job": 1}) != morning_night._night_id({"slot": "A", "job": 11}) == "A11"
    with tempfile.TemporaryDirectory() as tmp:
        logs = Path(tmp) / "logs"
        logs.mkdir()
        (Path(tmp) / "summary.json").write_text(json.dumps({"rows": [{"slot": "A", "job": 1, "kind": "long", "outcome": "done", "logs": [str(logs)]}],
                                                            "plan": {"slots": [{"name": "A", "jobs": [{"kind": "long"}]}]}}))
        asked, real = [], morning.read_all
        morning.read_all = lambda folders, since=None: (asked.extend(folders), ([], []))[1]
        try:
            morning.run([], night=tmp)
        finally:
            morning.read_all = real
        assert asked == [str(logs)]


if __name__ == "__main__":
    finish()
