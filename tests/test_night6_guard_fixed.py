"""The real gate action and breach rules on a native-shaped shared mask."""

import re
from pathlib import Path

from harness import finish, need_lua, test
from lua_modules_util import module_src
from test_112_siege_craft import Ctx, D, features, fort, squad
from test_military import army

from planner_gates_lockdown import _gate_guard_rule


BRIDGE = (Path(__file__).resolve().parents[1] / "lua" / "ai-bridge-actions-fort.lua").read_text(encoding="utf-8")
ACTION = re.search(r"(?ms)^function act_guard_gate\(.*?^end$", BRIDGE).group()

FIXTURE = r"""
local military, society_src, military_src, action_src = ...
local latest, raw = military, military.df
raw.global.cur_year, raw.global.cur_year_tick = 258, 3210
raw.global.plotinfo.alerts.routines = {}
raw.squad.find(7).cur_routine_idx, raw.squad.find(8).cur_routine_idx = 0, 0
military.dfhack.military = {getSquadName = tostring}
local burrows = raw.global.plotinfo.burrows
local gate, archer = {name = 'AI gate guard', id = 50}, {name = 'AI archer post', id = 51}
burrows.list:insert('#', gate)
burrows.list:insert('#', archer)
burrows.next_id = 100
raw.burrow = {new = function() return {} end}
local function key(p) return ('%d,%d,%d'):format(p.x, p.y, p.z) end
local old = {x = 4, y = 3, z = 10}
local block = {map_pos = {x = 0, y = 0, z = 10}}
local mask, log = {[key(old)] = true}, {clears = 0, writes = 0, calls = 0}
local burrow_api = {
    clearTiles = function() log.clears = log.clears + 1; mask = {} end,
    listBlocks = function()
        if log.read_fails then error('burrow blocks unreadable') end
        return next(mask) and {block} or {}
    end,
    isAssignedBlockTile = function(_, _, x, y) return mask[key({x = x, y = y, z = 10})] == true end,
    isAssignedTile = function(_, p) return mask[key(p)] == true end,
    setAssignedTile = function(_, p, on)
        if on and p.x == log.fail_add then return false end
        log.writes = log.writes + 1
        mask[key(p)] = on or nil
        if not on and p.x == log.fail_remove then error('removal threw after changing the tile') end
        if on and p.x == log.fail_restore then mask[key(p)] = nil; return false end
    end,
}
local dfhack = setmetatable({maps = {
    getTileFlags = function() return {outside = false, flow_size = 0} end,
    getWalkableGroup = function(p)
        if log.map_unreadable then return nil end
        return p.z == 10 and 1 or 0
    end,
}, burrows = burrow_api}, {__index = military.dfhack})
local function reqscript(name)
    if name == 'ai-military' then return latest end
    if name == 'ai-gates' then
        return {GATES = log.unscanned and {scanned = false} or {scanned = true, entrances = {}}}
    end
    if name == 'ai-gate-call' then return {send_home = function(ids) log.calls = log.calls + 1; return #ids end} end
    if name == 'ai-siege-way' then return {fronts = function() return {} end} end
end
local society = setmetatable({
    df = raw, dfhack = dfhack, ipairs = military.ipairs, xyz2pos = military.xyz2pos, reqscript = reqscript,
    require = function(name) if name == 'utils' then return {} end return require(name) end,
}, {__index = _G})
assert(load(society_src, 'ai-society', 't', society))()
local bridge = setmetatable({
    reqscript = function() return society end,
    int_in = function(n, lo, hi) if n and n >= lo and n <= hi then return n end end,
}, {__index = _G})
assert(load(action_src, 'ai-bridge-actions', 't', bridge))()
local function native_order(...)
    local o = raw.squad_order_defend_burrowsst:new()
    for _, id in ipairs({...}) do o.burrows:insert('#', id) end
    return o
end
local function vector(sq, ...)
    local v = setmetatable({}, getmetatable(sq.orders))
    for _, value in ipairs({...}) do v:insert('#', value) end
    return v
end
raw.squad_order_kill_listst = {is_instance = function(_, o) return o and o.kill == true end}
return {
    dispatch = bridge.act_guard_gate, log = log,
    ask = function(x, ids, dry, radius) return society.guard_gate(ids, x, 3, 10, radius or 0, dry) end,
    stands = function(x) return mask[key({x = x, y = 3, z = 10})] == true end,
    set_square = function(x, y, radius)
        mask = {}
        for xx = x-radius, x+radius do for yy = y-radius, y+radius do
            mask[key({x = xx, y = yy, z = 10})] = true
        end end
    end,
    define = function(sid, where, ...)
        local sq, o = raw.squad.find(sid), native_order(...)
        if where == 'squad' then sq.orders:insert('#', o)
        elseif where == 'member' then sq.positions[0].orders = vector(sq, o)
        else sq.schedule = {routine = vector(sq, {month = {[11] = {orders = vector(sq, {order = o})}}})} end
        return o
    end,
    release = function(sid)
        local sq = raw.squad.find(sid)
        if #sq.orders > 0 then sq.orders:erase(0) end
        sq.schedule, sq.positions[0].orders = nil, nil
    end,
    reload = function()
        local env = setmetatable({df = raw, dfhack = military.dfhack, ipairs = military.ipairs, xyz2pos = military.xyz2pos}, {__index = _G})
        assert(load(military_src, 'ai-military', 't', env))()
        latest = env
    end,
    report = function() return latest.report(tostring).squads end,
    count = function(sid) return #raw.squad.find(sid).orders end,
    still_has = function(sid, o) return raw.squad.find(sid).orders[0] == o end,
    position_has = function(sid, index, o) return raw.squad.find(sid).positions[0].orders[index] == o end,
    unreadable_member = function(sid)
        local sq = raw.squad.find(sid)
        sq.positions[0].orders = setmetatable({}, {__index = function() error('member orders unreadable') end})
    end,
    recall = function(sid) return latest.orders(sid, nil, true) end,
    prior_order = function(sid)
        local o = {title = 'AI overseer', delete = function() end}
        raw.squad.find(sid).orders:insert('#', o)
        return o
    end,
    linked_and_separate_kills = function(sid)
        local sq = raw.squad.find(sid)
        local function kill(title)
            return {title = title, kill = true, units = vector(sq, 1001), delete = function(self) self.deleted = true end}
        end
        local owned, separate = kill('AI overseer'), kill(nil)
        sq.orders:insert('#', owned)
        sq.positions[0].orders = vector(sq, owned, separate)
        return owned, separate
    end,
    fail_member_unlink = function(sid, how)
        local sq = raw.squad.find(sid)
        local orders = sq.positions[0].orders
        local mt = getmetatable(orders)
        setmetatable(orders, {__len = function(self)
            if how == 'read' and #sq.orders > 1 then error('member order vector unreadable') end
            return mt.__len(self)
        end, __index = setmetatable({erase = function(self, at)
            if how == 'throw' then error('native member erase refused') end
            if how ~= 'ignore' then mt.__index.erase(self, at) end
        end}, {__index = mt.__index})})
    end,
    fail_insert = function(sid)
        local orders = raw.squad.find(sid).orders
        local mt = getmetatable(orders)
        setmetatable(orders, {__len = mt.__len, __index = setmetatable({
            insert = function() error('native insert failed') end,
        }, {__index = mt.__index})})
    end,
}
"""


