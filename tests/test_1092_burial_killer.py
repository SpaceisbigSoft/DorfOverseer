"""(0.109.2) The corner coffins' cap counts neither those taken down nor those
with a body in them (at 40 placed the way was shut for good); a killer whose
unit is gone keeps its number in the death event.

    python tests/test_1092_burial_killer.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import test_bridge_memory as BM  # noqa: E402
import test_fix148_misc as M  # noqa: E402
import test_r47_welfare as W  # noqa: E402
from planner_core import Memory  # noqa: E402


def fort(kinds, at=0):
    """A fort whose save holds a corner coffin a kind: full, free, or gone (nothing stands there)."""
    lua, env, w = W.lua_world()
    w.citizen(W.T(lua, {"id": 1}))
    w.site["ai-overseer/welfare"] = W.T(lua, {"cook": {}, "corner": [
        {"x": 2 * i, "y": 1, "z": 92, "at": at} for i in range(len(kinds))]})
    make = lua.eval("function(full) local b = {contained_items = full and {{use_mode = 0, item = {getType = function() return 'CORPSE' end}}} or {}}"
                    " function b:getType() return 'Coffin' end function b:getBuildStage() return 1 end"
                    " function b:getMaxBuildStage() return 1 end return b end")
    for i, k in enumerate(kinds):
        if k != "gone":
            w.bat[f"{2 * i},1,92"] = make(k == "full")
    w.projects = W.T(lua, [{"kind": "storage", "phase": "done", "area": {"x1": 0, "y1": 0, "x2": 9, "y2": 9, "z": 91}}])
    w.spots[91] = W.T(lua, [{"x": 1, "y": 1}, {"x": 4, "y": 1}])
    return env


def need_lua():
    return W.LuaRuntime is not None


@test("lua: 40 kept, some full or taken down: more coffins, the gone forgotten; 40 without a body: refused")
def _():
    if not need_lua():
        return
    r = W.py(fort(["full"] * 40).place_corner_coffins(2, False))
    assert r["ok"] and r["kept"] == 42, r
    env = fort(["free"] * 38 + ["gone"] * 2)
    assert W.py(env.report())["corner"]["placed"] == 38
    r = W.py(env.place_corner_coffins(5, False))
    assert r["ok"] and r["kept"] == 40, r
    r = W.py(fort(["free"] * 40).place_corner_coffins(2, False))
    assert not r["ok"] and "40 coffins already stand" in r["error"], r
    r = W.py(fort(["full"] * 200).place_corner_coffins(2, False))
    assert not r["ok"], r


@test("lua: a spot just placed (nothing read there yet) is not forgotten")
def _():
    if not need_lua():
        return
    env = fort(["gone"] * 3, at=10 ** 9)
    assert W.py(env.report())["corner"]["placed"] == 3


@test("brain: 40 corner coffins with bodies in them: more asked for; 40 waiting or free: not")
def _():
    s = M.corner_state(40)
    s["welfare"]["corner"]["free"] = 0
    props, _you = M.corner_run(s, Memory())
    assert props, props
    s["welfare"]["corner"]["free"] = 40
    assert not M.corner_run(s, Memory())[0]
    s = M.corner_state(200)
    s["welfare"]["corner"]["free"] = 0
    assert not M.corner_run(s, Memory())[0]


@test("lua: death_details: the killer's unit gone: its number kept, no name or kind made up; no killer: no number")
def _():
    if not need_lua():
        return
    env = BM.H.module()
    r = BM.LUA.execute(r"""
    local env, df, dfhack = ...
    df.death_type = {[2] = 'STRUCK_DOWN', [3] = 'THIRST'}
    local v1, v2 = {id = 5, counters = {death_id = 70}}, {id = 6, counters = {death_id = 71}}
    df.unit = {find = function(id) return ({[5] = v1, [6] = v2})[id] end}
    df.incident = {find = function(id) return ({[70] = {death_cause = 2, criminal = 9},
                                                [71] = {death_cause = 3, criminal = -1}})[id] end}
    dfhack.units = dfhack.units or {}
    dfhack.units.isGhost = function() return false end
    env.DEATHS_TOLD = {}
    local a, b = {}, {}
    env.death_details(a, 5)
    env.death_details(b, 6)
    return {id = a.killer_id or false, name = a.killer or false, kind = a.killer_kind or false, none = b.killer_id or false}
    """, env, BM.H.df, BM.H.dfhack)
    assert (r["id"], r["name"], r["kind"], r["none"]) == (9, False, False, False), dict(r)


if __name__ == "__main__":
    finish()
