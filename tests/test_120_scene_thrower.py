from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
need_lua()
from lupa.lua53 import LuaRuntime  # noqa: E402

from scenario_thrower import _fire_facts  # noqa: E402


# (0.120) Run the firing scene with a fake fort.
SOURCE = (ROOT / "lua" / "ai-scenario-thrower.lua").read_text(encoding="utf-8")
RIG = r"""
local src = ...
local W = {
    entrances = {{kind = 'surface', x = 10}}, spots = {},
    built = 0, kept = 0, loads = 0, placed = 0, bolts = 0, load_result = 100, open_z = 10,
}
local function bolt_spot(e)
    W.spots[#W.spots + 1] = e.x
    return {x = e.x, y = 100, z = 10, dx = 1, dy = 0}
end
local env = setmetatable({
    reqscript = function(name)
        assert(name == 'ai-defence-works', name)
        return {GAME = {bolt_spot = bolt_spot}}
    end,
    df = {global = {}}, dfhack = {},
}, {__index = _G})
assert(load(src, 'ai-scenario-thrower', 't', env))()

local G = env.GAME
W.real_build, W.real_site = G.build, G.fire_site
W.stand = function(bolts)
    W.engine, W.facing, W.bolts = 7, bolt_spot(W.entrances[1]), bolts
end
G.fire_entrances = function() return W.entrances end
G.fire_site = function(entrances, fits) return W.real_site(entrances, fits) end
G.build = function(entrances, fits)
    local s, why = W.real_site(entrances, fits)
    if not s then return nil, why end
    W.built, W.engine, W.facing = W.built + 1, 7, s
    return {id = W.engine}
end
G.building = function(id) if id == W.engine then return {id = id} end end
G.keep = function() W.kept = W.kept + 1 end
G.fire_target = function() if not W.hide_engine then return W.engine, W.facing end end
G.fire_ammo = function(id)
    assert(id == W.engine)
    return W.bolts
end
G.fire_load = function(id)
    assert(id == W.engine)
    W.loads, W.bolts = W.loads + 1, W.load_result
    return W.bolts
end
G.fire_ready = function() return true end
G.fire_danger = function() return nil end
G.fire_ground = function(_, p) return p.z == W.open_z end
G.fire_raid = function(_, batch)
    local ids = {}
    for i = 1, batch.count do
        W.placed = W.placed + 1
        ids[i] = W.placed
    end
    return {ok = true, units = ids}
end
G.fire_placed = function() return true end
G.fire_alone = function(_, put)
    if W.refuse then return {ok = false, rejected = true, error = 'the gates could not be shut'} end
    return put()
end
G.fire_pending = function() return nil end
G.fire_row = function() return {} end
G.fire_begin = function(s, fn, T)
    W.scene = s
    return {}
end
G.now = function() return 1200 end

W.ask = function(dry) return env.stage_fire({count = 20}, dry, {}) end
return W
"""


def fort():
    lua = LuaRuntime()
    return lua, lua.execute(RIG, SOURCE)


@test("a dry run finds room for a new thrower and its army without building")
def _():
    _, w = fort()
    r = w.ask(True)
    assert r.ok and r.dry_run and r.build and r.count == 20
    assert (r.spot.x, r.spot.y, r.spot.z) == (25, 100, 10)
    assert (w.built, w.kept, w.loads, w.placed) == (0, 0, 0, 0)


@test("the bench builds and loads once and records both before watching the army")
def _():
    _, w = fort()
    r = w.ask(False)
    assert r.ok and r.what == "thrower_fire" and r.engine == w.engine
    assert len(r.units) == 20 and w.placed == 20
    assert (w.built, w.kept, w.loads) == (1, 1, 1)
    assert w.scene.made is True and w.scene.fed == w.bolts == 100


@test("a refusal to stage the army keeps the same thrower and bolts for the next asking")
def _():
    _, w = fort()
    w.refuse = True
    r = w.ask(False)
    assert r.ok is False and r.rejected and r.error == "the gates could not be shut"
    assert (w.built, w.loads, w.placed) == (1, 1, 0)
    w.refuse = False
    assert w.ask(False).ok
    assert (w.built, w.loads, w.placed) == (1, 1, 20)
    assert w.scene.made is True and w.scene.fed == 100


@test("a built thrower that fails the AI readback is not built again")
def _():
    _, w = fort()
    w.hide_engine = True
    for _attempt in range(2):
        r = w.ask(False)
        assert r.ok is False and r.rejected
        assert r.error == "the bolt thrower built by the bench does not read as the AI's"
    assert (w.built, w.loads, w.placed) == (1, 0, 0)


@test("a standing thrower with bolts gets no bench supplies")
def _():
    _, w = fort()
    w.stand(25)
    r = w.ask(False)
    assert r.ok and r.engine == w.engine and w.placed == 20
    assert (w.built, w.kept, w.loads, w.bolts) == (0, 0, 0, 25)
    assert w.scene.made is None and w.scene.fed is None


@test("when no site fits, dry and live staging report why")
def _():
    _, w = fort()
    w.open_z = 8
    for dry in (True, False):
        r = w.ask(dry)
        assert r.ok is False and r.rejected
        assert r.error == "no AI bolt thrower stands and none could be built: no open ground in front of the place for one"
    assert (w.built, w.loads, w.placed) == (0, 0, 0)


@test("a load that reads zero ends staging before the army and is not repeated")
def _():
    _, w = fort()
    w.load_result = 0
    for _attempt in range(2):
        r = w.ask(False)
        assert r.ok is False and r.rejected and r.error == "no bolts could be put into the bolt thrower"
    assert (w.built, w.loads, w.placed) == (1, 1, 0)
    assert w.scene is None


@test("the army can go on open ground one level below the thrower")
def _():
    _, w = fort()
    w.open_z = 9
    r = w.ask(False)
    assert r.ok and r.spot.z == 9 and w.scene.facing.z == 10
    assert w.placed == 20


@test("the site search skips caverns and sites without room for the army")
def _():
    lua, w = fort()
    entrances = lua.table_from([
        lua.table_from({"kind": "cavern", "x": 10}),
        lua.table_from({"kind": "surface", "x": 20}),
        lua.table_from({"kind": "surface", "x": 30}),
    ])
    site = w.real_site(entrances, lambda s: s.x == 30)
    assert site.x == 30
    assert [w.spots[i] for i in range(1, len(w.spots) + 1)] == [20, 30]
    w.spots = lua.table()
    b, why = w.real_build(entrances, lambda _s: 1)
    assert b is None and why == "no open ground in front of the place for one"
    assert [w.spots[i] for i in range(1, len(w.spots) + 1)] == [20, 30]


@test("the firing facts name the thrower and bolts supplied by the bench")
def _():
    built = "the bolt thrower was built by the bench"
    fed = "100 bolts were put in it by the bench"
    base = _fire_facts({})
    assert _fire_facts({"made": True}) == [*base, built]
    assert _fire_facts({"fed": 100}) == [*base, fed]
    assert _fire_facts({"made": True, "fed": 100}) == [*base, built, fed]


if __name__ == "__main__":
    sys.exit(finish())
