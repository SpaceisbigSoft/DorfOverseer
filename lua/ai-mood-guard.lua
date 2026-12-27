-- ai-mood-guard (0.109): a strange mood about to fail is watched before it does.
--
-- Why: the first victim of a berserk dwarf is struck within ticks (the bench, 23 Dec: 30),
-- before any order. The day is known: DF counts unit.job.mood_timeout down from 50000 (41.7
-- days) and at 0 he goes mad (df-structures df.unit.xml; the runs of 5 Dec: the moods that
-- failed were last seen on days 39 to 44, a material still missing). Which madness it will
-- be is not known before (berserk, melancholy or raving): so nobody is harmed here, ever.
--
-- Run by ai-berserk's look, for the mood with the least time left, never while anybody is
-- berserk already, while halted, or with the switch off (mood_guard{on = false}):
--   POST_TICKS left   two armed soldiers of squads with no orders stand near him, outside his
--                     room when it has doors (orders of their own; their squads are left alone);
--   ARM_TICKS         no soldier holds a weapon and his materials can't be had: ai-berserk's
--                     draft and handing out of weapons, now and not when he has turned;
--   LAST_TICKS        the jobs of the workshops round him suspended, so nobody works beside him;
--                     where doors alone lead out of his room, nobody else is in it and his
--                     materials can't be had, they are locked (a mood that can still succeed is
--                     never locked in: he fetches his things himself).
-- Over (made, dead, mad in any way): soldiers off, jobs on again, at the next look; the doors
-- and the drafted by ai-berserk's finish, but for a berserk one: then they are its to use.
-- An alarm: the soldiers are let off for it. What is held is on the save's record.
-- No walls: the AI's workshop rooms have mouths three wide, more than a mason closes in time.
-- Not seen in a game yet: that a soldier's own order goes before his squad's routine.
--@ module = true

local U = reqscript('ai-util')

POST_TICKS, ARM_TICKS, LAST_TICKS = 1200, 600, 300
EVERY, HOPE_EVERY, RETRY = 25, 100, 300        -- ticks between looks, counts of his materials, new posts
SCAN_EVERY = 100                               -- with no such mood: looked for one this often
POSTS = 2
POST_MIN, POST_MAX = 4, 14                     -- steps from him to a post
STRAYED = 8                                    -- he is this far from where the posts were chosen: chosen anew
SHOP_TILES = 15                                -- workshops this near (his level) stand still at the last
STEPS_MAX = 600                                -- tiles looked over for a post
KEY = 'ai-overseer/mood-guard'                 -- {posts = {{squad, i, unit, x, y, z, year, tick}}, jobs = {{shop, job}}}

local function B() return reqscript('ai-berserk') end
local function M() return reqscript('ai-military') end
local function far(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) end
local function group(p) return dfhack.maps.getWalkableGroup(xyz2pos(p.x, p.y, p.z)) end

function set(v) B().state().guard_off = v == false or nil end
function on() return B().state().guard_off ~= true end

local function load()
    local r = U.site_get(KEY, {})
    if type(r) ~= 'table' then r = {} end
    return {posts = type(r.posts) == 'table' and r.posts or {}, jobs = type(r.jobs) == 'table' and r.jobs or {}}
end

local function keep(G) return U.site_put(KEY, {posts = G.rec.posts, jobs = G.rec.jobs}) == true end

-- The strange mood with the least time left, under POST_TICKS. Unread: none.
local function next_to_fail()
    local best, left
    for _, u in ipairs(df.global.world.units.active) do
        local ok, t = pcall(function()
            local n = u.job.mood_timeout
            if u.mood >= df.mood_type.Fey and u.mood <= df.mood_type.Fell and n > 0 and n <= POST_TICKS
                    and not dfhack.units.isDead(u) and dfhack.units.isCitizen(u, true) then return n end
        end)
        if ok and t and (not left or t < left) then best, left = u, t end
    end
    return best, left
end

