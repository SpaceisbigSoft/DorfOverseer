-- Read the map and check planned or standing waterworks.
--@ module = true
VERSION_MARK = '0.110.0'

local KEY = 'ai-overseer/water_safe'
local SOLID, FLOOR, FALL = 0, 1, 2
local BODY_TILES = 20000
local DAY, MEND_DAYS, RETRY_DAYS = 1200, 28, 7

GAME = GAME or {}
if GAME.B == nil then GAME.B = function() return reqscript('ai-builder') end end
if GAME.W == nil then GAME.W = function() return reqscript('ai-waterworks') end end
if GAME.L == nil then GAME.L = function() return reqscript('ai-lake-cistern') end end
if GAME.core == nil then GAME.core = function() return reqscript('ai-water-safe') end end
if GAME.sim == nil then GAME.sim = function() return reqscript('ai-watersim') end end

if GAME.T == nil then
    function GAME.T(x, y, z)
        local ok, tile = pcall(function() return GAME.B().tile_info(x, y, z) end)
        if ok then return tile end
    end
end

if GAME.size == nil then GAME.size = function() return dfhack.maps.getTileSize() end end
if GAME.now == nil then GAME.now = function() return GAME.B().now_tick() end end
if GAME.group == nil then
    function GAME.group(x, y, z)
        return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) or 0
    end
end

if GAME.homes == nil then
    function GAME.homes()
        local counts = {}
        local best, most = nil, 0
        for _, citizen in ipairs(dfhack.units.getCitizens(true)) do
            local x, y, z = dfhack.units.getPosition(citizen)
            local group = GAME.group(x, y, z)
            if group ~= 0 then
                local count = (counts[group] or 0) + 1
                counts[group] = count
                if count > most or (count == most and group < best) then
                    best, most = group, count
                end
            end
        end
        return best and {[best] = true} or {}
    end
end

if GAME.building == nil then
    function GAME.building(x, y, z)
        return dfhack.buildings.findAtTile(xyz2pos(x, y, z))
    end
end

local function built(building)
    return building and building:getBuildStage() == building:getMaxBuildStage()
end

-- (no building is trusted to hold water: a workshop lets it by, a door or a gate can stand open)
if GAME.gate_open == nil then
    function GAME.gate_open(x, y, z)
        local building = GAME.building(x, y, z)
        if not building or not df.building_floodgatest:is_instance(building) or not built(building) then
            return nil
        end
        return not building.gate_flags.closed
    end
end

if GAME.load == nil then GAME.load = function() return reqscript('ai-util').site_get(KEY, {}) end end
if GAME.save == nil then GAME.save = function(d) reqscript('ai-util').site_put(KEY, d) end end
if GAME.log == nil then GAME.log = function(s) print('[ai-water-safe] ' .. s) end end

local MODE, TODO, ASK_TICK, BODY_TICK
local asks, bodies = {}, {}

local function state()
    return GAME.load() or {}
end

function mode()
    if MODE == nil then MODE = {on = state().on ~= false} end
    return MODE
end

function set(a, dry_run)
    local setting = {on = a.on}
    if not dry_run then
        local d = state()
        d.on = setting.on
        GAME.save(d)
        MODE = setting
    end
    return {ok = true, water_safe = {on = setting.on}, dry_run = dry_run or nil}
end

local function key(x, y, z)
    return x .. ',' .. y .. ',' .. z
end

local function memo_at(read)
    local cache, missing = {}, {}
    return function(x, y, z)
        local k = key(x, y, z)
        local v = cache[k]
        if v == nil then
            v = read(x, y, z)
            if v == nil then v = missing end
            cache[k] = v
        end
        if v ~= missing then return v end
    end
end

local function map_reads()
    local width, height, levels, homes
    local function size()
        if width == nil then width, height, levels = GAME.size() end
        return width, height, levels
    end
    return {
        T = memo_at(GAME.T),
        building = memo_at(GAME.building),
        inside = function(x, y, z)
            local w, h, l = size()
            return x >= 0 and x < w and y >= 0 and y < h and z >= 0 and z < l
        end,
        edge = function(x, y)
            local w, h = size()
            return x == 0 or x == w - 1 or y == 0 or y == h - 1
        end,
        home_group = memo_at(function(x, y, z)
            if homes == nil then homes = GAME.homes() end
            return homes[GAME.group(x, y, z)] == true
        end),
    }
