-- ai-scenario-thrower (0.118): what keeps a bolt thrower empty (brain/scenario_thrower.py). One engine, four stretches, one thing
-- changed at each; the first in which a bolt gets into it names the cause.
--
-- Called by ai-feat-scenario alone, which refuses every fort but a marked copy of the bench's own before it comes here.
-- T: that file's readers and helpers; the record and its looks are ai-scenario-scenes' (begin_scene, facts).
--
--   as_is     the fort as it stands: its own bolts, its own claims
--   claimed   STACKS stacks of 25 iron bolts laid on the floor beside the engine, put on a crossbow squad's list as DF keeps it
--   freed     the claim taken off (every squad's wish cut to what it holds, or DF would claim them again); any the
--             soldiers fetched meanwhile laid anew
--   first     its load job goes before other work (do_now)
-- {engine, x, y, z, made (built by the bench), phase, phases = {[name] = {at, looks, job (looks with one), jobs (different ones), worker, near
--  (most bolts in reach), lying (looks with a stack of ours in reach), claimed_again, link}}, wants, loaded, loaded_at, by, took_claimed,
--  put_first (looks at which its job was put first), fed (looks with a stack of the fort's own reserve kept for it), took_fed, gone_at, alert (looks), over}
--@ module = true

PHASES = {{'as_is', 2}, {'claimed', 3}, {'freed', 3}, {'first', 2}}       -- name, days
DAY, BEAT, WHOLE = 1200, 25, 200                                       -- ticks: a day, a look at the job, one at the whole chain
STACKS, EACH = 4, 25
NAME = 'AI bolt thrower'

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end
local function reject(why) return {ok = false, rejected = true, error = why} end

-- == The game (tests replace GAME's functions) ==

GAME = {}
function GAME.now() return df.global.cur_year * 403200 + df.global.cur_year_tick end
function GAME.thrower() return reqscript('ai-thrower') end
-- (0.118n2) the stack the fort itself keeps for this engine now (ai-thrower-feed), or nil
function GAME.fed(id) return (reqscript('ai-thrower-feed').state()[tostring(id)] or {}).item end
function GAME.building(id) return df.building.find(id) end
function GAME.standing(owned)
    for _, b in ipairs(df.global.world.buildings.all) do
        if (not owned or owned[b.id]) and b:getType() == df.building_type.SiegeEngine and b.type == df.siegeengine_type.BoltThrower and b.name == NAME
                and b:getBuildStage() >= b:getMaxBuildStage() then return b end
    end
end
local function maker()
    for _, u in ipairs(dfhack.units.getCitizens(true)) do if dfhack.units.isAdult(u) then return u end end
end
local function create(kind, subtype)
    local mi = dfhack.matinfo.find('INORGANIC:IRON')
    local got = dfhack.items.createItem(maker(), df.item_type[kind], subtype or -1, mi.type, mi.index, false)
    return assert(type(got) == 'table' and got[1], 'no ' .. kind .. ' could be made')
end
-- (0.120) Both scenes use the AI's sites. Firing also needs room for the army.
local function bolt_site(entrances, fits)
    local W, last = reqscript('ai-defence-works'), nil
    for _, e in ipairs(entrances or {}) do
        if e.kind ~= 'cavern' and e.x then
            local s, why = W.GAME.bolt_spot(e)
            last = why or last
            if s then
                if not fits or fits(s) == true then return s end
                last = 'no open ground in front of the place for one'
            end
        end
    end
    return nil, last or 'no free floor behind an opening at any way in'
end

function GAME.fire_site(entrances, fits) return bolt_site(entrances, fits) end

-- a place as the AI itself finds one, the engine finished on it at once; the building, or nil and why
function GAME.build(entrances, fits)
    local s, why = bolt_site(entrances, fits)
    if not s then return nil, why end
    local items = {}
    for _, k in ipairs({'BOLT_THROWER_PARTS', 'BIN', 'TRAPPARTS', 'CHAIN'}) do items[#items + 1] = create(k) end
    local b, no = require('dfhack.buildings').constructBuilding{
        type = df.building_type.SiegeEngine, subtype = df.siegeengine_type.BoltThrower,
        pos = xyz2pos(s.x, s.y, s.z), items = items,
    }
    if not b then return nil, tostring(no) end
    local ok, done, err = pcall(reqscript('ai-scenario-hatch').finish, b)
    if not ok or not done then
        pcall(dfhack.buildings.deconstruct, b)
        return nil, 'it was not finished: ' .. tostring(ok and err or done)
    end
    reqscript('ai-siege').engine_set(b, {s.dx, s.dy}, NAME)
    return b
end
function GAME.keep() return reqscript('ai-siege').engines_use(true, false) end
function GAME.action(b) return df.siegeengine_action[b.action] end

-- (0.120) Find the bolt subtype for either scene.
local function bolt_subtype()
    local sub
    for i, d in ipairs(df.global.world.raws.itemdefs.ammo) do if d.id == 'ITEM_AMMO_BOLTS' then sub = d.subtype or i end end
    return assert(sub, 'no bolts in this world')
end

-- a stack on the floor at p; its item
function GAME.lay(p)
    local it = create('AMMO', bolt_subtype())
    it:setStackSize(EACH)
    it.flags.forbid = false
    assert(dfhack.items.moveToGround(it, xyz2pos(p.x, p.y, p.z)), 'a stack could not be laid down')
    return it
end
function GAME.item(id) return df.item.find(id) end
function GAME.lists() return df.global.plotinfo.equipment end
function GAME.is_ammo(a) return a.item_type == df.item_type.AMMO end
function GAME.fits(it, a) return it:isMatchingAmmoItem(a) end      -- (DF's own test: kind, metal or wood)
function GAME.begin(scene, fn, T) return reqscript('ai-scenario-scenes').begin_scene('thrower', scene, BEAT, fn, T) end

-- == Claims, as DF keeps them: the entry's `assigned` and the fort's two lists, all in id order ==

local function put_in(v, id)
    local at = #v
    for i = 0, #v - 1 do
        if v[i] == id then return end
        if v[i] > id then at = i break end
    end
    v:insert(at, id)
end
local function take_out(v, id) for i = #v - 1, 0, -1 do if v[i] == id then v:erase(i) end end end

local function entries()
    local out = {}
    for _, sq in ipairs(GAME.thrower().GAME.squads()) do
        for _, a in ipairs(sq.ammo.ammunition) do if GAME.is_ammo(a) then out[#out + 1] = a end end
    end
    return out
end
local function units(list)
    local n = 0
    for _, id in ipairs(list) do local it = GAME.item(id); if it then n = n + it:getStackSize() end end
    return n
end
function claim(ids, was)
    -- (0.118) an entry that takes them: DF strikes bolts of the wrong stuff off a list. None left by now: nobody claims them
    local list, eq, it = entries(), GAME.lists(), GAME.item(ids[1])
    local a = list[1]
    for i = #list, 1, -1 do if it and try(GAME.fits, it, list[i]) == true then a = list[i] end end
    if not a then return end
    was[#was + 1] = {a = a, amount = a.amount}
    a.amount = a.amount + #ids * EACH
    for _, id in ipairs(ids) do
        put_in(a.assigned, id); take_out(eq.items_unassigned.AMMO, id); put_in(eq.items_assigned.AMMO, id)
    end
end
function release(ids, was)
    local eq = GAME.lists()
    for _, a in ipairs(entries()) do
        for _, id in ipairs(ids) do take_out(a.assigned, id) end
        was[#was + 1] = {a = a, amount = a.amount}
        a.amount = math.min(a.amount, units(a.assigned))
    end
    for _, id in ipairs(ids) do take_out(eq.items_assigned.AMMO, id); put_in(eq.items_unassigned.AMMO, id) end
end
-- the squads' wishes as they were, the oldest last; an entry taken off meanwhile is not touched
function put_back(was)
    local here = entries()
    for i = #was, 1, -1 do
        for _, a in ipairs(here) do if a == was[i].a then a.amount = was[i].amount break end end
    end
end

-- == The scene ==

local function floor_beside(b, T)
    for _, d in ipairs({{0, 1}, {0, -1}, {1, 0}, {-1, 0}, {1, 1}, {-1, 1}, {1, -1}, {-1, -1}}) do
        local p = {x = b.centerx + d[1], y = b.centery + d[2], z = b.z}
        local g = T.group(p)
        if g and g > 0 and g == T.interior_group() then return p end
    end
end

-- of ours, the stacks nobody carries and no engine holds
local function lying(ids)
    local out, TH = {}, GAME.thrower()
    for _, id in ipairs(ids) do
        local it = GAME.item(id)
        if it and not it.flags.in_building and not (it.flags.in_inventory and TH.GAME.holder(it)) then out[#out + 1] = id end
    end
    return out
end

local function lay(run, n)
    for _ = 1, n do table.insert(run.ids, GAME.lay(run.spot).id) end
end

local function put_first(s, j)
    if j then j.flags.do_now, s.put_first = true, (s.put_first or 0) + 1 end
end

function enter(run, s, name, t)
    s.phase = name
    s.phases[name] = {at = t, looks = 0, job = 0, jobs = 0, worker = 0, near = 0, lying = 0}
    run.job_id = nil
    if name == 'claimed' then
        lay(run, STACKS)
        claim(run.ids, run.was)
    elseif name == 'freed' then
        run.ids = lying(run.ids)
        lay(run, STACKS - #run.ids)
        release(run.ids, run.was)
    elseif name == 'first' then
        local b = GAME.building(s.engine)
        put_first(s, b and GAME.thrower().load_job(b))      -- (at once: loaded before the next look, it was this that did it)
    end
end

local function whole(s, p, b, ids, claimed)
    local c = GAME.thrower().chain(b, claimed)
    p.link, p.near, p.hands = c.link, math.max(p.near, c.bolts.near), c.hands
    s.wants = c.job and c.job.wants or s.wants
    s.bolts = c.bolts
    if c.alert then s.alert = (s.alert or 0) + 1 end
    if s.phase == 'freed' or s.phase == 'first' then
        for _, id in ipairs(ids) do if claimed[id] then p.claimed_again = true end end
    end
end

function look(run, s)
    local t = GAME.now()
    if s.gone_at or s.loaded_at or s.over then return end
    local b = GAME.building(s.engine)
    if not b then s.gone_at = t return end
    s.use = GAME.action(b)
    local TH, p = GAME.thrower(), s.phases[s.phase]
    local inside, took = 0, run.took
    -- (0.118o) the reserve goes on to the next stack as soon as this one is carried or in the engine: known by the job that took it, or kept a look ago
    local fed, before = try(GAME.fed, b.id), run.fed
    if fed then s.fed = (s.fed or 0) + 1 end
    run.fed = fed
    for _, c in ipairs(b.contained_items) do
        if c.use_mode == df.building_item_role_type.TEMP then
            inside = inside + c.item:getStackSize()
            local id = c.item.id
            if id == fed or id == before or run.fed_on and run.fed_on.item == id then s.took_fed = true end
            if took or (run.claimed or {})[c.item.id] then s.took_claimed = true end
        end
    end
    if inside > 0 then s.loaded, s.loaded_at, s.by = inside, t, s.phase return end
    p.looks = p.looks + 1
    if #lying(run.ids) > 0 then p.lying = p.lying + 1 end
    local j = TH.load_job(b)
    -- (a claimed stack on this very job: a job dropped, or its stack taken off it, brought nothing)
    if not j or j.id ~= run.took or #j.items == 0 then run.took = nil end
    if not j or #j.items == 0 or run.fed_on and run.fed_on.job ~= j.id then run.fed_on = nil end
    if j then
        p.job = p.job + 1
        if j.id ~= run.job_id then p.jobs, run.job_id = p.jobs + 1, j.id end
        if TH.GAME.worker(j) then p.worker = p.worker + 1 end
        for _, r in ipairs(j.items) do
            if (run.claimed or {})[r.item.id] then run.took = j.id end
            if r.item.id == fed then run.fed_on = {job = j.id, item = fed} end
        end
        if s.phase == 'first' then put_first(s, j) end
    end
    -- (who claims what is kept from the last whole look: a stack on its way in may be off its list already)
    if not run.whole_at or t - run.whole_at >= WHOLE then
        run.whole_at, run.claimed = t, TH.claims()
        whole(s, p, b, run.ids, run.claimed)
    end
    for i, row in ipairs(PHASES) do
        if row[1] == s.phase and t - p.at >= row[2] * DAY then
            whole(s, p, b, run.ids, TH.claims())
            if PHASES[i + 1] then
                enter(run, s, PHASES[i + 1][1], t)
                run.whole_at, run.claimed = t, TH.claims()
            else s.over = t end
            return
        end
    end
end

function stage(a, dry, T)
    local d = T.danger_about(false)
    if d then return reject('there is already a threat on the map (' .. T.plain_name(d) .. ')') end
    if #entries() == 0 then return reject('no squad has bolts on its list: nobody claims any') end
    if dry then return {ok = true, dry_run = true} end
    local b, made = GAME.standing(), nil
    if not b then
        local why
        local G = T.gates()
        b, why = GAME.build(G and G.GATES and G.GATES.entrances)
        if not b then return reject('no bolt thrower stands and none could be built: ' .. tostring(why)) end
        made = true
    end
    GAME.keep()
    if GAME.action(b) == 'NotInUse' then return reject('the engine is set not in use, and the AI would not set it') end
    local spot = floor_beside(b, T)
    if not spot then return reject('no floor of the fort\'s own walk beside the engine') end
    local s = {engine = b.id, x = b.centerx, y = b.centery, z = b.z, made = made, phases = {}}
    local run = GAME.begin(s, look, T)
    run.ids, run.was, run.spot = {}, {}, spot
    enter(run, s, 'as_is', GAME.now())
    run.unmake = function()
        -- (0.118) ended while they were claimed: off the squad's list again, before its wish is put back
        if s.phase == 'claimed' then release(lying(run.ids), run.was) end
        put_back(run.was)
    end
    return {ok = true, what = 'thrower', units = {}, spot = {x = s.x, y = s.y, z = s.z}, name = 'a bolt thrower and four stacks of bolts'}
end

-- (0.120) Keep the bench's work across staging retries.
FIRE_DAYS = 6
FIRE_MADE = FIRE_MADE or {}
FIRE_FED = FIRE_FED or {}
local fire_load_tried = {}
local built_unread = "the bolt thrower built by the bench does not read as the AI's"

function GAME.fire_entrances(T)
    local G = T.gates()
    local gates = G and G.GATES
    if gates and gates.scanned then return gates.entrances or {} end
end

function GAME.fire_ammo(id)
    return reqscript('ai-siege').engine_ammo(GAME.building(id))
end

function GAME.fire_load(id)
    local b = GAME.building(id)
    if not b then return 0 end
    local subtype = bolt_subtype()
    for _ = 1, STACKS do
        local it = create('AMMO', subtype)
        it:setStackSize(EACH)
        it.flags.forbid = false
        dfhack.items.moveToBuilding(it, b, df.building_item_role_type.TEMP)
    end
    return GAME.fire_ammo(id)
end

function GAME.fire_target()
    local F = reqscript('ai-thrower-fire')
    local ids = F.GAME.ids()
    local b = type(ids) == 'table' and GAME.standing(ids)
    if b then return b.id, reqscript('ai-thrower-hand').GAME.geometry(b) end
end

function GAME.fire_ready() return reqscript('ai-thrower-fire').ready() end
function GAME.fire_row(id) return (reqscript('ai-thrower-fire').engine_report(id)) end
function GAME.fire_squads_out() return reqscript('ai-thrower-fire').GAME.squads_out() end
function GAME.fire_alarm(T) return T.alarm_on() end
function GAME.fire_pending(T) return T.hold_result('thrower_fire') end
function GAME.fire_alone(T, put) return reqscript('ai-scenario-prey').alone(T, put) end

function GAME.fire_danger(T)
    local u = T.danger_about(false)
    if u then return T.plain_name(u) end
end

function GAME.fire_ground(T, p)
    return T.outside(p) == true and reqscript('ai-spawn').standable(p.x, p.y, p.z, true)
end

function GAME.fire_raid(T, batch) return T.goblins(batch, false) end

local function ahead(e, p) return (p.x - e.x) * e.dx + (p.y - e.y) * e.dy > 0 end

local function in_line_range(e, p)
    if not e or not p or math.abs(p.z - e.z) > 1 then return false end
    local dx, dy = p.x - e.x, p.y - e.y
    local dist = dx * e.dx + dy * e.dy
    local side = math.abs(dx * e.dy - dy * e.dx)
    return dist >= 0 and dist <= 50 and side <= 6
end

function GAME.fire_placed(T, id, e)
    local u = df.unit.find(id)
    return u ~= nil and dfhack.units.isInvader(u) == true and dfhack.units.isDead(u) == false
        and ahead(e, u.pos) and T.outside(u.pos) == true
end

function GAME.fire_pos(id)
    local u = df.unit.find(id)
    if u and u.pos then return {x = u.pos.x, y = u.pos.y, z = u.pos.z} end
end

-- df.building_type.Trap is not shown in the given files; returns nil if absent or unread.
function GAME.fire_traps_in_line(T, e)
    local kind = df.building_type and df.building_type.Trap
    if kind == nil or not e then return nil end
    local n = 0
    for _, b in ipairs(df.global.world.buildings.all) do
        if b:getType() == kind and b:getBuildStage() >= b:getMaxBuildStage() then
            local p = {x = b.centerx, y = b.centery, z = b.z}
            if in_line_range(e, p) then
                local out = T.outside(p)
                if out == nil then return nil end
                if out == true then n = n + 1 end
            end
        end
    end
    return n
end

function GAME.fire_dead(id)
    local u = df.unit.find(id)
    if u then return dfhack.units.isDead(u) end
    local why = reqscript('ai-last-seen').gone(id)
    if why == 'dead' or why == 'left' then return why == 'dead' end
end

function GAME.fire_begin(s, fn, T)
    return reqscript('ai-scenario-scenes').begin_scene('thrower_fire', s, BEAT, fn, T)
end

-- (0.120) Try the engine's level first at each tile, then one up and one down.
local function batches(T, e, n)
    local out = {}
    for d = 15, 24, 3 do
        local spot
        for _, side in ipairs({0, -1, 1, -2, 2}) do
            local x, y = e.x + d * e.dx - side * e.dy, e.y + d * e.dy + side * e.dx
            for _, z in ipairs({e.z, e.z + 1, e.z - 1}) do
                local p = {x = x, y = y, z = z}
                if try(GAME.fire_ground, T, p) == true then
                    spot = p
                    break
                end
            end
            if spot then break end
        end
        if spot then
            local count = math.min(n, 10)
            out[#out + 1], n = {count = count, spot = spot}, n - count
        end
        if n == 0 then return out end
    end
end

local function fire_deaths(run, s, facing, squads)
    run.pos = run.pos or {}
    local fresh, fresh_line, unread = 0, 0, 0
    for _, id in ipairs(run.ids) do
        if not run.dead[id] then
            local p = try(GAME.fire_pos, id)
            if p then run.pos[id] = p end
            local dead = try(GAME.fire_dead, id)
            if dead == true then
                run.dead[id], fresh = true, fresh + 1
                local at = p or run.pos[id]
                if at and in_line_range(facing, at) and try(run.tools.outside, at) == true then
                    fresh_line = fresh_line + 1
                end
            elseif dead == nil then
                unread = unread + 1
            end
        end
    end
    s.dead_unread = unread
    if fresh == 0 then return end
    s.invaders_dead = s.invaders_dead + fresh
    s.dead_in_line = (s.dead_in_line or 0) + fresh_line
    if squads == 0 then
        s.dead_without_squads = s.dead_without_squads + fresh
        s.dead_line_no_squads = (s.dead_line_no_squads or 0) + fresh_line
    elseif squads == nil then
        s.dead_squads_unread = (s.dead_squads_unread or 0) + fresh
    end
end

local function fire_look(run, s)
    local t = try(GAME.now)
    if not t or s.over then return end
    local row = try(GAME.fire_row, s.engine)
    if row then
        for _, k in ipairs({'looks_firing', 'operator_looks', 'bolts_gone', 'ammo_pairs', 'ammo_unread'}) do
            s[k] = math.max(s[k] or 0, row[k] - (run.base[k] or 0))
        end
        s.reason, s.hand_reason = row.reason, row.hand_reason
        if row.worker then s.worker, s.worker_steps = row.worker, row.worker_steps end
        if row.worker_status then s.worker_status = row.worker_status end
    else
        s.watch_unread = (s.watch_unread or 0) + 1
    end
    if try(GAME.fire_alarm, run.tools) == true then s.alarm_looks = (s.alarm_looks or 0) + 1 end
    local facing = run.facing or s.facing
    local traps = try(GAME.fire_traps_in_line, run.tools, facing)
    if type(traps) == 'number' then
        s.traps_in_line = math.max(s.traps_in_line or 0, traps)
    else
        s.traps_unread = (s.traps_unread or 0) + 1
    end
    local squads = try(GAME.fire_squads_out)
    if type(squads) ~= 'number' then
        s.squads_unread = (s.squads_unread or 0) + 1
    elseif squads > 0 then
        s.squads_out_looks = (s.squads_out_looks or 0) + 1
    end
    fire_deaths(run, s, facing, squads)
    if t - s.at >= FIRE_DAYS * DAY then s.over = t end
end

local function place_fire(T, plan, e)
    local ids, seen = {}, {}
    local valid, error = true, nil
    for _, batch in ipairs(plan) do
        local r = try(GAME.fire_raid, T, batch)
        if not r or not r.ok then valid, error = false, r and r.error break end
        for _, id in ipairs(r.units or {}) do
            if not seen[id] then
                ids[#ids + 1], seen[id] = id, true
                if try(GAME.fire_placed, T, id, e) ~= true then valid = false end
            end
        end
    end
    return ids, valid and #ids >= 15 and #ids <= 25, error
end

function stage_fire(a, dry, T)
    local was = not dry and try(GAME.fire_pending, T)
    if was then return was end
    local n = math.tointeger(tonumber(a.count or 20))
    if not n or n < 15 or n > 25 then return reject('thrower_fire: count 15-25') end
    local read, id, e = pcall(GAME.fire_target)
    if not read then return reject('the AI bolt thrower could not be read') end
    local danger = try(GAME.fire_danger, T)
    if danger then return reject('there is already a threat on the map (' .. danger .. ')') end

    -- (0.120) Make a thrower only where the entire army fits.
    if not id then
        local entrances = try(GAME.fire_entrances, T)
        if not entrances then return reject('the entrances are not mapped yet') end
        if not dry then
            for made in pairs(FIRE_MADE) do
                local checked, b = pcall(GAME.building, made)
                if not checked or b then return reject(built_unread) end
            end
        end
        local plan
        local function fits(s)
            plan = batches(T, s, n)
            return plan ~= nil
        end
        local ok, b, why = pcall(dry and GAME.fire_site or GAME.build, entrances, fits)
        if not ok or not b then
            return reject('no AI bolt thrower stands and none could be built: ' .. tostring(ok and why or b))
        end
        if dry then return {ok = true, dry_run = true, build = true, count = n, spot = plan[1].spot} end
        try(GAME.keep)
        FIRE_MADE[b.id] = true
        read, id, e = pcall(GAME.fire_target)
        if not read or not id then return reject(built_unread) end
    end
    if not e then return reject('the bolt thrower facing could not be read') end
    if dry then
        local plan = batches(T, e, n)
        if not plan then return reject('no open ground for the army in front of the bolt thrower') end
        return {ok = true, dry_run = true, engine = id, count = n, spot = plan[1].spot}
    end

    -- (0.120) Load an empty thrower once during staging retries.
    local ammo = try(GAME.fire_ammo, id)
    if ammo == 0 or ammo == nil then
        local why = 'no bolts could be put into the bolt thrower'
        if fire_load_tried[id] then return reject(why) end
        fire_load_tried[id] = true
        local fed = try(GAME.fire_load, id)
        if type(fed) ~= 'number' or fed == 0 then return reject(why) end
        FIRE_FED[id] = fed
    end

    local result = try(GAME.fire_alone, T, function()
        local ready, yes, why = pcall(GAME.fire_ready)
        if not ready or not yes then return reject(why or 'the shut gates and citizens inside could not be confirmed') end
        local read, held, facing = pcall(GAME.fire_target)
        if not read or id ~= held or not facing then return reject('the AI bolt thrower is gone or unread') end
        local plan = batches(T, facing, n)
        if not plan then return reject('no open ground for the army in front of the bolt thrower') end
        local at = try(GAME.now)
        if not at then return reject('the time could not be read') end
        local base = try(GAME.fire_row, id) or {}
        local ids, placed, error = place_fire(T, plan, facing)
        if not placed then
            return {ok = false, rejected = true, units = ids,
                    error = error or '15-25 invaders did not read back in front of the bolt thrower'}
        end
        local s = {engine = id, at = at, made = FIRE_MADE[id], fed = FIRE_FED[id],
                   invaders_dead = 0, dead_without_squads = 0, dead_in_line = 0, dead_line_no_squads = 0,
                   squads_out_looks = 0, squads_unread = 0, traps_unread = 0, facing = facing}
        local run = try(GAME.fire_begin, s, fire_look, T)
        if not run then
            return {ok = false, rejected = true, units = ids, error = 'the firing scene could not be started'}
        end
        run.ids, run.dead, run.pos, run.base, run.tools, run.facing = ids, {}, {}, base, T, facing
        return {ok = true, what = 'thrower_fire', units = ids, spot = plan[1].spot,
                name = 'an army in front of the bolt thrower', engine = id}
    end)
    if not result then return reject('the firing scene could not be set up') end
    if result.ok then fire_load_tried[id] = nil end
    return result
end
