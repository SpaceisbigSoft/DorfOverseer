"""(0.109, shutout) The bench's Cyclops played again, at fort B's own gate.

scn-20261223230135-a2de (0.108.1, 23 Dec): hatch x108 y149 on lever 137, a walled corridor, the
gatehouse's 1-tile bridge at x112, both shut; the planter 9 tiles west of the gate; the Cyclops
where the bench's own looks saw it (tick 0: it was placed). She was killed at tick 1977. Put flat on
one level; the walk map, 10 ticks a step for her and "to the nearest tile of the shelter" are a MODEL.

    python tests/test_109_shutout_replay.py
"""

from __future__ import annotations

import sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

harness.finish = lambda *a: None
need = need_lua
import test_1063_gate as TB  # noqa: E402
import test_109_x2_shutout as TX  # noqa: E402
import test_k52_dry_shelter as TK  # noqa: E402
harness.finish = finish

LUA, t = TB.LUA, TB.t
WALLS = {(107, 149)} | {(x, y) for x in range(107, 113) for y in (148, 150)}
POCKET = {(x, 149) for x in range(108, 112)}
# tick, x, y: the bench's looks at the Cyclops (stay), in full where it turned
BEAST = [(0, 83, 129), (250, 60, 167), (290, 56, 173), (590, 56, 173), (830, 34, 188), (920, 31, 184), (1020, 40, 180),
         (1310, 40, 180), (2070, 110, 143), (2300, 116, 130), (2530, 90, 160), (2660, 90, 160), (3060, 113, 132)]
# where the planter was seen with nobody calling her
PLANTER = [(0, 99, 150), (56, 99, 150), (742, 123, 178), (1953, 91, 159), (1977, 91, 159)]

MAP = r"""
local E, wall, pocket = ...
local G = E.G
E.GATES.entrances[1].outer[1] = {id = 88, kind = 'bridge', lever_id = 105, x1 = 112, y1 = 149, x2 = 112, y2 = 149, z = 171}
local b = G.blds[88]
b.x1, b.x2, b.y1, b.y2 = 112, 112, 149, 149
G.walk = function() end
return function(p)
  if p.z == 170 then return G.groups[p.x .. ',' .. p.y .. ',170'] or 0 end
  if p.z ~= 171 then return 0 end
  local up = b.gate_flags.raised or b.gate_flags.raising or b.gate_flags.lowering
  local hatch = G.blds[7].door_flags.closed
  local world = (up or hatch) and 5151 or 1702
  if wall(p.x, p.y) then return 0 end
  if p.x == 112 and p.y == 149 then return up and 0 or world end
  if pocket(p.x, p.y) then return hatch and (up and 4000 or 5151) or 1702 end
  return world
end
"""


def at(track, tick):
    for (t0, x0, y0), (t1, x1, y1) in zip(track, track[1:]):
        if t0 <= tick <= t1:
            f = (tick - t0) / max(1, t1 - t0)
            return round(x0 + (x1 - x0) * f), round(y0 + (y1 - y0) * f)
    return track[-1][1:]


def stage():
    need()
    E, G, F = TB.rig(armed=True)
    env = LUA.execute(TX.ALARM, E, F, (ROOT / "lua" / "ai-gate-call.lua").read_text(encoding="utf-8"))
    E.dfhack.maps.getWalkableGroup = LUA.execute(MAP, E, lambda x, y: (x, y) in WALLS, lambda x, y: (x, y) in POCKET)
    G.citizens[1].pos = t({"x": 99, "y": 150, "z": 171})
    TB._g["beast"](G, 83, 129)
    return E, G, F, env


def group(E, x, y):
    return E.dfhack.maps.getWalkableGroup(t({"x": x, "y": y, "z": 171}))


def step_to(E, p, goals):
    """The first step of the shortest way to one of the goals over ground one can walk."""
    start = (p.x, p.y)
    if start in goals:
        return None
    seen, q = {start: None}, deque([start])
    while q:
        c = q.popleft()
        if c in goals:
            while seen[c] != start:
                c = seen[c]
            return c
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                n = (c[0] + dx, c[1] + dy)
                if n not in seen and 60 <= n[0] <= 150 and 110 <= n[1] <= 200 and group(E, *n) != 0:
                    seen[n] = c
                    q.append(n)
    return None


def play(until=1977, beast=BEAST, call=True):
    """{came_in: tick or None, opened: [(tick, the beast's distance)], shut_at: ...}"""
    E, G, F, env = stage()
    F.SWITCH.call = call
    out = {"in": None, "opened": [], "near_open": 999, "called": None}
    was_open, p = False, G.citizens[1].pos
    for tick in range(0, until, 10):
        bx, by = at(beast, tick)
        G.units[1].pos.x, G.units[1].pos.y = bx, by
        if tick == 60:
            E.open_entrance(1)                   # the brain's one ask, as at 3284
        G.advance(10)
        dist = max(abs(bx - 112), abs(by - 149))
        open_now = not TB.up(G)
        if open_now and not was_open:
            out["opened"].append((tick, dist))
        was_open = open_now
        if open_now:
            out["near_open"] = min(out["near_open"], dist)
        if out["in"] is not None:
            continue
        called = len(list(env.CALLS.keys())) > 0
        if called and out["called"] is None:
            out["called"] = tick
        if group(E, p.x, p.y) == 1702:           # the way is open: the shelter is inside
            goals = {(108, 149)}
        elif called or F.ST.pulse is not None:
            goals = {(x, y) for x, y, _z in (map(int, k.split(",")) for k in LUA.eval("SHELTER").keys())}
        else:
            if out["called"] is None:
                p.x, p.y = at(PLANTER, tick)
            continue
        n = step_to(E, p, goals)
        if n:
            p.x, p.y = n
        elif (p.x, p.y) == (108, 149) and group(E, 108, 149) == 1702:
            p.x, p.y, p.z = 100, 100, 170
            out["in"] = tick
    out["shut"] = TB.up(G) and TB._g["shut"](G)
    return out


