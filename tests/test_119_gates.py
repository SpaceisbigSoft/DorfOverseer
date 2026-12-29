"""Shut for an army while the fort's own still have time to get clear.

    python3 tests/test_119_gates.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

need_lua()
_g: dict = {"__file__": str(ROOT / "tests" / "test_106_gates.py"), "__name__": "gates_rig"}
_src = (ROOT / "tests" / "test_106_gates.py").read_text(encoding="utf-8")
exec(compile(_src[:_src.index("# --- 1. the danger's distance")], "106rig", "exec"), _g)
LUA, t, beast, shut = _g["LUA"], _g["t"], _g["beast"], _g["shut"]
HATCH = 108

LOAD = r"""
local E, race, first = ...
local old, modules = E.reqscript, {}
local function get(name)
    if name == 'ai-gates' then return E end
    if name == 'ai-util' then
        return setmetatable({abs_tick = function() return E.G.t end}, {__index = old(name)})
    end
    return modules[name] or old(name)
end
for name, src in pairs({['ai-gate-race'] = race, ['ai-gate-first'] = first}) do
    local env = setmetatable({reqscript = get}, {__index = E})
    modules[name] = env
    assert(load(src, name, 't', env))()
end
E.reqscript = get
E.now_tick_abs = function() return E.G.t end
local first = modules['ai-gate-first']
local saved
first.GAME.load = function() return saved end
first.GAME.save = function(data) saved = data return true end
return modules['ai-gate-race'], first
"""

PATH_IN = r"""
local u, tx, ty = ...
local xs, ys, zs = {}, {}, {}
local x, y, z = u.pos.x, u.pos.y, u.pos.z
local function add(a, b, c)
    table.insert(xs, a)
    table.insert(ys, b)
    table.insert(zs, c)
end
while x ~= tx or y ~= ty do
    x = x + (x < tx and 1 or x > tx and -1 or 0)
    y = y + (y < ty and 1 or y > ty and -1 or 0)
    add(x, y, z)
end
add(x, y, 170)
local function vec(a)
    return setmetatable({}, {
        __len = function() return #a end,
        __index = function(_, i) return a[i + 1] end,
    })
