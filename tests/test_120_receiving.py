from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402


FIXTURE = """
local plan_src, court_src, inner = ...
local s = {tick = 100, floors = {}, marks = {}, asks = 0, writes = 0}
local function point(x, y) return {x = x, y = y, z = 10} end
local function key(x, y, z) return x .. ',' .. y .. ',' .. z end
function s.open(x, y) s.floors[key(x, y, 10)] = true end
function s.mine()
    for k in pairs(s.marks) do s.floors[k] = true end
    s.marks = {}
end
function s.lose_mark()
    local c = s.last_dig[1]
    s.marks[key(c.x, c.y, 10)] = nil
end

local hall = {x1 = 30, y1 = 30, x2 = 38, y2 = 38, z = 10}
local road, passage = {}, {}
for x = 30, 38 do for y = 30, 38 do s.open(x, y) end end
for x = 10, 29 do
    for y = 33, 35 do s.open(x, y); road[#road + 1] = point(x, y) end
end
for x = 38, 45 do s.open(x, 30); passage[#passage + 1] = point(x, 30) end
for y = 29, 24, -1 do s.open(45, y); passage[#passage + 1] = point(45, y) end
for x = 45, 47 do for y = 22, 24 do s.open(x, y) end end

local b = {}
function b.deep_depot_data()
    return {hall = hall, passage = passage, door = passage[2], joined = 1,
        start = point(10, 34), tiles = road, dir = {dx = 1, dy = 0}, gate = 7}
end
function b.tile_info(x, y, z)
    local k = key(x, y, z)
    return {shape = s.floors[k] and 'FLOOR' or 'WALL', material = 'STONE',
        liquid = false, aquifer = false, feature = false, building = false,
        hidden = false, designated = s.marks[k] == true, outside = false}
end
function b.natural_wall(t) return t and t.shape == 'WALL' and not t.designated, 'not free rock' end
function b.inside_any(boxes, x, y, z)
    for _, a in ipairs(boxes) do
        if z == a.z and x >= a.x1 and x <= a.x2 and y >= a.y1 and y <= a.y2 then return true end
    end
    return false
end
function b.level_areas() return {} end
function b.map_size() return 90, 70 end
function b.now_tick() return s.tick end
function b.site_get(k) assert(k == 'ai-overseer/receiving'); return s.record end
function b.site_put(k, d)
    assert(k == 'ai-overseer/receiving')
    if s.reject_save then return false, 'save refused' end
    s.record, s.writes = d, s.writes + 1
end
function b.qf_try(mode, cells, z, ox, oy, dry)
    assert(z == 10 and ox == 0 and oy == 0)
    if mode == 'zone' and s.plain_tavern and cells[1].text:find('/guests', 1, true) then
        return false, 'guest locations unavailable'
    end
    if dry then return true end
    s[mode] = cells
    if mode == 'dig' then
        s.last_dig = cells
        for _, c in ipairs(cells) do
            assert(c.text == 'd')
            s.marks[key(c.x, c.y, z)] = true
        end
    end
    return true
end

local bridge = {}
function bridge.ask(r, dry)
    assert(r.who == 'court' and r.home == 'far' and r.half == 0 and r.dx == 1 and r.dy == 0)
    if s.id then return {ok = true, id = s.id, had = true} end
    local id = s.asks + 1
    if not dry then s.id, s.asks, s.phase = id, id, 'asked' end
    return {ok = true, id = id}
end
function bridge.state(id) if id == s.id then return s.phase end end
function bridge.cancel(id, dry)
    assert(id == s.id and s.phase == 'given_up')
    if not dry then s.id, s.phase = nil, nil end
    return {ok = true}
end

local function env() return setmetatable({}, {__index = _G}) end
local plan, court = env(), env()
assert(load(plan_src, '@ai-receiving-plan.lua', 't', plan))()
local scripts = {['ai-builder'] = b, ['ai-inner-bridge'] = inner or bridge, ['ai-receiving-plan'] = plan,
    ['ai-feat-taverns'] = {adopt = function(box) s.adopted = box end}}
court.reqscript = function(name) return assert(scripts[name], name) end
court.df = {global = {world = {buildings = {other = {
    BED = {{x1 = 45, y1 = 23, z = 10}},
    STOCKPILE = {{x1 = 45, y1 = 22, x2 = 47, y2 = 24, z = 10}},
}}}}}
court.dfhack, court.xyz2pos = {}, function(x, y, z) return {x = x, y = y, z = z} end
assert(load(court_src, '@ai-receiving.lua', 't', court))()
return court, s
"""


def world(inner=None):
    from lupa.lua53 import LuaRuntime

    lua = inner.lua if inner is not None else LuaRuntime()
    bridge = None
    if inner is not None:
        bridge = lua.eval("function(w) return setmetatable({}, {__index = function(_, k) return w.IB[k] end}) end")(inner.W)
    plan = (ROOT / "lua" / "ai-receiving-plan.lua").read_text(encoding="utf-8")
    source = (ROOT / "lua" / "ai-receiving.lua").read_text(encoding="utf-8")
    court, sim = lua.execute(FIXTURE, plan, source, bridge)
    return court, sim, lua.table(want=True, guests=True, street=True)


