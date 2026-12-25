"""(0.111) A gate stays open while one of the fort's own runs for it ahead of the enemy (lua/ai-gate-race.lua).

25 Dec, the first game of 0.110 (fort B's copy): gate 1, a hatch, was opened at 23 tiles of the nearest goblin for two
shut out, one of them 13 tiles away; the watcher shut it at its next look. Opened at 13 tiles, shut again. Both died.

    python3 tests/test_111_gatekeep_race.py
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
local E, src = ...
local env = setmetatable({}, {__index = E})
env.reqscript = function(n)
    if n == 'ai-gates' then return E end
    if n == 'ai-util' then return {abs_tick = function() return E.G.t end} end
    return E.reqscript(n)
end
assert(load(src, 'ai-gate-race', 't', env))()
local old = E.reqscript
E.reqscript = function(n) if n == 'ai-gate-race' then return env end return old(n) end
E.now_tick_abs = function() return E.G.t end
-- everybody walks: G.walk[unit] = {ticks a tile, tile he stops at}
local G = E.G
G.goers = {}
G.on_tick = function(tick)
    for u, g in pairs(G.goers) do
        g.n = (g.n or 0) + 1
        if g.n >= g[1] and u.pos.x ~= g[2] then
            g.n = 0
            local x = u.pos.x + (u.pos.x > g[2] and -1 or 1)
            if x == g[2] and g.inside then u.pos = {x = 100, y = 100, z = 170}
            else u.pos = {x = x, y = u.pos.y, z = u.pos.z} end
        end
    end
end
return env
"""


def rig(own=13, foe=23, own_pace=10, foe_pace=10, race=True, closed=True, comes=True, **kw):
    """The hatch shut by the watcher; one of ours `own` tiles out, a goblin `foe` tiles out, both walking to it."""
    E, G, F = _g["rig"](closed=closed)
    G.fault = "none"
    R = LUA.execute(LOAD, E, (ROOT / "lua" / "ai-gate-race.lua").read_text(encoding="utf-8"))
    F.SWITCH.race = race
    E.GATES.closed[1] = closed or None
    E.GATES.armed = True
    G.citizens[1].pos = t({"x": HATCH + own, "y": 149, "z": 171})
    beast(G, HATCH + foe, great=False, invader=True, **kw)
    if comes:
        G.goers[G.citizens[1]] = LUA.eval("function(p, x) return {p, x, inside = true} end")(own_pace, HATCH)
    G.goers[G.units[1]] = t([foe_pace, HATCH])
    # the watcher's own beat
    E.dfhack.timeout(100, "ticks", LUA.eval("""function(E) local function beat() E.check() E.dfhack.timeout(100, 'ticks', beat) end return beat end""")(E))
    return E, G, F, R


def seen(E):
    return E.visible_dangers()[0]


def inside(G):
    return G.citizens[1].pos.z == 170


def play(E, G, ticks=400):
    """Until the hatch is shut again: (ticks, he is in, the goblin's tiles from it)."""
    for i in range(ticks):
        G.advance(1)
        if shut(G):
            break
    return i, inside(G), G.units[1].pos.x - HATCH


@test("today's game: opened with the goblin 23 tiles off and one of ours 13 away; the old look shuts it before he is there, the race lets him in")
def _():
    E, G, F, R = rig(race=False)
    assert E.open_entrance(1).ok
    _i, was_in, _d = play(E, G)
    assert shut(G) and not was_in, "the fault"
    E, G, F, R = rig()
    assert E.open_entrance(1).ok
    _i, was_in, d = play(E, G)
    assert shut(G) and was_in and d >= 5, (was_in, d)
    G.advance(300)
    assert shut(G)
    row = [r for r in F.ST.log.values() if r.kind == "race"]
    assert len(row) == 1 and "1 came in" in row[0].text, [dict(r) for r in F.ST.log.values()]


@test("a runner behind him: he is overtaken, and the gate is shut before the enemy is within 5 tiles, at any pace")
def _():
    for pace in (3, 4, 5, 6, 8):
        for own, foe in ((13, 23), (20, 30), (30, 36), (8, 16)):
            E, G, F, R = rig(own=own, foe=foe, foe_pace=pace, own_pace=12)
            assert E.open_entrance(1).ok
            i, was_in, d = play(E, G)
            assert shut(G) and (d >= 4), (pace, own, foe, i, was_in, d)


@test("he is no longer ahead, stands still, or the enemy is beside him: nobody is waited for")
def _():
    E, G, F, R = rig(own=22, foe=23)
    assert not R.hold(E, E.GATES.entrances[1], seen(E))
    E, G, F, R = rig(own=13, foe=40, comes=False, foe_pace=1000)
    assert R.hold(E, E.GATES.entrances[1], seen(E))
    G.advance(200)
    assert not R.hold(E, E.GATES.entrances[1], seen(E)), "he does not come"
    E, G, F, R = rig(own=13, foe=30)
    beast(G, HATCH + 16, great=False, invader=True, i=2)
    assert not R.hold(E, E.GATES.entrances[1], seen(E)), "3 tiles from him"


@test("never with a great danger, one that breaks doors or a flier, nor switched off")
def _():
    def ask(**kw):
        E, G, F, R = rig()
        for k, v in kw.items():
            G.units[1][k] = v
        vis = seen(E)
        return R.hold(E, E.GATES.entrances[1], vis)
    assert ask() and not ask(great=True)
    E, G, F, R = rig()
    vis = seen(E)
    vis[1].smash = True
    assert not R.hold(E, E.GATES.entrances[1], vis)
    E, G, F, R = rig(flier=True)
    assert not R.hold(E, E.GATES.entrances[1], seen(E))
    E, G, F, R = rig(race=False)
    assert not R.hold(E, E.GATES.entrances[1], seen(E))


@test("the second opening of today (the goblin at 13 tiles, he at 13): not opened for nothing; the waiter opens it once he is ahead")
def _():
    E, G, F, R = rig(own=13, foe=13, comes=False, foe_pace=1000)
    r = E.open_entrance(1)
    assert not r.ok and r.waiting and "nearer to it than those shut out" in r.error and shut(G), dict(r)
    G.citizens[1].pos = t({"x": HATCH + 3, "y": 149, "z": 171})
    G.advance(60)
    assert not shut(G)
    E, G, F, R = rig(own=13, foe=13, race=False)
    assert E.open_entrance(1).ok, "switched off: as before"


@test("a gate with a bridge asks 20 tiles more")
def _():
    E, G, F, R = rig(own=5, foe=26, comes=False)
    e = E.GATES.entrances[1]
    assert R.hold(E, e, seen(E))
    E, G, F, R = rig(own=5, foe=26, comes=False)
    e = E.GATES.entrances[1]
    e.outer = t([t({"id": 88, "kind": "bridge", "x1": 111, "y1": 148, "x2": 113, "y2": 150, "z": 171})])
    assert not R.hold(E, e, seen(E))


@test("at the alarm: the watcher's first shutting waits for a planter 14 tiles out with the goblins 25 tiles off")
def _():
    E, G, F, R = rig(own=14, foe=25, closed=False)
    _i, was_in, d = play(E, G)
    assert shut(G) and was_in and d >= 5, (was_in, d)
    E, G, F, R = rig(own=14, foe=25, closed=False, race=False)
    _i, was_in, d = play(E, G)
    assert shut(G) and not was_in


if __name__ == "__main__":
    finish()
