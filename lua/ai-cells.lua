--@ module = true
-- Furnish single-door jail cells and an accessible supply room on their hall.
VERSION_MARK = '0.110.0'

function furnish(L, rooms, corners, add)
    local pantry = rooms[1]
    add(L, 'build', pantry.door.x, pantry.door.y, 'd', 'Door')
    add(L, 'place', pantry.x, pantry.y, 'f(3x2)')
    for i = 2, #rooms do
        local cell = rooms[i]
        local far_y = corners(cell)
        add(L, 'build', cell.door.x, cell.door.y, 'd', 'Door')
        add(L, 'build', cell.x, far_y, 'b', 'Bed')
        add(L, 'build', cell.x + 1, far_y, 'v', 'Chain')
        add(L, 'zone', cell.x, cell.y, 'j(3x3)')
    end
    local count = #rooms - 1
    L.summary = {cells = count, restraints = count, beds = count, pantry = true}
end

local function built(b)
    return b:getBuildStage() == b:getMaxBuildStage()
end

local function bed_at(p, cell)
    local b = dfhack.buildings.findAtTile(xyz2pos(p.anchor.x + cell.x, p.anchor.y + cell.y, p.z))
    if b and b:getType() == df.building_type.Bed and built(b) then return b.id end
end

local function dungeon_beds(seen)
    local other = df.global.world.buildings.other
    local zones = other.ZONE_DUNGEON or {}
    if #zones == 0 then return 0 end
    local beds_on = {}
    for _, zone in ipairs(zones) do beds_on[zone.z] = {} end
    for _, b in ipairs(other.BED or {}) do
        local beds = beds_on[b.z]
        if beds and not seen[b.id] and built(b) then
            beds[#beds + 1] = b
        end
    end
    local count = 0
    for _, zone in ipairs(zones) do
        for _, b in ipairs(beds_on[zone.z]) do
            if not seen[b.id] and dfhack.buildings.containsTile(zone, b.centerx, b.centery) then
                seen[b.id] = true
                count = count + 1
            end
        end
    end
    return count
end

function report()
    local data = reqscript('ai-builder').projects_read_only()
    local out = {built = 0, underway = 0, planned_cells = 0, built_beds = 0}
    local seen = {}
    for _, p in ipairs(data.list or {}) do
        local summary = type(p.summary) == 'table' and p.summary or {}
        if p.kind == 'jail' and p.phase ~= 'cancelled' and summary.pantry == true then
            if p.phase == 'done' then out.built = out.built + 1 else out.underway = out.underway + 1 end
            out.planned_cells = out.planned_cells + (math.tointeger(summary.cells) or 0)
            if p.anchor and p.cells then
                for _, c in ipairs(p.cells.build or {}) do
                    if c.text == 'b' then
                        local ok, id = pcall(bed_at, p, c)
                        if ok and id and not seen[id] then
                            seen[id] = true
                            out.built_beds = out.built_beds + 1
                        end
                    end
                end
            end
        end
    end
    local ok, archived = pcall(dungeon_beds, seen)
    if ok then out.built_beds = out.built_beds + archived end
    if out.built + out.underway + out.built_beds > 0 then return out end
end
