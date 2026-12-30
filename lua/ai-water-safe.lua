-- Check waterworks against gate failures, blocked overflow, and flooding.
--@ module = true
VERSION_MARK = '0.110.0'

SOLID, FLOOR, FALL = 0, 1, 2

local DX = {0, 0, 1, -1, 1, 1, -1, -1}
local DY = {-1, 1, 0, 0, -1, 1, 1, -1}
local WALK_LIMIT = 20000
local WET_LIMIT = 6000
local SETTLE_WINDOW = 100
local drained_results = setmetatable({}, {__mode = "k"})

local function integer(n)
    return type(n) == "number" and math.tointeger(n) ~= nil
end

local function coordinate(n)
    return integer(n) and n >= 0 and n <= 1023
end

local function on_map(x, y, z)
    return coordinate(x) and coordinate(y) and coordinate(z)
end

local function point_key(key, p)
    assert(type(p) == "table" and on_map(p.x, p.y, p.z), "bad tile coordinates")
    return key(p.x, p.y, p.z)
end

local function point(at, k)
    local x, y, z = at(k)
    return {x = x, y = y, z = z}
end

local function coordinate_id(x, y, z)
    return ("%d,%d,%d"):format(x, y, z)
end

local function entries(list)
    if list == nil then return ipairs({}) end
    assert(type(list) == "table", "expected a list")
    local length, count = #list, 0
    for i in pairs(list) do
        assert(integer(i) and i >= 1 and i <= length, "expected a dense list")
        count = count + 1
    end
    assert(count == length, "expected a dense list")
    return ipairs(list)
end

local function counts(n, default, name)
    if n == nil then return default end
    assert(integer(n) and n >= 0, "bad " .. name)
    return n
end

local function guarded(f, ...)
    local ok, result, why = pcall(f, ...)
    if ok then return result, why end
    local printable, message = pcall(tostring, result)
    return {ok = false, why = "the check broke: " .. (printable and message or "unknown error")}
end

