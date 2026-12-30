--@ module = true
-- Judge supplies, raised bridges, and stockpile sites in a sealed fort.
VERSION_MARK = '0.110.0'

-- Guesses.
FOOD_DAYS = 42
DRINK_DAYS = 21
LEAD = {gate = 48, inner = 25}
LEVEL_LEAST = 30
LIST_MOST = 8

local PARTS = {'beds', 'seats', 'prayer', 'food', 'drink', 'field', 'water', 'hospital'}
local PROBE_LIMIT = 6000
local EMPTY = {}

local function as_table(value)
    return type(value) == 'table' and value or EMPTY
end

local function number(value)
    if type(value) == 'number' and value > -math.huge and value < math.huge then
        return value
    end
end

local function count(value)
    return math.floor(math.max(0, number(value) or 0))
end

local function next_record(list, index)
    while true do
        index = index + 1
        local value = rawget(list, index)
        if value == nil then return end
        if type(value) == 'table' then return index, value end
    end
end

local function records(value)
    return next_record, as_table(value), 0
end

local function supply_days(units, rate, folk)
    if folk == 0 then return 0 end
    if math.type(units) == 'integer' and math.type(folk) == 'integer' then
        if units <= math.maxinteger // rate then
            return math.min(999, units * rate // folk)
        end

        -- Carry the remainder without overflowing an integer product.
        local whole, rest = units // folk, units % folk
        if whole > 999 // rate then return 999 end
        local days, carry, gap = whole * rate, 0, folk - rest
        for _ = 1, rate do
            if carry >= gap then
                days, carry = days + 1, carry - gap
            else
                carry = carry + rest
            end
        end
        return math.min(999, days)
    end

    local product = units * (rate + 0.0)
    local days = product == math.huge and units / folk * rate or product / folk
    return math.floor(math.min(999, days))
end

function judge(f)
    f = as_table(f)
    local folk, wells = count(rawget(f, 'folk')), count(rawget(f, 'wells'))
    local safe = rawget(f, 'water_safe')
    local water = false
    if wells > 0 then
        water = 'unknown'
        if type(safe) == 'boolean' then water = safe end
    end

    local counts, has, missing, unknown = {}, {water = water}, {}, {}
    for _, part in ipairs(PARTS) do
        if part ~= 'water' then
            counts[part] = count(rawget(f, part))
            has[part] = counts[part] > 0
        end
        if has[part] == false then
            missing[#missing + 1] = part
        elseif has[part] == 'unknown' then
            unknown[#unknown + 1] = part
        end
    end

    local food_days = supply_days(counts.food, FOOD_DAYS, folk)
    local drink_days = supply_days(counts.drink, DRINK_DAYS, folk)
    return {
        has = has, missing = missing, unknown = unknown, holds = counts.beds,
        food_days = food_days, drink_days = drink_days,
        days = water == true and food_days or math.min(food_days, drink_days),
        flood = wells > 0 and safe == false,
        folk = folk, beds = counts.beds, seats = counts.seats, wells = wells,
        food = counts.food, drink = counts.drink,
    }
end

function levels(core, all)
    local inside = {}
    all = as_table(all)
    for z, tiles in next, as_table(core) do
        local n = number(tiles)
        if number(z) and n and n >= LEVEL_LEAST then
            local total = number(rawget(all, z)) or n
            if total <= n or total - n <= n then
                inside[#inside + 1] = z
            end
        end
    end
    table.sort(inside, function(a, b) return a > b end)
    return inside
end

local function left_first(a, b)
    if a.steps ~= b.steps then
        if a.steps == nil then return true end
        if b.steps == nil then return false end
        return a.steps > b.steps
    end
    return (a.id or 0) < (b.id or 0)
end

local function display_name(name)
    name = (name or 'unknown'):gsub('%c', ' ')
    if not utf8.len(name) then return 'unknown' end
    local stop = utf8.offset(name, 25) or (#name + 1)
    return name:sub(1, stop - 1)
end

local function alarm_line(report)
    local prefix = 'alarm test: '
    local total = report.n_in + report.n_out
    if report.ok then
        return prefix .. ('all %d get in, every lever can be reached from the inside'):format(total)
    end

    local parts = {}
    if report.n_left > 0 then
        parts[1] = ('%d of %d would be left out'):format(report.n_left, total)
    end
    if report.n_bad > 0 then
        local noun = report.n_bad == 1 and 'gate' or 'gates'
        parts[#parts + 1] = ("the lever of %d %s can't be reached from the inside"):format(report.n_bad, noun)
    end
    if not report.hands then
        parts[#parts + 1] = 'nobody inside to pull a lever'
    end

    local line = prefix .. table.concat(parts, '; ')
    if report.n_left > 0 then
        local first, names = parts[1], {}
        for i = 1, math.min(3, #report.left) do
            local row = report.left[i]
            names[i] = display_name(row.name) .. ': ' .. row.why
            parts[1] = first .. ' (' .. table.concat(names, ', ') .. ')'
            local candidate = prefix .. table.concat(parts, '; ')
            if #candidate >= 200 then break end
            line = candidate
        end
    end
    return line
end

function alarm(f)
    f = as_table(f)
    local left, bad = {}, {}
    local n_in, n_out, n_late, n_bad, unlinked = 0, 0, 0, 0, 0
    for _, dwarf in records(rawget(f, 'folk')) do
        if rawget(dwarf, 'inside') == true then
            n_in = n_in + 1
        else
            n_out = n_out + 1
            local steps = number(rawget(dwarf, 'steps'))
            local lead = rawget(dwarf, 'last') == 'inner' and LEAD.inner or LEAD.gate
            local why
            if rawget(dwarf, 'stays') == true then
                why = 'cannot walk'
            elseif steps == nil then
                why = 'no way'
            elseif steps > lead then
                why = 'too far'
                n_late = n_late + 1
            end
            if why then
                local name = rawget(dwarf, 'name')
                left[#left + 1] = {
                    id = number(rawget(dwarf, 'id')),
                    name = type(name) == 'string' and name or nil,
                    steps = steps, why = why,
                }
            end
        end
    end

    local n_left = #left
    table.sort(left, left_first)
    for i = n_left, LIST_MOST + 1, -1 do left[i] = nil end

    local has_bridge = false
    for _, bridge in records(rawget(f, 'bridges')) do
        has_bridge = true
        local linked, reachable = false, false
        for _, lever in records(rawget(bridge, 'levers')) do
            linked = true
            if rawget(lever, 'inside') == true then
                reachable = true
                break
            end
        end

        if not linked then
            unlinked = unlinked + 1
        elseif not reachable and rawget(bridge, 'players') ~= true then
            n_bad = n_bad + 1
            if #bad < LIST_MOST then
                local what = rawget(bridge, 'what')
                bad[#bad + 1] = {
                    what = (what == 'gate' or what == 'inner') and what or nil,
                    id = number(rawget(bridge, 'id')),
                    x = number(rawget(bridge, 'x')),
                    y = number(rawget(bridge, 'y')),
                    z = number(rawget(bridge, 'z')),
                }
            end
        end
    end

    local hands = n_in > 0 or not has_bridge
    local report = {
        left = left, bad = bad, n_left = n_left, n_in = n_in, n_late = n_late, n_out = n_out,
        n_bad = n_bad, unlinked = unlinked, hands = hands, ok = n_left == 0 and n_bad == 0 and hands,
    }
    report.line = alarm_line(report)
    return report
end

local function integer(value)
    local n = number(value)
    return n and math.tointeger(n)
end

local function point(value)
    local t = as_table(value)
    local x, y, z = integer(rawget(t, 'x')), integer(rawget(t, 'y')), integer(rawget(t, 'z'))
    if x and y and z then return x, y, z end
end

local function delta(a, b)
    if (a < 0) == (b < 0) then return math.abs(a - b) end
    return math.abs(a - (b + 0.0))
end

function spots(tiles, ok, w, h, near)
    w, h = integer(w), integer(h)
    if not w or not h or w < 1 or h < 1 or w > PROBE_LIMIT // h then return nil end

    local memo, calls = {}, 0
    local function probe(x, y, z)
        local plane = memo[z]
        if not plane then plane = {}; memo[z] = plane end
        local row = plane[y]
        if not row then row = {}; plane[y] = row end
        if row[x] == nil then
            if calls == PROBE_LIMIT then return nil end
            calls = calls + 1
            local success, free = pcall(ok, x, y, z)
            row[x] = success and free == true
        end
        return row[x]
    end

    local function strip(x, y, z, length, dx, dy, wanted)
        for i = 0, length - 1 do
            if probe(x + i * dx, y + i * dy, z) ~= wanted then return false end
        end
        return true
    end

    local function fits(x, y, z, width, height)
        if x > math.maxinteger - (width - 1) or y > math.maxinteger - (height - 1) then return false end
        for dy = 0, height - 1 do
            if not strip(x, y + dy, z, width, 1, 0, true) then return false end
        end
        if width >= height
            and ((y > math.mininteger and strip(x, y - 1, z, width, 1, 0, false))
                or (y <= math.maxinteger - height and strip(x, y + height, z, width, 1, 0, false))) then
            return true
        end
        return height >= width
            and ((x > math.mininteger and strip(x - 1, y, z, height, 0, 1, false))
                or (x <= math.maxinteger - width and strip(x + width, y, z, height, 0, 1, false)))
    end

    local nx, ny, nz = point(near)
    local best, best_distance
    for _, tile in records(tiles) do
        local x, y, z = point(tile)
        if x then
            local distance = nx and (10.0 * delta(z, nz) + delta(x, nx) + delta(y, ny)) or 0
            if best_distance == nil or distance < best_distance then
                for turn = 1, (w == h and 1 or 2) do
                    local width, height = w, h
                    if turn == 2 then width, height = h, w end
                    if fits(x, y, z, width, height) then
                        best = {x = x, y = y, z = z, w = width, h = height}
                        best_distance = distance
                        if distance == 0 then return best end
                        break
                    end
                end
            end
        end
    end
    return best
end
