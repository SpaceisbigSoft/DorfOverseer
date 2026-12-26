--@module = true
-- ai-feat-fps: DF's speed cap (0.106 fps; the brain's side: brain/game_speed.py).
--   action game_speed {cap, low, sealed}: DFHack's setfps; `low` the cap in danger,
--     `sealed` the ids of the fort's own weres shut in their cells;
--     (0.110) `fights`: a squad's kill order holds the cap at `low`, and a raised cap waits
--     less long for a silent overseer (AWAY_S at 100 ticks a second, AWAY_LEAST_S at least);
--   action game_speed {restore = true}: DF's own cap back;
--   section game_speed: the cap in force, whose it is, what the watcher saw.
-- While the AI's cap is above `low`, a watcher looks every WATCH_TICKS: a danger
-- that can walk to the dwarves (or nobody can say it can't) lowers it at once; the
-- overseer silent for AWAY_S, or the AI halted, gives DF's own cap back, or `low`
-- when that is less. It only ever lowers. A cap that is not the
-- one set last was changed by the owner: never touched again until DF restarts.
-- The state is kept in _G: DF's cap, too, outlives a reload of this file and the map.
PART_VERSION = '0.110.0'

WATCH_TICKS = 100
AWAY_S = 60
AWAY_LEAST_S = 20       -- (0.110) a long look of the overseer has no check-in either
CAP_MIN, CAP_MAX = 30, 1000
local KEY = 'ai_feat_fps_state'

function state()
    local S = rawget(_G, KEY)
    if type(S) ~= 'table' then
        S = {}
        rawset(_G, KEY, S)
    end
    return S
end

local function cap_now()
    local ok, v = pcall(function() return df.global.enabler.fps end)
    v = ok and tonumber(v) or nil
    return v and v > 0 and v or nil
end

local function same(a, b) return a ~= nil and b ~= nil and math.abs(a - b) < 0.5 end

-- the owner changed the cap since the AI set it
local function owners(S)
    if S.set and not S.owner then
        local v = cap_now()
        if v and not same(v, S.set) then S.owner = true end
    end
    return S.owner == true
end

local function answer(S, t)
    t.cap, t.ours, t.owner = cap_now(), S.set ~= nil and not S.owner, S.owner == true
    return t
end

local function setfps(S, n)
    local before = cap_now()
    if not before then return false, "DF's cap could not be read" end
    if not S.set then S.base = before end
    local ok, out = pcall(dfhack.run_command_silent, 'setfps', tostring(math.floor(n)))
    if not same(cap_now(), n) then
        return false, 'setfps did not change the cap: ' .. tostring(out):sub(1, 120)
    end
    S.set = n
    return true
end

local function stop(S)
    if S.timer and dfhack.timeout_active then pcall(dfhack.timeout_active, S.timer, nil) end
    S.timer, S.token = nil, nil
end

-- DF's own cap back (nothing when the AI never set it, or the owner has since).
-- only_lower: never above `low`; the cap then stays the AI's, to be given back later
function restore(why, only_lower)
    local S = state()
    if not S.set or owners(S) then
        stop(S)
        return true
    end
    local target = only_lower and math.min(S.base, S.low or S.base) or S.base
    local ok, err = setfps(S, target)
    if not ok then return false, err end
    stop(S)
    S.back = why
    if same(target, S.base) then S.set, S.base = nil, nil end
    return true
end

---------------------------------------------------------------------------
-- The watcher
---------------------------------------------------------------------------

-- The walk groups the citizens stand in.
local function own_groups()
    local out = {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        local g = dfhack.maps.getWalkableGroup({x = u.pos.x, y = u.pos.y, z = u.pos.z})
        if g and g ~= 0 then out[g] = true end
    end
    return out
end

-- As the report's can_reach_dwarves: false only when DF's walk groups say it can't
-- walk to them (in water, in the air or on a tile unread: nobody can say). Looked at
-- each time: a hatch broken or a wall dug through changes it without a new unit.
local function out_of_reach(u, ctx)
    ctx.groups = ctx.groups or own_groups()
    local g = dfhack.maps.getWalkableGroup({x = u.pos.x, y = u.pos.y, z = u.pos.z})
    return g ~= nil and g ~= 0 and not ctx.groups[g]
end

local function unit_danger(u, ctx)
    local U = dfhack.units
    if U.isDead(u) or not U.isActive(u) or u.flags1.caged or u.flags1.chained then return nil end
    if u.civ_id == df.global.plotinfo.civ_id then
        if u.mood == df.mood_type.Berserk then return 'a berserk dwarf' end
        local e = u.enemy
        if e.normal_race ~= -1 and e.normal_race ~= u.race and (e.were_race == -1 or e.were_race == u.race)
                and not ctx.sealed[u.id] then
            return "one of the fort's cursed in beast form"
        end
        return nil
    end
    if U.isInvader(u) then return 'an invader' end
    local why = U.isGreatDanger(u) and 'a great beast' or U.isNightCreature(u) and 'a night creature'
        or U.isDanger(u) and 'a dangerous creature' or nil
    if why and not out_of_reach(u, ctx) then return why end
    ctx.away = why ~= nil or nil
    return nil
end

-- (0.110) a squad of the fort's with a kill order that names a living unit: {why, id} or nil
local function squad_out()
    for _, sid in ipairs(df.historical_entity.find(df.global.plotinfo.group_id).squads) do
        local sq = df.squad.find(sid)
        for _, o in ipairs(sq and sq.orders or {}) do
            if df.squad_order_kill_listst:is_instance(o) then
                for _, id in ipairs(o.units) do
                    local u = df.unit.find(id)
                    if u and not dfhack.units.isDead(u) and dfhack.units.isActive(u) then
                        return {why = 'a squad is out to kill', id = id}
                    end
                end
            end
        end
    end
end

-- (0.110) What tells a creature that was no danger from the one it is now: its race, civilisation, mood, curses and
-- flags as DF keeps them. With all of these unchanged the full test is not asked again at every look, only at each
-- FULL_EVERY-th; whoever is new, changed or was a danger is asked at each. nil (can't be read so): always asked.
FULL_EVERY = 3
local HARMLESS, LOOKS = {}, 0
local function read_mark(u)
    local a, b, c, d = u.flags1.whole, u.flags2.whole, u.flags3.whole, u.flags4.whole
    if type(a) ~= 'number' or type(b) ~= 'number' or type(c) ~= 'number' or type(d) ~= 'number' then return nil end
    local e, f = u.curse.add_tags1.whole, u.curse.add_tags2.whole          -- (a syndrome's: crazed, against all life)
    if type(e) ~= 'number' or type(f) ~= 'number' then return nil end
    return table.concat({a, b, c, d, e, f, u.race, u.civ_id, u.mood}, ':')
end
local function mark(u)
    local ok, m = pcall(read_mark, u)          -- (no new function for each unit: ten looks a second at a raised cap)
    return ok and m or nil
end

local function scan(ctx)
    LOOKS = LOOKS + 1
    local full = LOOKS % FULL_EVERY == 0
    local before, now = HARMLESS, {}
    HARMLESS = now
    for _, u in ipairs(df.global.world.units.active) do
        local m = mark(u)
        if m and not full and before[u.id] == m then
            now[u.id] = m
        else
            local oku, why = pcall(unit_danger, u, ctx)
            if not oku then why = 'a unit that could not be read' end
            if why then return {why = why, id = u.id} end
            -- (one of a dangerous kind the dwarves can't be reached by: its way may open, asked each time)
            if m and not ctx.away then now[u.id] = m end
            ctx.away = nil
        end
    end
end

-- the first danger: {why, id}, or nil. What can't be read is one.
function look(sealed, fights)
    local ctx = {sealed = sealed or {}}
    local oka, alarm = pcall(function() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end)
    if not oka then return {why = 'the alarm could not be read'} end
    if alarm then return {why = 'the civilian alarm'} end
    local found
    local ok = pcall(function() found = scan(ctx) end)
    if not ok then return {why = 'the units could not be read'} end
    if not found and fights then
        local okf, f = pcall(squad_out)
        found = not okf and {why = 'the squads could not be read'} or f
    end
    return found
end

-- (0.110) the real seconds of silence that count as away: at a raised cap the game goes on faster
local function away_s(cap, fights)
    local S = state()
    cap = cap or S.set
    if fights == nil then fights = S.fights end
    if not fights or not cap or cap <= 100 then return AWAY_S end
    return math.min(AWAY_S, math.max(AWAY_LEAST_S, AWAY_S * 100 / cap))
end

local function halted_or_away(cap, fights)
    local ok, why = pcall(function()
        local st = reqscript('ai-status')
        if st.is_halted() then return 'halted' end
        local seen = st.LAST_SEEN
        local age = type(seen) == 'number' and os.time() - seen or nil
        if not age or age < 0 or age > away_s(cap, fights) then return 'the overseer is silent' end
    end)
    if not ok then return "the overseer's state could not be read" end
    return why
end

-- One look; true when the watcher is to go on.
function watch()
    local S = state()
    if not S.set or not S.low or S.set <= S.low or owners(S) then return false end
    local gone = halted_or_away()
    if gone then return restore(gone, true) ~= true end      -- (failed: tried again at the next look)
    local d = look(S.sealed, S.fights)
    if not d then return true end
    if not setfps(S, S.low) then return true end     -- tried again at the next look
    S.lowered = {why = d.why, id = d.id, year = df.global.cur_year, tick = df.global.cur_year_tick}
    return false
end

local function start(S)
    stop(S)
    if type(dfhack.timeout) ~= 'function' then return end
    local token = {}
    S.token = token
    local function beat()
        if state().token ~= token then return end    -- started again, or a newer load of this file
        S.timer = nil
        local ok, on = (dfhack.ai_watched or pcall)(function() return dfhack.isMapLoaded() and watch() end, 'speed_cap')
        if not ok then on = restore('the watch failed', true) ~= true end       -- (0.114) it died here, the cap left high
        if on then
            S.timer = dfhack.timeout(WATCH_TICKS, 'ticks', beat)
        else
            S.token = nil
        end
    end
    S.timer = dfhack.timeout(WATCH_TICKS, 'ticks', beat)
end

---------------------------------------------------------------------------

function act_game_speed(a)
    local S = state()
    if a.restore then
        if a.dry_run then return answer(S, {ok = true, dry_run = true}) end
        local ok, err = restore('asked')
        return answer(S, {ok = ok, error = err})
    end
    local cap, low = tonumber(a.cap), tonumber(a.low)
    if not cap or cap < CAP_MIN or cap > CAP_MAX then
        return {ok = false, error = ('cap must be %d to %d'):format(CAP_MIN, CAP_MAX)}
    end
    if owners(S) then
        return answer(S, {ok = false, error = "the owner changed DF's cap: left alone until DF restarts"})
    end
    if a.dry_run then return answer(S, {ok = true, dry_run = true}) end
    low = low and math.min(low, cap) or math.min(cap, 100)
    local sealed = {}
    for _, id in ipairs(type(a.sealed) == 'table' and a.sealed or {}) do
        if type(id) == 'number' then sealed[id] = true end
    end
    local fights = a.fights == true
    HARMLESS = {}                        -- (who is sealed in may have changed)
    if cap > low then
        local gone = halted_or_away(cap, fights)
        if gone then return answer(S, {ok = false, error = 'not raised: ' .. gone}) end
        local d = look(sealed, fights)
        if d then
            HARMLESS = {}                -- (seen with the new list: a watcher that goes on with the old one looks anew)
            return answer(S, {ok = false, error = 'not raised: ' .. d.why, danger = d})
        end
    end
    local ok, err = setfps(S, cap)
    if not ok then
        HARMLESS = {}
        return answer(S, {ok = false, error = err})
    end
    S.low, S.sealed, S.fights = low, sealed, fights or nil      -- (a refused call changes nothing of a watcher that runs)
    if cap > low then
        S.lowered, S.seen = nil, nil
        start(S)
    else
        stop(S)
    end
    return answer(S, {ok = true, watching = S.timer ~= nil})
end

function game_speed_section()
    local S = state()
    owners(S)
    local r = answer(S, {low = S.low, base = S.base, lowered = S.lowered, watching = S.timer ~= nil, back = S.back,
                         fights = S.fights == true})
    if not r.cap then return {error = "DF's cap could not be read"} end
    -- after the watcher lowered it: is a danger it sees still there?
    -- (0.110) the one it was is asked first; the whole map again at most every WATCH_TICKS
    if S.lowered and r.ours then
        local okt, t = pcall(function() return df.global.cur_year * 403200 + df.global.cur_year_tick end)
        local oku, why = pcall(function()
            local u = S.lowered.id and df.unit.find(S.lowered.id)
            return u and unit_danger(u, {sealed = S.sealed or {}}) or nil
        end)
        if oku and why then r.danger = {why = why, id = S.lowered.id}
        elseif okt and S.seen and t >= S.seen.t and t - S.seen.t < WATCH_TICKS then r.danger = S.seen.d
        else
            r.danger = look(S.sealed, S.fights)
            S.seen = okt and {t = t, d = r.danger} or nil
        end
    end
    return r
end

FEATURE = {
    name = 'fps',
    actions = {game_speed = act_game_speed},
    dry_ok = {'game_speed'},
    sections = {game_speed = function() return game_speed_section() end},
    pulse = {'game_speed'},
    on_load = function()
        local S = state()
        if S.set and S.low and S.set > S.low and not S.owner then start(S) end
    end,
    on_unload = function() restore('the map was left') end,
}
