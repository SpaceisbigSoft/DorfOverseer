-- soldier-work (0.111): what keeps a soldier from a civil job? READ ONLY, needs nothing but DFHack.
--     dfhack-run lua -f <this file>        (once before and once some days after a change; compare `squads`)
-- For each squad: its routine, this month's order to train and how many DF holds to it (min_count), who is on it
-- (order_assignments), the uniform mode, what the flasks are filled with. For each soldier without a job: is he on the
-- month's order, in a training activity, in a burrow, and which hauling labours has he on? `untaken`: civil jobs
-- nobody has taken. Expected if DF's "Constant training" is the cause: min_count = the squad's size, every jobless
-- man `ordered`; and on Ready (no order) men with civil jobs.
local json = require('json')
local out = {probe = 'soldier-work', errors = {}, squads = {}, untaken = {}}
local function plain(s) return (tostring(s):gsub('[\128-\255%c]', '?')) end
local function part(name, f, ...)
    local ok, e = pcall(f, ...)
    if ok then return true end
    local r = out.errors[name] or {n = 0, first = plain(e):sub(1, 200)}
    r.n = r.n + 1
    out.errors[name] = r
end
local function add(t, k) k = tostring(k) t[k] = (t[k] or 0) + 1 end
part('date', function() out.year, out.tick, out.paused = df.global.cur_year, df.global.cur_year_tick, df.global.pause_state end)
local month = (out.tick or 0) // 33600
local LIVE = {LifeSupport = true, TidyUp = true, Leisure = true}
local function class(j) return df.job_type_class[df.job_type.attrs[j.job_type].type] end

local drilling = {}                       -- unit id -> the training activity he is in
part('activities', function()
    for _, a in ipairs(df.global.world.activities.all) do
        for _, ev in ipairs(a.events) do
            local name = df.activity_event_type[ev:getType()]
            if name == 'CombatTraining' or name == 'Sparring' or name == 'IndividualSkillDrill' or name == 'SkillDemonstration'
                    or name == 'RangedPractice' then
                pcall(function() for _, id in ipairs(ev.participants.units) do drilling[id] = name end end)
            end
        end
    end
end)

part('squads', function()
    local fort = df.historical_entity.find(df.global.plotinfo.group_id)
    for _, sid in ipairs(fort.squads) do part('a squad', function()
        local sq = df.squad.find(sid)
        local mo = sq.schedule.routine[sq.cur_routine_idx].month[month]
        local row = {id = sid, routine = plain(df.global.plotinfo.alerts.routines[sq.cur_routine_idx].name), orders = #sq.orders,
                     uniform = df.squad_civilian_uniform_type[mo.uniform_mode], sleep = df.squad_sleep_option_type[mo.sleep_mode],
                     month_orders = {}, men = 0, does = {}, jobless = {}}
        part('supplies', function() row.water, row.food = df.squad_water_level_type[sq.supplies.carry_water], sq.supplies.carry_food end)
        for _, so in ipairs(mo.orders) do
            table.insert(row.month_orders, {type = df.squad_order_type[so.order:getType()], min_count = so.min_count})
        end
        for i, pos in ipairs(sq.positions) do
            local hf = pos.occupant ~= -1 and df.historical_figure.find(pos.occupant)
            local u = hf and df.unit.find(hf.unit_id)
            if u and dfhack.units.isActive(u) and not dfhack.units.isDead(u) then
                row.men = row.men + 1
                local j = u.job.current_job
                local ordered = i < #mo.order_assignments and mo.order_assignments[i].assigned_order_idx >= 0
                add(row.does, j and (LIVE[class(j)] and 'live' or 'work: ' .. df.job_type[j.job_type]) or drilling[u.id]
                    or #u.social_activities > 0 and 'company' or 'nothing')
                if not j then
                    local hauls = 0
                    for l, on in pairs(u.status.labors) do if on and tostring(l):find('^HAUL_') then hauls = hauls + 1 end end
                    table.insert(row.jobless, {unit = u.id, ordered = ordered, drill = drilling[u.id], burrows = #u.burrows, hauls = hauls,
                                               discipline = dfhack.units.getNominalSkill(u, df.job_skill.DISCIPLINE, true)})
                end
            end
        end
        table.insert(out.squads, row)
    end) end
end)

part('jobs', function()
    local link = df.global.world.jobs.list.next
    while link do
        local j = link.item
        if j and not j.flags.suspend and not dfhack.job.getWorker(j) and not LIVE[class(j)] then add(out.untaken, df.job_type[j.job_type]) end
        link = link.next
    end
end)
print(json.encode(out, {pretty = false}))
