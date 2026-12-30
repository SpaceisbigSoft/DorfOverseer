--@module = true
-- Keeps the depot's transfer store and guest rooms on the hall side of the inner bridge.
VERSION_MARK = '0.110.0'

local KEY, REST = 'ai-overseer/receiving', 28 * 1200
local function B() return reqscript('ai-builder') end
local function P() return reqscript('ai-receiving-plan') end
local function I() return reqscript('ai-inner-bridge') end
local function G() return reqscript('ai-gates') end
local function D() return reqscript('ai-feat-depot') end

local function try(fn, ...)
    local ok, a, b = pcall(fn, ...)
    if ok then return a, b end
    return nil, tostring(a)
end

local function call(script, name, ...)
    return try(function(...) return script()[name](...) end, ...)
end

local function read(...) return call(B, 'tile_info', ...) end
local function rock(...) return call(B, 'natural_wall', ...) end
local function tab(v) return type(v) == 'table' and v or {} end
local function num(v) return type(v) == 'number' and v >= 0 and math.tointeger(v) or nil end
local function text(v) return type(v) == 'string' and v ~= '' and v or nil end
local function key(p) return p.x .. ',' .. p.y .. ',' .. p.z end

local function point(v)
    v = tab(v)
    local x, y, z = num(v.x), num(v.y), num(v.z)
    if x and y and z then return {x = x, y = y, z = z} end
end

local function box(v)
    v = tab(v)
    local a, b, c, d, z = num(v.x1), num(v.y1), num(v.x2), num(v.y2), num(v.z)
    if a and b and c and d and z and a <= c and b <= d then
        return {x1 = a, y1 = b, x2 = c, y2 = d, z = z}
    end
end