end

local shapes = {
    FLOOR = FLOOR, RAMP = FLOOR, STAIR_UP = FLOOR, SHRUB = FLOOR, SAPLING = FLOOR,
    PEBBLES = FLOOR, BOULDER = FLOOR, FORTIFICATION = FLOOR, BROOK_TOP = FLOOR,
    EMPTY = FALL, RAMP_TOP = FALL, STAIR_DOWN = FALL, STAIR_UPDOWN = FALL,
}

local function liquid(t)
    return t and t.liquid and t.liquid ~= 0 and (t.depth == nil or t.depth > 0)
end

local function view(own, o, reads, core)
    local class = memo_at(function(x, y, z)
        local t = reads.T(x, y, z)
        local shape = t and shapes[t.shape]
        if not shape or (liquid(t) and not own[key(x, y, z)]) then return SOLID end
        return shape
    end)

    local function tile(x, y, z)
        if not reads.inside(x, y, z) then return FLOOR, true end
        local shape = class(x, y, z)
        if shape ~= SOLID and reads.edge(x, y) then return FLOOR, true end
        return shape, false
    end

    local dwarf = memo_at(function(x, y, z)
        if not reads.inside(x, y, z) or class(x, y, z) == SOLID or not reads.home_group(x, y, z) then
            return nil
        end
        return reads.T(x, y, z).outside and 'out' or 'in'
    end)

    local may_wall = memo_at(function(x, y, z)
        if not reads.inside(x, y, z) then return false end
        local t = reads.T(x, y, z)
        return t ~= nil and t.shape == 'FLOOR' and not reads.building(x, y, z)
            and core.way_out(o, x, y, z)
    end)
    return tile, dwarf, may_wall
end

local directions = {
    {1, 0, 0}, {-1, 0, 0}, {0, 1, 0}, {0, -1, 0}, {0, 0, 1}, {0, 0, -1},
}

