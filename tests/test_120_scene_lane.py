"""(0.120) The lane's gate selection, citizen fetching and cavern dangers."""
from __future__ import annotations

import contextlib
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

need_lua()
_test, harness.test = harness.test, lambda *_a, **_k: lambda f: f
with contextlib.redirect_stdout(io.StringIO()):
    import test_106_scenario as W6  # noqa: E402
harness.test = _test


def run_lua(rig, part):
    from lupa.lua53 import LuaRuntime

    source = (ROOT / "lua" / f"ai-scenario-{part}.lua").read_text(encoding="utf-8")
    return LuaRuntime(unpack_returned_tuples=True).execute(rig, source)


@test("TOOLS contains every shared tool called by the staging modules")
def _():
    ask, w, env, _ = W6.lua_world()
    tools = set(env.TOOLS.keys())
    lua = ROOT / "lua"
    calls = re.compile(r"\bT\.([a-z_]+)\s*\(")
    missing = {}
    for path in [*sorted(lua.glob("ai-scenario-*.lua")), lua / "ai-archers.lua"]:
        # (0.120) Siege receives its own table.
        if path.name == "ai-scenario-siege.lua":
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        source = "\n".join(line for line in lines if not line.lstrip().startswith("--"))
        own = set(re.findall(r"\bT\.([a-z_]+)\s*=(?!=)", source))      # (a tool the file adds itself)
        absent = sorted(set(calls.findall(source)) - tools - own)
        if absent:
            missing[path.name] = absent
    assert not missing, missing


@test("lane plan tries the nearest usable gate, breaks ties by id and honors at")
def _():
    run_lua(r"""
local src = ...
local buildings = {
    [11] = {centerx = 99, centery = 100, z = 10},
    [12] = {centerx = 110, centery = 100, z = 10},
}
local env = setmetatable({
    df = {building = {find = function(id) return buildings[id] end}},
    dfhack = {},
}, {__index = _G})
assert(load(src, 'ai-scenario-lane', 't', env))()
local plan = env.GAME.plan
local depot = {centerx = 100, centery = 100, z = 10}
local G = {GATES = {scanned = true}, ai_piece = function() return true end}
local T = {gates = function() return G end, depot_built = function() return depot end}
local near = {id = 1, kind = 'surface', x = 99, y = 100, z = 10, equipment = {{id = 11, kind = 'hatch'}}}
local far = {id = 2, kind = 'surface', x = 110, y = 100, z = 10, equipment = {{id = 12, kind = 'door'}}}
local tied = {id = 3, kind = 'surface', x = 101, y = 100, z = 10, equipment = far.equipment}

G.GATES.entrances = {far, near}
assert(plan(T, {}).main == near)
G.GATES.entrances = {tied, far, near}
assert(plan(T, {}).main == near)
G.GATES.entrances = {far, near}

near.outer = {{id = 13, kind = 'bridge', drive_lever = 30}}
local gatehouse = 'the existing gatehouse does not end at one drawbridge'
assert(plan(T, {}).main == far)
local p, why = plan(T, {at = '99,100,10'})
assert(p == nil and why == gatehouse, why)

far.sealed = false
p, why = plan(T, {})
assert(p == nil and why == gatehouse .. ' (2 ways in tried)', why)

far.sealed, depot = nil, nil
local unclear = 'the main gate is unclear (at takes its x,y,z)'
p, why = plan(T, {})
assert(p == nil and why == 'no trade depot stands: ' .. unclear, why)
assert(plan(T, {at = '110,100,10'}).main == far)
p, why = plan(T, {at = '100,100,10'})
assert(p == nil and why == unclear, why)
""", "lane")


# (0.120) Each tick invokes the callback registered by stage.
RIG = r"""
local src = ...
local W = {now = 0, left = 0, fetched = 0, fetches = 0, closed = 0, asked = 0}
local scenes, prey, T = {}, {}, {}
local mods = {['ai-scenario-scenes'] = scenes, ['ai-scenario-prey'] = prey}
local env = setmetatable({reqscript = function(name) return assert(mods[name], name) end}, {__index = _G})
local kept = {}
T.interior_group = function() return 1 end
assert(load(src, 'ai-scenario-lane', 't', env))()
local G = env.GAME
local function p(x) return {x = x, y = 100, z = 10} end

function scenes.begin_scene(op, data, beat, look, tools)
    local run = {op = op, start = W.now, T = tools}
    scenes.S, W.data = run, data
    W.tick = function()
        W.now = W.now + beat
        look(run, data)
    end
    return run
end

function prey.fetch_in(tools, apart, source)
    assert(tools.kept_now() == kept and apart == true and type(source) == 'function')
    W.fetches = W.fetches + 1
    if W.fetch_error then return nil, W.fetch_error end
    local n = math.min(W.left, 2)
    W.left = W.left - n
    return n
end

G.now = function() return W.now end
G.copy = function() return 'copy' end
G.plan = function()
    if W.plan_error then error(W.plan_error, 0) end
    return {G = {}, mode = 'siegeway', at = '49,100,10', front = p(49), outer = {id = 1}}
end
G.people = function()
    if W.left == 0 then return {p(56)}, 1 end
    return nil, nil, nil, false, kept
end
G.line = function() return {at = p(52)}, {['50,100,10'] = p(50)} end
G.close = function() W.closed = W.closed + 1 end
G.hold = function() return function() end end
G.other_gates = function() return {} end
G.piece = function() return true end
G.siege = function() return {first_id = 1} end

local function invite(_, dry)
    if not dry then W.asked = W.asked + 1 end
    return {ok = true, was = {dig = {break_ = 20}}}
end

function W.stage()
    return env.stage({}, false, T, invite, function() return 'r1' end)
end
return W
"""


