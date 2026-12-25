"""(0.111) The staged scene of the refuge and the second line: its judge (brain/scenario_defence.py) and what the
game's side tells it (lua/ai-defence-works.lua bench()).

    python3 tests/test_111_gatekeep_scene.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "brain"))
from defence_world import back  # noqa: E402
from harness import finish, test  # noqa: E402
import scenario_defs as SD  # noqa: E402
from test_111_gatekeep_oneway import A, foes, gates, look, two  # noqa: E402

BASE = {"year": 257, "tick": 1000, "citizens": [1, 2, 3], "soldiers": [3]}


def play(*looks, deaths=(), days=14):
    """looks: (day, up, cut, danger over). The judge's answer at the last one."""
    sc = SD.SCENARIOS["defence_beast"]
    tr = SD.Track(sc, {"units": [9]}, dict(BASE))
    for day, up, cut, over in looks:
        t = 1000 + int(day * 1200)
        f = dict(BASE, tick=t, staged=[{"id": 9, "found": True, "dead": over, "reach": False}],
                 defence_works={"state": "ready", "up": list(up), "cut": list(cut)})
        tr.update(f)
        tr.last = f
        tr.deaths = [dict(d) for d in deaths]
    return SD.judge(tr, {"cycles": 5}, looks[-1][0] >= days)


@test("up while the danger is there and down within the day after: passed, a day later")
def _():
    run = [(0, [], [], False), (0.2, ["line:a"], [], False), (1, ["line:a", "refuge"], [2], False), (1.2, ["line:a"], [], True),
           (1.4, [], [], True)]
    assert play(*run) is None
    out = play(*run, (2.3, [], [], True))
    assert out and out[0] == "pass", out


@test("still up a day after, one shut off for over half a day, one crushed by a bridge: failed; no bridge ever up: void")
def _():
    out = play((0, [], [], False), (0.2, ["refuge"], [], False), (1, ["refuge"], [], True), (2.1, ["refuge"], [], True))
    assert out[0] == "fail" and "still up" in out[1][0], out
    out = play((0, [], [], False), (0.2, ["line:a"], [2], False), (0.5, ["line:a"], [2], False), (0.8, ["line:a"], [2], False))
    assert out[0] == "fail" and "shut off" in out[1][0], out
    out = play((0, [], [], False), (0.2, ["line:a"], [], False), deaths=[{"id": 1, "staged": False, "soldier": True, "name": "Urist", "cause": "CRUSHED_BRIDGE"}])
    assert out[0] == "fail" and "bridge" in out[1][0], out
    out = play((0, [], [], False), (1, [], [], True), (2.2, [], [], True))
    assert out[0] == "void", out


@test("the game's side: not ready before both stand; who is before a raised line is told, and which way is kept")
def _():
    w = two()
    assert back(w.W.WK.bench())["state"] == "building"
    w = two(refuge=True)
    b = back(w.W.WK.bench())
    assert b["state"] == "ready" and not b["up"] and not b["cut"], b
    gates(w, "shut", "shut")
    foes(w, (18, 50, 100))
    look(w, 2)
    w.lua.execute("local W = ...; for i, u in ipairs(W.folk) do u.id = 100 + i end", w.W)
    w.W.move(2, 21, 50, 100)
    b = back(w.W.WK.bench())
    assert "line:" + A in b["up"] and b["cut"] == [102], b


if __name__ == "__main__":
    finish()
