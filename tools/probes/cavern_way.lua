-- cavern_way (0.110 5.8): the cavern way of a loaded save: why its bridge isn't built (A), where its last tile's dig mark
-- went (B), why no place is found (C, F). READ ONLY, needs nothing but DFHack: the AI's record of the way is read from the
-- save itself, so it says the same whichever version of the AI is installed (0.109 and later).
--     dfhack-run lua -f <this file>        best twice: at once, and again some 200 ticks later or more
-- One JSON line. `verdicts` settle it: {about, answer, text}.
local json = require('json')
local out = {probe = 'cavern-way', errors = {}}
-- (each part stands alone: a name DFHack doesn't know costs that part or that one thing, and is told in `errors`)
local function get(f, ...) local ok, v = pcall(f, ...) if ok then return v end end
local function plain(s) return (tostring(s):gsub('[\128-\255%c]', '?')) end
local function part(name, f, ...)
    local ok, e = pcall(f, ...)
    if ok then return true end
    local r = out.errors[name] or {n = 0, first = plain(e):sub(1, 200)}
    r.n = r.n + 1
    out.errors[name] = r
end
local function each(name, list, f) for _, v in ipairs(list) do part(name, f, v) end end
part('date', function() out.year, out.tick, out.paused = df.global.cur_year, df.global.cur_year_tick, df.global.pause_state end)
out.verdicts, out.tiles, out.buildings = {}, {}, {}
local function verdict(about, answer, text) table.insert(out.verdicts, {about = about, answer = answer, text = text}) end
local function key(x, y, z) return ('%d,%d,%d'):format(x, y, z) end
local function group(x, y, z) return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) or 0 end
local STAIRS = {STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}

-- a tile, by the names the AI's own reader uses (ai-builder tile_info)
local function read(x, y, z)
    local tt = dfhack.maps.getTileType(x, y, z)
    local des, occ = dfhack.maps.getTileFlags(x, y, z)
    if not tt or not des then return nil end
    local a, block = df.tiletype.attrs[tt], dfhack.maps.getTileBlock(x, y, z)
    return {shape = df.tiletype_shape[a.shape], material = df.tiletype_material[a.material], mark = df.tile_dig_designation[des.dig],
            marked = des.dig ~= df.tile_dig_designation.No, hidden = des.hidden, outside = des.outside, wet = des.flow_size > 0,
            aquifer = des.water_table, feature = des.feature_local or des.feature_global,
            warm = block ~= nil and block.temperature_1[x & 15][y & 15] >= 10075, building = occ.building ~= df.tile_building_occ.None}
end

local count, main = {}, 0             -- the citizens' walk groups, the largest one
part('citizens', function()
    each('a citizen', dfhack.units.getCitizens(true), function(u)
        local x, y, z = dfhack.units.getPosition(u)
        local g = x and group(x, y, z) or 0
        if g == 0 then return end
        count[g] = (count[g] or 0) + 1
        if main == 0 or count[g] > count[main] then main = g end
    end)
    out.main_group, out.citizens_there = main, count[main] or 0
end)

local digs = {}                       -- every dig job on the list by tile, and what jobs without a miner look like
part('dig jobs', function()
    local d = {held = 0, waiting = 0, marked = 0}
    out.dig_jobs = d
    local link = df.global.world.jobs.list.next
    while link do
        local j = link.item
        if j then part('a dig job', function()
            local ty = df.job_type[j.job_type] or ''
            if not (ty:match('^Dig') or ty:match('^Carve.*Staircase') or ty == 'CarveRamp') then return end
            local worker = dfhack.job.getWorker(j)
            local k = worker and 'held' or 'waiting'
            d[k] = d[k] + 1
            digs[key(j.pos.x, j.pos.y, j.pos.z)] = {type = ty, worker = worker and worker.id or nil, suspended = j.flags.suspend}
            local f = dfhack.maps.getTileFlags(j.pos.x, j.pos.y, j.pos.z)
            if f and f.dig ~= df.tile_dig_designation.No then d.marked = d.marked + 1 end
        end) end
        link = link.next
    end
    local n = d.held + d.waiting
    if n > 0 then
        local a = d.marked == 0 and 'yes' or d.marked == n and 'no' or 'sometimes'
        verdict('does a posted dig job take the mark off its tile', a, ('%d jobs, %d of them with the mark still on the tile. %s'):format(n, d.marked,
                a == 'yes' and '0.110 is right about B' or a == 'no' and '0.110\'s reason for B is wrong' or 'It depends on the job'))
    end
end)

local function show(name, p)
    part('tile ' .. name, function()
        local t = read(p.x, p.y, p.z) or {shape = 'unread'}
        t.x, t.y, t.z, t.group, t.job = p.x, p.y, p.z, group(p.x, p.y, p.z), digs[key(p.x, p.y, p.z)]
        out.tiles[name] = t
    end)
    return out.tiles[name] or {}
end
local function show_building(name, p)
    part('building ' .. name, function()
        local b = dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z))
        if not b then out.buildings[name] = {there = false} return end
        local row = {there = true, id = b.id, kind = df.building_type[b:getType()], stage = b:getBuildStage(), of = b:getMaxBuildStage(), jobs = {}}
        out.buildings[name] = row
        if df.building_bridgest:is_instance(b) then
            row.raised, row.raising, row.lowering = b.gate_flags.raised, b.gate_flags.raising, b.gate_flags.lowering
        elseif df.building_hatchst:is_instance(b) then row.closed, row.forbidden = b.door_flags.closed, b.door_flags.forbidden
        elseif df.building_trapst:is_instance(b) then row.links = #b.linked_mechanisms end
        for _, j in ipairs(b.jobs) do
            local w = dfhack.job.getWorker(j)
            row.jobs[#row.jobs + 1] = {type = df.job_type[j.job_type], worker = w and w.id or nil, suspended = j.flags.suspend, items = #j.items}
        end
    end)
