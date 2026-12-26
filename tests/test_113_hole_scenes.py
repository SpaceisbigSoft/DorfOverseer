"""(0.113 hole) The two voids of the fourth game (0.112, fort B, 25 Dec 2026): `stranded` judged its gates in the tick they
were pulled ("entrance 1 did not shut", then six times "is shut already", then "entrance 2 did not shut"); `beast_cavern`
found Alu in Cavern2, as fort B always has.

    python tests/test_113_hole_scenes.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import scenario_defs as SD  # noqa: E402
from test_106_scenario import lua_world, track  # noqa: E402


def ticks(w, n):
    """n ticks of the game: its timers."""
    end = w.now + n
    while True:
        due = [(t.at, i) for i, t in w.timers.items() if t.at <= end]
        if not due:
            break
        at, i = min(due)
        f, w.now = w.timers[i].f, at
        w.timers[i] = None
        f()
    w.now = end


@test("a gate that takes some ticks: not judged in the tick it is pulled, not opened again; the next asking puts them out")
def _():
    need_lua()
    ask, w, env, back = lua_world()
    w.slow = True
    r = ask("strand", args={"count": 2})
    assert r["rejected"] is True and "did not shut yet" in r["error"] and w.units[2].pos.x == 12, r
    assert list(w.calls.values()) == ["shut 1"]
    w.bld.gate_flags.raised = True
    ticks(w, 400)
    r = ask("strand", args={"count": 2})
    assert r["ok"] is True and r["units"] == [2, 3] and r["entrances"] == [1] and w.units[2].pos.x >= 50, r
    n = len(w.calls)
    w.bld.gate_flags.raised = w.bld.gate_flags.raising = False
    ticks(w, 3000)
    assert len(w.calls) == n, "once they are out the gates are the fort's own again"


@test("somebody on the bridge: pulled again each 75 ticks till it goes; nobody asks any more: opened, once")
def _():
    need_lua()
    ask, w, env, back = lua_world()
    w.on_bridge = True
    ask("strand", args={"count": 2})
    ticks(w, 200)
    assert list(w.calls.values()) == ["shut 1"] * 3
    w.on_bridge = False
    ticks(w, 100)
    assert w.bld.gate_flags.raised is True
    assert ask("strand", args={"count": 2})["ok"] is True
    ask, w, env, back = lua_world()
    w.on_bridge = True
    ask("strand", args={"count": 2})
    ticks(w, 4000)
    assert list(w.calls.values())[-1] == "open 1" and list(w.calls.values()).count("open 1") == 1
    w.bld.gate_flags.raised = True                       # shut by the fort itself: not ours
    assert "shut already" in ask("strand", args={"count": 2})["error"]


def alu(w, x=30, group=3, gid=3):
    w.great[700], w.hidden[700] = True, True
    w.active[len(w.active) + 1] = w.unit(700, x)
    w.layer(gid)
    return group


@test("Alu in the air or on a walk area of its own below: the beast is staged beside it; in the fort's own, or in the same cavern: not")
def _():
    need_lua()
    for area, spot, ok in ((0, 2, True), (3, 2, True), (1, 2, False), (2, 2, False)):
        ask, w, env, back = lua_world()
        alu(w, x=31)
        env.dfhack.maps.getWalkableGroup = lambda p, a=area, s=spot: a if p.x == 31 else s if p.x == 30 else 2 if p.x >= 50 else 1
        r = ask("beast_cavern")
        assert (r["ok"] is True) is ok, (area, r)
        if ok:
            assert len(r["beside"]) == 1 and "700" in r["beside"][0], r
        else:
            assert "already about" in r["error"], r
    ask, w, env, back = lua_world()                      # not in a cavern: as before
    alu(w, x=31, gid=-1)
    env.dfhack.maps.getWalkableGroup = lambda p: 0 if p.x == 31 else 2 if p.x >= 50 else 1
    assert "already about" in ask("beast_cavern")["error"]


@test("the verdict with Alu there: the seal held three days with the beast at its end is a pass; one that came in is none")
def _():
    rule = SD.SCENARIOS["beast_cavern"]["rule"]

    def judged(shut_out, beside, reach=False):
        tr, b = track("beast_cavern")
        if beside:
            tr.staged_reply["beside"] = beside
        tr.last = {**b, "beyond": [], "staged": [{"id": tr.staged[0], "reach": reach, "found": True, "dead": False}]}
        tr.now = tr.start + 12 * SD.DAY
        tr.about = tr.shut_out = shut_out * SD.DAY
        for k in ("in_reach", "alarm"):
            tr.steps.pop(k, None)
        tr.beyond_ever = False
        return SD._threat(tr, rule, True)
    assert judged(11, ["Alu, Forgotten Beast"])[0] == "pass"
    assert judged(1, ["Alu, Forgotten Beast"])[0] == "void"
    assert judged(11, None)[0] == "void"
    assert judged(11, ["Alu, Forgotten Beast"], reach=True)[0] == "fail"


if __name__ == "__main__":
    finish()
