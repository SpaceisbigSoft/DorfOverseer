--@ module = true
-- Build and walk fallback searches for a new fortress level.
VERSION_MARK = '0.110.0'

SECONDS = 2.0
REMEMBER = 33600
NEEDS = {bedrooms = true, dining = true, hospital = true}
NEED_SHOPS = {Still = true, Kitchen = true}

local sizes = {
    bedrooms = {'rooms', 2},
    dining = {'tables', 4},
    tavern = {'tables', 4},
    hospital = {'beds', 4},
    barracks = {'beds', 4},
    tombs = {'coffins', 4},
    library = {'bookcases', 4},
    storage = {'piles'},
    workshops = {'shops'},
}
local fixed_size = {'ruler', 'royal', 'grand', 'mood', 'crossbows'}
local plain_keys = {smooth = true, statues = true, entry_door = true, spacing = true, orient = true}
local memory = {}
local empty = {}

local function get(record, key)
    if type(record) == 'table' then return rawget(record, key) end
    return nil
end

local function next_item(list, index)
    index = index + 1
    local value = rawget(list, index)
    if value ~= nil then return index, value end
end

local function items(list)
    return next_item, type(list) == 'table' and list or empty, 0
end

local function length(list)
    local count = 0
    for index in items(list) do count = index end
    return count
end

local function finite(value)
    return type(value) == 'number' and value > -math.huge and value < math.huge
end

local function whole(value)
    return finite(value) and value % 1 == 0
end

local function shallow_copy(source)
    local copy = {}
    for key, value in next, source do copy[key] = value end
    return copy
end

local function is_list(value)
    if type(value) ~= 'table' then return false end
    for key in next, value do
        if not whole(key) or key < 1 then return false end
    end
    return true
end

local function copy_params(params)
    local copy = {}
    for key, value in next, params do
        copy[key] = is_list(value) and shallow_copy(value) or value
    end
    return copy
end

local function need_shop(name)
    return type(name) == 'string' and NEED_SHOPS[name] == true
end

function needful(params)
    if get(params, 'urgent') == true or type(get(params, 'need')) == 'string' then return true end
    local kind = get(params, 'kind')
    if type(kind) == 'string' and NEEDS[kind] == true then return true end
    if kind == 'workshops' then
        for _, name in items(get(params, 'shops')) do
            if need_shop(name) then return true end
        end
    end
    return false
end

