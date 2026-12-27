"""(0.118o, the bench read by Codex and Gemini after the night's mends) One test for each finding mended, the judges' side.

    python tests/test_118o_bench_judges.py
"""
from __future__ import annotations

import pathlib
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import scenario_archers as SA  # noqa: E402
import scenario_bench as SB  # noqa: E402
import scenario_caverns as SC  # noqa: E402
import scenario_gauntlet as SG  # noqa: E402
import scenario_ground as SGR  # noqa: E402


@test("a crashed game's files: the end of a large one is kept without reading it whole; one that can't be read costs none of the others")
def _():
    cls = next(c for c in vars(SB).values() if isinstance(c, type) and "keep_crash" in vars(c))
    whole, real = [], pathlib.Path.open
    with tempfile.TemporaryDirectory() as d:
        home, run = Path(d) / "df", Path(d) / "run"
        home.mkdir(), run.mkdir()
        (home / "stderr.log").write_text("held")
        (home / "stdout.log").write_bytes(b"x" * SB.CRASH_KEEP + b"the end")
        me = types.SimpleNamespace(exe=str(home / "Dwarf Fortress.exe"), rundir=run, info={}, launched_at=0,
                                   proc=types.SimpleNamespace(poll=lambda: 1))

        def opened(self, mode="r", *a, **k):
            if self.name == "stderr.log" and self.parent == home:
                raise PermissionError("in use")
            return real(self, mode, *a, **k)
        read = pathlib.Path.read_bytes
        pathlib.Path.open = opened
        pathlib.Path.read_bytes = lambda self: whole.append(self.name) or read(self)
        try:
            cls.keep_crash(me)
        finally:
            pathlib.Path.open, pathlib.Path.read_bytes = real, read
        kept = (run / "game-crash" / "stdout.log").read_bytes()
        assert len(kept) == SB.CRASH_KEEP and kept.endswith(b"the end") and not whole, (len(kept), whole)
        assert me.info["crash_files"] == ["stdout.log"] and "in use" in me.info["crash_unread"][0], me.info


@test("the Drop: open to the beast before it was armed is no trial of it: void, not a fail")
def _():
    tr = types.SimpleNamespace(staged=[9], rule={"kind": "dropfall"}, steps={}, day=lambda *_a: 14.0, note=lambda *_a, **_k: None, lost=lambda: [])
    for state, way in (("ready", True), ("armed", False), ("armed", False)):
        SC.note(tr, {"drop": {"state": state, "near": [{"id": 9, "d": 5, "way": way}]}}, 0)
    out, why = SC.KINDS["dropfall"](tr, tr.rule, True)
    assert out == "void" and "never open" in why[0], (out, why)


@test("a siege saved and loaded: who died, which gate shut and who was sent before the save are kept, the times go on from there")
def _():
    a = {"ticks": 1000, "sent": {"after": 50, "most": 2}, "lost": [{"id": 1, "after": 300}, {"id": 2, "after": 990}], "gates": [{"id": 7, "after": 40}]}
    b = {"ticks": 500, "alarm": {"after": 5, "outside": 0}, "sent": {"after": 10, "most": 3}, "lost": [{"id": 2, "after": 20}, {"id": 3, "after": 90}],
         "gates": [{"id": 7, "after": 1}, {"id": 8, "after": 60}]}
    h = SGR.merge_how(a, b)
    assert h["sent"] == {"after": 50, "most": 3} and h["alarm"]["after"] == 1005, h
    assert [(x["id"], x["after"]) for x in h["lost"]] == [(1, 300), (2, 1020), (3, 1090)], h["lost"]
    assert [(x["id"], x["after"]) for x in h["gates"]] == [(7, 40), (8, 1060)], h["gates"]
    h = SGR.merge_how({"ticks": 1000}, b)
    assert h["sent"] == {"after": 1010, "most": 3} and b["lost"][0]["after"] == 20, h


@test("one whose place could not be read is not told as inside")
def _():
    def said(w):
        return SG.how_words({"lost": [{"id": 4, "after": 9, "last": {"x": 1, "y": 2, "z": 3, **w}}]})
    assert "last outside x1" in said({"out": True}) and "last inside x1" in said({"out": False}) and "not read" in said({}), said({})


@test("archers: with other men in the squad at the end no stretch is named as the cure")
def _():
    row = {"at": 0, "till": 12_000, "xp0": 0, "looks": 100, "n": {}}
    s = {"men": 10, "did": {"held": {**row, "xp": 10}, "look": {**row, "xp": 90}}}
    assert any("hand-out is the cause" in x for x in SA.stretches({**s, "men_now": 10}))
    said = SA.stretches({**s, "men_now": 9})
    assert not any("is the cause" in x for x in said) and any("not compared" in x for x in said), said


@test("the moat refused in the first minute is still played before the scene of 80 days: after it comes winter, and it was refused for that")
def _():
    names = ["seal_round", "cavern_lost", "works_moat_banks", "tree_stair", "cistern_brook", "beast_inside"]
    refused = ("cavern_lost", "works_moat_banks", "tree_stair")
    g = object.__new__(SG.Gauntlet)
    g.names, g.slot, g.clock, g.sleep, g.log = list(names), None, None, None, None
    g.Part = lambda _n: types.SimpleNamespace(facts=lambda: None)
    real, SG.scenario_staging.Check = SG.scenario_staging.Check, lambda *_a: types.SimpleNamespace(
        run=lambda *_x: None, never={}, later=set(refused), elsewhere={}, staging={})
    try:
        g.check()
    finally:
        SG.scenario_staging.Check = real
    assert g.names == ["seal_round", "works_moat_banks", "cistern_brook", "beast_inside", "cavern_lost", "tree_stair"], g.names


if __name__ == "__main__":
    finish()
