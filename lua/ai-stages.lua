--@ module = true
-- Checks one proposed cut against a tile reader before the work is ordered.

local order = {'WATER', 'SUPPORT', 'AIR', 'WAY'}
local codes = {WATER = true, SUPPORT = true, AIR = true, WAY = true}

local dig_keys = {d = 'dig', h = 'channel', r = 'ramp', u = 'up', j = 'down', i = 'updown'}
local build_keys = {Cw = 'wall', Cf = 'floor', Cu = 'up', Cd = 'down', Cx = 'updown'}
local shapes = {
    dig = 'FLOOR', channel = 'EMPTY', ramp = 'RAMP', up = 'STAIR_UP',
    down = 'STAIR_DOWN', updown = 'STAIR_UPDOWN', wall = 'WALL', floor = 'FLOOR',
}
local stairs = {STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}
local trunks = {TREE = true, TREE_SHAPE = true, TRUNK = true, TRUNK_BRANCH = true, TREE_TRUNK = true}
local walking = {
    FLOOR = true, STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true, RAMP = true,
    BOULDER = true, PEBBLES = true, SHRUB = true, SAPLING = true, BROOK_TOP = true,
}
local sides = {{0, -1}, {-1, 0}, {1, 0}, {0, 1}}

local timed_out = {}
local read_limit = {}
local states = setmetatable({}, {__mode = 'k'})

local function field(t, name)
    if type(t) == 'table' then return rawget(t, name) end
end

local function integer(n)
    if type(n) == 'number' then return math.tointeger(n) end
end

local function offset(n, d)
    n = integer(n)
    if not n then return nil end
    if d > 0 and n > math.maxinteger - d then return nil end
    if d < 0 and n < math.mininteger - d then return nil end
    return n + d
end

