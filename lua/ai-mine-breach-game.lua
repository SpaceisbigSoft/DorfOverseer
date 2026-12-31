--@ module = true
-- Mine work in the inner bridge's game watcher.
VERSION_MARK = '0.110.0'

local P = reqscript('ai-mine-breach')
local E = reqscript('ai-mine-egress')
local M = reqscript('ai-mine-recall-game')
local U = reqscript('ai-util')
local function B() return reqscript('ai-builder') end
local function G() return reqscript('ai-gates') end
local function key(p) return p.x .. ',' .. p.y .. ',' .. p.z end
local function on(side, p) return side.has(p.x, p.y, p.z) end
local past, escape, from = {}, {}, 1
local DAY, FAR = 1200, 25
local EDGE_RETRY = 100  -- (guess) give a newly opened outlet another look within a short wait

local function keep_retirement_ground(d)
    local tiles = {}
    for _, plan in pairs(d.works) do
        for _, p in ipairs(plan.retire_tiles or {}) do tiles[key(p)] = true end
    end
    U.dig_keep_off('mine_breach', next(tiles) and tiles or nil, 'a mine retirement wall')
end

function unload()
    past, escape, from = {}, {}, 1
    U.dig_keep_off('mine_breach', nil)
end

local function near(p, q)
    return math.max(math.abs(p.x - q.x), math.abs(p.y - q.y), math.abs(p.z - q.z))
end