end

local d = get(dfhack.persistent.getSiteData, 'ai-overseer/cavern-way', {})
if type(d) ~= 'table' then d = {} end
local p = type(d.plan) == 'table' and d.plan or nil

-- C, F: no way planned. What stands under the fort's levels: free floors the citizens walk, and where the rock below ends
local function levels()
    local seen = {}
    for _, b in ipairs(df.global.world.map.map_blocks) do
        local bx, by, z = b.map_pos.x, b.map_pos.y, b.map_pos.z
        for dx = 1, 15, 3 do for dy = 1, 15, 3 do
            if b.walkable[dx][dy] == main and (not seen[z] or seen[z].floor < 40) then
                local t = read(bx + dx, by + dy, z)
                if t and t.shape == 'FLOOR' and not t.building and not t.outside then
                    local s = seen[z] or {floor = 0, ends = {}}
                    seen[z] = s
                    s.floor = s.floor + 1
                    local dz, why = 0, nil
                    repeat
                        dz = dz + 1
                        local c = read(bx + dx, by + dy, z - dz)
                        why = not c and 'the map ends' or c.warm and 'warm' or c.aquifer and 'aquifer' or c.shape ~= 'WALL' and tostring(c.shape)
                              or c.feature and 'feature' or c.marked and 'marked' or dz >= 45 and 'rock' or nil
                    until why
                    local k = ('%02d levels down: %s'):format(dz, why)
                    s.ends[k] = (s.ends[k] or 0) + 1
                end
            end
        end end
    end
    out.levels = {}
    for z, s in pairs(seen) do table.insert(out.levels, {z = z, floor = s.floor, ends = s.ends}) end
    table.sort(out.levels, function(a, b) return a.z < b.z end)
end

local function way()
    out.record = {marks = d.breach_marks, given_up = type(d.bridge_given_up) == 'table' and plain(d.bridge_given_up.why) or nil}
    local top, n = p.top, #p.tunnel
    show('top', top)
    local foot = show('foot of the stair', {x = top.x, y = top.y, z = p.bottom_z})
    show('bridge tile', p.tunnel[1])
    if n > 1 then show('digger\'s place', p.tunnel[n - 1]) end
    show_building('hatch', top)
    show_building('bridge', p.tunnel[1])
    if type(d.lever) == 'table' then show_building('lever', d.lever) end
    if type(d.bridge_lever) == 'table' then show_building('bridge lever', d.bridge_lever) end

    part('the levels at the stair', function()
        -- floors beside the stair between its hatch and its foot: the way in for the bridge's builders while the hatch is shut
        local near, joins = 0, {}
        for z = top.z - 1, p.bottom_z, -1 do for dx = -1, 1 do for dy = -1, 1 do
            local x, y = top.x + dx, top.y + dy
            local own = z == p.bottom_z and p.tunnel[1].x == x and p.tunnel[1].y == y
            local t = not (dx == 0 and dy == 0) and not own and read(x, y, z)
            if t and t.shape and t.shape ~= 'WALL' and t.shape ~= 'EMPTY' and not t.feature then
                local g = group(x, y, z)
                if g == main then near = near + 1 end
                if #joins < 30 then joins[#joins + 1] = {x = x, y = y, z = z, shape = t.shape, group = g} end
            end
        end end end
        out.joins = joins
        if #joins > 0 and near == 0 then
            verdict('are the bridge\'s builders cut off', foot.group == main and 'no' or 'yes',
                    ('%d tiles touch the stair, none where the citizens walk. %s'):format(#joins, foot.group == main
                    and 'They get to its foot all the same: the hatch is open' or '0.110 is right about A'))
        elseif near > 0 then
            verdict('are the bridge\'s builders cut off', 'no', ('%d tiles where the citizens walk touch the stair'):format(near))
        else
            verdict('are the bridge\'s builders cut off', foot.group == main and 'no' or 'yes', 'No level touches the stair: only its hatch leads down')
        end
    end)

    local t = show('last tile', p.door)
    show('cavern side', p.out)
    if t.shape == 'WALL' and (tonumber(d.breach_marks) or 0) > 0 then
        local a = t.job and (t.marked and 'job and mark' or 'job, no mark') or t.marked and 'mark, no job' or 'neither'
        verdict('what is on the last tile', a, ('Ordered %s times. %s'):format(tostring(d.breach_marks),
                a == 'job, no mark' and 'Read as lost before 0.110' or a == 'neither' and 'Taken off by something: look for a cancellation' or 'It waits for a miner'))
    end
    part('rock left', function()
        local left, cells = 0, {}
        for _, c in ipairs(p.spur or {}) do cells[#cells + 1] = c end
        for _, c in ipairs(p.tunnel) do cells[#cells + 1] = c end
        for z = top.z, p.bottom_z, -1 do cells[#cells + 1] = {x = top.x, y = top.y, z = z, stair = true} end
        for _, c in ipairs(cells) do
            local s = (read(c.x, c.y, c.z) or {}).shape
            if s == 'WALL' or c.stair and not STAIRS[s] then left = left + 1 end
        end
        out.rock_left, out.cells = left, #cells
    end)
end

if p then
    out.planned = true
    part('the way', way)
else
    out.planned = false
    out.refused = plain(type(d.refused) == 'table' and d.refused.why or 'nothing on record')
    part('levels', levels)
end
print(json.encode(out, {pretty = false}))