local function layout(o, key)
    local work = {open = {}, own = {}, mouths = {}, walls = {}, sources = {}, overflow = {}, gates = {}}
    for _, p in entries(o.open) do
        local k = point_key(key, p)
        assert(p.shape == "floor" or p.shape == "fall", "bad open tile shape")
        work.open[k] = p.shape == "fall" and FALL or FLOOR
        work.own[k], work.mouths[k] = true, p.mouth == true
    end
    for _, p in entries(o.sources) do
        local k = point_key(key, p)
        work.sources[k], work.own[k] = true, true
    end
    for _, p in entries(o.overflow) do
        local k = point_key(key, p)
        work.overflow[k], work.own[k] = true, true
    end
    for _, p in entries(o.walls) do work.walls[point_key(key, p)] = true end
    for _, p in entries(o.gates) do
        local k = point_key(key, p)
        assert(type(p.name) == "string", "bad gate name")
        work.gates[#work.gates + 1] = {key = k, name = p.name}
    end
    return work
end

local function tile_reader(o, work, key, shut, blocked)
    return function(x, y, z)
        if not on_map(x, y, z) then return SOLID end
        local k = key(x, y, z)
        if work.walls[k] or shut[k] or (blocked and work.overflow[k]) then return SOLID end
        local ok, class, sink = pcall(o.tile, x, y, z)
        if not ok or (class ~= FLOOR and class ~= FALL) then class = SOLID end
        return work.open[k] or (work.sources[k] and FLOOR) or class, nil, ok and sink == true
    end
end

local function source_settings(o)
    local sources, slow, units, endless = {}, {}, 0, false
    for _, p in entries(o.sources) do
        assert(p.top == nil or (integer(p.top) and p.top >= -1), "bad source top")
        assert(p.rate == nil or (type(p.rate) == "number" and p.rate >= 0 and p.rate < math.huge), "bad source rate")
        if p.units == nil then
            endless = true
            if p.rate and p.rate > 0 and p.rate < 1 then slow[#sources + 1] = true end
        else
            local amount = counts(p.units, 0, "source units")
            assert(amount <= math.maxinteger - units, "source units overflow")
            units = units + amount
        end
        sources[#sources + 1] = {x = p.x, y = p.y, z = p.z, top = p.top, rate = p.rate}
    end
    if endless then units = nil end
    return sources, units, slow
end

local function reading(s)
    return {added = s.added, drained = s.drained, net = s.added - s.drained - s.dried}
end

local function still(now, before)
    if now.drained > before.drained then return math.abs(now.net - before.net) <= 7 end
    return now.added == before.added and now.drained == before.drained
end

local function slow_still(s, slow, now, before)
    for i in pairs(slow) do
        local source = s.src[i]
        if s:kind(source.k) ~= SOLID then
            if now.added ~= before.added or s.d[source.k] < 7 then return false end
            -- Flow can make room after the source tried to push this step.
            s.reach[source.top] = nil
            if s:push(source.k, source.top) then return false end
        end
    end
    return true
end

local function over_wet_limit(s)
    if #s.list <= WET_LIMIT then return false end
    local wet = 0
    for _, k in ipairs(s.list) do
        if s.d[k] > 0 then
            wet = wet + 1
            if wet > WET_LIMIT then return true end
        end
    end
    return false
end

local function scan(s, work, result, report, dwarf, deep, at)
    local wet, indoor, first, danger = 0, 0
    for _, k in ipairs(s.list) do
        local d = s.d[k]
        if d > 0 then
            if not work.own[k] then
                result.deepest[k] = math.max(result.deepest[k] or 0, d)
                report.deep = math.max(report.deep, d)
                wet = wet + 1
                if not first or k < first then first = k end
                local ground = dwarf(k)
                if ground == "in" then indoor = indoor + 1 end
                if ground and d >= deep and (not danger or k < danger) then danger = k end
            elseif work.mouths[k] and dwarf(k) == "in" then
                report.deep = math.max(report.deep, d)
                if d >= deep and (not danger or k < danger) then danger = k end
            end
        end
    end
    report.wet = wet
    if first and not result.out then result.out = point(at, first) end
    if danger then
        local x, y, z = at(danger)
        report.at = {x = x, y = y, z = z}
        report.why = ("water stands %d/7 deep at x%d y%d z%d where dwarves walk"):format(s.d[danger], x, y, z)
    end
    return indoor
end

local function run_case(o, work, trial, settings, result, dwarf)
    local sim = o.sim
    local shut = {}
    if trial.shut then
        for _, gate in ipairs(work.gates) do shut[gate.key] = true end
    end
    local s = sim.new{
        tile = tile_reader(o, work, sim.key, shut, trial.blocked),
        sources = settings.sources, pumps = o.pumps, seed = 11, dry = 4000, pause = o.pause,
    }
    local report = {name = trial.name, ok = true, deep = 0, wet = 0, steps = 0, settled = false}
    local units = settings.units
    if units == 0 then s.src = {} end

    local ever_wet, last_wet, ever_indoor = {}, 0, false
    local put = s.put
    function s:put(k, depth)
        put(self, k, depth)
        if depth > 0 and not ever_wet[k] then
            ever_wet[k], last_wet = true, self.steps
            if not work.own[k] and dwarf(k) == "in" then ever_indoor = true end
        end
    end

    local too_wet = false
    local function phase(length, closing)
        local start, stop = s.steps, length
        local limit = not closing and settings.adaptive and 4 * length - start or length
        local slots = SETTLE_WINDOW + 1
        local history = {[start % slots] = reading(s)}
        while s.steps - start < stop do
            s:run(math.min(10, stop - (s.steps - start)), function(state)
                if units and state.added >= units and #state.src > 0 then state.src = {} end
                history[state.steps % slots] = reading(state)
                too_wet = over_wet_limit(state)
                return too_wet
            end)
            local indoor = scan(s, work, result, report, dwarf, settings.deep, sim.at)
            if too_wet then
                report.at = nil
                report.why = ever_indoor and ("the water spreads over more than %d tiles"):format(WET_LIMIT) or nil
                return
            end
            if report.why then return end
            if not closing then
                local elapsed = s.steps - start
                local baseline_step = math.max(start, s.steps - SETTLE_WINDOW)
                local now, before = history[s.steps % slots], history[baseline_step % slots]
                local newly_wet = last_wet > baseline_step
                local rising = now.net - before.net > 7
                if elapsed >= SETTLE_WINDOW and not newly_wet and still(now, before)
                    and slow_still(s, settings.slow, now, before) then
                    report.settled = true
                    return
                end
                if elapsed == stop then
                    if stop < limit and (newly_wet or rising) then
                        stop = math.min(stop + length, limit)
                    elseif rising and indoor > 0 then
                        report.why = ("water still rises on %d tiles of the fort's floor"):format(indoor)
                    elseif newly_wet and report.wet > (tonumber(o.splash) or 4) then       -- (out of the work and still on its way)
                        report.why = "water still spreads outside the work"
                    end
                end
            end
        end
    end

    local grace = settings.grace
    local closes = not trial.shut and grace and grace <= settings.steps
        and #work.gates > (trial.stuck and 1 or 0)
    if closes then
        phase(grace, true)
        if not too_wet and not report.why then
            for i, gate in ipairs(work.gates) do
                if i ~= trial.stuck then
                    local k = gate.key
                    s:kind(k)
                    shut[k], s.class[k], s.d[k] = true, SOLID, 0
                end
            end
            s.snugs, s.reach = {}, {}
            phase(settings.steps, false)
        end
    else
        phase(settings.steps, false)
    end
    report.steps = s.steps
    if report.why then
        report.ok = false
        report.why = report.why .. " " .. trial.words
    end
    if s.drained > 0 then drained_results[result] = true end
    return report
end

local function check_work(o)
    assert(type(o) == "table" and type(o.sim) == "table", "expected options and a simulator")
    local sim = o.sim
    assert(type(sim.key) == "function" and type(sim.at) == "function" and type(sim.new) == "function", "bad simulator")
    assert(type(o.tile) == "function" and type(o.dwarf) == "function", "expected tile and dwarf readers")
    assert(o.pause == nil or type(o.pause) == "function", "bad pause callback")
    local work = layout(o, sim.key)
    for _, p in entries(o.pumps) do
        assert(type(p) == "table", "bad pump")
        point_key(sim.key, p.from)
        point_key(sim.key, p.to)
    end
    local sources, units, slow = source_settings(o)
    local default_steps = 500
    for _ in pairs(work.open) do default_steps = default_steps + 6 end
    local settings = {
        sources = sources, units = units, slow = slow, grace = counts(o.grace, nil, "grace"),
        deep = counts(o.deep, 4, "deep"), steps = counts(o.steps, default_steps, "steps"),
        adaptive = o.steps == nil,
    }
    -- Keep validating splash. Continued growth now fails for every positive indoor count.
    counts(o.splash, 4, "splash")
    local trials = {}
    if #work.gates > 0 then
        trials[#trials + 1] = {name = "shut", words = "with its gate shut", shut = true}
    end
    trials[#trials + 1] = {name = "open", words = "with every gate open"}
    if settings.grace ~= nil then
        for i, gate in ipairs(work.gates) do
            trials[#trials + 1] = {name = "stuck " .. gate.name, words = "with " .. gate.name .. " stuck open", stuck = i}
        end
    end
    if next(work.overflow) then
        trials[#trials + 1] = {name = "overflow blocked", words = "with its overflow blocked", blocked = true}
    end

    local ground = {}
    local function dwarf(k)
        if ground[k] == nil then
            local x, y, z = sim.at(k)
            local where = o.dwarf(x, y, z)
            assert(where == nil or where == "in" or where == "out", "bad dwarf ground")
            ground[k] = where or false
        end
        return ground[k]
    end

    local result = {ok = true, cases = {}, deepest = {}}
    for _, trial in ipairs(trials) do
        local report = run_case(o, work, trial, settings, result, dwarf)
        result.cases[#result.cases + 1] = report
        if result.ok and not report.ok then
            result.ok, result.why, result.at, result.case = false, report.why, report.at, report.name
        end
    end
    return result
end

function check(o)
    return guarded(check_work, o)
end

local function mend_work(o, r, may_wall)
    assert(type(o) == "table" and type(o.sim) == "table", "expected options and a simulator")
    assert(type(r) == "table" and type(r.ok) == "boolean" and type(may_wall) == "function", "expected a result and wall reader")
    local key = o.sim.key
    local work = layout(o, key)
    local copy, walls = {}, {}
    for k, v in pairs(o) do copy[k] = v end
    for _, p in entries(o.walls) do walls[#walls + 1] = {x = p.x, y = p.y, z = p.z} end
    copy.walls = walls
    for _ = 1, 4 do
        local p = r.out
        if not p then return nil, "there is no wet tile outside the work to plug" end
        local k = point_key(key, p)
        if work.own[k] or work.walls[k] or not way_out(copy, p.x, p.y, p.z) or not may_wall(p.x, p.y, p.z) then
            return nil, "the wet tile cannot take a wall"
        end
        walls[#walls + 1] = {x = p.x, y = p.y, z = p.z}
        work.walls[k] = true
        r = check_work(copy)
        if r.ok then return {kind = "plug", walls = walls, result = r} end
    end
    return nil, "four plugs did not stop the flooding"
end

function mend(o, r, may_wall)
    return guarded(mend_work, o, r, may_wall)
end

function way_out(o, x, y, z)
    if not on_map(x, y, z) then return false end
    local key = o.sim and o.sim.key or coordinate_id
    local read = tile_reader(o, layout(o, key), key, {})
    if read(x, y, z) == FALL then return false end
    for _, dz in ipairs({-1, 1}) do
        if read(x, y, z + dz) == FALL and o.dwarf(x, y, z + dz) ~= nil then return false end
    end

    local walkable, count, first = {}, 0, nil
    for i = 1, 8 do
        local nx, ny = x + DX[i], y + DY[i]
        if read(nx, ny, z) ~= SOLID and o.dwarf(nx, ny, z) ~= nil then
            walkable[i], count, first = true, count + 1, i
        end
    end
    if count < 2 then return true end
    local queue = {first}
    walkable[first] = nil
    local head = 1
    while head <= #queue do
        local i = queue[head]
        head = head + 1
        for j = 1, 8 do
            if walkable[j] and math.abs(DX[i] - DX[j]) <= 1 and math.abs(DY[i] - DY[j]) <= 1 then
                walkable[j] = nil
                queue[#queue + 1] = j
            end
        end
    end
    return #queue == count
end

local function lever_work(o, r, p, home)
    assert(type(o) == "table" and type(o.sim) == "table", "expected options and a simulator")
    assert(type(o.tile) == "function" and type(o.dwarf) == "function", "expected tile and dwarf readers")
    assert(type(r) == "table" and type(r.deepest) == "table" and type(home) == "function", "expected depths and a home reader")
    local key, at = o.sim.key, o.sim.at
    local start = point_key(key, p)
    local work = layout(o, key)
    local read = tile_reader(o, work, key, {})
    local function dry(k)
        return not work.own[k] and (r.deepest[k] or 0) < 1
    end
    local wet = {ok = false, why = "its lever or a tile beside it is wet or part of the work"}
    if not dry(start) then return wet end
    for i = 1, 8 do
        local x, y = p.x + DX[i], p.y + DY[i]
        if on_map(x, y, p.z) and not dry(key(x, y, p.z)) then return wet end
    end

    local unreachable = {ok = false, why = "its lever can't be reached with the water in"}
    if read(p.x, p.y, p.z) == SOLID or o.dwarf(p.x, p.y, p.z) == nil then return unreachable end
    local queue, seen, head = {start}, {[start] = true}, 1
    local function add(x, y, z)
        if #queue >= WALK_LIMIT or not on_map(x, y, z) then return end
        local k = key(x, y, z)
        if seen[k] then return end
        seen[k] = true
        if not work.own[k] and (r.deepest[k] or 0) < 4 and read(x, y, z) ~= SOLID and o.dwarf(x, y, z) ~= nil then
            queue[#queue + 1] = k
        end
    end
    while head <= #queue do
        local x, y, z = at(queue[head])
        if home(x, y, z) then return {ok = true} end
        if head == WALK_LIMIT then return {ok = true, why = "not walked to its end"} end
        head = head + 1
        for i = 1, 8 do add(x + DX[i], y + DY[i], z) end
        if read(x, y, z + 1) == FALL then add(x, y, z + 1) end
        if read(x, y, z) == FALL then add(x, y, z - 1) end
    end
    return unreachable
end

function lever(o, r, at, home)
    return guarded(lever_work, o, r, at, home)
end

local function has_pressure_break(o, work, key, at)
    for _, p in entries(o.sources) do
        local top = p.top or p.z - 1
        for dz = -1, 1 do
            for dy = -1, 1 do
                for dx = -1, 1 do
                    local adjacent = dz == 0 and (dx ~= 0 or dy ~= 0) or dz ~= 0 and dx == 0 and dy == 0
                    local x, y, z = p.x + dx, p.y + dy, p.z + dz
                    if adjacent and z >= top and on_map(x, y, z) and work.open[key(x, y, z)] then return true end
                end
            end
        end
    end

    local class, group = {}, {}
    local read = tile_reader(o, work, key, {})
    for k in pairs(work.own) do
        local x, y, z = at(k)
        local kind = read(x, y, z)
        if kind ~= SOLID then class[k] = kind end
    end
    for root in pairs(class) do
        if not group[root] then
            local queue, head = {root}, 1
            group[root] = root
            local function add(x, y, z)
                if not on_map(x, y, z) then return end
                local k = key(x, y, z)
                if class[k] and not group[k] then
                    group[k] = root
                    queue[#queue + 1] = k
                end
            end
            while head <= #queue do
                local k = queue[head]
                local x, y, z = at(k)
                head = head + 1
                for i = 1, 4 do add(x + DX[i], y + DY[i], z) end
                if class[k] == FALL then add(x, y, z - 1) end
                if z < 1023 and class[key(x, y, z + 1)] == FALL then add(x, y, z + 1) end
            end
        end
    end
    for k in pairs(work.open) do
        if group[k] then
            local x, y, z = at(k)
            for i = 5, 8 do
                local nx, ny = x + DX[i], y + DY[i]
                if on_map(nx, ny, z) then
                    local other = key(nx, ny, z)
                    if work.open[other] and group[other] and group[k] ~= group[other] then return true end
                end
            end
        end
    end
    return false
end

function parts(o, r)
    local key, at = o.sim.key, o.sim.at
    local work = layout(o, key)
    return {
        break_ = has_pressure_break(o, work, key, at), gate = #work.gates,
        overflow = next(work.overflow) ~= nil, drain = drained_results[r] == true,
    }
end

function sweep(tiles, read)
    local sources, seen = {}, {}
    for _, p in entries(tiles) do
        local k = point_key(coordinate_id, p)
        if not seen[k] then
            seen[k] = true
            local x, y, z = p.x, p.y, p.z
            local aquifer = z < 1023 and read(x, y, z + 1) == "aquifer"
            for i = 1, 4 do
                if aquifer then break end
                local nx, ny = x + DX[i], y + DY[i]
                aquifer = on_map(nx, ny, z) and read(nx, ny, z) == "aquifer"
            end
            if aquifer then sources[#sources + 1] = {x = x, y = y, z = z, top = z - 1, rate = 0.1} end
        end
    end
    return sources
end
