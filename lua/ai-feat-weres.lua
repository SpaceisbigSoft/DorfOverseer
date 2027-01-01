--@ module = true
PART_VERSION = '0.110.0'
-- ai-feat-weres: werebeasts held by rock, by the game's own clock (0.106 weres).
--
-- F, 5 Dec 1012-1013: one bite, 13 dead: the jail's door did not hold, and the
-- squads sent at each beast were bitten in turn. The danger lasts about two of
-- the brain's cycles, so it is run here, inside the game, every WATCH_TICKS.
--
-- The moon is a formula: phase = floor(cur_year_tick * 364 / 403200) % 28 (13
-- moons of 28 phases a year; checked against 124 season reports of 5 Dec and
-- the 13 changes and arrivals logged). A cursed dwarf changes in phase 27 or
-- 0. DANGER is phase 26 to 1, about 3.7 days.
--
-- The vault: a 1-tile room R in solid rock, two tiles off a corridor, its
-- doorway D closed by a constructed wall. No door, bridge, lever or mechanism:
-- nothing a beast breaks (it takes buildings, not walls). The way in and out is one DFHack
-- units.teleport between R and the corridor tile F (`out`), the call moon_cell
-- has used since 0.105.115, with its rules: the old job and path dropped
-- first, never a dwarf in beast form, in a fight, caged or chained.
--
--   dig   R and D designated (ai-werecells side_site finds the rock)
--   wall  both dug: a wall ordered on D; whoever built it from inside is put out
--   ready walled, rock all round, a roof above, DF's walk map apart from F
--
-- NEVER SEALED IN is the owner's rule; this is his one exception (at most
-- about 6 days, over the full moon, a mother together with her baby). So:
--   * out as soon as the danger is over (phase 2), and on STAY_MAX ticks whatever
--     the moon says. Nothing else lets anyone out: not a curse that no longer
--     reads, not the rule turned off, not a moon that can't be read;
--   * a move out that fails: the wall is marked for removal at once, and the
--     move is tried again every beat until one of the two has worked;
--   * a map loaded again: everyone inside is checked against the save's own
--     record on the first beat; one not on record, or outside the danger, is let out;
--   * the watcher failing FAIL_MAX beats in a row: the same two let-outs, from the save's record alone;
--   * the let-outs run while the AI is halted; nobody is put in then.
-- One in beast form is let out by nothing (he is no danger to himself).
--
-- (0.107.1) One gone berserk goes into a ready vault too (mad_look, ai-feat-safety's
-- beat) and stays, fed (`mad` on the record): never killed.
--
-- (0.115) One vampire known: a cell more (ai-lurkers cells_for), dug first; he is moved in by to_walls and stays for good
-- (`mad = 'vampire'` on the record; ai-lurkers `walled` alone says when not). weres_watch{walls = false}: none of it.
--
-- No vault ready: ai-threats' moon_cell takes the rest (a drawbridge cell,
-- else a room with a door), called from here every beat, not once a day.
--
-- Also here: the lock of every door a moon cell holds, read each beat
-- (lock_watch); whoever a werebeast wounded (`suspects`).
--
-- State: site data 'ai-overseer/were-vault' = {want, vaults = {key = rec},
-- inside = {uid = {key, tick, baby}}}; ai-threats' record of cells gets the
-- same dwarf as kind 'vault', so the thirst, killer and squad rules know him held.
-- Tests replace the functions of GAME and the clock.

STATE_KEY = 'ai-overseer/were-vault'
WATCH_KEY = 'ai_weres_watch'
YEAR, PHASES = 403200, 28
IN_FROM, OUT_FROM = 26, 2          -- the danger: phase 26, 27, 0, 1
WATCH_TICKS = 100
BUILD_EVERY = 3                    -- beats between two looks at the digging and the walls
STAY_MAX = 7200                    -- 6 days
FAIL_MAX = 5
REDIG_TICKS, REWALL_TICKS = 1200, 300
DIG_GIVE_UP = 60 * 1200            -- a site not dug in 60 days: another one
DIG_LATE = 2 * 1200                -- someone cursed and a site still not dug: no longer counted on, another begun
VAULT_MAX = 16
SUSPECT_TICKS = 32000              -- one moon and a bit
FEED_THIRST, FEED_HUNGER = 25000, 40000
PEN_QUIET, PEN_MAX = 600, 2        -- (0.110) the insane out this long after the last beast was seen; vaults dug for them
LOG_KEEP, LOG_SHOWN = 60, 15
OPEN_ABOVE = {EMPTY = true, RAMP_TOP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}

local function W() return reqscript('ai-werecells') end
local function T() return reqscript('ai-threats') end
local function U() return reqscript('ai-util') end

local function is(f, u)
    if type(f) ~= 'function' then return false end
    local ok, v = pcall(f, u)
    return ok and v and true or false
end

-- --- what is asked of the game (tests replace these) --------------------------------
GAME = GAME or {}
GAME.tick = function() return df.global.cur_year * YEAR + df.global.cur_year_tick end
GAME.mad = function() return W().mad_own() end
GAME.still_mad = function(u)
    if u.mood == df.mood_type.Berserk then return true end
    local ok, v = pcall(function() return reqscript('ai-lurkers').walled(u) end)
    if ok then return v == true end
end   -- (0.112) a vampire stays too (nil: not read)
GAME.vampires = function(d) return reqscript('ai-lurkers').cells_for(d) end                -- (0.115) those with no wall yet
GAME.fed_held = function() return reqscript('ai-killers').fed_held() end                     -- (0.115) the killers' cells
GAME.to_walls = function(t) return reqscript('ai-killers').to_walls(t) end
GAME.lost_record = function(u, key)                            -- a vampire on the killers' record in this very cell
    local c, L = reqscript('ai-killers').state().cells[tostring(u.id)], reqscript('ai-lurkers')
    return type(c) == 'table' and c.kind == 'vault' and c.zone == key and L.walled(u) == true and not L.hungered(u.id)
end
-- (0.110) the melancholy, raving and catatonic; the berserk are mad_look's
GAME.insane = function()
    local out = {}
    for _, r in ipairs(reqscript('ai-insane').insane_units(false)) do if r.kind ~= 'berserk' then table.insert(out, r.u) end end
    return out
end
GAME.outside = function(u) return dfhack.maps.getTileFlags(u.pos.x, u.pos.y, u.pos.z).outside == true end
GAME.calm = function(u) return reqscript('makeown').remove_from_conflict(u) end
GAME.year_tick = function() return df.global.cur_year_tick end
GAME.reported_phase = function() return df.global.world.world_data.moon_phase end
GAME.halted = function() return reqscript('ai-status').is_halted() == true end
GAME.allowed = function() return reqscript('ai-overseer-settings').load_settings().moon_cells ~= false end
GAME.citizens = function() return U().citizens(false, true) end
GAME.find = function(id) return df.unit.find(id) end
GAME.shape = function(x, y, z) return (W().shape_at(x, y, z)) end
GAME.group = function(x, y, z) return W().walk_group(x, y, z) end
GAME.teleport = function(u, p) return dfhack.units.teleport(u, xyz2pos(p.x, p.y, p.z)) end
GAME.dig = function(cells, z) return W().dig(cells, z) end
GAME.order_wall = function(p)
    local B = reqscript('ai-builder')
    return B.stat(B.quickfort_apply('build', {{x = p.x, y = p.y, text = 'Cw'}}, p.z, 0, 0), 'build_designated') >= 1
