-- probe-rot-haul (0.110 2.4): why what is marked for the dump is not carried there. READ ONLY, needs nothing but DFHack.
--     dfhack-run lua -f <this file>        (once, and again half a day or more later: the same `ids` still waiting?)
-- Answers: is a refuse hauler free (haulers), can he walk to the dump and to the thing (reach), does a DumpItem job stand
-- untaken or suspended (jobs), what is really marked (marks: kind, dry or rotting, where), and DF's standing orders.
local json = require('json')
local out = {probe = 'rot-haul', errors = {}}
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
local M = dfhack.maps
out.orders, out.dumps, out.jobs, out.ids = {}, {}, {}, {}
out.haulers = {n = 0, squad = 0, burrowed = 0, by_job = {}, groups = {}}
out.job_counts = {n = 0, untaken = 0, suspended = 0}
out.marks = {n = 0, by = {}}
local function add(t, k) k = tostring(k) t[k] = (t[k] or 0) + 1 end
for _, k in ipairs({'gather_refuse', 'gather_refuse_outside', 'dump_corpses', 'dump_bones'}) do
    out.orders[k] = tostring(get(function() return df.global['standing_orders_' .. k] end))
end

local groups = out.haulers.groups                    -- the walk groups haulers stand in; '0' and '?' are no place at all
local function group(x, y, z) return tostring(get(function() return M.getWalkableGroup(xyz2pos(x, y, z)) end) or '?') end
local function reach(g) return g ~= '0' and g ~= '?' and groups[g] or 0 end
part('haulers', function()
    each('a hauler', dfhack.units.getCitizens(true), function(u)
        if not u.status.labors.HAUL_REFUSE then return end
        local j, soldier = u.job.current_job, u.military.squad_id >= 0
        out.haulers.n = out.haulers.n + 1
        if soldier then out.haulers.squad = out.haulers.squad + 1 end
        if #u.burrows > 0 then out.haulers.burrowed = out.haulers.burrowed + 1 end
        add(out.haulers.by_job, j and df.job_type[j.job_type] or soldier and 'none (soldier)' or 'none')
        local x, y, z = dfhack.units.getPosition(u)
        add(groups, x and group(x, y, z) or '?')
    end)
end)

part('dumps', function()
    each('a dump', df.global.world.buildings.other.ANY_ZONE, function(b)
        if df.civzone_type[b.type] ~= 'Dump' then return end
        local row = {id = b.id, x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2, z = b.z, reach = 0, tiles = {},
                     active = get(function() return b.spec_sub_flag.active end)}
        for x = b.x1, b.x2 do for y = b.y1, b.y2 do if dfhack.buildings.containsTile(b, x, y) then
            local g = group(x, y, b.z)
            add(row.tiles, g)
            row.reach = math.max(row.reach, reach(g))          -- haulers who could walk to its best tile
        end end end
        row.outside = get(function() return M.getTileFlags(b.x1, b.y1, b.z).outside end)
        out.dumps[#out.dumps + 1] = row
    end)
end)

local by_item = {}
part('jobs', function()
    local link = df.global.world.jobs.list.next
    while link do
        local j = link.item
        if j then part('a job', function()
            local t = df.job_type[j.job_type]
            local it = #j.items > 0 and j.items[0].item or nil
            if t ~= 'DumpItem' and not (it and it.flags.dump) then return end
            local w = dfhack.job.getWorker(j)
            if it then by_item[it.id] = true end
            local c = out.job_counts
            c.n, c.untaken = c.n + 1, c.untaken + (w and 0 or 1)
            c.suspended = c.suspended + (j.flags.suspend and 1 or 0)
            if #out.jobs < 40 then
                out.jobs[#out.jobs + 1] = {id = j.id, type = t, item = it and it.id or nil, worker = w and w.id or nil, suspended = j.flags.suspend or nil,
                                           first = j.flags.do_now or nil, x = j.pos.x, y = j.pos.y, z = j.pos.z, group = group(j.pos.x, j.pos.y, j.pos.z)}
            end
        end) end
        link = link.next
    end
end)

part('marks', function()
    each('a marked thing', df.global.world.items.other.IN_PLAY, function(it)
        local f = it.flags
        if not f.dump then return end
        out.marks.n = out.marks.n + 1
        if #out.ids < 400 then out.ids[#out.ids + 1] = it.id end
        local x, y, z = dfhack.items.getPosition(it)
        local cf = get(function() return it.corpse_flags end)
        local rots = f.rotten and 'rotten' or cf and (cf.rottable and 'rots' or 'dry') or 'other'
        local held = dfhack.items.getHolderBuilding(it)
        local place = held and ('in ' .. tostring(df.building_type[held:getType()])) or f.on_ground and 'floor' or 'held'
        local sky = x and get(function() return M.getTileFlags(x, y, z).outside end) and 'outside' or 'inside'
        local near = x and reach(group(x, y, z)) > 0 and 'reached' or 'NOT reached'
        add(out.marks.by, table.concat({tostring(df.item_type[it:getType()]), rots, place, sky, near, f.forbid and 'forbidden' or '-',
                                        by_item[it.id] and 'job' or 'no job'}, ' | '))
    end)
end)
print(json.encode(out, {pretty = false}))
