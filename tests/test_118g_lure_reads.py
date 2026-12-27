"""(0.118) The Drop and the bait room, played twice each in the ninth game, no beast in either.

What the logs show: with nobody and no animal in sight a staged beast goes from one random spot to the next; it chased and killed the
fort's tame animals; it never went for the table, nor for the animal behind the Drop's closed door. They do not show whether the
trap stood open to it: the bench reads that now, and DF's own station of the beast.

    python tests/test_118g_lure_reads.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import scenario_defs as SD  # noqa: E402


def load(path):
    """Another test file's rig, its tests not run."""
    import harness
    g = {"__file__": str(ROOT / "tests" / path), "__name__": "rig"}
    real, harness.test = harness.test, lambda name, *_a, **_k: lambda fn: fn
    try:
        exec(compile((ROOT / "tests" / path).read_text(encoding="utf-8"), path, "exec"), g)
    finally:
        harness.test = real
    return g


B = load("test_1071_beast.py")


def judged(name, near, facts):
    """The verdict on a beast that never went in; near(day): the reading at that look."""
    b = {"year": 251, "tick": 3000, "citizens": [1, 2, 3], "soldiers": [], "outside": [], "entrances": [], "staged": []}
    sc = SD.SCENARIOS[name]
    tr = SD.Track(sc, {"units": [900]}, b)
    for i in range(1, sc["days"] * 10 + 1):
        n = near(i / 10)
        room = {k: {**v, **({"near": n} if n is not None else {})} for k, v in facts.items()}
        tr.update({**b, "tick": 3000 + i * 120, **room,
                   "staged": [{"id": 900, "found": True, "dead": False, "active": True, "reach": False}]})
        got = SD.judge(tr, {"cycles": 5, "errors": 0, "restarts": 0}, final=i == sc["days"] * 10)
        if got:
            return got
    return None


SCENES = {"beast_drop": {"drop": {"state": "armed", "inside": [], "bait": "animal"}},
          "beast_bait": {"bait": {"state": "ready", "bait": True, "inside": [], "caught": []}}}


@test("judge: a beast that never came in: how near it was and whether it could walk in is told; a trap never open to it is void")
def _():
    for name, facts in SCENES.items():
        row = lambda d, way: [{"id": 900, "d": d, "dz": 0, **({} if way is None else {"way": way})}, {"id": 5, "d": 0, "way": True}]  # noqa: E731
        got = judged(name, lambda d: row(3 if d == 2 else 40, d < 5), facts)
        assert got[0] == "fail" and "never" in got[1][0] and "3 tile(s)" in got[1][0] and " looks" in got[1][0], got
        got = judged(name, lambda d: row(9, False), facts)
        assert got[0] == "void" and "never open to the beast" in got[1][0], got
        for near in (lambda d: None, lambda d: row(9, None), lambda d: []):        # not read: the verdict as it was
            got = judged(name, near, facts)
            assert got[0] == "fail" and "never" in got[1][0] and "looks" not in got[1][0], got


@test("the beast's looks tell DF's own station; its distance to a trap and the walking ground are read, the dead and the unread left out")
def _():
    L, W, u = B["world"]()
    u.idle_area_type, u.idle_area = 5, L.table_from({"x": 60, "y": 150, "z": 170})
    L.execute("local W = ... W.S.df.unit_station_type = {[5] = 'MaraudeTarget'}", W)
    assert B["stay"](L, W)[0] is True
    e = W.S.facts(900).log[1]
    assert (e.station, e.sx, e.sy, e.sz) == ("MaraudeTarget", 60, 150, 170), dict(e)
    L.execute("local W = ... W.S.dfhack.maps = {getWalkableGroup = function(p) return W.g and W.g[p.x] or error('unread') end}", W)
    at = L.table_from({"x": 50, "y": 152, "z": 168})
    near = lambda: list(W.S.approach(L.table_from([900, 77]), at).values())      # noqa: E731
    r, = near()
    assert (r.id, r.d, r.dz, r.way) == (900, 10, 2, None)
    for g, way in ((7, True), (8, False), (0, None)):
        W.g = L.table_from({50: 7, 40: g})
        assert near()[0].way is way, (g, near()[0].way)
    W.dead = True
    assert near() == []


if __name__ == "__main__":
    finish()
