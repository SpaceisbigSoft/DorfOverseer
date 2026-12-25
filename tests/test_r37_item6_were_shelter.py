"""(R37 item6) Cells before the curse: the were-cell level is dug while the
civilian alarm holds everyone in the shelter.

F, 5 Dec: the alarm was up from tick 278213 to 335720 (~48 days) and in that
window the urgent were_cells level (project 43) sat at "0 of 32 tiles dug,
none for 47 days", its dig jobs waiting "no worker"; six cursed dwarves
changed and killed; the cells were dug once the alarm ended. Now, while a
cursed citizen is known or a were_cells level is urgent, the open were_cells
levels' tiles (lua/ai-werecells.lua level_tiles) go in the AI shelter
(lua/ai-society.lua fill_shelter, refresh_shelter_due, were_cells_to_shelter;
act_start_project), except those the shelter leaves out (an open entrance's
margin, its stair, the sky).

    python tests/test_r37_item6_were_shelter.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

LUA_DIR = ROOT / "lua"

# The entrance fake (test_society ENTRANCE_FAKE): a fort x96-127 y144-159
# z160-180, its one open entrance at x108 y149 z170 (no gate; margin 12
# tiles, 2 levels, and the stair column x108 y149 z160-175). The were_cells
# level on z170 anchored at x121 y150: a 6x2 room x121-126 y150-151 (13+
# tiles from the entrance: in), a corridor x118-120 y150 (10-12 tiles: in the
# margin, out), a bridge on x122 y151 (in the room), a link x117 y150 (out)
# and its stair at x125 y145 (z171 and z170: in). Those tiles are rock (not
# taken by the shelter's own scan).
WORLD = r"""
local soc_src, were_src, T = ...
local env, set = T.env, T.set
local df = env.df
df.tiletype.attrs[3] = {shape = 3}
df.tiletype_shape[3] = 'WALL'
local rock = {}
local function wall(x, y, z) rock[x .. ',' .. y .. ',' .. z] = true end
for x = 117, 126 do wall(x, 150, 170) end
for x = 121, 126 do wall(x, 151, 170) end
wall(125, 145, 171); wall(125, 145, 170)
for _, b in ipairs(df.global.world.map.map_blocks) do
    for x = 0, 15 do for y = 0, 15 do
        if rock[(b.map_pos.x + x) .. ',' .. (b.map_pos.y + y) .. ',' .. b.map_pos.z] then b.tiletype[x][y] = 3 end
    end end
end
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.dfhack.burrows.isAssignedTile = function(b, p) return set[p.x .. ',' .. p.y .. ',' .. p.z] == true end
env.dfhack.burrows.setAssignedTile = function(b, p, on) set[p.x .. ',' .. p.y .. ',' .. p.z] = on end
env.dfhack.maps.getTileFlags = function(p) return {outside = false} end
-- ai-werecells in its own environment
local W = setmetatable({}, {__index = _G})
W.xyz2pos, W.dfhack, W.df = env.xyz2pos, env.dfhack, df
W.reqscript = function(n)
    if n == 'ai-society' then return env end
    if n == 'ai-threats' then return {were_cursed = function(u) return u.cursed == true end} end
    error('reqscript ' .. tostring(n))
end
assert(load(were_src, 'ai-werecells', 't', W))()
T.level = {id = 43, kind = 'were_cells', phase = 'dig', z = 170, anchor = {x = 121, y = 150},
           stair = {x = 125, y = 145}, stairs = {{z = 171, text = 'i'}, {z = 170, text = 'u'}},
           links = {{x = -4, y = 0}},
           cells = {dig = {{x = 0, y = 0, text = 'd(6x2)'}, {x = -3, y = 0, text = 'd(3x1)'}},
                    build = {{x = 1, y = 1, text = 'gw(1x1)'}, {x = 1, y = 0, text = 'Tl'}}}}