@test("lane staging reports the first 160 characters of a thrown plan error")
def _():
    w = run_lua(RIG, "lane")
    w.plan_error = "bad gate read " + "x" * 200
    reply = w.stage()
    assert reply.ok is False and reply.rejected is True
    assert reply.error == "the main gate could not be read: " + w.plan_error[:160]


@test("lane preparation fetches before closing, rereads people and totals the fetches")
def _():
    w = run_lua(RIG, "lane")
    w.left = 3
    assert w.stage().ok is True
    w.tick()
    assert (w.left, w.data.fetched, w.closed) == (1, 2, 0)
    w.tick()
    assert (w.left, w.data.fetched, w.closed) == (0, 3, 1)
    w.left = 1
    w.tick()
    assert (w.left, w.fetches, w.asked) == (1, 2, 0)
    w.left = 0
    w.tick()
    assert w.asked == 1 and w.data.asked_at == w.now


@test("lane preparation gives the fetch reason when people are still out")
def _():
    w = run_lua(RIG, "lane")
    w.left, w.fetch_error = 1, "no free tile"
    assert w.stage().ok is True
    w.tick()
    assert w.data.why == "everybody must be inside before the gates are held: no free tile"
    assert (w.fetches, w.data.fetched, w.closed, w.asked) == (1, 0, 0, 0)


@test("fetch_in brings in outside citizens and optionally those cut off, leaving kept citizens in place")
def _():
    run_lua(r"""
local src = ...
local function p(x) return {x = x, y = 5, z = 10} end
local home, out, apart, kept = {id = 1, pos = p(1)}, {id = 2, pos = p(60)}, {id = 3, pos = p(40)}, {id = 4, pos = p(41)}
local tiles, divert = {p(2), p(3)}, false
local env = setmetatable({
    xyz2pos = p,
    dfhack = {units = {
        getCitizens = function(sane) assert(sane == true) return {home, out, apart, kept} end,
        teleport = function(u, tile) u.pos = divert and p(42) or tile return true end,
    }},
    reqscript = function(name)
        assert(name == 'ai-spawn')
        return {spawn_tiles = function() return tiles end}
    end,
}, {__index = _G})
assert(load(src, 'ai-scenario-prey', 't', env))()
local T = {
    interior_group = function() return 1 end,
    outside = function(tile) return tile.x >= 50 end,
    group = function(tile) return tile.x < 40 and 1 or 2 end,
    kept_now = function() return {[4] = true} end,
    drop_job = function() end,
    plain_name = function(u) return 'unit ' .. u.id end,
}

assert(env.fetch_in(T) == 1)
assert(out.pos.x == 2 and apart.pos.x == 40 and kept.pos.x == 41)
out.pos, tiles = p(60), {p(42), p(2), p(3)}
assert(env.fetch_in(T, true) == 2)
assert(out.pos.x == 2 and apart.pos.x == 3 and kept.pos.x == 41)

out.pos, divert = p(60), true
local n, why = env.fetch_in(T, true)
assert(n == nil and why == 'unit 2 could not be fetched in', why)
""", "prey")


@test("a group-zero beast stays a danger with home ground, a nearby citizen or an unread citizen list")
def _():
    ask, w, env, _ = W6.lua_world()
    beast = w.unit(700, 20)
    beast.pos.z = 30
    w.active[6], w.danger[700] = beast, True
    joined = False

    def group(p):
        if joined and (p.x, p.y, p.z) == (21, 6, 31):
            return 1
        return 0 if abs(p.z - 30) <= 1 else 1

    def dangers():
        return [row.id for row in env.watch().dangers.values()]

    env.dfhack.maps.getWalkableGroup = group
    assert dangers() == []
    joined = True
    assert dangers() == [700]
    joined = False
    citizen = w.units[1]
    citizen.pos.x, citizen.pos.y, citizen.pos.z = 24, 9, 18
    assert dangers() == [700]
    citizen.pos.x = 25
    assert dangers() == []

    citizens = env.dfhack.units.getCitizens
    env.dfhack.units.getCitizens = lambda *args: None if len(args) == 1 else citizens(*args)
    assert dangers() == [700]


if __name__ == "__main__":
    sys.exit(finish())
