"""Exercise the real military and gear-part ammo readers through report()."""

import json
from dataclasses import asdict

from harness import finish, need_lua, test


def ammo_replay(on, scenario, sources=None):
    from test_106_gear import NEW, run, state
    from test_h5_shelter_plan import py
    from test_r40_sections import fresh, load_set, military_srcs, new

    lua, make = fresh()
    base = make()
    srcs = dict(sources or military_srcs("new"), **{"ai-archers": new("ai-archers.lua")})
    req = load_set(lua, base, srcs)
    out = lua.execute(r"""
local base, M, G, U, A, on, scenario = ...
local df, dh = base.df, base.dfhack
local shots, reads, ranges, saves = {0, 0}, {items = 0, quivers = 0}, {0, 0}, {}
local ranged, inside = df.squad.find(2), false
local other = df.global.world.items.other
local bolt, quiver = other.AMMO[0], other.QUIVER[0]
df.unit.find(5).inventory:insert('#', {mode = 2, item = quiver})
local entry = ranged.ammo.ammunition[0]
entry.flags = {use_training = true, use_combat = false}
if scenario == 'mixed' then
    local category = df.uniform_category.weapon
    local melee = df.squad.find(1).positions[0].equipment.uniform[category][0]
    ranged.positions[0].equipment.uniform[category]:insert('#', melee)
elseif scenario == 'zero' then
    ranged.ammo.ammunition:erase(0)
elseif scenario == 'missing' then
    entry.assigned:insert('#', 909090)
end
local find, decode = df.item.find, dh.matinfo.decode
df.item.find = function(id)
    if inside then reads.items = reads.items + 1 end
    return (id == bolt.id and bolt) or find(id)
end
dh.matinfo.decode = function(it, ...)
    if inside and scenario == 'materials unread' and it == bolt then error('unreadable material', 0) end
    return decode(it, ...)
end
dh.items.getContainedItems = function(it)
    if inside then reads.quivers = reads.quivers + 1 end
    if inside and scenario == 'quiver unread' then error('unreadable contents', 0) end
    return it == quiver and {bolt} or {}
end
local ammo = G.squad_ammo
G.squad_ammo = function(sq)
    local id = sq.id
    shots[id] = shots[id] + 1
    if id == 2 and scenario == 'first throws' and shots[id] == 1 then error('first read failed', 0) end
    if id == 2 and scenario == 'false' then return false end
    inside = true
    local ok, result = pcall(ammo, sq)
    inside = false
    if not ok then error(result, 0) end
    return result
end
A.GAME.training = function() return {} end
A.GAME.skills = function() return {{rating = 1, ip = 5}} end
local row = A.row
A.row = function(sq)
    ranges[sq.id] = ranges[sq.id] + 1
    if scenario == 'range throws' then error('range unreadable', 0) end
    return row(sq)
end
local save = dh.persistent.saveSiteData
dh.persistent.saveSiteData = function(k, v)
    saves[#saves + 1] = {k, v}
    return save(k, v)
end
M.MILITARY_REPORT_REUSE_AMMO_ON = on
U.report_begin()
local report = M.report(tostring)
U.report_end()
return {report = report, shots = shots, reads = reads, ranges = ranges, saves = saves}
""", base, req("ai-military"), req("ai-military-gear"), req("ai-util"), req("ai-archers"), on, scenario)
    out = py(out)
    s = state("C 254-winter")
    s["military"] = out["report"]
    proposals, notes = run(s, NEW)
    out["choices"] = [asdict(p) for p in proposals], notes
    return out


@test("the real ranged ammo reader does its item and quiver reads once per report")
def _():
    need_lua()
    before, after = ammo_replay(False, "mixed"), ammo_replay(True, "mixed")
    assert before.pop("shots") == [2, 2]
    assert after.pop("shots") == [1, 1]
    assert before.pop("reads") == {"items": 6, "quivers": 2}
    assert after.pop("reads") == {"items": 3, "quivers": 1}
    assert json.dumps(before, sort_keys=True) == json.dumps(after, sort_keys=True)
    melee, ranged = after["report"]["squads"]
    assert "ammo" not in melee and "range" not in melee
    assert ranged["ammo"]["units"] == ranged["ammo"]["train_metal"] == ranged["ammo"]["lent"] == 3
    assert ranged["range"]["stocked"] == 1 and after["ranges"] == [0, 1]


@test("ammo reuse preserves partial fields, ranged zero specs and protected retry behavior")
def _():
    need_lua()
    rows = {}
    for scenario in ("zero", "missing", "materials unread", "quiver unread", "first throws", "range throws", "false"):
        before, after = ammo_replay(False, scenario), ammo_replay(True, scenario)
        assert before.pop("shots") == [2, 2]
        assert after.pop("shots") == [1, 2 if scenario == "first throws" else 1]
        before.pop("reads")
        after.pop("reads")
        assert json.dumps(before, sort_keys=True) == json.dumps(after, sort_keys=True), scenario
        rows[scenario] = after["report"]["squads"][1]
    assert rows["zero"]["ammo"]["specs"] == 0 and rows["zero"]["range"]["men"] == 1
    assert rows["missing"]["ammo"]["assigned"] == 2 and rows["missing"]["ammo"]["units"] == 3
    assert "train_metal" not in rows["materials unread"]["ammo"] and "lent" not in rows["materials unread"]["ammo"]
    assert rows["quiver unread"]["ammo"]["train_metal"] == 3 and "lent" not in rows["quiver unread"]["ammo"]
    assert "ammo" not in rows["first throws"] and rows["first throws"]["range"]["stocked"] == 1
    assert rows["range throws"]["ammo"]["units"] == 3 and "range" not in rows["range throws"]
    assert "ammo" not in rows["false"] and "range" not in rows["false"]


if __name__ == "__main__":
    finish()
