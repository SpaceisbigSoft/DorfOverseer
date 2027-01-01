-- Read-only observations to check an infant's live carrying relation in DF 53.17.
local json = require('json')
VERSION_MARK = '0.110.0'
local out = {probe = 'infant-carriers', script_version = VERSION_MARK, read_only = true, infants = {}}
if not dfhack.isMapLoaded() then
    out.error = 'no fortress map is loaded'
    print(json.encode(out))
    return
end

local function read(fn)
    local ok, value = pcall(fn)
    if ok then return value end
end

local function position(u)
    return {x = u.pos.x, y = u.pos.y, z = u.pos.z}
end

local function linked_unit(id)
    if type(id) ~= 'number' or id < 0 then return nil end
    local u = df.unit.find(id)
    if not u then return nil end
    return {id = u.id, pos = position(u), squad = read(function() return u.military.squad_id end)}
end

out.year, out.tick = df.global.cur_year, df.global.cur_year_tick
for _, u in ipairs(dfhack.units.getCitizens(true)) do
    if read(function() return dfhack.units.isBaby(u) end) then
        local mother = read(function() return u.relationship_ids.Mother end)
        local mount = read(function() return u.relationship_ids[df.unit_relationship_type.RiderMount] end)
        table.insert(out.infants, {id = u.id, pos = position(u), mother = mother, rider_mount = mount,
                                  mother_unit = linked_unit(mother), mount_unit = linked_unit(mount)})
    end
end
table.sort(out.infants, function(a, b) return a.id < b.id end)
print(json.encode(out))