local function existing_blocks(c)
    local out = {}
    for _, g in ipairs(G().gate_buildings()) do
        if g.closed then
            for x = g.x1, g.x2 do
                for y = g.y1, g.y2 do out[#out + 1] = {x = x, y = y, z = g.z} end
            end
        end
    end
    for _, row in ipairs(c.rows) do
        if row.span and (row.up or c.game.moving(row.br)) then
            for _, p in ipairs(row.span.tiles) do out[#out + 1] = p end
        end
    end
    return out
end

local function way_out(c, name, tiles)
    local home = M.home()
    if not home then return false end
    c.blocks = c.blocks or existing_blocks(c)
    local blocks, ids, seen = {}, {}, {}
    for _, list in ipairs({c.blocks, c.reserved, tiles}) do
        for _, p in ipairs(list) do
            local k = key(p)
            if not seen[k] then
                seen[k] = true
                blocks[#blocks + 1], ids[#ids + 1] = p, k
            end
        end
    end
    table.sort(ids)
    local tag, now = key(home) .. '|' .. table.concat(ids, '|'), c.game.tick()
    local g, mem = G(), escape[name]
    if not mem or mem.tag ~= tag or now < mem.at or now - mem.at >= DAY
            or (mem.retry_at and now >= mem.retry_at) then
        local x, y = g.map_size()
        mem = {tag = tag, at = now, search = E.new(home, x, y, blocks)}
        escape[name] = mem
    end
    if mem.retry_at then return false end
    local cache, edges = g.cache, g.edge_cache
    g.cache, g.edge_cache = {}, {}
    local ok, pass, stale, exhausted = pcall(E.step, mem.search, g, c.deadline)
    g.cache, g.edge_cache = cache, edges
    if stale or not ok then
        escape[name] = nil
    elseif exhausted then
        mem.retry_at = now + EDGE_RETRY
    end
    return ok and pass == true
end

function pulls_keep_outlet(c, pulls)
    if not c.rows then return true end
    local mine, other, tiles = false, false, {}
    for _, row in ipairs(c.rows) do
        if row.w.who == 'mine' and row.span and (row.up or c.game.moving(row.br)) then mine = true; break end
    end
    for _, row in ipairs(pulls) do
        if row.target then
            if row.w.who == 'mine' then mine = true else other = true end
            for _, p in ipairs(row.span.tiles) do tiles[#tiles + 1] = p end
        end
    end
    if not (mine and other) then return true end
    return way_out(c, 'combined bridge raises', tiles)
end

local function terrain(plan, state)
    local g, mine, walk, edges, empty, breach = G(), {}, {}, {}, plan.released == true
    local retired_walls = {}
    for _, p in ipairs(plan.retire_tiles or {}) do retired_walls[key(p)] = true end
    if not plan.tiles then return end
    for _, p in ipairs(plan.tiles) do
        mine[key(p)] = true
        local t = g.tile(p.x, p.y, p.z)
        if not t or t.hidden or (t.shape == 'WALL' and not retired_walls[key(p)]) then empty = false end
        if t and t.walk and not t.hidden then walk[#walk + 1] = p end
    end
    local cache = g.cache
    g.cache = {}
    local ok = pcall(function()
        for _, p in ipairs(walk) do
            local t = g.T(p.x, p.y, p.z)
            g.moves(p.x, p.y, p.z, t, function(x, y, z)
                local q = {x = x, y = y, z = z}
                local k = key(q)
                if mine[k] then return end
                local n = g.T(x, y, z)
                if not n or not n.walk or n.hidden then return end
                if n.feature and not (state.seen and state.seen[k]) then breach = breach or k end
                edges[key(p)] = p
            end)
        end
    end)
    g.cache = cache
    if not ok then return end
    return {mine = mine, empty = empty, breach = breach, edges = edges}
end

local function bulk_items(tiles, set)
    local out, seen = {}, {}
    for _, p in ipairs(tiles) do
        local k = (p.x // 16) .. ',' .. (p.y // 16) .. ',' .. p.z
        if not seen[k] then
            seen[k] = true
            local b = dfhack.maps.getTileBlock(p.x, p.y, p.z)
            if not b then return end
            for _, id in ipairs(b.items) do
                local it = df.item.find(id)
                if it and it.flags.on_ground then
                    local x, y, z = dfhack.items.getPosition(it)
                    if x and set[key({x = x, y = y, z = z})] then out[#out + 1] = it end
                end
            end
        end
    end
    return out
end

local function clear_goods(plan, land, sides)
    local items = bulk_items(plan.tiles, land.mine)
    if not items then return false end
    if #items == 0 then return true end
    local zones = B().dump_zones()
    if #zones == 0 or not sides then return false end
    for _, z in ipairs(zones) do
        if not sides.home.has((z.x1 + z.x2) // 2, (z.y1 + z.y2) // 2, z.z) then return false end
    end
    for _, it in ipairs(items) do
        if not it.flags.artifact and not it.flags.forbid and not it.flags.in_job then it.flags.dump = true end
    end
    return false
end

local function links(plan, land)
    local out, seen = {}, {}
    for _, p in ipairs(plan.retire_tiles or {}) do
        local k = key(p)
        if not seen[k] then out[#out + 1] = p; seen[k] = true end
    end
    for k, p in pairs(land.edges) do
        if k == key(plan.site) then p = plan.tiles[2]; k = key(p) end
        if not seen[k] then out[#out + 1] = p; seen[k] = true end
    end
    table.sort(out, function(a, b) return key(a) < key(b) end)
    return out
end

local function walls_stand(tiles)
    if #tiles == 0 then return false end
    for _, p in ipairs(tiles) do
        local t = B().tile_info(p.x, p.y, p.z)
        if not t or t.shape ~= 'WALL' or t.hidden or t.liquid or t.outside then return false end
    end
    return true
end

local function walls(tiles, dry)
    if #tiles == 0 then return false end
    local build = B()
    local by_z, standing = {}, true
    for _, p in ipairs(tiles) do
        local t = build.tile_info(p.x, p.y, p.z)
        if not t or t.liquid or t.hidden or t.outside then return false end
        if t.shape ~= 'WALL' then standing = false end
        local b = dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z))
        if b then
            if b:getType() ~= df.building_type.Construction or b:getSubtype() ~= df.construction_type.Wall then return false end
        elseif t.shape ~= 'WALL' then
            if t.shape ~= 'FLOOR' and t.shape ~= 'BOULDER' and t.shape ~= 'PEBBLES' then return false end
            by_z[p.z] = by_z[p.z] or {}
            local cells = by_z[p.z]
            cells[#cells + 1] = {x = p.x, y = p.y, text = 'Cw'}
        end
    end
    for z, cells in pairs(by_z) do
        local stats = build.quickfort_apply('build', cells, z, 0, 0, 'run', dry)
        if build.stat(stats, 'build_designated') < #cells then return false end
    end
    return true, standing
end

local function dangers()
    local rows, unread = G().visible_dangers()
    if not rows or unread ~= 0 then return end
    local out = {}
    for _, row in ipairs(rows) do
        local p = row.pos
        if p then out[#out + 1] = {x = p.x, y = p.y, z = p.z} end
    end
    return out
end

local function get_safety(c, row, plan, land, foes, retire)
    local sides = c.gm.sides(c.d, row.w, true)
    local span = row.span
    if not sides or not span then return end
    local far = row.w.site.home == 'far' and span.near or span.far
    local home = row.w.site.home == 'far' and span.far or span.near
    if on(sides.far, home[1]) or on(sides.home, far[1]) then return end
    if not c.folk then c.folk = M.folk() end
    local outside, occupied, dist = {}, false
    local far_group
    local function ring_dist(p)
        dist = dist or c.game.dist(far, 80, span.tiles) or {}
        local n = dist[key(p)]
        return n and n + 1 or nil
    end
    for _, p in ipairs(c.folk) do
        local beyond = on(sides.far, p) or land.mine[key(p)]
        if not beyond and not on(sides.home, p) then
            -- The indoor survey stops at the cavern boundary even when DF's walk group continues.
            far_group = far_group or c.game.group(far[1])
            local group = c.game.group(p)
            if not far_group or far_group == 0 or not group or group == 0 then return end
            beyond = group == far_group
        end
        if beyond then
            outside[#outside + 1] = {id = p.id, name = p.name, dist = ring_dist(p)}
        end
        for _, q in ipairs(span.tiles) do if key(p) == key(q) then occupied = true end end
    end
    local nearest, enemy_home
    for _, p in ipairs(foes or {}) do
        if near(p, plan.site) < FAR and on(sides.home, p) then enemy_home = true end
        if land.mine[key(p)] or on(sides.far, p) then
            local n = ring_dist(p)
            if not n then nearest = nil; break end
            nearest = math.min(nearest or n, n)
        end
    end
    local tiles = retire and links(plan, land) or span.tiles
    return {outside = outside, occupied = occupied, nearest = nearest, sides = sides,
            egress = not occupied and way_out(c, plan.id, tiles), tiles = tiles, enemy_home = enemy_home}
end

local function check(c, d, plan, row, caution)
    local s = d.incidents[plan.id] or plan.breach or {}
    d.incidents[plan.id] = s
    if s.retired then
        if s.walls_confirmed or not plan.retire_tiles then return end
        -- Older records declared retirement as soon as Quickfort marked the walls.
        if walls_stand(plan.retire_tiles) then
            s.walls_confirmed = true
        else
            s.retired = nil
        end
        if not M.save(d) or s.retired then return end
    end
    c.watching = true
    local now = c.game.tick()
    local land = terrain(plan, s)
    if not land then return end
    local enemy, clear = false, c.foes ~= nil
    for _, p in ipairs(c.foes or {}) do
        local in_mine = land.mine[key(p)]
        if in_mine then enemy = true end
        if (in_mine or s.active) and plan.site and near(p, plan.site) < FAR then clear = false end
    end
    local mem = past[plan.id] or {}
    past[plan.id] = mem
    s.wait_at, s.stranded = mem.wait_at, mem.stranded
    local safe
    local function reload_after(fn)
        local r = fn(plan)
        d.recalled = M.load().recalled
        return r and r.ok == true
    end
    local g = {
        save = function()
            local at, stranded = s.wait_at, s.stranded
            s.wait_at, s.stranded = nil, nil
            local ok = M.save(d)
            s.wait_at, s.stranded = at, stranded
            return ok
        end,
        recall = function() return reload_after(M.recall) end,
        restore = function() return reload_after(function(ground) return M.restore(ground, true) end) end,
        safety = function(retire)
            if row then safe = get_safety(c, row, plan, land, c.foes, retire) end
            return safe
        end,
        note = function(names) c.game.say('Mine bridge: outside are ' .. table.concat(names, ', ')) end,
        clear_goods = function() return clear_goods(plan, land, safe and safe.sides) end,
        walls = function(dry)
            if not dry then
                local prior = plan.retire_tiles
                if #safe.tiles > #(prior or {}) then
                    plan.retire_tiles = safe.tiles
                    if not M.save(d) then plan.retire_tiles = prior; return false end
                    keep_retirement_ground(d)
                end
                for _, p in ipairs(safe.tiles) do c.reserved[#c.reserved + 1] = p end
            end
            return walls(safe.tiles, dry)
        end,
    }
    local ready = row and row.works and row.w.tested and not row.w.given_up and c.d.switches.on and c.d.switches.raise
    if not plan.site then clear = c.foes ~= nil and not enemy end
    local want, why = P.look(s, {on = true, now = now, enemy = enemy, readable = c.foes ~= nil, clear = clear,
                                 up = row and row.up, bridge = ready, breach = land.breach,
                                 caution = plan.released and caution or 0, empty = land.empty,
                                 retiring = plan.retire_tiles ~= nil}, g)
    mem.wait_at, mem.stranded = s.wait_at, s.stranded
    s.wait_at, s.stranded = nil, nil
    if row and (s.active or want ~= nil) then
        c.mine[row.w.id] = {active = s.active, want = want, why = why, close_danger = want == true and not clear}
    end
    if want == true and safe then for _, p in ipairs(safe.tiles) do c.reserved[#c.reserved + 1] = p end end
    if s.active then c.near = true end
end

local function own_bridge(plan, row)
    local site, claimed = plan.site, row and row.w.site
    if site and claimed and key(site) == key(claimed) and site.dx == claimed.dx and site.dy == claimed.dy
            and site.half == claimed.half and (site.even == true) == (claimed.even == true)
            and site.home == claimed.home then
        return row
    end
end

function look(c, bridges)
    local settings = reqscript('ai-overseer-settings')
    local s = settings.load_settings()
    local d = M.load()
    keep_retirement_ground(d)
    if s.mine_breach_on == false then return end
    local plans = M.grounds(d)
    if #plans == 0 then return end
    d.incidents = d.incidents or {}
    local by_id = {}
    for _, r in ipairs(bridges) do
        if r.w.who == 'mine' then by_id[r.w.id] = r end
    end
    if c.game.halted() then return end
    c.rows, c.reserved, c.mine, c.foes = bridges, {}, {}, dangers()
    for _, plan in pairs(d.works) do
        for _, p in ipairs(plan.retire_tiles or {}) do c.reserved[#c.reserved + 1] = p end
    end
    c.deadline = os.clock() + 0.12                     -- (guess) the edge proof shares one walk slice
    local stop = os.clock() + 0.9                    -- (guess) leave time for the rest of the watcher
    local caution = settings.effective((s.traits or {}).caution or {})
    local first = from
    for i = 1, #plans do
        local index = (first + i - 2) % #plans + 1
        if i > 1 and os.clock() >= stop then
            from, c.watching, c.near = index, true, true
            return
        end
        local plan = plans[index]
        check(c, d, plan, own_bridge(plan, by_id[plan.bridge]), caution)
    end
    from = (first % #plans) + 1
end
