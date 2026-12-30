--@ module = true
-- Keep a site-local history of works and refused places.
VERSION_MARK = '0.110.0'

local KEY = 'ai-overseer/works-book'
local WORKS_MAX = 60
local SEASON = 100800
local WORST_MIN = 6

local valid_states = {ordered = true, dug = true, done = true, ['given up'] = true}

local function field(value, key)
    if type(value) == 'table' then return rawget(value, key) end
    return nil
end

local function integer(value)
    if type(value) == 'number' then return math.tointeger(value) end
    return nil
end

local function nonnegative(value)
    local n = integer(value)
    if n and n >= 0 then return n end
    return nil
end

local function name(value)
    return type(value) == 'string' and value ~= ''
end

local function valid_id(value)
    return name(value) or integer(value) ~= nil
end

local function valid_state(value)
    return type(value) == 'string' and valid_states[value] == true
end

local function short(value, limit)
    if type(value) ~= 'string' then return nil end
    if #value <= limit then return value end
    local ok, past = pcall(utf8.offset, value, limit + 1)
    if ok then return past and value:sub(1, past - 1) or value end
    return value:sub(1, limit)
end

local function newer(rec)
    local v = field(rec, 'v')
    return type(v) == 'number' and v > 1
end

local function add(n, amount)
    -- A large saved count must not wrap below zero.
    return math.min(n or 0, math.maxinteger - amount) + amount
end

local function add_counts(to, from)
    if type(from) == 'table' then
        for key, value in next, from do
            local n = integer(value)
            if name(key) and n and n > 0 then to[key] = add(to[key], n) end
        end
    end
    return to
end

local function clean_row(row)
    local tick, kind = nonnegative(field(row, 't')), field(row, 'k')
    if not tick or not name(kind) then return nil end
    local alternatives = add_counts({}, rawget(row, 'a'))
    local state, id = rawget(row, 's'), rawget(row, 'id')
    return {
        t = tick, k = kind,
        n = short(rawget(row, 'n'), 140), g = short(rawget(row, 'g'), 60),
        a = next(alternatives) and alternatives or nil,
        r = short(rawget(row, 'r'), 80),
        s = valid_state(state) and state or 'ordered',
        id = valid_id(id) and id or nil,
        x = integer(rawget(row, 'x')), y = integer(rawget(row, 'y')), z = integer(rawget(row, 'z')),
    }
end

local function empty_season(s)
    return {s = s, placed = 0, by = {}, kinds = {}}
end

