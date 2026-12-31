--@module = true
PART_VERSION = '0.110.0'

local WAY = 'ai-wagon-way'
local COURT = 'ai-receiving'
local OPTS = {}

local function call(script, method, ...)
    local ok, result = pcall(function(...)
        return reqscript(script)[method](...)
    end, ...)
    if not ok then
        return {ok = false, error = tostring(result)}
    end
    return result
end

local function wagon_way(a)
    a = type(a) == 'table' and a or {}
    return call(WAY, 'step', {look = a.look == true}, a.dry_run == true)
end

local function receiving(a)
    a = type(a) == 'table' and a or {}
    local dry = a.dry_run == true
    local opts = {want = a.want == true, guests = a.guests == true, street = a.street == true}
    if type(a.bays) == 'boolean' then opts.bays = a.bays end
    if not dry then
        OPTS = opts
    end
    return call(COURT, 'step', opts, dry)
end

local function court_report()
    local report = call(COURT, 'report', OPTS)
    if type(report) == 'table' and not report.error then
        report.options = {want = OPTS.want == true, guests = OPTS.guests == true, street = OPTS.street == true, bays = OPTS.bays}
    end
    return report
end

local function set_on(script, opts, dry)
    local result = call(script, 'set_on', opts, dry)
    if type(result) == 'boolean' then
        return true, result
    end
    if type(result) == 'table' then
        local ok, changed = result.ok == true, result.changed
        return ok, ok and (changed == true or type(changed) == 'table' and #changed > 0)
    end
    return false, false
end

local function receiving_switch(a)
    a = type(a) == 'table' and a or {}
    local dry = a.dry_run == true
    local way_ok, way_changed = true, false
    local winter_ok, winter_changed = true, false
    if type(a.way) == 'boolean' then
        way_ok, way_changed = set_on(WAY, a.way, dry)
    end
    if type(a.winter) == 'boolean' then
        local result = call(WAY, 'set_winter', a.winter, dry)
        winter_ok, winter_changed = result.ok == true, result.changed == true
    end
    local opts = {}
    if type(a.court) == 'boolean' then
        opts.court = a.court
    end
    if type(a.guest) == 'boolean' then
        opts.guest = a.guest
    end
    local court_ok, court_changed = set_on(COURT, opts, dry)
    return {ok = way_ok and winter_ok and court_ok, changed = way_changed or winter_changed or court_changed}
end

FEATURE = {
    name = 'receiving',
    actions = {wagon_way = wagon_way, receiving = receiving, receiving_switch = receiving_switch},
    dry_ok = {'wagon_way', 'receiving', 'receiving_switch'},
    sections = {
        wagons_way = function() return call(WAY, 'report') end,
        receiving = court_report,
    },
    on_load = function()
        OPTS = {}
        call(WAY, 'forget')
        call(COURT, 'forget')
    end,
}
