-- ai-builder-cistern-status: the cistern as built: its saved record, status, levers, retiring, gaps.
--
-- (13c) A part of ai-builder, not a script of its own: ai-builder.lua loads it
-- into its own environment right after ai-builder-cistern, so every name here is
-- reqscript('ai-builder').name and the helpers defined there are in reach.
-- (r8) Split off ai-builder-cistern.lua by theme; the top-level locals the
-- ai-builder-cistern files share with this one come from CISTERN_PART_LOCALS.

PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-cistern-status'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local ez = ez
local DIR8 = CISTERN_PART_LOCALS.DIR8
local still_water = CISTERN_PART_LOCALS.still_water     -- (fix148 W3) the source's check

-- --- building the cistern: one step a call ------------------------------------------
--
--   dig       stairs down from the well spot into the cistern's middle, the
--             room and the tunnel dug (all but the plug)
--   build     the floodgate (first tunnel tile) and the lever placed
--   link      the lever linked to the floodgate
--   open      the floodgate opened (a pull) so the water can come through
--   plug      the plug dug: the water comes in (the miner goes back out
--             through the open floodgate and up the stairs)
--   fill      waiting for 6/7 in the cistern, then the floodgate shut
--   hole      the down stair over the cistern channelled into the well's hole
--   well      the well built over it
--   done      kept: the AI opens the floodgate when the cistern falls under
--             3/7 and shuts it at 6/7 (cistern_status reports it)
-- State in site data 'ai-overseer/cistern'.
CISTERN_KEY = 'ai-overseer/cistern'
CISTERN_FULL, CISTERN_LOW = 6, 3

function cistern_data()
    local d = site_get(CISTERN_KEY)
    return d.stage and d or nil
end

local function save_cistern(d) site_put(CISTERN_KEY, d, true); pcall(function() reqscript('ai-feat-works_finish').forget() end) end

-- The game's own clock (not now_tick: the tests swap that one for the projects').
local function game_tick()
    local ok, t = pcall(function() return df.global.cur_year * 403200 + df.global.cur_year_tick end)
    return ok and t or 0
end

local function room_tiles(c)
    local out = {}
    for y = c.y1, c.y2 do
        for x = c.x1, c.x2 do table.insert(out, {x = x, y = y}) end
    end
    return out
end

-- {id, built, closed} of the building of `kind` at a tile, or nil.
local function building_info(x, y, z, kind)
    local ok, b = pcall(dfhack.buildings.findAtTile, xyz2pos(x, y, z))
    if not ok or not b then return nil end
    local okt, t = pcall(function() return df.building_type[b:getType()] end)
    if kind and (not okt or t ~= kind) then return nil end
    local closed
    pcall(function() closed = b.gate_flags.closed end)
    return {id = b.id, built = b:getBuildStage() >= b:getMaxBuildStage(), closed = closed}
end

-- (0.100, review) a pull already waiting for a dwarf: a second one queued
-- now would undo it (two pulls shut the floodgate and open it again)
function lever_pull_pending(lever_id)
    local ok, yes = pcall(function()
        local b = df.building.find(lever_id)
        for _, j in ipairs(b and b.jobs or {}) do
            if j.job_type == df.job_type.PullLever then return true end
        end
        return false
    end)
    return ok and yes
end

-- (0.105.33 L5) Every PullLever job queued on the lever taken away (a dwarf
-- on the way would toggle the gate back after an instant pull). The count.
function cancel_lever_pulls(lever_id)
    local n = 0
    pcall(function()
        local b = df.building.find(lever_id)
        local jobs = {}
        for _, j in ipairs(b and b.jobs or {}) do
            if j.job_type == df.job_type.PullLever then table.insert(jobs, j) end
        end
        for _, j in ipairs(jobs) do
            if pcall(dfhack.job.removeJob, j) then n = n + 1 end
        end
    end)
    return n
end

-- (0.109.2 review) DFHack's lever.lua sends the gate the lever's own state (0: open, 1: shut) and only then turns
-- the lever over. A lever linked anew stands at 0 whatever the gate does, so its first pull at an open gate
-- opened it again: "shut" was answered and the water ran on until the next cycle. Set by the gate as it stands.
function lever_in_step(lever_id)
    pcall(function()
        local lever = df.building.find(lever_id)
        if #lever.linked_mechanisms ~= 1 then return end
        local ref = dfhack.items.getGeneralRef(lever.linked_mechanisms[0], df.general_ref_type.BUILDING_HOLDER)
        local gate = ref:getBuilding()
        if gate:getType() == df.building_type.Hatch then      -- (0.119 n4) a well's shaft: the pull that shuts it may not be a lost one
            local want = gate.door_flags.closed and 0 or 1
            if lever.state ~= want then lever.state = want end
            return
        end
        local f = gate.gate_flags
        if gate:getType() ~= df.building_type.Floodgate or f.closing or f.opening then return end
        local want = f.closed and 0 or 1
        if lever.state ~= want then lever.state = want end
    end)
end

-- Does a pull now shut water off? False only when every gate, hatch or door this lever works reads shut (it would open
-- them): then nothing is urgent. A pump's gear and what can't be read count as urgent.
local function shuts_off(lever_id)
    local shut, n = 0, 0
    pcall(function()
        for _, m in ipairs(df.building.find(lever_id).linked_mechanisms) do
            local b = dfhack.items.getGeneralRef(m, df.general_ref_type.BUILDING_HOLDER):getBuilding()
            if b:getType() ~= df.building_type.Bridge then
                n = n + 1
                local okg, c = pcall(function() return b.gate_flags.closed end)
                if not okg then okg, c = pcall(function() return b.door_flags.closed end) end
                if okg and c == true then shut = shut + 1 end
            end
        end
    end)
    return n == 0 or shut < n
end

