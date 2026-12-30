--@module = true
-- Plans and claims the three-wide wagon approach, then checks it as the fort changes.
VERSION_MARK = '0.110.0'

local function B() return reqscript('ai-builder') end

local KEY = 'ai-overseer/wagon_way'
local REMOVAL_KEY = KEY .. '/removals'
local DAY, SEASON = 1200, 100800
local NO_WAY = 'no way 3 tiles wide to the map\'s edge'
local TOO_LONG = 'the search was too long'
local DIRS = {{0, -1}, {1, 0}, {0, 1}, {-1, 0}}
local OWNABLE = {Door = true, Hatch = true, Statue = true, Trap = true, Weapon = true}
local STATES = {clear = true, clearing = true, blocked = true, none = true}
local ORIGINS = {road = true, depot = true, ['way in'] = true}

local function call(fn, ...)
    local ok, a, b = pcall(fn, ...)
    if ok then return a, b end
end

local function builder()
    return call(B) or {}
end

local function integer(value)
    local n = tonumber(value)
    return n and math.tointeger(math.floor(n))
end

local function point(value)
    if type(value) ~= 'table' then return nil end
    local x, y, z = integer(value.x), integer(value.y), integer(value.z)
    if x and y and z and x >= 0 and y >= 0 and z >= 0 then return {x = x, y = y, z = z} end
end

local function same(a, b)
    return a and b and a.x == b.x and a.y == b.y and a.z == b.z
end

local function key(x, y, z)
    return (z * 4096 + y) * 4096 + x
end

local function distance(x, y, p)
    return math.max(math.abs(x - p.x), math.abs(y - p.y))
end

local function near(x, y, z, p, radius)
    return math.abs(z - p.z) <= 1 and distance(x, y, p) <= radius
end

local function inside(x, y, w, h)
    return x >= 1 and y >= 1 and x <= w - 2 and y <= h - 2
end

GAME = {}

