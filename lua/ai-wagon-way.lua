--@module = true
-- Plans and claims the three-wide wagon approach, then checks it as the fort changes.
VERSION_MARK = '0.110.0'

local function B() return reqscript('ai-builder') end

local KEY = 'ai-overseer/wagon_way'
local REMOVAL_KEY = KEY .. '/removals'
local DAY, SEASON = 1200, 100800
local NO_WAY = 'no way 3 tiles wide to the map\'s edge'
local TOO_LONG = 'the search was too long'
local NO_READ = 'could not read the ground for the wagons\' way'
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

local function dry_front_blocker()
    local claims = call(reqscript, 'ai-dry-front-claims')
    return claims and claims.blocker()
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
    return false, {{x = x, y = y, z = z, what = 'unreadable ground', unreadable = true, fit_unreadable = true}}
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
    if blk.unreadable or blk.winter or look.dry_front and look.dry_front(blk.x, blk.y, blk.z) then return nil end
    local fix = call(b.wagon_block_fix, look, blk)
    if fix then return fix end
    if blk.b and call(GAME.owned, blk.b) == true then return 'remove' end
end

local function preferred_origin(b)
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
end

local function entrance_origin(b, anchors)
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

local function anchor_key(anchors)
    local keys = {}
    for i, a in ipairs(anchors) do keys[i] = ('%d,%d,%d'):format(a.x, a.y, a.z) end
    return table.concat(keys, ';')
end

local function resolve_origin(b)
    local preferred = preferred_origin(b)
    if preferred then return preferred end
    local anchors = call(b.pasture_anchors) or {}
    return entrance_origin(b, anchors), anchor_key(anchors)
end

function origin()
    local from = resolve_origin(builder())
    return from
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

function search(from, clear, breath, deadline)
    if not breath then deadline = deadline or os.clock() + 0.40 end
    local b = builder()
    local w, h = call(b.map_size)
    local look = call(b.wagon_lookup)
    if not (w and h and look) then return nil, NO_READ end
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
    if not ok0 then
        for _, blk in ipairs(up0) do
            if blk.winter and not blk.unreadable then return nil, NO_WAY end
            if blk.surface_claim or blk.winter or look.winter and blk.fit_unreadable then return nil, blk.what end
        end
    end
    enqueue(from.x, from.y, from.z, key(from.x, from.y, from.z), 0, nil, ok0 and {lifts = up0} or {})
    local taken = 0
    while #heap > 0 do
        if taken == 60000 or deadline and os.clock() >= deadline then return nil, TOO_LONG end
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

local record_cache, tile_cache, report_anchors, winter_looked

function forget()
    record_cache, tile_cache, report_anchors = nil, nil, nil
    winter_looked = nil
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
            failed_at = integer(raw.failed_at) or (raw.why == NO_WAY and integer(raw.looked) or nil),
            anchor_key = type(raw.anchor_key) == 'string' and raw.anchor_key or nil,
        }
        if type(raw.on) ~= 'boolean' then record_cache.on = nil end
        if raw.winter == false then record_cache.winter = false end
    end
    return record_cache
end

local function save(b, r)
    local ok, saved = pcall(b.site_put, KEY, r)
    record_cache, tile_cache = nil, nil
    return ok and saved ~= false
end

function claimed(x, y, z)
    if tile_cache == nil then
        local r = record()
        tile_cache = r.on ~= false and tiles(r.path)
    end
    return tile_cache ~= false and tile_cache[key(x, y, z)] == true
end

-- A work taking floor reads one fresh claim, even if another caller has a cached copy.
function claim_reader()
    record_cache, tile_cache = nil, nil
    local r = record()
    local occupied = r.on ~= false and tiles(r.path) or {}
    return function(x, y, z) return occupied[key(x, y, z)] == true end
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

function winter_on() return record().winter ~= false end

function set_winter(on, dry)
    local b = builder()
    local old = record(b)
    local changed = (on ~= false) ~= (old.winter ~= false)
    if changed and not dry then
        local r = copy(old)
        r.winter = on
        if not save(b, r) then return rejected('could not save the winter road switch') end
        winter_looked = nil
    end
    return {ok = true, changed = changed, dry_run = dry and true or nil}
end