@test("the bench's case: called while the Cyclops is off after the others, she stands before the bridge, comes in long before "
      "the tick she died at, and the gate is up again with the beast far off")
def _():
    r = play()
    assert r["in"] is not None and r["in"] < 1500, r
    assert len(r["opened"]) == 1 and r["near_open"] >= 40 and r["shut"], r


@test("switched off she is never called and the gate stays shut, as in the bench")
def _():
    r = play(call=False)
    assert r["in"] is None and r["called"] is None and r["opened"] == [], r


@test("the ground she is called to is before the bridge, not behind the gatehouse's walls; one there counts as at the gate")
def _():
    E, G, F, env = stage()
    rows = [(r.x, r.y) for r in env.ground(E, E.GATES.entrances[1], 5151).values()]
    assert rows and all(x >= 115 or abs(y - 149) >= 3 for x, y in rows) and all(x > 110 for x, y in rows), rows[:9]
    for x, y in rows:
        G.citizens[1].pos = t({"x": x, "y": y, "z": 171})
        assert list(F.waiting_at(E, E.GATES.entrances[1]).values()) == [1], (x, y)


@test("the Cyclops on the ground before the raised bridge has a way here: 35 tiles off the gate stays shut (it opened at 30)")
def _():
    for x, ok in ((147, False), (182, True)):
        E, G, F, env = stage()
        G.citizens[1].pos = t({"x": 115, "y": 149, "z": 171})
        G.units[1].pos = t({"x": x, "y": 149, "z": 171})
        F.ST.seen[901] = t({"x": x, "y": 149, "z": 171, "t": G.t, "tpt": 6.3})
        r = E.open_entrance(1, True)
        assert bool(r.ok) is ok, dict(r)


@test("opened with it 65 tiles off, it stays open as it comes to 50 (she walks in), and shuts under 40")
def _():
    E, G, F, env = stage()
    G.citizens[1].pos = t({"x": 115, "y": 149, "z": 171})
    G.units[1].pos = t({"x": 177, "y": 149, "z": 171})
    F.ST.seen[901] = t({"x": 177, "y": 149, "z": 171, "t": G.t, "tpt": 6.3})
    assert E.open_entrance(1).ok
    for x in range(177, 159, -1):                               # 7 ticks a tile
        G.units[1].pos.x = x
        G.advance(7)
    assert not TB.up(G) and F.ST.pulse and F.ST.pulse.phase == "open", [r.text for r in F.ST.log.values()]
    for x in range(159, 144, -1):
        G.units[1].pos.x = x
        G.advance(7)
    assert F.ST.pulse is None or F.ST.pulse.phase == "shut"
    G.advance(110)
    assert TB.up(G) and TB._g["shut"](G)


@test("called off by the beast, not called again for 200 ticks")
def _():
    E, G, F, env = stage()
    e = E.GATES.entrances[1]
    far = t({"great": 58, "great_needs": 60})
    env.step(E, e, far)
    assert len(list(env.CALLS.keys())) == 1
    env.step(E, e, t({"great": 45, "great_needs": 60}))
    assert len(list(env.CALLS.keys())) == 1                    # (between the two: as it was)
    env.step(E, e, t({"great": 30, "great_needs": 60}))
    env.step(E, e, far)
    assert len(list(env.CALLS.keys())) == 0
    G.advance(210)
    env.step(E, e, far)
    assert len(list(env.CALLS.keys())) == 1


@test("the shelter drawn again with a soldier not called first in the list: the called one's patch is the gate's ground still")
def _():
    lua = TK.LuaRuntime(unpack_returned_tuples=True)
    env, got, df = lua.execute(TK.TS.SHELTER_FAKE, TK.TS.module_src("ai-society.lua"))
    lua.execute(r"""local env = ...
        SET = {}
        env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
        local blk = {map_pos = {x = 0, y = 0, z = 152}}
        env.dfhack.burrows.listBlocks = function(b) return {blk} end
        env.dfhack.burrows.isAssignedBlockTile = function(b, k, x, y) return x == 0 and y == 0 end
        env.dfhack.burrows.setAssignedTile = function(b, p, on) SET[p.x .. ',' .. p.y .. ',' .. p.z] = on end
        env.dfhack.maps = {isValidTilePos = function(p) return p.x >= 0 and p.y >= 0 end,
          getWalkableGroup = function(p) if p.z == 152 then return 1 end if p.z == 167 then return 2 end return 0 end}
        env.dfhack.units.getCitizens = function() return {{id = 7, pos = {x = 90, y = 90, z = 167}},
                                                          {id = 8, pos = {x = 50, y = 50, z = 167}}} end
        local rq = env.reqscript
        env.reqscript = function(n)
          if n == 'ai-gate-call' then
            return {has = function(id) return id == 8 end,
                    patch = function(b, id, g) if id == 8 then SET['20,20,167'] = true return 1 end end}
          end
          return rq(n)
        end
        N, WHO = env.cover_cut_off({id = 1})""", env)
    got = sorted(lua.eval("SET").keys())
    assert got == ["20,20,167"] and lua.eval("WHO") == 1, got[:5]


if __name__ == "__main__" and "show" in sys.argv:      # what the replay did, in ticks
    print(play(), play(call=False))
if __name__ == "__main__":
    finish()