local function indices(list)
    local out = {}
    if type(list) == 'table' then
        for k in next, list do
            if integer(k) and k > 0 then out[#out + 1] = k end
        end
        table.sort(out)
    end
    return out
end

local function copy(t)
    local out = {}
    if type(t) == 'table' then
        for k, v in next, t do out[k] = v end
    end
    return out
end

local function make_key()
    local xs, last = {}, 0
    return function(x, y, z)
        x, y, z = integer(x), integer(y), integer(z)
        if not (x and y and z) then return nil end
        local ys = xs[x]
        if not ys then
            ys = {}
            xs[x] = ys
        end
        local zs = ys[y]
        if not zs then
            zs = {}
            ys[y] = zs
        end
        local id = zs[z]
        if not id then
            last = last + 1
            id = last
            zs[z] = id
        end
        return id
    end
end

local function put(list, positions, id, cell)
    local i = positions[id] or #list + 1
    positions[id], list[i] = i, cell
end

local function parse_key(text)
    if type(text) ~= 'string' then return nil end
    local op = build_keys[text]
    if op then return op, 1, 1 end
    op = dig_keys[text:sub(1, 1)]
    if not op then return nil end

    local suffix = text:sub(2)
    if suffix:match('^[1-7]') then suffix = suffix:sub(2) end
    if suffix == '' then return op, 1, 1 end
    local w, h = suffix:match('^%((%d+)x(%d+)%)$')
    w, h = math.tointeger(w), math.tointeger(h)
    if w and h and w > 0 and h > 0 then return op, w, h end
end

function op_of(text)
    local op = parse_key(text)
    return op
end

function cells_of(list, z, ax, ay, extra)
    local out, positions, key = {}, {}, make_key()
    ax = ax == nil and 0 or integer(ax)
    ay = ay == nil and 0 or integer(ay)
    if not (ax and ay) then return out end

    for _, i in ipairs(indices(list)) do
        local src = rawget(list, i)
        local op, w, h = parse_key(field(src, 'text'))
        local x, y = offset(field(src, 'x'), ax), offset(field(src, 'y'), ay)
        local level = field(src, 'z')
        if level == nil then level = z end
        level = integer(level)
        if op and x and y and level and offset(x, w - 1) and offset(y, h - 1) then
            for dy = 0, h - 1 do
                for dx = 0, w - 1 do
                    local cell = copy(extra)
                    cell.x, cell.y, cell.z, cell.op = x + dx, y + dy, level, op
                    put(out, positions, key(cell.x, cell.y, level), cell)
                end
            end
        end
    end
    return out
end

local function tree(t)
    local material = field(t, 'material')
    return material == 'TREE' or material == 'MUSHROOM'
end

local function solid(t)
    local shape = field(t, 'shape')
    return shape == 'WALL' or shape == 'FORTIFICATION' or (tree(t) and trunks[shape] == true)
end

local function open_air(t)
    local shape = field(t, 'shape')
    return shape == 'EMPTY' or shape == 'RAMP_TOP'
end

local function walkable(t)
    if type(t) ~= 'table' or field(t, 'magma') == true then return false end
    local depth = field(t, 'depth')
    if type(depth) == 'number' and depth >= 4 then return false end
    local walk = field(t, 'walk')
    if walk ~= nil and not field(t, 'changed') then return walk == true end
    return walking[field(t, 'shape')] == true
end

local function limit(value, default)
    local n = integer(value)
    if n == nil then return default end
    return math.max(0, n)
end

local function check_time(st)
    if type(st.late) == 'function' then
        local ok, late = pcall(st.late)
        if ok and late == true then error(timed_out, 0) end
    end
end

local function one_line(words, fallback)
    if type(words) ~= 'string' then return fallback end
    local line = words:gsub('[\r\n]+', ' '):match('^%s*(.-)%s*$')
    if line == '' then return fallback end
    return line
end

local function report(bucket, code, x, y, z, words, half)
    if not bucket or not codes[code] then return end
    local item = bucket[code]
    if item then
        item.n = item.n + 1
    else
        bucket[code] = {
            n = 1, x = x, y = y, z = z, words = one_line(words, 'no details'),
            half = half == true or nil,
        }
    end
end

local function make_context(st, list, read, opts)
    local C = {
        cells = {}, cell = {}, key = make_key(), opts = opts,
        solid = solid, open_air = open_air, walkable = walkable, tree = tree,
    }
    local positions = {}
    for _, i in ipairs(indices(list)) do
        local c = rawget(list, i)
        local id = C.key(field(c, 'x'), field(c, 'y'), field(c, 'z'))
        if id and shapes[field(c, 'op')] then
            put(C.cells, positions, id, c)
            C.cell[id] = c
        end
    end

    local before, after = {}, {}
    local subsets = setmetatable({}, {__mode = 'k'})
    local starts, asked, starts_ok

    function C.before(x, y, z)
        local id = C.key(x, y, z)
        if not id then return nil end
        check_time(st)
        local entry = before[id]
        if entry ~= nil then return entry or nil end

        while st.left == 0 do
            if st.looked >= st.max_reads then error(read_limit, 0) end
            coroutine.yield()
            check_time(st)
        end
        if st.looked >= st.max_reads then error(read_limit, 0) end

        st.left, st.looked = st.left - 1, st.looked + 1
        local ok, t = pcall(read, x, y, z)
        before[id] = ok and type(t) == 'table' and t or false
        return before[id] or nil
    end

    local function selected(id, only)
        local cell = C.cell[id]
        if cell and (not only or only(cell)) then return cell.op end
    end

    function C.after(x, y, z, only)
        local id = C.key(x, y, z)
        if not id then return nil end
        local memo = after
        if type(only) == 'function' then
            memo = subsets[only]
            if not memo then
                memo = {}
                subsets[only] = memo
            end
        else
            only = nil
        end
        if memo[id] ~= nil then
            check_time(st)
            return memo[id] or nil
        end

        local old = C.before(x, y, z)
        local shape = field(old, 'shape')
        local op = selected(id, only)
        local new = shape
        if op then
            if op ~= 'dig' or not old or shape == 'WALL' then new = shapes[op] end
        elseif old then
            if shape == 'WALL' and selected(C.key(x, y, offset(z, 1)), only) == 'channel' then
                new = 'RAMP'
            elseif selected(C.key(x, y, offset(z, -1)), only) == 'ramp' then
                new = 'RAMP_TOP'
            end
        end

        local tile = old
        if new ~= shape then
            tile = copy(old)
            tile.shape, tile.changed, tile.walk = new, true, nil
            tile.liquid, tile.magma, tile.depth = false, false, 0
        end
        memo[id] = tile or false
        return tile
    end

    function C.starts()
        check_time(st)
        if not asked then
            asked = true
            starts = field(opts, 'starts')
            if type(starts) == 'function' then
                starts_ok, starts = pcall(starts)
            else
                starts_ok = true
            end
            if starts_ok and type(starts) ~= 'table' then starts = {} end
        end
        if not starts_ok then error(starts, 0) end
        return starts
    end

    function C.fault(code, x, y, z, words, half)
        report(st.pending_faults, code, x, y, z, words, half)
    end

    function C.unknown(code, x, y, z, words)
        report(st.pending_unknown, code, x, y, z, words)
    end

    return C, before
end

local function water_hazard(t, own)
    if field(t, 'aquifer') == true then return 'an aquifer' end
    if field(t, 'magma') == true then return 'magma' end
    if field(t, 'liquid') == true then return 'water' end
    if own and field(t, 'warm') == true then return 'warm rock' end
end

local function water_at(C, c)
    local x, y, z = c.x, c.y, c.z
    local old = C.before(x, y, z)
    if c.op ~= 'channel' then
        if not old then
            if c.op ~= 'wall' then C.unknown('WATER', x, y, z, 'cannot read this tile') end
            return
        end
        if field(old, 'shape') ~= 'WALL' then
            if (c.op == 'down' or c.op == 'updown') and not stairs[field(old, 'shape')] then      -- (a floor cut open downwards)
                local under = C.before(x, y, offset(z, -1))
                local kind = water_hazard(under, false)
                if kind then C.fault('WATER', x, y, z, kind .. ' below it')
                elseif not under then C.unknown('WATER', x, y, z, 'cannot read the tile below it') end
            end
            return
        end
        if C.solid(C.after(x, y, z)) then return end
    end

    local hazard = water_hazard(old, true)
    local fault = hazard and hazard .. ' in this tile'
    local unknown = not old and 'cannot read this tile' or nil

    local function inspect(nx, ny, nz, where)
        local other = C.cell[C.key(nx, ny, nz)]
        if other and field(other, 'wet') == true then return end
        local t = C.before(nx, ny, nz)
        if not t then
            unknown = unknown or 'cannot read the tile ' .. where
        elseif not fault then
            local kind = water_hazard(t, false)
            if kind then fault = kind .. ' ' .. where end
        end
    end

    for dy = -1, 1 do
        for dx = -1, 1 do
            if dx ~= 0 or dy ~= 0 then inspect(offset(x, dx), offset(y, dy), z, 'beside it') end
        end
    end
    inspect(x, y, offset(z, 1), 'above it')
    if c.op == 'channel' or c.op == 'down' or c.op == 'updown' then
        inspect(x, y, offset(z, -1), 'below it')
    end

    if fault then C.fault('WATER', x, y, z, fault) end
    if unknown then C.unknown('WATER', x, y, z, unknown) end
end

local function water(C)
    for _, c in ipairs(C.cells) do
        if field(c, 'wet') ~= true then water_at(C, c) end
    end
end

local function support_member(t)
    return t ~= nil and not open_air(t) and not tree(t)
end

local function holding_solid(t)
    return solid(t) and not tree(t)
end

local function make_held(C, tile)
    local memo = {}

    local function held(x, y, z)
        local id = C.key(x, y, z)
        if not id then return false end
        if memo[id] ~= nil then return memo[id] end
        local t = tile(x, y, z)
        if not support_member(t) then
            memo[id] = false
            return false
        end

        local group = {{x = x, y = y, id = id, tile = t}}
        local seen, anchored, head = {[id] = true}, false, 1
        while head <= #group and #group <= 400 do
            local member = group[head]
            head = head + 1
            for _, d in ipairs(sides) do
                local nx, ny = offset(member.x, d[1]), offset(member.y, d[2])
                local next_id = C.key(nx, ny, z)
                if not next_id then
                    anchored = true
                elseif not seen[next_id] then
                    seen[next_id] = true
                    if memo[next_id] == true then
                        anchored = true
                    elseif memo[next_id] == nil then
                        local neighbor = tile(nx, ny, z)
                        if not neighbor then
                            anchored = true
                        elseif support_member(neighbor) then
                            group[#group + 1] = {x = nx, y = ny, id = next_id, tile = neighbor}
                            if #group > 400 then break end
                        end
                    end
                end
            end
        end
        anchored = anchored or #group > 400

        -- Sideways search is finite; finding a base recursively only goes down.
        local below_z = offset(z, -1)
        if not anchored and below_z then
            local bases = {}
            for _, member in ipairs(group) do
                local below = tile(member.x, member.y, below_z)
                local shape, lower = field(member.tile, 'shape'), field(below, 'shape')
                if not tree(below) then
                    if holding_solid(below) or (stairs[shape] and stairs[lower]) then
                        bases[#bases + 1] = member
                    end
                end
            end
            if not anchored then
                for _, member in ipairs(bases) do
                    if held(member.x, member.y, below_z) then
                        anchored = true
                        break
                    end
                end
            end
        end

        for _, member in ipairs(group) do memo[member.id] = anchored end
        return anchored
    end

    return held
end

local function support(C)
    local examined, queued, candidates = {}, {}, {}
    local held_before, held_after = make_held(C, C.before), make_held(C, C.after)

    local function candidate(x, y, z)
        local id = C.key(x, y, z)
        if id and not queued[id] then
            queued[id] = true
            candidates[#candidates + 1] = {x = x, y = y, z = z}
        end
    end

    local function changed(x, y, z)
        local id = C.key(x, y, z)
        if not id or examined[id] then return end
        examined[id] = true
        local old, new = C.before(x, y, z), C.after(x, y, z)
        if rawequal(old, new) then return end

        if support_member(new) and not C.solid(new) then candidate(x, y, z) end
        local was_solid = holding_solid(old)
        local shape = field(new, 'shape')
        if support_member(old) and (C.open_air(new) or shape == 'RAMP' or stairs[shape]) then
            for _, d in ipairs(sides) do candidate(offset(x, d[1]), offset(y, d[2]), z) end
        end
        if (was_solid and not holding_solid(new)) or (stairs[field(old, 'shape')] and not stairs[shape]) then
            candidate(x, y, offset(z, 1))
        end
    end

    for _, c in ipairs(C.cells) do
        changed(c.x, c.y, c.z)
        if c.op == 'channel' then changed(c.x, c.y, offset(c.z, -1)) end
        if c.op == 'ramp' then changed(c.x, c.y, offset(c.z, 1)) end
    end
    for _, c in ipairs(candidates) do
        if support_member(C.after(c.x, c.y, c.z)) and not held_after(c.x, c.y, c.z)
            and held_before(c.x, c.y, c.z) then
            C.fault('SUPPORT', c.x, c.y, c.z, 'nothing holds this tile: it would cave in')
        end
    end
end

local runners = {
    WATER = water,
    SUPPORT = support,
    AIR = function(C) reqscript('ai-stages-ways').air(C) end,
    WAY = function(C) reqscript('ai-stages-ways').way(C) end,
}

local function merge(dst, src)
    for code, item in pairs(src) do
        if dst[code] then
            dst[code].n = dst[code].n + item.n
        else
            dst[code] = item
        end
    end
end

local function error_words(err)
    if rawequal(err, timed_out) then return 'time ran out' end
    if rawequal(err, read_limit) then return 'the tile read limit was reached' end
    local ok, words = pcall(tostring, err)
    return one_line(ok and words, 'the check failed')
end

local function summarize(st)
    local result = {ok = true, faults = {}, checks = {}, looked = st.looked}
    local first_fault, first_unknown
    for _, code in ipairs(order) do
        local f, u = st.faults[code], st.unknown[code]
        if st.proved[code] then
            result.checks[code] = 'proved'
        else
            if f then
                result.faults[code] = f.n
                first_fault = first_fault or code
            end
            if u then
                result.unknown = result.unknown or {}
                result.unknown[code] = u
                first_unknown = first_unknown or code
            end
            result.checks[code] = f and 'fault' or u and 'unknown' or 'ok'
        end
    end
    local code = first_fault or first_unknown
    if code then
        local item = first_fault and st.faults[code] or st.unknown[code]
        result.code, result.x, result.y, result.z, result.words = code, item.x, item.y, item.z, item.words
        result.half = first_fault and item.half or nil
        if first_fault then result.ok = false else result.ok = nil end
    end
    return result
end

local function plain_cut(C, before, stopped)
    for _, c in ipairs(C.cells) do
        if c.op ~= 'dig' and c.op ~= 'up' and c.op ~= 'down' and c.op ~= 'updown' then
            return false
        end
    end
    for _, c in ipairs(C.cells) do
        local tile = before[C.key(c.x, c.y, c.z)]
        if tile == nil and not stopped then tile = C.before(c.x, c.y, c.z) end
        if field(tile, 'shape') ~= 'WALL' then return false end
    end
    return true
end

local function run(st, cells, read, opts)
    local C, before = make_context(st, cells, read, opts)
    local stopped
    if #C.cells > 0 then
        for _, code in ipairs(order) do
            if not st.proved[code] then
                if stopped then
                    report(st.unknown, code, nil, nil, nil, stopped)
                else
                    st.pending_faults, st.pending_unknown = {}, {}
                    local ok, err = pcall(function()
                        check_time(st)
                        runners[code](C)
                    end)
                    if ok then
                        merge(st.faults, st.pending_faults)
                        merge(st.unknown, st.pending_unknown)
                    else
                        merge(st.faults, st.pending_faults)      -- (what was found before time ran out is a fault all the same)
                        local words = error_words(err)
                        report(st.unknown, code, nil, nil, nil, words)
                        if rawequal(err, timed_out) or rawequal(err, read_limit) then stopped = words end
                    end
                    st.pending_faults, st.pending_unknown = nil, nil
                end
            end
            st.done[code] = true
        end
    end

    local result = summarize(st)
    if result.ok == nil and not result.unknown.WATER then
        local ok, plain = pcall(plain_cut, C, before, stopped)
        if ok and plain then result.plain = true end
        result.looked = st.looked
    end
    return result
end

function begin(cells, read, opts)
    if type(opts) ~= 'table' then opts = {} end
    local proved = {}
    for _, code in ipairs(order) do
        proved[code] = field(field(opts, 'proved'), code) == true
    end
    local st = {
        looked = 0, left = 0, max_reads = limit(field(opts, 'max_reads'), 60000),
        late = field(opts, 'late'), proved = proved, faults = {}, unknown = {}, done = {},
    }
    st.thread = coroutine.create(function() return run(st, cells, read, opts) end)
    local handle = {}
    states[handle] = st
    return handle
end

function step(handle, budget)
    if type(handle) ~= 'table' then return nil end
    local st = states[handle]
    if not st or st.result then return st and st.result end
    if coroutine.status(st.thread) ~= 'suspended' then return nil end

    st.left = limit(budget, 4000)
    local ok, result = coroutine.resume(st.thread)
    if not ok then
        local words = error_words(result)
        for _, code in ipairs(order) do
            if not st.done[code] and not st.proved[code] then
                report(st.unknown, code, nil, nil, nil, words)
            end
        end
        st.result = summarize(st)
    elseif coroutine.status(st.thread) == 'dead' then
        st.result = result
    end
    return st.result
end

function check(cells, read, opts)
    local st = begin(cells, read, opts)
    local result
    repeat result = step(st) until result
    return result
end

function verdict(result, cells)
    local ok = field(result, 'ok')
    if ok == true then return true end
    local words = one_line(field(result, 'words'), 'no details')
    if ok == false then return false, words end
    local water_unknown = field(field(result, 'unknown'), 'WATER')
    if water_unknown then
        return false, 'not known whether water comes in: ' .. one_line(field(water_unknown, 'words'), words)
    end
    return field(result, 'plain') == true, 'not known: ' .. words
end

function refused(kind, reason)
    local ok = pcall(function() reqscript('ai-stages-book').refused(kind, reason) end)
    return ok
end

return {
    op_of = op_of, cells_of = cells_of,
    begin = begin, step = step, check = check, verdict = verdict, refused = refused,
}
