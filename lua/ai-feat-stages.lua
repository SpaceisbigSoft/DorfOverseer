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

local function mode(a)
    local set_check = type(a.check) == 'boolean'
    local set_reload = type(a.reload) == 'boolean'
    if not set_check and not set_reload then
        return {ok = false, rejected = true, error = 'stages_mode needs check or reload: true or false'}
    end

    local builder = reqscript('ai-builder')
    local check = builder.stages_on('check')
    local reload = builder.stages_on('reload')
    if (not set_check or a.check == check) and (not set_reload or a.reload == reload) then
        return {ok = false, rejected = true, error = 'the bridge is set so already'}
    end

    if set_check then check = a.check end
    if set_reload then reload = a.reload end
    if not a.dry_run then
        local state = builder.stages_state()
        state.check_off = not check or nil
        state.reload_off = not reload or nil
        builder.site_put(builder.STAGES_KEY, state)
    end
    return {ok = true, check = check, reload = reload, dry_run = a.dry_run or nil}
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

    read('check', function() return reqscript('ai-builder').stages_on('check') end)
    read('reload', function() return reqscript('ai-builder').stages_on('reload') end)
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
