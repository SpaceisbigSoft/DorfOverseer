-- ai-bridge-actions-fort: the action handlers for work-order libraries, webs, the census,
-- gates, the game left unattended, the shelter, prisoners, pastures, the
-- army, stairwells, labour, farms and bed rest (the kitchen: ai-bridge-actions-kitchen).
--
-- A part of ai-bridge.lua (r6, split out of ai-bridge-actions.lua when it was 204 KB),
-- loaded by it after ai-bridge-actions into its own environment, as every part: what
-- is global here is the bridge's (reachable as reqscript('ai-bridge').<name>),
-- and the bridge's shared helpers are at hand. The few local helpers the
-- other ai-bridge-actions files share with this one come from ACTIONS_PART_LOCALS. Not a
-- command of its own.

if not BRIDGE_VERSION then qerror('ai-bridge-actions-fort is a part of ai-bridge; run ai-bridge') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-bridge-actions-fort'] = '0.110.0'   -- bumped with BRIDGE_VERSION

-- DFHack's own work-order libraries (conditioned orders, e.g. smelting
-- whenever bars run low). Only these ones.
local ORDER_LIBRARIES = {smelting = true, rockstock = true}

function act_import_orders(a)
    if not ORDER_LIBRARIES[a.library] then
        return reject('library must be one of: ' .. table.concat(sorted_keys(ORDER_LIBRARIES), ', '))
    end
    local before = #df.global.world.manager_orders.all
    local out, rv = dfhack.run_command_silent('orders', 'import', 'library/' .. a.library)
    if rv ~= CR_OK then
        return {ok = false, error = ('orders import failed: %s'):format((out or ''):gsub('%s+$', ''))}
    end
    return {ok = true, library = a.library, added = #df.global.world.manager_orders.all - before}
end

-- (0.105.3) B (2 Nov): 5,530 spider webs on the ground, a third of the
-- 17,471 items, the game at 1-3 FPS. Only the loose webs outside the fort's
-- areas go (no creature stuck in them, not forbidden, owned, carried or in
-- a building; lua/ai-census.lua remove_webs), up to `max` a call (default
-- 2,000), so one call stays quick. Webs near the fort stay for the weavers.
function act_remove_webs(a)
    local n = int_in(a.max or 2000, 1, 5000)
    if not n then return reject('remove_webs needs max 1-5000') end
    return reqscript('ai-census').remove_webs(n, a.dry_run == true, a.hidden == true)
end

-- (0.104.158) Dead units scrubbed from the active list by DFHack's own
-- fix/dead-units (slaughtered animals, nameless and foreign dead, kept a
-- month; never the fort's own race). Teacheroar, 1 Nov: 7,322 of 8,627 units
-- on the list dead (2,565 ducks, 950 geese, 680 dogs), the game at 17 FPS.
function act_scrub_dead_units(a)
    if not dfhack.findScript('fix/dead-units') then
        return {ok = false, error = 'DFHack has no fix/dead-units script in this version'}
    end
    local before = #df.global.world.units.active
    if a.dry_run then return {ok = true, dry_run = true, units = before} end
    local out, rv = dfhack.run_command_silent('fix/dead-units', '--active', '-q')
    if rv ~= CR_OK then return {ok = false, error = 'fix/dead-units failed: ' .. tostring(out):sub(1, 160)} end
    local removed = before - #df.global.world.units.active
    -- (r9) the cleanup report's dead counts made true now (lua/ai-cleanup.lua
    -- recount_dead): its last pass still counted the dead scrubbed here, and
    -- cleanup_dead_units was asked for them and refused 5 times in 5
    pcall(function() reqscript('ai-cleanup').recount_dead() end)
    if removed <= 0 then return {ok = false, rejected = true, error = 'no dead unit old enough to scrub'} end
    return {ok = true, removed = removed, units = #df.global.world.units.active}
end

-- (0.104.113) What fills the map, read only (lua/ai-census.lua).
function act_census(a)
    return reqscript('ai-census').census()
end

-- (0.104.108) Areas on one level joined by a corridor (lua/ai-joins.lua).
function act_join_levels(a)
    return reqscript('ai-joins').join_levels(a.dry_run == true)
end

-- The fort's entrances and their gates (lua/ai-gates.lua).
function act_scan_entrances(a)
    local t0 = os.clock()
    local r = reqscript('ai-gates').scan(abs_tick())
    r.ok, r.ms = true, math.floor((os.clock() - t0) * 1000)
    return r
end

function act_build_gate_doors(a)
    -- (0.105.138 G3) a cavern junction's hatch or door (lua/ai-cavern-junctions.lua): x, y, z, build;
    -- (0.105.140 G5) or a through stair's cavern-side wall or door
    if a.entrance_id == nil and a.x ~= nil then
        if a.build ~= nil and not ({hatch = true, door = true, wall = true})[a.build] then
            return reject('build_gate_doors build is hatch, door or wall')
        end
        return reqscript('ai-cavern-junctions').build_gate(a)
    end
    local id = whole_number(a.entrance_id)
    if not id then return reject('build_gate_doors needs entrance_id') end
    return reqscript('ai-gates').build_doors(id)
end

-- (0.105.30) wagon: the underground depot's road, a 3-wide drawbridge; sealed: a cavern opening walled for good (the Hermit)
local GATE_STYLES = {plain = true, narrow = true, fortified = true, gatehouse = true, grand = true, drawbridge = true,
                     wagon = true, sealed = true}

function act_fortify_entrance(a)
    local id = whole_number(a.entrance_id)
    if not id then return reject('fortify_entrance needs entrance_id') end
    if not GATE_STYLES[a.style] then return reject('fortify_entrance needs style plain|narrow|fortified|gatehouse|grand|drawbridge|wagon|sealed') end
    return reqscript('ai-gates').fortify(id, a.style)
end

-- A fresh embark: the fort's first staircase (lua/ai-builder.lua found_fort).
function act_found_fort(a)
    -- (0.112) stairsite_ice_on when no site is asked for (else stair_site sets it)
    if type(a.site) ~= 'table' then pcall(function() reqscript('ai-ice').ICE_GROUND_ON = a.ice ~= false end) end
    return reqscript('ai-builder').found_fort(a.dry_run == true, a.wide == true,   -- (0.105.35) wide: further out
                                             type(a.site) == 'table' and a.site or nil, a.keep_shaft == true,   -- (0.120) keep_shaft: ground for a second staircase
                                             a.wide_stair == true)   -- (0.120 p2b) three steps wide from the second level down
    -- (0.109) chosen from the whole embark
end

-- (unattended) Unpause the game: DF pauses itself for many announcements,
-- and a fort left alone would wait there for days. Refused while halted.
function saving_now()
    local ok, r = pcall(function() return df.global.plotinfo.main.autosave_request end)
    return ok and r == true
end

-- (1 Jan 2027, night 7) what stands over the map while the date won't move, for the journal: read only
function stuck_look()
    local out = {paused = df.global.pause_state == true, tick = df.global.cur_year_tick, year = df.global.cur_year}
    pcall(function()
        local f = dfhack.gui.getCurFocus(true)
        out.focus = {}
        for i = 1, math.min(#f, 4) do out.focus[i] = tostring(f[i]) end
    end)
    pcall(function()
        local d = df.global.game.main_interface.diplomacy
        out.diplomacy, out.requests = d.open == true, d.taking_requests == true
    end)
    pcall(function() out.popups = #df.global.world.status.popups end)
    pcall(function() out.meetings = #df.global.plotinfo.dipscript_popups end)
    return out
end

-- One step against such a stall (brain/overseer_stuck.py). 1 and 3 only look; 2 leaves a screen that lies over the
-- map; 4 takes the first waiting meeting off DF's light (its record stays in the game: nothing is freed).
local function stuck_step(n, seen)
    if n == 2 then
        local f = seen.focus and seen.focus[1]
        if f == nil or f:find('^dwarfmode/Default') then return 'no screen over the map' end
        local low = f:lower()
        for _, own in ipairs({'trade', 'world', 'squad', 'diplomacy', 'meeting', 'save'}) do      -- (each has a rule of its own)
            if low:find(own, 1, true) then return 'left alone: ' .. f end
        end
        pcall(function() require('gui').simulateInput(dfhack.gui.getDFViewscreen(true), 'LEAVESCREEN') end)
        return 'left ' .. f
    elseif n == 4 then
        local gone = 0
        pcall(function()
            if df.global.game.main_interface.diplomacy.open then return end          -- being shown: never under DF's hands
            local list = df.global.plotinfo.dipscript_popups
            if #list > 0 then list:erase(0); gone = 1 end
        end)
        return gone > 0 and 'the first waiting meeting given up' or 'no meeting given up'
    end
    return nil
end

function act_unpause(a)
    if saving_now() then return {ok = false, rejected = true, error = 'the game is saving'} end
    local was = df.global.pause_state
    -- (a = {unstick = true}) time isn't moving though the game isn't paused:
    -- DF waits on a popup announcement. Those wait in world.status.popups;
    -- they're taken off (their text is in the reports anyway).
    local cleared = 0
    if a.unstick == true then
        pcall(function()
            local list = df.global.world.status.popups
            while #list > 0 do
                local p = list[#list - 1]
                list:erase(#list - 1)
                pcall(function() p:delete() end)
                cleared = cleared + 1
            end
        end)
    end
    local seen, did
    if a.stuck_step ~= nil then
        seen = stuck_look()
        did = stuck_step(a.stuck_step, seen)
    end
    df.global.pause_state = false
    if was == true then pcall(function() reqscript('ai-camera').ai_unpaused() end) end      -- (0.118) no player's pause: the camera goes on
    return {ok = true, was_paused = was == true, popups_cleared = cleared, seen = seen, did = did}
end

-- (unattended) No announcement pauses the game or opens a popup box while
-- the fort is left to the AI: DF's per-announcement flags PAUSE and DO_MEGA
-- (the box) are cleared in memory only (DF's settings files are untouched:
-- restarting DF brings them back). dry_run counts without changing.
local function announcement_flags()
    for _, get in ipairs({function() return df.global.d_init.announcements.flags end,
                          function() return df.global.announcements.flags end}) do
        local ok, f = pcall(get)
        if ok and f ~= nil then
            local ok2 = pcall(function() return f[0].PAUSE end)
            if ok2 then return f end
        end
    end
    return nil
end

function act_quiet_announcements(a)
    local flags = announcement_flags()
    if not flags then return {ok = false, rejected = true, error = 'announcement settings not found in this DF'} end
    local pause, box, seen = 0, 0, 0
    -- (a DFHack enum is walked by its first and last item: pairs() gives nothing,
    -- which is why 0.36.1 found 0 kinds and quieted nothing)
    local t = df.announcement_type
    for i = t._first_item, t._last_item do
        pcall(function()
            local fl = flags[i]
            seen = seen + 1
            if fl.PAUSE then pause = pause + 1; if not a.dry_run then fl.PAUSE = false end end
            if fl.DO_MEGA then box = box + 1; if not a.dry_run then fl.DO_MEGA = false end end
        end)
    end
    if seen == 0 then return {ok = false, error = 'no announcement kinds could be read'} end
    return {ok = true, dry_run = a.dry_run == true or nil, pausing = pause, boxes = box, kinds = seen}
end

-- (unattended) Save the game now, in its own save folder (DFHack's quicksave).
function act_save_game(a)
    if not dfhack.findScript('quicksave') then
        return {ok = false, rejected = true, error = 'DFHack has no quicksave script here'}
    end
    if a.dry_run == true then return {ok = true, dry_run = true} end
    if saving_now() then return {ok = true, already = true, by = 'the game is saving itself now'} end
    -- DF's own seasonal autosave usually comes at the same moment: if any save
    -- was written in the last 15 minutes, another one is only lag
    local okm, newest = pcall(function()
        local root = dfhack.getDFPath() .. '/save'
        local best = 0
        for _, name in ipairs(dfhack.filesystem.listdir(root) or {}) do
            for _, p in ipairs({root .. '/' .. name, root .. '/' .. name .. '/world.sav'}) do
                local m = tonumber(dfhack.filesystem.mtime(p))
                -- (on Windows DFHack gives the file time in 100 ns steps since 1601,
                -- which read as seconds made "saved -2239490023674139 minutes ago")
                if m and m > 1e15 then m = m / 1e7 - 11644473600
                elseif m and m > 1e11 then m = m / 1000 end
                if m and m > best and m <= os.time() + 60 then best = m end
            end
        end
        return best
    end)
    if okm and newest and newest > 0 and os.time() - newest < 15 * 60 then
        return {ok = true, already = true,
                by = ('the game saved itself %d minute(s) ago'):format(math.floor((os.time() - newest) / 60))}
    end
    local out, rv = dfhack.run_command_silent('quicksave')
    if rv ~= CR_OK then return {ok = false, error = ('quicksave failed: %s'):format((out or ''):gsub('%s+$', ''))} end
    return {ok = true, requested = true}       -- (DF saves over the next frames)
end

-- Traps behind a gate, in the fort's trap style.
function act_place_traps(a)
    local id = whole_number(a.entrance_id)
    local n = int_in(a.count, 1, 8)
    if not id or not n then return reject('place_traps needs entrance_id and count 1-8') end
    if not (a.kind == 'cage' or a.kind == 'stonefall' or a.kind == 'weapon') then
        return reject('place_traps needs kind cage|stonefall|weapon')
    end
    return reqscript('ai-gates').place_traps(id, a.kind, n)
end

-- (0.105.12) A lever of the AI's own for a gate (lua/ai-gates.lua).
function act_place_gate_lever(a)
    local id = whole_number(a.entrance_id)
    if not id then return reject('place_gate_lever needs entrance_id') end
    return reqscript('ai-gates').place_gate_lever(id, a.dry_run == true)
end

-- (0.105.23, 14.1 step 4a) A gatehouse in front of the founding stair's hatch:
-- walls, a trap corridor and a drawbridge (lua/ai-gates.lua build_gatehouse).
function act_build_gatehouse(a)
    local id = whole_number(a.entrance_id)
    local n = int_in(a.count or 4, 0, 4)
    if not id or not n then return reject('build_gatehouse needs entrance_id (and count 0-4)') end
    if not (a.kind == nil or a.kind == 'cage' or a.kind == 'stonefall' or a.kind == 'weapon') then
        return reject('build_gatehouse needs kind cage|stonefall|weapon')
    end
    local gates, kind, dry = reqscript('ai-gates'), a.kind or 'cage', a.dry_run == true
    if a.reinforce == true then return gates.build_gatehouse(id, kind, n, dry, nil, true) end
    return gates.build_gatehouse(id, kind, n, dry)
end

-- (0.105.12) Who may come into a location (DF's location screen): visitors
-- allowed or not, at the fort's own site only, never a hospital (but with hospital = true, and then only its visitors)
-- (0.106 homes) non_citizens (optional): residents too, DF's "citizens only";
-- `was` = {[id] = {visitors, non-citizens}} as they stood just before
function act_location_access(a)
    if type(a.visitors) ~= 'boolean' or type(a.ids) ~= 'table' then
        return reject('location_access needs ids and visitors true|false')
    end
    if a.non_citizens ~= nil and type(a.non_citizens) ~= 'boolean' then
        return reject('location_access: non_citizens is true or false')
    end
    local want = {}
    for _, v in ipairs(a.ids) do
        local n = whole_number(v)
        if not n then return reject('location_access: ids are whole numbers') end
        want[n] = true
    end
    local site = dfhack.world.getCurrentSite()
    if not site then return {ok = false, error = 'no site'} end
    local out = {ok = true, changed = {}, visitors = a.visitors, dry_run = a.dry_run or nil}
    for _, b in ipairs(site.buildings) do
        if want[b.id] then
            local t = df.abstract_building_type[b:getType()]
            if t ~= 'HOSPITAL' or (a.hospital == true and a.non_citizens == nil) then     -- (0.112) a hospital: its visitors, no more
                local okf, cur, non = pcall(function() return b.flags.VISITORS_ALLOWED, b.flags.NON_CITIZENS_ALLOWED end)
                if okf and (cur ~= a.visitors or (a.non_citizens ~= nil and non ~= a.non_citizens)) then
                    if not a.dry_run then
                        b.flags.VISITORS_ALLOWED = a.visitors
                        if a.non_citizens ~= nil then b.flags.NON_CITIZENS_ALLOWED = a.non_citizens end
                    end
                    table.insert(out.changed, b.id)
                    if a.non_citizens ~= nil then
                        out.was = out.was or {}
                        out.was[tostring(b.id)] = {cur, non}
                    end
                end
            end
        end
    end
    if #out.changed == 0 then out.changed = nil; out.ok = false; out.rejected = true; out.error = 'nothing to change' end
    return out
end

-- Link a lever to a bridge, door or hatch (a mechanic does the job).
function act_link_lever(a)
    local lid, tid = whole_number(a.lever_id), whole_number(a.target_id)
    if not lid or not tid then return reject('link_lever needs lever_id and target_id') end
    -- (0.100, security pass) the action links the AI's own lever to a
    -- drawbridge, as the gate rule asks; never the player's levers, and never
    -- a floodgate (water or magma behind it). The cistern links its floodgate
    -- itself, inside the builder.
    local lever, target = df.building.find(lid), df.building.find(tid)
    if not (lever and tostring(lever.name or ''):lower():find('^ai gate')) then
        return reject('only a lever named "AI gate" is linked by the AI')
    end
    -- (0.105.12) or a hatch: the founding stair's hatch is every fort's gate
    if not (target and (target:getType() == df.building_type.Bridge or target:getType() == df.building_type.Hatch)) then
        return reject('the AI links its lever to a drawbridge or a hatch only')
    end
    -- (0.109) short of mechanisms that planned traps hold idle: those let go first, the link takes them at once
    if a.spare == true and a.dry_run ~= true and #lever.jobs == 0 then
        pcall(function()
            -- (0.109.1) only when mechanisms are all the link lacks: refused for another reason, the traps were taken up
            -- and placed again at every try
            local r = reqscript('ai-gates').link_lever(lid, tid, true)
            local have = not r.ok and r.mechanisms_needed and tonumber(r.free_mechanisms)
            if have and have < 2 then
                reqscript('ai-feat-built').spare_mechanisms(2 - have, {x = lever.centerx, y = lever.centery, z = lever.z})
            end
        end)
    end
    return reqscript('ai-gates').link_lever(lid, tid, a.dry_run == true)
end

-- (0.105.32) A gate that reads open but DF's walk map treats as shut (E: 64
-- dead at the founding stair's hatch): one step a call (lua/ai-gates.lua unstick_gate).
function act_unstick_gate(a)
    local id, step = whole_number(a.id), int_in(a.step, 1, 3)
    if not id or not step then return reject('unstick_gate needs id and step 1-3') end
    return reqscript('ai-gates').unstick_gate(id, step, a.dry_run == true, a.cavern_ok == true, a.rescue == true)
end

function act_arm_gates(a) return reqscript('ai-gates').arm() end
-- (0.119) at_once: the squads go out under the alarm, and every dwarf who could pull the lever is in the shelter
function act_open_gates(a)
    local G = reqscript('ai-gates')
    G.GATES.out_now = a and a.at_once == true or nil
    G.GATES.open_keep = not G.GATES.out_now      -- (0.119) a gate held for a werebeast in hiding stays shut (ai-gate-were)
    return G.open_all()
end

-- (0.105.34) One entrance opened for its stranded during a siege elsewhere.
function act_open_entrance(a)
    local id = tonumber(a.id)
    if not id then return reject('open_entrance needs the entrance id') end
    return reqscript('ai-gates').open_entrance(id, a.dry_run == true, a.cavern_ok == true)
end

-- (0.105.35) The gate watcher failing: the entrances an enemy is close to shut now.
function act_close_threatened_gates(a)
    return reqscript('ai-gates').close_threatened_gates(a.dry_run == true)
end

-- (0.105.35) A gate planned at an entrance, waiting with parts free: its building jobs unsuspended.
function act_free_gate_jobs(a)
    local id = tonumber(a.entrance_id)
    if not id and not tonumber(a.link_lever) then return reject('free_gate_jobs needs the entrance_id') end
    -- (G2) a lever's stalled link (link_lever, cancel_link), or the dead plan cancelled and planned again (replan)
    local opts = {replan = a.replan == true, dead_plans = a.dead_plans == true,
                  link_lever = tonumber(a.link_lever), cancel_link = a.cancel_link == true,
                  link_target = a.link_target, link_job = a.link_job, link_load = a.link_load,
                  link_target_missing = a.link_target_missing == true or nil, link_retry = a.link_retry == true or nil}
    return reqscript('ai-gates').free_gate_jobs(id, a.dry_run == true, a.ai_plan == true, opts)   -- (0.105.36)
end

-- (item4) Evil weather: the civilians kept inside the AI shelter's burrow
-- without the alarm (lua/ai-society-burrows.lua weather_keep_in); on = false
-- lets out those it put there.
function act_weather_burrow(a)
    if type(a.on) ~= 'boolean' then return reject('weather_burrow: on must be true or false') end
    if a.release_only and a.on then      -- (0.105.48, K3) halted: only let out
        return {ok = false, rejected = true, halted = true, error = 'the AI is halted in the game: the keep-in only let out'}
    end
    return reqscript('ai-society').weather_keep_in(a.on, a.dry_run == true, txt)
end

-- Set-ups the AI does itself (lua/ai-society.lua).
function act_setup_shelter(a)
    return reqscript('ai-society').setup_shelter()
end

-- (0.105.26) The AI's shelter made again over the fort as it is now (a gate
-- lost while the alarm is on: the report's military.shelter_stale).
function act_refresh_shelter(a)
    local S = reqscript('ai-society')
    if a.dry_run == true then return {ok = true, dry_run = true, stale = S.shelter_stale()} end
    local r = S.refresh_shelter()
    if not r then return reject('the civilian alert\'s burrow is not the AI shelter') end
    if r.ok == nil then r.ok = true end      -- (r9) a redraw that found nothing: ok = false, the old tiles back
    return r
end

function act_set_population_cap(a)
    local cap = int_in(a.cap, 7, 1000)
    if not cap then return reject('set_population_cap needs cap 7-1000') end
    local strict = int_in(a.strict or (cap + 20), cap, 1100)
    if not strict then return reject('strict must be at least the cap') end
    -- (item5) DF's baby caps, raised (never lowered) for a fort under its floor
    local babies, pct
    if a.baby_cap ~= nil then
        babies = int_in(a.baby_cap, 1, 1000)
        if not babies then return reject('baby_cap must be 1-1000') end
    end
    if a.baby_pct ~= nil then
        pct = int_in(a.baby_pct, 1, 1000)
        if not pct then return reject('baby_pct must be 1-1000') end
    end
    return reqscript('ai-society').set_popcap(cap, strict, babies, pct)
end

-- (item5) Prisoners let go when the fort has no water for them: a citizen in
-- the jail drinks only what is carried from a well or a water zone, never
-- booze (Hammerstirred, the Hermit hold with no well: 9 office holders died
-- of thirst in their chains, one after another, y263-269). The sentence is
-- cut short to its last day; DF itself unchains them when it runs out.
-- ids: the prisoners (unit ids) to let go; none: every one serving time.
function act_release_prisoners(a)
    local want
    if a.ids ~= nil then
        if type(a.ids) ~= 'table' then return reject('ids must be a list of unit ids') end
        want = {}
        for _, v in ipairs(a.ids) do
            local id = whole_number(v)
            if not id then return reject('ids must be whole numbers') end
            want[id] = true
        end
    end
    -- (fix149) a killer or a werebeast in an AI cell is held there on purpose:
    -- never let go by this (a read that fails holds nobody back)
    local held = {}
    pcall(function()
        for uid, c in pairs(reqscript('ai-killers').state().cells or {}) do
            if type(c) == 'table' and not c.out then held[tonumber(uid) or uid] = true end
        end
    end)
    pcall(function()
        local T = reqscript('ai-threats')
        local read = type(T.load_state) == 'function' and T.load_state or T.state
        for uid, c in pairs(read().cells or {}) do
            if type(c) == 'table' and not c.out and not c.released then held[tonumber(uid) or uid] = true end
        end
    end)
    local released, names, kept = 0, {}, 0
    local okp, err = pcall(function()
        for _, pu in ipairs(df.global.plotinfo.punishments) do
            if (pu.prison_counter or 0) > 1 then
                local u = punished_unit(pu)
                if u and held[u.id] and (not want or want[u.id]) then
                    kept = kept + 1
                elseif u and (not want or want[u.id]) and dfhack.units.isCitizen(u) and not dfhack.units.isDead(u) then
                    pu.prison_counter = 1
                    released = released + 1
                    if #names < 5 then table.insert(names, txt(dfhack.units.getReadableName(u))) end
                end
            end
        end
    end)
    if not okp then return {ok = false, error = 'the punishments could not be read: ' .. tostring(err):sub(1, 120)} end
    if released == 0 and kept > 0 then return reject('held in an AI cell on purpose (a killer or a werebeast): not let go') end
    if released == 0 then
        -- (fix149, C 30 Nov) chained with no sentence: nothing here to cut, said plainly
        return reject('no citizen is serving time in the jail (a dwarf chained with no sentence is not freed by this)')
    end
    return {ok = true, released = released, names = names}
end

-- (0.100, security pass) at most one dwarf sent away a game week, whoever
-- asks (the planner waits 28 days already); kept in the save
EXPEL_KEY, EXPEL_GAP_TICKS = 'ai-overseer/expel', 7 * 1200
function act_expel_dwarf(a)
    local id = a.unit_id ~= nil and whole_number(a.unit_id) or nil
    -- (0.106) somebody was named and can't be read: never another in their place
    if a.unit_id ~= nil and not id then return reject('expel_dwarf: unit_id can\'t be read: nobody is sent away') end
    if a.step ~= nil then return reqscript('ai-lurkers').step(a, a.dry_run == true) end    -- (0.111) one sent and still here
    local now = abs_tick()
    local okg, last = pcall(dfhack.persistent.getSiteData, EXPEL_KEY, {})
    local tick = okg and type(last) == 'table' and tonumber(last.tick) or nil
    if tick and now >= tick and now - tick < EXPEL_GAP_TICKS then
        return reject('a dwarf was sent away less than a week ago')
    end
    local r = reqscript('ai-society').expel_one(txt, id, a.lurkers == false, a.lurkers ~= false and a.follow ~= false)
    if r and r.ok then pcall(dfhack.persistent.saveSiteData, EXPEL_KEY, {tick = now}) end
    return r
end

-- A new pasture on grass near the fort's surface entrances, sized for the
-- herd (the planner says how many tiles), then the waiting grazers go in.
function act_make_pasture(a)
    local tiles = int_in(a.tiles, 9, 600)
    if not tiles then return reject('make_pasture needs tiles 9-600') end
    local r = reqscript('ai-builder').make_pasture({tiles = tiles}, a.dry_run == true)
    if r.ok and not r.dry_run then
        local ok, p = pcall(reqscript('ai-society').pasture, 50)
        r.assigned = ok and type(p) == 'table' and p.assigned or 0
    end
    return r
end

-- (0.104.83) Squads hold the gate (lua/ai-society.lua guard_gate); war dogs posted there (gate_dogs).
function act_guard_gate(a)
    local x, y, z = int_in(a.x, 0, 1000), int_in(a.y, 0, 1000), int_in(a.z, 0, 1000)
    if not x or not y or not z or type(a.squads) ~= 'table' or #a.squads == 0 then
        return reject('guard_gate needs x, y, z and squads')
    end
    local ids = {}
    for _, s in ipairs(a.squads) do
        local id = int_in(s, 0, 1000000)
        if id then table.insert(ids, id) end
    end
    return reqscript('ai-society').guard_gate(ids, x, y, z, int_in(a.radius or 5, 2, 10), a.dry_run == true)
end

-- (0.105.0, round 2) An army that can fight (lua/ai-military.lua, lua/ai-gates.lua)
function act_fix_gear_gaps(a)
    if a.shields ~= nil and type(a.shields) ~= 'boolean' then return reject('fix_gear_gaps: shields must be true or false') end
    return reqscript('ai-military').fix_gear_gaps(a.dry_run == true, a.shields == true)
end

function act_assign_quivers(a)
    local n = int_in(a.limit or 10, 1, 50)
    if not n then return reject('assign_quivers: limit 1-50') end
    return reqscript('ai-military').assign_quivers(a.dry_run == true, n)
end

-- (r2h4) the free bolts onto the crossbow squads' ammunition entries
function act_assign_bolts(a)
    local n = int_in(a.limit or 20, 1, 50)
    if not n then return reject('assign_bolts: limit 1-50') end
    return reqscript('ai-military').assign_bolts(a.dry_run == true, n)
end

-- (item2) a crossbow squad's war reserve: a combat-only entry the range doesn't use
function act_split_bolts(a)
    local id = whole_number(a.squad_id)
    if not id then return reject('split_bolts needs squad_id') end
    local n = int_in(a.reserve, 1, 5000)
    if not n then return reject('split_bolts: reserve 1-5000') end
    return reqscript('ai-military').split_bolts(id, n, a.dry_run == true)
end

function act_squad_bolts(a)
    local id = whole_number(a.squad_id)
    if not id then return reject('squad_bolts needs squad_id') end
    return reqscript('ai-military').squad_bolts(id, a.dry_run == true)
end

-- (0.119) A squad called back that can't take the new order (one of its soldiers thirsty, the post no place to stand) kept
-- its kill order and fought on: 28 Dec, squad 192 at 0.2x, refused 4 times, four dead 100 tiles out. The AI's kill orders
-- come off all the same: with no order they walk home, eat and drink. Returns how many (dry_run: would come off).
function let_go_of_kill(id, dry_run)
    local M = reqscript('ai-military')
    local sq = M.fort_squad(id)
    if not sq then return 0 end
    local function pick(o) return df.squad_order_kill_listst:is_instance(o) and M.ai_order(o, id) end
    if not dry_run then return (M.drop_orders(sq, pick)) end
    local n = 0
    for _, o in ipairs(sq.orders) do if pick(o) then n = n + 1 end end
    return n
end

function act_shelter_squads(a)
    if type(a.squads) ~= 'table' or #a.squads == 0 or #a.squads > 20 then
        return reject('shelter_squads needs squads: a list of 1-20 squad ids')
    end
    local M, out, n = reqscript('ai-military'), {}, 0
    local went, freed = {}, 0
    -- (0.105.45) station: {x, y, z}: the squads stand there (between the
    -- threat and the civilians' shelter), not in the shelter
    local st = type(a.station) == 'table' and a.station or nil
    local sx, sy, sz
    if st then
        sx, sy, sz = int_in(st.x, 0, 1000), int_in(st.y, 0, 1000), int_in(st.z, 0, 1000)
        if not sx or not sy or not sz then return reject('shelter_squads: station needs x, y, z') end
    end
    for _, v in ipairs(a.squads) do
        local id = whole_number(v)
        if not id then return reject('shelter_squads: squads must be squad ids') end
        local r
        if st then
            r = M.station(id, sx, sy, sz, a.dry_run == true)
            out[tostring(id)] = r.ok and ('at x%d y%d z%d'):format(sx, sy, sz) or r.error
        else
            r = M.shelter(id, a.dry_run == true)
            out[tostring(id)] = r.ok and 'in the shelter' or r.error
        end
        if r.ok then n = n + 1; table.insert(went, id)
        else
            local okf, k = pcall(let_go_of_kill, id, a.dry_run == true)
            if okf and k > 0 then
                freed = freed + 1
                table.insert(went, id)
                out[tostring(id)] = 'called off the enemy, no post: ' .. tostring(r.error)
            end
        end
    end
    if n + freed == 0 then return {ok = false, rejected = true, error = 'no squad could be sent', squads = out} end
    local okh, home = false, 0
    if a.dry_run ~= true then okh, home = pcall(function() return reqscript('ai-gate-call').send_home(went) end) end      -- (0.109)
    return {ok = true, sheltered = n, called_off = freed > 0 and freed or nil, squads = out, sent_home = okh and home > 0 and home or nil}
end

function act_cut_entrance(a)
    local id = whole_number(a.entrance_id)
    if not id then return reject('cut_entrance needs entrance_id') end
    return reqscript('ai-gates').cut_entrance(id, nil, a.dry_run == true)   -- (0.105.0 review: dry_run honoured)
end

function act_gate_dogs(a)
    local x, y, z = int_in(a.x, 0, 1000), int_in(a.y, 0, 1000), int_in(a.z, 0, 1000)
    if not x or not y or not z then return reject('gate_dogs needs x, y, z') end
    return reqscript('ai-society').gate_dogs(x, y, z, int_in(a.max or 4, 1, 12), a.dry_run == true, a.plain == true)
end

-- (0.104.82) A new stairwell for a district (lua/ai-builder.lua dig_stairwell).
function act_dig_stairwell(a)
    local lo, hi = int_in(a.elev_lo, -500, 500), int_in(a.elev_hi or a.elev_lo, -500, 500)
    if type(a.dir) ~= 'string' or not lo or not hi then
        return reject('dig_stairwell needs dir and elev_lo (elev_hi)')
    end
    local spine
    if type(a.spine) == 'table' then spine = {x = int_in(a.spine.x, 0, 1000), y = int_in(a.spine.y, 0, 1000)} end
    return reqscript('ai-builder').dig_stairwell({dir = a.dir, elev_lo = lo, elev_hi = hi, spine = spine,
        min_dist = int_in(a.min_dist or 10, 4, 60), max_dist = int_in(a.max_dist or 40, 6, 80)}, a.dry_run == true)
end

-- (0.105.32) An emergency way in for citizens stranded outside with no gate
-- to blame (lua/ai-builder-projects.lua dig_way_in): x, y, z of where they stand.
function act_dig_way_in(a)
    -- (0.105.33) second = true: a second way to the surface by design (no stranded spot)
    if a.second == true then
        -- (0.105.47) near {x, y}: the second way's top as near there as it may go (the Garden fort's fields)
        local near
        if a.near ~= nil then
            local nx = type(a.near) == 'table' and int_in(a.near.x, 0, 1000) or nil
            local ny = type(a.near) == 'table' and int_in(a.near.y, 0, 1000) or nil
            if not nx or not ny then return reject('dig_way_in: near is {x, y} on the map') end
            near = {x = nx, y = ny}
        end
        return reqscript('ai-builder').dig_way_in({second = true, near = near}, get_date(), a.dry_run == true)
    end
    local x, y, z = int_in(a.x, 0, 1000), int_in(a.y, 0, 1000), int_in(a.z, 0, 1000)
    if not x or not y or not z then return reject('dig_way_in needs x, y, z (where the stranded stand)') end
    -- (item19) thirsty = true: the thirst rule's, a stranded dwarf seriously thirsty (the gate's 6 tiles relaxed)
    return reqscript('ai-builder').dig_way_in({x = x, y = y, z = z, thirsty = a.thirsty == true or nil}, get_date(),
        a.dry_run == true)
end

-- (0.104.81) Tame animals put to war training (lua/ai-society.lua train_war).
function act_train_war(a)
    local n = int_in(a.max, 1, 10)
    if not n then return reject('train_war needs max 1-10') end
    return reqscript('ai-society').train_war(n, a.dry_run == true, txt)
end

-- (0.104.80) Nest boxes in the hens' pasture (lua/ai-society.lua nest_boxes).
function act_nest_boxes(a)
    local n = int_in(a.max, 1, 10)
    if not n then return reject('nest_boxes needs max 1-10') end
    return reqscript('ai-society').nest_boxes(n, a.dry_run == true)
end

function act_pasture(a)
    local n = int_in(a.count, 1, 50)
    if not n then return reject('pasture needs count 1-50') end
    return reqscript('ai-society').pasture(n)
end

-- Who does what (lua/ai-labor.lua): more dwarves on a job through the game's
-- own work details; never a soldier, never anyone taken off a job.
local LABOR_JOBS = {mining = true, woodcutting = true, gathering = true, fishing = true, farming = true}

function act_assign_labor(a)
    local n = int_in(a.count, 0, 10)
    local L = reqscript('ai-labor')
    if type(a.job) ~= 'string' or not n or not (LABOR_JOBS[a.job] or L.job_spec(a.job)) then
        return reject('assign_labor needs job (mining|woodcutting|gathering|fishing|farming, or a labour '
                      .. 'like BREWER) and count 0-10')
    end
    local min_skill = a.min_skill ~= nil and int_in(a.min_skill, 0, 20) or nil
    return L.assign(a.job, n, a.dry_run == true, txt, min_skill)
end

-- Shrubs near the fort marked for gathering (food and drink before farms).
-- Waiting plant-gathering jobs beyond `keep` cancelled (lua/ai-labor.lua).
function act_trim_gathering(a)
    if a.twice == true then return reqscript('ai-labor').gather_once(a.dry_run == true) end      -- (0.118)
    if a.old == true then return reqscript('ai-labor').gather_old(a.dry_run == true) end          -- (0.119)
    local keep = int_in(a.keep, 0, 200)
    if not keep then return reject('trim_gathering needs keep 0-200') end
    return reqscript('ai-labor').trim_gathering(keep, a.dry_run == true)
end

-- (0.99.6) autofarm's thresholds by crop: {thresholds = {PLANT_ID = n}}.
-- autofarm plants a crop while its stock is under its threshold; the AI
-- raises the brewable crops' and lowers the rest while drink is short.
function act_farm_thresholds(a)
    if type(a.thresholds) ~= 'table' then return reject('farm_thresholds needs thresholds {PLANT_ID = n}') end
    local by_n, count = {}, 0
    for id, n in pairs(a.thresholds) do
        n = int_in(n, 0, 10000)
        if type(id) ~= 'string' or not id:match('^[%u%d_]+$') or not n then
            return reject('farm_thresholds: plant ids are raws ids (A-Z, 0-9, _), thresholds 0-10000')
        end
        local found = false
        -- (13c) autofarm takes only plants with seeds (SEED): any other id
        -- stops it part-way, the earlier ones set and the rest not
        for _, raw in ipairs(df.global.world.raws.plants.all) do
            if raw.id == id then found = raw.flags.SEED and true or 'noseed' break end
        end
        if not found then return reject('farm_thresholds: no plant ' .. id) end
        if found == 'noseed' then return reject('farm_thresholds: ' .. id .. ' has no seeds (autofarm takes only crops)') end
        by_n[n] = by_n[n] or {}
        table.insert(by_n[n], id)
        count = count + 1
    end
    if count == 0 then return reject('farm_thresholds: no crops given') end
    if a.dry_run then return {ok = true, dry_run = true, crops = count} end
    if not plugin_enabled('autofarm') then
        dfhack.run_command_silent('enable', 'autofarm')
    end
    for n, ids in pairs(by_n) do
        table.sort(ids)
        local args = {'threshold', tostring(n)}
        for _, id in ipairs(ids) do table.insert(args, id) end
        local output, rv = dfhack.run_command_silent('autofarm', table.unpack(args))
        if rv ~= CR_OK then
            return {ok = false, error = 'autofarm threshold failed: ' .. tostring(output):gsub('%s+$', '')}
        end
    end
    return {ok = true, crops = count}
end

-- (0.105.5) Hammerstirred (2 Nov): plots lay fallow all year while autofarm
-- was on and its thresholds set (fort B: 4 of 5 surface plots fallow, drink
-- 0-11 for 7 dwarves, 147 seeds). The AI sets each plot's crop itself, for
-- every season where a crop the fort has seeds of grows there (DF's own test:
-- underground crops underground, surface crops on the surface in their biome
-- and seasons; lua/ai-builder.lua set_farm_crops). {drink = true} puts the
-- brewable crops first, {thread = true} one thread crop a season. autofarm is
-- switched off when the AI sets crops: it rewrites every plot's current
-- season each cycle (to fallow when no crop is under its threshold), so the
-- two would fight; only filling the plots autofarm left empty would leave the
-- fallow it chose. A crop the player set that grows there is kept.
function act_set_farm_crops(a)
    if a.drink ~= nil and type(a.drink) ~= 'boolean' then return reject('set_farm_crops: drink is true or false') end
    if a.thread ~= nil and type(a.thread) ~= 'boolean' then return reject('set_farm_crops: thread is true or false') end
    if a.variety ~= nil and type(a.variety) ~= 'boolean' then return reject('set_farm_crops: variety is true or false') end
    if a.thread_plots ~= nil and not (type(a.thread_plots) == 'number' and a.thread_plots >= 1 and a.thread_plots <= 10) then
        return reject('set_farm_crops: thread_plots is 1 to 10')      -- (0.107)
    end
    local r = reqscript('ai-builder').set_farm_crops({drink = a.drink == true, thread = a.thread == true,
                                                      variety = a.variety == true, thread_plots = a.thread_plots},
                                                     a.dry_run == true)
    if r.ok and not a.dry_run and plugin_enabled('autofarm') then
        dfhack.run_command_silent('disable', 'autofarm')
        r.autofarm_off = true
    end
    return r
end

-- the kitchen (cooking bans, their records, seeds kept back): in ai-bridge-actions-kitchen.lua (loaded right after this file)

-- (item5) The wounded who are up and working put to bed in the hospital, for
-- DF's doctors (a patient DF asked a treatment for; with `rediag`, one heavy
-- chronic infection's re-diagnosis trial), and one dwarf kept able to
-- diagnose (lua/ai-health.lua bed_rest).
function act_bed_rest(a)
    local n = int_in(a.max or 2, 1, 5)
    local cap, keep = int_in(a.cap or 3, 1, 10), int_in(a.keep_free or 2, 0, 20)
    if not n or not cap or not keep then return reject('bed_rest: max 1-5, cap 1-10, keep_free 0-20') end
    if a.rediag ~= nil and type(a.rediag) ~= 'boolean' then return reject('bed_rest: rediag is true or false') end
    return reqscript('ai-health').bed_rest(n, a.dry_run == true, txt, cap, keep, a.rediag == true)
end
