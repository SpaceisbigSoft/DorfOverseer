"""(0.119 night wellstall) B's save, project 94, night of 28 Dec: the cavern well nobody dug on.

Reserve (scn-20261228051746-b3ec): well placed 05:19:39, the hatch over its stair (1433, x134 y121 z150) ordered 05:23:05,
locked by the seal 05:23:28, the last level let go to dig 05:24:42: 3 of 17 tiles, "no worker" for 115 days. The same in
armies (1440, 8 of 17, 200 days), irrigation (1400) and job (1442). The beast sat in Cavern2 (z114-118), the shaft's bottom
in Cavern1.

    python tests/test_119_nwellstall_seal.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_saved = harness.test, harness.make_test, harness.finish
harness.test, harness.finish = (lambda name: (lambda f: f)), (lambda *a, **k: None)
harness.make_test = lambda **k: (lambda name: (lambda f: f))
import test_110_beasts_seal as BS  # noqa: E402
import test_r47_wellsafe as S  # noqa: E402
harness.test, harness.make_test, harness.finish = _saved
from harness import finish, need_lua, test  # noqa: E402

HATCH = {"x": 71, "y": 58, "z": 70}


def well(phase="dig", bottom="WALL", kind="hatch", released=True, locked=True, gate=None):
    """The well with its last level let go to dig (`released`), as at 05:24:42; the danger's distance is DIST."""
    S._reset()
    S.add_project(S.well_rec(94, phase=phase, released=released or None, fort_door=S.LUA.table_from(dict(HATCH, kind=kind))))
    S.W.set(70, 58, 63, S.LUA.table_from({"shape": bottom}))
    S.W.set(71, 58, 63, S.LUA.table_from({"shape": bottom if bottom == "WALL" else "STAIR_UP"}))
    S.LUA.globals().LOCKED, S.LUA.globals().GATE, S.LUA.globals().DIST = locked, gate, None
    S.LUA.execute("""local WS, B = ...
        WAS_T, WAS_G, WAS_B = WAS_T or B.shaft_threats, WAS_G or B.shaft_gate_state, WAS_B or {WS.BUILDING_FN}
        B.shaft_threats = function(w) return DIST and DIST <= (w[1].shut and 50 or 40) and {{d = DIST}} or {} end
        B.shaft_gate_state = function() return {state = GATE or 'no_hatch'} end
        WS.BUILDING_FN = function(x, y, z)
            if x == 71 and y == 58 and z == 70 then return {type = 'Hatch', built = true, locked = LOCKED, id = 1433} end end""", S.WS, S.B)


def back():
    S.LUA.execute("local WS, B = ...; B.shaft_threats, B.shaft_gate_state, WS.BUILDING_FN = WAS_T, WAS_G, WAS_B[1]", S.WS, S.B)


def skip():
    return S.WS.door_seal_skip(S.LUA.table_from(HATCH))


def let_go():
    return S.WS.door_let_go(S.LUA.table_from(HATCH), None)


@test("the last level let go to dig: the hatch over the stair is let go and left open, rock or open below, hatch or door")
def _():
    need_lua()
    try:
        for bottom in ("WALL", "EMPTY"):
            for kind in ("hatch", "door"):
                well(bottom=bottom, kind=kind)
                assert "still dug from its stair" in (skip() or ""), (bottom, kind)
                assert "miners" in (let_go() or ""), (bottom, kind)
    finally:
        back()


@test("a danger near the shaft: locked as before; open it counts from 40 tiles, locked till past 50 (no flapping)")
def _():
    need_lua()
    try:
        well(bottom="EMPTY", locked=True)
        S.LUA.globals().DIST = 45
        assert skip() is None and let_go() is None
        S.LUA.globals().LOCKED = False
        assert skip()
        S.LUA.globals().DIST = 38
        assert skip() is None and S.WS.work_in_danger(S.B.load_projects()) == 94
        S.LUA.globals().DIST = None
        assert S.WS.work_in_danger(S.B.load_projects()) is None
    finally:
        back()


@test("furnished: open only while the hatch at the bottom is still to be linked; done, given up, or never let go: locked as before")
def _():
    need_lua()
    try:
        for kw, want in (({"phase": "furnish", "gate": "unlinked"}, True), ({"phase": "furnish", "gate": "open"}, False),
                         ({"phase": "done", "gate": "no_hatch"}, False), ({"phase": "cancelled"}, False),
                         ({"released": False}, False)):
            well(bottom="EMPTY", **kw)
            assert bool(skip()) is want and bool(let_go()) is want, kw
    finally:
        back()


@test("the renewal the sweep asks for in vain names the locked hatch")
def _():
    need_lua()
    well()
    try:
        S.add_project(S.well_rec(95, phase="dig", dig_done="open", up=S.LUA.table_from({"zs": S.LUA.table_from([64, 70])}),
                                 fort_door=S.LUA.table_from(dict(HATCH, kind="hatch"))))
        S.LUA.execute("WAS_F = {dfhack.buildings}; dfhack.buildings = {findAtTile = function() return {door_flags = {forbidden = LOCKED}} end}")
        assert "is locked, no miner gets down" in S.B.renew_well_dig(95, 2, True).error
        S.LUA.globals().LOCKED = False
        assert S.B.renew_well_dig(95, 2, True).error.endswith("waits for the levels under it")
    finally:
        S.LUA.execute("dfhack.buildings = WAS_F[1]")
        back()


@test("the seal's beat looks at such a well every 100 ticks, and has the full seal run at once when a danger is near")
def _():
    need_lua()
    w = BS.World()
    w.lua.execute("""local F, G = ...
        local was = F.reqscript
        ASKED, NEAR, TH = 0, nil, was('ai-threats')
        TH.SEAL_WATCH = {full = 5}
        F.reqscript = function(n)
            if n == 'ai-well-safety' then return {work_in_danger = function() ASKED = ASKED + 1; return NEAR end} end
            if n == 'ai-builder' then return {watch_projects = function() return {list = {}} end, load_projects = function() return {list = {}} end} end
            return was(n) end""", w.F, w.G)
    g = w.lua.globals()
    for _i in range(5):
        w.F.beat()
        w.G.t += 50
    assert g.ASKED == 3 and g.TH.SEAL_WATCH.full == 5, g.ASKED
    g.NEAR = 94
    w.G.t += 100
    w.F.beat()
    assert g.TH.SEAL_WATCH.full is None


if __name__ == "__main__":
    finish()