local function season_entries(rec, first, last)
    local entries, indexed = {}, {}
    local seasons = field(rec, 'seasons')
    if type(seasons) == 'table' and not newer(rec) then
        for key, value in next, seasons do
            local i, s = nonnegative(key), nonnegative(field(value, 's'))
            if i and i > 0 and s and s >= first and s <= last then
                local entry = indexed[s]
                if not entry then
                    entry = empty_season(s)
                    indexed[s] = entry
                    entries[#entries + 1] = entry
                end
                entry.placed = add(entry.placed, nonnegative(rawget(value, 'placed')) or 0)
                add_counts(entry.by, rawget(value, 'by'))
                add_counts(entry.kinds, rawget(value, 'kinds'))
            end
        end
    end
    table.sort(entries, function(a, b) return a.s < b.s end)
    return entries
end

local function normalize(rec, tick)
    if newer(rec) then return rec, 'newer' end
    local out = {v = 1, works = {}, seasons = {}, open = {}}
    local works = field(rec, 'works')
    if type(works) == 'table' then
        local keys, rows = {}, {}
        for key, value in next, works do
            local i = nonnegative(key)
            local row = i and i > 0 and clean_row(value)
            if row then
                keys[#keys + 1] = i
                rows[i] = row
            end
        end
        table.sort(keys)
        for i = math.max(1, #keys - WORKS_MAX + 1), #keys do
            out.works[#out.works + 1] = rows[keys[i]]
        end
    end
    local s = tick and tick // SEASON
    local entries = season_entries(rec, s and s - 1 or 0, s or math.maxinteger)
    for i = math.max(1, #entries - 1), #entries do
        out.seasons[#out.seasons + 1] = entries[i]
    end
    local open = field(rec, 'open')
    if type(open) == 'table' then
        for kind, value in next, open do
            if name(kind) then
                local counts = add_counts({}, value)
                if next(counts) then out.open[kind] = counts end
            end
        end
    end
    return out
end

function clean(rec)
    return normalize(rec)
end

local function util_call(method, ...)
    local ok, util = pcall(reqscript, 'ai-util')
    if not ok then return false end
    return pcall(function(...) return util[method](...) end, ...)
end

local function now()
    local ok, tick = util_call('abs_tick')
    return ok and nonnegative(tick) or nil
end

local function read()
    return util_call('site_get', KEY, {})
end

local function write(rec)
    local ok, result = util_call('site_put', KEY, rec)
    return ok and result ~= false
end

function load()
    local ok, rec = read()
    return clean(ok and rec or nil)
end

function save(rec)
    if newer(rec) then return false end
    local ok, stored = read()
    if not ok or newer(stored) then return false end
    return write(normalize(rec, now()))
end

local function editable(tick)
    local ok, rec = read()
    if not ok or newer(rec) then return nil end
    return normalize(rec, tick)
end

local function event_season(rec, tick)
    local s = tick // SEASON
    local entry = rec.seasons[#rec.seasons]
    if entry and entry.s == s then return entry end
    entry = empty_season(s)
    rec.seasons[#rec.seasons + 1] = entry
    return entry
end

local exact = {SUPPORT = 'support', WAY = 'way', WATER = 'water', AIR = 'air'}
local reasons = {
    {'aquifer', 'aquifer'},
    {'magma', 'magma', 'warm'},
    {'water', 'water', 'damp'},
    {'cavern', 'cavern'},
    {'sky', 'open to the sky'},
    {'corner', 'corner'},
    {'kept', 'kept'},
    {'edge', 'map edge', 'off the map'},
    {'taken', 'overlaps'},
    {'dug', 'already dug', 'not solid rock'},
    {'marked', 'already designated'},
    {'soil', 'soil'},
    {'game', 'dry run disagreed', 'the game'},
    {'size', 'too big'},
    {'reach', 'reach'},
}

function code_of(text)
    if type(text) ~= 'string' then return 'other' end
    if exact[text] then return exact[text] end
    text = text:lower()
    for _, rule in ipairs(reasons) do
        if text:find(rule[2], 1, true) or (rule[3] and text:find(rule[3], 1, true)) then
            return rule[1]
        end
    end
    return 'other'
end

function refused(kind, reason, n)
    n = n == nil and 1 or integer(n)
    if not name(kind) or not n or n <= 0 then return false end
    local tick = now()
    if not tick then return false end
    local rec = editable(tick)
    if not rec then return false end
    local code = code_of(reason)
    local entry = event_season(rec, tick)
    entry.by[code] = add(entry.by[code], n)
    entry.kinds[kind] = add(entry.kinds[kind], n)
    local open = rec.open[kind] or {}
    open[code] = add(open[code], n)
    rec.open[kind] = open
    return write(rec)
end

function note(w)
    local kind = field(w, 'kind')
    if not name(kind) then return false end
    local tick = nonnegative(rawget(w, 'tick')) or now()
    if not tick then return false end
    local rec = editable(tick)
    if not rec then return false end
    local row = clean_row({
        t = tick, k = kind, n = rawget(w, 'need'), g = rawget(w, 'ground'),
        r = rawget(w, 'replaces'), s = rawget(w, 'state'), id = rawget(w, 'id'),
        x = rawget(w, 'x'), y = rawget(w, 'y'), z = rawget(w, 'z'),
    })
    row.a = rec.open[kind]
    rec.open[kind] = nil
    rec.works[#rec.works + 1] = row
    if #rec.works > WORKS_MAX then table.remove(rec.works, 1) end
    local entry = event_season(rec, tick)
    entry.placed = add(entry.placed, 1)
    return write(rec) and row or false
end

function states(map)
    local rec = editable(now())
    if not rec then return false end
    local changed = 0
    for _, row in ipairs(rec.works) do
        local state = row.id ~= nil and field(map, row.id)
        if valid_state(state) and state ~= row.s then
            row.s = state
            changed = changed + 1
        end
    end
    if changed == 0 then return 0 end
    return write(rec) and changed or false
end

function set_state(id, state)
    if valid_id(id) then return states({[id] = state}) end
    return states(nil)
end

local function season_number(tick)
    return (nonnegative(tick) or now() or 0) // SEASON
end

local function entry_for(rec, s)
    return season_entries(rec, s, s)[1] or empty_season(s)
end

function season_now(rec, tick)
    return entry_for(rec, season_number(tick))
end

local function total(by)
    local n = 0.0
    for _, count in pairs(by) do n = n + count end
    return n
end

function worst(rec, tick)
    local s = season_number(tick)
    local entry = entry_for(rec, s)
    local refusals = total(entry.by)
    if refusals < WORST_MIN and s > 0 then
        entry = entry_for(rec, s - 1)
        refusals = total(entry.by)
    end
    local reason, n = nil, 0
    for code, count in pairs(entry.by) do
        if count > n or (count == n and code < reason) then
            reason, n = code, count
        end
    end
    local of = refusals + entry.placed
    if n >= WORST_MIN and n > of / 2 then
        return {reason = reason, n = n, of = of, share = n / of, season = entry.s}
    end
    return nil
end

function report(n)
    local rec, status = load()
    if status == 'newer' then return {newer = true} end
    n = math.max(0, integer(n) or 8)
    local works = {}
    for i = #rec.works, math.max(1, #rec.works - n + 1), -1 do
        local row = rec.works[i]
        works[#works + 1] = {
            tick = row.t, kind = row.k, need = row.n, ground = row.g, refused = row.a,
            replaces = row.r, state = row.s, id = row.id, x = row.x, y = row.y, z = row.z,
        }
    end
    local tick = now() or 0
    local entry = season_now(rec, tick)
    return {
        works = works, count = #works,
        season = {placed = entry.placed, refused = total(entry.by), by = entry.by},
        worst = worst(rec, tick),
    }
end