local function scan(b, path, first, stop)
    local look = call(b.wagon_lookup) or {}
    local g = start_group(look, path[1])
    local blocks, seen, start_blocked = {}, {}, false
    local prev, lifts, unreadable, winter_origin
    local function add(blk)
        local k = key(blk.x, blk.y, blk.z)
        if not seen[k] then
            seen[k] = true
            blocks[#blocks + 1] = blk
        end
    end
    for i = first, #path do
        if stop and stop() then return nil end
        local p = path[i]
        local ok, detail = fits(b, look, p.x, p.y, p.z, g)
        if not ok then
            for _, blk in ipairs(detail) do
                if blk.fit_unreadable or blk.winter and blk.unreadable then unreadable = blk.what end
                if i == 1 and blk.winter and not blk.unreadable then winter_origin = blk end
                add(blk)
            end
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
    return look, blocks, start_blocked, unreadable, winter_origin
end

-- Fresh proof for a work that must leave the wagon route intact.
function checked_route(stop)
    record_cache, tile_cache = nil, nil
    local b = builder()
    local r = record(b)
    local path, from = r.path, preferred_origin(b)
    if r.on == false or r.state ~= 'clear' or #path == 0 or not same(r.from, path[1])
        or (from and (not same(from, r.from) or from.why ~= r.from.why))
        or (not from and r.from.why ~= 'way in') then return end
    local w, h = call(b.map_size)
    local edge = path[#path]
    if not w or not h or (edge.x ~= 1 and edge.y ~= 1 and edge.x ~= w - 2 and edge.y ~= h - 2) then return end
    for i = 2, #path do
        local a, p = path[i - 1], path[i]
        if math.abs(p.x - a.x) + math.abs(p.y - a.y) ~= 1 or math.abs(p.z - a.z) > 1 then return end
    end
    local look, blocks = scan(b, path, 1, stop)
    if look and #blocks == 0 then return path, tiles(path) end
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

-- A hunt can return a finished result without running its acceptance check.
-- Check a fresh claim even then. A bypass is passable only without a repair.
local function dry_front_conflicts(b, path)
    local reserved = dry_front_blocker()
    if not reserved then return false end
    local look, g
    for _, p in ipairs(path) do
        local touches
        for dx = -1, 1 do
            for dy = -1, 1 do
                local x, y = p.x + dx, p.y + dy
                if reserved(x, y, p.z, true) then return true end
                touches = touches or reserved(x, y, p.z)
            end
        end
        if touches then
            if not look then
                look = call(b.wagon_lookup)
                if not look then return true end
                g = start_group(look, path[1])
            end
            local ok, blocks = fits(b, look, p.x, p.y, p.z, g)
            if not ok then
                for _, blk in ipairs(blocks) do
                    if reserved(blk.x, blk.y, blk.z) then return true end
                end
            end
        end
    end
    return false
end

local function winter_conflict(b, path)
    if type(b.wagon_winter_footprint) ~= 'function' or call(b.winter_roads_on) == false then return nil end
    local look = call(b.wagon_lookup)
    if not look then return NO_READ end
    for _, p in ipairs(path) do
        local ok, block = pcall(b.wagon_winter_footprint, look, p.x, p.y, p.z)
        if not ok then return NO_READ end
        if block then return block.what end
    end
end

local function lead(b, from, now, dry)
    local function find(breath)
        local path, info = search(from, false, breath)
        if path then return path, info end
        local alternate, detail = search(from, true, breath)
        if not alternate and detail == NO_WAY and info ~= NO_WAY then return nil, info end
        return alternate, detail
    end

    local s = not dry and call(reqscript, 'ai-slices')
    if type(s) ~= 'table' or type(s.hunt) ~= 'function' then
        local ok, path, info = pcall(find)
        if ok then return 'done', path, info end
        return 'error', nil, 'could not search for the wagons\' way'
    end
    local checked
    local function accept(found, found_info)
        if not found then return true end
        if winter_conflict(b, found) then return false end
        local look, blocks = scan(b, found, 2)
        local p = found[1]
        if look.surface_block then
            for dx = -1, 1 do for dy = -1, 1 do
                if look.surface_block(p.x + dx, p.y + dy, p.z) then return false end
            end end
        end
        if #blocks ~= found_info.cleared or not fixes_for(b, look, blocks) then return false end
        checked = found
        return true
    end
    local ok, state, path, info = pcall(s.hunt, 'wagon_way', {
        key = ('%d,%d,%d,%s'):format(from.x, from.y, from.z, from.why),
        now = now,
        fn = find,
        check = accept,
    })
    if not ok then return 'error', nil, 'could not search for the wagons\' way' end
    if state == 'done' and path and checked ~= path and not accept(path, info) then state = 'changed' end
    if state == 'late' then return state, nil, TOO_LONG end
    if state == 'changed' then return state, nil, 'the ground changed while looking for the wagons\' way' end
    return state, path, info
end

local function winter_due(b, r, now)
    return call(b.winter_roads_on) == true and #r.path > 0
        and (not winter_looked or now // SEASON ~= winter_looked // SEASON)
end

local function eligibility(b, r, from, now, forced)
    if r.on == false then return 'off' end
    if not from then return 'no_origin' end
    if #r.path == 0 or not r.from or (from.why ~= 'way in' and not same(from, r.from)) then
        local failed = #r.path == 0 and r.from or r.tried
        if r.failed_at and now >= r.failed_at and now - r.failed_at < 28 * DAY
            and same(from, failed) and from.why == failed.why then
            return 'cooldown'
        end
        return 'lead'
    end
    if r.state == 'clear' and winter_due(b, r, now) then return 'inspect' end
    if not forced and r.looked and now // SEASON == r.looked // SEASON
        and (r.state == 'clear' or now - r.looked < DAY) then
        return 'done'
    end
    return 'inspect'
end

local function inconclusive(why)
    local result = rejected(why or NO_READ)
    result.search_outcome = 'inconclusive'
    return result
end

local function mark(b, look, blocks, fixes, now, dry)
    local n, day = 0, now // DAY
    local attempts, dirty
    for i, blk in ipairs(blocks) do
        if n == 12 then break end
        if not dry then
            local reserved = dry_front_blocker()
            if reserved and reserved(blk.x, blk.y, blk.z) then goto continue end
        end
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
        ::continue::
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
    local from, anchors = resolve_origin(b)
    local now = integer(call(b.now_tick)) or 0
    local forced = opts and opts.look == true
    local mode = eligibility(b, r, from, now, forced)
    if mode == 'no_origin' then return answer(rejected('no depot or way in to start the wagons\' way')) end
    if mode == 'cooldown' then return answer({ok = false, rejected = true, waiting = true}) end
    if mode == 'done' then return answer({ok = false, rejected = true, done = true, state = r.state}) end

    local function keep(result, text)
        if not dry then
            if text then
                local log = {}
                for i = math.max(1, #r.log - 8), #r.log do log[#log + 1] = r.log[i] end
                log[#log + 1] = {tick = now, text = text}
                r.log = log
            end
            if not save(b, r) then return rejected('could not save the wagons\' way') end
            if r.state == 'clear' and r.looked == now then winter_looked = now end
            if mode == 'inspect' and forced then result.inspection_completed = true end
        end
        return answer(result)
    end

    local function route(start, path, info)
        r.from, r.path, r.looked = start, path, now
        r.state = info.cleared == 0 and 'clear' or 'clearing'
        r.why, r.block, r.tried = nil, nil, nil
        r.failed_at, r.anchor_key = nil, nil
    end

    if mode == 'lead' then
        local state, path, info = lead(b, from, now, dry)
        if state == 'looking' then
            local result = rejected('still looking for the wagons\' way')
            result.searching = true
            return answer(result)
        end
        if path then
            if dry_front_conflicts(b, path) then return answer(inconclusive('the dry front claims part of the wagons\' way')) end
            local winter = winter_conflict(b, path)
            if winter then return answer(inconclusive(winter)) end
            route(from, path, info)
            return keep({ok = true, led = true, length = #path, cleared = info.cleared},
                ('Led the wagons\' way over %d middles with %d blocking tiles'):format(#path, info.cleared))
        end
        if state ~= 'done' or info ~= NO_WAY then return answer(inconclusive(info)) end
        if #r.path == 0 then
            r.from, r.state, r.block, r.looked = from, 'none', nil, now
        else
            r.tried = from     -- the old way stays claimed
        end
        r.why, r.failed_at, r.anchor_key = NO_WAY, now, anchors
        local result = rejected(NO_WAY)
        result.search_outcome = 'no_route'
        return keep(result, NO_WAY)
    end

    r.looked = now
    local look, blocks, start_blocked, unreadable, winter_origin = scan(b, r.path, 1)
    if unreadable and call(b.winter_roads_on) == true then
        local result = inconclusive(unreadable)
        result.waiting = true
        if not dry then winter_looked = nil end
        return answer(result)
    end
    if #blocks == 0 then
        r.state, r.why, r.block = 'clear', nil, nil
        return keep({ok = true, clear = true})
    end

    local function round(path, info)
        route(r.from, path, info)
        return keep({ok = true, led = true, round = true},
            ('Led the wagons\' way round over %d middles with %d blocking tiles'):format(#path, info.cleared))
    end

    local path, info, hard
    local deadline = os.clock() + 0.60
    if winter_origin then
        hard = winter_origin
    else
        path, info = search(r.from, false, nil, deadline)
        if not path and info == TOO_LONG then return answer(inconclusive(info)) end
        if path and not start_blocked and #path <= #r.path * 1.5 + 10 then return round(path, info) end

        local fixes
        fixes, hard = fixes_for(b, look, blocks)
        if fixes then
            local n = mark(b, look, blocks, fixes, now, dry)
            r.state, r.why, r.block = 'clearing', nil, nil
            local waiting = n == 0 or nil
            local text = n > 0 and ('Clearing the wagons\' way with %d marks'):format(n)
                or 'Waiting for the wagons\' way to clear'
            return keep({ok = n > 0, marked = n, waiting = waiting, rejected = waiting}, text)
        end

        path, info = search(r.from, true, nil, deadline)
        if not path and info ~= NO_WAY then return answer(inconclusive(info)) end
        if path and start_blocked then
            -- A detour still uses the origin's footprint.
            local fresh, remaining = scan(b, path, 1)
            if fixes_for(b, fresh, remaining) then info.cleared = #remaining else path = nil end
        end
        if path then return round(path, info) end
    end

    local what = hard.what or 'an obstruction'
    local why = ('%s at x%d y%d z%d'):format(what, hard.x, hard.y, hard.z)
    r.state, r.block, r.why = 'blocked', {x = hard.x, y = hard.y, z = hard.z, what = what}, why
    return keep(rejected(why), why)
end

local function report_origin(b, r, now)
    local from = preferred_origin(b)
    if from then return from end
    -- Finding the stairs can read terrain. Sample the anchors at most once
    -- a day (a guess). Step always resolves the full entrance.
    local day = now // DAY
    if not report_anchors or report_anchors.day ~= day then
        local anchors = call(b.pasture_anchors) or {}
        local key = anchor_key(anchors)
        local previous = report_anchors
        report_anchors = {day = day, key = key, anchors = anchors}
        if previous and previous.key == key then report_anchors.from = previous.from end
    end
    if report_anchors.key == '' then return nil end
    if #r.path == 0 and r.from and r.from.why == 'way in' and eligibility(b, r, r.from, now, false) == 'cooldown' then
        if not r.anchor_key or r.anchor_key == report_anchors.key then return r.from end
        -- A changed anchor list can still lead to the same entrance. Resolve
        -- the new list once so that it doesn't release the same failed origin.
        if report_anchors.from == nil then
            report_anchors.from = entrance_origin(b, report_anchors.anchors) or false
        end
        return report_anchors.from or nil
    end
    return {why = 'way in'}
end

function report()
    local b = builder()
    local r = record(b)
    local now = integer(call(b.now_tick)) or 0
    local from = r.on ~= false and report_origin(b, r, now) or nil
    local mode = eligibility(b, r, from, now, false)
    local look_eligible = eligibility(b, r, from, now, true) == 'inspect'
    local check_id
    if mode == 'lead' or look_eligible then
        -- A new origin or a completed search starts a new check. Keep the
        -- same ID while a search is in progress so ordinary backoff still works.
        local origin_id = from.x and ('%s:%d,%d,%d'):format(from.why, from.x, from.y, from.z) or from.why
        local last = mode == 'lead' and (r.failed_at or r.looked) or r.looked
        local window = look_eligible and now // SEASON or 0
        check_id = ('%s:%s:%s:%s'):format(look_eligible and 'inspect' or 'lead', origin_id, tostring(last), window)
    end
    local log = {}
    for i = math.max(1, #r.log - 2), #r.log do log[#log + 1] = r.log[i].text end
    return {
        on = r.on ~= false, winter_on = r.winter ~= false,
        state = r.on ~= false and r.state == 'clear' and winter_due(b, r, now) and 'checking' or r.state,
        from = read_origin(r.from), length = #r.path,
        why = r.why, block = read_block(r.block), looked = r.looked, log = log,
        eligible = mode == 'inspect' or mode == 'lead',
        look_eligible = look_eligible, check_id = check_id,
    }
end

pcall(function()
    if dfhack and dfhack.onStateChange then
        dfhack.onStateChange['ai-wagon-way'] = function(sc)
            if sc == SC_MAP_LOADED or sc == SC_MAP_UNLOADED or sc == SC_WORLD_UNLOADED then forget() end
        end
    end
end)