def world():
    need_lua()
    lua, _, military, *_ = army()
    return lua, lua.execute(FIXTURE, military, module_src("ai-society.lua"), module_src("ai-military.lua"), ACTION)


def dispatch(lua, w, action):
    r = dict(w.dispatch(lua.table_from({**action, "squads": lua.table(*action["squads"])})))
    if r.get("squads") is not None:
        r["squads"] = list(r["squads"].values())
    return r


@test("every native guard user prevents repainting a different mask")
def _():
    for where in ("squad", "member", "schedule"):
        lua, w = world()
        w.define(7, where, 50, 52)
        w.reload()
        result = w.ask(8, lua.table(8))
        assert result.rejected and result.guard_blocker == 7, (where, dict(result))
        assert w.stands(4) and not w.stands(8) and w.count(8) == 0
        assert (w.log.clears, w.log.writes, w.log.calls) == (0, 0, 0)


@test("a free squad joins the unchanged post without repainting or recalling its fixed guard")
def _():
    lua, w = world()
    fixed = w.define(7, "squad", 50)
    w.reload()
    result = w.ask(4, lua.table(7, 8))
    assert result.ok and list(result.squads.values()) == [8], dict(result)
    assert w.still_has(7, fixed) and w.stands(4) and (w.log.clears, w.log.writes, w.log.calls) == (0, 0, 1)
    assert w.recall(7).cleared == 0 and w.still_has(7, fixed)
    assert w.recall(8).cleared == 0 and w.count(8) == 1