end
u.path = {path = {x = vec(xs), y = vec(ys), z = vec(zs)}}
"""


def rig(own=100, foe=50, invaders=3, beasts=0):
    E, G, F = _g["rig"](closed=False)
    G.fault = "none"
    R, A = LUA.execute(
        LOAD, E,
        (ROOT / "lua" / "ai-gate-race.lua").read_text(encoding="utf-8"),
        (ROOT / "lua" / "ai-gate-first.lua").read_text(encoding="utf-8"),
    )
    E.GATES.closed[1] = None
    E.GATES.armed = True
    G.citizens[1].pos = t({"x": HATCH + own, "y": 149, "z": 171})
    for i in range(1, invaders + beasts + 1):
        beast(G, HATCH + foe + i - 1, great=False, invader=i <= invaders, i=i)
    return E, G, F, R, A


def seen(E):
    return E.visible_dangers()[0]


def send_foes_away(G):
    for i in range(1, 4):
        G.units[i].pos.x = HATCH + 100 + i


@test("three seen invaders shut for an army at WIDE even with a woodcutter far away")
def _():
    for invaders, beasts, foe, on, closes in (
        (3, 0, 50, True, True),
        (2, 1, 50, True, False),
        (3, 0, 75, True, False),
        (3, 0, 50, False, False),
    ):
        E, G, F, _R, _A = rig(foe=foe, invaders=invaders, beasts=beasts)
        assert F.section().first_on
        if not on:
            assert not F.switch(t({"first": False})).first
        E.check()
        assert shut(G) == closes, (invaders, beasts, foe, on)


@test("the path must go through this gate, with room for the bridge to rise")
def _():
    E, G, _F, R, A = rig(own=8)
    e = E.GATES.entrances[1]
    home = E.key(HATCH, 149, 170)
    other = E.key(HATCH + 16, 153, 170)
    E.GATES.inside[home] = True
    E.GATES.inside[other] = True
    e.inside_list = t([home])
    E.GATES.entrances[2] = t({
        "id": 2, "x": HATCH + 16, "y": 153, "z": 170, "outs": t({}),
        "inside_list": t([other]), "equipment": t([t({"id": 9000, "kind": "hatch"})]),
    })
    LUA.execute(PATH_IN, G.citizens[1], HATCH + 16, 153)
    assert not R.hold(E, e, seen(E))
    LUA.execute(PATH_IN, G.citizens[1], HATCH, 149)
    assert R.hold(E, e, seen(E))

    e.outer = t([t({"id": 88, "kind": "bridge", "x1": HATCH, "y1": 149, "z": 171})])
    tied = 9 + R.MARGIN + R.SLOW
    assert len(A.ahead(E, e, seen(E), tied, G.t)) == 0
    assert len(A.ahead(E, e, seen(E), tied + 1, G.t)) == 1


@test("a citizen with no path has to come nearer, and the race ends as soon as he is in")
def _():
    E, G, _F, _R, A = rig(own=10)
    A.observe(E)
    G.advance(10)
    G.citizens[1].pos.x = HATCH + 8
    E.check()
    assert not shut(G)
    G.citizens[1].pos = t({"x": 100, "y": 100, "z": 170})
    G.advance(10)
    assert shut(G)

    E, G, _F, _R, _A = rig(own=10)
    E.check()
    assert shut(G)


@test("the owner's sortie hold still keeps the gate open behind a squad")
def _():
    E, G, F, _R, _A = rig()
    LUA.execute(r"""
        local E = ...
        local G = E.G
        G.citizens[1].military = {squad_id = 5}
        E.df.squad = {find = function()
            return {orders = {{kind = 'kill', units = {G.units[1].id}}}}
        end}
        E.df.squad_order_kill_listst = {is_instance = function(_, o) return o.kind == 'kill' end}
        G.citizens[1].pos.x = 115
    """, E)
    F.SWITCH.race = False
    E.check()
    assert not shut(G)
    F.SWITCH.sortie = False
    E.check()
    assert shut(G)


@test("an early bridge pull still waits for the wagon and a person on the span")
def _():
    E, _G, _F, _R, _A = rig()
    LUA.execute(r"""
        local E = ...
        local b = {id = 88, gate_flags = {raised = false}}
        local w = {near = true, cross = true, coming = true}
        E.bridge_watch = function() return w end
        E.lever_bridges = function() return {b} end
        E.first_bridge = function() return true end
        E.caravan_holds = function() return 'a wagon on it' end
        assert(E.bridge_hold(b, true))
        assert(E.bridge_pull_hold(12))
        E.caravan_holds = function() return nil end
        assert(not E.bridge_hold(b, true))
        assert(not E.bridge_pull_hold(12))
        w.on, w.person = true, true
        assert(E.bridge_hold(b, true))
        assert(E.bridge_pull_hold(12))
    """, E)


@test("wait 600 ticks after shutting early, and count a return once")
def _():
    E, G, F, _R, _A = rig()
    outside = E.citizens_outside()
    E.check()
    assert shut(G) and outside > 0
    row = F.section().first
    assert (row.shut_early, row.outside, row.came_in) == (1, outside, 0)
    assert E.open_entrance(1).waiting and shut(G)

    send_foes_away(G)
    G.advance(599)
    assert E.open_entrance(1).waiting and shut(G)
    G.advance(1)
    if shut(G):
        assert E.open_entrance(1).ok
    assert not shut(G)
    G.citizens[1].pos = t({"x": 100, "y": 100, "z": 170})
    G.advance(1)
    assert F.section().first.came_in == 1
    assert F.section().first.came_in == 1


@test("someone at the gate can come in sooner once WIDE is clear")
def _():
    E, G, _F, _R, _A = rig()
    E.check()
    G.citizens[1].pos.x = HATCH + 2
    G.advance(1)
    assert E.open_entrance(1).waiting and shut(G)
    send_foes_away(G)
    G.advance(1)
    assert E.open_entrance(1).ok
    assert not shut(G)


if __name__ == "__main__":
    finish()
