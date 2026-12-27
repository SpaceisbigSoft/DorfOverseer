"""(0.109 perf) What 0.109 asks of the game, counted on large fakes: the answers stay, the asking goes.

reqscript looks the script up on the disk at every call (DFHack library/lua/dfhack.lua script_environment: findScript
and the file's date twice), so a search that calls it for every tile pays more for that than for the tile.

    python tests/test_109_perf.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()
from lupa.lua53 import LuaRuntime  # noqa: E402


def world_of(name):
    """That test file's fake world, none of its tests."""
    p = ROOT / "tests" / f"{name}.py"
    src = p.read_text(encoding="utf-8")
    ns = {"__file__": str(p), "__name__": "x"}
    exec(compile(src[:src.index("@test(")], name, "exec"), ns)  # noqa: S102
    return ns


SEARCH = r"""
local src, fits = ...
N = {req = 0, tiles = 0}
xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
dfhack = {maps = {getWalkableGroup = function() return 7 end}}
local mods = {
  ['ai-builder'] = {tile_taken = function() return false end, tile_info = function(x, y, z)
      N.tiles = N.tiles + 1
      if z == 100 then return {shape = 'FLOOR', material = 'SOIL', outside = true} end
      if z > 100 then return {shape = 'EMPTY', material = 'AIR', outside = true} end
      return {shape = 'WALL', material = 'STONE', aquifer = not (fits and x > 118) or nil}
  end},
  ['ai-util'] = {dig_forbidden = function() return nil end, abs_tick = function() return 1000 end,
                 citizens = function() return {{pos = {x = 1, y = 1, z = 90}}} end},
  ['ai-last-seen'] = {edge_distance = function() return 60 end}}
local env = setmetatable({reqscript = function(n) N.req = N.req + 1; return mods[n] or error('no ' .. n) end}, {__index = _G})
assert(load(src, 'x', 't', env))()
env.SEARCH_SECONDS = 1e9
return env
"""


@test("the pits' search (the ambush, the bait room): thousands of tiles read, the scripts looked up a few times; the same place")
def _():
    for fits in (False, True):
        lua = LuaRuntime(unpack_returned_tuples=True)
        env = lua.execute(SEARCH, (ROOT / "lua" / "ai-bait.lua").read_text(encoding="utf-8"), fits)
        got = lua.execute("""local e, fits = ...
            local state, site, why = e.find_site('x', e.GAME.read, e.GAME.forbid, {{x = 100, y = 100, z = 100}},
                fits ~= nil and function(read, _, s) local t = read(s.x, s.y, s.z - 1) return t.aquifer and 'an aquifer' or nil end)
            return {state = state, x = site and site.x, y = site and site.y, z = site and site.z, why = why}""", env, fits)
        n = lua.eval("N")
        assert got.state == "done" and (got.x, got.z) == ((119, 100) if fits else (None, None)), dict(got)
        print(f"    fits={fits}: {n.tiles} tiles, {n.req} look-ups")
        assert n.tiles > 1000 and n.req < 20, (n.tiles, n.req)


@test("the drop's tile reads: one look-up of the builder, whatever the tiles")
def _():
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(SEARCH, (ROOT / "lua" / "ai-drop.lua").read_text(encoding="utf-8"), False)
    lua.execute("local e = ...; for x = 1, 500 do e.GAME.read(x, 1, 100); e.GAME.forbid(x, 1, 100) end", env)
    n = lua.eval("N")
    assert n.tiles == 500 and n.req <= 4, (n.tiles, n.req)


@test("the armed ambush among 1200 far units: a look makes no text for them; the beast on the kill tile is still seen")
def _():
    ns = world_of("test_109_ambush")
    lua, W = ns["world"]()
    ns["build_all"](lua, W)
    assert ns["act"](lua, W, "arm")["ok"]
    for i in range(1200):
        ns["unit"](W, lua, "dwarf", (300 + i % 90, 300, 50), 1000 + i)
    beat = lua.execute("""local W = ...
        local real, n = string.format, 0
        return function()
            n = 0
            string.format = function(...) n = n + 1 return real(...) end
            local ok, r = pcall(W.env.beat, {slow = W.tick})
            string.format = real
            return n, ok, r
        end""", W)
    n, ok, wait = beat()
    print(f"    {n} texts made a look")
    assert ok and wait == 100 and n < 600, (n, ok, wait)
    b = ns["unit"](W, lua, "beast", ns["cell"](W, 4), 50)
    n, ok, wait = beat()
    assert ok and wait == 5 and W.pulls == 1 and W.store.fired.beast == b.id, (ok, wait)


@test("the inside depot: its passage is looked for without a look-up a tile; dug through, the guard never walks the job list")
def _():
    ns = world_of("test_109_depot")
    lua, B, _W, P = ns["world"]()
    lua.execute("""local B = ...
        N = {req = 0, jobs = 0}
        local req, jobs = reqscript, B.job_tiles
        reqscript = function(n) N.req = N.req + 1 return req(n) end
        B.job_tiles = function() N.jobs = N.jobs + 1 return jobs() end""", B)
    n = lua.eval("N")
    P.env.reqscript = lua.eval("reqscript")
    assert ns["act"]()["ok"] and ns["sec"]()["step"] != "plan"
    print(f"    plan: {n.req} look-ups")
    assert n.req < 200, n.req
    ns["until"]("move")
    n.jobs = 0
    for _ in range(10):
        assert P.env.guard() is None
    print(f"    10 looks of the guard: {n.jobs} walks of the job list")
    assert n.jobs == 0, n.jobs


@test("the shelter's cut off: the gate call looked up once for 200 citizens, asked for each")
def _():
    ns = world_of("test_k52_dry_shelter")
    lua, env = ns["world"]()
    lua.execute("""local env = ...
        N = {req = 0, asked = 0}
        env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
        env.dfhack.burrows.listBlocks = function() return {{map_pos = {x = 0, y = 0, z = 152}}} end
        env.dfhack.burrows.isAssignedBlockTile = function(_, _, x, y) return x == 0 and y == 0 end
        env.dfhack.maps = {isValidTilePos = function() return true end, getWalkableGroup = function() return 1 end}
        local l = {}
        for i = 1, 200 do l[i] = {id = i, pos = {x = i, y = 3, z = 152}} end
        env.dfhack.units.getCitizens = function() return l end
        local rq = env.reqscript
        env.reqscript = function(n)
            if n == 'ai-gate-call' then N.req = N.req + 1 return {has = function() N.asked = N.asked + 1 end, patch = function() end} end
            return rq(n)
        end""", env)
    tiles, people = env.cover_cut_off(lua.table())[:2]
    n = lua.eval("N")
    assert (tiles, people) == (0, 0) and n.asked == 200 and n.req == 1, (tiles, people, n.asked, n.req)


if __name__ == "__main__":
    finish()