local function list(v, clean)
    local out = {}
    for _, item in ipairs(tab(v)) do out[#out + 1] = clean(item) end
    return out
end

local function refusal(v)
    v = tab(v)
    if num(v.tick) and text(v.why) then return {tick = v.tick, why = v.why} end
end

local function load_record()
    local r = tab(call(B, 'site_get', KEY))
    local on = tab(r.on)
    local d = {on = {court = on.court ~= false, guest = on.guest ~= false}, street = box(r.street)}
    d.bridge = point(r.bridge)
    if d.bridge then
        d.bridge.id = num(r.bridge.id)
        if not d.bridge.id then d.bridge = nil end
    end
    for _, name in ipairs({'bridge_no', 'store_no', 'guest_no'}) do d[name] = refusal(r[name]) end
    for _, name in ipairs({'store', 'guest'}) do
        local v, b = tab(r[name]), box(r[name])
        if b and (v.state == 'digging' or v.state == 'done'
                or name == 'guest' and (v.state == 'furnish' or v.state == 'zone')) then
            b.neck, b.state = list(v.neck, point), v.state
            if name == 'guest' then
                b.rooms, b.doors, b.all = list(v.rooms, box), list(v.doors, point), list(v.all, point)
                b.at = num(v.at) or 0
                if #b.rooms == 3 and #b.doors == 3 and #b.neck > 0 and #b.all > 0 then d.guest = b end
            elseif #b.neck > 0 then
                d.store = b
            end
        end
    end
    d.log = list(r.log, function(v)
        v = tab(v)
        if num(v.tick) and text(v.text) then return {tick = v.tick, text = v.text} end
    end)
    while #d.log > 10 do table.remove(d.log, 1) end
    return d
end

local function save(d)
    local ok, why = call(B, 'site_put', KEY, d)
    if ok == false or ok == nil and why then return false, why or 'the court record could not be saved' end
    return true
end

local function log(d, now, message)
    d.log[#d.log + 1] = {tick = now, text = message}
    if #d.log > 10 then table.remove(d.log, 1) end
end

local function street_no(d)
    for i = #d.log, 1, -1 do
        local e = d.log[i]
        local why = e.text:match('^street refused: (.+)$')
        if why then return {tick = e.tick, why = why} end
    end
end

local function record_no(d, name, now, why)
    if name ~= 'street' then d[name .. '_no'] = {tick = now, why = why} end
    log(d, now, name .. ' refused: ' .. why)
end

local function rested(no, now)
    return not no or now < no.tick or now - no.tick >= REST
end

local function grounds(d)
    local out = {}
    local function add(v, what, reserved)
        local b = box(v)
        b.what, b.reserved = what, reserved
        out[#out + 1] = b
    end
    if d.store then add(d.store, 'store') end
    if d.guest then
        add(d.guest, 'guest')
        for _, room in ipairs(d.guest.rooms) do add(room, 'guest') end
    end
    if d.street then add(d.street, 'guest', true) end
    return out
end

local function bounds(d)
    local out = grounds(d)
    for _, place in ipairs({d.store or {}, d.guest or {}}) do
        local b
        for _, p in ipairs(place.neck or {}) do
            b = b or {x1 = p.x, y1 = p.y, x2 = p.x, y2 = p.y, z = p.z, what = place == d.store and 'store' or 'guest'}
            b.x1, b.y1 = math.min(b.x1, p.x), math.min(b.y1, p.y)
            b.x2, b.y2 = math.max(b.x2, p.x), math.max(b.y2, p.y)
        end
        if b then out[#out + 1] = b end
    end
    return out
end

function ground() return grounds(load_record()) end

function court_watch(id)
    local d, depot = load_record(), call(B, 'deep_depot_data')
    if not d.on.court or not d.bridge or d.bridge.id ~= id or not (depot and depot.joined) then return nil end
    local hall, gate = box(depot.hall), point(depot.gate)
    if not hall then return nil end

    local rooms, passage = bounds(d), {}
    rooms[#rooms + 1] = hall
    for _, p in ipairs(list(depot.passage, point)) do passage[key(p)] = true end
    local function has(p)
        if passage[key(p)] then return true end
        for _, b in ipairs(rooms) do
            if not b.reserved and p.z == b.z and p.x >= b.x1 and p.x <= b.x2 and p.y >= b.y1 and p.y <= b.y2 then return true end
        end
        return false
    end

    local outer = gate and call(D, 'look_at', gate)
    local shut = outer and outer.kind == 'Bridge' and outer.built and outer.raised and outer.moving == false
    local enemy
    if shut then
        local dangers, unread = call(G, 'visible_dangers')
        if type(dangers) == 'table' and unread == 0 then
            enemy = false
            for _, danger in ipairs(dangers) do
                if has(danger.pos) then enemy = true break end
            end
        end
    end
    return {has = has, outer_shut = shut, enemy = enemy}
end

function boxes()
    local out = bounds(load_record())
    for _, b in ipairs(out) do
        b.x1, b.y1, b.x2, b.y2 = b.x1 - 1, b.y1 - 1, b.x2 + 1, b.y2 + 1
        b.why = 'the receiving court'
    end
    return out
end

local function blocked(bridge)
    return bridge and {[key(bridge)] = true} or {}
end

function shut_tiles() return blocked(load_record().bridge) end

GAME = {}

function GAME.goals()
    return try(function()
        local out, excluded = {}, {}
        for _, b in ipairs(ground()) do
            if not b.reserved then excluded[#excluded + 1] = b end
        end
        local depot = B().deep_depot_data()
        if depot and depot.hall then excluded[#excluded + 1] = depot.hall end
        local other = df.global.world.buildings.other
        for _, kind in ipairs({'BED', 'STOCKPILE'}) do
            for _, b in ipairs(other[kind]) do
                local x, y = b.x1, b.y1
                if kind == 'STOCKPILE' then x, y = (x + b.x2) // 2, (y + b.y2) // 2 end
                if not B().inside_any(excluded, x, y, b.z) then
                    out[#out + 1] = {x = x, y = y, z = b.z, what = kind == 'BED' and 'bed' or 'store'}
                end
            end
        end
        return out
    end) or {}
end

local function add_box_tiles(out, b)
    for y = b.y1, b.y2 do
        for x = b.x1, b.x2 do out[#out + 1] = {x = x, y = y, z = b.z} end
    end
end

local function dug(t)
    return t and (t.shape == 'FLOOR' or t.shape == 'BOULDER' or t.shape == 'PEBBLES')
end

local function ways(d, depot)
    local guest = d.guest
    if not guest then return {n = 0} end
    local from, shut, h = {}, blocked(d.bridge), depot and depot.hall
    add_box_tiles(from, guest)
    for _, room in ipairs(guest.rooms) do add_box_tiles(from, room) end
    for _, p in ipairs(depot and depot.tiles or {}) do      -- the road only: a second way out of the hall counts
        if not (h and p.z == h.z and p.x >= h.x1 and p.x <= h.x2 and p.y >= h.y1 and p.y <= h.y2) then shut[key(p)] = true end
    end
    local goals = try(GAME.goals)
    if not goals then return {unread = true} end
    local reached, why = P().ways(read, from, goals, shut)
    if not reached then return {unread = why or true} end
    return {n = #reached, first = reached[1]}
end

function guest_ways() return ways(load_record(), call(B, 'deep_depot_data')) end

function set_on(t, dry)
    local d, changed = load_record(), {}
    for _, name in ipairs({'court', 'guest'}) do
        local v = tab(t)[name]
        if type(v) == 'boolean' and d.on[name] ~= v then
            d.on[name], changed[#changed + 1] = v, name
        end
    end
    local ok, why = true, nil
    if not dry and #changed > 0 then ok, why = save(d) end
    return {ok = ok, changed = changed, error = why, dry_run = dry and true or nil}
end

local function store_tiles(store)
    local out = list(store.neck, point)
    add_box_tiles(out, store)
    return out
end

local function digging(name, tiles, following)
    local missing, unfinished = {}, false
    for _, p in ipairs(tiles) do
        local t = read(p.x, p.y, p.z)
        if not dug(t) then
            unfinished = true
            if t and not t.designated then missing[#missing + 1] = p end
        end
    end
    if #missing > 0 then return name .. '_redig', nil, missing end
    if unfinished then return 'wait', 'the ' .. name .. ' is being dug' end
    return following
end

local function bridge_state(b)
    if not b then return nil end
    local state, why = call(I, 'state', b.id)
    if type(state) == 'string' then return state end
    if state ~= nil or why then return 'unread' end
end

local function working(state) return state == 'ready' or state == 'up' end

local function choose(d, depot, opts, now, state)
    opts = tab(opts)
    if not depot then return 'none', 'there is no deep depot' end
    if not depot.joined then return 'none', 'the depot is still being joined' end
    if opts.want ~= true or not d.on.court then return 'none', 'the receiving court is switched off' end
    if not d.bridge then
        if rested(d.bridge_no, now) then return 'bridge' end
        return 'done', d.bridge_no.why
    end
    if state == nil or state == 'given_up' then
        return 'bridge', state and 'the inner bridge was given up' or 'the inner bridge is missing', nil, true
    end
    if not working(state) then return 'wait', 'the inner bridge is being built' end
    if rested(d.store_no, now) then
        if not d.store then return 'store' end
        if d.store.state == 'digging' then return digging('store', store_tiles(d.store), 'store_pile') end
    end
    if rested(d.guest_no, now) then
        if d.guest then
            if d.guest.state == 'digging' then return digging('guest', d.guest.all, 'guest_furnish') end
            if d.guest.state ~= 'done' then return 'guest_' .. d.guest.state end
        elseif opts.guests == true and d.on.guest then
            return 'guest'
        end
    end
    if opts.street == true and not d.street and rested(street_no(d), now) then return 'street' end
    return 'done'
end

local function read_court()
    local d, depot = load_record(), call(B, 'deep_depot_data')
    return d, depot, num(call(B, 'now_tick')) or 0, bridge_state(d.bridge)
end

local function lost_bridge(d, state, now, why)
    -- A failed request with no pieces can be removed so ask can issue a fresh id.
    if state == 'given_up' then call(I, 'cancel', d.bridge.id, false) end
    d.bridge = nil
    record_no(d, 'bridge', now, why)
end

local function log_ready(d, state, now)
    if not working(state) then return false end
    local label = ('inner bridge %d'):format(d.bridge.id)
    for i = #d.log, 1, -1 do
        local message = d.log[i].text
        if message == label .. ' ready' then return false end
        if message == label .. ' requested' then
            log(d, now, label .. ' ready')
            return true
        end
    end
    return false
end

function next(opts)
    local d, depot, now, state = read_court()
    local action, why, _, lost = choose(d, depot, opts, now, state)
    if lost then
        lost_bridge(d, state, now, why)
        save(d)
    elseif action ~= 'none' and log_ready(d, state, now) then
        save(d)
    end
    return action, why
end

local function pick(name, depot, d)
    local w, h = call(B, 'map_size')
    local reserved = call(B, 'level_areas')
    if not w or not h or type(reserved) ~= 'table' then return nil, 'the claimed ground could not be read' end
    return P().pick(name, depot.hall, {
        read = read, natural_wall = rock, reserved = reserved, w = w, h = h, others = bounds(d),
        hall = depot.hall, passage = depot.passage, road = depot.tiles, dir = depot.dir,
        inside_any = function(...) return call(B, 'inside_any', ...) ~= false end,
    })
end

local function cell(x, y, key_text) return {x = x, y = y, text = key_text} end

local function quick(mode, cells, z, dry)
    local ok, why = call(B, 'qf_try', mode, cells, z, 0, 0, not not dry)
    if ok == true then return true end
    return nil, text(why) or 'quickfort refused the ' .. mode .. ' plan'
end

local function dig(tiles, z, dry)
    local cells = {}
    for _, p in ipairs(tiles) do cells[#cells + 1] = cell(p.x, p.y, 'd') end
    local ok, why = quick('dig', cells, z, true)
    if not ok or dry then return ok, why end
    return quick('dig', cells, z, false)
end

local function furniture(g)
    local cells = {}
    for i, door in ipairs(g.doors) do
        local r, best, bx, by = g.rooms[i], -1
        cells[#cells + 1] = cell(door.x, door.y, 'd')
        for _, x in ipairs({r.x1, r.x2}) do
            for _, y in ipairs({r.y1, r.y2}) do
                local dist = math.abs(x - door.x) + math.abs(y - door.y)
                if dist > best then best, bx, by = dist, x, y end
            end
        end
        cells[#cells + 1] = cell(bx, by, 'b')
        cells[#cells + 1] = cell(bx + (bx == r.x1 and 1 or -1), by, 'h')
    end
    -- The two strips nearest the room doors stay clear across the tavern.
    local n = g.neck[1]
    if n.x < g.x1 or n.x > g.x2 then
        local x, dx = g.x1, 1
        if n.x > g.x2 then x, dx = g.x2, -1 end
        for _, y in ipairs({g.y1, g.y2}) do
            for i = 0, 2, 2 do
                cells[#cells + 1] = cell(x + i * dx, y, 't')
                cells[#cells + 1] = cell(x + (i + 1) * dx, y, 'c')
            end
        end
    else
        local y, dy = g.y1, 1
        if n.y > g.y2 then y, dy = g.y2, -1 end
        for _, x in ipairs({g.x1, g.x2}) do
            for i = 0, 2, 2 do
                cells[#cells + 1] = cell(x, y + i * dy, 't')
                cells[#cells + 1] = cell(x, y + (i + 1) * dy, 'c')
            end
        end
    end
    return cells
end

local function sized(b, code)
    return cell(b.x1, b.y1, ('%s(%dx%d)'):format(code, b.x2 - b.x1 + 1, b.y2 - b.y1 + 1))
end

local function zone(g, dry)
    local cells = {sized(g, 'm{location=tavern/guests allow=visitors}')}
    for _, room in ipairs(g.rooms) do cells[#cells + 1] = sized(room, 'b{location=tavern/guests}') end
    local ok, why = quick('zone', cells, g.z, true)
    if ok and not dry then ok, why = quick('zone', cells, g.z, false) end
    if not ok then ok, why = quick('zone', {sized(g, 'm{location=tavern}')}, g.z, dry) end
    if ok and not dry then try(function() reqscript('ai-feat-taverns').adopt(box(g)) end) end
    return ok, why
end

local function work(d, depot, action, name, missing, now, dry)
    local r = {ok = true, step = action}
    if action == 'bridge' then
        local p, why = P().bridge_spot(depot.passage, read)
        if not p then return nil, why end
        local request = {who = 'court', x = p.x, y = p.y, z = p.z, dx = p.dx, dy = p.dy, half = 0, home = 'far'}
        local asked, err = call(I, 'ask', request, not not dry)
        if type(asked) ~= 'table' or not asked.ok or not num(asked.id) then
            return nil, type(asked) == 'table' and asked.error or err or 'the inner bridge request was refused'
        end
        r.id, r.had = asked.id, asked.had
        d.bridge = {id = asked.id, x = p.x, y = p.y, z = p.z}
        log(d, now, ('inner bridge %d requested'):format(r.id))
    elseif action == name then
        local plan, why = pick(name, depot, d)
        if not plan then return nil, why end
        local b = box(plan.box)
        if name == 'street' then
            d.street = b
            log(d, now, 'street ground kept')
        else
            local ok, err = dig(plan.tiles, b.z, dry)
            if not ok then return nil, err end
            b.neck, b.state = plan.neck, 'digging'
            if name == 'guest' then b.rooms, b.doors, b.all, b.at = plan.rooms, plan.doors, plan.tiles, now end
            d[name] = b
            log(d, now, name .. ' digging begun')
        end
    elseif missing then
        for _, p in ipairs(missing) do
            local safe, why = rock(read(p.x, p.y, p.z))
            if not safe then return nil, why or 'the missing dig is no longer in safe rock' end
        end
        local ok, why = dig(missing, d[name].z, dry)
        if not ok then return nil, why end
    elseif action == 'store_pile' then
        local b = d.store
        local ok, why = quick('place', {sized(b, 'g')}, b.z, dry)
        if not ok then return nil, why end
        b.state = 'done'
        log(d, now, 'transfer store finished')
    elseif action == 'guest_furnish' then
        local g = d.guest
        local ok, why = quick('build', furniture(g), g.z, dry)
        if not ok then return nil, why end
        g.state = 'zone'
        log(d, now, 'guest furnishings planned')
    else
        local ok, why = zone(d.guest, dry)
        if not ok then return nil, why end
        d.guest.state = 'done'
        log(d, now, 'guest court finished')
    end
    d[name .. '_no'] = nil
    return r
end

local function rejected(action, why)
    return {ok = false, rejected = true, step = action, error = why}
end

function step(opts, dry)
    local d, depot, now, state = read_court()
    local action, why, missing, lost = choose(d, depot, opts, now, state)
    local r, changed
    if lost then
        if not dry then lost_bridge(d, state, now, why) end
        r, changed = rejected('bridge', why), true
    else
        changed = not dry and action ~= 'none' and log_ready(d, state, now)
        if action == 'none' or action == 'done' or action == 'wait' then
            r = rejected(action, why)
            r.waiting, r.done = action == 'wait' or nil, action == 'done' or nil
        else
            local name = action:match('^[^_]+')
            r, why = work(d, depot, action, name, missing, now, dry)
            if not r then
                why = text(why) or 'no suitable ' .. name .. ' plan'
                if not dry then record_no(d, name, now, why) end
                r = rejected(action, why)
            end
            changed = true
        end
    end
    if dry then
        r.dry_run = true
    elseif changed then
        local ok, err = save(d)
        if not ok then return rejected(r.step, err) end
    end
    return r
end

function report(opts)
    local d, depot, now, state = read_court()
    if not depot then return nil end
    local action, why = choose(d, depot, opts, now, state)
    local r = {on = d.on, stage = action, why = why, store = d.store, street = d.street, refused = {}, log = {}}
    if d.bridge then r.bridge = {id = d.bridge.id, state = state} end
    if d.guest then
        r.guest = box(d.guest)
        r.guest.state, r.guest.ways = d.guest.state, ways(d, depot).n
    end
    for _, name in ipairs({'bridge', 'store', 'guest'}) do
        local no = d[name .. '_no']
        if no then r.refused[name] = no.why end
    end
    local no = not d.street and street_no(d)
    if no then r.refused.street = no.why end
    for i = math.max(1, #d.log - 2), #d.log do r.log[#r.log + 1] = d.log[i].text end
    return r
end

function forget() end
