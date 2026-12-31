--@module = true
PART_VERSION = '0.110.0'

-- Reconcile the stage book once the reload scan has finished.
local SYNC_AT
local PHASE_STATE = {
    dig = 'ordered',
    furnish = 'dug',
    decorate = 'dug',
    done = 'done',
    cancelled = 'given up',
}

local MODES = {'check', 'reload', 'live_rock'}
local function mode(a)
    local builder = reqscript('ai-builder')
    local out = {ok = true, dry_run = a.dry_run or nil}
    local requested, changed = false, false
    for _, name in ipairs(MODES) do
        local current = builder.stages_on(name)
        out[name] = current
        if type(a[name]) == 'boolean' then
            requested, changed, out[name] = true, changed or a[name] ~= current, a[name]
        end
    end
    if not requested then
        return {ok = false, rejected = true, error = 'stages_mode needs check, reload or live_rock: true or false'}
    end
    if not changed then
        return {ok = false, rejected = true, error = 'the bridge is set so already'}
    end

    if not a.dry_run then
        local state = builder.stages_state()
        for _, name in ipairs(MODES) do state[name .. '_off'] = not out[name] or nil end
        builder.site_put(builder.STAGES_KEY, state)
    end
    return out
end

local function report()
    local row = {}
    local function read(key, get)
        local ok, value = pcall(get)
        if ok then
            row[key] = value
        elseif row.error == nil then
            row.error = tostring(value):sub(1, 160)
        end
    end

    for _, name in ipairs(MODES) do
        read(name, function() return reqscript('ai-builder').stages_on(name) end)
    end
    read('now', function() return reqscript('ai-builder').stages_row() end)
    read('load', function() return reqscript('ai-builder').reload_row() end)
    read('book', function() return reqscript('ai-stages-book').report(8) end)
    return row
end

local function ensure()
    if reqscript('ai-status').is_halted() then return end

    local builder = reqscript('ai-builder')
    if builder.reload_step(15) ~= false then return end

    local tick = df.global.cur_year * 403200 + df.global.cur_year_tick
    if SYNC_AT and tick >= SYNC_AT and tick - SYNC_AT <= 1200 then return end

    local states = {}
    for _, project in ipairs(builder.projects_read_only().list) do
        states[project.id] = PHASE_STATE[project.phase]
    end
    reqscript('ai-stages-book').states(states)
    SYNC_AT = tick
end

local function forget()
    pcall(function() reqscript('ai-builder').stage_forget() end)
    pcall(function() reqscript('ai-builder').reload_forget() end)
    pcall(function() SYNC_AT = nil end)
end

FEATURE = {
    name = 'stages',
    actions = {stages_mode = mode},
    dry_ok = {'stages_mode'},
    halted_ok = {},
    sections = {stages = report},
    pulse = {},
    ensure = ensure,
    on_load = forget,
    on_unload = forget,
}
