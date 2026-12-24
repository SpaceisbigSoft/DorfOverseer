-- ai-feat-farms (0.106): one crop a plot a season, brewing kept going while
-- drink is thin, and the end of the "Drop-off inaccessible" storms.
--
-- The storms (5 Dec, six forts; D's book 10,923 cancels). No stockpile, bin or
-- hospital chest is at fault. A dwarf still carrying something (gear of a squad
-- just left, an empty barrel, goods for a bin) is put in a burrow (the AI's
-- recreation burrow, the alarm's or the weather's shelter); the pile he was
-- going to lies outside it, and DF makes and cancels the same store job every
-- tick, the dwarf standing still (DF bugs 340 and 10122). E, spring 253: Nil
-- put in the recreation burrow, his first cancel 44 ticks later, 2,536 cancels
-- in the next 2,535 ticks. So the hands are emptied: what he carries for that
-- job is laid at his feet, for a hauler who may walk to the pile.
--
-- The brewing: in all six forts the first still stands 12 tiles from the main
-- stair, so an alarm with that stair's gate open left it outside the shelter
-- and nobody brewed (somebody at a still in 0 of 13 alarm snapshots with brew
-- jobs, 54 of 80 calm ones). The still and its plants, barrels
-- and pots are put in the shelter while drink is thin and no danger is near.
--@module = true
PART_VERSION = '0.109.0'

local U = reqscript('ai-util')

LOOK_TICKS = 50          -- the hands are looked at this often
HITS = 3                 -- looks with the same item, the same spot and a new job each time
HIT_TICKS = 600          -- a look older than this no longer counts
AFTER_TICKS = 1200       -- one just freed: his next piece goes at the first look
SPOTS_MAX = 200          -- tiles of plants, barrels and pots put in the shelter at most
SPOT_REACH = 12          -- ... within this many tiles of the still (and a level)
DANGER_REACH = 30        -- a danger this near the still: it stays out of the shelter
PICKS_MAX = 4            -- a plot's crop changed at most this often in one season
TILE_KEY = 'ai-overseer/farms_shelter_tiles'   -- the tiles added to the shelter, in the save
local KEY = 'ai_feat_farms_state'       -- outlives a reload of this file

local function state()
    local S = rawget(_G, KEY)
    if type(S) ~= 'table' then
        S = {gen = 0, hits = {}, freed = 0, last = {}, tiles = {}}
        rawset(_G, KEY, S)
    end
    return S
end

local function now_tick() return U.now_tick(0) end

---------------------------------------------------------------------------
-- One crop a plot a season (ai-builder-farms set_farm_crops asks here).
-- The old test called a crop wrong once the store held no seed of it, but
-- sowing it is what empties the store: 45% of 9,900 changes went back to the
-- crop before. Kept in farm_crops data: picks[plot] = {{n = which season (year
-- * 4 + season), t = {plant indexes it has had}} x 4}.
---------------------------------------------------------------------------

-- Is something sown, growing or being sown on the plot? nil: can't be read.
function sown(b)
    local ok, yes = pcall(function()
        for _, j in ipairs(b.jobs) do
            if df.job_type[j.job_type] == 'PlantSeeds' then return true end
        end
        for _, c in ipairs(b.contained_items) do
            local t = df.item_type[c.item:getType()]
            if t == 'SEEDS' or t == 'PLANT' then return true end
        end
        return false
    end)
    if not ok then return nil end
    return yes
end

-- The record of plot `key` for season slot s (0-3), whose next (or present)
-- turn is season number n; a new turn starts a new one.
function pick_record(data, key, s, n)
    if type(data.picks) ~= 'table' then data.picks = {} end
    local p = data.picks[key]
    if type(p) ~= 'table' then p = {{}, {}, {}, {}}; data.picks[key] = p end
    local r = p[s + 1]
    if type(r) ~= 'table' or r.n ~= n or type(r.t) ~= 'table' then
        r = {n = n, t = {}}
        p[s + 1] = r
    end
    return r
end

function was_picked(r, idx)
    for _, i in ipairs(r and r.t or {}) do if i == idx then return true end end
    return false
end

-- The candidates this plot has not had this season; none once it has changed
-- PICKS_MAX times.
function fresh(r, cands)
    local out = {}
    if #(r and r.t or {}) > PICKS_MAX then return out end
    for _, c in ipairs(cands) do if not was_picked(r, c.idx) then table.insert(out, c) end end
    return out
end

-- Is the crop that fits the slot still the right one? A later season's is
-- judged when it comes. This season's: seeds in store, or the plot is sown (or
-- can't be read), or nothing else is left to try.
function crop_stands(is_now, seeds, b, others)
    return not is_now or seeds > 0 or others == 0 or sown(b) ~= false
end

---------------------------------------------------------------------------
-- The hands
---------------------------------------------------------------------------

local function store_job(j)
    local name = df.job_type[j.job_type]
    return type(name) == 'string' and (name:find('^Store') ~= nil or name == 'DumpItem') and name or nil
end

-- what the unit carries for the job (never a unit, never something on the ground)
local function carried(u, j)
    for _, ref in ipairs(j.items) do
        local it = ref.item
        if it then
            local h = dfhack.items.getHolderUnit(it)
            if h and h.id == u.id then return it end
        end
    end
    return nil
end

-- the burrows he is held in, by name (for the log)
local function held_in(u)
    local out = {}
    pcall(function()
        for _, id in ipairs(u.burrows) do
            local b = df.burrow.find(id)
            table.insert(out, b and b.name or tostring(id))
        end
    end)
    return out
end

-- Is he kept to a burrow, his own or the alarm's? Can't be read: no.
local function confined(u)
    local ok, yes = pcall(function()
        return #u.burrows > 0 or df.global.plotinfo.alerts.civ_alert_idx ~= 0
    end)
    return ok and yes == true
end

-- One look: who stands on the same tile with the same item in his hands and a
-- NEW store job each time. A hauler on his way keeps his job and moves.
function look_hands(dry)
    local S, now = state(), now_tick()
    local out = {ok = true, dry_run = dry or nil, stuck = 0, freed = {}}
    local seen = {}
    for _, u in ipairs(U.citizens(false, true)) do
        local j = u.job.current_job
        local name = j and store_job(j)
        local it = name and confined(u) and carried(u, j) or nil
        if it then
            local h = S.hits[u.id]
            local same = h and h.item == it.id and h.x == u.pos.x and h.y == u.pos.y and h.z == u.pos.z
                and now - h.at >= 0 and now - h.at <= HIT_TICKS
            if not same then
                h = {item = it.id, x = u.pos.x, y = u.pos.y, z = u.pos.z, n = 1, job = j.id, at = now,
                     freed = h and h.freed or nil}
            elseif h.job ~= j.id then
                h.n, h.job, h.at = h.n + 1, j.id, now
            end
            local again = h.freed and now - h.freed >= 0 and now - h.freed <= AFTER_TICKS
            local need = again and 2 or HITS
            if h.n >= need then
                out.stuck = out.stuck + 1
                local rec = {id = u.id, name = U.name_of(u), job = name, item = it.id, burrows = held_in(u),
                             x = u.pos.x, y = u.pos.y, z = u.pos.z, tick = now}
                if not dry then
                    dfhack.job.removeJob(j)
                    if dfhack.items.moveToGround(it, xyz2pos(u.pos.x, u.pos.y, u.pos.z)) then
                        S.freed = S.freed + 1
                        h.freed, h.n = now, 0
                        table.insert(S.last, 1, rec)
                        while #S.last > 8 do table.remove(S.last) end
                        table.insert(out.freed, rec)
                    else
                        S.refused = (S.refused or 0) + 1
                        h.n = 0
                    end
                else
                    table.insert(out.freed, rec)
                end
            end
            if not dry then S.hits[u.id] = h end
        end
        seen[u.id] = true
    end
    for id, h in pairs(S.hits) do
        if not seen[id] or now - h.at > AFTER_TICKS or now < h.at then S.hits[id] = nil end
    end
    return out
end

---------------------------------------------------------------------------
-- The brewing
---------------------------------------------------------------------------

function stills()
    local out = {}
    for _, b in ipairs(df.global.world.buildings.all) do
        if b:getType() == df.building_type.Workshop and b.type == df.workshop_type.Still
                and b:getBuildStage() >= b:getMaxBuildStage() then
            table.insert(out, b)
        end
    end
    return out
end

local function brew_job(j)
    return df.job_type[j.job_type] == 'CustomReaction' and tostring(j.reaction_name):find('^BREW_DRINK') ~= nil
end

local function shelter() return reqscript('ai-mood-help').shelter_burrow() end

local function inside(b, x, y, z)
    return dfhack.burrows.isAssignedTile(b, xyz2pos(x, y, z)) == true
end

-- the still's own tiles and one round it, and where its plants, barrels and pots lie
local function still_spots(b)
    local out, seen = {}, {}
    -- never a tile under the open sky (the shelter's own rule): the evil weather's
    -- keep-in uses this burrow too, and plants just gathered lie on the grass
    local function add(x, y, z)
        local k = x .. ',' .. y .. ',' .. z
        if not seen[k] and #out < SPOTS_MAX then
            seen[k] = true
            local ok, d = pcall(dfhack.maps.getTileFlags, xyz2pos(x, y, z))
            if not ok or not d or d.outside ~= false then return end
            table.insert(out, {x = x, y = y, z = z})
        end
    end
    for x = b.x1 - 1, b.x2 + 1 do for y = b.y1 - 1, b.y2 + 1 do add(x, y, b.z) end end
    for _, kind in ipairs({'PLANT', 'PLANT_GROWTH', 'BARREL', 'TOOL'}) do
        for _, it in ipairs(df.global.world.items.other[kind]) do
            if #out >= SPOTS_MAX then break end
            if not it.flags.forbid and (kind ~= 'TOOL' or (it.subtype and it.subtype.id == 'ITEM_TOOL_LARGE_POT')) then
                local x, y, z = dfhack.items.getPosition(it)
                if x and math.abs(z - b.z) <= 1 and math.abs(x - b.centerx) <= SPOT_REACH
                        and math.abs(y - b.centery) <= SPOT_REACH then
                    add(x, y, z)
                end
            end
        end
    end
    return out
end

-- When the shelter was last drawn afresh (ai-society SHELTER_DRAWN_KEY).
local function drawn_at()
    local d = U.site_get('ai-overseer/shelter-drawn', {})
    return type(d) == 'table' and tonumber(d.tick) or 0
end

-- A shelter drawn afresh since cleared every tile added here; what of them it
-- holds now it chose itself, and is no longer this file's to take out.
local function forget_redrawn(S)
    if #S.tiles == 0 then return end
    local at, left = drawn_at(), {}
    for _, t in ipairs(S.tiles) do
        if t.d == nil or t.d == at then table.insert(left, t) end
    end
    if #left < #S.tiles then
        S.tiles = left
        U.site_put(TILE_KEY, left)
    end
end

-- Where the dangers stand, or nil when the units can't be read
-- (ai-util danger_spots says {} then, which would pass for no danger).
local function dangers()
    local ok = pcall(function() return #U.units_active() end)
    if not ok then return nil end
    local okd, spots = pcall(U.danger_spots)
    return okd and type(spots) == 'table' and spots or nil
end

local function any_near(spots, tiles)
    if not spots then return true end
    for _, t in ipairs(tiles) do
        if U.near_danger(spots, t.x, t.y, t.z, DANGER_REACH) ~= false then return true end
    end
    return false
end

-- The brew jobs waiting at the stills go first (DF's "do now"), and with
-- a.shelter the stills left out of the shelter are put in it, no danger near.
function brew_now(a)
    local dry = a.dry_run == true
    local S = state()
    local out = {ok = true, dry_run = dry or nil, stills = 0, first = 0, already = 0, tiles = 0, near_danger = 0}
    local b = a.shelter == true and shelter() or nil
    local spots = b and dangers() or nil
    if b and not dry then forget_redrawn(S) end
    local brews = {}
    for _, w in ipairs(stills()) do
        out.stills = out.stills + 1
        for _, j in ipairs(w.jobs) do
            if brew_job(j) then table.insert(brews, j) end
        end
        if b and not inside(b, w.centerx, w.centery, w.z) then
            local tiles, add, have = still_spots(w), {}, {}
            if any_near(spots, tiles) then            -- every tile, not the still's middle alone
                out.near_danger = out.near_danger + 1
            else
                for _, t in ipairs(S.tiles) do have[t.b .. ',' .. t.x .. ',' .. t.y .. ',' .. t.z] = true end
                for _, t in ipairs(tiles) do
                    if not inside(b, t.x, t.y, t.z) then
                        table.insert(add, t)
                        if not dry and not have[b.id .. ',' .. t.x .. ',' .. t.y .. ',' .. t.z] then
                            table.insert(S.tiles, {b = b.id, x = t.x, y = t.y, z = t.z, d = drawn_at()})
                        end
                    end
                end
                -- the list saved first: a tile put in is always known, and taken out again
                if #add > 0 and not dry and not U.site_put(TILE_KEY, S.tiles) then
                    out.save_failed = true
                    add = {}
                end
                out.tiles = out.tiles + #add
                for _, t in ipairs(dry and {} or add) do
                    dfhack.burrows.setAssignedTile(b, xyz2pos(t.x, t.y, t.z), true)
                end
            end
        end
    end
    if out.stills == 0 then return {ok = false, rejected = true, error = 'the fort has no still'} end
    local r = reqscript('ai-feat-donow').want('water', brews, {dry = dry})     -- (0.109) not all ten at once
    out.first, out.already, out.waiting = r.first, r.already, r.waiting > 0 and r.waiting or nil
    if out.first + r.waiting == 0 and out.tiles == 0 then
        out.ok, out.rejected = false, true
        out.error = out.near_danger > 0 and 'a danger is near the still' or 'nothing to hurry: no brew job waits at a still'
    end
    return out
end

-- A danger come near the tiles put in the shelter for the stills: out again.
local function watch_tiles()
    local S = state()
    forget_redrawn(S)
    if #S.tiles == 0 then return end
    if not any_near(dangers(), S.tiles) then return end
    local left = {}
    for _, t in ipairs(S.tiles) do
        local b = df.burrow.find(t.b)
        if b then pcall(dfhack.burrows.setAssignedTile, b, xyz2pos(t.x, t.y, t.z), false) end
        if b and inside(b, t.x, t.y, t.z) then table.insert(left, t) end      -- tried again at the next look
    end
    S.taken_back = (S.taken_back or 0) + #S.tiles - #left
    S.tiles = left
    U.site_put(TILE_KEY, left)
end

function report()
    local S = state()
    local out = {freed = S.freed, refused = S.refused, last = S.last, watching = S.timer ~= nil, error = S.error,
                 shelter_tiles = #S.tiles, taken_back = S.taken_back, stills = 0, brew_jobs = 0, brew_waiting = 0}
    local b = shelter()
    local okh, held = pcall(function() return reqscript('ai-feat-donow').held() end)
    held = okh and held or {}                   -- (0.109) asked for, and waiting its turn
    for _, w in ipairs(stills()) do
        out.stills = out.stills + 1
        if b and not inside(b, w.centerx, w.centery, w.z) then out.stills_outside = (out.stills_outside or 0) + 1 end
        for _, j in ipairs(w.jobs) do
            if brew_job(j) then
                out.brew_jobs = out.brew_jobs + 1
                if not dfhack.job.getWorker(j) then
                    out.brew_waiting = out.brew_waiting + 1
                    if not j.flags.do_now and not held[tostring(j.id)] then out.brew_not_first = (out.brew_not_first or 0) + 1 end
                end
            end
        end
    end
    return out
end

-- What a kitchen ban would still do now: the kinds in store no ban of the AI's
-- holds, and the units of worthier food left for the cooks (kitchen_cheap lets
-- its ban go when they run short). The brain asks for a ban only on these.
function kitchen_report()
    local B = reqscript('ai-bridge')
    local holds = B.kitchen_holds_load(true)
    local held = {}
    for _, h in pairs(holds) do held[h.t .. ':' .. h.s .. ':' .. h.mt .. ':' .. h.mi] = true end
    local keys, kept = B.cheap_cook_kinds(3)
    local out = {cheap_new = 0, cheap_kept = kept, drinks_new = 0}
    for _, k in ipairs(keys) do
        if not held[k.t .. ':' .. k.s .. ':' .. k.mt .. ':' .. k.mi] then out.cheap_new = out.cheap_new + 1 end
    end
    for _, it in ipairs(df.global.world.items.other.DRINK) do
        local k = df.item_type.DRINK .. ':-1:' .. it.mat_type .. ':' .. it.mat_index
        if not held[k] then held[k] = true; out.drinks_new = out.drinks_new + 1 end
    end
    return out
end

---------------------------------------------------------------------------

local function halted()              -- can't be read: taken as halted
    local ok, yes = pcall(function() return reqscript('ai-status').is_halted() end)
    return not ok or yes ~= false
end

local function look(gen)
    local S = state()
    if S.gen ~= gen or not dfhack.isMapLoaded() then return end       -- a newer load, or unloaded
    local ok, err = pcall(function()
        watch_tiles()                                  -- only ever safer: while halted too
        if S.off ~= true and not halted() then look_hands(false) end
    end)
    S.error = not ok and tostring(err):sub(1, 160) or nil
    S.timer = dfhack.timeout(LOOK_TICKS, 'ticks', function() look(gen) end)
end

function start()
    local S = state()
    if S.timer then pcall(dfhack.timeout_active, S.timer, nil) end
    S.gen = S.gen + 1
    S.hits, S.tiles = {}, U.site_get(TILE_KEY, {})
    pcall(function() S.off = reqscript('ai-builder').farm_crops_data().hands_off == true end)
    look(S.gen)
end

function stop()
    local S = state()
    S.gen = S.gen + 1
    if S.timer then pcall(dfhack.timeout_active, S.timer, nil); S.timer = nil end
end

-- {on = bool}: the crops settled once a season and the hands' watch, on or off
-- (the brain's farms_on), kept in the save.
function mode(a)
    if type(a.on) ~= 'boolean' then return {ok = false, rejected = true, error = 'farms_mode needs on = true or false'} end
    if a.dry_run == true then return {ok = true, dry_run = true, on = a.on} end
    local B = reqscript('ai-builder')
    local d = B.farm_crops_data()
    d.settle, d.hands_off = a.on, not a.on
    U.site_put(B.FARM_CROPS_KEY, d)
    state().off = not a.on
    return {ok = true, on = a.on}
end

FEATURE = {
    name = 'farms',
    actions = {farms_brew_now = brew_now, farms_mode = mode,
               farms_free_hands = function(a) return look_hands(a.dry_run == true) end},
    dry_ok = {'farms_brew_now', 'farms_mode', 'farms_free_hands'},
    sections = {farms_watch = function() return report() end, farms_kitchen = function() return kitchen_report() end},
    pulse = {'farms_watch'},
    on_load = start,
    on_unload = stop,
}
