"""(0.119 n5 water) 29 Dec: cistern_brook on a block's edge called a FAIL for the messenger who drowned in a cavern's lake, and its plug
in the water's own block after all; and `migrant_word`, written in none of five games.

    python tests/test_119_n5_water.py
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import test_118_scenes2_brook as KB  # noqa: E402
import scenario_brook as SK  # noqa: E402
import scenario_defs as SD  # noqa: E402

# the scene's record of 29 Dec, with the box this version keeps
SCENE = {"phase": "build", "source": "brook", "stage": "done", "done_at": 40 * 1200, "most": 7, "depth": 7, "gate": "shut", "hurt": 0, "edge": True, "across": True,
         "stages": {}, "rise": 1, "tunnel": 33, "box": {"x1": 48, "y1": 127, "z1": 166, "x2": 63, "y2": 180, "z2": 167}}
KEL = {"id": 17400, "found": True, "dead": True, "name": "Kel", "cause": "DROWN", "x": 66, "y": 226, "z": 123}


def deep(v):
    return KB.BL.table_from(v, recursive=True)


def verdict(scene=None, **dead):
    tr = SD.Track(SD.SCENARIOS["cistern_brook"], {"units": [], "what": "brook", "year": 0, "tick": 1}, {"year": 0, "tick": 1, "citizens": []})
    tr.now = tr.start + 57 * 1200
    tr.last = {"scene": {"op": "brook", "scene": {**SCENE, **(scene or {})}}}
    tr.fates([{k: v for k, v in {**KEL, **dead}.items() if v is not None}])
    return SD._deaths(tr, tr.rule), SK.KINDS["brook"](tr, tr.rule, False)


@test("drowned in a cavern's lake 46 tiles and 43 levels from the cistern: told, no fail; by the work, unread, or with a leak: a fail")
def _():
    why, got = verdict()
    assert why is None and got[0] == "pass" and "1 drowned in another water, far from it (x66 y226 z123)" in got[1][0], (why, got)
    for scene, dead in (({}, {"x": 51, "y": 178, "z": 166}), ({}, {"x": 60, "y": 190, "z": 160}), ({}, {"x": None}), ({"box": None}, {}),
                        ({"leak": "x50 y178"}, {}), ({"high_at": 9}, {})):
        why, got = verdict(scene, **dead)
        assert why and got[0] == "fail" and "drowned" in got[1][0], (scene, dead, why, got)


@test("edge=true: a plan whose plug lies in the water's block leads the brook on to the next edge; none on its way: void at once")
def _():
    f = KB.Fort()
    try:
        assert f.X.e.stage(KB.T({"edge": True}), False, f.X.T).ok
        e, n = f.X.e, len(f.X.run.bed)
        # 29 Dec's own way, six blocks further north (the drawn map ends at y119): the plug x63 y157 under the bed's end x63 y156, the room to the south-west
        way = [(48, 78), (48, 77), (48, 76), (48, 75), (48, 74), (49, 74), (50, 74), (51, 74), (55, 71), (56, 69), (60, 69), (60, 68),
               (61, 68), (62, 68), (62, 67), (62, 66), (62, 65), (62, 64), (62, 63), (62, 62), (63, 62), (63, 61)]
        plan = {"water": {"x": 63, "y": 60}, "intake_z": 82, "tunnel_path": [{"x": x, "y": y} for x, y in way]}
        s = KB.T({"edge": True})
        assert e.lead_on(f.X.run, s, deep(plan)) is False and s.none is None and s.grown == 4, dict(s)
        laid = [(c.x, c.y, c.z) for c in list(f.X.run.bed.values())[n:]]
        assert laid == [(63, 61, 82), (63, 62, 82), (62, 62, 82), (62, 63, 82)], laid
        assert all(KB.BW.peek(*c).material == "BROOK" and KB.BW.peek(*c).depth == 7 for c in laid) and f.X.run.anew is None
        # the next plan takes it from its new end: the plug y64, the water y63
        assert e.lead_on(f.X.run, s, deep({**plan, "water": {"x": 62, "y": 63}, "tunnel_path": plan["tunnel_path"][:18]})) is True
        short = {**plan, "tunnel_path": plan["tunnel_path"][-7:]}
        assert e.lead_on(f.X.run, s, deep(short)) is False and "no map block's edge" in s.none, dict(s)
        f.X.run.scene.none = s.none
        assert KB.judged(f)[0] == "void", KB.judged(f)
    finally:
        f.end()


@test("the whole scene with its plug in the water's block at first: planned again and filled over an edge; the work's box is told")
def _():
    f = KB.Fort()
    try:
        x, y = 28, 47                                   # (whole rock on the drawn map; the room comes to lie east of it, the edge between)
        r = f.X.e.stage(KB.T({"edge": True, "x": x, "y": y, "z": 80, "dir": "y"}), False, f.X.T)
        assert r.ok and (r.spot.x, r.spot.y) == (x, y), dict(r)
        s = KB.py(f.day(30))
        assert s["across"] is True and s.get("grown", 0) >= 1 and s["done_at"], s
        assert KB.judged(f)[0] == "pass", KB.judged(f)
        b, p = s["box"], s["plug"]
        assert b["x1"] <= p["x"] <= b["x2"] and b["y1"] <= p["y"] <= b["y2"] and b["z1"] < b["z2"], s
    finally:
        f.end()


@test("migrant_word reaches the fort's own journal, with the line after it; a memory kept by the version before too")
def _():
    import memstore
    import overseer as OV
    import planner_migrant_calls as MC
    from test_119_n4_migrants import CFG, DAY, Memory, fort, O, YEAR
    word = {"people": 16, "waves": 0, "wealth": 33978, "year": 250, "season": 2}
    m = Memory()
    s = fort(250, 207, 16, word=word)
    s["migration"]["fort"] = {"people": 16, "wealth": 33978}
    O.note_outside(s, m, CFG)
    m.outside["call_log"] = [{"tick": 250 * YEAR + 200 * DAY, "rule": "migrant_call", "out": "came", "said": False}]
    old = Memory()
    old.outside = {"word_log": [{"what": "home was told", "tick": 1, "word": word, "fort": {"people": 16}}]}
    lines = MC.calls_journal(m) + MC.calls_journal(old)
    assert [e["kind"] for e in lines] == ["migrant_word", "migrant_call", "migrant_word"], lines
    assert not any("fort" in e for e in lines) and lines[0]["fort_now"]["wealth"] == 33978 and lines[2]["fort_now"], lines
    keep, dir0 = OV.JOURNAL, memstore.FORTS_DIR
    with tempfile.TemporaryDirectory() as d:
        try:
            OV.JOURNAL, memstore.FORTS_DIR = None, Path(d)
            for e in lines:
                OV.journal({"kind": "feature", "date": {}, **e, "fort": "World@run-x#1430"})
            got = [json.loads(x) for f in Path(d).rglob("journal.jsonl") for x in f.read_text(encoding="utf-8").splitlines()]
        finally:
            OV.JOURNAL, memstore.FORTS_DIR = keep, dir0
    assert [e["kind"] for e in got] == ["migrant_word", "migrant_call", "migrant_word"], got


@test("no feature's line can take the journal's own key: whose fort it is comes last")
def _():
    src = (ROOT / "brain/overseer_cycle.py").read_text(encoding="utf-8")
    at = src.index("features.journal(state, memory, PLANNER_CONFIG)")
    assert '**e, "fort": key})' in src[at:at + 200], src[at:at + 200]


if __name__ == "__main__":
    finish()