local function ordered_entries(list, workshops)
    local entries, other_shops = {}, {}
    for _, entry in items(list) do
        local target = entries
        if workshops and not need_shop(entry) then target = other_shops end
        target[#target + 1] = entry
    end
    for _, entry in ipairs(other_shops) do entries[#entries + 1] = entry end
    return entries
end

function smaller(params)
    local result = {}
    local kind = get(params, 'kind')
    local spec = type(kind) == 'string' and sizes[kind]
    if not spec then return result end
    for _, flag in ipairs(fixed_size) do
        if rawget(params, flag) == true then return result end
    end

    local field, minimum = spec[1], spec[2]
    local value = rawget(params, field)
    if minimum then
        if not finite(value) then return result end
        if kind == 'bedrooms' and rawget(params, 'dormitory') == true then minimum = 4 end
        local previous = value
        for _, proposed in ipairs({value // 2, value // 4, minimum}) do
            local size = math.max(proposed, minimum)
            if size < previous then
                local copy = copy_params(params)
                copy[field] = size
                result[#result + 1] = copy
                previous = size
            end
        end
    else
        local workshops = kind == 'workshops'
        local entries = ordered_entries(value, workshops)
        local previous = #entries
        for _, size in ipairs({(#entries + 1) // 2, 1}) do
            if size < previous then
                local prefix = {}
                for index = 1, size do prefix[index] = entries[index] end
                local copy = copy_params(params)
                copy[field] = prefix
                if workshops then
                    copy.spare = 0
                    copy.spare_for = nil
                end
                result[#result + 1] = copy
                previous = size
            end
        end
    end
    return result
end

function plainer(params)
    local original = get(params, 'style')
    if type(original) ~= 'table' then return nil end
    local changed = rawget(params, 'customs') ~= nil
    local style = {hall = 'plain'}
    for key, value in next, original do
        if plain_keys[key] then
            style[key] = value
        elseif key ~= 'hall' or value ~= 'plain' then
            changed = true
        end
    end
    if not changed then return nil end
    local copy = shallow_copy(params)
    copy.style = style
    copy.customs = nil
    return copy
end

local function append_levels(result, seen, source, ceiling)
    for _, value in items(source) do
        if #result == 12 then return end
        if whole(value) and not (type(ceiling) == 'number' and value > ceiling) and not seen[value] then
            result[#result + 1] = value
            seen[value] = true
        end
    end
end

function levels(hint_elevs, own_elevs, ceil)
    local result, seen = {}, {}
    append_levels(result, seen, hint_elevs, ceil)
    append_levels(result, seen, own_elevs, ceil)
    return result
end

local function size_label(params)
    local kind = params.kind
    local spec = type(kind) == 'string' and sizes[kind]
    if not spec then return 'full' end
    local field = spec[1]
    local value = params[field]
    if not spec[2] and type(value) == 'table' then return field .. '=' .. length(value) end
    if spec[2] and finite(value) then return field .. '=' .. tostring(math.tointeger(value) or value) end
    return 'full'
end

function rungs(params, own_elevs, ceil)
    local result = {}
    if type(params) ~= 'table' then return result end

    local floor = rawget(params, 'floor')
    local has_floor = type(floor) == 'table'
    local elevs, more_levels
    if has_floor then
        local hints = rawget(floor, 'elevs')
        elevs = levels(hints, own_elevs, ceil)
        more_levels = #elevs > #levels(hints, nil, ceil)
    end

    local function add(candidate, reduced, plain, kept, steps)
        local copy = copy_params(candidate)
        if has_floor then
            copy.floor = shallow_copy(floor)
            copy.floor.elevs = shallow_copy(elevs)
        end
        if plain then
            copy.style = shallow_copy(candidate.style)
            if has_floor then copy.floor.forms = false end      -- (forms_plainer has tried the wide halls' own way down already)
        end

        local gave = {}
        if more_levels then gave[#gave + 1] = 'level' end
        if reduced then gave[#gave + 1] = 'size' end
        if plain then gave[#gave + 1] = 'form' end
        if not kept then gave[#gave + 1] = 'second stair' end
        if not steps then gave[#gave + 1] = 'side steps' end

        local index = #result + 1
        result[index] = {
            params = copy,
            floor = has_floor,
            kept = kept,
            steps = steps,
            gave = gave,
            key = index .. ':' .. size_label(copy),
        }
    end

    local sizes = smaller(params)
    local reduced = #sizes > 0
    local smallest = sizes[#sizes] or params
    local plain = plainer(smallest)

    if more_levels then add(params, false, false, true, true) end
    for _, candidate in ipairs(sizes) do add(candidate, true, false, true, true) end
    if plain then add(plain, reduced, true, true, true) end

    if needful(params) then
        add(params, false, false, false, true)
        for _, candidate in ipairs(sizes) do add(candidate, true, false, false, true) end
        add(smallest, reduced, false, false, false)
        if plain then add(plain, reduced, true, false, false) end
    end
    return result
end

local function clock_time(clock)
    local ok, value = pcall(clock)
    if ok and finite(value) then return value end
end

function walk(list, try, clock, from, till)
    local tried = {}
    local count = length(list)
    if count == 0 then return nil, nil, tried end
    local index = 1
    if whole(from) and from >= 1 and from <= count then index = from end
    local budget = till
    if type(budget) ~= 'number' or budget ~= budget then budget = SECONDS end

    local start = clock_time(clock)
    for attempt = 1, count do
        if attempt > 1 then
            local now = start and clock_time(clock)
            if now == nil or not (now - start < budget) then return nil, index, tried end
        end
        local rung = rawget(list, index)
        local ok, place = pcall(try, rung)
        if ok and place then return place, index, tried end

        local why = 'no place'
        if not ok then
            local rendered, message = pcall(tostring, place)
            why = rendered and message or 'search error'
        end
        local key = get(rung, 'key')
        tried[#tried + 1] = {key = type(key) == 'string' and key or tostring(index), why = why}
        index = index % count + 1
    end
    return nil, nil, tried
end

function remember(kind, i, tick)
    if type(kind) ~= 'string' then return end
    if i == nil then
        memory[kind] = nil
    elseif whole(i) and i >= 1 and finite(tick) then
        memory[kind] = {i = i, tick = tick}
    end
end

function recall(kind, tick)
    if type(kind) ~= 'string' or not finite(tick) then return nil end
    local saved = memory[kind]
    if not saved then return nil end
    local elapsed = tick - saved.tick
    if tick < saved.tick or elapsed < 0 or elapsed >= REMEMBER then
        memory[kind] = nil
        return nil
    end
    return saved.i
end

function forget()
    memory = {}
end

local function coordinate(record, name, index)
    local value = get(record, name)
    if value == nil then return get(record, index) end
    return value
end

function touches(cells, boxes, z)
    local result = {}
    if not finite(z) then return result end
    for _, box in items(boxes) do
        if coordinate(box, 'z', 5) == z then
            local x1, y1 = coordinate(box, 'x1', 1), coordinate(box, 'y1', 2)
            local x2, y2 = coordinate(box, 'x2', 3), coordinate(box, 'y2', 4)
            if finite(x1) and finite(y1) and finite(x2) and finite(y2) then
                for _, cell in items(cells) do
                    local x, y = coordinate(cell, 'x', 1), coordinate(cell, 'y', 2)
                    if finite(x) and finite(y) and x >= x1 and x <= x2 and y >= y1 and y <= y2 then
                        result[#result + 1] = box
                        break
                    end
                end
            end
        end
    end
    return result
end

function words(gave)
    local parts = {}
    for _, word in items(gave) do
        if type(word) == 'string' and word ~= '' then parts[#parts + 1] = word end
    end
    if #parts == 0 then return '' end
    return 'gave way: ' .. table.concat(parts, ', ')
end
