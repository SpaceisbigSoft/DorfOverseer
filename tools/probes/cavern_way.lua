-- (0.110 5.8) A read-only look at the cavern way of a loaded save: why its bridge isn't
-- built (A), where its last tile's dig mark went (B), why no place is found (C, F).
-- Nothing is written, marked, pulled or kept. Works on 0.109 and later. Paused or not:
--     dfhack-run lua "assert(loadfile([[...\tools\probes\cavern_way.lua]]))()"
-- Best twice: at once, and again some 200 ticks after the way marked its last tile.
-- The lines that settle it start with VERDICT.

local W, U, B = reqscript('ai-cavern-way'), reqscript('ai-util'), reqscript('ai-builder')
local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end return 'unread (' .. tostring(v):sub(1, 80) .. ')' end
local function group(p) return try(dfhack.maps.getWalkableGroup, xyz2pos(p.x, p.y, p.z)) end
local function key(p) return ('%d,%d,%d'):format(p.x, p.y, p.z) end
local function say(...) local t = {...}; for i = 1, select('#', ...) do t[i] = tostring(t[i]) end print(table.concat(t, ' ')) end

-- the citizens' walk groups, the largest first
local count, main = {}, 0
for _, u in ipairs(dfhack.units.getCitizens(true)) do
    local g = group(u.pos)
    if g ~= 0 then count[g] = (count[g] or 0) + 1; if main == 0 or count[g] > count[main] then main = g end end
end
say('tick', df.global.cur_year, df.global.cur_year_tick, 'main walk group', main, 'with', count[main] or 0, 'citizens')

-- every dig job on the list by tile, and what jobs without a miner look like
local digs, held, waiting, both = {}, 0, 0, 0
local link = df.global.world.jobs.list.next
while link do
    local j = link.item
    local ty = j and df.job_type[j.job_type] or ''
    if ty:match('^Dig') or ty:match('^Carve.*Staircase') or ty == 'CarveRamp' then
        local worker = dfhack.job.getWorker(j)
        if worker then held = held + 1 else waiting = waiting + 1 end
        digs[key(j.pos)] = {j = j, ty = ty, worker = worker}
        local f = dfhack.maps.getTileFlags(j.pos.x, j.pos.y, j.pos.z)
        if f and f.dig ~= df.tile_dig_designation.No then both = both + 1 end
    end
    link = link.next
end
say('dig jobs: held by a miner', held, ', waiting without one', waiting, ', of all these still marked on the tile', both)
if held + waiting > 0 then
    say('VERDICT a posted dig job', both == 0 and 'takes the mark off its tile (0.110 is right)'
        or both == held + waiting and 'KEEPS the mark on its tile (0.110\'s reason for B is wrong)' or 'sometimes keeps the mark')
end

local function show(name, p)
    local t = B.tile_info(p.x, p.y, p.z) or {}
    local f = dfhack.maps.getTileFlags(p.x, p.y, p.z)
    local d = digs[key(p)]
    say(name, key(p), t.shape, t.material, 'group', group(p), 'mark', f and df.tile_dig_designation[f.dig],
        t.hidden and 'hidden' or '', t.warm and 'warm' or '', t.aquifer and 'aquifer' or '', t.liquid and 'wet' or '',
        t.feature and 'feature' or '', d and ('job ' .. d.ty .. (d.worker and ' held' or ' waiting') .. ' suspend='
        .. tostring(d.j.flags.suspend)) or '')
    return t, d, f
