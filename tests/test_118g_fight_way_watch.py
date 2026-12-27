"""(0.118g) cavern_open, the ninth game: the way's gate stood open for one below, the beast came at a run, and the drawbridge was
"raised already" at the alarm (tick 151) with the beast on the stair behind it (x103 y156 z140): two dead. The watcher looked every
100 ticks and the bridge takes 100 more; a beast runs a tile in 8 (the scene's own track).

    python tests/test_118g_fight_way_watch.py
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
import harness  # noqa: E402
from harness import finish, test  # noqa: E402


def names_of(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tests" / f"{name}.py")
    mod, real = importlib.util.module_from_spec(spec), harness.test
    harness.test = lambda *_a, **_k: (lambda fn: fn)
    try:
        spec.loader.exec_module(mod)
    finally:
        harness.test = real
    return mod


def run(first_look, below=True, far=None):
    """A beast comes along the cavern floor to the open way: (tick the bridge was signalled, tick the beast reached its tile)."""
    T = names_of("test_110_caverns_open")
    f = T.Fort(lag=0, cave_x=22)              # (door and drawbridge 8 apart; fort B: 7)
    assert f.play(200, T.READY) is not None, f.log[-5:]
    f.report()
    W, L = f.W, f.lua
    d = W.site[T.SITE]
    assert T.py(W.env.set_gate(True, "silk", False, False))["ok"]
    bridge = next(b for b in W.bld.values() if b.kind == "Bridge")
    door = d.plan.door
    beast = L.table_from({"id": 9, "flags1": L.table_from({}), "pos": L.table_from({"x": 0, "y": door.y, "z": door.z}), "enemy": L.table_from({"caste_flags": L.table_from({})})})
    L.execute("""local W, u = ...
        local env = getmetatable(W.env).__index
        env.df.global.world.units.active = {u}
        env.dfhack.units = setmetatable({isGreatDanger = function() return true end, isDanger = function() return true end, isDead = function() return false end,
            isActive = function() return true end, isInvader = function() return true end, getReadableName = function() return 'Beast' end}, {__index = function() return function() return false end end})
        env.dfhack.df2utf = function(s) return s end
        env.dfhack.timeout = function(n, _, fn) W.due, W.fn = n, fn return 1 end
        env.dfhack.timeout_active = function() return nil end""", W, beast)
    if below:                      # one of the fort's own on the cavern side
        W.cits = L.table_from([W.cits[1], L.table_from({"id": 2, "pos": L.table_from({"x": door.x + 3, "y": door.y, "z": door.z})})])
        W.env.beyond = L.eval("function() return {n = 1, first = 'Led'} end")
    W.env.CW_WATCH.on, W.env.CW_WATCH.timer = False, None
    beast.pos.x = far or door.x + 60
    W.env.watch_start()
    due, t, shut, looks = first_look, 0, None, 0
    while beast.pos.x > bridge.x:
        t += 1
        if t % 8 == 0:
            beast.pos.x -= 1
        if due is not None and t >= due:
            looks += 1
            W.fn()
            assert W.env.CW_WATCH.error is None, W.env.CW_WATCH.error
            due = t + W.due if W.env.CW_WATCH.on else None
        if shut is None and bridge.gate_flags.raised:
            shut = t
        if far and t > 3000:
            break
    return shut, t, looks


@test("a beast at a run finds the drawbridge up, one of ours still below, whenever the watcher's look falls")
def _():
    for first in range(5, 101, 5):
        shut, there, _n = run(first)
        assert shut is not None and shut + 100 <= there, (first, shut, there)


@test("nobody near: looked at no oftener than before")
def _():
    T = names_of("test_110_caverns_open")
    f = T.Fort(lag=0)
    assert f.play(200, T.READY) is not None
    f.W.env.set_gate(True, "silk", False, False)
    f.lua.execute("""local W = ...
        local env = getmetatable(W.env).__index
        env.dfhack.timeout = function(n, _, fn) W.due, W.fn = n, fn return 1 end
        env.dfhack.timeout_active = function() return nil end""", f.W)
    f.W.env.CW_WATCH.on, f.W.env.CW_WATCH.timer = False, None
    f.W.env.watch_start()
    f.W.fn()
    assert f.W.env.CW_WATCH.error is None and f.W.env.CW_WATCH.on and f.W.due == 100, (f.W.due, f.W.env.CW_WATCH.error)


if __name__ == "__main__":
    finish()