end
GAME.others_wait = function(n) return W().others_wait(n) end
GAME.renew = function(v) return W().renew_dig(v) end
GAME.hurry = function(...) return W().hurry(...) end
GAME.building = function(p) return dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z)) end
GAME.remove_wall = function(p) return dfhack.constructions.designateRemove(xyz2pos(p.x, p.y, p.z)) end
GAME.occupied = function(p) return W().occupied(p) end
-- (0.106.2) f(x, y, z): in the strip by an open entrance, out of the alarm's shelter? nil: can't be told
GAME.margin = function()
    local S = reqscript('ai-society')
    local open = S.open_entrances()
    return function(x, y, z) return S.shelter_near_entrance(open, x, y, z) and true or false end
end
-- the cells' tiles into the shelter now, if the alarm is up on it
GAME.to_shelter = function() return reqscript('ai-society').were_cells_to_shelter() end
GAME.anchors = function()
    local out, data = {}, W().projects()
    for _, p in ipairs(type(data) == 'table' and data.list or {}) do
        local a = type(p) == 'table' and (p.anchor or p.stair) or nil
        if a and tonumber(a.x) and tonumber(a.y) and tonumber(p.z) and p.phase == 'done' then
            table.insert(out, {x = tonumber(a.x), y = tonumber(a.y), z = tonumber(p.z)})
        end
    end
    return out
end

-- --- the moon -------------------------------------------------------------------------
function moon_phase(year_tick)
    local t = tonumber(year_tick)
    if not t or t < 0 then return nil end
    return math.floor(t * 364 / YEAR) % PHASES
end

-- The phase now and where it is from: the formula; DF's own number when the two
-- are more than a phase apart (the formula wrong for this world); nil: unread.
function phase_now()
    local okt, yt = pcall(GAME.year_tick)
    local f = okt and moon_phase(yt) or nil
    local okr, r = pcall(GAME.reported_phase)
    r = okr and tonumber(r) or nil
    if f and r then
        local d = (f - r) % PHASES
        if d > 1 and d < PHASES - 1 then return r, 'reported' end
    end
    if f then return f, 'formula' end
    return r, r and 'reported' or 'unread'
end

-- true in the danger, false outside it, nil when the moon can't be read
function danger(p)
    if p == nil then return nil end
    return p >= IN_FROM or p < OUT_FROM
end

-- --- state ----------------------------------------------------------------------------
function load_state()
    local d = U().site_get(STATE_KEY, {})
    for _, k in ipairs({'vaults', 'inside', 'suspects', 'rested', 'bridges'}) do d[k] = type(d[k]) == 'table' and d[k] or {} end
    d.want = tonumber(d.want) or 0
    return d
end

function save_state(d) return U().site_put(STATE_KEY, d) end

local function fresh()
    return {on = true, beats = 0, fails = 0, log = {}, locks = {}, waiting = {},
            counts = {put_in = 0, let_out = 0, wall_down = 0, refused = 0, lock_lost = 0, relocked = 0, fallback = 0, errors = 0}}
end

-- the watcher's own memory: outside this module's environment, so a module
-- read again finds the running timer (one timer only)
function watch()
    local S = rawget(_G, WATCH_KEY)
    if type(S) ~= 'table' then
        S = fresh()
        rawset(_G, WATCH_KEY, S)
    end
    return S
end

