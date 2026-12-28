--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-muster (0.106): what the muster (brain/planner_muster.py) needs from
-- the game.
--   section `muster`   for each fort squad on an AI order: its soldiers, how
--                      many hold a weapon, how many of them shoot with bolts
--                      in the quiver, how many stand within NEAR tiles of the
--                      squad's station (the gathering spot).
--                      `outside`: the dangers standing under the open sky.
--                      `far` (0.109): with one of those about, the soldiers FAR
--                      tiles or more from the post their squad's AI order names
--                      (a station, or a burrow to hold): where, job, path, gear.
--                      Read only: says why a soldier died far out.
--   action muster_stay the soldiers of a squad sent out who hold no weapon (a
--                      crossbow without bolts) get a station order of their
--                      own at the spot inside; the squad's order stands.
--   watcher            every WATCH_TICKS: a stay order ends when the squad's
--                      AI kill order is gone, the soldier is thirsty or
--                      hungry, or after STAY_MAX_TICKS. It only takes the
--                      AI's own marked orders away, so it runs while halted.
--   (0.111)            `posts`, `where`, `out`, `call`: the gathering place inside each gate, where the squads
--                      are, who is outside, and the call to those (ai-muster-call; action muster_call)
-- Not seen in a game yet: that a soldier's own order goes before the squad's.

local M = reqscript('ai-military')
local U = reqscript('ai-util')

NEAR = 6
FAR = 15
FAR_MAX = 12
WATCH_TICKS = 100
STAY_MAX_TICKS = 7 * 1200
STAY_KEY = 'ai-overseer/muster-stay'     -- site data: squad id -> {at, year, tick, rows} (sweep)

WATCH = WATCH or {given = 0, ended = 0, errors = 0}

local function now() return df.global.cur_year * 403200 + df.global.cur_year_tick end

function occupant(pos)
    if pos.occupant == -1 then return nil end
    local hf = df.historical_figure.find(pos.occupant)
    local u = hf and hf.unit_id ~= -1 and df.unit.find(hf.unit_id) or nil
    if not u or dfhack.units.isDead(u) then return nil end
    return u
end

-- held: a real weapon in hand (no pick, no training weapon); ranged; bolts in the quiver
function soldier_state(u)
    local held, ranged, bolts, quiver = false, false, 0, false
    local R = df.inv_item_role_type
    for _, inv in ipairs(u.inventory) do
        local it = inv.item
        -- (0.111) one he carries to a store, or that sticks in his wound, is not his to fight with
        local other = R and inv.mode ~= nil and (inv.mode == R.Hauled or inv.mode == R.StuckIn)
        local ty = not other and it:getType()
        if ty == df.item_type.WEAPON then
            local def = M.weapon_def(it)
            local id = def and def.id or ''
            if id ~= 'ITEM_WEAPON_PICK' and not id:find('_TRAINING', 1, true) then
                held = true
                if M.weapon_is_ranged(def) then ranged = true end
            end
        elseif ty == df.item_type.QUIVER then
            quiver = true
            for _, a in ipairs(dfhack.items.getContainedItems(it)) do
                if a:getType() == df.item_type.AMMO then bolts = bolts + (a.stack_size or 1) end
            end
        end
    end
    return {held = held, ranged = ranged, bolts = bolts, quiver = quiver, ready = held and (not ranged or bolts > 0)}
end

local function kill_order(sq)
    for _, o in ipairs(sq.orders) do
        if df.squad_order_kill_listst:is_instance(o) and M.ai_order(o, sq.id) then return true end
    end
    return false
end

function needy(u)
    local c = u.counters2
    return c.thirst_timer >= M.SHELTER_THIRST or c.hunger_timer >= M.SHELTER_HUNGER
end

-- (review) an order is the AI's only at the marked place in the squad, on the
-- marked tile and with the marked date: a player's own move order there stays.
local function is_mine(o, r, mark)
    return df.squad_order_movest:is_instance(o) and o.pos.x == r.x and o.pos.y == r.y and o.pos.z == r.z
        and o.year == mark.year and o.year_tick == mark.tick
end

local function place(sq, i)
    local ok, pos = pcall(function() return sq.positions[i] end)
    return ok and pos or nil
end

