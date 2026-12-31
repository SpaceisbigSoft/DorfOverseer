--@ module = true
-- Site records and DFHack reads for mining recall.
VERSION_MARK = '0.110.0'

local U = reqscript('ai-util')
local R = reqscript('ai-mine-recall')
local SITE = 'ai-overseer/mine-ground'
local function P(p) return {x = p.x, y = p.y, z = p.z} end
local kinds = {d = 'Default', j = 'DownStair', u = 'UpStair', i = 'UpDownStair'}

function load()
    local d = U.site_get(SITE, {})
    d.works, d.recalled = d.works or {}, d.recalled or {}
    return d
end

function save(d) return U.site_put(SITE, d) end

local function tile(p)
    local b = dfhack.maps.getTileBlock(p.x, p.y, p.z)
    if b then return b, p.x % 16, p.y % 16 end
end

local function priority(b, make)
    local E = df.block_square_event_designation_priorityst
    for _, ev in ipairs(b.block_events) do if E:is_instance(ev) then return ev end end
    if not make then return end
    b.block_events:insert('#', {new = E})
    return b.block_events[#b.block_events - 1]
end

function record(kind, tiles, id, home, marked)
    local d, own = load(), {}
    for _, p in ipairs(tiles) do
        local b, x, y = tile(p)
        if b and b.designation[x][y].dig == df.tile_dig_designation[marked and 'Default' or 'No'] then
            local t = P(p)
            t.kind = 'Default'
            own[#own + 1] = t
        end
    end
    if #own == 0 then return true end
    id = id or kind .. ':' .. R.key(own[1])
    local ground = d.works[id] or {id = id, kind = kind, tiles = {}, home = home}
    local seen = {}
    for _, p in ipairs(ground.tiles) do seen[R.key(p)] = true end
    for _, p in ipairs(own) do
        if not seen[R.key(p)] then ground.tiles[#ground.tiles + 1] = p; seen[R.key(p)] = true end
    end
    d.works[id] = ground
    local stored = save(d)
    if stored then pcall(function() reqscript('ai-inner-bridge').watch_ensure() end) end
    return stored
end

local function cavern_id(data)
    local plan = data.plan
    return table.concat({'cavern_way', data.started or '?', R.key(plan.top), plan.bottom_z}, ':')
end

function cavern_recalled(data)
    local d, id = load(), cavern_id(data)
    local incident = d.incidents and d.incidents[id]
    return (incident and incident.active) or #(d.recalled[id] or {}) > 0
end

function grounds(d)
    d = d or load()
    local out = {}
    for _, work in pairs(d.works) do out[#out + 1] = work end
    -- The guarded cavern way already keeps its own exact tile list.
    local ok, way = pcall(reqscript, 'ai-cavern-way')
    if ok and way and way.SITE_KEY then
        local data = U.site_get(way.SITE_KEY, {})
        local plan = data and data.plan
        if plan then
            local cells = way.plan_cells(plan)
            for _, p in ipairs(cells) do p.kind = kinds[p.text] end
            out[#out + 1] = {id = cavern_id(data), kind = 'cavern_way', tiles = cells}
        end
    end
    table.sort(out, function(a, b) return a.id < b.id end)
    return out
end

local function protected(u)
    local wounded = #u.body.wounds > 0 or (u.health ~= nil and u.health.flags.needs_healthcare == true)
    local carrying = false
    for _, inv in ipairs(u.inventory) do
        if inv.mode == df.inv_item_role_type.Hauled and inv.item then carrying = true; break end
    end
    return wounded, carrying
end

function folk()
    local out = {}
    for _, u in ipairs(U.citizens(false, true)) do
        local x, y, z = dfhack.units.getPosition(u)
        if x and x >= 0 and y >= 0 and z >= 0 then
            local wounded, carrying = protected(u)
            local ok, speed = pcall(dfhack.units.computeMovementSpeed, u)
            out[#out + 1] = {id = u.id, name = U.name_of(u), x = x, y = y, z = z, wounded = wounded,
                             carrying = carrying, step_ticks = ok and speed and speed / 100 or nil}
        end
    end
    return out
end

function home()
    local p = reqscript('ai-gates').fort_interior()
    return p and p.x and p.y and p.z and P(p) or nil
end

-- Reverse walk maps, grown a little per dry report. The caps and age are guesses.
local report_walk
local function walk(root, deadline, maps)
    local k = R.key(root)
    local state = maps[k]
    if not state then
        state = {nodes = {}, queue = {}, head = 1}
        maps[k] = state
    end
    local g, nodes, queue = reqscript('ai-gates'), state.nodes, state.queue
    local old_cache, old_edge = g.cache, g.edge_cache
    g.cache, g.edge_cache = {}, {}
    local function add(x, y, z, next_node)
        if #queue >= 6000 then return end
        local p = {x = x, y = y, z = z}
        local id = R.key(p)
        if nodes[id] then return end
        local t = g.T(x, y, z)
        if not t or not g.interior(t) then return end
        nodes[id] = {p = p, t = t, next_node = next_node}
        queue[#queue + 1] = nodes[id]
    end
    local ok = pcall(function()
        if state.head == 1 and #queue == 0 then add(root.x, root.y, root.z) end
        while state.head <= #queue and #queue < 6000 and os.clock() < deadline do
            local node = queue[state.head]
            local p = node.p
            g.moves(p.x, p.y, p.z, node.t, function(x, y, z) add(x, y, z, node) end)
            state.head = state.head + 1
        end
    end)
    g.cache, g.edge_cache = old_cache, old_edge
    if not ok then maps[k] = nil; return {} end
    return nodes
end

local function reader(people, inside, deadline)
    local world, now = df.global.world.map.block_index, U.abs_tick()
    if not report_walk or report_walk.world ~= world or now < report_walk.at or now - report_walk.at >= 1200 then
        report_walk = {world = world, at = now, maps = {}}
    end
    local maps, visited = report_walk.maps, {}
    return {
        folk = function() return people end,
        route = function(p, root)
            root = root or inside
            if not root then return nil, 'home is unknown' end
            local from, to = xyz2pos(p.x, p.y, p.z), xyz2pos(root.x, root.y, root.z)
            local a, b = dfhack.maps.getWalkableGroup(from), dfhack.maps.getWalkableGroup(to)
            if a and b and a ~= 0 and b ~= 0 and a ~= b then return nil, 'shut off' end
            local k = R.key(root)
            if not visited[k] and os.clock() < deadline then visited[k] = walk(root, deadline, maps) end
            local nodes = visited[k] or (maps[k] and maps[k].nodes)
            local node, route = nodes and nodes[R.key(p)], {}
            if not node then return nil, 'no route found in the walk map yet' end
            while node.next_node do
                node = node.next_node
                route[#route + 1] = node.p
            end
            return route
        end,
    }
end

local function io_for(ground, d)
    local by_tile, jobs = {}, {}
    for _, p in ipairs(ground.tiles) do by_tile[R.key(p)] = p.kind end
    local dig_jobs = reqscript('ai-dig-stale').KINDS
    local link = df.global.world.jobs.list.next
    while link do
        local j = link.item
        local k, kind = R.key(j.pos), dig_jobs[df.job_type[j.job_type]]
        if kind and by_tile[k] then jobs[k] = {job = j, kind = kind, multiple = jobs[k] ~= nil} end
        link = link.next
    end
    local function hold(j)
        local ok, stays = pcall(function()
            local u = dfhack.job.getWorker(j)
            if not u then return false end
            local wounded, carrying = protected(u)
            return wounded or carrying
        end)
        return not ok or stays
    end
    return {
        mark = function(p)
            local b, x, y = tile(p)
            if not b then return end
            local dig = b.designation[x][y].dig
            local k, active = R.key(p), jobs[R.key(p)]
            if active and dig == 0 then dig = df.tile_dig_designation[active.kind] end
            local ev = dig ~= 0 and priority(b)
            return {dig = dig, marked = b.occupancy[x][y].dig_marked == true,
                    priority = ev and ev.priority[x][y] or nil},
                   (dig ~= 0 and by_tile[k] ~= df.tile_dig_designation[dig]) or (active and (active.multiple or hold(active.job))) or false
        end,
        write = function(p, mark, clearing)
            local b, x, y = tile(p)
            if not b then return false end
            local active = jobs[R.key(p)]
            if clearing and active then
                if hold(active.job) or not dfhack.job.removeJob(active.job) then return false end
            end
            b.designation[x][y].dig = mark.dig
            if not clearing then
                b.occupancy[x][y].dig_marked = mark.marked
                local ev = priority(b, mark.priority ~= nil)
                if ev then ev.priority[x][y] = mark.priority or 0 end
            end
            b.flags.designated = true
            return true
        end,
        safe = function(p)
            if U.dig_forbidden(p.x, p.y, p.z) then return false end
            for dx = -1, 1 do
                for dy = -1, 1 do
                    for dz = -1, 1 do
                        local f = dfhack.maps.getTileFlags(p.x + dx, p.y + dy, p.z + dz)
                        if not f or f.flow_size > 0 or f.water_table or f.outside then return false end
                        if ground.kind ~= 'cavern_way' and (f.feature_global or f.feature_local) then return false end
                    end
                end
            end
            return true
        end,
        save = function(rows)
            d.recalled[ground.id] = #rows > 0 and rows or nil
            return save(d)
        end,
    }
end

function recall(ground)
    local d = load()
    return R.recall(ground, io_for(ground, d), d.recalled[ground.id] or {})
end

function restore(ground)
    local d, current = load(), {}
    for _, p in ipairs(ground.tiles) do current[R.key(p)] = p.kind end
    local rows = d.recalled[ground.id] or {}
    for _, row in ipairs(rows) do
        if current[R.key(row.pos)] ~= df.tile_dig_designation[row.mark.dig] then
            return {ok = false, error = 'the saved mark does not belong to this mine plan'}
        end
    end
    return R.restore(io_for(ground, d), rows)
end

function report()
    local deadline = os.clock() + 0.15
    local d, out = load(), {dry_run = true, grounds = 0, folk = {}, saved_marks = 0}
    local works = grounds(d)
    if #works == 0 then return out end
    local ok, game = pcall(function() return reader(folk(), home(), deadline) end)
    if not ok then return {dry_run = true, error = 'the miners could not be read'} end
    local first = report_walk.next_ground or 1
    for i = 1, #works do
        local index = (first + i - 2) % #works + 1
        if os.clock() >= deadline and i > 1 then
            report_walk.next_ground, out.partial = index, true
            break
        end
        local g = works[index]
        out.grounds = out.grounds + 1
        out.saved_marks = out.saved_marks + #(d.recalled[g.id] or {})
        local row = R.inspect(g, game)
        for _, p in ipairs(row.folk or {}) do p.ground = g.id; out.folk[#out.folk + 1] = p end
    end
    return out
end