-- instant: the lever acts now, no dwarf needed (DFHack's lever --instant),
-- for a flood in the fort, when the lever may stand in the water
function pull(lever_id, instant)
    local okg, G = pcall(reqscript, 'ai-gates')
    if not instant and lever_pull_pending(lever_id) then
        -- (0.115) a job from before a load: its bridge looked at from now on (ai-span-safe)
        if okg and type(G) == 'table' and G.bridge_pull_sent then pcall(G.bridge_pull_sent, lever_id) end
        pcall(function() reqscript('ai-feat-donow').lever_work(lever_id) end)
        return true, 'a dwarf is already on the way to pull it', true
    end
    -- (0.115) a lever that works a bridge: the gates' one look (ai-gates-watch bridge_pull_hold). A flood being shut off
    -- waits for nobody on his way, only for one who stands on it. The look failing: held (it reads bridges only)
    if okg and type(G) == 'table' and G.bridge_pull_hold then
        local okh, held, why = pcall(function() return G.bridge_pull_hold(lever_id, instant == true and shuts_off(lever_id)) end)
        if not okh then held, why = true, 'it could not be looked at (' .. tostring(held):sub(1, 100) .. ')' end
        if held then return false, 'its bridge waits: ' .. tostring(why) end
    end
    local args = {'lever', 'pull', '--id', tostring(lever_id)}
    if instant then
        -- (0.115) a dwarf on his way to it would turn it back after this pull, and let the water in again: called off first
        if lever_pull_pending(lever_id) then cancel_lever_pulls(lever_id) end
        table.insert(args, '--instant')
        lever_in_step(lever_id)
    end
    local out, rv = dfhack.run_command_silent(table.unpack(args))
    if rv == CR_OK and okg and type(G) == 'table' and G.bridge_pull_sent then pcall(G.bridge_pull_sent, lever_id) end
    if rv == CR_OK and not instant then pcall(function() reqscript('ai-feat-donow').lever_work(lever_id) end) end      -- (0.118) before other work
    return rv == CR_OK, tostring(out or '')
end

function cistern_feed_pull(d, shut, instant)
    if not d.plan.gate2 then return pull(d.lever_id, instant) end
    return reqscript('ai-water-second-gate').operate('cistern', _ENV, d, shut, instant)
end

function cistern_gate_states(p, first)
    local first_open = first and first.built and not first.closed
    if not p.gate2 then return first_open, first and first.closed end
    local moving = first and first.built and (first.moving or reqscript('ai-waterworks').gate_moving(first.id))
    local second = reqscript('ai-water-second-gate').state_of(p)
    local second_open = second == 'open' or second == 'opening' or second == 'closing'
    return first_open or moving == 'opening' or moving == 'closing' or second_open,
           not (first_open and not moving and second == 'open'), second
end

-- Items of a kind the fort has: free (no building, job or trader holds them,
-- not forbidden) and reserved (a job holds them: a construction waiting is
-- getting its part).
function count_items(tname)
    local free, reserved = 0, 0
    pcall(function()
        for _, item in ipairs(df.global.world.items.other[tname]) do
            -- (0.105.36 D3) a part carried to its job is reserved, not uncounted
            if not item_held(item, item.flags.in_job and {held = true} or nil) then
                if item.flags.in_job then reserved = reserved + 1 else free = free + 1 end
            end
        end
    end)
    return free, reserved
end

-- (0.104.94) What lies on the water's way in: each tunnel tile, the plug and
-- the source (shape and depth, or ice): Teacheroar's cistern sat at 0/7 for
-- hours with nothing to say why.
function cistern_path(p)
    local z = p.intake_z or p.cistern.z
    local function desc(pt)
        local t = pt and tile_info(pt.x, pt.y, z)
        if not t then return '?' end
        if t.material == 'FROZEN_LIQUID' then return 'ice' end
        local sh = tostring(t.shape):lower()
        if sh == 'wall' then sh = 'wall (' .. tostring(t.material):lower() .. (t.designated and ', marked' or '') .. ')' end
        return t.liquid and (sh .. ' ' .. t.depth .. '/7') or sh
    end
    local tunnel = {}
    for i = 1, #(p.tunnel_path or {}) - 1 do table.insert(tunnel, desc(p.tunnel_path[i])) end
    return {tunnel = tunnel, plug = desc(p.plug), source = desc(p.water)}
end

local function path_words(path)
    return ('tunnel %s; plug %s; source %s'):format(#path.tunnel > 0 and table.concat(path.tunnel, ', ') or 'none',
                                                    path.plug, path.source)
end

-- (fix148 W1) The tiles the digging step still waits on, counted as the step
-- counts them (the room, the tunnel designated so far, the shaft, the stair
-- over it); 0 when the room and the designated stretch are dug and another
-- stretch is the step's to designate. Also read by ai-stuck (the cistern's
-- progress while digging), so a dig that moves is not taken for stuck.
function cistern_dig_left(d)
    local p = d.plan
    local z, zi, zw = p.cistern.z, p.intake_z or p.cistern.z, p.well.z
    local left = 0
    for _, c in ipairs(room_tiles(p.cistern)) do
        local t = tile_info(c.x, c.y, z)
        if t and t.shape == 'WALL' then left = left + 1 end
    end
    local tdone = d.tseg or (#p.tunnel_path - 1)
    for i = 1, tdone do
        local t = tile_info(p.tunnel_path[i].x, p.tunnel_path[i].y, zi)
        if t and t.shape == 'WALL' then left = left + 1 end
    end
    if left == 0 and tdone < #p.tunnel_path - 1 then return 0 end
    if p.shaft then
        for zz = z, zi do
            local t = tile_info(p.shaft.x, p.shaft.y, zz)
            if t and t.shape == 'WALL' then left = left + 1 end
        end
    end
    local top = tile_info(p.well.x, p.well.y, zw)
    if not top or top.shape ~= 'STAIR_DOWN' and top.shape ~= 'STAIR_UPDOWN' then left = left + 1 end
    return left
end

-- (0.118y) Of those tiles (and the well's hole), the ones with neither a mark nor a job: nobody will ever dig them.
function cistern_unmarked(d)
    local p, out = d.plan, {}
    local z, zi, zw = p.cistern.z, p.intake_z or p.cistern.z, p.well.z
    local function look(x, y, zz, text, dug)
        local t = tile_info(x, y, zz)
        if t and not dug(t) and not t.designated and not job_tiles()[x .. ',' .. y .. ',' .. zz] then
            table.insert(out, {x = x, y = y, z = zz, text = text})
        end
    end
    local function open_(t) return t.shape ~= 'WALL' end
    if d.stage == 'hole' then
        look(p.well.x, p.well.y, zw, 'h', function(t) return t.shape == 'EMPTY' or t.shape == 'RAMP_TOP' end)
    elseif d.stage == 'digging' then
        look(p.well.x, p.well.y, zw, 'j', function(t) return t.shape == 'STAIR_DOWN' or t.shape == 'STAIR_UPDOWN' end)
        for _, c in ipairs(room_tiles(p.cistern)) do
            look(c.x, c.y, z, c.x == p.well.x and c.y == p.well.y and 'u' or 'd', open_)
        end
        for i = 1, d.tseg or (#p.tunnel_path - 1) do look(p.tunnel_path[i].x, p.tunnel_path[i].y, zi, 'd', open_) end
        if p.shaft then
            for zz = z, zi do look(p.shaft.x, p.shaft.y, zz, zz == zi and 'j' or zz == z and 'u' or 'i', open_) end
        end
    end
    return out
end

-- (0.109.2) The stages past the link: a lever or its link lost there is made
-- again by cistern_relink (the linking stage watches its own).
CISTERN_LINKED_STAGES = {opening = true, plug = true, filling = true, hole = true, well = true, done = true}

-- (0.109.2) Does the saved lever really drive the floodgate now: {linked, id
-- (another lever that works only this gate: one the player linked), pending (a
-- link job waits at the lever)}. The saved id alone is no proof: a lever toppled
-- or taken down leaves it. Links that can't be read: the saved id is believed.
function cistern_lever_link(d, gate)
    local out = {linked = d.lever_id ~= nil}
    pcall(function()
        local G = reqscript('ai-gates')
        local links = G.lever_links()
        local gid = gate and gate.id or d.gate_id
        if type(links) ~= 'table' or gid == nil then return end
        local linked, other = false, nil
        for _, lid in ipairs(links[gid] or {}) do
            if lid == d.lever_id then
                linked = true
            else
                local n = 0
                for _, lids in pairs(links) do
                    for _, l in ipairs(lids) do if l == lid then n = n + 1 end end
                end
                if n == 1 then other = other or lid end
            end
        end
        out.linked, out.id = linked, (not linked) and other or nil
    end)
    if not out.linked and d.lever_id then
        pcall(function()
            for _, j in ipairs(df.building.find(d.lever_id).jobs) do
                if j.job_type == df.job_type.LinkBuildingToTrigger then out.pending = true end
            end
        end)
    end
    return out
end

-- (0.109.2) Water where it must not be: over the cistern, on the well's level over
-- the room or round it (the shaft's own column and the tunnel hold water by design).
-- Where, or nil. Read by the step's leak guard and, while the floodgate is open, by
-- every report, so the brain shuts it at once and the step itself may wait.
function cistern_leak_at(p)
    local z, zi, zw = p.cistern.z, p.intake_z or p.cistern.z, p.well.z
    local own = {}
    if p.shaft then own[p.shaft.x .. ',' .. p.shaft.y] = true end
    if zi == zw then for _, q in ipairs(p.tunnel_path or {}) do own[q.x .. ',' .. q.y] = true end end
    for yy = p.cistern.y1 - 1, p.cistern.y2 + 1 do
        for xx = p.cistern.x1 - 1, p.cistern.x2 + 1 do
            local tt = tile_info(xx, yy, zw)
            if tt and tt.liquid and not tt.magma and not own[xx .. ',' .. yy] then
                return ('x%d y%d elevation %d'):format(xx, yy, ez(zw))
            end
        end
    end
    return nil
end

-- (0.119) The game told that water may move again at the plug and the gate. dig-now wakes the plug's own map block (16x16) alone:
-- 28 Dec 2026, plug x64, its brook x63 in the next block, still water: gate open, 7/7 beside an empty plug, 0/7 for 68 days.
function cistern_wake(p)
    pcall(function()
        local W, zi = reqscript('ai-waterworks'), p.intake_z or p.cistern.z
        W.wake_flow(p.plug.x, p.plug.y, zi)
        W.wake_flow(p.floodgate.x, p.floodgate.y, zi)
    end)
end

-- (0.119) Days a filling cistern under CISTERN_LEVEL_MIN has not risen though its gate is open and water stands by its plug,
-- counted from the first waking at most (an older save's is woken before it is judged); nil: it rises, or can't be told.
CISTERN_STALL_DAYS = 28
function cistern_stalled(d, depth, gate)
    local p = d.plan
    local seen, woken = math.tointeger(d.depth_tick), math.tointeger(d.woken_at)
    if d.stage ~= 'filling' or not seen or not woken or d.depth_seen ~= depth or depth >= CISTERN_LEVEL_MIN
            or not (gate and gate.built and not gate.closed) then return nil end
    local src = tile_info(p.water.x, p.water.y, p.intake_z or p.cistern.z)
    if not (src and src.liquid) or src.material == 'FROZEN_LIQUID' then return nil end
    return math.max(0, (game_tick() - math.max(seen, woken)) // 1200)
end

function cistern_drain_ready(d)
    local state = d.drain and d.drain.state
    if state ~= 'planned' and state ~= 'deferred' and state ~= 'pending' then return false end
    local p = d.plan
    local src = tile_info(p.water.x, p.water.y, p.intake_z or p.cistern.z)
    if not (src and src.liquid and not src.magma and src.material ~= 'FROZEN_LIQUID' and (src.depth or 0) >= 4) then
        return false
    end
    local ok, urgent = pcall(function() return reqscript('ai-cistern-drain').urgent(_ENV) end)
    return ok and urgent == false
end

function cistern_drain_levels(drain)
    local levels = {}
    if drain then
        for _, part in ipairs({drain.overflow, drain.drain, drain.basin}) do
            for _, cell in ipairs(part) do
                levels[cell.z] = levels[cell.z] or {}
                table.insert(levels[cell.z], cell)
            end
        end
    end
    return levels
end

-- How it stands: stage, depth in the cistern's middle, the floodgate's state.
function cistern_status()
    local d = cistern_data()
    if not d then return nil end
    local p = d.plan
    local t = tile_info(p.well.x, p.well.y, p.cistern.z)
    local gate = building_info(p.floodgate.x, p.floodgate.y, p.intake_z or p.cistern.z, 'Floodgate')
    local out = {stage = d.stage, depth = t and t.liquid and t.depth or 0, source = p.source,
            gate = gate and (gate.built and (gate.closed and 'shut' or 'open') or 'planned') or nil,
            elevation = ez(p.cistern.z), x = p.well.x, y = p.well.y,
            -- (0.104.145) the design, where the water comes from, a leak seen
            v = p.v or 1, intake_elevation = p.intake_z and ez(p.intake_z) or nil, shaft = p.shaft and true or nil,
            source_why = p.source_why, leak = d.leak, unsealed = d.unsealed,
            -- (0.105.35) the leaks seen, the game's refusals to close a gap, the relink rounds asked
            leaks = math.tointeger(d.leaks) or nil, unsealed_refusals = math.tointeger(d.unsealed_refusals) or nil,
            relink_rounds = math.tointeger(d.relink_rounds) or nil,
            -- (0.104.168) why the AI can't close a gap itself (the player's then),
            -- and how many walls/floors it placed to close them
            unsealed_why = d.unsealed and d.unsealed_why or nil, sealing = nil,
            -- (R29 W3) the emergency gate shown to work (seen open, then shut by its lever)
            gate_proven = type(d.gate_proven) == 'table' and d.gate_proven or nil}
    local open_feed, blocked, second = cistern_gate_states(p, gate)
    if second then
        out.gate2, out.feed_blocked = second, blocked or nil
        if open_feed then out.gate = 'open' end
    end
    -- (0.118y) an old gate that only slows the water: shut, it goes round it over the corner
    if gate and gate.built then
        pcall(function()
            local spot, other = cistern_gate_spot(p)
            out.gate_round = (spot == nil or other) or nil
        end)
    end
    if d.second then reqscript('ai-water-second-gate').report(_ENV, d, out) end
    if d.drain then
        out.drain, out.drain_why = d.drain.state, d.drain.why
    end
    pcall(function() out.swim = reqscript('ai-cistern-swim').status(d) end)      -- (0.116) what swims where it is filled from
    if d.unsealed and type(d.sealing) == 'table' then
        local n = 0
        for _ in pairs(d.sealing) do n = n + 1 end
        out.sealing = n > 0 and n or nil
    end
    -- (item6, R32 e) built and full, its floodgate open: a pull already
    -- waiting for a dwarf (the brain asked for the shut every cycle meanwhile:
    -- "the cistern is 7/7 deep: shut the floodgate", B every ~25 s)
    -- (r33b) either way (the open when low too: the brain paces both)
    if d.stage == 'done' and d.lever_id and gate and gate.built then
        out.pull_pending = lever_pull_pending(d.lever_id) or nil
        if out.gate == 'shut' and not out.pull_pending and out.depth >= CISTERN_LOW then
            out.drain_pending = cistern_drain_ready(d) or nil
        end
    end
    if d.stage == 'filling' or d.stage == 'plug' then
        local okp, path = pcall(cistern_path, p)
        out.path = okp and path or nil
        local oks, days = pcall(cistern_stalled, d, out.depth, gate)
        if oks and days then
            out.stalled = days
            out.stall_dead = days >= CISTERN_STALL_DAYS or nil      -- (0.119) the brain retires it, as one whose source is gone
        end
    end
    -- (0.104.145, review) every report while water can come in: still closed?
    -- (a dig beside the shaft or tunnel later floods that level)
    if open_feed then
        local oks, sealed, where = pcall(cistern_sealed, p, d.stage)
        if oks then
            out.sealed_now = sealed == true
            out.unsealed = (sealed ~= true) and where or d.unsealed
        end
        if CISTERN_LINKED_STAGES[d.stage] then
            local okl, at = pcall(cistern_leak_at, p)
            out.leak_now = okl and at or nil         -- (0.109.2) the brain shuts it at once
        end
    end
    -- (0.92.1) while its parts wait: the lever's state, and the floodgates and
    -- mechanisms there are (free, or taken by a job): the floodgate waited two
    -- years in region2 for a floodgate nobody made, the lever for a mechanism
    -- (0.118y) the floodgate while it is dug too: ordered once all was dug, the Deep mine of 27 Dec waited 31 days for it
    if d.stage == 'digging' or d.stage == 'building' or d.stage == 'linking' then
        out.floodgates_free, out.floodgates_reserved = count_items('FLOODGATE')
    end
    if d.stage == 'building' or d.stage == 'linking' then
        local lever = p.lever and building_info(p.lever.x, p.lever.y, p.well.z, 'Trap')
        out.lever = lever and (lever.built and 'built' or 'planned') or nil
        -- (0.104.141) the relinks asked for, whether linked, where the lever and
        -- the gate are, and why DF dropped the last link job (when it said)
        if d.stage == 'linking' then
            out.relinks = math.tointeger(d.relinks) or 0
            pcall(function()
                local lv = df.building.find(d.lever_id)
                for _, j in ipairs(lv and lv.jobs or {}) do
                    if j.job_type == df.job_type.LinkBuildingToTrigger then
                        out.link_pending = true
                        -- (0.104.143) whether a dwarf has taken it, or it is suspended
                        out.link_worker = dfhack.job.getWorker(j) ~= nil
                        out.link_suspended = j.flags.suspend or nil
                    end
                end
            end)
            -- (0.104.143) can the dwarves get beside the lever and the floodgate
            -- (a linker carries the mechanisms to both)?
            local function reach(x, y, z)
                local groups = {}
                pcall(function()
                    for _, u in ipairs(dfhack.units.getCitizens(true)) do
                        local g = dfhack.maps.getWalkableGroup(xyz2pos(dfhack.units.getPosition(u)))
                        if g and g ~= 0 then groups[g] = true end
                    end
                end)
                local seen = false
                for dy = -1, 1 do
                    for dx = -1, 1 do
                        local okg, g = pcall(dfhack.maps.getWalkableGroup, xyz2pos(x + dx, y + dy, z))
                        if okg and g and g ~= 0 then
                            if groups[g] then return 'reachable' end
                            seen = true
                        end
                    end
                end
                return seen and 'cut off from the dwarves' or 'no open ground beside it'
            end
            pcall(function()
                if p.lever then out.lever_reach = reach(p.lever.x, p.lever.y, p.well.z) end
                out.gate_reach = reach(p.floodgate.x, p.floodgate.y, p.intake_z or p.cistern.z)
            end)
            out.link_why = d.link_why
            -- (0.104.143) with the elevation the game's screen shows (e)
            out.lever_at = p.lever and {x = p.lever.x, y = p.lever.y, z = p.well.z, e = ez(p.well.z)} or nil
            out.gate_at = {x = p.floodgate.x, y = p.floodgate.y, z = p.intake_z or p.cistern.z, e = ez(p.intake_z or p.cistern.z)}
            pcall(function()
                for _, lid in ipairs(reqscript('ai-gates').lever_links()[d.gate_id] or {}) do
                    if lid == d.lever_id then out.linked = true end
                end
            end)
        end
        -- (0.94.1) counted as the lever's link takes them (ai-gates), with
        -- what holds the ones it can't use
        local okg, mc = pcall(function() return reqscript('ai-gates').mechanism_counts() end)
        if okg and mc then
            out.mechanisms_free, out.mechanisms_reserved = mc.usable, mc.reserved
            if next(mc.why) then out.mechanisms_held = mc.why end
        else
            out.mechanisms_free, out.mechanisms_reserved = count_items('TRAPPARTS')
        end
    end
    -- (fix148 W1) what a waiting step waits on, as the step reads it: the brain
    -- doesn't ask while it only waits (C: "being dug: N tiles left", "being
    -- built", "being linked" 163 times in 7 h); the stuck sweep is the net
    pcall(function()
        if d.stage == 'digging' then
            -- (0.118y) one to be given up for another plan: no count, so the brain asks the step now, not once it is dug
            local m = cistern_gate_mend(d, true)
            if not (m and m.replan) then out.dig_left = cistern_dig_left(d) end
        elseif d.stage == 'hole' then
            local th = tile_info(p.well.x, p.well.y, p.well.z)
            out.dig_left = (th and th.shape ~= 'EMPTY' and th.shape ~= 'RAMP_TOP') and 1 or 0
        elseif d.stage == 'well' then
            local w = building_info(p.well.x, p.well.y, p.well.z, 'Well')
            if w then out.well_built = w.built and true or false end      -- (0.118y) gone: not told, so the step is asked and places it
        end
        if (out.dig_left or 0) > 0 and reqscript('ai-waterworks').marks_again() then
            local n = #cistern_unmarked(d)
            out.dig_again = n > 0 and n or nil                  -- (0.118y) the step is asked: it marks them again
        end
    end)
    -- (fix148 W3) the source gone beside the plug before any water came in:
    -- how many days so far (only while it is still gone), dead past
    -- CISTERN_DRY_DAYS (the brain retires it then, as for a leak)
    pcall(function()
        local since = math.tointeger(d.source_gone_since)
        if since and not p.river then
            local src = tile_info(p.water.x, p.water.y, p.intake_z or p.cistern.z)
            if not still_water(src) and not (src and src.material == 'FROZEN_LIQUID') then      -- (0.118y) ice is no source gone
                local days = math.max(0, (game_tick() - since) // 1200)
                out.source_gone = days
                out.source_dead = days >= CISTERN_DRY_DAYS or nil
            end
        end
    end)
    -- (0.118y) the plug dig-now left, down a shaft: how often, what was seen, and whether it can never dig it (a tree's
    -- root, a built wall; or, whatever it is, not in PLUG_TRIES): the brain retires it then, no water has come in
    pcall(function()
        if d.stage ~= 'opening' or type(d.plug_fail) ~= 'table' then return end
        local t = tile_info(p.plug.x, p.plug.y, p.intake_z or p.cistern.z)
        out.plug_fail = {n = math.tointeger(d.plug_fail.n), why = d.plug_fail.why,
                         dead = t and t.shape == 'WALL' and (PLUG_UNDUG[t.material] or (math.tointeger(d.plug_fail.n) or 0) >= PLUG_TRIES) or nil}
    end)
    -- (fix148 W3) whether the floodgate has a lever the AI can pull (the refill
    -- needs one); (0.109.2) by the link itself, at every stage past the linking,
    -- and what the relink waits for (its parts counted as in the linking stage)
    if CISTERN_LINKED_STAGES[d.stage] then
        local lk = cistern_lever_link(d, gate)
        out.lever_linked = lk.linked
        if not lk.linked then
            out.link_pending = lk.pending
            local lever = p.lever and building_info(p.lever.x, p.lever.y, p.well.z, 'Trap')
            out.lever = lever and (lever.built and 'built' or 'planned') or nil
            local at = math.tointeger(d.relink_at)
            if at then
                out.relinks = math.tointeger(d.relinks) or 0
                out.relink_days = math.max(0, (game_tick() - at) // 1200)
            end
            pcall(function()
                local mc = reqscript('ai-gates').mechanism_counts()
                out.mechanisms_free, out.mechanisms_reserved = mc.usable, mc.reserved
                if next(mc.why) then out.mechanisms_held = mc.why end
            end)
        end
    end
    -- (fix148 W3) the cisterns the AI retired itself, and its cap: past it a
    -- retire is refused, so the brain stops asking and tells the player once
    pcall(function()
        local n = 0
        for _, r in ipairs(site_get(CISTERN_KEY .. '/retired', {})) do if r.by_ai then n = n + 1 end end
        out.retired_by_ai, out.retire_max = n, CISTERN_RETIRE_MAX
    end)
    return out
end

-- Shut the cistern's floodgate now (a flood in the fort), whatever the stage.
-- (0.105.35) nothing waits for the player. The brain retires a cistern that
-- leaked twice, whose gap the game won't let the AI close, or whose lever
-- won't stay linked: its floodgate shut at once (when a lever is linked), the
-- cistern put with the retired ones (its tiles' items stay forbidden) and
-- the next one planned afresh (its dug room no longer counts as solid rock).
-- At most CISTERN_RETIRE_MAX retired so; a dry run changes nothing.
CISTERN_RETIRE_MAX = 3
function cistern_retire(dry_run, why)
    local d = cistern_data()
    if not d then return {ok = false, rejected = true, error = 'no cistern to retire'} end
    local old = site_get(CISTERN_KEY .. '/retired', {})
    local by_ai = 0
    for _, r in ipairs(old) do if r.by_ai then by_ai = by_ai + 1 end end
    local p = d.plan
    local gate = building_info(p.floodgate.x, p.floodgate.y, p.intake_z or p.cistern.z, 'Floodgate')
    if by_ai >= CISTERN_RETIRE_MAX then
        -- (v35 nit) its floodgate shut, as said (not on a dry run)
        local shut = gate and gate.built and not cistern_gate_states(p, gate)
        if not dry_run and cistern_gate_states(p, gate) and (d.lever_id or p.gate2) then
            if d.lever_id and lever_pull_pending(d.lever_id) then cancel_lever_pulls(d.lever_id) end
            shut = cistern_feed_pull(d, true, true) and true or false
        end
        return {ok = false, rejected = true,
                error = ('the AI has retired %d cisterns already: this one is left as it is, its floodgate %s')
                        :format(by_ai, shut and 'shut' or 'not shut (no lever linked to it)')}
    end
    -- (0.105.36 D3) retired only with its floodgate shut (as the first-design
    -- retire): nothing watches that floodgate once it is retired
    if not p.gate2 and gate and gate.built and not gate.closed and not d.lever_id then
        return {ok = false, rejected = true, needs_player = true,
                error = 'the cistern\'s floodgate is open and no lever is linked to it: the AI can\'t shut it, so it '
                        .. 'is not retired (it keeps watching it); shut it by hand'}
    end
    if dry_run then return {ok = true, dry_run = true, retire = true} end
    if p.gate2 or cistern_gate_states(p, gate) then
        if d.lever_id and lever_pull_pending(d.lever_id) then cancel_lever_pulls(d.lever_id) end
        local okp, out = cistern_feed_pull(d, true, true)
        local g2 = building_info(p.floodgate.x, p.floodgate.y, p.intake_z or p.cistern.z, 'Floodgate')
        if (p.gate2 and cistern_gate_states(p, g2)) or (not okp and not (g2 and g2.closed)) then
            return {ok = false, error = 'the cistern\'s floodgate would not shut (lever pull failed: '
                        .. tostring(out) .. '): it is not retired until it is shut'}
        end
    end
    -- (0.118y) shut, and a dwarf on his way to open it: nobody watches it from now on
    if gate and gate.closed and d.lever_id and lever_pull_pending(d.lever_id) then cancel_lever_pulls(d.lever_id) end
    table.insert(old, {cistern = p.cistern, source = p.source, tunnel_path = p.tunnel_path, intake_z = p.intake_z,
                       shaft = p.shaft, drain = p.drain, why = type(why) == 'string' and why:sub(1, 120) or 'retired by the AI',
                       by_ai = true, at = game_tick()})
    site_put(CISTERN_KEY .. '/retired', old)
    site_put(CISTERN_KEY, {})
    return {ok = true, stage = 'retired', retired = true,
            error = 'the cistern retired (' .. (why or 'by the AI') .. '), its floodgate shut: another is planned next'}
end

-- (0.105.35) the lever's link lost 3 times: asked for afresh (another 3
-- tries), CISTERN_RELINK_MAX rounds at most; a dry run changes nothing
CISTERN_RELINK_MAX = 2

-- (0.109.2) The same past the linking stage (done, or its water coming in): a
-- toppled lever, or a link that went with it, left the floodgate as it stood for
-- good (the brain only noted it). One step a call: another lever that works this
-- gate alone is taken over; the lever placed again; linked once built. The brain
-- paces a link lost again by relinks and relink_at. No water moves here.
local function relink_built(d, dry_run)
    local p = d.plan
    local gate = building_info(p.floodgate.x, p.floodgate.y, p.intake_z or p.cistern.z, 'Floodgate')
    if not gate then return {ok = false, rejected = true, error = 'the cistern\'s floodgate itself is gone: nothing to link'} end
    local function wait(why) return {ok = false, rejected = true, waiting = true, stage = d.stage, error = why} end
    if not gate.built then return wait('the cistern\'s floodgate is being built') end
    local lk = cistern_lever_link(d, gate)
    if lk.linked then return {ok = false, rejected = true, nothing_to_do = true, error = 'the cistern\'s lever is linked already'} end
    if lk.id then
        if dry_run then return {ok = true, dry_run = true, relink = true} end
        d.lever_id, d.gate_id = lk.id, gate.id
        save_cistern(d)
        return {ok = true, stage = d.stage, relink = true, lever_id = lk.id, taken_over = true}
    end
    if lk.pending and not dry_run then pcall(function() reqscript('ai-feat-donow').lever_work(d.lever_id) end) end      -- (0.118: one from before too)
    if lk.pending then return wait('the lever is being linked to the floodgate') end
    local lever = p.lever and building_info(p.lever.x, p.lever.y, p.well.z, 'Trap')
    if lever and not lever.built then return wait('the cistern\'s lever is being built') end
    if dry_run then return {ok = true, dry_run = true, relink = true} end
    if not lever then
        local lv = p.lever or cistern_lever_spot(p.well.x, p.well.y, p.well.z)
        if not lv then return {ok = false, rejected = true, error = 'no free floor for the lever near the well (2-3 tiles from it)'} end
        if not designate({{x = lv.x, y = lv.y, text = 'Tl'}}, p.well.z, 'build') then
            p.lever = nil                 -- something else stands there now: another spot next time
            save_cistern(d)
            return {ok = false, error = 'the game would not place the cistern\'s lever'}
        end
        p.lever = lv
        save_cistern(d)
        return {ok = true, stage = d.stage, relink = true, placed = 'lever'}
    end
    local r = reqscript('ai-gates').link_lever(lever.id, gate.id, false)
    if not r.ok then return r end
    local now_t, at = game_tick(), math.tointeger(d.relink_at)
    d.relinks = (at and now_t - at < 336 * 1200) and (math.tointeger(d.relinks) or 0) + 1 or 1
    d.lever_id, d.gate_id, d.relink_at = lever.id, gate.id, now_t
    save_cistern(d)
    return {ok = true, stage = d.stage, relink = true, linking = true, relinks = d.relinks}
end

function cistern_relink(dry_run)
    local d = cistern_data()
    if d and CISTERN_LINKED_STAGES[d.stage] then return relink_built(d, dry_run) end
    if not d or d.stage ~= 'linking' then return {ok = false, rejected = true, error = 'no cistern lever being linked'} end
    local rounds = math.tointeger(d.relink_rounds) or 0
    if rounds >= CISTERN_RELINK_MAX then
        return {ok = false, rejected = true, error = 'the lever link was asked afresh ' .. rounds .. ' times already'}
    end
    if dry_run then return {ok = true, dry_run = true, relink = true} end
    d.relinks, d.relink_rounds = 0, rounds + 1
    save_cistern(d)
    return {ok = true, stage = d.stage, relink = true,
            error = ('the lever link asked for afresh (round %d of %d)'):format(rounds + 1, CISTERN_RELINK_MAX)}
end

function cistern_shut(dry_run)
    local d = cistern_data()
    if not d or not (d.lever_id or d.plan.gate2) then return {ok = false, rejected = true, error = 'no cistern lever linked yet'} end
    local p = d.plan
    local gate = building_info(p.floodgate.x, p.floodgate.y, p.intake_z or p.cistern.z, 'Floodgate')
    -- (0.105.33 L5) a refill or shut pull queued for a dwarf is taken away
    -- first: walked to after the instant shut, it would open the gate again
    local pending = lever_pull_pending(d.lever_id)
    if not p.gate2 and gate and gate.closed and pending then
        if dry_run then return {ok = true, dry_run = true, cancel_pull = true} end
        local n = cancel_lever_pulls(d.lever_id)
        return {ok = n > 0, shut = true, cancelled_pulls = n,
                error = n == 0 and 'the pull queued on the lever could not be taken away' or nil}
    end
    if not p.gate2 and (not gate or gate.closed) then
        return {ok = false, rejected = true, error = 'the floodgate is already shut'}
    end
    -- (0.109.2) a pull on a lever that no longer drives it would answer "shut" and shut nothing
    if not p.gate2 and CISTERN_LINKED_STAGES[d.stage] and not cistern_lever_link(d, gate).linked then
        return {ok = false, rejected = true, no_lever = true, error = 'no cistern lever linked now: it is linked again first'}
    end
    if dry_run then return {ok = true, dry_run = true} end
    if pending then cancel_lever_pulls(d.lever_id) end
    -- (0.100, review) at once: a queued pull waits for a dwarf to wade to
    -- the lever, and the planner asks again every cycle while dwarves are wet
    -- (0.109.2) the leak that asked for it booked as the step's guard does (once), so
    -- a second one still retires the cistern
    local leak
    if CISTERN_LINKED_STAGES[d.stage] then
        local okl, at = pcall(cistern_leak_at, p)
        leak = okl and at or nil
    end
    if leak then
        if not d.leak then d.leaks = (math.tointeger(d.leaks) or 0) + 1 end
        d.leak = leak
        save_cistern(d)
    end
    local ok, out = cistern_feed_pull(d, true, true)
    return {ok = ok, shut = ok, instant = true, leak = leak, error = not ok and out or nil}
end

-- (0.118y) Old plans turned right behind their floodgate, on the tile off the shaft's (or the room's) corner, and water
-- goes over a corner: shut, that gate only slows it. A wall there would shut the water off for good (it is the way in
-- itself), so the gate goes further down the tunnel, to the first tile where it holds.
--
-- Does a gate on the way's i-th tile part the water from the room (or shaft)? No tile past it touches one before it.
function cistern_gate_holds(p, i)
    local path, c, s = p.tunnel_path or {}, p.cistern, p.shaft
    if i < 1 or i >= #path then return false end          -- (the last tile is the plug)
    for k = i + 1, #path do
        local x, y = path[k].x, path[k].y
        if type(s) == 'table' then
            if math.abs(x - s.x) <= 1 and math.abs(y - s.y) <= 1 then return false end
        elseif x >= c.x1 - 1 and x <= c.x2 + 1 and y >= c.y1 - 1 and y <= c.y2 + 1 then
            return false
        end
        for j = 1, i - 1 do
            if math.abs(x - path[j].x) <= 1 and math.abs(y - path[j].y) <= 1 then return false end
        end
    end
    return true
end

-- The tile for the floodgate: the planned one where it holds, else the first that does; nil: none (a way too short).
-- Second answer: is that another tile than the planned one?
function cistern_gate_spot(p)
    local path = p.tunnel_path or {}
    for i = 1, #path - 1 do
        if path[i].x == p.floodgate.x and path[i].y == p.floodgate.y and cistern_gate_holds(p, i) then return path[i], false end
    end
    -- (0.118z) the first that holds ends it: every report asks, and all of a tunnel of 190 tiles is a million looks
    for i = 1, #path - 1 do
        if cistern_gate_holds(p, i) then return path[i], true end
    end
    return nil, false
end

-- One look a step while the cistern is dug and its gate built, never once the lever is linked or water may be in. The
-- step's answer, or nil: go on as before (nothing to mend, or nothing that can be mended here).
--   digging    the gate is only a mark on the plan: moved. No tile holds and not one tile dug: another plan
--   building   a gate that no lever works is taken down and placed there, the plug still rock and the tile dug and dry
CISTERN_GATE_MEND = true
function cistern_gate_mend(d, dry_run)
    if not (CISTERN_GATE_MEND and CISTERN_GATE_HOLDS) or (d.stage ~= 'digging' and d.stage ~= 'building') then return nil end
    local p = d.plan
    local spot, other = cistern_gate_spot(p)
    if spot and not other then return nil end
    local z, zi = p.cistern.z, p.intake_z or p.cistern.z
    if d.stage == 'digging' then
        if spot then
            if not dry_run then p.floodgate = {x = spot.x, y = spot.y}; save_cistern(d) end
            return nil
        end
        local cells = {{x = p.well.x, y = p.well.y, z = p.well.z}}
        local function rock(x, y, zz)
            table.insert(cells, {x = x, y = y, z = zz})
            local t = tile_info(x, y, zz)
            return t ~= nil and t.shape == 'WALL'
        end
        for _, c in ipairs(room_tiles(p.cistern)) do if not rock(c.x, c.y, z) then return nil end end
        for _, q in ipairs(p.tunnel_path) do if not rock(q.x, q.y, zi) then return nil end end
        if p.shaft then for zz = z, zi do if not rock(p.shaft.x, p.shaft.y, zz) then return nil end end end
        local top = tile_info(p.well.x, p.well.y, p.well.z)
        if not top or top.shape ~= 'FLOOR' then return nil end
        if dry_run then return {ok = true, dry_run = true, replan = true} end
        local okw = pcall(function()
            local W = reqscript('ai-waterworks')
            W.undesignate(cells)
            W.cancel_dig_jobs(cells)
            job_tiles(true)
        end)
        if not okw then return nil end
        site_put(CISTERN_KEY, {})
        CISTERN_SEARCH = nil
        return {ok = true, stage = 'replan', replan = true,
                error = 'the planned cistern\'s floodgate would not hold (the water goes round it over a corner) and nothing is dug yet: another is planned'}
    end
    if not spot then return nil end
    local plug, t = tile_info(p.plug.x, p.plug.y, zi), tile_info(spot.x, spot.y, zi)
    if not (plug and plug.shape == 'WALL' and t and t.shape == 'FLOOR' and not t.liquid and not t.building) then return nil end
    local gate = building_info(p.floodgate.x, p.floodgate.y, zi, 'Floodgate')
    if gate then
        local okl, links = pcall(function() return reqscript('ai-gates').lever_links()[gate.id] or {} end)
        if not okl or #links > 0 then return nil end          -- (somebody's lever works it, or it can't be read)
        if dry_run then return {ok = true, dry_run = true, stage = 'building', gate_moves = true} end
        pcall(function()
            local b = dfhack.buildings.findAtTile(xyz2pos(p.floodgate.x, p.floodgate.y, zi))
            if not dfhack.buildings.markedForRemoval(b) then dfhack.buildings.deconstruct(b) end
        end)
        if building_info(p.floodgate.x, p.floodgate.y, zi, 'Floodgate') then
            return {ok = false, rejected = true, waiting = true, stage = d.stage, gate_moves = true,
                    error = 'the cistern\'s floodgate is taken down: water would go round it over the corner; it is placed further down the tunnel'}
        end
    end
    if dry_run then return {ok = true, dry_run = true, stage = 'building', gate_moves = true} end
    if not designate({{x = spot.x, y = spot.y, text = 'x'}}, zi, 'build') then
        return {ok = false, error = 'the game would not place the cistern\'s floodgate further down its tunnel'}
    end
    p.floodgate = {x = spot.x, y = spot.y}
    save_cistern(d)
    return {ok = true, stage = d.stage, gate_moved = true}
end

-- (0.104.0) The cistern's room and its tunnel (all but the plug), the tiles
-- the water fills first.
function cistern_inside(p, z)
    local out = room_tiles(p.cistern)
    for i = 1, #p.tunnel_path - 1 do table.insert(out, {x = p.tunnel_path[i].x, y = p.tunnel_path[i].y}) end
    return out
end

-- (0.104.145) The tunnel's tiles (all but the plug), on the source's level.
function cistern_way(p)
    local out = {}
    for i = 1, #(p.tunnel_path or {}) - 1 do table.insert(out, {x = p.tunnel_path[i].x, y = p.tunnel_path[i].y}) end
    return out
end

-- How many living creatures stand on these tiles of level z. (0.111) ours: the fort's own dwarves alone (once water was
-- let in, the lake's fish swim in the reserve).
function units_on_tiles(tiles, z, ours)
    local set = {}
    for _, t in ipairs(tiles) do set[t.x .. ',' .. t.y] = true end
    local n = 0
    pcall(function()
        for _, u in ipairs(df.global.world.units.active) do
            if u.pos.z == z and set[u.pos.x .. ',' .. u.pos.y] and not dfhack.units.isDead(u)
                    and (not ours or dfhack.units.isCitizen(u, true) or dfhack.units.isResident ~= nil and dfhack.units.isResident(u, true)) then n = n + 1 end
        end
    end)
    return n
end

-- Items lying on these tiles of level z forbidden (nobody fetches them); how many.
function forbid_items_on(tiles, z)
    local n = 0
    for _, t in ipairs(tiles) do
        pcall(function()
            local block = dfhack.maps.getTileBlock(xyz2pos(t.x, t.y, z))
            if not block then return end
            for _, id in ipairs(block.items) do
                local it = df.item.find(id)
                if it and it.pos.x == t.x and it.pos.y == t.y and it.pos.z == z and it.flags.on_ground then
                    if not it.flags.forbid then it.flags.forbid = true; n = n + 1 end
                end
            end
        end)
    end
    return n
end

-- (0.104.168) THE PLAYER'S RULE: what the AI can set up in the game it does
-- itself. Teacheroar's cistern waited 20+ steps on "the cistern's shaft is
-- open at x105 y128" for the player to wall it. Now the AI builds the wall
-- (or, over the room, the tunnel and the shaft's top, a floor) at each open
-- spot itself, but never:
--   - in water, on a building, or on a stair or a ramp (a way up or down the
--     dwarves may walk: the player decides those);
--   - where the wall would cut a way: the open tile's walkable neighbours
--     (the cistern's own tiles left out) must still meet round it without it;
--   - with anyone on the tile, or in a hollow the wall would close off (a
--     pocket with no way off its level but through the gap).
-- Any open tile beside the shaft, the tunnel or the room lets the water out
-- (the shaft and tunnel are under pressure), so every gap is one to close.
CISTERN_GAP_WALL_ON = {FLOOR = true, EMPTY = true, PEBBLES = true, BOULDER = true, SHRUB = true, SAPLING = true}
CISTERN_GAP_POCKET_MAX = 400       -- tiles looked at beyond a gap
-- (0.104.168, review) ground a dwarf can stand on (open air and deep water are not)
CISTERN_STANDABLE = {FLOOR = true, PEBBLES = true, BOULDER = true, SHRUB = true, SAPLING = true, TWIG = true,
                     STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true, RAMP = true, RAMP_TOP = true,
                     BROOK_BED = true}
-- ...and of those, the ways off the level
CISTERN_WAY_OFF = {STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true, RAMP = true, RAMP_TOP = true}
local function standable(t)
    return t ~= nil and CISTERN_STANDABLE[tostring(t.shape)] == true and not (t.liquid and (t.depth or 0) >= 4)
end

-- Is a construction (a wall or floor being built, by the AI or the player) on this tile?
function construction_at(x, y, z)
    local ok, yes = pcall(function()
        local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
        return b ~= nil and b:getType() == df.building_type.Construction
    end)
    return ok and yes == true
end

-- Can the AI close this gap, and how: 'build' (with the quickfort text),
-- 'building' (its construction already placed), 'wait' (someone is in the
-- way) or 'no' (the player's), with why. (0.104.168, review) `recheck`: the
-- AI's own wall is placed and waits for a builder: is it still safe to finish?
function cistern_gap_plan(p, g, inside_set, recheck)
    local t = tile_info(g.x, g.y, g.z)
    if not t then return 'no', 'off the map' end
    if t.liquid then return 'no', 'water stands there' end
    if t.building and not recheck then return 'building', 'a construction or building stands there' end
    if not g.fix then return 'no', 'only a stair or a dug way can be there' end
    local sh = tostring(t.shape)
    if g.fix == 'floor' and sh ~= 'EMPTY' then
        return 'no', ('it is %s (a way the dwarves walk, or nothing a floor can be built on)'):format(sh:lower())
    end
    if g.fix == 'wall' and not CISTERN_GAP_WALL_ON[sh] then
        return 'no', ('it is %s (a way up or down the dwarves may walk)'):format(sh:lower())
    end
    if units_on_tiles({{x = g.x, y = g.y}}, g.z) > 0 then return 'wait', 'a creature stands there' end
    if g.fix == 'wall' then
        -- the gap's open neighbours on its level, the cistern's own tiles left out
        local function key(x, y) return x .. ',' .. y end
        -- (0.104.168, review) only ground a dwarf can stand on: never through open air or deep water
        local function open_at(x, y)
            if x == g.x and y == g.y then return false end
            if inside_set[key(x, y) .. ',' .. g.z] then return false end
            return standable(tile_info(x, y, g.z))
        end
        local starts = {}
        for _, e in ipairs(DIR8) do
            if open_at(g.x + e[1], g.y + e[2]) then table.insert(starts, {x = g.x + e[1], y = g.y + e[2]}) end
        end
        if #starts > 0 then
            -- one walk from the first neighbour: it must meet every other one
            -- (else the wall cuts a way), and if it ends small with no way off
            -- the level it is a hollow: nobody may be in it
            local seen, queue, tiles, way_off, capped_ = {[key(starts[1].x, starts[1].y)] = true}, {starts[1]}, {}, false, false
            local i = 1
            while i <= #queue do
                local q = queue[i]; i = i + 1
                table.insert(tiles, q)
                if #tiles > CISTERN_GAP_POCKET_MAX then capped_ = true break end
                -- a way off the level: a stair or a ramp, or the surface's open ground
                -- (never a channel or open air: no dwarf walks off through it)
                local qt = tile_info(q.x, q.y, g.z)
                if qt and (CISTERN_WAY_OFF[tostring(qt.shape)] or qt.outside) then
                    way_off = true
                end
                for _, e in ipairs(DIR8) do
                    local nx, ny = q.x + e[1], q.y + e[2]
                    if not seen[key(nx, ny)] and open_at(nx, ny) then
                        seen[key(nx, ny)] = true
                        table.insert(queue, {x = nx, y = ny})
                    end
                end
            end
            for _, s0 in ipairs(starts) do
                if not seen[key(s0.x, s0.y)] then
                    return 'no', capped_ and 'a wall there could cut a way the dwarves walk'
                                         or 'a wall there would cut a way the dwarves walk'
                end
            end
            -- (0.104.168, review) past the tiles looked at, unsure: only safe with
            -- a way off the level found (then it is no hollow); else the player's
            if capped_ and not way_off then
                return 'no', 'too much ground beyond it to be sure the wall shuts nobody in'
            end
            if not way_off and units_on_tiles(tiles, g.z) > 0 then
                return 'wait', 'someone is in the hollow beyond it (the wall would shut them in)'
            end
        end
    end
    return 'build', g.fix == 'wall' and 'Cw' or 'Cf'
end

-- (0.104.168, review) Take back a wall the AI placed that isn't built yet.
function cancel_construction(x, y, z)
    local ok, done = pcall(function()
        local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
        if not b or b:getType() ~= df.building_type.Construction then return false end
        if b:getBuildStage() >= b:getMaxBuildStage() then return false end
        return dfhack.buildings.deconstruct(b)
    end)
    return ok and done and true or false
end

-- Close what the AI can of the cistern's gaps (cistern_sealed's list).
-- Returns the step's answer: a wait while walls/floors are being built, or
-- needs_player (with why) for a gap the AI must leave to the player.
function cistern_close_gaps(d, p, gaps, dry_run, save)
    local c, z = p.cistern, p.cistern.z
    local zi = p.intake_z or z
    local inside_set = {}
    for yy = c.y1, c.y2 do for xx = c.x1, c.x2 do inside_set[xx .. ',' .. yy .. ',' .. z] = true end end
    for _, t in ipairs(p.tunnel_path or {}) do inside_set[t.x .. ',' .. t.y .. ',' .. zi] = true end
    if p.shaft then for zz = z, zi do inside_set[p.shaft.x .. ',' .. p.shaft.y .. ',' .. zz] = true end end
    if p.drain then
        for _, part in ipairs({p.drain.overflow, p.drain.drain, p.drain.basin}) do
            for _, cell in ipairs(part) do inside_set[cell.x .. ',' .. cell.y .. ',' .. cell.z] = true end
        end
    end
    local placed, building, waiting, refused = {}, 0, nil, nil
    local by_z = {}
    for _, g in ipairs(gaps or {}) do
        local how, what = cistern_gap_plan(p, g, inside_set)
        local mine = (d.sealing and d.sealing[g.x .. ',' .. g.y .. ',' .. g.z]) or construction_at(g.x, g.y, g.z)
        if how == 'building' and mine then
            -- (0.104.168, review) still safe to finish? Someone gone into the
            -- hollow behind it since: the wall is taken back
            -- (one only passing over the tile: DF waits for it to step off itself)
            local how2, what2 = cistern_gap_plan(p, g, inside_set, true)
            if how2 == 'wait' and tostring(what2):find('hollow') then
                if not dry_run and cancel_construction(g.x, g.y, g.z) then
                    if d.sealing then d.sealing[g.x .. ',' .. g.y .. ',' .. g.z] = nil end
                end
                waiting = waiting or (g.words .. ': ' .. what2 .. '; the wall placed there is taken back')
            else
                building = building + 1
            end
        elseif how == 'building' or how == 'no' then
            refused = refused or (g.words .. ': ' .. what)
        elseif how == 'wait' then
            waiting = waiting or (g.words .. ': ' .. what)
        else
            by_z[g.z] = by_z[g.z] or {}
            table.insert(by_z[g.z], {x = g.x, y = g.y, z = g.z, text = what, g = g})
        end
    end
    for zz, cells in pairs(by_z) do
        for _, cell in ipairs(cells) do
            if dry_run or designate({{x = cell.x, y = cell.y, text = cell.text}}, zz, 'build') then
                table.insert(placed, cell)
            else
                refused = refused or (cell.g.words .. ': the game would not place a '
                                      .. (cell.text == 'Cw' and 'wall' or 'floor') .. ' there')
            end
        end
    end
    if not dry_run then
        d.sealing = d.sealing or {}
        for _, cell in ipairs(placed) do d.sealing[cell.x .. ',' .. cell.y .. ',' .. cell.z] = cell.text end
        d.unsealed_why = refused
        d.unsealed_refusals = refused and ((math.tointeger(d.unsealed_refusals) or 0) + 1) or nil   -- (0.105.35)
        d.unsealed = gaps and gaps[1] and gaps[1].words or d.unsealed
        save(d)
    end
    local walls, floors = 0, 0
    for _, cell in ipairs(placed) do if cell.text == 'Cw' then walls = walls + 1 else floors = floors + 1 end end
    local words = {}
    if walls > 0 then table.insert(words, walls .. ' wall(s)') end
    if floors > 0 then table.insert(words, floors .. ' floor(s)') end
    local where = gaps and gaps[1] and gaps[1].words or '?'
    if refused then
        return {ok = false, rejected = true, needs_player = true, unsealed = where,
                unsealed_why = refused, walls = walls, floors = floors, dry_run = dry_run or nil,
                error = 'the cistern is not closed where the water goes (' .. refused .. '): the AI can\'t close that itself'}
    end
    if #placed > 0 then
        return {ok = true, stage = d.stage, sealing = true, walls = walls, floors = floors, dry_run = dry_run or nil,
                error = ('the cistern is not closed where the water goes (%s): the AI builds %s there first')
                        :format(where, table.concat(words, ' and '))}
    end
    return {ok = false, rejected = true, waiting = true, stage = d.stage, unsealed = where,
            error = 'the cistern is not closed where the water goes (' .. where .. '): '
                    .. (waiting or (building .. ' wall(s)/floor(s) the AI placed are being built'))}
end

-- (r8) The top-level locals ai-builder-cistern-step.lua uses, handed on:
CISTERN_PART_LOCALS.save_cistern, CISTERN_PART_LOCALS.game_tick, CISTERN_PART_LOCALS.room_tiles = save_cistern, game_tick, room_tiles
CISTERN_PART_LOCALS.building_info, CISTERN_PART_LOCALS.path_words = building_info, path_words
