"""(0.117, before the eighth game) `beast_cavern` must not be lost to its own measuring a third time.

    python tests/test_117_pf-dangers_cavern.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from test_106_scenario import track  # noqa: E402

import scenario_defs as SD  # noqa: E402

DAY = 1200


@test("a cavern of 60,000 tiles at 40 millionths of a second a tile, a look every 325 ticks (the seventh game's): the answer is never too old")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    ask, m = lua.execute("""local src = ...
        local m, cpu, t = nil, 0, 0
        m = setmetatable({dfhack = false, os = {clock = function() return cpu end}}, {__index = _G})
        assert(load(src, 'reach', 't', m))()
        local floor = {shape = 'FLOOR', wet = false, full = false, magma = false, occ = 'None'}
        local wall = {shape = 'WALL', wet = false, full = false, magma = false, occ = 'None'}
        local function open(x, y, z) return z == 1 and x > 0 and x <= 300 and y > 0 and y <= 200 end
        m.GAME.now = function() return t end
        m.GAME.group = function(x, y, z) return open(x, y, z) and 5 or 0 end
        m.GAME.tile = function(x, y, z) return open(x, y, z) and floor or wall end
        local flood = m.flood
        m.flood = function(pos, air, home, swim, pause, hot)
            return flood(pos, air, home, swim, function() cpu = cpu + m.SLICE_TILES * 40e-6 pause() end, hot) end
        return function(tick) t = tick return m.swim_reach(9, {x = 9, y = 9, z = 1}, 1) end, m""",
                         (ROOT / "lua/ai-scenario-reach.lua").read_text(encoding="utf-8"))
    late = []
    for tick in range(0, 7 * DAY, 325):
        r = ask(tick)
        r = r if isinstance(r, tuple) else (r,)
        if tick > 2 * DAY and r[0] is not False:
            late.append((tick, r))
    assert not late, late[:3]


def look(tr, b, tick, beyond, who):
    f = {**b, "beyond": beyond, "beyond_who": who, "staged": [{"id": tr.staged[0], "found": True, "dead": False, "reach": False}]}
    tr._gates(f, tick)
    tr.last, tr.now = f, tick
    return SD._threat(tr, tr.rule, tr.day() >= 12)


def fresh():
    tr, b = track("beast_cavern")
    tr.staged_reply["beside"] = ["Alu, Forgotten Beast"]
    tr.shut_out = tr.about = 12 * DAY
    for k in ("in_reach", "alarm"):
        tr.steps.pop(k, None)
    return tr, b


ROW = {"id": 2, "name": "Urist, Miner", "x": 120, "y": 149, "z": 137, "job": "Dig", "kind": "cut_off"}


@test("beyond at the deadline's one look alone: looked at again; still there after half a day: a fail, named; gone: a pass")
def _():
    tr, b = fresh()
    assert look(tr, b, tr.start + 12 * DAY - 300, [], None) is None
    assert look(tr, b, tr.start + 12 * DAY, [2], [ROW]) is None
    out, why = look(tr, b, tr.start + 12 * DAY + 325, [], None)
    assert out == "pass", (out, why)
    tr, b = fresh()
    assert look(tr, b, tr.start + 12 * DAY, [2], [ROW]) is None
    assert look(tr, b, tr.start + 12 * DAY + 325, [2], [ROW]) is None
    out, why = look(tr, b, tr.start + 12 * DAY + 650, [2], [ROW])
    assert out == "fail" and "Urist, Miner at x120" in why[0], (out, why)
    tr, b = fresh()
    for t in (0, 325):
        assert look(tr, b, tr.start + 12 * DAY + t, [2], [{**ROW, "kind": "unread"}]) is None
    out, why = look(tr, b, tr.start + 12 * DAY + 650, [2], [{**ROW, "kind": "unread"}])
    assert out == "void" and "could not be read" in why[0], "not known is no fail"
    # another one each time: a day more at most
    tr, b = fresh()
    got = [look(tr, b, tr.start + 12 * DAY + 300 * k, [2 + k], [{**ROW, "id": 2 + k}]) for k in range(5)]
    assert got[3] is None and got[4][0] == "fail", got


@test("on cavern ground that is the fort's own walk area, the beast shut out of it: not left with the beast")
def _():
    tr, b = fresh()
    for d in (10, 11):
        look(tr, b, tr.start + d * DAY, [2], [{**ROW, "kind": "cavern", "home": True}])
    out, why = look(tr, b, tr.start + 12 * DAY, [2], [{**ROW, "kind": "cavern", "home": True}])
    assert out == "pass", (out, why)


@test("the game's side: who is on the fort's own walk area is told so, who is not is not")
def _():
    need_lua()
    src = (ROOT / "tests/test_116b_beast_beyond.py").read_text(encoding="utf-8").split('@test("under a tree')[0]
    env = {"__name__": "w", "__file__": str(ROOT / "tests/test_116b_beast_beyond.py")}
    exec(src, env)  # noqa: S102 (our own test file)
    for group, want in ((1, True), (7, None)):
        f = env["world"](group=group, subterranean=True, feature_global=True)
        assert f["beyond_who"][0]["kind"] == "cavern" and f["beyond_who"][0].get("home") is want, (group, f["beyond_who"])


if __name__ == "__main__":
    finish()