end
local function show_building(name, p)
    local b = dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z))
    if not b then say(name, key(p), 'no building'); return end
    local g = try(function() return b.gate_flags end)
    say(name, key(p), df.building_type[b:getType()], 'id', b.id, 'stage', b:getBuildStage(), 'of', b:getMaxBuildStage(),
        type(g) ~= 'string' and ('raised=' .. tostring(try(function() return g.raised end)) .. ' raising='
        .. tostring(try(function() return g.raising end)) .. ' lowering=' .. tostring(try(function() return g.lowering end))) or '')
    for _, j in ipairs(b.jobs) do
        local w = dfhack.job.getWorker(j)
        say('   job', df.job_type[j.job_type], w and 'held' or 'no worker', 'suspend=' .. tostring(j.flags.suspend), 'items', #j.items)
    end
end

local d = U.site_get(W.SITE_KEY, {})
local p = type(d) == 'table' and d.plan
if type(p) ~= 'table' then
    say('no way planned; refused:', type(d) == 'table' and d.refused and d.refused.why or 'nothing')
    -- C, F: what stands under the fort's lowest rooms (each level's first few free floors)
    local seen = {}
    for _, r in ipairs(try(B.registry_report) or {}) do
        local b = type(r) == 'table' and r.bounds
        if type(b) == 'table' and tonumber(r.z) then
            local x1, y1, x2, y2 = tonumber(b.x1 or b[1]), tonumber(b.y1 or b[2]), tonumber(b.x2 or b[3]), tonumber(b.y2 or b[4])
            local s = seen[r.z] or {floor = 0, why = {}}
            seen[r.z] = s
            for y = y1, y2, 2 do for x = x1, x2, 2 do
                local t = B.tile_info(x, y, r.z)
                if s.floor < 40 and t and t.shape == 'FLOOR' and not t.building then
                    s.floor = s.floor + 1
                    local dz = 0
                    repeat
                        dz = dz + 1
                        local c = B.tile_info(x, y, r.z - dz)
                    until dz >= 45 or not c or c.shape ~= 'WALL' or c.feature or c.aquifer or c.warm or c.designated
                    s.why[dz] = (s.why[dz] or 0) + 1
                end
            end end
        end
    end
    local zs = {}
    for z in pairs(seen) do zs[#zs + 1] = z end
    table.sort(zs)
    for _, z in ipairs(zs) do
        local w = {}
        for dz, n in pairs(seen[z].why) do w[#w + 1] = ('%d levels down x%d'):format(dz, n) end
        table.sort(w)
        say('level z', z, 'free floors', seen[z].floor, ': rock ends', table.concat(w, ', '))
    end
    return
end

local s = W.status(d)
say('state', s.state, 'gate', s.gate, 'hatch closed', s.hatch_closed, 'linked', s.linked, 'bridge up', s.bridge_up,
    'bridge linked', s.bridge_linked, 'breached', s.breached, 'marks', d.breach_marks, 'given up',
    type(d.bridge_given_up) == 'table' and d.bridge_given_up.why)
show('top', p.top)
local foot = {x = p.top.x, y = p.top.y, z = p.bottom_z}
show('foot of the stair', foot)
show('bridge tile', p.tunnel[1])
show('digger\'s place', p.tunnel[#p.tunnel - 1])
show_building('hatch', p.top)
show_building('bridge', p.tunnel[1])
if type(d.lever) == 'table' then show_building('lever', d.lever) end
if type(d.bridge_lever) == 'table' then show_building('bridge lever', d.bridge_lever) end
local joins, near = W.column_joins(B.tile_info, p), false
for _, j in ipairs(joins) do show('joined level', j); if group(j) == main then near = true end end
if #joins > 0 and not near then
    say('VERDICT', #joins, 'fort level(s) touch the stair, none in the citizens\' walk group: the bridge\'s builders '
        .. (group(foot) == main and 'can get there all the same (the hatch is open)' or 'are cut off (0.110 is right about A)'))
elseif #joins > 0 then say('VERDICT a level the citizens walk reaches the stair: the builders are not cut off by the hatch') end

local t, job, f = show('last tile', p.door)
show('cavern side', p.out)
if t.shape == 'WALL' and (d.breach_marks or 0) > 0 then
    local marked = f and f.dig ~= df.tile_dig_designation.No
    say('VERDICT the last tile, ordered', d.breach_marks, 'times:', job and 'its job is on the list'
        .. (marked and '' or ', its mark gone: read as lost before 0.110') or marked and 'marked, no job yet'
        or 'no mark and no job: taken off by something, look for a cancellation')
end
local open = 0
for _, c in ipairs(W.plan_cells(p)) do if (B.tile_info(c.x, c.y, c.z) or {}).shape == 'WALL' then open = open + 1 end end
say('tiles of the way still rock', open)
