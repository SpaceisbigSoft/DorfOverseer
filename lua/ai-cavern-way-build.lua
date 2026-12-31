-- ai-cavern-way-build: build_step: the cavern way's gate, lever and link, one step at a time.
--
-- (0.112) A part of ai-cavern-way, not a script of its own: ai-cavern-way.lua loads it into its own environment, so
-- every name here is reqscript('ai-cavern-way').name and the names defined there are in reach.

if not CAVERN_WAY_LOCALS then qerror('ai-cavern-way-build is a part of ai-cavern-way; run ai-cavern-way') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-cavern-way-build'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local B, S, O, open_on, first, okey, load, save, now, offset, read, forbid, at, name_it, gates, sealed, layer_of, lever_spot, free_doors, mechanisms, place, set_pieces, wait, bridge_failed, open_for_bridge = CAVERN_WAY_LOCALS.B, CAVERN_WAY_LOCALS.S, CAVERN_WAY_LOCALS.O, CAVERN_WAY_LOCALS.open_on, CAVERN_WAY_LOCALS.first, CAVERN_WAY_LOCALS.okey, CAVERN_WAY_LOCALS.load, CAVERN_WAY_LOCALS.save, CAVERN_WAY_LOCALS.now, CAVERN_WAY_LOCALS.offset, CAVERN_WAY_LOCALS.read, CAVERN_WAY_LOCALS.forbid, CAVERN_WAY_LOCALS.at, CAVERN_WAY_LOCALS.name_it, CAVERN_WAY_LOCALS.gates, CAVERN_WAY_LOCALS.sealed, CAVERN_WAY_LOCALS.layer_of, CAVERN_WAY_LOCALS.lever_spot, CAVERN_WAY_LOCALS.free_doors, CAVERN_WAY_LOCALS.mechanisms, CAVERN_WAY_LOCALS.place, CAVERN_WAY_LOCALS.set_pieces, CAVERN_WAY_LOCALS.wait, CAVERN_WAY_LOCALS.bridge_failed, CAVERN_WAY_LOCALS.open_for_bridge   -- the hub's locals