local function measure_body(src, reads, now)
    if now ~= BODY_TICK then BODY_TICK, bodies = now, {} end
    local start = key(src.x, src.y, src.z)
    if bodies[start] then return bodies[start] end

    local result = {top = src.z, units = 0, endless = false}
    local queue, seen = {}, {}
    local function add(x, y, z)
        if not reads.inside(x, y, z) then return end
        local k = key(x, y, z)
        if seen[k] then return end
        seen[k] = true
        local t = reads.T(x, y, z)
        if t and (t.material == 'FROZEN_LIQUID' or (liquid(t) and not t.magma)) then
            queue[#queue + 1] = {x = x, y = y, z = z, tile = t}
        end
    end

    add(src.x, src.y, src.z)
    local index, unknown = 1, #queue == 0
    while index <= #queue do
        local cell = queue[index]
        local t = cell.tile
        result.top = math.max(result.top, cell.z)
        if t.material == 'FROZEN_LIQUID' then
            unknown = true
        else
            result.units = result.units + (t.depth or 7)
        end
        if t.material == 'RIVER' or t.material == 'BROOK' or reads.edge(cell.x, cell.y) then
            result.endless = true
        end
        if index == BODY_TILES then
            result.endless = true
            break
        end
        if #queue < BODY_TILES then
            for _, step in ipairs(directions) do
                add(cell.x + step[1], cell.y + step[2], cell.z + step[3])
                if #queue == BODY_TILES then break end
            end
        end
        index = index + 1
    end
    if unknown then
        result.units, result.endless = nil, true
    elseif result.units > 3000 then
        result.endless = true
    end
    result.tiles = #queue
    bodies[start] = result
    return result
end

function body(src)
    return measure_body(src, map_reads(), GAME.now())
end

local function need_table(value, field)
    if type(value) ~= 'table' then error('missing or invalid ' .. field, 0) end
    return value
end

local function integer(value, field)
    local n = type(value) == 'number' and math.tointeger(value)
    if not n then error('missing or invalid ' .. field, 0) end
    return n
end

local function point(value, field, z)
    local p = need_table(value, field)
    return {x = integer(p.x, field .. '.x'), y = integer(p.y, field .. '.y'), z = z or integer(p.z, field .. '.z')}
end

local function named_gate(p, name)
    return {x = p.x, y = p.y, z = p.z, name = name}
end

local function read_plan(kind, p, reads, now, core, drain_preview)
    need_table(p, 'plan')
    local o = {tag = kind, open = {}, sources = {}, gates = {}}
    local own = {}

    local function open(at, shape, mouth, force)
        local k = key(at.x, at.y, at.z)
        local cell = own[k]
        if not cell then
            cell = {x = at.x, y = at.y, z = at.z, shape = shape}
            own[k] = cell
            o.open[#o.open + 1] = cell
        elseif shape == 'fall' or force then
            cell.shape = shape
        end
        if mouth then cell.mouth = true end
    end

    local function run(cells, field, z)
        need_table(cells, field)
        if #cells == 0 then error('empty ' .. field, 0) end
        for _, cell in ipairs(cells) do open(point(cell, field, z), 'floor') end
    end

    local function digs(cells, field)
        for _, cell in ipairs(need_table(cells, field)) do
            local at = point(cell, field)
            local text = cell.text
            local falls = text == 'h' or text == 'i' or text == 'j'
            open(at, falls and 'fall' or 'floor')
        end
    end

    local src
    if kind == 'cistern' then
        local room = need_table(p.cistern, 'cistern')
        local z = integer(room.z, 'cistern.z')
        local zi = p.intake_z == nil and z or integer(p.intake_z, 'intake_z')
        local x1, x2 = integer(room.x1, 'cistern.x1'), integer(room.x2, 'cistern.x2')
        local y1, y2 = integer(room.y1, 'cistern.y1'), integer(room.y2, 'cistern.y2')
        if x1 > x2 or y1 > y2 then error('invalid cistern bounds', 0) end
        for y = y1, y2 do
            for x = x1, x2 do open({x = x, y = y, z = z}, 'floor') end
        end
        open(point(p.well, 'well'), 'fall', true)
        run(p.tunnel_path, 'tunnel_path', zi)
        if p.shaft ~= nil then
            local shaft = point(p.shaft, 'shaft', z)
            open(shaft, 'floor')
            for level = z + 1, zi do open({x = shaft.x, y = shaft.y, z = level}, 'fall') end
        end
        local drain = drain_preview or p.drain
        if drain then
            o.overflow, o.grace = {}, 100  -- the safety trial's guess for a gate's closing delay
            for _, part in ipairs({drain.basin, drain.drain, drain.overflow}) do
                for _, cell in ipairs(part) do
                    local at = point(cell, 'cistern drain cell')
                    local t = reads.T(at.x, at.y, at.z)
                    local mouth = part == drain.overflow
                    if mouth then o.overflow[#o.overflow + 1] = at end
                    local shape = t and t.shape
                    local wanted = cell.shape == 'fall' and FALL or FLOOR
                    local dug = shapes[shape] == wanted and not (t.aquifer or t.building or shape:find('^STAIR'))
                    if not (dug or (mouth and drain_preview and shape == 'WALL')) then
                        error('the cistern drain is not dug as planned', 0)
                    end
                    open(at, cell.shape)
                end
            end
        end
        o.gates[1] = named_gate(point(p.floodgate, 'floodgate', zi), 'its gate')
        o.plug = point(p.plug, 'plug', zi)
        o.lever = point(p.lever, 'lever')
        src = point(p.water, 'water', zi)
    elseif kind == 'reserve' then
        local x, y = integer(p.x, 'x'), integer(p.y, 'y')
        local zw, zr = integer(p.zw, 'zw'), integer(p.zr, 'zr')
        local zb = p.zb == nil and zr or integer(p.zb, 'zb')
        for yy = y - 2, y + 2 do
            for xx = x - 2, x + 2 do open({x = xx, y = yy, z = zb}, 'floor') end
        end
        run(p.tunnel, 'tunnel', zr)
        if p.seal ~= nil then open(point(p.seal, 'seal', zr), 'floor') end
        if p.land ~= nil then
            local land = need_table(p.land, 'land')
            if land.x ~= nil or land.y ~= nil then land = {land} end
            for _, cell in ipairs(land) do open(point(cell, 'land', zr), 'floor') end
        end
        local stair = point(p.stair, 'stair', zb)
        for level = zb + 1, zw - 1 do open({x = stair.x, y = stair.y, z = level}, 'fall') end
        for level = zb + 1, zw do open({x = x, y = y, z = level}, 'fall', level == zw) end
        o.gates[1] = named_gate(point(p.gate, 'gate', zr), 'its gate')
        o.plug = point(p.plug, 'plug', zr)
        o.lever = point(p.lever, 'lever', zw)
        src = point(p.water, 'water', zr)
    elseif kind == 'moat' or kind == 'irrigation' or kind == 'pump' or kind == 'mist' then
        for _, cell in ipairs(need_table(p.tiles, 'tiles')) do open(point(cell, 'tiles'), 'floor') end
        if kind == 'mist' then
            for _, phase in ipairs(need_table(p.phases, 'phases')) do
                digs(need_table(phase, 'phase').cells, 'phase.cells')
            end
            o.gates[1] = named_gate(point(p.gate2, 'gate2'), 'gate A')
            o.gates[2] = named_gate(point(p.gate, 'gate'), 'gate B')
            o.grace = 100
            src = point(p.src, 'src')
        else
            if p.dig ~= nil then digs(p.dig, 'dig') end
            if p.dig2 ~= nil then digs(p.dig2, 'dig2') end
            o.gates[1] = named_gate(point(p.gate, 'gate'), 'its gate')
            src = point(p.river or p.src, 'river or src')
        end
        o.plug = point(p.plug, 'plug')
        o.lever = point(p.lever, 'lever')
        open(o.plug, 'floor', false, true)
    else
        error('unknown water work ' .. tostring(kind), 0)
    end

    if kind == 'cistern' or kind == 'reserve' then
        if p.gate2 then
            o.gates[2] = named_gate(point(p.gate2, 'second gate'), 'second gate')
            o.gates[1].name = 'first gate'
            o.lever2 = point(p.lever2, 'second lever')
        end
        if p.gate2 or p.check_stuck then o.grace = 100 end   -- same closing delay as the mist work (a guess)
    end

    local water = measure_body(src, reads, now)
    local top = water.top > src.z and math.max(src.z, water.top - 1) or src.z - 1
    if kind == 'moat' then
        o.splash = 4
        if p.pressure_top ~= nil then top = math.max(top, integer(p.pressure_top, 'pressure_top')) end
    end
    local inlet = {x = src.x, y = src.y, z = src.z, top = top}
    if not water.endless then inlet.units = water.units end
    o.sources[1] = inlet
    own[key(src.x, src.y, src.z)] = true

    o.sim = GAME.sim()
    o.tile, o.dwarf, o.may_wall = view(own, o, reads, core)
    local aquifers = core.sweep(o.open, function(x, y, z)
        if not reads.inside(x, y, z) then return nil end
        local t = reads.T(x, y, z)
        if t and t.shape == 'WALL' and t.aquifer then return 'aquifer' end
    end)
    for _, aquifer in ipairs(aquifers) do o.sources[#o.sources + 1] = aquifer end
    return o
end

function read_work(kind, p)
    local ok, value = pcall(function()
        return read_plan(kind, p, map_reads(), GAME.now(), GAME.core())
    end)
    if ok then return value end
    return nil, tostring(value)
end

function preview_drain(p, design)
    local core = GAME.core()
    local options = read_plan('cistern', p, map_reads(), GAME.now(), core, design)
    return core.check(options).ok
end

local function optional(fn, ...)
    local ok, value = pcall(fn, ...)
    if ok then return value end
end

local function error_words(value)
    local ok, words = pcall(tostring, value)
    return ok and type(words) == 'string' and words or 'unknown error'
end

local function evaluate(kind, p, reads, now, repair)
    local ok, o, r, core = pcall(function()
        local c = GAME.core()
        local work = read_plan(kind, p, reads, now, c)
        local result = c.check(work)
        if type(result) ~= 'table' or type(result.ok) ~= 'boolean' then
            error('invalid check result', 0)
        end
        if type(result.cases) ~= 'table' then
            if not result.ok and type(result.why) == 'string' then
                local words = result.why:match('^the check broke: (.*)$')
                if words then error(words, 0) end
            end
            error('invalid check result', 0)
        end
        return work, result, c
    end)
    if not ok then return nil, error_words(o) end

    local extra = {result = r}
    if repair and not r.ok then extra.mend = optional(core.mend, o, r, o.may_wall) end
    local function home(x, y, z) return o.dwarf(x, y, z) ~= nil end
    extra.lever = optional(core.lever, o, r, o.lever, home)
    if o.lever2 then
        extra.lever2 = optional(core.lever, o, r, o.lever2, home)
        if r.ok and not (extra.lever and extra.lever.ok and extra.lever2 and extra.lever2.ok) then
            r.ok, r.why = false, 'both intake levers must stand on dry, reachable ground'
        end
    end
    extra.parts = optional(core.parts, o, r)
    return {work = o, extra = extra}
end

local function notes(extra)
    local words = {}
    local parts = extra.parts or {}
    if not parts.break_ then words[#words + 1] = 'no pressure break' end
    if not parts.overflow then words[#words + 1] = 'no overflow' end
    if not parts.drain then words[#words + 1] = 'no drain' end
    if not extra.lever or not extra.lever.ok then words[#words + 1] = 'lever not reached' end
    if #words > 0 then return table.concat(words, '; ') end
end

local function same(a, b)
    if a == b then return true end
    if type(a) ~= 'table' or type(b) ~= 'table' then return false end
    for k, v in pairs(a) do
        if not same(v, b[k]) then return false end
    end
    for k in pairs(b) do
        if a[k] == nil then return false end
    end
    return true
end

local function save_work(d, kind, before, after)
    if before then
        local old, new = {}, {}
        for k, v in pairs(before) do if k ~= 'at' then old[k] = v end end
        for k, v in pairs(after) do if k ~= 'at' then new[k] = v end end
        if same(old, new) then return end
    end
    d.works = d.works or {}
    d.works[kind] = after
    GAME.save(d)
    if not before or before.ok ~= after.ok or before.why ~= after.why then
        GAME.log(kind .. ': ' .. (after.why or 'the water check passed'))
    end
end

local function record(checked, broken, before, now)
    if broken then
        return {
            ok = false, at = now, why = 'the water check broke: ' .. broken, broken = broken,
            walls = before and before.walls, wall_from = before and before.wall_from,
        }
    end
    local r = checked.extra.result
    local entry = {ok = r.ok, at = now, case = r.case, at_tile = r.at}
    if r.ok then
        entry.words = notes(checked.extra)
    else
        entry.why = 'the water check: ' .. (r.why or 'unsafe water')
        entry.walls = before and before.walls
        entry.wall_from = before and before.wall_from
    end
    return entry
end

local function accepted(value)
    return value ~= false and (type(value) ~= 'table' or value.ok ~= false)
end

local function order_walls(walls, entry, reads, now)
    local remembered = {}
    local history = {}
    for _, previous in ipairs(entry.walls or {}) do
        local wall = {x = previous.x, y = previous.y, z = previous.z, attempt = previous.attempt}
        history[#history + 1] = wall
        remembered[key(wall.x, wall.y, wall.z)] = wall
    end

    for _, at in ipairs(walls) do
        local k = key(at.x, at.y, at.z)
        local wall = remembered[k]
        if not wall then
            wall = {x = at.x, y = at.y, z = at.z}
            remembered[k] = wall
            history[#history + 1] = wall
        end
        if not wall.attempt or now - wall.attempt >= RETRY_DAYS * DAY then
            local t = reads.T(wall.x, wall.y, wall.z)
            if t and t.shape ~= 'WALL' and not reads.building(wall.x, wall.y, wall.z) then
                wall.attempt = now
                entry.wall_from = entry.wall_from or now
                pcall(function()
                    GAME.B().designate({{x = wall.x, y = wall.y, text = 'Cw'}}, wall.z, 'build')
                end)
            end
        end
    end
    entry.walls = history
end

local function plan_points(kind, p)
    if type(p) ~= 'table' then return {} end

    local function coords(at)
        if type(at) == 'table' then return {x = at.x, y = at.y, z = at.z} end
    end

    local level
    if kind == 'cistern' then
        level = p.intake_z
        if level == nil and type(p.cistern) == 'table' then level = p.cistern.z end
    elseif kind == 'reserve' then
        level = p.zr
    end
    return {
        plug = coords(p.plug), gate = coords(p[kind == 'cistern' and 'floodgate' or 'gate']),
        gate2 = coords(p.gate2), lever2 = coords(p.lever2), check_stuck = p.check_stuck, level = level,
    }
end

local function broken_answer(kind, words)
    local why
    if kind ~= 'cistern' and kind ~= 'reserve' then why = 'the water check broke: ' .. words end
    return why, {broken = words}
end

local function ask_work(kind, p, opts)
    opts = opts or {}
    if not mode().on and not opts.required then return nil end
    local now = GAME.now()
    if now ~= ASK_TICK then ASK_TICK, asks = now, {} end
    local reads = map_reads()
    local points = plan_points(kind, p)
    local cached = asks[kind]
    if not cached or not rawequal(cached.plan, p) or not same(cached.points, points) or cached.drain ~= p.drain then
        local checked, broken = evaluate(kind, p, reads, now, true)
        cached = {plan = p, points = points, drain = p.drain, checked = checked, broken = broken}
        asks[kind] = cached
    end
    local checked, broken = cached.checked, cached.broken
    local d = state()
    local before = d.works and d.works[kind]
    local entry = record(checked, broken, before, now)

    local why, extra
    if broken then
        why, extra = broken_answer(kind, broken)
    else
        extra = checked.extra
        if not entry.ok then
            local walls = extra.mend and extra.mend.walls
            local expired = entry.wall_from and now - entry.wall_from >= MEND_DAYS * DAY
            if walls and #walls > 0 and not expired then
                if not opts.dry_run then order_walls(walls, entry, reads, now) end
                local first = walls[1]
                entry.why = entry.why .. ('; a wall is being built at %d %d %d'):format(first.x, first.y, first.z)
            else
                entry.why = entry.why .. ': the work stays dry'
            end
            why = entry.why
        end
    end
    if not opts.dry_run then save_work(d, kind, before, entry) end
    return why, extra
end

function ask(kind, p, opts)
    local ok, why, extra = pcall(ask_work, kind, p, opts)
    if ok then return why, extra end
    return broken_answer(kind, error_words(why))
end

local cistern_stages = {filling = true, hole = true, well = true, done = true}
local reserve_stages = {filling = true, done = true, drain = true, down = true, wall = true, unwall = true}
local work_stages = {filling = true, drying = true, finishing = true, done = true, held = true}
local work_kinds = {moat = true, irrigation = true, pump = true, mist = true}

local function queue_standing()
    local queue = {}
    local function add(kind, d, stages)
        if type(d) == 'table' and d.plan ~= nil and stages[d.stage] then
            queue[#queue + 1] = {kind = kind, data = d}
        end
    end
    pcall(function() add('cistern', GAME.B().load_cistern(), cistern_stages) end)
    pcall(function() add('reserve', GAME.L().load_state(), reserve_stages) end)
    pcall(function()
        local d = GAME.W().load_state()
        for _, work in pairs(d and d.works or {}) do
            if type(work) == 'table' then
                local kind = work.kind or (type(work.plan) == 'table' and work.plan.kind)
                if work_kinds[kind] then add(kind, work, work_stages) end
            end
        end
    end)
    return queue
end

local function shut(item, work, why)
    local kind = item.kind
    for _, gate in ipairs(work.gates) do
        if optional(GAME.gate_open, gate.x, gate.y, gate.z) == true then
            if kind == 'cistern' then return accepted(GAME.B().cistern_shut(false)) end
            if kind == 'reserve' then return accepted(GAME.B().pull(item.data.lever_id, true)) end
            return accepted(GAME.W().step(kind, {shut = true, why = why}))
        end
    end
end

local function look_at(item)
    local kind, now = item.kind, GAME.now()
    local checked, broken = evaluate(kind, item.data.plan, map_reads(), now, false)
    local d = state()
    local before = d.works and d.works[kind]
    local entry = record(checked, broken, before, now)
    entry.standing = true
    if checked and not entry.ok and optional(shut, item, checked.work, entry.why) then
        entry.shut = true
    end
    save_work(d, kind, before, entry)
end

function begin()
    TODO, MODE, ASK_TICK, BODY_TICK = nil, nil, nil, nil
    asks, bodies = {}, {}
end

function standing(S)
    local setting = optional(mode)
    if not setting or not setting.on then return nil end
    if TODO == nil then TODO = queue_standing() end
    local item = table.remove(TODO, 1)
    if not item then return nil end
    pcall(look_at, item)
    return item.kind
end

function report()
    local works = {}
    for kind, entry in pairs(state().works or {}) do
        works[kind] = {
            ok = entry.ok, why = entry.why, case = entry.case, words = entry.words,
            walls = #(entry.walls or {}), standing = entry.standing, shut = entry.shut, broken = entry.broken,
        }
    end
    return {on = mode().on, works = works, todo = TODO and #TODO or nil}
end
