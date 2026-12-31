-- B14 checks after the blueprint format checks. Mirror brain/blueprint_halls.py.
PART_VERSIONS = PART_VERSIONS or {}
PART_VERSIONS['ai-blueprints-halls'] = '0.110.0'

local N4 = {{0, -1}, {-1, 0}, {1, 0}, {0, 1}}
local N8 = {{-1, -1}, {0, -1}, {1, -1}, {-1, 0}, {1, 0}, {-1, 1}, {0, 1}, {1, 1}}
local ITEMS = {Chair = true, Statue = true, Bookcase = true}
local SPAN_LIMIT = 5   -- a guess: a longer run needs a pillar
local MAX_REASONS = 24 -- same as ai-blueprints

local function key(x, y) return y * 64 + x end

local function walkable(ch, legend)
    return ch ~= nil and (('.,@<>X^+'):find(ch, 1, true) ~= nil or (legend[ch] ~= nil and legend[ch] ~= 'Statue'))
end

local function gallery_reasons(w, h, legend, level, reason, at)
    local rim = {}
    for y = 0, h - 1 do
        for x = 0, w - 1 do
            if at(x, y) == 'O' then
                for _, d in ipairs(N8) do
                    if at(x + d[1], y + d[2]) == '*' then
                        for _, r in ipairs(N8) do
                            local nx, ny = x + r[1], y + r[2]
                            if walkable(at(nx, ny), legend) then rim[key(nx, ny)] = true end
                        end
                        break
                    end
                end
            end
        end
    end
    if not next(rim) then
        reason('GALLERY', level, nil, nil, 'this upper level needs an opening and a walkable gallery')
        return
    end
    local seen = {}
    for y = 0, h - 1 do
        for x = 0, w - 1 do
            local id = key(x, y)
            if rim[id] and not seen[id] then
                local queue = {{x, y}}
                seen[id] = true
                local head, stairs, used = 1, false, false
                while head <= #queue do
                    local px, py = table.unpack(queue[head])
                    head = head + 1
                    local ch = at(px, py)
                    stairs = stairs or ('<>X'):find(ch, 1, true) ~= nil
                    used = used or ITEMS[legend[ch]]
                    for _, d in ipairs(N8) do
                        local nx, ny = px + d[1], py + d[2]
                        local neighbor = at(nx, ny)
                        used = used or legend[neighbor] == 'Statue'
                        local k = key(nx, ny)
                        if not seen[k] and walkable(neighbor, legend) then
                            seen[k] = true
                            queue[#queue + 1] = {nx, ny}
                        end
                    end
                end
                if not stairs then reason('GALLERY', level, x, y, 'this gallery needs a stair to another level') end
                if not used then reason('GALLERY', level, x, y, 'this gallery needs a chair, statue or bookcase') end
            end
        end
    end
end

local function span_reasons(w, h, below, legend, level, reason, at)
    local function under(x, y)
        local ch = below[y + 1]:sub(x + 1, x + 1)
        return ch == '#' or ch == '_'
    end
    -- Find rock to hold this bank without going back over the span.
    local function held_bank(x, y, span)
        local ch = at(x, y)
        if not ch or ch == '*' then return false end
        local queue, seen, head = {{x, y}}, {[key(x, y)] = true}, 1
        while head <= #queue do
            local px, py = table.unpack(queue[head])
            head = head + 1
            if px == 0 or px == w - 1 or py == 0 or py == h - 1 or at(px, py) == '_' or under(px, py) then return true end
            for _, d in ipairs(N4) do
                local nx, ny = px + d[1], py + d[2]
                local ch, k = at(nx, ny), key(nx, ny)
                if ch and ch ~= '*' and not seen[k] and not span[k] then
                    seen[k] = true
                    queue[#queue + 1] = {nx, ny}
                end
            end
        end
        return false
    end

    for _, dir in ipairs({{1, 0}, {0, 1}}) do
        local dx, dy = table.unpack(dir)
        local decks = {}
        for y = 0, h - 1 do
            for x = 0, w - 1 do
                -- Cross the span from the first rail to the second.
                local ch = at(x, y)
                if (ch == 'O' or ch == '#') and at(x - dy, y - dx) == '*' then
                    local nx, ny, strip = x + dy, y + dx, {}
                    local supported = under(x, y)
                    while walkable(at(nx, ny), legend) do
                        strip[#strip + 1] = key(nx, ny)
                        supported = supported or under(nx, ny)
                        nx, ny = nx + dy, ny + dx
                    end
                    local rail = at(nx, ny)
                    if #strip > 0 and (rail == 'O' or rail == '#') and at(nx + dy, ny + dx) == '*' then
                        local cross = {x, y, nx, ny, supported or under(nx, ny)}
                        for _, tile in ipairs(strip) do decks[tile] = cross end
                    end
                end
            end
        end
        for y = 0, h - 1 do
            for x = 0, w - 1 do
                if decks[key(x, y)] and not decks[key(x - dx, y - dy)] then
                    local span, nx, ny, unsupported = {}, x, y, 0
                    while decks[key(nx, ny)] do
                        local lo_x, lo_y, hi_x, hi_y, supported = table.unpack(decks[key(nx, ny)])
                        for py = lo_y, hi_y do
                            for px = lo_x, hi_x do span[key(px, py)] = true end
                        end
                        unsupported = supported and 0 or unsupported + 1
                        if unsupported == SPAN_LIMIT + 1 then
                            reason('SPAN', level, nx, ny, 'more than 5 unsupported tiles in this rock span; leave a pillar below')
                        end
                        nx, ny = nx + dx, ny + dy
                    end
                    if not held_bank(x - dx, y - dy, span) then
                        reason('SPAN', level, x, y, 'this end of the rock span needs a held bank')
                    end
                    if not held_bank(nx, ny, span) then
                        reason('SPAN', level, nx - dx, ny - dy, 'this end of the rock span needs a held bank')
                    end
                end
            end
        end
    end
end

-- A hall drawn across levels or an atrium cut into rock. Format-valid only.
function is_tall_hall(bp, purpose)
    if bp.tall_hall == true then return true end
    if bp.ground ~= 'rock' or #bp.levels < 2 then return false end
    local function hall(kind) return type(kind) == 'string' and kind:sub(-5) == '_hall' end
    if hall(purpose) or hall(bp.kind) or hall(bp.purpose) then return true end
    for _, lv in ipairs(bp.levels) do
        for _, row in ipairs(lv.grid) do
            if row:find('*', 1, true) then return true end
        end
    end
    return false
end

-- A format-valid blueprint only. Level 1 is at the top.
function hall_reasons(bp, purpose)
    local reasons = {}
    local function reason(code, level, x, y, words)
        if #reasons >= MAX_REASONS then return end
        local prefix = x and ('L%d x%d y%d: '):format(level, x, y) or level and ('L%d: '):format(level) or ''
        reasons[#reasons + 1] = {code = code, level = level, x = x, y = y, words = prefix .. words}
    end
    if not is_tall_hall(bp, purpose) then return reasons end
    local bottom = #bp.levels
    if bp.ground ~= 'rock' or bottom < 2 then
        reason('HALL', nil, nil, nil, 'a tall hall needs at least two levels of rock')
        return reasons
    end
    local finish, zone, legend = bp.finish or {}, bp.zone or {}, bp.legend or {}
    local all_engraved = finish.engrave == 'all'
    local zone_level = zone.kind and zone.kind ~= 'none' and (zone.level or 1)
    if not all_engraved and (finish.smooth or 0) < 2 then
        reason('FINISH', 1, nil, nil, 'finish the walls of each upper level before digging below it')
    end
    for level, lv in ipairs(bp.levels) do
        local rows = lv.grid
        local w, h = #rows[1], #rows
        local vx, vy
        for y, row in ipairs(rows) do
            local start = row:find(all_engraved and '[,.@]' or ',', 1)
            if start then vx, vy = start - 1, y - 1 break end
        end
        local has_value = vx ~= nil or zone_level == level
        if level == bottom then
            if not has_value then reason('VALUE', level, nil, nil, "keep the hall's one valued floor on this level") end
            break
        end
        if has_value then reason('VALUE', level, vx, vy, 'only the bottom floor may be engraved or zoned') end
        local function at(x, y)
            if x >= 0 and x < w and y >= 0 and y < h then return rows[y + 1]:sub(x + 1, x + 1) end
        end
        gallery_reasons(w, h, legend, level, reason, at)
        span_reasons(w, h, bp.levels[level + 1].grid, legend, level, reason, at)
    end
    return reasons
end

function check_admission(bp, purpose)
    local ok, reasons = check_format(bp)
    if not ok or bp.tall_hall == true then return ok, reasons end
    reasons = hall_reasons(bp, purpose)
    return #reasons == 0, reasons
end