-- The next step of the way. a = {caution, unfound_ok, lock_wells}
function build_step(a, dry_run, layers)
    a = a or {}
    local d = load()
    local t = now()
    if type(d.plan) ~= 'table' then
        if d.refused and t - (tonumber(d.refused.tick) or 0) < REFUSED_RETRY then
            return {ok = false, rejected = true, error = 'no way found: ' .. tostring(d.refused.why), refused = true}
        end
        local layer = layer_of(layers or {list = {}})
        if not layer then return {ok = false, rejected = true, error = 'no first cavern on this map'} end
        if not layer.discovered and a.unfound_ok ~= true then
            return wait('the first cavern is not found yet (and the AI may not open it)')
        end
        -- (0.110 r2) dug down to its last tile with a beast below too: the rock holds, and it is ready the day it is safe
        if sealed() and not open_on() then return wait('the caverns are sealed against a great beast') end
        local starts = S().start_tiles({caution = a.caution, layer_top = layer.z_top})
        -- (a search takes several calls) the place it reached kept
        local sr = type(d.search) == 'table' and (d.search.n == #starts
            or (open_on() and (tonumber(d.search.next) or 0) <= #starts)) and d.search or nil   -- (0.110) a dwarf on a tile is no new search
        local cache = {}
        local function cread(x, y, z)
            local k = okey(x, y, z)
            local v = cache[k]
            if v == nil then v = read(x, y, z) or false; cache[k] = v end
            return v or nil
        end
        local plan, why, nxt = S().plan_way(cread, forbid, starts, layer,
                                        {deadline = os.clock() + SEARCH_SECONDS, from = sr and sr.next or nil,
                                         best = sr and sr.best or nil})
        if nxt then
            if not dry_run then d.search = {n = #starts, next = nxt, best = plan}; save(d) end
            return {ok = true, dry_run = dry_run or nil, stage = 'search', tried = nxt - 1, starts = #starts,
                    found = plan ~= nil or nil}
        end
        d.search = nil
        if not plan then
            if not dry_run then d.refused = {why = why, tick = t}; save(d) end
            return {ok = false, rejected = true, error = 'no way found: ' .. tostring(why), refused = true}
        end
        if dry_run then
            return {ok = true, dry_run = true, top = plan.top, door = plan.door, depth = plan.depth, length = plan.length}
        end
        d = {plan = plan, layer = layer.name, z_top = layer.z_top, z_bottom = layer.z_bottom, started = t}
        save(d)
    end
    local plan = d.plan
    local st = status(d)
    if not dry_run then
        local pr = bridge_progress(d, st.state, t)
        if pr then
            save(d)
            if pr == 'gave_up' or pr == 'retry' then st = status(d) end
        end
    end
    -- (G1) never on its door only: walled shut (ai-cavern-plug) while no drawbridge works
    local okp, pg = pcall(function() return reqscript('ai-cavern-plug').step(d, st, dry_run, t) end)
    if okp and type(pg) == 'table' then return pg end
    if st.state == 'dig' or st.state == 'digging' or st.state == 'breach' then
        local okm, mine = pcall(reqscript, 'ai-mine-recall-game')
        if okm and mine and mine.cavern_recalled and mine.cavern_recalled(d) then
            return wait('miners are recalled from this cavern way')
        end
    end
    local off = offset()
    local where = ('x%d y%d elevation %d'):format(plan.top.x, plan.top.y, plan.top.z + off)
    if st.state == 'dig' then
        -- every cell but the door's, by level (the dig guard on each)
        local by_z = {}
        for _, c in ipairs(plan_cells(plan)) do
            if c.part ~= 'door' and cell_state(read, c) == 'open' then
                by_z[c.z] = by_z[c.z] or {}
                table.insert(by_z[c.z], {x = c.x - plan.top.x, y = c.y - plan.top.y, text = c.text})
                -- (r2: one held for days by a miner who does not come is taken from him)
                if not dry_run then pcall(function() O().fresh(c, (read(c.x, c.y, c.z) or {}).job == 'held_old') end) end
            end
        end
        local n = 0
        for z, cells in pairs(by_z) do
            local ok = B().qf_try('dig', first(cells), z, plan.top.x, plan.top.y, dry_run, #cells, false)
            if not ok then return reqscript('ai-cavern-dig').refused(d, cells, z, dry_run, t, off) end
            n = n + #cells
        end
        local early
        if not dry_run and open_on() then
            early = O().ahead(d, plan, place, lever_spot)
            if early > 0 then save(d) end
        end
        return {ok = true, dry_run = dry_run or nil, stage = 'dig', marked = n, top = where, levers = early}
    elseif st.state == 'digging' then
        -- (0.110) no tile dug for weeks: every one marked anew
        if d.dig_stalled and open_on() then
            if dry_run then return {ok = true, dry_run = true, stage = 'dig_again'} end
            local n = 0
            for _, c in ipairs(plan_cells(plan)) do
                if c.part ~= 'door' and cell_state(read, c) ~= 'done' then
                    O().fresh(c, (read(c.x, c.y, c.z) or {}).job == 'held_old')
                    if B().qf_try('dig', first({{x = 0, y = 0, text = c.text}}), c.z, c.x, c.y, false, 1, false) then n = n + 1 end
                end
            end
            d.dig_stalled = nil
            O().dug_anew(d, t)
            save(d)
            return {ok = n > 0, stage = 'dig_again', marked = n, error = n == 0 and 'the game took none of the way\'s dig marks' or nil}
        end
        return wait('the way is being dug')
    elseif st.state == 'lever' then
        local lv = (d.lever and read(d.lever.x, d.lever.y, d.lever.z) and d.lever) or lever_spot(plan.top)
        if not lv then return {ok = false, rejected = true, error = 'no free floor near the stair for the lever'} end
        if dry_run then return {ok = true, dry_run = true, stage = 'lever'} end
        if not place('build', 'Tl', lv) then return {ok = false, error = 'the game would not place the lever'} end
        d.lever = lv
        O().own(d, 'lever', lv)
        save(d)
        return {ok = true, stage = 'lever_placed'}
    elseif st.state == 'hatch' then
        if dry_run then return {ok = true, dry_run = true, stage = 'hatch'} end
        if not place('build', 'H', plan.top) then return {ok = false, error = 'the game would not place the hatch'} end
        -- (0.110) and the drawbridge with it: its tile is dug, and its builder needs no gate yet
        local bs = open_on() and type(d.bridge_given_up) ~= 'table' and bridge_spot(plan) or nil
        local t0 = bs and read(bs.x, bs.y, bs.z)
        local with = t0 and t0.shape == 'FLOOR' and not t0.building and not t0.designated
            and place('build', ('%s(1x1)'):format(bs.dir), bs) or nil
        O().own(d, 'hatch', plan.top)
        if with then O().own(d, 'bridge', bs) end
        save(d)
        return {ok = true, stage = 'hatch_placed', bridge = with or nil}
    elseif st.state == 'link' then
        if mechanisms() < 2 then return wait('2 free mechanisms are needed for the link (the brain has them made meanwhile)', {mechanisms = mechanisms()}) end
        name_it(st.lever.b, LEVER_NAME)
        name_it(st.hatch.b, GATE_NAME)
        if dry_run then return {ok = true, dry_run = true, stage = 'link'} end
        local res = gates().link_lever(st.lever.id, st.hatch.id, false)
        if not res.ok then return {ok = false, error = res.error} end
        d.lever_id, d.hatch_id = st.lever.id, st.hatch.id
        save(d)
        return {ok = true, stage = 'linking'}
    elseif st.state == 'breach' then
        if sealed() then return wait('the caverns are sealed against a great beast') end
        if open_on() then       -- (0.110) and no great beast below, sealed against or not
            local okb, why = pcall(function() return reqscript('ai-way-guard').blocked(st) end)
            if not okb or why then return wait(okb and why or 'the great beasts could not be read') end
        end
        local near = dangers_near(plan.out, BREACH_CLEAR)
        if #near > 0 then return wait(('%s is near the cavern side'):format(near[1].name)) end
        -- (0.106) every other way shut, the bridge raised
        local okw, wg = pcall(function() return reqscript('ai-cavern-ways').breach_gate(d, st, set_pieces, dry_run,
            free_doors() >= 1 and a.lock_wells or nil) end)            -- (0.119: no well locked while its door is wanting)
        if not okw or wg then return okw and wg or wait('the ways into the cavern could not be checked') end
        if free_doors() < 1 then return wait('a door is needed in store before the cavern is opened (the brain has one made meanwhile)', {doors_free = 0}) end
        if st.hatch_closed or st.bridge_up then
            -- the diggers go down through it
            if dry_run then return {ok = true, dry_run = true, stage = 'open_for_breach'} end
            local r = set_pieces(st, false, false)
            if not r.ok then return {ok = false, waiting = r.waits and true, error = r.waits or 'the gate would not open for the diggers'} end
        end
        if dry_run then return {ok = true, dry_run = true, stage = 'breach'} end
        pcall(function() O().fresh(plan.door) end)
        local ok = B().qf_try('dig', first({{x = 0, y = 0, text = 'd'}}), plan.door.z, plan.door.x, plan.door.y, false, 1, false)
        if not ok then return {ok = false, error = 'the game would not dig the last tile into the cavern'} end
        d.lever_id, d.hatch_id = st.lever.id, st.hatch.id
        d.open_for, d.opened_tick, d.breach_marks, d.breach_tick = 'build', t, (d.breach_marks or 0) + 1, t
        save(d)
        watch_start()
        return {ok = true, stage = 'breach'}
    elseif st.state == 'breaching' and open_on() then
        local r = O().breaching(d, st, set_pieces, dry_run, sealed)
        if r then return r end
    elseif st.state == 'breach_unmark' or st.state == 'bridge_given_up' then
        -- (G1) the last tile's mark taken off until the drawbridge works
        if st.state == 'breach_unmark' then return reqscript('ai-cavern-plug').unmark(plan.door, dry_run) end
        return wait('the drawbridge was given up (' .. tostring(st.bridge_given_up.why) .. '): the cavern is not opened without it')
    elseif st.state == 'door' then
        if dry_run then return {ok = true, dry_run = true, stage = 'door'} end
        if not reqscript('ai-way-guard').lay_door(plan.door) and not place('build', 'd', plan.door) then return {ok = false, error = 'the game would not place the door'} end
        return {ok = true, stage = 'door_placed'}
    elseif st.state == 'door_building' and st.bridge_up then
        return reqscript('ai-cavern-ways').open_for_door(d, st, set_pieces, dry_run, sealed)
    elseif st.state == 'bridge' then
        -- (fb round) the tunnel's drawbridge, raised toward the cavern
        local bs = bridge_spot(plan)
        local t0 = bs and read(bs.x, bs.y, bs.z) or nil
        -- (0.105.145) a traps-rule trap on the bridge's tile: taken down first (ai-way-guard)
        local clr = t0 and t0.building and bs and reqscript('ai-way-guard').clear_trap(bs, dry_run) or nil
        if clr then
            if clr.ok == false then bridge_failed(d, clr.error, t) end
            return clr
        end
        if not t0 or t0.building or t0.designated then
            local why = 'the tunnel\'s first tile takes no drawbridge (a building or a mark on it)'
            if not dry_run then bridge_failed(d, why, t) end
            return {ok = false, rejected = true, error = why}
        end
        if dry_run then return {ok = true, dry_run = true, stage = 'bridge'} end
        if not place('build', ('%s(1x1)'):format(bs.dir), bs) then
            bridge_failed(d, 'the game would not place it', t)
            return {ok = false, error = 'the game would not place the tunnel\'s drawbridge'}
        end
        O().own(d, 'bridge', bs)
        save(d)
        return {ok = true, stage = 'bridge_placed'}
    elseif st.state == 'bridge_lever' then
        local lv = (d.bridge_lever and read(d.bridge_lever.x, d.bridge_lever.y, d.bridge_lever.z)
                    and not at(d.bridge_lever, 'Trap') and d.bridge_lever) or lever_spot(plan.top)
        if not lv then
            if not dry_run then bridge_failed(d, 'no free floor near the stair for its lever', t) end
            return {ok = false, rejected = true, error = 'no free floor near the stair for the bridge\'s lever'}
        end
        if dry_run then return {ok = true, dry_run = true, stage = 'bridge_lever'} end
        if not place('build', 'Tl', lv) then
            bridge_failed(d, 'the game would not place its lever', t)
            return {ok = false, error = 'the game would not place the bridge\'s lever'}
        end
        d.bridge_lever = lv
        O().own(d, 'bridge_lever', lv)
        save(d)
        return {ok = true, stage = 'bridge_lever_placed'}
    elseif st.state == 'bridge_link' then
        if mechanisms() < 2 then
            return wait('2 free mechanisms are needed for the drawbridge\'s link (the brain has them made meanwhile)',
                        {mechanisms = mechanisms()})
        end
        name_it(st.bridge_lever.b, BRIDGE_LEVER_NAME)
        name_it(st.bridge.b, BRIDGE_NAME)
        if dry_run then return {ok = true, dry_run = true, stage = 'bridge_link'} end
        local res = gates().link_lever(st.bridge_lever.id, st.bridge.id, false)
        if not res.ok then bridge_failed(d, res.error or 'the link order failed', t); return {ok = false, error = res.error} end
        d.bridge_lever_id, d.bridge_id = st.bridge_lever.id, st.bridge.id
        save(d)
        -- (fixway) the gate opened for the linker where needed
        local o = open_for_bridge(d, st, plan, false, t)
        return {ok = true, stage = 'bridge_linking', gate_opened = (o and o.ok and o.stage == 'open_for_bridge') or nil}
    elseif st.state == 'bridge_building' or st.state == 'bridge_linking' then
        -- (fixway) its builders need the gate open (C, F)
        local o = open_for_bridge(d, st, plan, dry_run, t)
        if o then return o end
    elseif st.state == 'ready' then
        local changed = false
        if d.door_id ~= st.door.id or d.lever_id ~= st.lever.id or d.hatch_id ~= st.hatch.id then
            d.door_id, d.lever_id, d.hatch_id, changed = st.door.id, st.lever.id, st.hatch.id, true
            name_it(st.door.b, DOOR_NAME)
        end
        if not d.built then d.built, changed = t, true end
        if d.open_for == 'build' and not st.closed then
            -- finished: shut (unless a dwarf is still out there)
            if beyond(d, false).n == 0 and not dry_run then
                local r = set_pieces(st, true, false)
                if r.ok then d.open_for, d.shut_tick, d.shut_why, changed = nil, t, 'built', true end
            end
        elseif not d.open_for and st.bridge and st.bridge_linked and not st.bridge_up and st.hatch_closed then
            -- (fb round) the drawbridge just linked (it is built lowered): raised with the shut gate
            if not dry_run then
                local r = set_pieces(st, true, false)
                if r.ok and r.pulled > 0 then
                    d.shut_tick, d.shut_why, changed = t, 'the drawbridge raised with the shut gate', true
                end
            end
        end
        if st.bridge and d.bridge_id ~= st.bridge.id then
            d.bridge_id, d.bridge_lever_id, changed = st.bridge.id, st.bridge_lever and st.bridge_lever.id, true
        end
        if changed and not dry_run then save(d) end
        if changed then
            pcall(function()
                dfhack.gui.showAnnouncement(('AI Overseer: the cavern way stands (%s, its gate shut)'):format(where),
                                            COLOR_GREEN, true)
            end)
            return {ok = true, stage = 'finished', dry_run = dry_run or nil}
        end
        return {ok = false, rejected = true, nothing_to_do = true, error = 'the cavern way is built'}
    end
    return wait('the way\'s ' .. st.state:gsub('_', ' ') .. ' is under way')
end
