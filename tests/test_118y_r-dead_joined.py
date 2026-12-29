"""(0.118y r-dead) What the outside readers found in the joined change about the killers' cells, the berserk and the
insane, and proved true; and that a berserk one walled in under a kill order leaves nobody stuck on it.

    python tests/test_118y_r-dead_joined.py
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
from planner import Memory  # noqa: E402
from planner_core import TICKS_PER_YEAR  # noqa: E402

T = K3.T


def murderer():
    """One who killed two, locked in a bedroom (49-51, 49-51) with no door."""
    lua, env, w = K3.world()
    u = K3.unit(lua, w, id=3, name="Murd", citizen=True, pos={"x": 50, "y": 50, "z": 100})
    for v in (20, 21):
        K3.victim(lua, w, v)
        K3.kill(lua, w, 3, v)
    w.bedrooms[1] = T(lua, {"id": 70, "x1": 49, "y1": 49, "x2": 51, "y2": 51, "z": 100, "assigned_unit_id": -1})
    env.cell(T(lua, {"units": [3]}), False), env.cell(T(lua, {"units": [3]}), False)
    c = env.state().cells["3"]
    assert not c.locked and c.move_error == "it has no door"
    c.locked, c.locked_at, c.wait, c.move_error = True, 0, None, None        # (0.119: as an older version's save has him)
    return lua, env, w, u


@BE.lua_test("lua: one berserk walled in under a kill order: the insane sweep takes the order off, and the drafted go home")
def _():
    w = BE.World(soldiers=None)
    w.squad(BE.MIL, id=192)
    w.mad()
    w.W.look(2)
    drafted = [u for u in w.W.units if w.W.units[u].military.squad_id == 192 and u != BE.MIL]
    assert len(drafted) == 2 and w.targets() == [[BE.MAD]], (drafted, w.targets())
    sweep = w.lua.execute("""
      local W, src = ...
      W.mods['ai-feat-weres'] = {holds = function() return true end}
      local env = setmetatable({}, {__index = W.env})
      env._G = env
      assert(load(src, 'ai-feat-safety', 't', env))()
      return env.sweep""", w.W, (ROOT / "lua" / "ai-feat-safety.lua").read_text(encoding="utf-8"))
    # (ai-feat-safety's look: the sweep first, then ai-berserk's)
    assert sweep(False).orders == 1 and w.targets() == [], w.targets()
    w.W.look()
    assert all(w.W.units[u].military.squad_id == -1 for u in drafted), [w.W.units[u].military.squad_id for u in drafted]
    assert not list(w.B.state().drafted)


@BE.lua_test("lua: a squad with one place left is passed over for one with places for both drafted")
def _():
    w = BE.World(soldiers=None)
    o = w.lua.table_from
    for i in range(9):                             # nine far away, out of reach: one place left
        w.W.unit(500 + i, f"Far{i}", 10 + i, 10, 100, o({}))
    w.squad(*range(500, 509), id=5)
    w.squad(BE.MIL, id=192)
    w.mad()
    w.W.look(2)
    got = dict(w.B.state().drafted)
    assert sorted(got.values()) == [192, 192], got


@BE.lua_test("lua: only a squad with one place: the second drafted follows at the next look, not 300 ticks later")
def _():
    w = BE.World(soldiers=None)
    o = w.lua.table_from
    for i in range(9):
        w.W.unit(500 + i, f"Far{i}", 10 + i, 10, 100, o({}))
    w.squad(*range(500, 509), id=5)
    BE.give(w, 16783, "ITEM_WEAPON_PICK")          # (a second one with a pick on them: only the armed join an armed one)
    BE.give(w, BE.MAD, "ITEM_WEAPON_AXE_BATTLE")   # (too strong for one alone)
    w.mad()
    w.W.look(4)
    drafted = dict(w.B.state().drafted)
    assert len(drafted) >= 2 and 5 in drafted.values(), drafted


@test("lua: the murderer out of his doorless room is moved all the same once a room with a door is free")
def _():
    need_lua()
    lua, env, w, u = murderer()
    w.bedrooms[2] = T(lua, {"id": 71, "x1": 60, "y1": 49, "x2": 62, "y2": 51, "z": 100, "assigned_unit_id": -1})
    w.door(T(lua, {"id": 300, "x": 59, "y": 50, "z": 100}))
    u.pos.x = 55
    c = K3.py(env.report())["cells"][0]
    assert c["why"] == "he is not in it" and c.get("door_free") is True, c


@test("lua: a door put into his room after he was locked in is locked too, once he is in there alone, and opened with the rest")
def _():
    need_lua()
    lua, env, w, u = murderer()
    d = w.door(T(lua, {"id": 301, "x": 48, "y": 50, "z": 100, "flags": {"exists": False}}))
    env.report()
    assert not d.door_flags.forbidden, "not built yet"
    d.flags.exists = True
    other = K3.unit(lua, w, id=4, name="Guest", citizen=True, pos={"x": 49, "y": 49, "z": 100})
    env.report()
    assert not d.door_flags.forbidden, "somebody is in there with him"
    other.pos.x = 90
    c = K3.py(env.report())["cells"][0]
    assert d.door_flags.forbidden and "stands unlocked" not in str(c.get("why")), c
    env.cell(T(lua, {"units": []}), False)
    assert not d.door_flags.forbidden and env.state().cells["3"] is None


@test("lua and brain: the cell's row says how unhappy he is, and one with no tantrum on record is kept by it")
def _():
    need_lua()
    lua, env, w, u = murderer()
    env.dfhack.units.getStressCategory = lua.eval("function() return 0 end")
    assert K3.py(env.report())["cells"][0].get("stress") == 0
    for stress, stays in ((0, True), (1, True), (4, False), (None, False)):
        m = Memory()
        cell = [{"unit_id": HOLD.MUTE, "locked": True, "stress": stress}]
        HOLD.run(HOLD.state([HOLD.krow(HOLD.MUTE, "Muterazor", ago=3 * TICKS_PER_YEAR - 100)], cells=cell), m)
        cells, notes = HOLD.run(HOLD.state([], cells=cell, tantrums=[]), m)
        assert any("no longer needed" in p.reason for p in cells) != stays, (stress, cells, notes)


@test("lua: a door the insane guard may not unlock now stays on its record and is opened later")
def _():
    need_lua()
    lua, env, w = INS.world()
    _u, d = INS.fort(lua, w)
    INS.guard(lua, env)
    assert d.door_flags.forbidden and len(list(env.state().locks)) == 1
    U = env.reqscript("ai-util")
    old = U.lock_door
    U.lock_door = lua.eval("function() return false, false end")
    w.units[1].mood = -1
    env.report()
    assert d.door_flags.forbidden and len(list(env.state().locks)) == 1, "forgotten: locked for good"
    U.lock_door = old
    env.report()
    assert not d.door_flags.forbidden and len(list(env.state().locks)) == 0


if __name__ == "__main__":
    finish()