local function say(what, text)
    local S = watch()
    local okt, t = pcall(GAME.tick)
    local last = S.log[#S.log]
    if last and last.what == what and last.text == text then
        last.n, last.last = (last.n or 1) + 1, okt and t or nil
        return
    end
    table.insert(S.log, {tick = okt and t or nil, phase = (phase_now()), what = what, text = text})
    while #S.log > LOG_KEEP do table.remove(S.log, 1) end
end

local function unit_name(u)
    local ok, n = pcall(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end)
    if not ok then ok, n = pcall(function() return dfhack.units.getReadableName(u) end) end
    return ok and tostring(n) or ('unit ' .. tostring(u and u.id))
end

-- --- who ------------------------------------------------------------------------------
function changed(u)
    local ok, yes = pcall(function() return u.enemy.normal_race ~= -1 and u.enemy.normal_race ~= u.race end)
    return ok and yes or false
end

function cursed(u)
    if T().were_cursed(u) then return true end
    return is(dfhack.units.isNightCreature, u) and not is(dfhack.units.isBloodsucker, u)
end

local function fighting(u)
    local ok, id = pcall(function() return u.opponent.unit_id end)
    return ok and type(id) == 'number' and id ~= -1
end

-- the mother's own babies (a carried one moves with her)
function babies_of(uid, list)
    local out = {}
    for _, b in ipairs(list or {}) do
        if is(dfhack.units.isBaby, b) then
            local ok, m = pcall(function() return b.relationship_ids.Mother end)
            if ok and m == uid then table.insert(out, b) end
        end
    end
    return out
end

function tile_no(p) return (p.z * 4096 + p.y) * 4096 + p.x end
local function at(u, p) return u.pos.x == p.x and u.pos.y == p.y and u.pos.z == p.z end

-- --- the vault ------------------------------------------------------------------------
function key_of(v) return ('vault:%d,%d,%d'):format(v.x, v.y, v.z) end

function zone(key, d)
    local v = (d or load_state()).vaults[key]
    return v and {id = key, x1 = v.x, y1 = v.y, x2 = v.x, y2 = v.y, z = v.z, side = true, vault = true} or nil
end

-- Shut on every side now? true; false and why; nil: unread.
function shut(v)
    for y = v.y - 1, v.y + 1 do
        for x = v.x - 1, v.x + 1 do
            local s = GAME.shape(x, y, v.z)
            if s == nil then return nil, 'the tiles could not be read' end
            local own = x == v.x and y == v.y
            if own and s ~= 'FLOOR' then return false, 'its own tile is ' .. s .. ', not floor' end
            if not own and s ~= 'WALL' then return false, ('its side %d,%d is %s, not wall'):format(x, y, s) end
        end
    end
    local up = GAME.shape(v.x, v.y, v.z + 1)
    if up == nil then return nil, 'the tile above could not be read' end
    if OPEN_ABOVE[up] then return false, 'open above (' .. up .. ')' end
    local a, b = GAME.group(v.x, v.y, v.z), GAME.group(v.out.x, v.out.y, v.out.z)
    if not a or not b then return nil, 'DF\'s walk map could not be read' end
    if a == b then return false, 'DF still walks from it to the corridor' end
    return true
end

-- a vault by its key, shut now
function key_shut(key)
    local v = load_state().vaults[key]
    return v ~= nil and shut(v) == true
end

local function user_of(d, key)
    for uid, r in pairs(d.inside) do if r.key == key then return uid end end
end

-- in a vault now: on record, on its tile, the vault shut; nil: unread
function held_now(uid, u)
    local ok, yes = pcall(function()
        local d = load_state()
        local r = d.inside[tostring(uid)]
        local v = r and d.vaults[r.key]
        u = u or GAME.find(tonumber(uid))
        if not (v and u and at(u, v)) then return false end
        return (shut(v))
    end)
    if ok then return yes end
end
function holds(uid, u) return held_now(uid, u) == true end

-- (0.106.3) Who is kept in a cell now: {unit id = true}; a mother's baby too: no
-- stranded_citizens of ai-gates'. One past the time limit, or whose wall is
-- coming down, is not listed: whatever else can free them may.
function kept_ids()
    local out = {}
    local t = GAME.tick()
    local function due(tick) return not tonumber(tick) or t - tick >= STAY_MAX + 1200 or t < tick end
    local d = load_state()
    for uid, r in pairs(d.inside) do
        local v = d.vaults[r.key]
        if v and v.phase ~= 'open' and (r.mad or not due(r.tick)) then
            for _, id in ipairs({tonumber(uid), table.unpack(type(r.babies) == 'table' and r.babies or {})}) do
                local u = GAME.find(id)
                if u and at(u, v) then out[id] = true end
            end
        end
    end
    for uid, c in pairs(T().load_state().cells) do           -- a drawbridge cell or a locked room
        local u = type(c) == 'table' and c.kind ~= 'vault' and c.locked and not due(c.tick) and GAME.find(tonumber(uid))
        if u and T().cell_has(c, u) == true then out[u.id] = true end
    end
    return out
end

-- where one is let out: F, else a free floor tile near it
function way_out_tile(v)
    local function good(x, y)
        return GAME.shape(x, y, v.z) == 'FLOOR' and GAME.group(x, y, v.z) ~= nil
    end
    if good(v.out.x, v.out.y) then return v.out end
    for r = 1, 3 do
        for dy = -r, r do
            for dx = -r, r do
                local x, y = v.out.x + dx, v.out.y + dy
                if not (x == v.x and y == v.y) and not (x == v.door.x and y == v.door.y) and good(x, y) then
                    return {x = x, y = y, z = v.z}
                end
            end
        end
    end
end

-- The wall marked for removal. true when on its way down or gone.
function wall_down(v, why)
    local t = GAME.tick()
    local s = GAME.shape(v.door.x, v.door.y, v.z)
    if s == 'FLOOR' then
        local b = GAME.building(v.door)
        if b then pcall(dfhack.buildings.deconstruct, b) end
        v.phase, v.opened = 'open', t
        return true
    end
    if v.removing and t - v.removing < REWALL_TICKS then return true end      -- asked; the job is on its way
    local ok, done = pcall(GAME.remove_wall, v.door)
    if ok and done then
        if not v.removing then
            watch().counts.wall_down = watch().counts.wall_down + 1
            say('wall_down', key_of(v) .. ': ' .. tostring(why))
        end
        v.phase, v.removing = 'open', t
        return true
    end
    say('wall_refused', key_of(v) .. ': the wall would not be marked for removal (' .. tostring(done):sub(1, 60) .. ')')
    v.phase = 'open'
    return false
end

-- Verify the exact native drop inside the vault control call. The old job pointer may be freed.
local function haul_released(u, id)
    local current = u.job.current_job
    if current and current.id == id then return nil end
    local node = df.global.world.jobs.list.next
    while node do
        local j = node.item
        if j and j.id == id then
            local worker = dfhack.job.getWorker(j)
            return (not worker or worker.id ~= u.id) and 'released' or nil
        end
        node = node.next
    end
    return 'cancelled'
end

-- the unit teleported, its job and path dropped, looked at again
local function move(u, p, keep_job, admitting)
    local probe
    if not keep_job then
        local watching = admitting and watch().probe_haul
        if watching and watching.unit == u.id and not watching.receipt then
            local read, matches = pcall(function()
                local j = u.job.current_job
                if not j or j.id ~= watching.job or df.job_type.attrs[j.job_type].type ~= df.job_type_class.Hauling then return false end
                local worker = dfhack.job.getWorker(j)
                return worker and worker.id == u.id
            end)
            if read and matches then probe = watching end
        end
        local ok, dropped = pcall(function() return U().drop_job(u, true) end)
        if probe and ok and dropped == true then
            local read, release = pcall(haul_released, u, probe.job)
            if read and release then probe.receipt = {job = probe.job, unit = u.id, release = release} end
        end
    end
    local ok, done = pcall(GAME.teleport, u, p)
    if not ok or done == false then return false, 'the move was refused: ' .. tostring(done):sub(1, 60) end
    pcall(function() T().drop_path(u) end)
    if not at(u, p) then return false, 'the move left them where they were' end
    if probe and probe.receipt then
        local receipt = probe.receipt
        local read, phase, tick = pcall(function() return phase_now(), GAME.tick() end)
        if read then
            receipt.arrived, receipt.phase, receipt.tick = {x = p.x, y = p.y, z = p.z}, phase, tick
        else
            receipt.unread = true
        end
    end
    return true
end

-- hunger and thirst far on: set back, as the insane guard does
local function feed(u)
    local fed
    pcall(function()
        if u.counters2.thirst_timer >= FEED_THIRST then u.counters2.thirst_timer = 0; fed = true end
        if u.counters2.hunger_timer >= FEED_HUNGER then u.counters2.hunger_timer = 0; fed = true end
    end)
    if fed then say('fed', unit_name(u) .. ': fed and watered for the stay') end
end

-- the cell record the other rules read (ai-threats d.cells), set or dropped
local function mirror(uid, key, t, u, d)
    local ok, err = pcall(function()
        local th = T()
        local td = th.load_state()
        local old = td.cells[uid]
        if key then
            if type(old) == 'table' and old.kind ~= 'vault' and type(th.undo_cell) == 'function' then
                -- a bridge that can't come down now (someone on it): kept, tried again (lower_bridges)
                if th.undo_cell(uid, old, u) == false and d then d.bridges[tostring(old.zone)] = t end
            end
            td.cells[uid] = {zone = key, kind = 'vault', tick = t, doors = {}, locked = true}
        elseif type(old) == 'table' and old.kind == 'vault' then
            td.cells[uid] = nil
        else
            return
        end
        U().site_put(th.STATE_KEY, td)
    end)
    if not ok then say('record', 'the cells\' record could not be written: ' .. tostring(err):sub(1, 100)) end
end

-- the bridges of cells left for a vault, down once nobody is near
local function lower_bridges(d)
    for zone in pairs(d.bridges) do
        local used = false
        for _, c in pairs(T().load_state().cells) do used = used or type(c) == 'table' and c.zone == zone end
        local wc = not used and W().find(zone) or nil
        if not wc then
            d.bridges[zone] = nil                                   -- another's cell now, or gone
        else
            local ok, how = W().set_raised(wc, false, false)
            if ok and how ~= 'lowering' then d.bridges[zone] = nil end
        end
    end
end

-- why this cursed dwarf can't be moved in now, or nil
function not_now(u)
    if changed(u) then return 'in beast form' end
    if fighting(u) then return 'in a fight' end
    local okc, held = pcall(function() return u.flags1.caged or u.flags1.chained end)
    if okc and held then return 'caged or chained' end
    return nil
end

local function nearest_ready(d, u)
    local best, bd
    for key, v in pairs(d.vaults) do
        if v.phase == 'ready' and not user_of(d, key) then
            local ok, why = shut(v)
            if ok and not GAME.occupied(v) then
                local dd = math.abs(v.x - u.pos.x) + math.abs(v.y - u.pos.y) + 3 * math.abs(v.z - u.pos.z)
                if not bd or dd < bd then best, bd = key, dd end
            elseif ok == false then
                v.phase, v.why = 'wall', why       -- no longer shut: looked at by build()
            end
        end
    end
    return best
end

-- One cursed dwarf into the nearest ready vault, with her baby: true, or nil and why.
function put_in(d, uid, u, list, t)
    local why = not_now(u)
    if why then return nil, why end
    -- out on the time limit: not walled in again for as long (the limit is a real one)
    local rest = tonumber(d.rested[uid])
    if rest and t >= rest and t - rest < STAY_MAX then return nil, 'out on the time limit a short while ago' end
    d.rested[uid] = nil
    local key = nearest_ready(d, u)
    if not key then return nil, 'no vault ready' end
    return enter(d, uid, u, key, list, t)
end

-- the berserk: {id = true or why not}
function mad_look()
    local out, list = {}, GAME.mad()
    if #list == 0 then return out end
    local okh, halted = pcall(GAME.halted)
    local oka, allowed = pcall(GAME.allowed)
    local t, d = GAME.tick(), load_state()
    for _, u in ipairs(list) do
        local uid, why = tostring(u.id), nil
        local r = d.inside[uid]
        local v = r and d.vaults[r.key]
        local okc, bound = pcall(function() return u.flags1.caged or u.flags1.chained end)
        if v and at(u, v) and shut(v) ~= false then
            if not r.mad then                                           -- (a walled vampire gone berserk stays one)
                r.mad, r.babies, r.bring = true, {}, nil
                others_out(d, r.key, uid)                               -- (0.115: her baby is not left in with her)
                save_state(d)
            end
        elseif not okh or halted or not (oka and allowed) then why = 'halted or the cells off'
        elseif not okc or bound then why = 'caged or chained'
        else
            local key = nearest_ready(d, u)
            if key then
                pcall(GAME.calm, u)
                local ok, err = enter(d, uid, u, key, {}, t, true)
                why = not ok and err or nil
            else why = 'no vault ready' end
        end
        out[u.id] = why or true
    end
    return out
end

-- (0.110, 1.12) The insane kept in while a werebeast is loose: DF's insane heed no burrow, no alarm and no
-- order (B, winter of 254: a raving glassmaker outside was a werepanther's first kill, 670 ticks after it
-- came). Into a vault that no cursed one waits for, those outdoors and nearest to it first. Out again
-- PEN_QUIET ticks after the last beast was seen, or on the time limit.
function pen_insane(d, beasts, waiting, list, t)
    if #beasts == 0 then return end
    if d.no_pen then return end                 -- (told off: those in it are let out as if the beast had gone)
    for _, r in pairs(d.inside) do if r.pen then r.seen = t end end
    local spare = -#waiting
    for key, v in pairs(d.vaults) do if v.phase == 'ready' and not user_of(d, key) then spare = spare + 1 end end
    local rows = {}
    for _, u in ipairs(spare > 0 and GAME.insane() or {}) do
        local rest = tonumber(d.rested[tostring(u.id)])
        if not d.inside[tostring(u.id)] and not cursed(u) and not not_now(u) and not (rest and t >= rest and t - rest < STAY_MAX) then
            local near = math.huge
            for _, b in ipairs(beasts) do
                near = math.min(near, math.max(math.abs(b.x - u.pos.x), math.abs(b.y - u.pos.y)) + 3 * math.abs(b.z - u.pos.z))
            end
            local ok, out = pcall(GAME.outside, u)
            table.insert(rows, {u = u, near = near, out = ok and out == true})
        end
    end
    table.sort(rows, function(a, b)
        if a.out ~= b.out then return a.out end
        if a.near ~= b.near then return a.near < b.near end
        return a.u.id < b.u.id
    end)
    for _, r in ipairs(rows) do
        if spare <= 0 then break end
        local key = nearest_ready(d, r.u)
        if not key then break end
        if enter(d, tostring(r.u.id), r.u, key, list, t, nil, true) then spare = spare - 1 end
    end
end

function enter(d, uid, u, key, list, t, mad, pen)
    local v = d.vaults[key]
    -- the record first, and read back: it alone gets them out again if this watcher
    -- stops (ai-werecells vault_rescue). Not written: nobody goes in
    local rec = {key = key, tick = t, babies = {}, mad = mad, pen = pen, seen = pen and t or nil}
    local from = {x = u.pos.x, y = u.pos.y, z = u.pos.z}
    d.inside[uid] = rec
    local put = save_state(d)
    local back = put == true and load_state().inside[uid]
    if not (type(back) == 'table' and back.key == key and back.tick == t) then
        d.inside[uid] = nil
        say('no_record', unit_name(u) .. ': the vault\'s record could not be saved: not put in')
        return nil, 'the vault\'s record could not be saved'
    end
    pcall(function() if u.military.squad_id ~= -1 then dfhack.military.removeFromSquad(u.id) end end)
    feed(u)
    local ok, err = move(u, v, nil, true)
    if not ok then
        d.inside[uid] = nil
        save_state(d)
        watch().counts.refused = watch().counts.refused + 1
        say('refused_in', unit_name(u) .. ': ' .. tostring(err))
        return nil, err
    end
    for _, b in ipairs(babies_of(u.id, list)) do       -- (a carried one came along; one crawling beside her is brought)
        local near = b.pos.z == from.z and math.abs(b.pos.x - from.x) <= 1 and math.abs(b.pos.y - from.y) <= 1
        if at(b, v) or (near and move(b, v)) then
            table.insert(rec.babies, b.id)
        elseif near then
            rec.bring = rec.bring or {}                             -- (refused: tried again each beat, watch_inside)
            table.insert(rec.bring, b.id)
        end
    end
    for _, b in ipairs(mad and babies_of(u.id, GAME.citizens()) or {}) do
        local p = way_out_tile(v)
        if p and at(b, v) then move(b, p) end
    end
    mirror(uid, key, t, u, d)
    save_state(d)
    watch().counts.put_in = watch().counts.put_in + 1
    say('in', unit_name(u) .. (mad == 'vampire' and ', a vampire, for good' or mad and ', berserk' or pen and ', insane, a werebeast loose,' or '') .. ' into ' .. key .. (#rec.babies > 0 and ' with her baby' or ''))
    return true
end

-- Let out: moved to the corridor. The move refused: the wall comes down (true only when out).
function let_out(d, uid, why, t)
    local r = d.inside[uid]
    local v = r and d.vaults[r.key]
    if not v then d.inside[uid] = nil; mirror(uid, nil); return true end
    local u = GAME.find(tonumber(uid))
    local gone = not u or is(dfhack.units.isDead, u)
    local out, err = true, nil
    local p = way_out_tile(v)
    if not gone and at(u, v) then
        if p then out, err = move(u, p) else out, err = false, 'no corridor tile to stand on' end
    end
    for _, id in ipairs(type(r.babies) == 'table' and r.babies or {}) do
        local b = GAME.find(id)
        if b and not is(dfhack.units.isDead, b) and at(b, v) then
            local okb, eb = false, 'no corridor tile to stand on'
            if p then okb, eb = move(b, p) end
            if not okb then out, err = false, eb end
        end
    end
    if not out then
        watch().counts.refused = watch().counts.refused + 1
        say('refused_out', (u and unit_name(u) or uid) .. ': ' .. tostring(err) .. ': the wall comes down')
        wall_down(v, 'a move out was refused')
        return false
    end
    if gone then wall_down(v, 'the one inside is dead: opened for the burial') end
    d.inside[uid] = nil
    mirror(uid, nil)
    watch().counts.let_out = watch().counts.let_out + 1
    say('out', (u and unit_name(u) or ('unit ' .. uid)) .. ' out of ' .. r.key .. ': ' .. tostring(why))
    return true
end

-- Why one inside must come out now, or nil. An unread or full moon never lets
-- anyone out but on the time limit.
local function out_reason(r, u, p, t)
    if not u or is(dfhack.units.isDead, u) then return 'dead or gone' end
    if changed(u) then return nil end
    if r.out then return r.out end                       -- (0.115) let go of, the move refused then
    if r.mad then
        local ok, yes = pcall(GAME.still_mad, u)
        if ok and yes == nil and r.mad ~= 'vampire' then yes = false end   -- (0.118)
        return ok and yes == false and (r.mad == 'vampire' and 'no vampire any more, or he hungers' or 'no longer berserk') or nil
    end
    r.tick = tonumber(r.tick) or t
    if t < r.tick then r.tick = t end                    -- (a clock gone back: counted from now)
    if t - r.tick >= STAY_MAX then return 'the time limit' end
    if r.pen and not cursed(u) then
        local seen = tonumber(r.seen) or r.tick
        return (t < seen or t - seen >= PEN_QUIET) and 'no werebeast about any more' or nil
    end
    return danger(p) == false and 'the danger is over' or nil
end

-- Everyone inside: let out when due; an unshut vault said.
local function watch_inside(d, p, t)
    for uid, r in pairs(d.inside) do
        local u = GAME.find(tonumber(uid))
        local v = d.vaults[r.key]
        if r.mad == true and not d.no_walls then       -- (a vampire walled in by 0.112 to 0.114, on record as if berserk)
            local okv, vamp = pcall(GAME.lost_record, u, r.key)
            if okv and vamp then r.mad = 'vampire' end
        end
        -- (0.115) gone berserk and no vampire to DF any more (he hungers): kept as any berserk is, and fed
        if r.mad == 'vampire' and u and u.mood == df.mood_type.Berserk then
            local okv, vamp = pcall(function() return reqscript('ai-lurkers').walled(u) end)
            if okv and vamp == false then r.mad = true end
        end
        local why = out_reason(r, u, p, t)
        if why then
            if why == 'the time limit' then d.rested[uid] = t end
            let_out(d, uid, why, t)
        elseif not v or not at(u, v) then
            say(v and v.phase == 'open' and 'walked_out' or 'escaped',
                unit_name(u) .. ': on record in ' .. tostring(r.key) .. ', found outside it')
            d.inside[uid] = nil
            mirror(uid, nil)
        else
            if r.mad ~= 'vampire' then feed(u) end         -- (0.115: his hunger must show, he would never be let out)
            for i = #(r.bring or {}), 1, -1 do             -- her baby, refused before: never in with a beast
                local b = GAME.find(r.bring[i])
                if not b or is(dfhack.units.isDead, b) or not is(dfhack.units.isBaby, b) then
                    table.remove(r.bring, i)
                elseif not changed(u) and move(b, v) then
                    table.insert(r.babies, table.remove(r.bring, i))
                    say('in', unit_name(b) .. ' to the mother in ' .. r.key)
                end
            end
            local ok, ws = shut(v)
            if ok == false and breached(d, uid, u, r, v, ws, t, p) then goto next_one end
            local td = T().load_state().cells[uid]
            if type(td) ~= 'table' or td.kind ~= 'vault' then mirror(uid, r.key, r.tick, u, d) end
            ::next_one::
        end
    end
end

-- Whoever stands in a vault, not on record (the mason, a save loaded again): a cursed
-- one in the danger put on record, anyone else let out.
local function strays(d, list, p, t)
    strangers_out(d, list)
    local by                                 -- (0.116) who stands where, read once for all the vaults: {[tile_no] = {u, ...}}
    for key, v in pairs(d.vaults) do
        if v.phase ~= 'dig' then             -- ('bad' too: its wall stands all the same)
            if GAME.shape(v.door.x, v.door.y, v.z) == 'WALL' then
                if not by then
                    by = {}
                    for _, u in ipairs(list) do
                        local k = tile_no(u.pos)
                        by[k] = by[k] or {}
                        table.insert(by[k], u)
                    end
                end
                for _, u in ipairs(by[tile_no(v)] or {}) do
                    if at(u, v) and not d.inside[tostring(u.id)] then
                        local kept
                        for _, r in pairs(d.inside) do
                            for _, id in ipairs(not r.mad and r.babies or {}) do if id == u.id then kept = true end end
                        end
                        if not kept then
                            -- (an unread moon, or a body that can't be read, is no reason to let out)
                            local read = pcall(function() return #u.syndromes.active end)
                            local keep = changed(u) or ((cursed(u) or not read) and danger(p) ~= false)
                            local okv, vamp = pcall(GAME.lost_record, u, key)          -- (0.115) let out by no lost record
                            if okv and vamp and v.phase ~= 'bad' and not user_of(d, key) then
                                d.inside[tostring(u.id)] = {key = key, tick = t, babies = {}, mad = 'vampire'}
                                say('adopted', unit_name(u) .. ' found in ' .. key .. ', a vampire walled in: kept')
                            elseif keep and v.phase == 'bad' and danger(p) == true and not changed(u) then
                                say('bad_vault', unit_name(u) .. ' in ' .. key .. ', which is not shut: another cell at once')
                                -- (left unrecorded: this beat's put_in or moon_cell moves them)
                            elseif keep and not user_of(d, key) then
                                d.inside[tostring(u.id)] = {key = key, tick = t, babies = {}}
                                say('adopted', unit_name(u) .. ' found in ' .. key .. ' with the curse: kept')
                            elseif not changed(u) then
                                local out = way_out_tile(v)
                                local ok, err = false, 'no corridor tile'
                                if out then ok, err = move(u, out) end
                                say('builder', unit_name(u) .. ' was walled in ' .. key .. (ok and ': put out' or (': ' .. tostring(err))))
                                if not ok then wall_down(v, 'someone walled in could not be moved') end
                            end
                        end
                    end
                end
            end
        end
    end
end

-- --- digging and walling ----------------------------------------------------------------
local function count(t) local n = 0; for _ in pairs(t) do n = n + 1 end return n end

-- vaults ready or on their way (not given up). late (a tick; someone is cursed):
-- without those not dug DIG_LATE after they were begun (B's bench, 23 Dec: three lay in
-- the strip by the open entrance, counted as coming, no other was begun, 3 dead)
function standing(d, late)
    local n, ready, free = 0, 0, 0
    for key, v in pairs(d.vaults) do
        if v.phase ~= 'bad' and not (late and v.phase == 'dig' and late - (v.tick or late) >= DIG_LATE) then n = n + 1 end
        if v.phase == 'ready' then
            ready = ready + 1
            if not user_of(d, key) then free = free + 1 end
        end
    end
    return n, ready, free
end

-- how many of the free ones the n cursed outside may need: one each, one over, one for each hit (8 at most, as they are dug)
function for_cursed(d, n)
    return math.max(n, math.min(8, (n > 0 and n + 1 or 0) + math.min(2, count(d.suspects))))
end

-- (0.113) The vaults' digging (build) and lock_watch are in ai-weres-vaults.lua.


-- --- who a werebeast hit ----------------------------------------------------------------------
-- Wounded by a beast, or fighting one now: watched for a moon, a vault counted
-- for them, moved in only once the curse itself shows (looked at every beat of the danger).
local function note_suspects(d, beasts, list, t)
    local ids = {}
    for _, b in ipairs(beasts) do ids[b.id] = true end
    if next(ids) then
        for _, u in ipairs(list) do
            local hit = false
            pcall(function() hit = ids[u.opponent.unit_id] == true end)
            pcall(function()
                for _, w in ipairs(u.body.wounds) do if ids[w.attacker_unit_id] then hit = true end end
            end)
            if hit and not ids[u.id] and not d.suspects[tostring(u.id)] then
                d.suspects[tostring(u.id)] = t
                say('suspect', unit_name(u) .. ': fought or was hit by a werebeast, watched for the curse')
            end
        end
    end
    for uid, since in pairs(d.suspects) do
        local u = GAME.find(tonumber(uid))
        if not u or is(dfhack.units.isDead, u) or cursed(u) or t - (tonumber(since) or 0) > SUSPECT_TICKS then d.suspects[uid] = nil end
    end
end

-- --- one beat ----------------------------------------------------------------------------------
-- The ones no vault took: ai-threats' moon_cell (a bridge cell, else a room
-- with a door), asked again every beat until each is locked and inside.
local function fallback(d, rest, all)
    if #rest == 0 then return end
    local th = T()
    local td = th.load_state()
    d.legacy = true                                          -- cells of ours to open again, the watcher off or not
    local open = false
    for _, u in ipairs(rest) do
        local c = td.cells[tostring(u.id)]
        if not (type(c) == 'table' and c.locked and th.cell_doors_held(c) and th.cell_has(c, u) == true) then open = true end
    end
    if not open then return end
    local ids = {}
    for _, u in ipairs(all) do       -- (one in beast form only to keep the cell he has)
        local uid = tostring(u.id)
        if not d.inside[uid] and (not changed(u) or td.cells[uid]) then table.insert(ids, u.id) end
    end
    local r = th.moon_cell(ids, false, false, nil, {move_in = true})
    local S = watch()
    S.counts.fallback = S.counts.fallback + 1
    if type(r) == 'table' then
        for _, k in ipairs({'locked', 'moved', 'not_moved', 'not_raised', 'door_broken', 'digging'}) do
            for _, n in ipairs(type(r[k]) == 'table' and r[k] or {}) do say('cell_' .. k, tostring(n)) end
        end
    end
end

-- the other cells opened once the danger is over
local function release_cells(d)
    local td = T().load_state()
    for _, c in pairs(td.cells) do
        if type(c) == 'table' and c.kind ~= 'vault' and not c.reserved then
            local r = T().moon_cell({}, true, false, nil)
            for _, n in ipairs(type(r) == 'table' and type(r.released) == 'table' and r.released or {}) do say('cell_out', tostring(n)) end
            return
        end
    end
    d.legacy = nil                                           -- none left
end

function pass()
    local S = watch()
    local t = GAME.tick()
    local p = phase_now()
    local okh, halted = pcall(GAME.halted)
    halted = not okh or halted                                 -- can't tell: nobody is put in
    local oka, allowed = pcall(GAME.allowed)
    allowed = oka and allowed == true and S.on ~= false        -- (the same)
    S.beats, S.phase, S.halted = S.beats + 1, p, halted or nil
    local d = load_state()
    watch_inside(d, p, t)                                       -- first: nothing below that fails keeps anyone in
    save_state(d)
    local list = GAME.citizens()
    local dng = danger(p)
    local slow = S.beats % BUILD_EVERY == 1 or BUILD_EVERY == 1
    if dng or slow then strays(d, list, p, t) end
    if slow then                                               -- a vault cell on ai-threats' record alone: dropped
        for uid, c in pairs(T().load_state().cells) do
            if type(c) == 'table' and c.kind == 'vault' and not d.inside[uid] then mirror(uid, nil) end
        end
    end
    local curse, own, beasts, pens = {}, {}, {}, 0
    if dng or slow then
        for _, u in ipairs(list) do
            if not is(dfhack.units.isDead, u) and (changed(u) or cursed(u)) then
                table.insert(curse, u)
                if not changed(u) and not d.inside[tostring(u.id)] then table.insert(own, u) end
            end
        end
        S.cursed = #curse
        beasts = loose_beasts()
        note_suspects(d, beasts, list, t)
    end
    S.waiting = {}
    if slow then S.digging = 0 end
    if not halted and allowed then
        lock_watch(t)                                          -- (before moon_cell locks them again)
        if dng then
            local rest = {}
            for _, u in ipairs(own) do
                local uid = tostring(u.id)
                local ok, why = put_in(d, uid, u, list, t)
                if not ok then
                    table.insert(rest, u)
                    table.insert(S.waiting, {id = u.id, name = unit_name(u), why = why})
                end
            end
            save_state(d)
            fallback(d, rest, curse)
        end
        if dng or slow then
            local okp, err = pcall(pen_insane, d, beasts, S.waiting, list, t)
            if not okp then say('pen_failed', tostring(err):sub(1, 120)) end
            save_state(d)
        end
        if slow and not d.no_pen then
            local oki, ins = pcall(GAME.insane)
            pens = oki and math.min(PEN_MAX, #ins) or 0
        end
        if slow then
            -- one for each cursed, one over for the next bite, one for each hit; the brain's early wish at least
            local mads = 0
            for _, r in pairs(d.inside) do mads = mads + (r.mad and 1 or 0) end
            -- (0.115) and one for each vampire not behind a wall, begun at once and dug first till he has one
            local okv, vamps = pcall(function() return d.no_walls and {} or GAME.vampires(d) end)
            S.walls_error = not okv and tostring(vamps):sub(1, 160) or nil      -- (said in the report: the log is short)
            if not okv then vamps = {} end
            S.vampires = #vamps
            local first = curse[1]
            if not first and #vamps > 0 and select(3, standing(d)) < for_cursed(d, 0) + #vamps then first = {} end
            build(d, list, math.max(d.want, for_cursed(d, #curse)) + mads + pens + #vamps, first, t)
        end
    end
    if slow then lower_bridges(d) end
    if slow and S.digging == 0 then pcall(W().miners_back, halted) end
    -- (a let-out: also while halted; the watcher off: only while cells it filled itself
    -- may still be shut, the planner's as before otherwise)
    if (S.on ~= false or d.legacy) and dng == false and slow then release_cells(d) end
    save_state(d)
    if slow then                                               -- (halted too, and whatever the switches say: nobody starves behind our lock)
        local okh2, err = pcall(GAME.fed_held)
        S.fed_error = not okh2 and tostring(err):sub(1, 160) or nil
    end
    if slow and not halted and allowed and not d.no_walls then   -- (0.115; after the save: it reads and writes the record itself)
        local okw, err = pcall(GAME.to_walls, t)
        if not okw then S.walls_error = tostring(err):sub(1, 160) end
    end
    pcall(function() S.writes = tonumber(U().repath_summary().writes) end)   -- (this beat's own door writes are no news)
end

-- The watcher failing: whoever's danger is over, or whose days are up, moved out by the
-- save's record alone.
local function rescue()
    local d = load_state()
    local t = GAME.tick()
    local p = phase_now()
    for uid, r in pairs(d.inside) do
        local v = d.vaults[r.key]
        if v and not r.mad and (danger(p) == false or t - (r.tick or 0) >= STAY_MAX) then
            local u = GAME.find(tonumber(uid))
            if not (u and changed(u)) then
                pcall(let_out, d, uid, 'the watcher failed', t)
            end
        end
    end
    save_state(d)
end

function beat_once()
    local S = watch()
    local ok, err = (dfhack.ai_watched or pcall)(function() return pass() end, 'moon_cells')
    if ok then
        S.last, S.fails = GAME.tick(), 0        -- (a beat that failed is no beat: the planner takes over)
    else
        S.fails, S.counts.errors, S.error = S.fails + 1, S.counts.errors + 1, tostring(err):sub(1, 240)
        if S.fails >= FAIL_MAX then pcall(rescue) end
    end
    return ok
end

-- --- the timer (one only: a beat whose token is not the state's ends there) -----------------------
function alive()
    local S = watch()
    if not S.timer then return false end
    if type(dfhack.timeout_active) ~= 'function' then return true end
    local ok, active = pcall(dfhack.timeout_active, S.timer)
    return ok and active and true or false
end

local function make_beat(token)
    local beat
    beat = function()
        local S = watch()
        if S.token ~= token then return end
        S.timer = nil
        beat_once()
        local ok, id = pcall(dfhack.timeout, WATCH_TICKS, 'ticks', beat)
        S.timer = ok and id or nil
    end
    return beat
end

function arm()
    local S = watch()
    S.token = {}
    local ok, id = pcall(dfhack.timeout, WATCH_TICKS, 'ticks', make_beat(S.token))
    S.timer = ok and id or nil
    if not S.timer then S.error = 'dfhack.timeout: ' .. tostring(id):sub(1, 120) end
    return S.timer ~= nil
end

function on_load()
    if not dfhack.isMapLoaded() then return end
    rawset(_G, WATCH_KEY, fresh())
    local okt, t = pcall(GAME.tick)
    watch().loaded = okt and t or nil                -- (0.110) before the first beat the vaults stand all the same
    watch().on = load_state().enabled ~= false      -- off stays off over a reload (kept in the save); never told: on
    ensure()
end

-- the timer running, or an error the loader reports and tries again (from a frame timer)
function ensure()
    if not alive() and not arm() then error(watch().error or 'the watcher\'s timer did not start') end
end

function on_unload()
    rawset(_G, WATCH_KEY, fresh())     -- DFHack drops the tick timers itself; the old token is gone too
end

-- (0.113) this file's locals ai-weres-vaults uses, handed on: all functions, tables and fixed values, set once
WERES_PART_LOCALS = {W = W, T = T, U = U, is = is, say = say, unit_name = unit_name, user_of = user_of, at = at, move = move, nearest_ready = nearest_ready, mirror = mirror}
-- (0.113) run here in this file's own environment (not named ai-feat-...: it is no feature)
do
    local name = 'ai-weres-vaults'
    local src = type(PART_SOURCES) == 'table' and PART_SOURCES[name] or nil     -- (a test's: tests/lua_modules_util.py hub_src)
    if src then
        assert(load(src, name, 't', _ENV))()
    else
        local dir = debug.getinfo(1, 'S').source:match('^@(.*[/\\])')
        local f = dir and io.open(dir .. name .. '.lua', 'r')
        if f then f:close() end
        local path = f and dir .. name .. '.lua' or dfhack.findScript and dfhack.findScript(name)
        if not path then error('ai-feat-weres: ' .. name .. '.lua is missing (it goes beside ai-feat-weres.lua)') end
        assert(loadfile(path, 't', _ENV))()
    end
end
if PART_VERSIONS['ai-weres-vaults'] ~= PART_VERSION then PART_VERSION = tostring(PART_VERSIONS['ai-weres-vaults']) end     -- (one left behind shows in stale_parts)

-- --- actions -----------------------------------------------------------------------------------
-- weres_watch{on}: nobody new put in while off (those inside come out as their time comes)
function act_watch(a)
    if type(a.on) ~= 'boolean' then return {ok = false, rejected = true, error = 'weres_watch needs on = true or false'} end
    local S = watch()
    if a.dry_run then return {ok = true, dry_run = true, on = S.on ~= false, armed = alive()} end
    S.on = a.on
    local d = load_state()
    d.enabled = a.on
    if a.dig_first ~= nil then d.no_first = a.dig_first == false or nil end
    if a.walls ~= nil then d.no_walls = a.walls == false or nil end
    if a.pen ~= nil then d.no_pen = a.pen == false or nil end
    save_state(d)
    if not alive() then arm() end
    return {ok = true, on = S.on, armed = alive()}
end

-- were_vault{want = 0-16}: how many vaults to keep, cursed or not (kept in the save)
function act_vault(a)
    local n = math.tointeger(a.want)
    if not n or n < 0 or n > VAULT_MAX then return {ok = false, rejected = true, error = 'were_vault needs want = 0-' .. VAULT_MAX} end
    local d = load_state()
    local have = standing(d)
    if a.dry_run then return {ok = true, dry_run = true, want = n, have = have} end
    d.want = n
    save_state(d)
    if not alive() then arm() end
    return {ok = true, want = n, have = have}
end

-- vault_open{}: out, now (the wall too where a move is refused), each one not in
-- beast form whose danger is known to be over or whose six days are up; the others
-- are kept, one by one. force (the player's word only, never the brain's): all of them.
function act_open(a)               -- (0.115: a walled vampire by no word of ours)
    local d = load_state()
    if next(d.inside) == nil then return {ok = false, rejected = true, nothing_to_do = true, error = 'nobody is in a vault'} end
    local p = phase_now()
    local t = GAME.tick()
    local function due(r) return r.mad ~= 'vampire' and a.force == true or not r.mad and (danger(p) == false or t - (tonumber(r.tick) or t) >= STAY_MAX) end
    local n = 0
    for _, r in pairs(d.inside) do if due(r) then n = n + 1 end end
    if n == 0 then
        return {ok = false, rejected = true, wait = true, error = 'the full moon is up or the moon unread (phase '
                .. tostring(p) .. ') and nobody\'s days are up: nobody let out yet'}
    end
    if a.dry_run then return {ok = true, dry_run = true, inside = count(d.inside), due = n} end
    local out = {ok = true, released = {}, kept = {}}
    for uid in pairs(d.inside) do
        local u = GAME.find(tonumber(uid))
        local r = d.inside[uid]
        if u and changed(u) then table.insert(out.kept, unit_name(u) .. ' (in beast form)')
        elseif not due(r) then table.insert(out.kept, (u and unit_name(u) or uid) .. (r.mad == 'vampire' and ' (a vampire, for good)' or r.mad and ' (berserk)' or ' (full moon)'))
        elseif let_out(d, uid, 'asked for', t) then table.insert(out.released, u and unit_name(u) or uid)
        else table.insert(out.kept, (u and unit_name(u) or uid) .. ' (the wall is coming down)') end
    end
    save_state(d)
    return out
end

-- --- the report ----------------------------------------------------------------------------------
-- each squad's soldiers, only while a beast is loose: bare (no body armour), unarmed, green (no skill)
local function squads()
    local M, out = reqscript('ai-military'), {}
    for _, id in ipairs(U().fort_entity().squads) do
        local sq = df.squad.find(id)
        if sq then
            local r = {id = id, n = 0, bare = 0, unarmed = 0, green = 0, fit = 0, shooters = 0}
            for _, pos in ipairs(sq.positions) do
                if pos.occupant ~= -1 then
                    local w = M.squad_power({positions = {pos}})
                    r.n = r.n + 1
                    if w.armored < 1 then r.bare = r.bare + 1 end
                    if w.armed < 1 then r.unarmed = r.unarmed + 1 end
                    if w.skill < 1 then r.green = r.green + 1 end
                    if w.armored >= 1 and w.armed >= 1 and w.skill >= 1 then r.fit = r.fit + 1 end
                    r.shooters = r.shooters + (w.ranged or 0)
                end
            end
            table.insert(out, r)
        end
    end
    return out
end

function report()
    local S, d = watch(), load_state()
    local p, src = phase_now()
    local n, ready = standing(d)
    local free = 0                               -- (only one read as shut now counts as free)
    for key, v in pairs(d.vaults) do
        if v.phase == 'ready' and not user_of(d, key) and shut(v) == true then free = free + 1 end
    end
    local okt, t = pcall(GAME.tick)
    local out = {armed = alive(), on = S.on ~= false, halted = S.halted, phase = p, phase_from = src, danger = danger(p),
                 beats = S.beats, fails = S.fails, beat_age = okt and S.last and t - S.last or nil,
                 loaded_age = okt and not S.last and S.loaded and t - S.loaded or nil, pen = not d.no_pen, walls = not d.no_walls, vampires = S.vampires, walls_error = S.walls_error, want = d.want, vaults = n, ready = ready, free = free,
                 no_site = S.no_site, dig_first = not d.no_first, digging = S.digging, jobs = S.jobs, inside = {}, waiting = S.waiting, rows = {}, suspects = {}, counts = S.counts, error = S.error, log = {}}
    for uid, r in pairs(d.inside) do
        local u = GAME.find(tonumber(uid))
        table.insert(out.inside, {id = tonumber(uid), name = u and unit_name(u) or nil, key = r.key, ticks = okt and t - r.tick or nil,
                                  babies = #(r.babies or {}), mad = r.mad, pen = r.pen, changed = u and changed(u) or nil, shut = holds(uid, u)})
    end
    for key, v in pairs(d.vaults) do
        if #out.rows < 12 then table.insert(out.rows, {key = key, phase = v.phase, why = v.why, days = okt and (t - (v.tick or t)) // 1200 or nil}) end
    end
    table.sort(out.rows, function(a, b) return a.key < b.key end)
    for uid in pairs(d.suspects) do table.insert(out.suspects, tonumber(uid)) end
    table.sort(out.suspects)
    for i = math.max(1, #S.log - LOG_SHOWN + 1), #S.log do table.insert(out.log, S.log[i]) end
    local okl, beasts = pcall(loose_beasts)
    if okl then out.loose = beasts end
    if okl and #beasts > 0 then
        local oks, sq = pcall(squads)
        if oks then out.squads = sq end
    end
    return out
end

FEATURE = {
    name = 'weres',
    actions = {weres_watch = act_watch, were_vault = act_vault, vault_open = act_open},
    dry_ok = {'weres_watch', 'were_vault', 'vault_open'},
    halted_ok = {'vault_open'},
    sections = {werewatch = function() return report() end},
    pulse = {'werewatch'},
    on_load = on_load,
    on_unload = on_unload,
    ensure = ensure,
}
