--@module = true
PART_VERSION = '0.105.152'
-- ai-feat-muster (0.106): what the muster (brain/planner_muster.py) needs from
-- the game.
--   section `muster`   for each fort squad on an AI order: its soldiers, how
--                      many hold a weapon, how many of them shoot with bolts
--                      in the quiver, how many stand within NEAR tiles of the
--                      squad's station (the gathering spot).
--   action muster_stay the soldiers of a squad sent out who hold no weapon (a
--                      crossbow without bolts) get a station order of their
--                      own at the spot inside; the squad's order stands.
--   watcher            every WATCH_TICKS: a stay order ends when the squad's
--                      AI kill order is gone, the soldier is thirsty or
--                      hungry, or after STAY_MAX_TICKS. It only takes the
--                      AI's own marked orders away, so it runs while halted.
-- Not seen in a game yet: that a soldier's own order goes before the squad's.

local M = reqscript('ai-military')
local U = reqscript('ai-util')

NEAR = 6
WATCH_TICKS = 100
STAY_MAX_TICKS = 7 * 1200
STAY_KEY = 'ai-overseer/muster-stay'     -- site data: squad id -> {x, y, z, at, units = {unit id, ...}}

WATCH = WATCH or {given = 0, ended = 0, errors = 0}

local function now() return df.global.cur_year * 403200 + df.global.cur_year_tick end

local function occupant(pos)
    if pos.occupant == -1 then return nil end
    local hf = df.historical_figure.find(pos.occupant)
    local u = hf and hf.unit_id ~= -1 and df.unit.find(hf.unit_id) or nil
    if not u or dfhack.units.isDead(u) then return nil end
    return u
end

-- held: a real weapon in hand (no pick, no training weapon); ranged; bolts in the quiver
function soldier_state(u)
    local held, ranged, bolts = false, false, 0
    for _, inv in ipairs(u.inventory) do
        local it = inv.item
        local ty = it:getType()
        if ty == df.item_type.WEAPON then
            local def = M.weapon_def(it)
            local id = def and def.id or ''
            if id ~= 'ITEM_WEAPON_PICK' and not id:find('_TRAINING', 1, true) then
                held = true
                if M.weapon_is_ranged(def) then ranged = true end
            end
        elseif ty == df.item_type.QUIVER then
            for _, a in ipairs(dfhack.items.getContainedItems(it)) do
                if a:getType() == df.item_type.AMMO then bolts = bolts + (a.stack_size or 1) end
            end
        end
    end
    return {held = held, ranged = ranged, bolts = bolts, ready = held and (not ranged or bolts > 0)}
end

local function kill_order(sq)
    for _, o in ipairs(sq.orders) do
        if df.squad_order_kill_listst:is_instance(o) and M.ai_order(o, sq.id) then return true end
    end
    return false
end

local function needy(u)
    local c = u.counters2
    return c.thirst_timer >= M.SHELTER_THIRST or c.hunger_timer >= M.SHELTER_HUNGER
end

-- the AI's stay order on this position (at the mark's tile), taken off
local function lift(pos, mark)
    local n = 0
    for j = #pos.orders - 1, 0, -1 do
        local o = pos.orders[j]
        if df.squad_order_movest:is_instance(o) and o.pos.x == mark.x and o.pos.y == mark.y and o.pos.z == mark.z then
            pos.orders:erase(j)
            o:delete()
            n = n + 1
        end
    end
    return n
end