W.projects = function() return {list = T.list or {T.level}} end
-- the citizens (ai-util citizens reads getCitizens): two on z170, as the entrance fake's
T.cits = {{pos = {z = 170}, race = 1, enemy = {normal_race = -1}}, {pos = {z = 170}, race = 1, enemy = {normal_race = -1}}}
env.dfhack.units.getCitizens = function() return T.cits end
local rq = env.reqscript
env.reqscript = function(n) if n == 'ai-werecells' then return W end return rq(n) end
T.W = W
return T
"""

IN = [f"{x},{y},170" for x in range(121, 127) for y in (150, 151)] + ["125,145,171", "125,145,170"]
OUT = ["118,150,170", "119,150,170", "120,150,170", "117,150,170"]


def world():
    import test_society as TS
    from lua_modules_util import module_src
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, got, gates, door, buildings = lua.execute(TS.ENTRANCE_FAKE, module_src("ai-society.lua"), 2)
    T = lua.table_from({"env": env, "set": got})
    lua.execute(WORLD, module_src("ai-society.lua"), module_src("ai-werecells.lua"), T)
    return lua, env, got, T


@test("level_tiles: a were_cells level's dig (sized cells), build, link and stair tiles, each once")
def _():
    need_lua()
    lua, env, got, T = world()
    tiles = {f"{t.x},{t.y},{t.z}" for t in T.W.level_tiles(T.level).values()}
    assert tiles == set(IN) | set(OUT), sorted(tiles ^ (set(IN) | set(OUT)))
    assert len(T.W.level_tiles(T.level)) == len(tiles)
    # only open were_cells levels: not done, cancelled, nor another kind
    lua.execute("""local T = ...
        T.list = {{kind = 'were_cells', phase = 'done'}, {kind = 'were_cells', phase = 'cancelled'},
                  {kind = 'bedrooms', phase = 'dig', urgent = true}, T.level}""", T)
    assert [p.id for p in T.W.open_levels().values()] == [43]


@test("alarm shelter, a cursed citizen: the level's tiles outside the entrance's margin join; inside it they don't")
def _():
    need_lua()
    lua, env, got, T = world()
    lua.execute("local T = ...; T.cits[1].cursed = true", T)
    lua.execute("local env = ...; env.dfhack.units.isDead = function() return false end", env)
    r = env.refresh_shelter()
    assert r.refreshed and r.were_tiles == len(IN) and r.were_excluded == len(OUT), dict(r)
    for k in IN:
        assert got[k] is True, k
    for k in OUT:
        assert not got[k], k
    # the stair column of the open entrance and its margin are still left out by the scan
    assert not got["108,149,170"] and not got["107,149,170"]


@test("an urgent were_cells level and no curse known: its tiles join too")
def _():
    need_lua()
    lua, env, got, T = world()
    lua.execute("local T = ...; T.level.urgent = true", T)
    r = env.refresh_shelter()
    assert r.were_tiles == len(IN) and r.were_excluded == len(OUT), dict(r)
    assert all(got[k] for k in IN)


@test("no curse and no urgent level (or no open level): nothing changes, the result as before")
def _():
    need_lua()
    lua, env, got, T = world()
    lua.execute("local env = ...; env.dfhack.units.isDead = function() return false end", env)
    r = env.refresh_shelter()
    assert r.refreshed and r.were_tiles is None and r.were_excluded is None, dict(r)
    assert not any(got[k] for k in IN)
    # a cursed dwarf but the level done: nothing
    lua.execute("local T = ...; T.cits[1].cursed = true; T.level.phase = 'done'", T)
    r = env.refresh_shelter()
    assert r.were_tiles is None and not any(got[k] for k in IN), dict(r)
    # the curse read fails (old fakes: no isDead): nothing added
    lua.execute("local T, env = ...; T.level.phase = 'dig'; env.dfhack.units.isDead = nil", T, env)
    r = env.refresh_shelter()
    assert r.were_tiles is None and not any(got[k] for k in IN), dict(r)


@test("curse_known: a changed one, a WERECURSE syndrome, a night creature (not a vampire); the dead not")
def _():
    need_lua()
    lua, env, got, T = world()
    lua.execute("""local env = ...
        env.dfhack.units.isDead = function(u) return u.dead == true end
        env.dfhack.units.isNightCreature = function(u) return u.night == true end
        env.dfhack.units.isBloodsucker = function(u) return u.vamp == true end""", env)
    def known(cits):
        lua.execute("local T, src = ...; T.cits = load('return ' .. src)(); for _, u in ipairs(T.cits) do u.pos = {z = 170} end",
                    T, cits)
        return T.W.curse_known()
    plain = "{race = 1, enemy = {normal_race = -1}}"
    assert known("{" + plain + "}") is False
    assert known("{{race = 1, enemy = {normal_race = 7}}}") is True
    assert known("{{race = 1, enemy = {normal_race = -1}, cursed = true}}") is True
    assert known("{{race = 1, enemy = {normal_race = -1}, night = true}}") is True
    assert known("{{race = 1, enemy = {normal_race = -1}, night = true, vamp = true}}") is False
    assert known("{{race = 1, enemy = {normal_race = -1}, cursed = true, dead = true}}") is False


@test("were_cells_to_shelter: only while the alarm is up (unread: not) and the AI shelter is the alarm's")
def _():
    need_lua()
    lua, env, got, T = world()
    lua.execute("local T = ...; T.level.urgent = true", T)
    assert env.were_cells_to_shelter(False) is None                 # no civ_alert_idx in the fake: off
    lua.execute("local env = ...; env.df.global.plotinfo.alerts.civ_alert_idx = 0", env)
    assert env.were_cells_to_shelter(False) is None
    lua.execute("local env = ...; env.df.global.plotinfo.alerts.civ_alert_idx = 1", env)
    d = env.were_cells_to_shelter(True)
    assert d.added == len(IN) and d.excluded == len(OUT) and not any(got[k] for k in IN), dict(d)
    r = env.were_cells_to_shelter(False)
    assert r.added == len(IN) and all(got[k] for k in IN) and not any(got[k] for k in OUT), dict(r)
    r = env.were_cells_to_shelter(False)
    assert r.added == 0 and r.already == len(IN), dict(r)
    # the alarm's burrow a player's: nothing
    lua.execute("local env = ...; env.df.global.plotinfo.alerts.list[1].burrows[0] = 99", env)
    assert env.were_cells_to_shelter(False) is None


@test("wiring: act_start_project puts a new were_cells level in the shelter; fill_shelter and the undrawn alarm too")
def _():
    acts = ((LUA_DIR / "ai-bridge-actions.lua").read_text(encoding="utf-8") + "\n"
            + (LUA_DIR / "ai-bridge-actions-lore.lua").read_text(encoding="utf-8"))
    i = acts.index("function act_start_project")
    body = acts[i:acts.index("\nend\n", i)]
    assert "a.kind == 'were_cells' and a.dry_run ~= true" in body
    assert "reqscript('ai-society').were_cells_to_shelter(false)" in body
    soc = ((LUA_DIR / "ai-society.lua").read_text(encoding="utf-8") + "\n"
            + (LUA_DIR / "ai-society-fill.lua").read_text(encoding="utf-8"))
    assert soc.count("pcall(add_were_cells, b, ") == 2
    assert "r.were_tiles, r.were_excluded = info.were_tiles, info.were_excluded" in soc
    # only the were_cells levels: open_levels names the kind
    assert "p.kind == 'were_cells' and (p.phase == 'dig' or p.phase == 'furnish')" in \
        (LUA_DIR / "ai-werecells.lua").read_text(encoding="utf-8")


if __name__ == "__main__":
    finish()
