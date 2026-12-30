-- Add a dry overflow to a newly planned cistern.
--@ module = true
VERSION_MARK = '0.110.0'

local FLOOR = {FLOOR = true, PEBBLES = true, BOULDER = true, RAMP = true}
local FALL = {EMPTY = true, RAMP_TOP = true}

local function rock(t)
    return t and t.shape == 'WALL' and (t.material == 'STONE' or t.material == 'MINERAL')
        and not (t.liquid or t.aquifer or t.warm or t.feature or t.building or t.designated)
end

function dug(t, cell)
    local shapes = cell.shape == 'fall' and FALL or FLOOR
    return t and shapes[t.shape] == true and not (t.aquifer or t.building)
end

function urgent(B)
    local ok, need = pcall(function()
        local citizens = dfhack.units.getCitizens(true)
        local want = #citizens * 5
        for _, u in ipairs(citizens) do
            if u.counters2.thirst_timer > 50000 then return true end
        end
        if want == 0 then return false end
        local drink = 0
        for _, item in ipairs(df.global.world.items.other.DRINK) do
            if not B.item_held(item) then drink = drink + item:getStackSize() end
            if drink >= want then return false end
        end
        return true
    end)
    return not ok or need
end

local function levels(p)
    local out, count = {}, 0
    local function add(x, y, z)
        if not out[z] then out[z] = {} end
        local layer = out[z]
        for _, cell in ipairs(layer) do
            if cell.x == x and cell.y == y then return end
        end
        layer[#layer + 1] = {x = x, y = y}
        count = count + 1
    end
    local c = p.cistern
    local zi = p.intake_z or c.z
    for y = c.y1, c.y2 do
        for x = c.x1, c.x2 do add(x, y, c.z) end
    end
    for _, cell in ipairs(p.tunnel_path) do add(cell.x, cell.y, zi) end
    if p.shaft then
        for z = c.z, zi do add(p.shaft.x, p.shaft.y, z) end
    end
    add(p.well.x, p.well.y, p.well.z)
    return out, count
end

function plan(B, p)
    local z = p.cistern.z
    local zi = p.intake_z or z
    local water = reqscript('ai-water-safe-works').body({x = p.water.x, y = p.water.y, z = zi})
    if water.tiles == 0 then return nil, 'there is no water to measure beside the plug' end
    local footprint, cells = levels(p)
    -- A full room and intake is a guess for one controlled release from flowing water.
    -- Leave enough of a finite source at its lowest useful depth for the room and drain.
    local mass = 7 * cells
    if not water.endless then
        local reserve = B.CISTERN_LEVEL_MIN * (water.tiles + cells + 13)  -- the outlet and up to 12 drain tiles
        mass = math.min(mass, water.units - reserve)
    end
    if mass <= 0 then return nil, 'keep the available water for the cistern' end
    local groups = B.citizen_groups()
    local started = os.clock()
    local function look(x, y, h)
        if os.clock() - started > 0.25 then error('the drain site took too long to read') end  -- a guess for the map read
        local t = B.tile_info(x, y, h)
        if not t then return 'bad' end
        if t.liquid then return 'water' end
        if t.aquifer or t.building or t.warm or tostring(t.shape):find('^STAIR') then return 'bad' end
        if rock(t) then return 'rock' end
        if t.shape == 'WALL' then return 'bad' end
        return groups[B.walk_group(x, y, h)] and 'fort' or 'open'
    end
    return reqscript('ai-water-drain').plan{
        levels = footprint, height = z, source_z = water.top, fort_floor = p.well.z,
        mass = mass, look = look, seed = p.well.x + p.well.y,
    }
end

-- Mark only dry rock, then use the waterworks' bounded dig-now call. The plug
-- keeps miners out of the disconnected basin while it and the drain are cut.
function cut(B, cell)
    local W = reqscript('ai-waterworks')
    local x, y, z = cell.x, cell.y, cell.z
    local text = cell.shape == 'fall' and 'h' or 'd'
    local ok = pcall(function()
        if B.designate({{x = x, y = y, text = text}}, z, 'dig') then W.dig_now(x, y, z) end
    end)
    if ok and dug(B.tile_info(x, y, z), cell) then
        if B.forbid_items_on then B.forbid_items_on({cell}, z) end
        return true
    end
    pcall(W.undesignate, {cell})
    pcall(W.cancel_dig_jobs, {cell})
    return false
end

function approve(p, design)
    return reqscript('ai-water-safe-works').preview_drain(p, design)
end

function prepare(B, p, state)
    if urgent(B) then
        state.state = 'deferred'
        return
    end
    local ok, design, why = pcall(plan, B, p)
    if not ok then
        state.state, state.why = 'unavailable', 'the drain site could not be read'
        return
    end
    state.design, state.why = design, why
    state.state = design and 'planned' or 'unavailable'
end

-- Return a word while the cistern should wait. Keep the finished design in
-- the plan only after the real tiles, including the mouth, are open.
function step(B, p, state, dry)
    if state.state ~= 'planned' and state.state ~= 'deferred' and state.state ~= 'pending' then return end
    if urgent(B) then
        if not dry then state.state = 'deferred' end
        return
    end
    if dry then return 'the cistern would check its dry overflow' end
    if not state.design then prepare(B, p, state) end
    if not state.design then return end
    state.state = 'planned'

    local design = state.design
    local to_cut = {}
    for _, part in ipairs({design.basin, design.drain, design.plugs}) do
        for _, cell in ipairs(part) do
            local t = B.tile_info(cell.x, cell.y, cell.z)
            if not dug(t, cell) then
                if not rock(t) or B.dig_check_tiles({cell}, cell.z) then
                    state.state, state.why = 'unavailable', 'the ground changed before the drain could be cut'
                    return
                end
                to_cut[#to_cut + 1] = {cell = cell, plug = part == design.plugs}
            end
        end
    end

    local started = os.clock()
    for _, cut_ in ipairs(to_cut) do
        if os.clock() - started >= 0.2 then return 'digging the cistern overflow and basin' end  -- a guess for a slice
        if cut_.plug then
            local ok, safe = pcall(approve, p, design)
            if not ok or not safe then
                state.state, state.why = 'unavailable', 'the water check would not open the overflow'
                return
            end
        end
        if not cut(B, cut_.cell) then
            state.state, state.why = 'unavailable', 'the game did not finish cutting the drain'
            return
        end
    end
    p.drain, state.state, state.design = design, 'built', nil
end
