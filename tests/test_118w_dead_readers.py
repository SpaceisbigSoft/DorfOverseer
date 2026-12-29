"""(0.118w dead) What two outside readers found in the killers, the berserk, the insane and the cook, and proved true.

    python tests/test_118w_dead_readers.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import test_109_berserk as BE  # noqa: E402
import test_item3_killers as K3  # noqa: E402
import test_r112_killers_hold as HOLD  # noqa: E402
import test_r41_insane as INS  # noqa: E402
import test_r47_welfare as TW  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import TICKS_PER_YEAR  # noqa: E402


@test("brain: a killing three years old leaves the report: the miserable killer in his cell stays, a calm one goes, one with no cell is forgotten")
def _():
    m, cell = Memory(), [{"unit_id": HOLD.MUTE, "locked": True}]
    old = 3 * TICKS_PER_YEAR - 100
    HOLD.run(HOLD.state([HOLD.krow(HOLD.MUTE, "Muterazor", ago=old), HOLD.krow(HOLD.DIAM, "Diamondlenses", ago=old)], cells=cell), m)
    sad = [HOLD.trow(HOLD.MUTE, "Muterazor", year=1)]
    for _i in range(2):
        cells, notes = HOLD.run(HOLD.state([], cells=cell, tantrums=sad), m)
        assert not any("no longer needed" in p.reason for p in cells), cells
        assert any("kept in the AI's cell" in n for n in notes), notes
    assert list(m.killer_book["kills"]) == [str(HOLD.MUTE)], m.killer_book
    cells, _n = HOLD.run(HOLD.state([], cells=cell), m)
    assert cells and "no longer needed" in cells[0].reason, cells


@test("lua: a murderer kept in a room with no door is moved once one with a door is free, and the report asks for it")
def _():
    need_lua()
    lua, env, w = K3.world()
    T = K3.T
    K3.unit(lua, w, id=3, name="Murd", citizen=True, pos={"x": 50, "y": 50, "z": 100})
    for v in (20, 21):
        K3.victim(lua, w, v)
        K3.kill(lua, w, 3, v)
    w.bedrooms[1] = T(lua, {"id": 70, "x1": 49, "y1": 49, "x2": 51, "y2": 51, "z": 100, "assigned_unit_id": -1})
    ask = T(lua, {"units": [3]})
    env.cell(ask, False), env.cell(ask, False)
    c = K3.py(env.report())["cells"][0]
    assert not c.get("locked") and c["shut"] is False and "door_free" not in c, c      # (0.119: no door, not locked)
    w.bedrooms[2] = T(lua, {"id": 71, "x1": 60, "y1": 49, "x2": 62, "y2": 51, "z": 100, "assigned_unit_id": -1})
    w.door(T(lua, {"id": 300, "x": 59, "y": 50, "z": 100}))
    assert K3.py(env.report())["cells"][0]["door_free"] is True
    env.cell(ask, False)
    assert env.state().cells["3"].zone == 71 and not env.state().cells["3"].locked


@test("brain: a locked cell is asked for again only while a room with a door waits for him")
def _():
    row = HOLD.krow(HOLD.DENT, "Dentconstruct")
    cell = {"unit_id": HOLD.DENT, "locked": True, "shut": False, "why": "it has no door", "pile": True, "drink": 3, "food": 2}
    assert HOLD.run(HOLD.state([row], cells=[cell]), Memory())[0] == []
    cells, _n = HOLD.run(HOLD.state([row], cells=[dict(cell, door_free=True)]), Memory())
    assert cells and cells[0].action["units"] == [HOLD.DENT], cells


@BE.lua_test("lua: a full squad led by the first captain does not keep the two from being drafted: another squad with places takes them")
def _():
    w = BE.World(soldiers=None)
    o = w.lua.table_from
    for i in range(10):                            # ten far away, out of reach
        w.W.unit(500 + i, f"Far{i}", 10 + i, 10, 100, o({}))
    w.squad(*range(500, 510), id=5)
    w.squad(BE.MIL, id=192)
    w.mad()
    w.W.look(2)
    got = [u for u in w.W.units if w.W.units[u].military.squad_id == 192 and u != BE.MIL]
    assert len(got) == 2 and w.targets() == [[BE.MAD]], (got, dict(w.row()))


@BE.lua_test("lua: one berserk behind a shut wall of ours sounds no alarm and calls nobody; the wall down, he does")
def _():
    w = BE.World()
    w.squad(BE.MIL, BE.POT)
    w.W.kept = True
    w.lua.execute("local W = ... W.mods['ai-feat-weres'] = {holds = function() return W.kept end}", w.W)
    w.mad()
    w.W.look(5)
    assert not w.W.alarm_at and w.targets() == [], w.targets()
    w.W.kept = False
    w.W.look(3)
    assert w.W.alarm_at and w.targets() == [[BE.MAD]]


@test("lua: a door that rested is counted again when its rest is over, with no guard run between")
def _():
    need_lua()
    lua, env, w = INS.world()
    INS.fort(lua, w)
    INS.guard(lua, env)
    INS.advance(env, env.LOCK_MAX_TICKS)
    r = INS.py(env.report())
    assert (r["locks"], r["list"][0]["doors"]) == (0, 0), r
    INS.advance(env, env.REST_TICKS - 1)
    assert INS.py(env.report())["list"][0]["doors"] == 0
    INS.advance(env, 1)
    assert INS.py(env.report())["list"][0]["doors"] == 1


@test("lua: the kitchen is kept for nobody in chains or held by the killers' rule")
def _():
    need_lua()
    lua, env, w = TW.lua_world()
    T = TW.T
    for i, cook in ((3, 5), (4, 3), (5, 1)):
        w.citizen(T(lua, {"id": i, "nm": f"C{i}", "cook": cook}))
    w.byid[3].flags1 = T(lua, {"caged": False, "chained": True})
    env.reqscript = lua.eval("function(old) return function(n) if n == 'ai-killers' then return {is_held = function(u) return u.id == 4 end} end "
                             "return old(n) end end")(env.reqscript)
    w.kitchen(50)
    assert TW.py(env.train_cook(False, False))["unit_id"] == 5


if __name__ == "__main__":
    finish()
