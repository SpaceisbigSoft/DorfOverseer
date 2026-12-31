--@ module = true
-- Game access and saved records for inner bridges. Callers use GAME, load, save, and the layout and side helpers.
VERSION_MARK = '0.110.0'

local function U() return reqscript('ai-util') end
local function B() return reqscript('ai-builder') end
local function G() return reqscript('ai-gates') end
local function D() return reqscript('ai-defence-works') end
local function P() return reqscript('ai-inner-plan') end
local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end

local function key(x, y, z) return x .. ',' .. y .. ',' .. z end
local function table_or_empty(v) return type(v) == 'table' and v or {} end
local function citizens(own) return try(function() return U().citizens(own) end) or {} end

KEY = 'ai-overseer/inner-bridges'
GAME = GAME or {}
MEM = {}

function forget()
    for id in pairs(MEM) do MEM[id] = nil end
end

local function memo(w)
    if not w.id then return {} end
    MEM[w.id] = MEM[w.id] or {}
    return MEM[w.id]
end

local function defence(name, ...) return D().GAME[name](...) end
function GAME.tick() return try(function() return U().abs_tick() end) or 0 end
function GAME.load() return try(function() return U().site_get(KEY, {}) end) end
function GAME.save(d) return U().site_put(KEY, d, true) end
function GAME.halted() return try(function() return G().ai_halted() end) == true end
-- (the builder's tile says its shape, not whether one can walk there)
local WALK = {FLOOR = true, BOULDER = true, PEBBLES = true, STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true, RAMP = true,
              SHRUB = true, SAPLING = true, TWIG = true}
function GAME.read(...)
    local t = try(defence, 'read', ...)
    if t and t.walk == nil then t.walk = WALK[t.shape] == true end
    return t
end
function GAME.forbid(...) return try(defence, 'forbid', ...) end
function GAME.look(...) return try(defence, 'look', ...) end
function GAME.build(...) return defence('build', ...) end
function GAME.placed(...) return defence('placed', ...) end
function GAME.linked(...) return try(defence, 'linked', ...) end
function GAME.linking(...) return try(defence, 'linking', ...) end
function GAME.up(...) return try(defence, 'up', ...) end
function GAME.moving(...) return try(defence, 'moving', ...) end
function GAME.hold(...) return try(defence, 'hold', ...) ~= false end
function GAME.unbuild(...) return defence('unbuild', ...) end
function GAME.pull(...) return defence('pull', ...) end
function GAME.job(...) return try(defence, 'job', ...) == true end
function GAME.group(...) return try(defence, 'group', ...) end
function GAME.dig(...) return defence('dig', ...) end
function GAME.dangers() return try(defence, 'dangers') end

function GAME.link(lever, bridge)
    local g = G()
    return g.link_lever(lever, bridge, false, nil, g.mechanism_lies)
end

function GAME.mechanisms(lever)
    return try(function()
        local g, pos = G(), lever
        if type(lever) == 'number' then
            local b = df.building.find(lever)
            if not b then return nil end
            pos = {x = b.x1, y = b.y1, z = b.z}
        end
        return #g.free_mechanisms(30, pos, g.mechanism_lies)
    end)
end

function GAME.flood(starts, blocked)
    return try(function()
        local g, set = G(), {}
        g.cache, g.edge_cache = {}, {}
        for _, p in ipairs(blocked or {}) do set[g.key(p.x, p.y, p.z)] = true end
        local seen, n, openings = g.explore(starts, set)
        local out = {}
        for _, o in ipairs(openings or {}) do
            local x, y, z = g.unkey(o.inside)
            out[#out + 1] = {x = x, y = y, z = z, kind = o.kind}
        end
        return {has = function(x, y, z) return seen[g.key(x, y, z)] == true end, n = n, openings = out, seen = seen}
    end)
end

local function count_buildings(side, kind)
    local n = 0
    try(function()
        for _, b in ipairs(df.global.world.buildings.other[kind]) do
            if side.has(b.x1, b.y1, b.z) and b:getBuildStage() >= b:getMaxBuildStage() then
                n = n + 1
            end
        end
    end)
    return n
end

local function count_items(side, kind)
    local n = 0
    try(function()
        for _, it in ipairs(df.global.world.items.other[kind]) do
            local f = it.flags
            if not (f.forbid or f.dump or f.garbage_collect or f.trader) then
                local x, y, z = dfhack.items.getPosition(it)
                if x ~= nil and side.has(x, y, z) then n = n + it.stack_size end
            end
        end
    end)
    return n
end

function GAME.count(side, stock_only)
    -- The well stands over its shaft. A walkable tile next to it gives access.
    local beside = {has = function(x, y, z)
        for dx = -1, 1 do
            for dy = -1, 1 do
                if side.has(x + dx, y + dy, z) then return true end
            end
        end
        return false
    end}
    local beds, wells = count_buildings(side, 'BED'), count_buildings(beside, 'WELL')
    local drink, food, folk = count_items(side, 'DRINK'), 0, 0
    if not stock_only then drink = drink + 20 * wells end        -- a guess for the bridge's supply check
    for _, kind in ipairs({'FOOD', 'MEAT', 'FISH', 'CHEESE', 'PLANT'}) do
        food = food + count_items(side, kind)
    end
    for _, u in ipairs(citizens(false)) do
        if try(function() return side.has(u.pos.x, u.pos.y, u.pos.z) end) then folk = folk + 1 end
    end
    return {beds = beds, food = food, drink = drink, folk = folk, wells = wells}
end

function GAME.floors()
    return try(function()
        local store = B().load_floors()
        return store.floors
    end) or {}
end

function GAME.stairs() return try(function() return B().find_stairs(5) end) or {} end

function GAME.lever_spot(w, sides, ok)
    if not sides or not sides.home then return nil end
    return try(function()
        local starts, g = {}, G()
        for _, u in ipairs(citizens(true)) do
            local p = u.pos
            if sides.home.has(p.x, p.y, p.z) then starts[#starts + 1] = {x = p.x, y = p.y, z = p.z} end
        end
        if #starts == 0 then return nil end
        g.cache, g.edge_cache = {}, {}
        local function allowed(p) return p and sides.home.has(p.x, p.y, p.z) and ok(p) end
        local p = g.lever_spot(starts, w.site)
        if allowed(p) then return p end
        local stride = math.ceil(#starts / 24)
        for i = 1, #starts, stride do
            p = g.lever_spot({starts[i]}, w.site)
            if allowed(p) then return p end
        end
        for i = 1, #starts, stride do
            p = g.lever_spot({starts[i]})
            if allowed(p) then return p end
        end
    end)
end

function GAME.folk()
    local out = {}
    for _, u in ipairs(citizens(false)) do
        local p = try(function()
            local pos, c = u.pos, u.counters2
            return {x = pos.x, y = pos.y, z = pos.z, stays = D().who_stays(u, nil),
                    thirst = c and c.thirst_timer, hunger = c and c.hunger_timer}
        end)
        if p then out[#out + 1] = p end
    end
    return out
end

function GAME.mine_folk()
    return try(function()
        local out = {}
        for _, u in ipairs(U().units_active()) do
            if not dfhack.units.isDead(u) then
                local x, y, z = dfhack.units.getPosition(u)
                if x and x >= 0 and y >= 0 and z >= 0 then
                    out[#out + 1] = {x = x, y = y, z = z}
                end
            end
        end
        return out
    end)
end

function GAME.dist(starts, most, blocked)
    return try(function()
        local g, steps, queue, stop = G(), {}, {}, {}
        for _, p in ipairs(blocked or {}) do stop[key(p.x, p.y, p.z)] = true end
        local function add(x, y, z, n)
            if #queue >= 6000 then return end
            local k = key(x, y, z)
            if stop[k] or steps[k] ~= nil then return end
            local t = g.T(x, y, z)
            if not t or not g.interior(t) then return end
            steps[k] = n
            queue[#queue + 1] = {x = x, y = y, z = z, t = t, n = n}
        end
        for _, p in ipairs(starts) do add(p.x, p.y, p.z, 0) end
        local i = 1
        while i <= #queue and #queue < 6000 do
            local p = queue[i]
            if p.n >= most then break end
            g.moves(p.x, p.y, p.z, p.t, function(x, y, z) add(x, y, z, p.n + 1) end)
            i = i + 1
        end
        return steps
    end)
end

function GAME.items_on(tiles)
    return try(function()
        local on, blocks, seen, n = {}, {}, {}, 0
        for _, p in ipairs(tiles) do on[key(p.x, p.y, p.z)] = true end
        for _, p in ipairs(tiles) do
            local k = key(p.x // 16, p.y // 16, p.z)
            if not blocks[k] then
                blocks[k] = true
                local block = dfhack.maps.getTileBlock(xyz2pos(p.x, p.y, p.z))
                for _, id in ipairs(block and block.items or {}) do
                    if not seen[id] then
                        seen[id] = true
                        local it = df.item.find(id)
                        if it and it.flags.on_ground then
                            local x, y, z = dfhack.items.getPosition(it)
                            if x ~= nil and on[key(x, y, z)] then n = n + 1 end
                        end
                    end
                end
            end
        end
        return n
    end)
end

function GAME.breaches()
    return try(function()
        local out = {}
        for _, e in pairs(G().GATES.entrances) do
            if e.kind == 'cavern' and not (e.sealed or e.deep_road or e.cavern_way) then
                out[#out + 1] = {x = e.x, y = e.y, z = e.z}
            end
        end
        return out
    end) or {}
end

function GAME.neck(w)
    local s = w.site
    if not s.neck then return nil end
    local m = memo(w)
    local k = key(s.x, s.y, s.z) .. ',' .. s.dx .. ',' .. s.dy
    if m.neck_key == k then return m.neck end
    for i = w.neck_at or 1, w.neck_at or 5 do          -- (neck_at: kept in the save before its sides are dug)
        local x, y, z = s.x - i * s.dx, s.y - i * s.dy, s.z
        local a = {x = x - s.dy, y = y + s.dx, z = z}
        local b = {x = x + s.dy, y = y - s.dx, z = z}
        local ta, tb = GAME.read(a.x, a.y, z), GAME.read(b.x, b.y, z)
        if w.neck_at or ta and tb and ta.shape == 'WALL' and tb.shape == 'WALL' then
            m.neck_key, m.neck = k, {door = {x = x, y = y, z = z}, sides = {a, b}, at = i}
            return m.neck
        end
    end
end

local function door(p)
    return try(function()
        local b = dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z))
        if b and b:getType() == df.building_type.Door then return b end
    end)
end

function GAME.door_at(p) return door(p) ~= nil end
function GAME.take_door(p)
    local b = door(p)
    return b ~= nil and try(function() return dfhack.buildings.deconstruct(b) end) ~= nil
end

local function by_id(records, id)
    if id == nil then return nil end
    for _, r in pairs(records or {}) do
        if type(r) == 'table' and r.id == id then return r end
    end
    local r = records and records[id]
    if type(r) == 'table' and r.id == nil then return r end
end

function GAME.neck_open(w)
    return try(function()
        local b, s = B(), w.site
        local store = b.load_floors()
        local floor = by_id(store.floors, s.floor)
        local run = floor and by_id(floor.runs, s.run)
        if not run then return nil end
        run.neck = false
        return b.save_floors(store)
    end)
end

-- The hall's own project, or (z given) any digging on that level: a widening, a link, a stair's sides change the ground there.
function GAME.project_open(pid, z)
    return try(function()
        for _, p in ipairs(B().load_projects().list or {}) do
            if p.phase ~= 'done' and p.phase ~= 'cancelled' then
                if pid ~= nil and p.id == pid then return true end
                if z ~= nil and p.phase == 'dig' and (p.z == z or p.stair_work) then return true end
            end
        end
        return false
    end) == true
end

function GAME.keep_off(tiles)
    local set = tiles and {}
    for _, p in ipairs(tiles or {}) do set[key(p.x, p.y, p.z)] = true end
    return U().dig_keep_off('inner bridges', set, 'the wall beside a bridge inside the fort')
end

function GAME.say(text)
    return dfhack.gui.showAnnouncement('AI Overseer: ' .. text, COLOR_LIGHTCYAN, false)
end

-- (never sealed in) a bridge of ours that stands raised and is in no record: taken down. d nil: a newer version's record
function GAME.strays(d)
    return try(function()
        local n = 0
        for _, b in ipairs(df.global.world.buildings.other.BRIDGE) do
            if b.name == 'AI inner bridge' and GAME.up({b = b}) then
                local known = false
                for _, w in ipairs(d and d.list or {}) do
                    for _, p in ipairs(P().span(w.site).tiles) do
                        known = known or p.z == b.z and p.x >= b.x1 and p.x <= b.x2 and p.y >= b.y1 and p.y <= b.y2
                    end
                end
                if not known and GAME.unbuild({b = b}) then n = n + 1 end
            end
        end
        return n
    end) or 0
end

local function integer(v) return math.tointeger(tonumber(v)) end
local function tick(v) local n = integer(v); if n and n >= 0 then return n end end
local function positive(v) local n = integer(v); if n and n > 0 then return n end end
local function text(v) if type(v) == 'string' and v ~= '' then return v end end
local function yes(v) if v == true then return true end end

local function point(p)
    if type(p) ~= 'table' then return nil end
    local x, y, z = tick(p.x), tick(p.y), tick(p.z)
    if x and y and z then return {x = x, y = y, z = z} end
end

local function string_map(v, clean)
    local out = {}
    for k, a in pairs(table_or_empty(v)) do
        if type(k) == 'string' then out[k] = clean(a) end
    end
    return out
end

local function list_values(v)
    local source, indices, out = table_or_empty(v), {}, {}
    for k in pairs(source) do
        if positive(k) then indices[#indices + 1] = k end
    end
    table.sort(indices)
    for _, k in ipairs(indices) do out[#out + 1] = source[k] end
    return out
end

local function clean_work(r, site)
    local test, order, recent = table_or_empty(r.test), table_or_empty(r.order), {}
    for _, t in ipairs(list_values(r.recent)) do
        if tick(t) then recent[#recent + 1] = t end
    end
    return {
        id = positive(r.id), who = text(r.who) or 'asked', set = text(r.set), site = site, since = tick(r.since) or 0,
        lever = point(r.lever), linked_seen = yes(r.linked_seen), tries = string_map(r.tries, tick),
        skip = string_map(r.skip, yes), link_jobs = tick(r.link_jobs) or 0, judged = tick(r.judged),
        test = (test.p == 'raise' or test.p == 'lower') and tick(test.at)
            and {p = test.p, at = tick(test.at), tries = positive(test.tries) or 1} or nil,
        tested = tick(r.tested), moved = tick(r.moved), recent = recent, moves = tick(r.moves) or 0,
        downs = tick(r.downs) or 0, given_up = text(r.given_up), neck_done = yes(r.neck_done) or text(r.neck_done),
        order = type(order.up) == 'boolean' and tick(order.tick)
            and {up = order.up, why = text(order.why) or 'an order', tick = tick(order.tick)} or nil,
        round = yes(r.round), neck_at = positive(r.neck_at), seen_breach = string_map(r.seen_breach, integer),
    }
end

function load()
    local raw = GAME.load()
    if raw == nil then return nil, 'the record can\'t be read' end
    raw = table_or_empty(raw)
    if (tonumber(raw.v) or 0) > 1 then return nil, 'a newer record' end
    local switches = table_or_empty(raw.switches)
    local d = {v = 1, next = positive(raw.next) or 1, switches = {on = switches.on == true, raise = switches.raise == true},
               list = {}, no = {}}
    d.no = string_map(raw.no, function(r)
        if type(r) == 'table' and text(r.why) and tick(r.tick) then
            return {at = text(r.at), why = r.why, tick = tick(r.tick), n = positive(r.n) or 1}
        end
    end)
    local used, plan = {}, P()
    for _, r in ipairs(list_values(raw.list)) do
        local site = type(r) == 'table' and try(plan.clean_site, r.site)
        if site then
            local w = clean_work(r, site)
            if w.id and not used[w.id] then
                used[w.id] = true
                d.next = math.max(d.next, w.id + 1)
            else
                w.id = nil
            end
            d.list[#d.list + 1] = w
        end
    end
    for _, w in ipairs(d.list) do
        if not w.id then w.id, d.next = d.next, d.next + 1 end
    end
    return d
end

function save(d) return GAME.save(d) end

function layout(w, span)
    span = span or P().span(w.site)
    return {digs = {}, lever = true, pieces = {
        {n = 'bridge', p = 1, kind = 'Bridge', mode = 'build', text = span.text, x = span.x, y = span.y, z = w.site.z,
         w = span.w, h = span.h, name = 'AI inner bridge', must = true},
        {n = 'lever', p = 1, spot = true, kind = 'Trap', trap = 'Lever', mode = 'build', text = 'Tl',
         name = 'AI inner lever', must = true},
    }}
end

function pieces(w)
    local span = P().span(w.site)
    local l = layout(w, span)
    local br, lv = GAME.look(l.pieces[1]), nil
    if w.lever then
        local p = l.pieces[2]
        p.x, p.y, p.z = w.lever.x, w.lever.y, w.lever.z
        lv = GAME.look(p)
    end
    local built = br and br.built and lv and lv.built
    if not built then w.tested, w.test, w.round = nil, nil, nil end
    local works = built and w.linked_seen and GAME.linked(lv.id, br.id)
    return {br = br, lv = lv, works = not not works, span = span}
end

function members(d, w)
    if not w.set then return {w} end
    local out, found = {}, false
    for _, other in ipairs(d.list) do
        if other == w or (w.id and other.id == w.id) then
            out[#out + 1], found = w, true
        elseif other.set == w.set and not other.given_up then
            out[#out + 1] = other
        end
    end
    if not found then out[#out + 1] = w end
    return out
end

function set_tiles(d, w)
    local out, seen, plan = {}, {}, P()
    for _, other in ipairs(members(d, w)) do
        for _, p in ipairs(plan.span(other.site).tiles) do
            local k = key(p.x, p.y, p.z)
            if not seen[k] then
                seen[k], out[#out + 1] = true, p
            end
        end
    end
    return out
end

function sides(d, w, fresh)
    local s, m, now = w.site, memo(w), GAME.tick()
    local tiles = set_tiles(d, w)
    local marks = {key(s.x, s.y, s.z), s.dx, s.dy, s.half, tostring(s.even), s.home or 'near'}
    for _, p in ipairs(tiles) do marks[#marks + 1] = key(p.x, p.y, p.z) end
    local k = table.concat(marks, '|')
    local cached = m.sides
    if not fresh and cached and m.sides_key == k and now >= cached.at and now - cached.at < 1200 then
        return cached
    end
    local span = P().span(s)
    local near, far = GAME.flood(span.near, tiles), GAME.flood(span.far, tiles)
    if not near or not far then return nil end
    if s.home == 'far' then near, far = far, near end
    m.sides_key, m.sides = k, {home = near, far = far, at = now}
    return m.sides
end