@test("all-ineligible and unreadable requests leave the old mask alone")
def _():
    for case in ("orders", "old mask", "new terrain"):
        lua, w = world()
        if case == "orders":
            w.define(7, "squad", 51)
        elif case == "old mask":
            w.log.read_fails = True
        else:
            w.log.map_unreadable = True
        assert w.ask(8, lua.table(7)).rejected, case
        assert w.stands(4) and (w.log.clears, w.log.writes, w.log.calls) == (0, 0, 0), case


@test("a failed mask write preserves old or verified replacement floor")
def _():
    lua, w = world()
    w.log.fail_add = 9
    assert w.ask(8, lua.table(7), False, 1).rejected and w.stands(4) and not w.stands(8)
    w.log.fail_add = None
    w.log.fail_remove, w.log.fail_restore = 4, 4
    result = w.ask(8, lua.table(7))
    assert result.rejected and w.stands(8) and w.count(7) == 0, dict(result)
    assert w.log.calls == 0 and w.log.clears == 0


@test("a failed defend append keeps the prior owned order and old floor")
def _():
    lua, w = world()
    prior = w.prior_order(7)
    w.fail_insert(7)
    result = w.ask(8, lua.table(7))
    assert result.rejected and w.still_has(7, prior) and w.stands(4) and not w.stands(8), dict(result)


@test("the bridge preserves old floor when the gate layout has not been scanned")
def _():
    lua, w = world()
    w.log.unscanned = True
    action = {"type": "guard_gate", "x": 8, "y": 3, "z": 10, "squads": [8], "radius": 2}
    result = dispatch(lua, w, action)
    assert result.get("rejected") and "geometry" in result["error"], result
    assert w.stands(4) and not w.stands(8) and w.count(8) == 0
    assert (w.log.clears, w.log.writes, w.log.calls) == (0, 0, 0)
    w.log.unscanned = False
    assert dispatch(lua, w, action).get("squads") == [8] and w.stands(8)


@test("member and scheduled archer posts exclude a squad in both plans and live dispatch")
def _():
    for where in ("member", "schedule", "unreadable"):
        lua, w = world()
        if where == "unreadable":
            w.unreadable_member(7)
            w.set_square(6, 7, 2)
        else:
            w.define(7, where, 51, 52)
        ctx = Ctx()
        s = fort(others_on_map={"threats": [{"id": 1, "invader": True}]}, civ_alert=True)
        s["entrances"]["entrances"][0].update(x=6, y=7, z=10)
        s["defence"]["breach"]["open"] = {"x": 6, "y": 7, "z": 10, "tick": 5, "tiles": 1}
        rows = [squad(q.id, orders=q.orders, guarding=q.guarding, gate_guard_used=q.gate_guard_used)
                for q in w.report().values()]
        s["military"] = {"squads": rows}
        ordinary = []
        _gate_guard_rule(s, ctx.memory, ctx.cfg, ordinary)
        assert ordinary[0].action["squads"] == [8], (where, ordinary)
        D.breach_rule(s, ctx, ordinary, [])
        breach, = ordinary
        assert breach.rule == "defence_breach" and breach.action["squads"] == [8], (where, breach)
        stale = dispatch(lua, w, {**breach.action, "squads": [7, 8], "radius": 2})
        assert stale.get("squads") == [8] and w.count(7) == 0, (where, stale)