-- the stay order of mark row r taken off its place. Returns how many (0: gone or replaced)
local function lift(sq, r, mark)
    local pos = place(sq, r.i)
    local n = 0
    for j = (pos and #pos.orders or 0) - 1, 0, -1 do
        local o = pos.orders[j]
        if is_mine(o, r, mark) then
            pos.orders:erase(j)
            o:delete()
            n = n + 1
        end
    end
    return n
end

-- (0.109.4) the squad stands gathered for a berserk dwarf (ai-berserk): the unarmed kept off him as on a kill order
local function gathers(id)
    local ok, yes = pcall(function() return (reqscript('ai-berserk').state().posts or {})[id] ~= nil end)
    return ok and yes == true
end

-- One pass over the marks: {x, y, z, year, tick, at, rows = {{i = place, unit, x, y, z}}}.
-- all: every stay order ends. Returns how many stay.
function sweep(all)
    local marks = U.site_get(STAY_KEY, {})
    local changed, left = false, 0
    local keys = {}
    for key in pairs(marks) do table.insert(keys, key) end
    for _, key in ipairs(keys) do
        local mark = marks[key]
        local sq = df.squad.find(tonumber(key) or -1)
        local age = now() - (tonumber(mark.at) or 0)
        local over = all or not sq or not (kill_order(sq) or mark.gather and gathers(sq.id)) or age < 0 or age > STAY_MAX_TICKS
        local keep = {}
        for _, r in ipairs(mark.rows or {}) do
            local pos = place(sq, r.i)
            local u = pos and occupant(pos)
            local stands = false
            for j = 0, (pos and #pos.orders or 0) - 1 do
                if is_mine(pos.orders[j], r, mark) then stands = true end
            end
            if not stands then
                changed = true                       -- gone or replaced: no longer ours
            elseif over or not u or u.id ~= r.unit or needy(u) then
                WATCH.ended = WATCH.ended + lift(sq, r, mark)
                changed = true
            else
                table.insert(keep, r)
            end
        end
        if #keep == 0 then
            marks[key] = nil
            changed = true
        else
            mark.rows = keep
            left = left + #keep
        end
    end
    if changed then U.site_put(STAY_KEY, marks) end
    return left
end

local function beat_of(token)
    local beat
    beat = function()
        if WATCH.token ~= token then return end        -- a newer one runs
        WATCH.timer = nil
        local ok, left = (dfhack.ai_watched or pcall)(function() return sweep() end, 'muster_stay')
        if not ok then
            WATCH.errors, WATCH.error, left = WATCH.errors + 1, tostring(left):sub(1, 200), 1
        end
        if left == 0 then WATCH.token = nil; return end        -- nothing to watch: armed again by the next stay
        WATCH.timer = dfhack.timeout(WATCH_TICKS, 'ticks', beat)
    end
    return beat
end

function disarm()
    if WATCH.timer then pcall(dfhack.timeout_active, WATCH.timer, nil) end
    WATCH.token, WATCH.timer = nil, nil
end

-- one timer only: a watch that runs is left to run (not put off by each new stay)
function arm()
    if WATCH.token and WATCH.timer then
        local ok, on = pcall(dfhack.timeout_active, WATCH.timer)
        if not ok or on then return end
    end
    disarm()
    WATCH.token = {}
    WATCH.timer = dfhack.timeout(WATCH_TICKS, 'ticks', beat_of(WATCH.token))
end

-- a place to stand, with no berserk dwarf of the fort's beside it (as station() asks)
local function walkable(x, y, z)
    return dfhack.maps.getWalkableGroup({x = x, y = y, z = z}) ~= 0 and not M.berserk_at(x, y, z)
end

-- The other parts that give one soldier an order of his own; each has ours(o, unit id) and
-- let_go(squad id). A squad sent out: theirs come off first, so no soldier is claimed twice.
OWNERS = {'ai-past-beast', 'ai-mood-guard', 'ai-muster-call', 'ai-muster-march', 'ai-gate-soldier'}

local function another_owns(o, pos)
    for _, name in ipairs(OWNERS) do
        local ok, yes = pcall(function() return reqscript(name).ours(o, occupant(pos).id) end)
        if ok and yes == true then return true end
    end
    return false
end

-- kill: the units of the new kill order this is for (0.118h: a party at the same enemies stays one, ai-muster-march)
function others_let_go(id, kill)
    for _, name in ipairs(OWNERS) do pcall(function() reqscript(name).let_go(id, kill) end) end
end

-- Does the soldier have an order of his own? The copies DF hands out of the
-- squad's AI orders don't count: a new order takes them off. (0.109) Nor does our own
-- stay order of mark row r: read as the player's, a squad ordered anew kept it for good.
function has_own_order(sq, pos, r, mark)
    if #pos.orders == 0 then return false end
    local sigs = {}
    for _, o in ipairs(sq.orders) do
        local s = M.ai_order(o, sq.id) and M.order_sig(o)
        if s then sigs[s] = true end
    end
    for j = 0, #pos.orders - 1 do
        local s = M.order_sig(pos.orders[j])
        if (not s or not sigs[s]) and not (r and is_mine(pos.orders[j], r, mark)) then
            -- (nor one of the OWNERS': they take it back themselves)
            if not another_owns(pos.orders[j], pos) then return true end
        end
    end
    return false
end

-- (0.110, 1.12) at.green: sent at a werebeast, whose bite passes the curse on, the armed without a weapon
-- skill or bare of body armour stay too, {unit id = true}; none of them while under two others would go.
function raw_of(sq)
    local raw, fit = {}, 0
    for _, pos in ipairs(sq.positions) do
        local u = occupant(pos)
        if u and soldier_state(u).ready then
            local ok, w = pcall(M.squad_power, {positions = {pos}})
            if ok and (w.skill < 1 or w.armored < 1) then raw[u.id] = true else fit = fit + 1 end
        end
    end
    return fit >= 2 and raw or {}
end

-- The squad's unarmed soldiers and where each stays: the spot; where that is
-- no place to stand now (a hatch just shut), the tile he is on when that is
-- inside. nil, why: one of them has no such place.
local function plan_stays(sq, at)
    local rows, spot = {}, walkable(at.x, at.y, at.z)
    local mark, was = U.site_get(STAY_KEY, {})[tostring(sq.id)], {}
    for _, r in ipairs(mark and mark.rows or {}) do was[r.i] = r end
    local raw = at.green and raw_of(sq) or {}
    for i, pos in ipairs(sq.positions) do
        local u = occupant(pos)
        -- a soldier with an order of his own already (the player's): left to it
        -- (0.109) at.go {unit id = true}: sent as they are (ai-berserk: a miner with his pick)
        -- (0.109.1) at.rest: the armed not named stay as well (they would reach him one by one)
        if u and not (at.go and at.go[u.id]) and not has_own_order(sq, pos, was[i], mark) and not needy(u) and (at.rest or raw[u.id] or not soldier_state(u).ready) then
            local r = {i = i, unit = u.id, x = at.x, y = at.y, z = at.z}
            if not spot then
                local x, y, z = dfhack.units.getPosition(u)
                local f = x and dfhack.maps.getTileFlags(x, y, z)
                if not f or f.outside or not walkable(x, y, z) then
                    if raw[u.id] then goto next_one end          -- (armed: he goes with them, the squad is not held for him)
                    return nil, ('x%d y%d z%d is no place to stand, and soldier %d is not inside'):format(at.x, at.y, at.z, u.id)
                end
                r.x, r.y, r.z = x, y, z
            end
            table.insert(rows, r)
        end
        ::next_one::
    end
    return rows
end

-- The stay orders made ready (rows of plan_stays): the mark saved and the
-- orders made, nothing on the squad yet. What can fail fails here. Returns
-- put(), which puts them on (after the squad's old orders are off); or nil, why.
local function ready_stays(sq, id, rows, gather)
    local marks = U.site_get(STAY_KEY, {})
    local key = tostring(id)
    local old = marks[key]
    if #rows == 0 then
        -- (0.109) those that stand from before end with the new order
        return function()
            return pcall(function()
                for _, r in ipairs(old and old.rows or {}) do lift(sq, r, old) end
                if old then marks[key] = nil; U.site_put(STAY_KEY, marks) end      -- (0.111) else stay() said "already" of none
            end)
        end
    end
    local mark = {at = now(), year = df.global.cur_year, tick = df.global.cur_year_tick, rows = rows, gather = gather}
    local made = {}
    local ok, why = pcall(function()
        for i, r in ipairs(rows) do
            local o = df.squad_order_movest:new()
            made[i] = o
            o.pos.x, o.pos.y, o.pos.z = r.x, r.y, r.z
            o.point_id = -1
            o.year, o.year_tick = mark.year, mark.tick
        end
    end)
    -- marked first: an order without its mark would never be taken off
    marks[key] = mark
    if ok then ok, why = U.site_put(STAY_KEY, marks) end
    if not ok then
        for _, o in pairs(made) do pcall(function() o:delete() end) end
        marks[key] = old
        return nil, 'the stay orders could not be made ready: ' .. tostring(why):sub(1, 160)
    end
    return function()
        local okp, err = pcall(function()
            for _, r in ipairs(old and old.rows or {}) do lift(sq, r, old) end
            for i, r in ipairs(rows) do sq.positions[r.i].orders:insert('#', made[i]) end
        end)
        WATCH.given = WATCH.given + #rows
        arm()                                  -- its sweep drops the marks of any that did not go on
        return okp, err
    end
end

-- For ai-military orders(): the stays of a kill order about to go, all but put on. nil, why: not possible.
function stays_for(sq, id, at)
    local rows, why = plan_stays(sq, at)
    if not rows then return nil, why end
    local put, no = ready_stays(sq, id, rows, at.gather)
    if not put then return nil, no end
    return {n = #rows, put = put}
end

-- (0.109, ai-berserk) Does a stay order of this squad still hold one who can go now: named in
-- go {unit id = true}; without go, his weapon fetched since?
function ready_now(id, go)
    local sq, mark = df.squad.find(id), U.site_get(STAY_KEY, {})[tostring(id)]
    for _, r in ipairs(sq and mark and mark.rows or {}) do
        local pos = place(sq, r.i)
        local u = pos and occupant(pos)
        if u and u.id == r.unit and (go and go[u.id] or not go and soldier_state(u).ready) then return true end
    end
    return false
end

-- (0.109.1, ai-berserk) the stay orders of those named in go {unit id = true} taken off: they are sent
function free(id, go)
    local sq, marks = df.squad.find(id), U.site_get(STAY_KEY, {})
    local mark, keep, n = marks[tostring(id)], {}, 0
    if not sq or not mark then return 0 end
    for _, r in ipairs(mark.rows or {}) do
        if go[r.unit] then
            WATCH.ended = WATCH.ended + lift(sq, r, mark)
            n = n + 1
        else
            table.insert(keep, r)
        end
    end
    if n > 0 then
        mark.rows = keep
        if #keep == 0 then marks[tostring(id)] = nil end
        U.site_put(STAY_KEY, marks)
    end
    return n
end

function stay(a)
    local function reject(e) return {ok = false, rejected = true, error = e} end
    local id, x, y, z = tonumber(a.squad_id), tonumber(a.x), tonumber(a.y), tonumber(a.z)
    if not (id and x and y and z) then return reject('muster_stay needs squad_id, x, y, z') end
    local sq = M.fort_squad(id)
    if not sq then return reject('no such squad in this fort') end
    if not kill_order(sq) then return reject('the squad is on no kill order of the AI') end
    local mark = U.site_get(STAY_KEY, {})[tostring(id)]
    if mark and #(mark.rows or {}) > 0 and not a.dry_run then
        return {ok = true, stay = 0, already = #mark.rows}       -- given with the kill order
    end
    local rows, why = plan_stays(sq, {x = x, y = y, z = z})
    if not rows then return reject(why) end
    if a.dry_run then return {ok = true, dry_run = true, stay = #rows} end
    local put, no = ready_stays(sq, id, rows)
    if not put then return {ok = false, error = no} end
    local ok, err = put()
    if not ok then return {ok = false, error = tostring(err):sub(1, 200)} end
    return {ok = true, stay = #rows}
end

-- The tile of burrow b nearest to x, y, z and how far it is (a level counts 3); nil: none.
local function burrow_near(b, x, y, z)
    local block, best
    for _, blk in ipairs(dfhack.burrows.listBlocks(b)) do
        local p = blk.map_pos
        local d = math.max(p.x - x, x - p.x - 15, p.y - y, y - p.y - 15, 0) + 3 * math.abs(p.z - z)
        if not best or d < best then block, best = blk, d end
    end
    if not block then return nil end
    local at, near
    for dy = 0, 15 do
        for dx = 0, 15 do
            if dfhack.burrows.isAssignedBlockTile(b, block, dx, dy) then
                local p = {x = block.map_pos.x + dx, y = block.map_pos.y + dy, z = block.map_pos.z}
                local d = math.max(math.abs(p.x - x), math.abs(p.y - y)) + 3 * math.abs(p.z - z)
                if not near or d < near then at, near = p, d end
            end
        end
    end
    return at, near
end

-- Where the squad's AI order wants a soldier standing at x, y, z: tile, tiles away, which kind of order.
local function post_of(sq, sid, x, y, z)
    for _, o in ipairs(sq.orders) do
        if M.ai_order(o, sid) then
            if df.squad_order_movest:is_instance(o) then
                return {x = o.pos.x, y = o.pos.y, z = o.pos.z},
                    math.max(math.abs(o.pos.x - x), math.abs(o.pos.y - y)) + 3 * math.abs(o.pos.z - z), 'station'
            elseif df.squad_order_defend_burrowsst:is_instance(o) then
                local at, d, kind
                for _, id in ipairs(o.burrows) do
                    local b = df.burrow.find(id)
                    if b and dfhack.burrows.isAssignedTile(b, xyz2pos(x, y, z)) then return nil end
                    local p, n
                    if b then p, n = burrow_near(b, x, y, z) end
                    if p and (not d or n < d) then at, d, kind = p, n, tostring(b.name) end
                end
                if at then return at, d, kind end
            end
        end
    end
    return nil
end

local function try(f)
    local ok, v = pcall(f)
    if ok then return v end
    return nil
end

local function wgroup(p) return dfhack.maps.getWalkableGroup(xyz2pos(p.x, p.y, p.z)) end

-- (0.109) The soldiers far from their squad's post: each field by itself, an unread one left out.
function far_soldiers()
    local out = {}
    local fort = U.fort_entity()
    for _, sid in ipairs(fort and fort.squads or {}) do
        local sq = df.squad.find(sid)
        for _, pos in ipairs(sq and #sq.orders > 0 and sq.positions or {}) do
            pcall(function()
                local u = occupant(pos)
                if not u or #out >= FAR_MAX then return end
                local x, y, z = dfhack.units.getPosition(u)
                if not x then return end
                local at, d, kind = post_of(sq, sid, x, y, z)
                if not at or d < FAR then return end
                local st = try(function() return soldier_state(u) end)
                table.insert(out, {id = u.id, squad = sid, name = U.name_of(u, dfhack.df2utf), x = x, y = y, z = z,
                    d = d, order = kind, post = at,
                    job = try(function() return u.job.current_job and df.job_type[u.job.current_job.job_type] or 'none' end),
                    goal = try(function() return df.unit_path_goal[u.path.goal] end),
                    dest = try(function() local p = u.path.dest return p.x >= 0 and {x = p.x, y = p.y, z = p.z} or nil end),
                    way = try(function() local g = wgroup({x = x, y = y, z = z}) return g ~= 0 and g == wgroup(at) end),
                    held = st and st.held, pickup = try(function() return #u.uniform.uniform_pickup end),
                    needy = try(function() return needy(u) end)})
            end)
        end
    end
    return out
end

function report()
    local out, marks = {}, M.station_marks()
    local fort = U.fort_entity()
    for _, sid in ipairs(fort and fort.squads or {}) do
        local sq = df.squad.find(sid)
        local ai = false
        for _, o in ipairs(sq and sq.orders or {}) do if M.ai_order(o, sid) then ai = true end end
        if ai then
            local at = marks[tostring(sid)]
            local r = {n = 0, held = 0, ready = 0, near = at and 0 or nil, ready_near = at and 0 or nil}
            for _, pos in ipairs(sq.positions) do
                local u = occupant(pos)
                if u then
                    local st = soldier_state(u)
                    r.n = r.n + 1
                    if st.held then r.held = r.held + 1 end
                    if st.ready then r.ready = r.ready + 1 end
                    if at then
                        local x, y, z = dfhack.units.getPosition(u)
                        if x and math.abs(x - at.x) <= NEAR and math.abs(y - at.y) <= NEAR and math.abs(z - at.z) <= 1 then
                            r.near = r.near + 1
                            if st.ready then r.ready_near = r.ready_near + 1 end      -- (0.118)
                        end
                    end
                end
            end
            out[tostring(sid)] = r
        end
    end
    -- the dangers out under the open sky (a threat row doesn't say): only at these is there time to gather
    local outside = {}
    for _, u in ipairs(U.report_units()) do
        local ok, yes = pcall(function()
            if not dfhack.units.isActive(u) or dfhack.units.isDead(u) or dfhack.units.isCitizen(u) then return false end
            if u.flags1 and (u.flags1.caged or u.flags1.chained) then return false end      -- (0.118: a prisoner in a yard)
            if not (dfhack.units.isDanger(u) or dfhack.units.isInvader(u)) then return false end
            local x, y, z = dfhack.units.getPosition(u)
            local f = x and dfhack.maps.getTileFlags(x, y, z)
            return f and f.outside == true
        end)
        if ok and yes and #outside < 300 then table.insert(outside, u.id) end
    end
    local far = #outside > 0 and try(far_soldiers) or nil
    -- (0.111) each by itself: one that fails is left out
    local C = try(function() return reqscript('ai-muster-call') end)
    local at = C and #outside > 0 and try(C.where) or nil
    return {posts = at and try(C.posts) or nil, where = at and at.squads or nil, out = at and at.out or nil, call = C and try(C.report) or nil,
            march = try(function() return reqscript('ai-muster-march').report() end),      -- (0.113)
            squads = out, outside = outside, far = far and #far > 0 and far or nil, stay = {given = WATCH.given, ended = WATCH.ended, errors = WATCH.errors, error = WATCH.error,
                                  watching = WATCH.token ~= nil}}
end

FEATURE = {
    name = 'muster',
    actions = {muster_stay = stay,
               muster_call = function(a)
                   if type(a.on) ~= 'boolean' then return {ok = false, rejected = true, error = 'muster_call needs on: true or false'} end
                   if a.dry_run then return {ok = true, dry_run = true} end
                   return reqscript('ai-muster-call').set(a.on)
               end,
               muster_march = function(a)                       -- (0.113) the squads sent go out as one
                   local at, ids = {x = tonumber(a.x), y = tonumber(a.y), z = tonumber(a.z)}, {}
                   for _, id in ipairs(type(a.squads) == 'table' and a.squads or {}) do
                       if tonumber(id) and M.fort_squad(tonumber(id)) then table.insert(ids, tonumber(id)) end
                   end
                   if not (at.x and at.y and at.z) or #ids == 0 then return {ok = false, rejected = true, error = 'muster_march needs squads of this fort, x, y, z'} end
                   if a.dry_run then return {ok = true, dry_run = true} end
                   return reqscript('ai-muster-march').set(ids, at)
               end},
    dry_ok = {'muster_stay', 'muster_call', 'muster_march'},
    sections = {muster = report},
    pulse = {'muster'},
    on_load = function()
        -- a stay order from before the save: watched again, never left standing
        if next(U.site_get(STAY_KEY, {})) ~= nil then arm() end
        pcall(function() reqscript('ai-muster-call').let_go() end)      -- (0.111) the brain calls anew where it is wanted
        pcall(function() reqscript('ai-gate-soldier').stop(true) end)      -- (0.118) called anew by the gates' own looks
        pcall(function() local R = reqscript('ai-muster-march'); R.stop(true) end)      -- (0.113) they go as the squad's order says
    end,
    on_unload = function(reason)
        if reason == 'removed' then pcall(sweep, true) end      -- nobody would lift the stays any more
        disarm()
        pcall(function() reqscript('ai-muster-call').stop(reason == 'removed') end)
        pcall(function() reqscript('ai-muster-march').stop(reason == 'removed') end)
        pcall(function() reqscript('ai-gate-soldier').stop(reason == 'removed') end)
    end,
}
