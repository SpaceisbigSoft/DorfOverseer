-- probe-rot-haul (0.110 2.4): why what is marked for the dump is not carried there. READ ONLY, needs no module of the AI's.
--     dfhack-run probe-rot-haul        (once, and again some game days later: the same `ids` still waiting?)
-- Answers: is a refuse hauler free (haulers), can he walk to the dump and to the thing (reach), does a DumpItem job stand
-- untaken or suspended (jobs), what is really marked (marks: kind, dry or rotting, where), and DF's two standing orders.
local json = require('json')
local M = dfhack.maps
local out = {orders = {}, dumps = {}, haulers = {n = 0, squad = 0, burrowed = 0, by_job = {}}, jobs = {}, marks = {n = 0, by = {}}, ids = {}}
local function get(fn) local ok, v = pcall(fn) if ok then return v end end
local function add(t, k) k = tostring(k) t[k] = (t[k] or 0) + 1 end
for _, k in ipairs({'gather_refuse', 'gather_refuse_outside', 'dump_corpses', 'dump_bones'}) do
    out.orders[k] = tostring(get(function() return df.global['standing_orders_' .. k] end))
end
out.date = {df.global.cur_year, df.global.cur_year_tick}

local haulers, groups = {}, {}
for _, u in ipairs(dfhack.units.getCitizens(true)) do
    if get(function() return u.status.labors[df.unit_labor.HAUL_REFUSE] end) then
        local j = u.job.current_job
        haulers[#haulers + 1] = u
        out.haulers.n = out.haulers.n + 1
        if u.military.squad_id >= 0 then out.haulers.squad = out.haulers.squad + 1 end
        if #u.burrows > 0 then out.haulers.burrowed = out.haulers.burrowed + 1 end
        add(out.haulers.by_job, j and df.job_type[j.job_type] or (u.military.squad_id >= 0 and 'none (soldier)' or 'none'))
        add(groups, get(function() return M.getWalkableGroup(u.pos) end) or '?')
    end
end
out.haulers.groups = groups

local function group(x, y, z) return tostring(get(function() return M.getWalkableGroup(xyz2pos(x, y, z)) end) or '?') end
for _, b in ipairs(df.global.world.buildings.other.ANY_ZONE) do
    local t = df.civzone_type[b.type]
    if t == 'Dump' or t == 'GarbageDump' then
        local row = {id = b.id, x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2, z = b.z, reach = 0, tiles = {},
                     active = get(function() return b.spec_sub_flag.active end)}
        for x = b.x1, b.x2 do for y = b.y1, b.y2 do
            local g = group(x, y, b.z)
            add(row.tiles, g)
            row.reach = row.reach + (groups[g] or 0)          -- haulers who could walk there, summed over its tiles
        end end
        row.outside = get(function() return M.getTileFlags(b.x1, b.y1, b.z).outside end)
        out.dumps[#out.dumps + 1] = row
    end
end

local by_item, link = {}, df.global.world.jobs.list.next
while link do
    local j = link.item
    local t = j and df.job_type[j.job_type]
    if t == 'DumpItem' or (t and get(function() return #j.items > 0 and j.items[0].item.flags.dump end)) then
        local w = get(function() return dfhack.job.getWorker(j) end)
        local id = get(function() return j.items[0].item.id end)
        if id then by_item[id] = true end
        if #out.jobs < 40 then
            out.jobs[#out.jobs + 1] = {id = j.id, type = t, item = id, worker = w and w.id or nil, suspended = j.flags.suspend or nil,
                                       first = j.flags.do_now or nil, to = {j.pos.x, j.pos.y, j.pos.z, group = group(j.pos.x, j.pos.y, j.pos.z)}}
        end
    end
    link = link.next
end

for _, it in ipairs(df.global.world.items.other.IN_PLAY) do
    local f = it.flags
    if f.dump then
        out.marks.n = out.marks.n + 1
        local x, y, z = dfhack.items.getPosition(it)
        local kind = df.item_type[it:getType()]
        local cf = get(function() return it.corpse_flags end)
        local rots = f.rotten and 'rotten' or cf and (cf.rottable and 'rots' or 'dry') or 'other'
        local held = get(function() return dfhack.items.getHolderBuilding(it) end)
        local place = held and ('in ' .. tostring(df.building_type[held:getType()])) or f.on_ground and 'floor' or 'held'
        local out_ = x and get(function() return M.getTileFlags(x, y, z).outside end) and 'outside' or 'inside'
        local reach = x and groups[group(x, y, z)] and 'reached' or 'NOT reached'
        add(out.marks.by, table.concat({kind, rots, place, out_, reach, f.forbid and 'forbidden' or '-', by_item[it.id] and 'job' or 'no job'}, ' | '))
        if #out.ids < 150 then out.ids[#out.ids + 1] = it.id end
    end
end
print(json.encode(out))
