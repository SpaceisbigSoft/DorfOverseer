-- Fresh tile reads for a staged landmark, just before its next marks.
PART_VERSIONS['ai-builder-live-rock'] = '0.110.0'

local function hazard(t, own)
    if not t or not t.shape then return 'a tile could not be read' end
    if t.aquifer then return 'an aquifer' end
    if t.liquid then return t.magma and 'magma' or 'water' end
    if t.warm then return 'warm rock' end
    if (t.feature or t.feature_global or t.feature_local) and (own or t.shape ~= 'WALL') then return 'a cavern or special feature' end
end

function live_rock_fault(cells, z, ax, ay, shape)
    -- Cache only within this check. A known search or a dry run may be older than this cut.
    local read = {}
    local function at(x, y, level)
        local key = x .. ',' .. y .. ',' .. level
        if read[key] == nil then
            local ok, t = pcall(tile_info, x, y, level)
            read[key] = ok and t or false
        end
        return read[key]
    end
    for _, c in ipairs(cells) do
        local x, y = c.x + ax, c.y + ay
        local t = at(x, y, z)
        local why = hazard(t, true)
        if not why and t.shape ~= shape then why = 'the expected ' .. shape:lower() .. ' changed' end
        if not why and (t.building or t.designated) then why = 'there is a building or other dig mark' end
        if not why then
            for dy = -1, 1 do for dx = -1, 1 do
                if dx ~= 0 or dy ~= 0 then why = why or hazard(at(x + dx, y + dy, z), false) end
            end end
            why = why or hazard(at(x, y, z + 1), false) or hazard(at(x, y, z - 1), false)
        end
        if why then return ('live rock at x%d y%d z%d: %s'):format(x, y, z, why) end
    end
end
