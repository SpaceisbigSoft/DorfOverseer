"""Count the target gear inventory passes through the real military report."""

import json
from dataclasses import asdict

from harness import finish, need_lua, test


def gear_replay(on, mode, civilian, sources=None):
    from test_106_gear import NEW, run, state
    from test_h5_shelter_plan import py
    from test_r40_sections import fresh, load_set, military_srcs

    lua, make = fresh()
    base = make()
    req = load_set(lua, base, sources or military_srcs("new"))
    m, g, u = req("ai-military"), req("ai-military-gear"), req("ai-util")
    capture = lua.execute(r"""
local base, M, G, U, on, mode, civilian = ...
local df, dh = base.df, base.dfhack
local T = df.item_type
df.global.plotinfo.alerts.civ_alert_idx = 0
df.inv_item_role_type[10] = 'Strapped'
M.set_gear_mode(mode)
G.GEAR_SINGLE_INVENTORY_WALK_ON = on
local sq = df.squad.find(2)
if civilian then
    sq.cur_routine_idx = 1
    sq.schedule = {routine = {[1] = {month = {[0] = {uniform_mode = 'Civilian'}}}}}
end
local crossbow = 'ITEM_WEAPON_CROSSBOW'
local function grant(unit, role, subtype)
    local it = {mat = 'IRON', flags = {in_inventory = true}, getType = function() return T.WEAPON end}
    if subtype then it.subtype = {id = subtype, ranged_ammo = subtype == crossbow and 'BOLT' or nil} end
    unit.inventory:insert('#', {item = it, mode = role})
end
local a, b, c = df.unit.find(3), df.unit.find(4), df.unit.find(5)
grant(a, 1, crossbow)
grant(a, 1, crossbow)
grant(a, 10, crossbow)
grant(a, 0, crossbow)
grant(a, 1, nil)
grant(b, 10, 'ITEM_WEAPON_PICK')
grant(b, 10, 'ITEM_WEAPON_AXE_TRAINING')
grant(c, 1, crossbow)
local inventory = {[a.inventory] = 1, [b.inventory] = 2, [c.inventory] = 3}
local ip, counts, saves = G.ipairs, {0, 0, 0}, {}
local body
for i = 1, 10 do
    local name, fn = debug.getupvalue(G.gear_report, i)
    if name == 'gear_report_body' then body = fn; break end
end
assert(body)
G.ipairs = function(items)
    local id = inventory[items]
    if id and debug.getinfo(2, 'f').func == body then counts[id] = counts[id] + 1 end
    return ip(items)
end
local save = dh.persistent.saveSiteData
dh.persistent.saveSiteData = function(key, value)
    saves[#saves + 1] = {key, value}
    return save(key, value)
end
local function report()
    U.report_begin()
    local r = M.report(tostring)
    U.report_end()
    return r
end
M.gear_touched('assign_weapons')
local first = report()
local miss = {table.unpack(counts)}
local second = report()
return {first = first, second = second, cache = first.gear == second.gear,
        miss = miss, hit = counts, saves = saves}
""", base, m, g, u, on, mode, civilian)
    result = py(capture)
    for label in ("first", "second"):
        report = result[label]
        assert "error" not in report["gear"], report["gear"]
        s = state("C 254-winter")
        s["military"] = report
        proposals, notes = run(s, NEW)
        result[label + "_plan"] = ([asdict(p) for p in proposals], notes)
    return result


@test("a gear-cache miss walks each inventory once while a hit skips the gear count")
def _():
    need_lua()
    for mode in (False, True):
        for civilian in (False, True):
            off = gear_replay(False, mode, civilian)
            on = gear_replay(True, mode, civilian)
            assert off.pop("miss") == off.pop("hit") == [2, 2, 2]
            assert on.pop("miss") == on.pop("hit") == [1, 1, 1]
            assert json.dumps(off, sort_keys=True) == json.dumps(on, sort_keys=True)
            assert on["cache"] and on["first"] == on["second"]
            row = on["first"]["gear"]
            assert row["held"]["ranged_armed"] == (4 if mode else 3)
            assert row["ranged_armed"] == (3 if mode or civilian else 2)
            assert row["held"]["armed"] == 2 and row["bare_heads"]["n"] == 3


if __name__ == "__main__":
    finish()