-- his materials can't be had here (or he never got a workshop); unread: false, he may yet succeed.
-- And for each kind of thing he lacks, how many are wanted and how many lie free in the fort (0.118): counted anew each time,
-- for a count is kept 600 ticks and this is his last 300; and behind locked doors he can walk to none.
local function hopeless(u)
    local have = {}
    local ok, yes = pcall(function()
        local job = u.job.current_job
        if not job then return false end
        if not dfhack.job.getHolder(job) then return true end
        local mood, no = reqscript('ai-moods'), false
        mood.AVAIL_CACHE = {}
        for _, e in ipairs(mood.mood_report(job, u)) do
            local a = e.avail
            -- (two requests of one kind count the same pieces: their wants are added up)
            local k = table.concat({tostring(e.item), tostring(e.material), table.unpack(type(e.flags) == 'table' and e.flags or {})}, ' ')
            local h = have[k] or {free = 0, near = 0, off = 0, need = 0}
            have[k] = h
            if a and not a.capped then
                -- (0.118n) what he can walk to is one request's alone, the rest each one's: the piece the first had claimed was
                -- free for both behind locked doors, looked new, and opened them at every second count
                local r = tonumber(a.reach) or 0
                h.near, h.off = h.near + r, math.max(h.off, (tonumber(a.free) or 0) - r)
                h.free = h.near + h.off
            end
            if not (a and a.enough) then
                if a and not a.capped then
                    no = true
                    h.need = h.need + math.max(1, (tonumber(e.quantity) or 1) - (tonumber(a.held) or 0) - (tonumber(a.reach) or 0))
                else h.unread = true end
            end
        end
        return no
    end)
    return ok and yes == true, have, not ok
end

-- Behind locked doors: has all he lacked when they were locked (`had`) come free since? One piece of three opened them,
-- and so did a thing he had enough of, which he can't walk to now either.
local function come(had, have)
    local any = false
    for k, h in pairs(had) do
        local n = have[k]
        if h.need > 0 then
            if n and (n.unread or n.free - h.free < h.need) then return false end
            any = true
        end
    end
    return any
end

-- --- the soldiers ---------------------------------------------------------------------------
local function place(r)
    local sq = M().fort_squad(r.squad)
    local ok, pos = pcall(function() return sq.positions[r.i] end)
    return ok and pos or nil, sq
end

local function mine(o, r)
    return df.squad_order_movest:is_instance(o) and o.pos.x == r.x and o.pos.y == r.y and o.pos.z == r.z
        and o.year == r.year and o.year_tick == r.tick
end

local function stands(r)
    local pos = place(r)
    for j = 0, (pos and #pos.orders or 0) - 1 do if mine(pos.orders[j], r) then return true end end
    return false
end

local function lift(r)
    local pos = place(r)
    for j = (pos and #pos.orders or 0) - 1, 0, -1 do
        local o = pos.orders[j]
        if mine(o, r) then pos.orders:erase(j); o:delete() end
    end
end

local function lift_all(G)
    if #G.rec.posts == 0 then return end
    for _, r in ipairs(G.rec.posts) do pcall(lift, r) end
    G.rec.posts = {}
    keep(G)
end

-- (ai-feat-muster OWNERS) is this one of ours, not the player's?
function ours(o, unit_id)
    local G = B().state().guard
    for _, r in ipairs((G and G.rec or load()).posts) do if r.unit == unit_id and mine(o, r) then return true end end
    return false
end

-- the squad is sent out: its soldiers' posts off, now (another squad's may take them at the next look)
function let_go(sid)
    local G = B().state().guard
    if not G then return end               -- (the first look after a load does it)
    local left = {}
    for _, r in ipairs(G.rec.posts) do if r.squad == sid then pcall(lift, r) else table.insert(left, r) end end
    if #left == #G.rec.posts then return end
    G.rec.posts, G.post_next = left, nil
    keep(G)
end

local function able(v)
    local ok, yes = pcall(function()
        local j = v.job and v.job.current_job
        return B().TOOLS.fit(v) and not (j and j.job_type == df.job_type.Rest)
            and v.counters2.thirst_timer < M().SHELTER_THIRST and v.counters2.hunger_timer < M().SHELTER_HUNGER
    end)
    return ok and yes == true
end

-- a soldier still at his post, fit, his squad called to nothing else
local function good(r)
    local pos, sq = place(r)
    local v = pos and B().TOOLS.occupant(pos)
    return v ~= nil and v.id == r.unit and #sq.orders == 0 and stands(r) and able(v)
end

-- Up to n tiles to stand on near him, the nearest first: past the doors where doors alone
-- lead out of where he is, else POST_MIN steps off (out of a workshop's own room).
function spots(u, n)
    local z, out, seen = u.pos.z, {}, {}
    local shut = B().room_doors(u, {}) ~= nil
    local queue, head = {{x = u.pos.x, y = u.pos.y, d = 0, past = 0}}, 1
    seen[u.pos.x .. ',' .. u.pos.y] = true
    while queue[head] and head <= STEPS_MAX and #out < n do
        local p = queue[head]
        head = head + 1
        local b = dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, z))
        local a = df.tiletype.attrs[dfhack.maps.getTileType(p.x, p.y, z)]
        local floor = df.tiletype_shape.attrs[a.shape].basic_shape == df.tiletype_shape_basic.Floor
        if floor and not b and (shut and p.past >= 2 or not shut and p.d >= POST_MIN) then
            table.insert(out, {x = p.x, y = p.y, z = z})
        end
        local past = p.past > 0 and p.past + 1 or b and b:getType() == df.building_type.Door and 1 or 0
        if p.d < POST_MAX then
            for dy = -1, 1 do
                for dx = -1, 1 do
                    local q = {x = p.x + dx, y = p.y + dy, z = z}
                    local k = q.x .. ',' .. q.y
                    if not seen[k] and group(q) ~= 0 then
                        seen[k] = true
                        table.insert(queue, {x = q.x, y = q.y, d = p.d + 1, past = past})
                    end
                end
            end
        end
    end
    return out
