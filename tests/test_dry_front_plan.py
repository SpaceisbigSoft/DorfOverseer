"""Snapshot proofs for the dry-front plan, without a running game."""
from pathlib import Path

from harness import finish, need_lua, test

need_lua()
from lupa.lua53 import LuaRuntime


MODULE = Path(__file__).resolve().parents[1] / "lua" / "ai-dry-front-plan.lua"
LUA = LuaRuntime(unpack_returned_tuples=True)
FIXTURE = r"""
local source, change = ...
local plan = setmetatable({}, {__index = _G})
assert(load(source, 'dry-front plan', 't', plan))()
local function p(x, y, z) return {x = x, y = y, z = z or 10} end
local function key(x, y, z) return x .. ',' .. y .. ',' .. z end
local function pk(t) return key(t.x, t.y, t.z) end
local front = {x = 20, y = 20, z = 10, dx = 1, dy = 0, standing = true,
    arms = {{p(20, 18), p(20, 17), p(20, 16)}, {p(20, 24), p(20, 22), p(20, 23)}}}
local function tile(x, y, z)
    local t = {shape = 'FLOOR', material = 'STONE', outside = z >= 10, hidden = false,
        liquid = false, aquifer = false, feature = false, bridge = false, building = false, designated = false}
    for name, value in pairs(change.tiles[key(x, y, z)] or {}) do t[name] = value end
    return t
end
local function read(x, y, z)
    local t = tile(x, y, z)
    if not (change.tiles[key(x, y, z)] or {}).shape then
        if z == 11 then t.shape, t.material = 'EMPTY', 'AIR' end
        if z < 10 then t.shape = 'WALL' end
        if z == 10 and x == 20 and math.abs(y - 20) >= 2 and math.abs(y - 20) <= 4 then
            t.shape, t.material = 'WALL', 'CONSTRUCTION'
        end
    end
    return t
end
local inside, hatch, outside = p(20, 20, 9), p(20, 20), p(26, 20)
local pocket, sole = pk(p(22, 18)), pk(p(23, 18))
local court, down, tunnel = p(24, 18), p(25, 18), p(25, 18, 9)
local closed_court = {[pk(court)] = {down}, [pk(down)] = {court, tunnel}, [pk(tunnel)] = {down}}
local function links(c, cuts, mode, reverse)
    if change.incomplete then return nil, false end
    local out, k = {}, pk(c)
    local sealed_court = mode == 'closed' and change.courtyard
    if sealed_court and closed_court[k] then return closed_court[k], true end
    local function add(q)
        local nk = pk(q)
        if sealed_court and closed_court[nk] then return end
        if change.break_bypass and k == pk(p(21, 15)) and nk == pk(p(22, 15)) then return end
        if change.pocket and ((k == pocket and nk ~= sole) or (nk == pocket and k ~= sole)) then return end
        if reverse and change.one_way and k == pk(outside) then return end
        if reverse and change.one_way and k == pk(inside) then return end
        if not cuts[nk] then out[#out + 1] = q end
    end
    if mode == 'closed' and change.lower_link and c.z == 9 and cuts[key(c.x, c.y, 10)] then
        add(p(c.x + 1, c.y, 9))
    end
    if mode == 'closed' and (sealed_court or change.landing) and k == pk(p(23, 18, 9)) and cuts[key(c.x, c.y, 10)] then
        return {court}, true
    end
    if k == pk(inside) and mode == 'live' then add(hatch) end
    if c.z ~= 10 or cuts[k] or (read(c.x, c.y, c.z).shape ~= 'FLOOR' and k ~= pk(hatch)) then return out, true end
    if k == pk(hatch) and mode == 'live' then add(inside) end
    for dx = -1, 1 do for dy = -1, 1 do
        local nx, ny = c.x + dx, c.y + dy
        if (dx ~= 0 or dy ~= 0) and nx >= 20 and nx <= 26 and ny >= 13 and ny <= 27
                and (read(nx, ny, 10).shape == 'FLOOR' or key(nx, ny, 10) == pk(hatch)) then
            add(p(nx, ny))
        end
    end end
    return out, true
end
local snapshot = {
    tile = read, claim = function(x, y, z) return change.claims[key(x, y, z)] or false end,
    links = links, inside = {inside}, outside = {outside}, occupied_beds = change.beds or {},
    walk_limit = change.walk_limit, done = change.done,
}
return plan, front, snapshot
"""


def fixture(**change):
    def as_lua(value):
        if isinstance(value, dict):
            return LUA.table_from({k: as_lua(v) for k, v in value.items()})
        if isinstance(value, list):
            return LUA.table_from([as_lua(v) for v in value])
        return value

    settings = {"tiles": {}, "claims": {}, **change}
    settings["tiles"] = {"20,20,9": {"shape": "STAIR_UP"}, "20,20,10": {"shape": "STAIR_DOWN"}, **settings["tiles"]}
    return LUA.execute(FIXTURE, MODULE.read_text(encoding="utf-8"), as_lua(settings))


def cells(points):
    return [(p.x, p.y, p.z) for p in points.values()]


