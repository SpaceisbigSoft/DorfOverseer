--@module = true
PART_VERSION = '0.110.0'

-- The room counts and dimensions are guesses for a small Hermit court.
CAPACITY = 6
local STEPS = {STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}

function layout(L, dig, add, finish)
    dig(L, 1, -1, 11, 3)       -- busy walk from the landing
    dig(L, 0, -1, 1, 1)
    dig(L, 0, 1, 1, 1)
    dig(L, 4, -2, 8, 1)
    dig(L, 4, 2, 8, 1)
    dig(L, 12, 0, 5, 2)       -- quiet shared annex walk
    local function bedroom(x, y, door_y, bed_y)
        dig(L, x, y, 2, 2)
        dig(L, x, door_y, 1, 1)
        add(L, 'build', x, door_y, 'd', 'Door')
        add(L, 'build', x + 1, bed_y, 'b', 'Bed')
        add(L, 'zone', x, y, 'b(2x2)')
    end
    for _, x in ipairs({2, 5}) do
        -- The two western doors open straight onto the busy walk.
        local edge = x == 2 and 2 or 3
        bedroom(x, -edge - 2, -edge, -edge - 2)
        bedroom(x, edge + 1, edge, edge + 2)
    end
    for _, x in ipairs({12, 15}) do bedroom(x, 3, 2, 4) end
    dig(L, 8, -6, 4, 4)        -- the nook, with a clear middle aisle
    for _, x in ipairs({8, 11}) do
        add(L, 'build', x, -6, 't', 'Table')
        add(L, 'build', x, -5, 'c', 'Chair')
    end
    add(L, 'zone', 8, -6, 'h(4x4)')
    add(L, 'place', 8, -4, 'f(1x2)')
    L.style.smooth = 0
    L.summary = {rooms = CAPACITY, room_size = 2, beds = CAPACITY, cottage_court = true,
                 cottages = 4, annex_beds = 2, tables = 2, chairs = 2, busy_width = 3, annex_width = 2}
    return finish(L)
end

local cursor

function forget() cursor = nil end

function row(data)
    for _, p in ipairs(data.list) do
        if p.cottage_court and p.phase ~= 'cancelled' then
            return {id = p.id, phase = p.phase, annex_beds = p.summary.annex_beds, area = p.area}
        end
    end
end

local function calm()
    local ok, idx = pcall(function() return df.global.plotinfo.alerts.civ_alert_idx end)
    return ok and (idx == nil or idx == 0)
end

local function dry(t)
    return t and not (t.hidden or t.liquid or t.aquifer or t.feature or t.warm or t.outside)
end

local function home(B, stair, z, groups)
    local t = B.tile_info(stair.x, stair.y, z)
    return dry(t) and STEPS[t.shape] and groups[B.walk_group(stair.x, stair.y, z)] == true
end

-- One fresh rock check per candidate, plus the ordinary Quickfort and stage checks at commit.
function site(B, layouts, L, params, data, stairs, reserved, ceil_z, began, dry_run)
    if not calm() then return nil, nil, 'the cottage court waits for the alarm to lift' end
    local quiet = {}
    for k, v in pairs(type(params.quiet) == 'table' and params.quiet or {}) do quiet[k] = v end
    quiet.on, quiet.bedless = true, false
    local Q = reqscript('ai-quiet')
    local ctx = B.quiet_context({kind = 'bedrooms', quiet = quiet}, data)
    if not ctx then return nil, nil, "could not read the court's quiet ground" end
    local cuts = {}
    for _, cut in ipairs(ctx.cuts) do
        if cut.why == 'ore still to be mined' then
            -- An ore body that has no dig yet keeps its own ground.
            reserved[#reserved + 1] = cut
        else
            cuts[#cuts + 1] = cut
        end
    end
    local groups, candidates, keys = B.citizen_groups(), {}, {}
    for _, stair in ipairs(stairs) do
        local z = stair.z_bottom - 1
        if z > 0 and (not ceil_z or z <= ceil_z) and home(B, stair, z + 1, groups) then
            candidates[#candidates + 1] = {stair = stair, z = z}
            keys[#keys + 1] = ('%d,%d,%d'):format(stair.x, stair.y, z)
        end
    end
    if #candidates == 0 then return nil, nil, 'no dry and reachable staircase for the cottage court' end
    local key = table.concat(keys, ';') .. ':' .. tostring(L.style.orient)
    local search = not dry_run and cursor and cursor.key == key and cursor or {key = key, index = 1}
    -- Only live searches keep the next candidate across bridge calls.
    local deadline = began + 0.6
    local initial_index = search.index
    while search.index <= #candidates * 4 do
        -- Preparation can consume the slice. Always try one candidate before yielding.
        if search.index > initial_index and os.clock() >= deadline then
            if dry_run then
                return nil, nil, 'the cottage court search exceeded its available time'
            end
            cursor = search
            return nil, nil, 'looking for a dry cottage court', true
        end
        local i = search.index - 1
        local c = candidates[i // 4 + 1]
        local layout = i % 4 == 0 and L or layouts.make('bedrooms', {
            cottage_court = true, style = {orient = (L.orient + i) % 4}})
        local st, z = c.stair, c.z
        B.CACHE = {}
        local called, area = pcall(function()
            local ok, _, box = B.check_site(layout, {}, st.x, st.y, z, reserved, {x = 0, y = 0})
            if ok and B.check_extension(st.x, st.y, z + 1, z, true, B.foot_steps(st)) then return box end
        end)
        B.CACHE = nil
        search.index = search.index + 1
        if called and area and Q.bed_count(ctx.beds, {area}) == 0 and Q.stirred(cuts, {area}) == 0 then
            if not dry_run then forget() end
            return {stair = st, z = z, anchor = {x = st.x, y = st.y}, extra = {}, area = area,
                    extend = true, corridor = 0, new_corridor = 0, doors = 'open'}, layout
        end
    end
    if not dry_run then forget() end
    return nil, nil, 'no dry, quiet ground clear of claims for the whole cottage court'
end

-- Read the full saved cut every time, including the dry annex and stairs.
function ready(B, p, data)
    if not calm() then return false end
    local Q = reqscript('ai-quiet')
    if Q.stirred(Q.project_cuts(data.list, p.id), {p.area}) > 0 then return false end
    local groups = B.citizen_groups()
    local stair, a = p.stair, p.anchor
    if not home(B, stair, p.z, groups) then return false end
    local group = B.walk_group(stair.x, stair.y, p.z)
    for _, c in ipairs(p.stairs) do
        if not home(B, {x = stair.x + (c.dx or 0), y = stair.y + (c.dy or 0)}, c.z, groups) then return false end
    end
    for x, col in pairs(B.layouts.tiles_from_dig(p.cells.dig)) do
        for y in pairs(col) do
            local px, py = a.x + x, a.y + y
            local t = B.tile_info(px, py, p.z)
            if not dry(t) or t.designated or t.shape ~= 'FLOOR' and not STEPS[t.shape]
                    or B.walk_group(px, py, p.z) ~= group then return false end
        end
    end
    return true
end
