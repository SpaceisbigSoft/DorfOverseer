"""Measure ghost-reader closures without changing the bridge's unit scan."""

import json

from bridge_behaviour import hub, lua, to_py
from harness import finish, test


def dead_report(on):
    bridge = hub()
    bridge.DEAD_GHOST_READER_ON = on
    distinct = lua().execute(r"""
local bridge = ...
local readers, units = {}, {}
local function unit(id, ghost, unread)
    local row = {id = id, race = 1, civ_id = 2, hist_figure_id = id + 10, ghost = ghost}
    units[id] = setmetatable(row, {__index = function(_, key)
        if key ~= 'flags3' then return nil end
        readers[debug.getinfo(2, 'f').func] = true
        if unread then error('flags unread') end
        return {ghostly = ghost}
    end})
end
unit(1, true, false)
for i = 2, 2001 do unit(i, false, false) end
unit(2002, false, true)
unit(2003, true, false)
local df, dfhack = bridge.df, bridge.dfhack
df.global.plotinfo.race_id, df.global.plotinfo.civ_id = 1, 2
df.global.world.units = {all = units}
df.global.world.items = {other = {SLAB = {}, CORPSE = {{unit_id = 1, race = 1, flags = {}}}}}
df.global.world.incidents = {all = {{type = 1, event_year = df.global.cur_year, victim = 1, death_cause = 2, criminal = -1}}}
df.incident_type, df.death_type = {Death = 1}, {[2] = 'OldAge'}
df.unit = {find = function(id) return units[id] end}
df.building_type = {Coffin = 1}
dfhack.units.isGhost = function(u) return u.ghost end
dfhack.units.getReadableName = function(u) return 'unit ' .. u.id end
dfhack.items = {getPosition = function() return nil end}
dfhack.df2utf = function(s) return s end
bridge.citizen_anchor = function() return nil end
bridge.report_buildings = function() return {} end
return function()
    local n = 0
    for _ in pairs(readers) do n = n + 1 end
    return n
end
""", bridge)
    report = json.dumps(to_py(bridge.get_dead()), sort_keys=True).encode()
    return report, distinct()


@test("the protected ghost reader reuses one function and leaves the dead report unchanged")
def _():
    before, old_readers = dead_report(False)
    after, new_readers = dead_report(True)
    assert before == after
    report = json.loads(after)
    assert report["ghost_names"] == ["unit 1", "unit 2003"]
    assert [row["body"] for row in report["ghost_list"]] == ["lying", "none"]
    assert report["deaths"]["by_cause"] == {"OldAge": 1}
    assert old_readers == 2003 and new_readers == 1, (old_readers, new_readers)


if __name__ == "__main__":
    finish()