end

-- the armed of the squads with no orders, who can walk there: the nearest first, those with a
-- pick after, the shooters last
local function soldiers(u, at, taken)
    local out, Mi, T = {}, M(), B().TOOLS
    for _, sid in ipairs(U.fort_entity().squads) do
        local sq = Mi.fort_squad(sid)
        if sq and #sq.orders == 0 then
            for i, pos in ipairs(sq.positions) do
                local v = T.occupant(pos)
                local w = v and v.id ~= u.id and not taken[v.id] and #pos.orders == 0 and able(v) and T.weapon_of(v)
                if w and group(v.pos) == group(at) then
                    local d = far(v.pos, at) + 3 * math.abs(v.pos.z - at.z) + (w == 'pick' and 500 or 0)
                    if (Mi.squad_power({positions = {pos}}).ranged or 0) > 0 then d = d + 1000 end
                    table.insert(out, {squad = sid, i = i, unit = v.id, d = d, pos = pos})
                end
            end
        end
    end
    table.sort(out, function(a, b) return a.d < b.d or a.d == b.d and a.unit < b.unit end)
    return out
end

local function posts(G, u, t)
    local left, taken, moved = {}, {}, G.at and (G.at.z ~= u.pos.z or far(G.at, u.pos) > STRAYED)
    for _, r in ipairs(G.rec.posts) do
        if not moved and good(r) then table.insert(left, r); taken[r.unit] = true else pcall(lift, r) end
    end
    if #left ~= #G.rec.posts then G.rec.posts = left; keep(G) end
    if #left >= POSTS or G.post_next and t < G.post_next then return end
    G.post_next = t + RETRY
    local at = spots(u, POSTS)
    if #at == 0 then G.why = 'no place to stand near him' return end
    local men = soldiers(u, at[1], taken)
    G.why = #men == 0 and #left == 0 and 'no armed soldier free' or nil
    if #men == 0 then return end
    G.at = {x = u.pos.x, y = u.pos.y, z = u.pos.z}
    for _, m in ipairs(men) do
        if #left >= POSTS then break end
        local p = at[#left + 1] or at[1]
        local r = {squad = m.squad, i = m.i, unit = m.unit, x = p.x, y = p.y, z = p.z, year = df.global.cur_year, tick = df.global.cur_year_tick}
        -- on record first: an order nobody knows of would never be taken off
        table.insert(left, r)
        G.rec.posts = left
        local ok = keep(G) and pcall(function()
            local o = df.squad_order_movest:new()
            o.pos.x, o.pos.y, o.pos.z, o.point_id, o.year, o.year_tick = r.x, r.y, r.z, -1, r.year, r.tick
            m.pos.orders:insert('#', o)
        end)
        if not ok then table.remove(left); keep(G); G.why = 'an order could not be given' return end
    end
end

-- --- the workshops round him ------------------------------------------------------------------
local function still(G, u)
    local found = {}
    for _, list in ipairs({'WORKSHOP_ANY', 'FURNACE_ANY'}) do
        for _, b in ipairs(df.global.world.buildings.other[list]) do
            if b.z == u.pos.z and far({x = b.centerx, y = b.centery}, u.pos) <= SHOP_TILES then
                for _, j in ipairs(b.jobs) do
                    local kind = df.job_type[j.job_type] or ''
                    -- another mood's own, and a job done first (it may be for a mood), go on
                    if not j.flags.suspend and not j.flags.do_now and not kind:find('^StrangeMood') and not kind:find('Building$') then
                        table.insert(found, {job = j, row = {shop = b.id, job = j.id}})
                    end
                end
            end
        end
    end
    if #found == 0 then return end
    local n = #G.rec.jobs
    for _, f in ipairs(found) do table.insert(G.rec.jobs, f.row) end
    if not keep(G) then                          -- (0.118) the new ones only: those standing still already are ours to let go
        while #G.rec.jobs > n do table.remove(G.rec.jobs) end
        return
    end
    for _, f in ipairs(found) do
        f.job.flags.suspend = true
        pcall(dfhack.job.removeWorker, f.job, 0)
    end
end

local function resume(G)
    if #G.rec.jobs == 0 then return end
    for _, r in ipairs(G.rec.jobs) do
        pcall(function()
            for _, j in ipairs(df.building.find(r.shop).jobs) do
                if j.id == r.job then j.flags.suspend = false end
            end
        end)
    end
    G.rec.jobs = {}
    keep(G)
end

-- --- one look -----------------------------------------------------------------------------------
-- everything held let go (also by ai-berserk, when a look here failed)
function drop(S)
    local G = S.guard
    if not G then return end
    pcall(lift_all, G)
    pcall(resume, G)
    S.guard = {rec = G.rec}
end

-- S: ai-berserk's state. idle: nobody berserk, nothing of one's left to clear up. Returns true
-- while a mood is guarded (ai-berserk then leaves the doors and the drafted as they are).
function look(S, idle, t)
    local G = S.guard
    if not G then G = {rec = load()}; S.guard = G end
    local quiet = not G.id and #G.rec.posts == 0 and #G.rec.jobs == 0
    if quiet and (not idle or G.scan and t >= G.scan and t - G.scan < SCAN_EVERY) then return false end
    G.scan = t
    local u, left
    if idle and on() then u, left = next_to_fail() end
    if not u or G.id and G.id ~= u.id then
        if G.id then
            B().TOOLS.say('let go', (G.name or 'he') .. (idle and ': his mood is over' or ': berserk, halted or switched off'))
            S.arm_next, S.draft_next = nil, nil         -- (one gone berserk: armed and drafted for at once)
        end
        drop(S)
        return false
    end
    if not G.id then
        G.id, G.name = u.id, U.name_of(u, dfhack.df2utf)
        B().TOOLS.say('mood', ('%s: %d ticks left of his mood'):format(G.name, left))
    end
    G.left = left
    if G.next and t < G.next and t >= G.next - EVERY then return true end
    G.next = t + EVERY
    if not G.hope_at or t - G.hope_at >= HOPE_EVERY or t < G.hope_at then G.hope_at, G.hopeless, G.have, G.unread = t, hopeless(u) end
    local T, alarm = B().TOOLS, true
    pcall(function() alarm = df.global.plotinfo.alerts.civ_alert_idx ~= 0 end)
    if alarm then
        lift_all(G)
        G.why = 'the alarm is up'
    else
        if left <= ARM_TICKS and G.hopeless and not G.armed and #G.rec.posts < POSTS then
            G.armed = true
            local _, all, armed = B().squads_for(S, u)
            if armed == 0 and T.draft(S, u, t) then _, all, armed = B().squads_for(S, u) end
            if armed < all then T.arm_up(S, t) end
            G.post_next = nil
        end
        posts(G, u, t)
        if left <= LAST_TICKS then still(G, u) end
    end
    if S.shut and (not G.hopeless or G.had and come(G.had, G.have)) then      -- (had: when the doors were locked)
        B().open_doors('his materials are there after all')
        G.opened, G.relock = G.hope_at, G.hopeless or G.unread       -- (relock: what came lies out of his reach too, by the next count; or this one couldn't be read)
    elseif left <= LAST_TICKS and G.hopeless and not S.shut and (not G.opened or G.relock and G.hope_at ~= G.opened) then
        local ok, why = T.shut_in(S, u, T.others(u))
        G.had = ok and G.have or nil
        G.no_door = not ok and why or nil
    end
    return true
end

function report(S)
    local G, men = S.guard, {}
    if not G or not G.id then return {on = on()} end
    for _, r in ipairs(G.rec.posts) do table.insert(men, r.unit) end
    return {on = on(), id = G.id, name = G.name, left = G.left, hopeless = G.hopeless, posts = men, jobs = #G.rec.jobs,
            shut = S.shut ~= nil, why = G.why, no_door = G.no_door}
end
