"""(0.119 round2 misc) What the readings of 28 Dec showed: full cages forbidden on their traps' tiles, metal caps where helms lie spare.

Armies (scn-20261228153738-1ba6 and ..153845-47a6): every row of threats.prisoners.list in 14 states with somebody caged (22 rows) was
forbidden, outside, on a trap's tile, no job, one cage room ready. 259-summer: 43 soldiers, 31 helmed, 43 head entries with a
metal piece, 12 "bare": 10 with ITEM_HELM_CAP worn and "on him", 199 helms spare. The messenger waited 14 to 74 days.

    python tests/test_119_fmisc_readings.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

import test_119_ntelling_words as NT  # noqa: E402
import test_military as TM  # noqa: E402
import test_threats as TT  # noqa: E402
from planner import Memory, plan  # noqa: E402
import planner_missions_way as WAY  # noqa: E402

ROW = {"forbid": True, "id": 19818, "name": "Azstrog, Rutherer", "outside": True, "race": "RUTHERER", "trap": True, "x": 116, "y": 149, "z": 171}


def prisoners(rows, **more):
    s = TT.fort({"prisoners": {"caged": len(rows), "in_traps": len(rows), "cage_rooms": 1, "list": rows}})
    s.update(more)
    return [x.action for x in TT.acts(plan(s, Memory())[0], "prisoners")]


@test("a full cage forbidden outside, a cage room inside: let go; not under an alarm, not one already let go or carried")
def _():
    assert prisoners([ROW]) == [{"type": "prisoner_room", "let_in": True}]
    assert prisoners([ROW], civ_alert=True) == []
    assert prisoners([{**ROW, "forbid": None}]) == [] and prisoners([{**ROW, "in_job": True}]) == []
    assert prisoners([{**ROW, "outside": None}]) == []
    import overseer
    assert "full cages" in overseer.short({"type": "prisoner_room", "let_in": True})


@test("lua: cages_in lets go what is caged, hostile, forbidden and outside, and nothing else")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-threats-actions.lua").read_text(encoding="utf-8")
    body = src[src.index("CAGES_IN_MAX"):src.index("local function burrow_named")]
    r = LuaRuntime(unpack_returned_tuples=True).execute("""local body = ...
        local units = {}
        local function add(id, x, flags, more)
            local u = {id = id, flags1 = {caged = true}, invader = true, cage = {id = id + 100, flags = flags, x = x}}
            for k, v in pairs(more or {}) do u[k] = v end
            units[#units + 1] = u
            return u
        end
        local a = add(1, 5, {forbid = true})
        local inside = add(2, -5, {forbid = true})
        local ours = add(3, 5, {forbid = true}, {citizen = true})
        local free = add(4, 5, {})
        local carried = add(5, 5, {forbid = true, in_job = true})
        local wild = add(6, 5, {forbid = true}, {invader = false})
        local env = setmetatable({report_units = function() return units end, outside_at = function(x) return x > 0 end,
            dfhack = {units = {isActive = function() return true end, isDead = function() return false end,
                               isCitizen = function(u) return u.citizen == true end, isInvader = function(u) return u.invader end,
                               isDanger = function() return false end, getContainer = function(u) return u.cage end},
                      items = {getPosition = function(c) return c.x, 0, 0 end}}}, {__index = _G})
        assert(load(body, 'cages', 't', env))()
        local dry = env.cages_in(true)
        assert(dry.n == 1 and a.cage.flags.forbid, 'a dry run changes nothing')
        local r = env.cages_in(false)
        assert(r.ok and r.n == 1 and r.cages[1].unit == 1 and a.cage.flags.forbid == false, 'let go')
        for _, u in ipairs({inside, ours, carried, wild}) do assert(u.cage.flags.forbid, u.id) end
        assert(env.cages_in(false).rejected, 'nothing more')
        return 'ok'""", body)
    assert r == "ok"


@test("lua: the action asks for it by let_in, and for the room without")
def _():
    src = (ROOT / "lua" / "ai-bridge-actions-works.lua").read_text(encoding="utf-8")
    part = src[src.index("function act_prisoner_room"):src.index("function act_moon_cell")]
    assert "a.let_in then return reqscript('ai-threats').cages_in(" in part and ".prisoner_room(a.dry_run" in part
    hub = (ROOT / "lua" / "ai-threats.lua").read_text(encoding="utf-8")
    line = next(x for x in hub.splitlines() if x.startswith("PART_LOCALS ="))
    assert "outside_at = outside_at" in line and "report_units = report_units" in line


HELMS = """local env, eq, sq, alert, helm_metal, vec_of = ...
    -- 61 the cap on soldier 200's head (iron), 62 a cap near, 63 a helm farther off
    local function piece(id, level, metal)
        local it = {id = id, flags = {}, subtype = {armorlevel = level}, metal = metal}
        function it:getSubtype() return level end
        function it:getType() return 'HELM' end
        function it:getMaterial() return 0 end
        function it:getMaterialIndex() return 0 end
        return it
    end
    local where = {[61] = 0, [62] = 1, [63] = 9}
    local old = env.dfhack.items.getPosition
    env.dfhack.items.getPosition = function(it) if where[it.id] then return where[it.id], 0, 0 end return old(it) end
    local cap, near, helm = piece(61, 0, 'IRON'), piece(62, 0, 'IRON'), piece(63, 1, helm_metal)
    local all = env.df.global.world.items.other
    for i, it in ipairs({cap, near, helm}) do all.HELM[i - 1] = it end
    env.df.item = {find = function(id) return ({[61] = cap, [62] = near, [63] = helm})[id] end}
    env.df.item_type.HELM = 'HELM'
    env.df.global.plotinfo.alerts = {civ_alert_idx = alert}
    local g = env.reqscript('ai-military-gear')
    g.metal_token = function(it) return it.metal end
    for p = 0, 1 do
        local v = sq.positions[p].equipment.uniform[1]
        v[0] = {item_type = 0, item_subtype = -1, mattype = -1, matindex = -1, assigned = setmetatable({}, getmetatable(v))}
    end
    sq.positions[0].equipment.uniform[1][0].assigned:insert('#', 61)
    sq.positions[0].equipment.assigned_items:insert('#', 61)
    eq.items_assigned.HELM:insert('#', 61)
    eq.items_unassigned.HELM:insert('#', 62); eq.items_unassigned.HELM:insert('#', 63)
    sq.positions[1].occupant = -1"""


def helm_world(alert=0, metal="STEEL", second=False):
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, eq, sq = lua.execute(TM.KIT_FAKE, TM.module_src("ai-military.lua"))
    env.gear_mode = lua.eval("function() return true end")
    lua.execute(HELMS, env, eq, sq, alert, metal)
    if second:
        sq.positions[1].occupant = 201
    n = lua.eval("function(v) return #v end")
    head = lambda p: [sq.positions[p].equipment.uniform[1][0].assigned[i] for i in range(n(sq.positions[p].equipment.uniform[1][0].assigned))]
    seq = lambda v: sorted(v[i] for i in range(n(v)))
    return env, eq, sq, head, seq


@test("lua kit: the metal cap DF gave him is changed for a spare helm; not for a worse metal, not under the alarm")
def _():
    need_lua()
    env, eq, sq, head, seq = helm_world()
    env.assign_kit(True, 50)
    assert head(0) == [61], "a dry run changes nothing"
    r = env.assign_kit(False, 20)
    assert head(0) == [63] and r.by.helm == 1, (head(0), dict(r.by))
    assert seq(eq.items_unassigned.HELM) == [61, 62] and seq(eq.items_assigned.HELM) == [63]
    assert 63 in seq(sq.positions[0].equipment.assigned_items) and 61 not in seq(sq.positions[0].equipment.assigned_items)
    env.assign_kit(False, 20)
    assert head(0) == [63], "once"
    for kw in ({"alert": 1}, {"metal": "COPPER"}):
        env, eq, sq, head, seq = helm_world(**kw)
        env.assign_kit(False, 20)
        assert head(0) == [61], kw


@test("lua kit: an empty head entry gets the helm farther off, not the cap beside him")
def _():
    need_lua()
    env, eq, sq, head, seq = helm_world(alert=1, second=True)
    env.assign_kit(False, 20)
    assert head(1) == [63], head(1)


@test("the messenger's row says whether DF has given him the mission; days 2 and 7 are told too")
def _():
    m = Memory()
    for d in (1, 2, 5, 7, 14):
        s = NT.monastery(70587 + d * NT.DAY, stale=False, send={"last": {"sent_ac": 941529}})
        s["missions"]["controllers"][0]["waiting"][0].update(acts=1, **({"ctl": 941529} if d > 7 else {}))
        WAY.note_departures(s, m)
    rows = [(e["days"], e.get("ctl"), e.get("acts")) for e in m.missions_seen["journal"] if e["event"] == "waits"]
    assert rows == [(2, None, 1), (7, None, 1), (14, 941529, 1)], rows


finish()
