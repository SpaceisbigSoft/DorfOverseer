--@ module = true
-- Select and preserve the hall grammar for a fort floor.
VERSION_MARK = '0.110.0'

local keys = {
    run_max = 'number', lead = 'number',
    run_min = 'number',
    arms_max = 'number',
    stagger = 'number',
    bay = 'number',
    node = 'number',
    sides = 'string',
    turns = 'string',
    grow = 'list',
    dirs = 'list',
    balance = 'boolean',
}

local function whole_number(value)
    return type(value) == 'number'
        and value > -math.huge and value < math.huge
        and value % 1 == 0
end

local function word(value)
    if type(value) == 'string' and #value <= 24 and value:match('^[a-z_]+$') then
        return value
    end
    return nil
end

local function clean_form(value)
    if type(value) ~= 'table' then
        return nil
    end

    local form_name = word(rawget(value, 'name'))
    if not form_name then
        return nil
    end

    local result = {name = form_name}
    local wide = rawget(value, 'wide')
    local spur = rawget(value, 'spur')
    if whole_number(wide) and wide >= 1 and wide <= 5 then
        result.wide = wide
    end
    if whole_number(spur) and spur >= 1 and spur <= 3 then
        result.spur = spur
    end
    return result
end

local function list_index(index)
    return math.type(index) == 'integer' and index > 0
end

local function clean_list(value)
    if type(value) ~= 'table' then
        return nil
    end

    local indices = {}
    for index, item in next, value do
        if list_index(index) and type(item) == 'string' then
            indices[#indices + 1] = index
        end
    end
    if #indices == 0 then
        return nil
    end

    table.sort(indices)
    local result = {}
    for position, index in ipairs(indices) do
        result[position] = rawget(value, index)
    end
    return result
end

local function copy_table(source)
    local result = {}
    for key, value in next, source do
        result[key] = value
    end
    return result
end

local function copy_keys(source, target)
    for key, kind in pairs(keys) do
        local value = rawget(source, key)
        if kind == 'list' and type(value) == 'table' then
            value = copy_table(value)
        end
        if value ~= nil then
            target[key] = value
        end
    end
end

local function is_list(value)
    for index in next, value do
        if not list_index(index) then
            return false
        end
    end
    return true
end

function parse(v, check)
    if v == nil then
        return nil
    end
    if type(v) ~= 'table' then
        return nil, 'floor.habit must be an object'
    end

    local input = {}
    copy_keys(v, input)
    if next(input) == nil or type(check) ~= 'function' then
        return nil
    end

    local ok, checked, message = pcall(check, input)
    if not ok then
        message = checked
    end
    if not ok or type(checked) ~= 'table' then
        if type(message) == 'string' then
            return nil, 'floor.habit: ' .. message
        end
        return nil
    end

    local result = {}
    copy_keys(checked, result)
    if next(result) == nil then
        return nil
    end

    local who = rawget(v, 'who')
    result.who = word(who)
    if who ~= nil and result.who == nil then
        return nil, 'floor.habit.who must be 1-24 of the letters a-z and _'
    end
    result.form = clean_form(rawget(v, 'form'))
    return result
end

function clean(h)
    if type(h) ~= 'table' then
        return nil
    end

    local result = {}
    for key, kind in pairs(keys) do
        local value = rawget(h, key)
        if kind == 'number' then
            if type(value) == 'string' then
                value = tonumber(value)
            end
            if not whole_number(value) then
                value = nil
            end
        elseif kind == 'list' then
            value = clean_list(value)
        elseif type(value) ~= kind then
            value = nil
        end
        result[key] = value
    end
    if next(result) == nil then
        return nil
    end

    result.who = word(rawget(h, 'who'))
    result.form = clean_form(rawget(h, 'form'))
    return result
end

function begun(floor)
    if type(floor) ~= 'table' then
        return false
    end
    if rawget(floor, 'hub') == 'dug' then
        return true
    end

    local runs = rawget(floor, 'runs')
    if type(runs) == 'table' then
        for index, run in next, runs do
            if list_index(index) and type(run) == 'table' then
                local len = rawget(run, 'len')
                if type(len) == 'number' and len > 0 and len < math.huge then      -- (a run let go keeps what was dug of it)
                    return true
                end
            end
        end
    end

    local slots = rawget(floor, 'slots')
    if type(slots) == 'table' then
        for index, slot in next, slots do
            if list_index(index) and type(slot) == 'table' and not rawget(slot, 'dead') then
                return true
            end
        end
    end
    return false
end

function of(floor, hint)
    if begun(floor) then
        local habit = clean(rawget(floor, 'habit'))
        if habit then
            return habit, 'kept'
        end
        return nil, 'old'
    end

    local habit
    if type(hint) == 'table' then
        habit = clean(rawget(hint, 'habit'))
    end
    return habit, habit and 'new' or 'none'
end

function merge(hint, habit)
    local result = {}
    if type(hint) == 'table' then
        for key, value in next, hint do
            if key ~= 'habit' then
                if type(value) == 'table' and (keys[key] == 'list' or is_list(value)) then
                    value = copy_table(value)
                end
                result[key] = value
            end
        end
    end
    if type(habit) == 'table' then
        copy_keys(habit, result)
    end

    local need = result.run_need
    if whole_number(need) and (not whole_number(result.run_max) or result.run_max < need) then
        result.run_max = need
    end
    return result
end

function keep(habit)
    return clean(habit)
end

function name(habit)
    if type(habit) == 'table' then
        return word(rawget(habit, 'who'))
    end
    return nil
end
