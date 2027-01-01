-- ai-builder-live-rock: fresh tile reads for a staged landmark, just before its next marks.
-- A part of ai-builder, loaded by ai-builder.lua into its own environment.

PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-live-rock'] = '0.110.0'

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

local function touches_wagon(x, y, z, w, h)
    for yy = y, y + h - 1 do for xx = x, x + w - 1 do
        if wagon_way_at(xx, yy, z) then return true end
    end end
    return false
end

function live_rock_furniture(levels)
    local workshops = reqscript('ai-layouts').WORKSHOPS
    if type(workshops) ~= 'table' then return nil, 'the workshop keys are unavailable' end
    local WORKSHOP_KEYS = {}
    for _, key in pairs(workshops) do WORKSHOP_KEYS[key] = true end
    -- The claim can have changed since the last report or a save was read.
    pcall(function() reqscript('ai-wagon-way').forget() end)
    local plan, skipped = {}, 0
    for i, level in ipairs(levels) do
        local furniture = {}
        for _, c in ipairs(level.furnish) do
            local rim = WORKSHOP_KEYS[c.text] and 1 or 0
            if not touches_wagon(c.x - rim, c.y - rim, level.z, 1 + 2 * rim, 1 + 2 * rim) then
                furniture[#furniture + 1] = c
            elseif c.text == 's' then
                skipped = skipped + 1
            else
                return nil, 'the wagon way crosses the landmark\'s furniture'
            end
        end
        for _, c in ipairs(level.place) do
            local w, h = c.text:match('%((%d+)x(%d+)%)$')
            w, h = tonumber(w) or 1, tonumber(h) or 1
            if w < 1 or h < 1 or w > 64 or h > 64 then return nil, 'the landmark\'s stockpile size is invalid' end
            if touches_wagon(c.x, c.y, level.z, w, h) then
                return nil, 'the wagon way crosses the landmark\'s stockpile'
            end
        end
        plan[i] = furniture
    end
    return plan, nil, skipped
end
