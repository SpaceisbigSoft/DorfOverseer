--@ module = true
-- Game adapter for staged ore branches.
VERSION_MARK = '0.110.0'

local U = reqscript('ai-util')
local P = reqscript('ai-mine-branch')
local function B() return reqscript('ai-builder') end
local function I() return reqscript('ai-inner-bridge') end
local function M() return reqscript('ai-mine-recall-game') end
local function key(p) return p.x .. ',' .. p.y .. ',' .. p.z end
local function branch_id(p) return 'mine_branch:' .. key(p) end
local function rejected(why) return {ok = false, rejected = true, error = why} end
local axes = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}

local function settings()
    local S = reqscript('ai-overseer-settings')
    local s = S.load_settings()
    return s, S
end

function enabled(metal)
    local s, S = settings()
    if s.mine_branch_on == false or metal == 'GEM' then return false end
    local traits = s.traits or {}
    local mining = S.effective(traits.mining or {})
    local caution = S.effective(traits.caution or {})
    local folk = #U.citizens(false, true)
    if not P.enabled(true, folk, mining, caution, true) then return false end
    local gear = reqscript('ai-military-gear')
    local bars = gear.gear_report().bars or {}
    for _, metal in ipairs(gear.GEAR_METALS) do if (bars[metal] or 0) > 0 then return true end end
    return false
end

local function read(p) return B().tile_info(p.x, p.y, p.z) end
local function beds()
    local Q = reqscript('ai-quiet')
    return Q.merge_beds(Q.read_beds(), Q.project_beds(B().load_projects().list))
end

local function shift(p, dx, dy) return {x = p.x + dx, y = p.y + dy, z = p.z} end

local function enclosed(plan)
    local on, mouth = {}, plan.tiles[1]
    for _, p in ipairs(plan.tiles) do on[key(p)] = true end
    for _, p in ipairs(plan.tiles) do
        for dx = -1, 1 do
            for dy = -1, 1 do
                local q = shift(p, dx, dy)
                local home_side = p == mouth and (q.x - mouth.x) * plan.site.dx + (q.y - mouth.y) * plan.site.dy < 0
                if not on[key(q)] and not home_side then
                    local t = read(q)
                    if not t or type(t.shape) ~= 'string' then return false end
                    if t.shape ~= 'WALL' then return false, true end
                    if t.designated then return false end
                end
                -- An adjacent ramp below can step onto the new floor from another level.
                if not home_side and (dx ~= 0 or dy ~= 0) then
                    q.z = q.z - 1
                    local below = read(q)
                    if below and below.shape == 'RAMP' then return false end
                end
            end
        end
    end
    return true
end