def value(v):
    if not hasattr(v, "items"):
        return v
    items = dict(v.items())
    if items and all(i in items for i in range(1, len(items) + 1)):
        return [value(items[i]) for i in range(1, len(items) + 1)]
    return {k: value(item) for k, item in items.items()}


def ready(court, sim, opts):
    r = court.step(opts, False)
    assert r.ok and r.step == "bridge"
    sim.phase = "ready"


def take(court, opts, action):
    r = court.step(opts, False)
    assert r.ok and r.step == action, value(r)
    return r


def mine_at_court_bridge(inner):
    plan_src = (ROOT / "lua" / "ai-mine-branch.lua").read_text(encoding="utf-8")
    game_src = (ROOT / "lua" / "ai-mine-branch-game.lua").read_text(encoding="utf-8")
    return inner.lua.execute("""
        local w, plan_src, game_src = ...
        local mouth = {x = 41, y = 30, z = 10, dx = 1, dy = 0, half = 0, home = 'near', who = 'mine'}
        local pending = {id = 'ore', metal = 'IRON', site = mouth, tiles = {mouth, {x = 42, y = 30, z = 10}}}
        local saved = {works = {ore = pending}}
        local plan = setmetatable({}, {__index = _G})
        assert(load(plan_src, 'ai-mine-branch', 't', plan))()
        local scripts = {
            ['ai-util'] = {}, ['ai-mine-branch'] = plan,
            ['ai-mine-recall-game'] = {load = function() return saved end, save = function() return true end},
            ['ai-builder'] = {tile_info = function(x, y, z)
                local open = y == 30 and z == 10 and (x == 41 or x == 42)
                return {shape = open and 'FLOOR' or 'WALL'}
            end},
        }
        local game = setmetatable({reqscript = function(name)
            if name == 'ai-inner-bridge' then return w.IB end
            if name == 'ai-inner-game' then return w.IG end
            return assert(scripts[name], name)
        end}, {__index = _G})
        assert(load(game_src, 'ai-mine-branch-game', 't', game))()
        return game, pending
    """, inner.W, plan_src, game_src)


@test("a receiving court cannot take a pending mine bridge, including after a reload")
def _():
    from inner_world import Inner

    inner = Inner()
    court, sim, opts = world(inner)
    mine, pending = mine_at_court_bridge(inner)
    assert mine.advance("IRON", False).ok
    bridge = pending.bridge
    before = inner.record()
    inner.reload()
    for dry in (True, False):
        result = court.step(opts, dry)
        assert not result.ok and "another bridge" in result.error, value(result)
        assert inner.record() == before
        assert sim.record is None or sim.record.bridge is None
    pending.bridge = None
    assert mine.advance("IRON", False).ok and pending.bridge == bridge
    assert inner.record() == before and inner.W.pulls == 0


@test("a pending court bridge stays with the court when mining reaches the same point")
def _():
    from inner_world import Inner

    inner = Inner()
    court, sim, opts = world(inner)
    bridge = take(court, opts, "bridge").id
    assert (sim.record.bridge.x, sim.record.bridge.y, sim.record.bridge.z) == (41, 30, 10)
    mine, pending = mine_at_court_bridge(inner)
    before = inner.record()
    inner.reload()
    for dry in (True, False):
        result = mine.advance("IRON", dry)
        assert not result.ok and "another bridge" in result.error, value(result)
        assert pending.bridge is None and inner.record() == before
    assert sim.record.bridge.id == bridge and inner.W.pulls == 0


@test("builds the court in order and keeps fort beds and stockpiles beyond the bridge")
def _():
    court, sim, opts = world()
    take(court, opts, "bridge")
    assert court.step(opts, False).waiting
    sim.phase = "building"
    assert court.step(opts, False).waiting
    sim.phase = "ready"
    take(court, opts, "store")
    sim.mine()
    take(court, opts, "store_pile")
    assert sim.place[1].text in ("g(4x5)", "g(5x4)")
    take(court, opts, "guest")
    sim.mine()
    take(court, opts, "guest_furnish")
    pieces = [c["text"] for c in value(sim.build)]
    assert all(pieces.count(k) == 3 for k in ("d", "b", "h"))
    assert 0 < pieces.count("t") == pieces.count("c") <= 6
    take(court, opts, "guest_zone")
    assert len(sim.zone) == 4 and sim.adopted.z == 10
    take(court, opts, "street")
    assert court.step(opts, False).done and len(sim.marks) == 0
    assert len(court.GAME.goals()) == 2 and court.guest_ways().n == 0
    assert court.report(opts).guest.state == "done"


@test("leaves rock unmarked until the inner bridge works")
def _():
    court, sim, opts = world()
    take(court, opts, "bridge")
    for state in ("asked", "building", "testing"):
        sim.phase = state
        r = court.step(opts, False)
        assert r.waiting and r.error == "the inner bridge is being built"
        assert sim.record.store is None and len(sim.marks) == 0
    sim.phase = "up"
    take(court, opts, "store")