function GAME.depots()
    local depots = call(function()
        local out = {}
        for _, b in ipairs(df.global.world.buildings.other.TRADE_DEPOT) do
            local x, y, z = b.centerx, b.centery, b.z
            assert(type(x) == 'number' and type(y) == 'number' and type(z) == 'number')
            out[#out + 1] = {x = x, y = y, z = z}
        end
        return out
    end)
    return depots or {}
end

function GAME.owned(b)
    if type(b) ~= 'table' or not OWNABLE[b.kind] or b.id == nil then return false end
    if type(b.name) ~= 'string' or b.name:sub(1, 3) ~= 'AI ' then return false end
    return call(function()
        local live = df.building.find(b.id)
        if not live then return false end
        if b.kind ~= 'Trap' then return true end
        local trap, lever = live.trap_type, df.trap_type.Lever
        return trap ~= nil and lever ~= nil and trap ~= lever and trap ~= 'Lever'
    end) == true
end

local function fits(b, look, x, y, z, g)
    local ok, detail = call(b.wagon_fits_with, look, x, y, z, g)
    if ok == true then return true, detail or {} end
    if ok == false and type(detail) == 'table' and #detail > 0 then return false, detail end
    return false, {{x = x, y = y, z = z, what = 'unreadable ground', unreadable = true}}
end

local function group(look, x, y, z)
    return call(look.group, x, y, z) or 0
end

local function start_group(look, p)
    local g = group(look, p.x, p.y, p.z)
    if g ~= 0 then return g end
    for d = 1, 3 do
        for y = p.y - d, p.y + d do
            for x = p.x - d, p.x + d do
                if x >= 0 and y >= 0 and distance(x, y, p) == d then
                    g = group(look, x, y, p.z)
                    if g ~= 0 then return g end
                end
            end
        end
    end
    return 0
end

local function fix_for(b, look, blk)
    if blk.unreadable then return nil end
    local fix = call(b.wagon_block_fix, look, blk)
    if fix then return fix end
    if blk.b and call(GAME.owned, blk.b) == true then return 'remove' end
end

function origin()
    local b = builder()
    local depots = call(GAME.depots) or {}
    local deep = call(b.deep_depot_data)
    local start = deep and point(deep.start)
    if start and deep.stage ~= 'no_road' then
        local outside = false
        local depot_z = deep.depot and integer(deep.depot.z)
        for _, d in ipairs(depots) do
            if d.z ~= depot_z then outside = true break end
        end
        if deep.joined or deep.moved or not outside then
            start.why = 'road'
            return start
        end
    end

    local depot = point(depots[1])
    if depot then
        depot.why = 'depot'
        return depot
    end

    local anchors = call(b.pasture_anchors) or {}
    if #anchors == 0 then return nil end
    local w, h = call(b.map_size)
    local look = call(b.wagon_lookup)
    if not (w and h and look) then return nil end
    for _, a in ipairs(anchors) do
        local levels = {a.z, a.z + 1, a.z - 1}
        for d = 5, 14 do
            for y = math.max(1, a.y - d), math.min(h - 2, a.y + d) do
                for x = math.max(1, a.x - d), math.min(w - 2, a.x + d) do
                    if distance(x, y, a) == d then
                        for _, z in ipairs(levels) do
                            if z >= 0 then
                                local g = group(look, x, y, z)
                                if g ~= 0 and fits(b, look, x, y, z, g) then
                                    return {x = x, y = y, z = z, why = 'way in'}
                                end
                            end
                        end
                    end
                end
            end
        end
    end
end

local function earlier(a, b)
    return a.rank < b.rank or (a.rank == b.rank and a.seq < b.seq)      -- rank: the cost and the steps still to the edge at least
end

local function push(heap, p)
    local i = #heap + 1
    while i > 1 do
        local j = i // 2
        if not earlier(p, heap[j]) then break end
        heap[i], i = heap[j], j
    end
    heap[i] = p
end

local function pop(heap)
    local first = heap[1]
    local last = table.remove(heap)
    local i, n = 1, #heap
    if n == 0 then return first end
    while i * 2 <= n do
        local j = i * 2
        if j < n and earlier(heap[j + 1], heap[j]) then j = j + 1 end
        if not earlier(heap[j], last) then break end
        heap[i], i = heap[j], j
    end
    heap[i] = last
    return first
end

local function path_to(last)
    local path, seen, cleared = {}, {}, 0
    local p = last
    while p do
        path[#path + 1] = {x = p.x, y = p.y, z = p.z}
        for _, blk in ipairs(p.entry.blocks or {}) do
            local k = key(blk.x, blk.y, blk.z)
            if not seen[k] then
                seen[k] = true
                cleared = cleared + 1
            end
        end
        p = p.parent
    end
    for i = 1, #path // 2 do
        local j = #path + 1 - i
        path[i], path[j] = path[j], path[i]
    end
    return path, {cost = last.cost, cleared = cleared}
end

function search(from, clear, breath)
    local b = builder()
    local w, h = call(b.map_size)
    local look = call(b.wagon_lookup)
    if not (w and h and look) then return nil, NO_WAY end
    local anchors = call(b.pasture_anchors) or {}
    local g = start_group(look, from)
    local heap, best, checked = {}, {}, {}
    local seq = 0

    local function entry_at(x, y, z, k)
        if checked[k] ~= nil then return checked[k] end
        local ok, detail = fits(b, look, x, y, z, g)
        local entry = false
        if ok then
            entry = {extra = 0, lifts = detail}
        elseif clear == true then
            local allowed = true
            for _, blk in ipairs(detail) do
                if not fix_for(b, look, blk) then allowed = false break end
            end
            if allowed then entry = {extra = 6 * #detail, blocks = detail} end
        end
        checked[k] = entry
        return entry
    end

    local function enqueue(x, y, z, k, cost, parent, entry)
        seq = seq + 1
        local p = {x = x, y = y, z = z, k = k, cost = cost, rank = cost + math.min(x, y, w - 1 - x, h - 1 - y), seq = seq, parent = parent, entry = entry}
        best[k] = p
        push(heap, p)
    end

    local function enter(x, y, z, parent)
        if z < 0 or not inside(x, y, w, h) then return end
        local k = key(x, y, z)
        local old = best[k]
        local cost = parent.cost + 1
        if old and old.cost <= cost then return end
        local entry = entry_at(x, y, z, k)
        if not entry then return end
        cost = cost + entry.extra
        if from.why ~= 'way in' or not near(x, y, z, from, 6) then
            for _, a in ipairs(anchors) do
                if near(x, y, z, a, 8) then cost = cost + 10 break end
            end
        end
        if not old or cost < old.cost then enqueue(x, y, z, k, cost, parent, entry) end
    end

    local ok0, up0 = fits(b, look, from.x, from.y, from.z, g)      -- (a start on a ramp goes up from it)
    enqueue(from.x, from.y, from.z, key(from.x, from.y, from.z), 0, nil, ok0 and {lifts = up0} or {})
    local taken = 0
    while #heap > 0 do
        if taken == 60000 then return nil, TOO_LONG end
        local p = pop(heap)
        taken = taken + 1
        if breath and breath() then
            -- Walking groups can be renumbered while the search sleeps.
            look = call(b.wagon_lookup) or look
            g, checked = start_group(look, from), {}
        end
        if best[p.k] == p then
            if p.x <= 1 or p.y <= 1 or p.x >= w - 2 or p.y >= h - 2 then return path_to(p) end
            for _, d in ipairs(DIRS) do enter(p.x + d[1], p.y + d[2], p.z, p) end
            for _, q in ipairs(p.entry.lifts or {}) do enter(q.x, q.y, q.z, p) end
        end
    end
    return nil, NO_WAY
end

function tiles(path)
    local out = {}
    for _, p in ipairs(path) do
        for y = p.y - 1, p.y + 1 do
            for x = p.x - 1, p.x + 1 do out[key(x, y, p.z)] = true end
        end
    end
    return out
end

local record_cache, tile_cache

function forget()
    record_cache, tile_cache = nil, nil
end

local function table_or_empty(t)
    if type(t) == 'table' then return t end
    return {}
end

local function copy(t)
    local out = {}
    for k, v in pairs(t) do out[k] = v end
    return out
end

local function array(t, read)
    t = table_or_empty(t)
    local indices, out = {}, {}
    for i in pairs(t) do
        if type(i) == 'number' and math.tointeger(i) and i >= 1 then indices[#indices + 1] = i end
    end
    table.sort(indices)
    for _, i in ipairs(indices) do
        local v = read(t[i])
        if v then out[#out + 1] = v end
    end
    return out
end

local function read_origin(t)
    local p = point(t)
    if p and ORIGINS[t.why] then p.why = t.why end
    return p
end

local function read_block(t)
    local p = point(t)
    if p and type(t.what) == 'string' then
        p.what = t.what
        return p
    end
end

local function read_log(t)
    if type(t) ~= 'table' or type(t.text) ~= 'string' then return nil end
    local tick = integer(t.tick)
    if tick then return {tick = tick, text = t.text} end
end

local function record(b)
    if not record_cache then
        b = b or builder()
        local raw = table_or_empty(call(b.site_get, KEY))
        local path = array(raw.path, point)
        local lines = array(raw.log, read_log)
        local log = {}
        for i = math.max(1, #lines - 9), #lines do log[#log + 1] = lines[i] end
        local state = STATES[raw.state] and raw.state or 'clear'
        record_cache = {
            on = type(raw.on) == 'boolean' and raw.on ~= false,
            from = read_origin(raw.from), tried = read_origin(raw.tried), path = path, state = #path == 0 and 'none' or state,
            why = type(raw.why) == 'string' and raw.why or nil,
            block = read_block(raw.block), looked = integer(raw.looked), log = log,
        }
        if type(raw.on) ~= 'boolean' then record_cache.on = nil end
    end
    return record_cache
end

local function save(b, r)
    local ok = pcall(b.site_put, KEY, r)
    forget()
    return ok
end

function claimed(x, y, z)
    if tile_cache == nil then
        local r = record()
        tile_cache = r.on ~= false and tiles(r.path)
    end
    return tile_cache ~= false and tile_cache[key(x, y, z)] == true
end

function boxes()
    local r = record()
    local path, out = r.path, {}
    if r.on == false or r.state == 'none' or #path == 0 then return out end
    local function add(a, b)
        out[#out + 1] = {
            x1 = math.min(a.x, b.x) - 1, y1 = math.min(a.y, b.y) - 1,
            x2 = math.max(a.x, b.x) + 1, y2 = math.max(a.y, b.y) + 1,
            z = a.z, why = 'the wagons\' way', wagon = true,
        }
    end
    local first, prev, dx, dy = path[1], path[1], nil, nil
    for i = 2, #path do
        local p = path[i]
        local sx, sy = p.x - prev.x, p.y - prev.y
        if p.z ~= prev.z or math.abs(sx) + math.abs(sy) ~= 1 then
            add(first, prev)
            first, dx, dy = p, nil, nil
        elseif dx and (sx ~= dx or sy ~= dy) then
            add(first, prev)
            first, dx, dy = prev, sx, sy
        else
            dx, dy = sx, sy
        end
        prev = p
    end
    add(first, prev)
    return out
end

local function rejected(why)
    return {ok = false, rejected = true, error = why}
end

function set_on(on, dry)
    local b = builder()
    local old = record(b)
    on = on ~= false
    local changed = on ~= (old.on ~= false)
    if changed and not dry then
        local r = copy(old)
        r.on = on
        if not save(b, r) then return rejected('could not save the wagons\' way') end
    end
    return {ok = true, changed = changed, dry_run = dry and true or nil}
end

local function scan(b, path, first)
    local look = call(b.wagon_lookup) or {}
    local g = start_group(look, path[1])
    local blocks, seen, start_blocked = {}, {}, false
    local prev, lifts
    local function add(blk)
        local k = key(blk.x, blk.y, blk.z)
        if not seen[k] then
            seen[k] = true
            blocks[#blocks + 1] = blk
        end
    end
    for i = first, #path do
        local p = path[i]
        local ok, detail = fits(b, look, p.x, p.y, p.z, g)
        if not ok then
            for _, blk in ipairs(detail) do add(blk) end
            if i == 1 then start_blocked = true end
        end
        if lifts and p.z ~= prev.z then
            local joined = false
            for _, q in ipairs(lifts) do
                if same(q, p) then joined = true break end
            end
            if not joined then
                add({x = p.x, y = p.y, z = p.z, what = 'a missing ramp connection', unreadable = true})
            end
        end
        prev, lifts = p, ok and detail or nil
    end
    return look, blocks, start_blocked
end

local function fixes_for(b, look, blocks)
    local fixes = {}
    for i, blk in ipairs(blocks) do
        local fix = fix_for(b, look, blk)
        if not fix then return nil, blk end
        fixes[i] = fix
    end
    return fixes
end

local function lead(b, from, now, dry)
    local function find(breath)
        local path, info = search(from, false, breath)
        if path then return path, info end
        return search(from, true, breath)
    end

    local s = not dry and call(reqscript, 'ai-slices')
    if type(s) ~= 'table' or type(s.hunt) ~= 'function' then return 'done', find() end
    local ok, state, path, info = pcall(s.hunt, 'wagon_way', {
        key = ('%d,%d,%d,%s'):format(from.x, from.y, from.z, from.why),
        now = now,
        fn = find,
        check = function(found, found_info)
            if not found then return true end
            local look, blocks = scan(b, found, 2)
            return #blocks == found_info.cleared and fixes_for(b, look, blocks) ~= nil
        end,
    })
    if not ok then return 'done', nil, 'could not search for the wagons\' way' end
    if state == 'late' then return 'done', nil, TOO_LONG end
    if state == 'changed' then return 'done', nil, 'the ground changed while looking for the wagons\' way' end
    return state, path, info
end

local function mark(b, look, blocks, fixes, now, dry)
    local n, day = 0, now // DAY
    local attempts, dirty
    for i, blk in ipairs(blocks) do
        if n == 12 then break end
        local fix, marked = fixes[i], false
        if fix == 'remove' then
            if not attempts then
                local raw = table_or_empty(call(b.site_get, REMOVAL_KEY))
                attempts = integer(raw.day) == day and copy(table_or_empty(raw.ids)) or {}
            end
            local id = tostring(blk.b.id)
            if not attempts[id] then
                attempts[id], dirty = true, true
                marked = dry or call(b.remove_building, blk.b.id) == true
            end
        else
            local t = call(look.tile, blk.x, blk.y, blk.z)
            if t and not t.designated then
                if dry then
                    marked = true
                elseif fix == 'fell' then
                    marked = call(b.fell_tree, blk.x, blk.y, blk.z) == true
                elseif fix == 'smooth' then
                    marked = call(b.qf_try, 'dig', {{x = 0, y = 0, text = 's'}}, blk.z, blk.x, blk.y, false) == true
                end
            end
        end
        if marked then n = n + 1 end
    end
    if dirty and not dry then pcall(b.site_put, REMOVAL_KEY, {day = day, ids = attempts}) end
    return n
end

function step(opts, dry)
    local b = builder()
    local r = copy(record(b))
    local function answer(result)
        if dry then result.dry_run = true end
        return result
    end
    if r.on == false then return answer(rejected('the wagons\' way is switched off')) end
    local from = origin()
    if not from then return answer(rejected('no depot or way in to start the wagons\' way')) end
    local now = integer(call(b.now_tick)) or 0

    local function keep(result, text)
        if not dry then
            if text then
                local log = {}
                for i = math.max(1, #r.log - 8), #r.log do log[#log + 1] = r.log[i] end
                log[#log + 1] = {tick = now, text = text}
                r.log = log
            end
            if not save(b, r) then return rejected('could not save the wagons\' way') end
        end
        return answer(result)
    end

    local function route(start, path, info)
        r.from, r.path, r.looked = start, path, now
        r.state = info.cleared == 0 and 'clear' or 'clearing'
        r.why, r.block, r.tried = nil, nil, nil
    end

    if #r.path == 0 or not r.from or (from.why ~= 'way in' and not same(from, r.from)) then
        if (#r.path == 0 and same(from, r.from) and from.why == r.from.why or r.tried and same(from, r.tried) and from.why == r.tried.why)
            and r.looked and now >= r.looked and now - r.looked < 28 * DAY then
            return answer({ok = false, rejected = true, waiting = true})
        end

        local state, path, info = lead(b, from, now, dry)
        if state == 'looking' then
            local result = rejected('still looking for the wagons\' way')
            result.searching = true
            return answer(result)
        end
        if path then
            route(from, path, info)
            return keep({ok = true, led = true, length = #path, cleared = info.cleared},
                ('Led the wagons\' way over %d middles with %d blocking tiles'):format(#path, info.cleared))
        end
        local why = info or NO_WAY
        if #r.path == 0 then r.from, r.state, r.block = from, 'none', nil else r.tried = from end      -- the old way stays claimed
        r.why, r.looked = why, now
        return keep(rejected(why), why)
    end

    local forced = opts and opts.look == true
    if not forced and r.looked and now // SEASON == r.looked // SEASON
        and (r.state == 'clear' or now - r.looked < DAY) then
        return answer({ok = false, rejected = true, done = true, state = r.state})
    end

    r.looked = now
    local look, blocks, start_blocked = scan(b, r.path, 1)
    if #blocks == 0 then
        r.state, r.why, r.block = 'clear', nil, nil
        return keep({ok = true, clear = true})
    end

    local function round(path, info)
        route(r.from, path, info)
        return keep({ok = true, led = true, round = true},
            ('Led the wagons\' way round over %d middles with %d blocking tiles'):format(#path, info.cleared))
    end

    local path, info = search(r.from, false)
    if path and not start_blocked and #path <= #r.path * 1.5 + 10 then return round(path, info) end

    local fixes, hard = fixes_for(b, look, blocks)
    if fixes then
        local n = mark(b, look, blocks, fixes, now, dry)
        r.state, r.why, r.block = 'clearing', nil, nil
        local waiting = n == 0 or nil
        local text = n > 0 and ('Clearing the wagons\' way with %d marks'):format(n)
            or 'Waiting for the wagons\' way to clear'
        return keep({ok = n > 0, marked = n, waiting = waiting, rejected = waiting}, text)
    end

    path, info = search(r.from, true)
    if path and start_blocked then
        -- A detour still uses the origin's footprint.
        local fresh, remaining = scan(b, path, 1)
        if fixes_for(b, fresh, remaining) then info.cleared = #remaining else path = nil end
    end
    if path then return round(path, info) end

    local what = hard.what or 'an obstruction'
    local why = ('%s at x%d y%d z%d'):format(what, hard.x, hard.y, hard.z)
    r.state, r.block, r.why = 'blocked', {x = hard.x, y = hard.y, z = hard.z, what = what}, why
    return keep(rejected(why), why)
end

function report()
    local r = record()
    local log = {}
    for i = math.max(1, #r.log - 2), #r.log do log[#log + 1] = r.log[i].text end
    return {
        on = r.on ~= false, state = r.state, from = read_origin(r.from), length = #r.path,
        why = r.why, block = read_block(r.block), looked = r.looked, log = log,
    }
end

pcall(function()
    if dfhack and dfhack.onStateChange then
        dfhack.onStateChange['ai-wagon-way'] = function(sc)
            if sc == SC_MAP_LOADED or sc == SC_MAP_UNLOADED or sc == SC_WORLD_UNLOADED then forget() end
        end
    end
end)