def rejected(fragment, **change):
    planner, front, snapshot = fixture(**change)
    plan, reason = planner.plan(front, snapshot)
    assert plan is None and fragment in reason, reason


@test("exact ordered apron, symmetric ditch returns and uncut gate approach and bypasses")
def _():
    planner, front, snapshot = fixture()
    plan, reason = planner.plan(front, snapshot)
    assert plan is not None and reason is None, reason
    assert cells(plan.pave) == [(x, y, 10) for y in (18, 17, 16, 22, 23, 24) for x in (21, 22)]
    assert cells(plan.cut) == [(23, 18, 10), (23, 17, 10), (23, 16, 10), (24, 16, 10),
                               (23, 22, 10), (23, 23, 10), (23, 24, 10), (24, 24, 10)]
    work = set(cells(plan.work))
    assert all((x, y, 10) not in work for x in range(21, 26) for y in (19, 20, 21))
    for index, lanes in enumerate(((15, 14, 13), (25, 26, 27)), start=1):
        bypass = cells(plan.bypasses[index])
        assert bypass == [(x, y, 10) for y in lanes for x in range(21, 26)] and not work.intersection(bypass)
    assert [job.kind for job in plan.jobs.values()] == ["pave"] * 12 + ["cut"] * 8
    assert planner.validate_stage(plan, snapshot, 12)[0] is True


@test("a cut prefix that takes the sole exit and an incomplete or capped walk refuse")
def _():
    planner, front, normal = fixture()
    plan, _ = planner.plan(front, normal)
    _, _, pocket = fixture(pocket=True)
    assert planner.validate_stage(plan, pocket, 12)[0] is True
    ok, reason = planner.validate_stage(plan, pocket, 13)
    assert ok is None and "exit" in reason, reason
    rejected("incomplete", incomplete=True)
    rejected("capped", walk_limit=3)
    rejected("return", one_way=True)
    rejected("bypass has lost a walk link", break_bypass=True)


@test("bridges are air for support and soil, liquid and aquifers never form the ditch bottom")
def _():
    rejected("support", tiles={"22,18,9": {"bridge": True}})
    rejected("bare rock", tiles={"23,18,9": {"material": "SOIL"}})
    rejected("water", tiles={"23,18,9": {"liquid": True}})
    rejected("aquifer", tiles={"23,18,8": {"aquifer": True}})


@test("a lower-layer claim, occupied bed, underground room or tunnel blocks a cut")
def _():
    rejected("deck", claims={"23,18,8": "firing deck"})
    rejected("occupied bed", beds=[{"x": 23, "y": 18, "z": 8}])
    rejected("bare rock", tiles={"23,18,9": {"shape": "FLOOR", "interior": True}})
    rejected("solid rock", tiles={"23,18,8": {"shape": "FLOOR", "tunnel": True}})
    rejected("new outside", lower_link=True, tiles={"24,18,9": {"shape": "FLOOR", "tunnel": True},
                                                   "24,18,10": {"shape": "EMPTY"}})


@test("outside-flagged courtyard may conceal a tunnel when a cut gives it a new connection")
def _():
    rejected("existing closed-gate outside route", courtyard=True,
             tiles={"25,18,10": {"shape": "STAIR_DOWN"}, "25,18,9": {"shape": "STAIR_UP", "tunnel": True}})
    planner, front, snapshot = fixture(landing=True)
    plan, reason = planner.plan(front, snapshot)
    assert plan is not None, reason


@test("resume verifies live owned paving, the completed cut and its dry base before another prefix")
def _():
    planner, front, snapshot = fixture()
    plan, _ = planner.plan(front, snapshot)
    tiles = {f"{x},{y},{z}": {"material": "CONSTRUCTION", "stone_paving": True} for x, y, z in cells(plan.pave)}
    tiles["23,18,10"] = {"shape": "RAMP_TOP"}
    tiles["23,18,9"] = {"shape": "RAMP"}
    _, _, resume = fixture(done=13, tiles=tiles)
    assert planner.validate_stage(plan, resume, 13)[0] is True
    assert planner.validate_stage(plan, resume, 14)[0] is True
    _, _, wet = fixture(done=13, tiles={**tiles, "23,18,8": {"liquid": True}})
    ok, reason = planner.validate_stage(plan, wet, 14)
    assert ok is None and "water" in reason, reason


@test("the independent apron keeps the exit lanes and does not reserve or prove a ditch")
def _():
    planner, front, snapshot = fixture(tiles={"23,18,9": {"liquid": True}})
    apron, reason = planner.plan_apron(front, snapshot)
    assert apron is not None and reason is None, reason
    assert len(apron.pave) == 12 and len(apron.jobs) == 12 and not len(apron.cut)
    assert len(apron.approach) == 15 and all(len(apron.bypasses[i]) == 15 for i in (1, 2))
    assert (23, 18, 9) not in cells(apron.footprint)
    assert planner.validate_apron(apron, snapshot)[0] is True
    assert planner.plan(front, snapshot)[0] is None


if __name__ == "__main__":
    finish()
