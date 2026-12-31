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

local function bed_at(x, y, z)
    local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
    return b and b:getType() == df.building_type.Bed and b:getBuildStage() == b:getMaxBuildStage()
end

function report()
    local data = reqscript('ai-builder').load_projects()
    local out = {built = 0, underway = 0, planned_cells = 0, built_beds = 0}
    for _, p in ipairs(data.list or {}) do
        local summary = type(p.summary) == 'table' and p.summary or {}
        if p.kind == 'jail' and p.phase ~= 'cancelled' and summary.pantry == true then
            if p.phase == 'done' then out.built = out.built + 1 else out.underway = out.underway + 1 end
            out.planned_cells = out.planned_cells + (math.tointeger(summary.cells) or 0)
            if p.anchor and p.cells then
                for _, c in ipairs(p.cells.build or {}) do
                    if c.text == 'b' then
                        local ok, stood = pcall(bed_at, p.anchor.x + c.x, p.anchor.y + c.y, p.z)
                        if ok and stood then out.built_beds = out.built_beds + 1 end
                    end
                end
            end
        end
    end
    if out.built + out.underway > 0 then return out end
end