-- One pass over the marks. all: every stay order ends.
function sweep(all)
    local marks = U.site_get(STAY_KEY, {})
    local changed, left = false, 0
    for key, mark in pairs(marks) do
        local sq = df.squad.find(tonumber(key) or -1)
        local age = now() - (tonumber(mark.at) or 0)
        local over = all or not sq or not kill_order(sq) or age < 0 or age > STAY_MAX_TICKS
        local mine, keep = {}, {}
        for _, id in ipairs(mark.units or {}) do mine[id] = true end
        for _, pos in ipairs(sq and sq.positions or {}) do
            local u = occupant(pos)
            -- a marked soldier, or a marked place whose soldier died or changed: the tile says whose order it is
            if #pos.orders > 0 then
                if over or not u or not mine[u.id] or needy(u) then
                    WATCH.ended = WATCH.ended + lift(pos, mark)
                    changed = true
                else
                    table.insert(keep, u.id)
                end
            end
        end
        if over or #keep == 0 then
            marks[key] = nil
            changed = true
        else
            mark.units = keep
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
        local ok, left = pcall(sweep)
        if not ok then
            WATCH.errors, WATCH.error, left = WATCH.errors + 1, tostring(left):sub(1, 200), 1
        end
        if left == 0 then WATCH.token = nil; return end        -- nothing to watch: armed again by the next stay
        WATCH.timer = dfhack.timeout(WATCH_TICKS, 'ticks', beat)
    end
    return beat
end

function arm()
    WATCH.token = {}
    WATCH.timer = dfhack.timeout(WATCH_TICKS, 'ticks', beat_of(WATCH.token))
end

function stay(a)
    local function reject(e) return {ok = false, rejected = true, error = e} end
    local id, x, y, z = tonumber(a.squad_id), tonumber(a.x), tonumber(a.y), tonumber(a.z)
    if not (id and x and y and z) then return reject('muster_stay needs squad_id, x, y, z') end
    local sq = M.fort_squad(id)
    if not sq then return reject('no such squad in this fort') end
    if not kill_order(sq) then return reject('the squad is on no kill order of the AI') end
    if dfhack.maps.getWalkableGroup({x = x, y = y, z = z}) == 0 then return reject('that is no place to stand') end
    local todo, units = {}, {}
    for _, pos in ipairs(sq.positions) do
        local u = occupant(pos)
        -- a soldier with an order of his own already (the player's): left to it
        if u and #pos.orders == 0 and not needy(u) and not soldier_state(u).ready then
            table.insert(todo, pos)
            table.insert(units, u.id)
        end
    end
    if a.dry_run then return {ok = true, dry_run = true, stay = #units} end
    if #units == 0 then return {ok = true, stay = 0} end
    -- marked first: an order without its mark would never be taken off
    local marks = U.site_get(STAY_KEY, {})
    local old = marks[tostring(id)]
    if old then
        for _, pos in ipairs(sq.positions) do lift(pos, old) end
    end
    marks[tostring(id)] = {x = x, y = y, z = z, at = now(), units = units}
    local put, err = U.site_put(STAY_KEY, marks)
    if not put then return {ok = false, error = 'the mark was not saved: ' .. tostring(err):sub(1, 120)} end
    arm()
    for _, pos in ipairs(todo) do
        local o = df.squad_order_movest:new()
        o.pos.x, o.pos.y, o.pos.z = x, y, z
        o.point_id = -1
        pcall(function() o.year, o.year_tick = df.global.cur_year, df.global.cur_year_tick end)
        pos.orders:insert('#', o)
    end
    WATCH.given = WATCH.given + #units
    return {ok = true, stay = #units, units = units}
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
            local r = {n = 0, held = 0, ready = 0, near = at and 0 or nil}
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
                        end
                    end
                end
            end
            out[tostring(sid)] = r
        end
    end
    return {squads = out, stay = {given = WATCH.given, ended = WATCH.ended, errors = WATCH.errors, error = WATCH.error,
                                  watching = WATCH.token ~= nil}}
end

FEATURE = {
    name = 'muster',
    actions = {muster_stay = stay},
    dry_ok = {'muster_stay'},
    sections = {muster = report},
    pulse = {'muster'},
    on_load = function()
        -- a stay order from before the save: watched again, never left standing
        if next(U.site_get(STAY_KEY, {})) ~= nil then arm() end
    end,
    on_unload = function() WATCH.token, WATCH.timer = nil, nil end,
}