@test("switching off the court leaves its reservations")
def _():
    court, sim, opts = world()
    ready(court, sim, opts)
    take(court, opts, "store")
    kept = value(court.boxes())
    assert len(kept) == 2 and all(b["why"] == "the receiving court" for b in kept)
    assert value(court.set_on(court.load("return {court = false}")(), False).changed) == ["court"]
    assert court.next(opts)[0] == "none" and value(court.boxes()) == kept


@test("the receiving feature reports court switch changes only for a preview or a completed save")
def _():
    court, sim, opts = world()
    ready(court, sim, opts)
    take(court, opts, "store")
    kept = value(court.boxes())
    source = (ROOT / "lua" / "ai-feat-receiving.lua").read_text(encoding="utf-8")
    feature = court.load("""
        local source, court = ...
        local env = setmetatable({reqscript = function(name)
            assert(name == 'ai-receiving', name)
            return court
        end}, {__index = _G})
        assert(load(source, 'ai-feat-receiving', 't', env))()
        return env.FEATURE
    """)
    off, preview = court.load("return {court = false, guest = false}, {court = false, guest = false, dry_run = true}")()
    switch = feature(source, court).actions.receiving_switch
    writes = sim.writes
    assert value(switch(preview)) == {"ok": True, "changed": True}
    assert sim.writes == writes and sim.record.on.court and sim.record.on.guest
    sim.reject_save = True
    assert value(switch(off)) == {"ok": False, "changed": False}
    assert sim.writes == writes and sim.record.on.court and sim.record.on.guest
    sim.reject_save = False
    assert value(switch(off)) == {"ok": True, "changed": True}
    assert sim.writes == writes + 1 and not sim.record.on.court and not sim.record.on.guest
    reloaded = feature(source, court)
    reloaded.on_load()
    assert value(reloaded.actions.receiving_switch(off)) == {"ok": True, "changed": False}
    assert sim.writes == writes + 1 and value(court.boxes()) == kept


@test("drops a failed bridge and asks for another after 28 days")
def _():
    court, sim, opts = world()
    first = take(court, opts, "bridge").id
    sim.phase = "given_up"
    r = court.step(opts, False)
    assert r.rejected and r.step == "bridge" and not r.ok
    assert sim.record.bridge is None and sim.record.bridge_no.tick == sim.tick
    sim.tick += 28 * 1200 - 1
    assert court.step(opts, False).done and sim.asks == 1
    sim.tick += 1
    assert take(court, opts, "bridge").id != first


@test("dry steps leave the record and the map alone")
def _():
    court, sim, opts = world()
    actions = ("bridge", "store", "store_pile", "guest", "guest_furnish", "guest_zone", "street")
    for action in actions:
        before = value(sim.record), value(sim.marks), value(sim.floors), sim.asks, sim.writes
        r = court.step(opts, True)
        assert r.ok and r.step == action and r.dry_run, value(r)
        assert before == (value(sim.record), value(sim.marks), value(sim.floors), sim.asks, sim.writes)
        if action == "guest_zone":
            assert sim.adopted is None
        take(court, opts, action)
        if action == "bridge":
            sim.phase = "ready"
        if action in ("store", "guest"):
            sim.mine()


@test("ignores junk in the saved record")
def _():
    court, sim, opts = world()
    sim.record = court.load("return {on = 'off', bridge = true, store = 'rock', guest = 12, street = 'road', log = false}")()
    assert len(court.ground()) == 0 and value(court.shut_tiles()) == {}
    assert court.report(opts).on.court
    take(court, opts, "bridge")
    assert sim.record.bridge.id == 1 and sim.record.guest is None


@test("re-marks only the lost digs in the store and guest rooms")
def _():
    court, sim, opts = world()
    ready(court, sim, opts)
    for name, finish_action in (("store", "store_pile"), ("guest", "guest_furnish")):
        take(court, opts, name)
        assert court.step(opts, False).waiting
        sim.lose_mark()
        take(court, opts, f"{name}_redig")
        assert len(sim.last_dig) == 1 and court.step(opts, False).waiting
        sim.mine()
        take(court, opts, finish_action)


@test("falls back to a plain tavern and detects a bypass around the shut bridge")
def _():
    court, sim, opts = world()
    ready(court, sim, opts)
    for action in ("store", "store_pile", "guest", "guest_furnish"):
        take(court, opts, action)
        if action in ("store", "guest"):
            sim.mine()
    sim.plain_tavern = True
    take(court, opts, "guest_zone")
    assert len(sim.zone) == 1 and sim.zone[1].text.startswith("m{location=tavern}(")
    assert court.guest_ways().n == 0
    bridge = sim.record.bridge
    sim.open(bridge.x, bridge.y + 1)
    reached = court.guest_ways()
    assert reached.n == 2 and reached.first.what in ("bed", "store")


if __name__ == "__main__":
    sys.exit(finish())