function filter(groups)
    local kept_beds, starts = beds(), {}
    local claimed = M().load().works
    local function home(x, y, z)
        local p = {x = x, y = y, z = z}
        if claimed[branch_id(p)] then return end
        local k = key(p)
        if starts[k] ~= nil then return starts[k] or nil end
        starts[k] = false
        for _, d in ipairs(axes) do
            local landing = shift(p, d[1], d[2])
            local t = read(landing)
            if t and not t.hidden and t.shape and t.shape:find('STAIR', 1, true) then
                local group = dfhack.maps.getWalkableGroup(xyz2pos(landing.x, landing.y, landing.z))
                if groups[group] then starts[k] = landing; break end
            end
        end
        return starts[k] or nil
    end
    local function fit(path, vein)
        local a = path[1]
        local landing = a and home(a.x, a.y, a.z)
        if not landing then return end
        local site = P.site(landing, path, kept_beds)
        if not site then return end
        local tiles = {}
        for _, p in ipairs(path) do tiles[#tiles + 1] = p end
        tiles[#tiles + 1] = vein
        if enclosed({tile = a, tiles = tiles, site = site}) then return site, landing end
    end
    return {opens = home, fit = fit}
end

local function pending(d, metal)
    for _, plan in pairs(d.works) do
        if plan.metal == metal and not plan.released and not plan.abandoned then return plan end
    end
end

local function bridge_wait()
    local ok, d = pcall(function() return reqscript('ai-inner-game').load() end)
    local known = ok and type(d) == 'table' and type(d.switches) == 'table'
    if known and d.switches.on == true then return end
    return {ok = false, rejected = true, waiting = true,
            error = known and 'inner bridges are switched off' or 'the inner bridge switch could not be read'}
end

local function game(plan, d)
    local function save()
        d.works[plan.id] = plan
        return M().save(d)
    end
    local function mark(tiles, dry)
        local flags, jobs, hazards = {}, B().job_tiles(true), {}
        local held = U.ore_monument_lookup and U.ore_monument_lookup()
        for _, p in ipairs(tiles) do
            local t = read(p)
            if not t then return false end
            if t.shape == 'WALL' then
                if held and held(p.x, p.y, p.z) then return false end
                if t.warm or U.dig_forbidden(p.x, p.y, p.z) or U.dig_near_hazard(p.x, p.y, p.z, hazards) then
                    return false
                end
                local f = dfhack.maps.getTileFlags(p.x, p.y, p.z)
                local block = dfhack.maps.getTileBlock(p.x, p.y, p.z)
                if not f or not block then return false end
                if t.designated or jobs[key(p)] then
                    if p.kind ~= 'Default' or (t.designated and f.dig ~= df.tile_dig_designation.Default) then return false end
                else
                    flags[#flags + 1] = {pos = p, flags = f, block = block}
                end
            elseif t.shape ~= 'FLOOR' and t.shape ~= 'BOULDER' and t.shape ~= 'PEBBLES' then return false end
        end
        if dry or #flags == 0 then return true end
        local touched = {}
        local ok = pcall(function()
            for _, t in ipairs(flags) do
                t.old_dig, t.old_kind = t.flags.dig, t.pos.kind
                touched[#touched + 1] = t
                t.flags.dig = df.tile_dig_designation.Default
                t.pos.kind = 'Default'
                t.block.flags.designated = true
            end
        end)
        local called, saved = pcall(save)
        if called and saved then return ok end
        -- Only these writes were ours. Leave the block queued to reread its designations.
        for i = #touched, 1, -1 do
            local t = touched[i]
            pcall(function() t.flags.dig = t.old_dig end)
            t.pos.kind = t.old_kind
        end
        return false
    end
    return {
        save = save,
        mark = mark,
        approach_ready = function()
            local t, far = read(plan.tiles[1]), read(plan.tiles[2])
            return t and t.shape == 'FLOOR' and far and far.shape == 'FLOOR'
        end,
        ask = function(site, dry)
            local safe, bypass = enclosed(plan)
            if not safe then
                local reply = rejected('the mine entrance cannot be kept behind the bridge')
                reply.terminal = bypass or nil
                return reply
            end
            local at = I().at(site.x, site.y, site.z)
            if type(at) == 'number' then
                local gm = reqscript('ai-inner-game')
                local inner = gm.load()
                for _, w in ipairs(inner and inner.list or {}) do
                    if w.id == at and w.who == 'mine' and key(w.site) == key(site) then
                        if w.given_up then return {ok = false, terminal = true, error = 'the mine bridge was given up'} end
                        return {ok = true, id = at}
                    end
                end
                return rejected('the mine entrance overlaps another bridge')
            end
            return I().ask(site, dry)
        end,
        bridge_state = function(id) return I().state(id) end,
        still_safe = function()
            if not P.quiet(plan.tiles, beds()) then return false end
            return enclosed(plan)
        end,
    }
end

function advance(metal, dry)
    local hold = bridge_wait()
    if hold then return hold end
    local d = M().load()
    local plan = pending(d, metal)
    local incident = plan and d.incidents and d.incidents[plan.id]
    if incident and incident.active then return rejected('miners are recalled from this branch') end
    if plan then return P.advance(plan, game(plan, d), dry) end
end

function start(metal, marked, drift, dry, out)
    local hold = bridge_wait()
    if hold then return hold end
    if not drift or not drift.site then return rejected('no ore branch fits off a landing') end
    local site, tiles = drift.site, {}
    -- The drift starts with the mouth and a small blind pad for the bridge test.
    for _, p in ipairs(marked) do tiles[#tiles + 1] = {x = p.x, y = p.y, z = p.z} end
    local plan = {id = branch_id(site), kind = 'mine_ore', metal = metal, home = drift.home, site = site, tiles = tiles}
    if not P.quiet(tiles, beds()) or not enclosed(plan) then return rejected('the whole ore branch cannot be kept behind the bridge') end
    local d = M().load()
    if d.works[plan.id] then return rejected('that landing mouth already belongs to a mine') end
    local answer = P.start(plan, game(plan, d), dry)
    if not dry and answer.ok then I().watch_ensure() end
    if not answer.ok then return answer end
    out.mine_branch, out.tiles = answer.mine_branch, 2
    return out
end