@test("a member-only gate guard rejects an identical request without a new order or muster")
def _():
    lua, w = world()
    w.define(7, "member", 50)
    result = w.ask(4, lua.table(7))
    assert result.rejected and w.count(7) == 0 and w.stands(4), dict(result)
    assert w.log.writes == 0 and w.log.calls == 0


@test("defend cleanup removes a linked owned kill order and preserves a distinct matching target")
def _():
    lua, w = world()
    owned, separate = w.linked_and_separate_kills(7)
    r = dispatch(lua, w, {"type": "guard_gate", "x": 8, "y": 3, "z": 10, "squads": [7], "radius": 2})
    assert r.get("squads") == [7] and w.count(7) == 1 and owned.deleted, r
    assert w.position_has(7, 0, separate) and not separate.deleted


@test("an unread or failed member unlink keeps the old squad order and reports the cleanup failure")
def _():
    for how in ("throw", "ignore", "read"):
        lua, w = world()
        owned, separate = w.linked_and_separate_kills(7)
        w.fail_member_unlink(7, how)
        r = dispatch(lua, w, {"type": "guard_gate", "x": 8, "y": 3, "z": 10, "squads": [7], "radius": 2})
        assert r.get("squads") == [7], (how, r)
        assert w.still_has(7, owned) and w.count(7) == 2, (how, r)
        assert w.position_has(7, 0, owned) and not owned.deleted, how
        assert w.position_has(7, 1, separate) and not separate.deleted, how
        assert "7: " in r["cleanup_errors"][1], (how, r)


@test("a blocked breach keeps the ordinary proposal that can join the current guard")
def _():
    lua, w = world()
    w.set_square(6, 7, 5)
    w.define(7, "member", 50)
    w.define(7, "squad", 51)
    ctx = Ctx()
    s = fort(others_on_map={"threats": [{"id": 1, "invader": True}]}, civ_alert=True)
    s["entrances"]["entrances"][0].update(x=6, y=7, z=10)
    s["defence"]["breach"]["open"] = {"x": 9, "y": 7, "z": 10, "tick": 5, "tiles": 1}

    def cycle(now, observation=None):
        ctx.now = now
        s["military"] = {"squads": [
            squad(q.id, orders=q.orders, guarding=q.guarding,
                  gate_guard_used=None if q.id == 7 and observation == "unreadable" else q.gate_guard_used,
                  power={"armed": 8 if q.id == 8 else 0, "in_hand": 8 if q.id == 8 else 0})
            for q in w.report().values()
            if q.id != 7 or observation != "omitted"
        ]}
        proposals = []
        _gate_guard_rule(s, ctx.memory, ctx.cfg, proposals)
        assert [p.rule for p in proposals] == ["gate_guard"]
        D.breach_rule(s, ctx, proposals, [])
        return proposals

    def act(proposal):
        action = proposal.action
        r = dispatch(lua, w, action)
        features.record(action, r, ctx.memory, ctx.now, ctx.cfg, proposal.rule)
        return r

    breach, = cycle(1000)
    assert breach.rule == "defence_breach" and breach.action["squads"] == [8]
    refusal = act(breach)
    assert refusal.get("rejected") and refusal.get("guard_blocker") == 7, refusal
    features.record(dict(breach.action, squads=[99]), refusal, ctx.memory, ctx.now, ctx.cfg, "defence_breach")
    assert cycle(1001, "unreadable")[0].rule == "gate_guard"
    guard, = cycle(1002, "omitted")
    assert guard.rule == "gate_guard" and guard.action["squads"] == [8]
    retry_without_read, = cycle(1000 + D.TICKS_PER_DAY, "omitted")
    assert retry_without_read.rule == "defence_breach" and act(retry_without_read).get("guard_blocker") == 7
    later = 1000 + 2 * D.TICKS_PER_DAY
    assert cycle(later)[0].rule == "gate_guard"
    w.release(7)
    retry, = cycle(later + 1)
    assert retry.rule == "defence_breach" and retry.action["squads"] == [8]
    w.define(7, "member", 50)
    assert act(retry).get("guard_blocker") == 7
    joined = act(guard)
    assert joined.get("squads") == [8] and w.log.writes == 0 and w.log.clears == 0, joined


finish()
