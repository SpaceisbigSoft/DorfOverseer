-- ai-builder-cistern-step: building the cistern, one step a call (cistern_step).
--
-- (13c) A part of ai-builder, not a script of its own: ai-builder.lua loads it
-- into its own environment right after ai-builder-cistern, so every name here is
-- reqscript('ai-builder').name and the helpers defined there are in reach.
-- (r8) Split off ai-builder-cistern.lua by theme; the top-level locals the
-- ai-builder-cistern files share with this one come from CISTERN_PART_LOCALS.

PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-cistern-step'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local ez = ez
local still_water, river_water = CISTERN_PART_LOCALS.still_water, CISTERN_PART_LOCALS.river_water
local save_cistern, game_tick, room_tiles = CISTERN_PART_LOCALS.save_cistern, CISTERN_PART_LOCALS.game_tick, CISTERN_PART_LOCALS.room_tiles
local building_info, path_words = CISTERN_PART_LOCALS.building_info, CISTERN_PART_LOCALS.path_words

-- (0.104.144) THE PLAYER, 31 Oct 20:51: the cistern as built doesn't work,
-- and working it would flood the fort. Until a new design: its floodgate is
-- never opened by the AI (it may still be shut), and no new cistern is begun.
CISTERN_HOLD = false          -- (0.104.145) the second design: released
CISTERN_HOLD_WHY = 'the cistern is on hold (the player: as built it would flood the fort): the floodgate stays shut'

-- (0.116) ai-cistern-swim's word; nil where it is missing or fails (the step goes on as before)
local function swim_ask(what, a)
    local ok, why = pcall(function() return reqscript('ai-cistern-swim')[what](a) end)
    return ok and type(why) == 'string' and why or nil
end

-- (0.118y) ice where the water stood: it thaws in spring, and is no source gone
-- (0.120, package 7) may water be let in, by the real tiles? nil: yes, or no checker beside it
local function flood_ask(p, dry)
    local ok, why, extra = pcall(function()
        return reqscript('ai-water-safe-works').ask('cistern', p, {dry_run = dry, required = p.gate2 or p.check_stuck})
    end)
    if (p.drain or p.gate2 or p.check_stuck) and (not ok or (extra and extra.broken)) then
        return 'the cistern intake could not be checked'
    end
    return ok and why or nil
end
local function iced(t) return t ~= nil and t.material == 'FROZEN_LIQUID' end

-- (0.118y) the floodgate and the lever, each placed only where it does not stand yet (one placed, the other refused: every
-- later try failed at the first). The lever's floor taken by something else: another spot. false: the game would not
local function place_pieces(d, p, zi, zw)
    local fg, lv = p.floodgate, p.lever
    if not building_info(fg.x, fg.y, zi, 'Floodgate') and not designate({{x = fg.x, y = fg.y, text = 'x'}}, zi, 'build') then return false end
    if lv and (building_info(lv.x, lv.y, zw, 'Trap') or designate({{x = lv.x, y = lv.y, text = 'Tl'}}, zw, 'build')) then return true end
    lv = cistern_lever_spot(p.well.x, p.well.y, zw)
    if not lv or not designate({{x = lv.x, y = lv.y, text = 'Tl'}}, zw, 'build') then return false end
    p.lever = lv
    save_cistern(d)
    return true
end

-- (0.118y) tiles still to dig that lost their mark (DF takes it off damp rock as it is found), marked again
local function mark_lost(d)
    pcall(function()
        if not reqscript('ai-waterworks').marks_again() then return end
        for _, c in ipairs(cistern_unmarked(d)) do designate({{x = c.x, y = c.y, text = c.text}}, c.z, 'dig') end
    end)
end

CISTERN_TUNNEL_ASKED = nil       -- (0.105.3) the brain's cistern_tunnel_max, set by cistern_step's caller
CISTERN_SEARCH = CISTERN_SEARCH or nil   -- (R29 W3) the level-a-call search's progress: {i, tick, tunnel, best, why, cut}
CISTERN_SEARCH_DAYS = 14         -- (R29 W3) a search older than this (game days) begins again
-- (0.118y) Why dig-now left the plug (27 Dec 2026, 4 times, and no log said what the tile was): the tile as it stood
-- marked, the digging job on it, and what DFHack answered.
local function plug_words(before, after, marked, ran, said, code, x, y, z)
    local ok, words = pcall(function()
        local t = before or after or {}
        local out = {tostring(t.material):lower() .. ' ' .. tostring(t.shape):lower()}
        local function add(yes, w) if yes then table.insert(out, w) end end
        add(marked ~= true, 'the dig order refused')
        add(not t.designated, 'no dig mark on it')
        add(t.designated and t.dig and t.dig ~= 'Default', 'marked ' .. tostring(t.dig))
        add(t.marked, 'marked as a blueprint only')
        add(t.hidden, 'hidden')
        add(t.warm, 'warm')
        add(t.aquifer, 'aquifer')
        add(t.feature, 'a feature\'s')
        add(t.smoothed, 'smoothed')
        add(t.building, 'a building on it')
        add(t.items, 'an item on it')
        pcall(function()
            local j = job_tiles(true)[x .. ',' .. y .. ',' .. z]
            add(j, 'a job on it')
        end)
        add(not ran or code ~= CR_OK, 'dig-now answered ' .. tostring(ran and code or 'an error') .. ': ' .. tostring(said):gsub('%s+', ' '):sub(1, 80))
        return table.concat(out, ', ')
    end)
    return ok and words or 'the tile could not be read'
end

-- (r33b) instant: the done step's top-up pull made at once (lever pull
-- --instant), the dwarves' queued pulls on the lever taken away first (one
-- walking up after would toggle it back, 0.105.33 L5). The brain asks it
-- after 3 dwarf pulls left the floodgate as it was (B, 26 Nov: the militia
-- captain took the PullLever job and dropped it, every cycle for hours)
function cistern_step(dry_run, prefs, tunnel, instant, drain_on, second_on)
    CISTERN_TUNNEL_ASKED = math.tointeger(tonumber(tunnel))
    OFFSET = elevation_offset()
    if prefs then cistern_prefs(prefs) end
    local d = cistern_data()
    -- (0.104.145) a cistern of the first design is retired: its floodgate
    -- shut (it could flood the fort) and the next one planned afresh
    if d and (d.plan.v or 1) < CISTERN_V then
        local p0 = d.plan
        local g = building_info(p0.floodgate.x, p0.floodgate.y, p0.cistern.z, 'Floodgate')
        if g and g.built and not g.closed and not d.lever_id then
            return {ok = false, rejected = true, needs_player = true,
                    error = 'the old cistern\'s floodgate is open and no lever is linked to it: shut it by hand'}
        end
        if g and g.built and not g.closed and d.lever_id then
            if dry_run then return {ok = true, dry_run = true, retire = true} end
            if not lever_pull_pending(d.lever_id) then pull(d.lever_id, true) end
            return {ok = true, stage = d.stage, shut = true,
                    error = 'the old cistern\'s floodgate is being shut before it is retired (its design could flood the fort)'}
        end
        if dry_run then return {ok = true, dry_run = true, retire = true} end
        local old = site_get(CISTERN_KEY .. '/retired')
        -- (0.105.27 fixes) its tunnel and shaft too: ai-util cistern_tiles keeps their items forbidden
        table.insert(old, {cistern = p0.cistern, source = p0.source, tunnel_path = p0.tunnel_path,
                           intake_z = p0.intake_z, shaft = p0.shaft, why = 'the first design (pressure could flood the fort)'})
        site_put(CISTERN_KEY .. '/retired', old)
        site_put(CISTERN_KEY, {})
        return {ok = true, stage = 'retired', retired = true,
                error = 'the old cistern (first design) retired, its floodgate shut: a new one is planned next'}
    end
    if not d and CISTERN_HOLD then
        return {ok = false, rejected = true, held = true, error = 'no new cistern while the design is on hold'}
    end
    if not d then
        local plan, why, cut, from = nil, nil, nil, nil
        -- (R29 W3) the survey's own plan first, when the map still fits it
        local okw, wv = pcall(function() return reqscript('ai-water').last() end)
        local sp = okw and type(wv) == 'table' and wv.cistern or nil
        if type(sp) == 'table' and not sp.none then
            local okv, good, vwhy = pcall(cistern_plan_valid, sp)
            if okv and good then plan, from = sp, 'the water survey\'s plan'
            else why = okv and vwhy and ('the survey\'s plan no longer fits: ' .. vwhy) or nil end
        end
        if not plan then
            -- (R29 W3) else searched a fort level a call (as the survey does), the
            -- best so far kept between calls: never the whole search in one call
            local nowt = now_tick()
            local S = CISTERN_SEARCH
            if type(S) ~= 'table' or nowt - (tonumber(S.tick) or 0) > CISTERN_SEARCH_DAYS * 1200 or nowt < (tonumber(S.tick) or 0)
                    or S.tunnel ~= CISTERN_TUNNEL_ASKED then
                S = {i = 1, tick = nowt, tunnel = CISTERN_TUNNEL_ASKED}
            end
            -- levels while this call's time lasts (a small map: all in one call, as before)
            local t0 = os.clock()
            local first, c1
            while true do
                local last
                first, last = S.i, S.i
                if S.i > CISTERN_LEVELS then first, last = CISTERN_LEVELS + 1, CISTERN_LEVELS + CISTERN_RIVER_LEVELS end
                local okp, p1, w1
                -- (0.109 pauses) spread over the frames where it can be
                local okh, st, hp, hw = pcall(cistern_hunt, 'cistern_step', first, last, CISTERN_TUNNEL_ASKED)
                if okh and st == 'looking' then
                    CISTERN_SEARCH = S
                    return {ok = false, rejected = true, waiting = true, searching = true, level = first,
                            error = ('looking for a cistern site: fort level %d being searched'):format(first)}
                end
                if not okh then okp, p1, w1, c1 = true, nil, tostring(st):sub(1, 160), nil
                elseif st == 'done' then okp, p1, w1, c1 = true, hp, hw, nil
                elseif st then okp, p1, w1, c1 = true, nil, nil, true       -- (changed, late: searched in part)
                else
                    -- the level's own search within what is left of this call's time
                    local full = CISTERN_SECONDS
                    CISTERN_SECONDS = math.max(0.5, full - (os.clock() - t0))
                    okp, p1, w1, c1 = pcall(plan_cistern, first, last, {tunnel = CISTERN_TUNNEL_ASKED})
                    CISTERN_SECONDS = full
                end
                if not okp then p1, w1, c1 = nil, tostring(p1):sub(1, 160), nil end
                if p1 and (not S.best or p1.score < S.best.score) then S.best = p1 end
                if c1 then S.cut = (S.cut or 0) + 1
                elseif not p1 and w1 then S.why = S.why or w1 end
                local more = S.i < CISTERN_LEVELS
                if S.i == CISTERN_LEVELS then
                    local okr, rv = pcall(cistern_rivers)
                    more = okr and rv ~= nil
                end
                if not more then break end
                S.i = S.i + 1
                if os.clock() - t0 > (st and 0.15 or CISTERN_SECONDS * 2 / 3) then
                    CISTERN_SEARCH = S
                    return {ok = false, rejected = true, waiting = true, searching = true, level = first,
                            error = ('looking for a cistern site: fort level %d searched%s, the next one next time%s')
                                :format(first, c1 and ' (in part: out of time)' or '',
                                        S.best and (', the best so far at elevation ' .. tostring(S.best.elevation)) or '')}
                end
            end
            CISTERN_SEARCH = nil
            plan = S.best
            -- (0.117) the best of an earlier level is days old by now: looked at again, the search begun anew when it no longer fits
            if plan then
                local good, vwhy = cistern_plan_valid(plan)
                if not good then
                    return {ok = false, rejected = true, waiting = true, searching = true,
                            error = 'the cistern site found no longer fits (' .. tostring(vwhy) .. '): looked for again'}
                end
                from = 'the search'
            end
            if not plan then
                why = S.why or why
                cut = S.cut ~= nil and S.why == nil
                if S.cut then
                    why = (why and (why .. '; ') or '') .. ('%d fort level(s) searched only in part (out of time)'):format(S.cut)
                end
                why = why or 'no cistern site found'
            end
        end
        if not plan then return {ok = false, error = why, timed_out = cut or nil} end
        if dry_run then return {ok = true, dry_run = true, stage = 'dig', plan = plan} end
        d = {stage = 'dig', plan = plan}
        if second_on ~= false then
            local ok, G = pcall(reqscript, 'ai-water-second-gate')
            if ok and G and G.before_plug then d.second = {} end
        end
        if drain_on ~= false then
            local ok, D = pcall(reqscript, 'ai-cistern-drain')
            if ok and D and D.prepare then
                d.drain = {state = 'pending'}
                D.prepare(_ENV, plan, d.drain)
            end
        end
    end
    local p, z = d.plan, d.plan.cistern.z
    local zw, wx, wy = p.well.z, p.well.x, p.well.y
    local zi = p.intake_z or z                 -- (0.104.145) the source's level: the tunnel, floodgate and plug
    local function wait(why) return {ok = false, rejected = true, waiting = true, stage = d.stage, error = why} end
    local function advance(stage, extra)
        if not dry_run then d.stage = stage; save_cistern(d) end
        local out = {ok = true, stage = stage, dry_run = dry_run or nil}
        for k, v in pairs(extra or {}) do out[k] = v end
        return out
    end

    local function drain_step()
        if drain_on == false or not d.drain or d.drain.state == 'built' or d.drain.state == 'unavailable' then return end
        local why = reqscript('ai-cistern-drain').step(_ENV, p, d.drain, dry_run)
        if not dry_run then
            for level, cells in pairs(cistern_drain_levels(p.drain)) do forbid_items_on(cells, level) end
            save_cistern(d)
        end
        if why then return wait(why) end
    end

    -- (0.104.144) on hold: past the link (opening, the plug, filling, the
    -- well) nothing more is done; an open floodgate is shut
    if CISTERN_HOLD and d.stage ~= 'dig' and d.stage ~= 'building' and d.stage ~= 'linking' then
        local g = building_info(p.floodgate.x, p.floodgate.y, zi, 'Floodgate')
        if not dry_run and cistern_gate_states(p, g) and (p.gate2 or d.lever_id and not lever_pull_pending(d.lever_id)) then
            cistern_feed_pull(d, true, p.gate2 ~= nil)
            return {ok = true, held = true, shut = true, error = CISTERN_HOLD_WHY}
        end
        return {ok = false, rejected = true, held = true, error = CISTERN_HOLD_WHY}
    end
    -- (R29 W3) the emergency gate shown to work: its floodgate seen open, then
    -- seen shut while its lever is linked (only a lever pull shuts it): kept
    -- in the save (gate_proven) and logged once, for the phase's exit check
    if not dry_run and d.lever_id then
        pcall(function()
            local g0 = building_info(p.floodgate.x, p.floodgate.y, zi, 'Floodgate')
            if not (g0 and g0.built) or d.gate_proven then return end
            if not g0.closed then
                if not d.gate_seen_open then d.gate_seen_open = game_tick(); save_cistern(d) end
            elseif d.gate_seen_open then
                local t0 = tile_info(wx, wy, z)
                d.gate_proven = {tick = game_tick(), lever = d.lever_id, gate = d.gate_id, stage = d.stage,
                                 depth = t0 and t0.liquid and t0.depth or 0,
                                 at = {x = p.floodgate.x, y = p.floodgate.y, e = ez(zi)}}
                save_cistern(d)
                print(('[ai-builder] cistern emergency gate proven: floodgate %s at x%d y%d elevation %d shut by its lever %s (stage %s, %d/7)')
                    :format(tostring(d.gate_id), p.floodgate.x, p.floodgate.y, ez(zi), tostring(d.lever_id), d.stage, d.gate_proven.depth))
            end
        end)
    end
    local mended = cistern_gate_mend(d, dry_run)      -- (0.118y) an old plan's gate, where water would go round it
    if mended then return mended end
    if d.stage == 'dig' then
        if dry_run then return {ok = true, dry_run = true, stage = 'dig', plan = p} end
        local room = {}
        for _, c in ipairs(room_tiles(p.cistern)) do
            if not (c.x == wx and c.y == wy) then table.insert(room, {x = c.x, y = c.y, text = 'd'}) end
        end
        local tunnel = {}
        -- (0.105.38) a long tunnel a segment at a time (from the cistern out)
        local tn = #p.tunnel_path - 1
        local first_seg = tn > CISTERN_SEGMENT and CISTERN_SEGMENT or tn
        for i = 1, first_seg do
            table.insert(tunnel, {x = p.tunnel_path[i].x, y = p.tunnel_path[i].y, text = 'd'})
        end
        if tn > first_seg then d.tseg = first_seg end
        if not designate({{x = wx, y = wy, text = 'j'}}, zw, 'dig')
                or not designate({{x = wx, y = wy, text = 'u'}}, z, 'dig')
                or not designate(room, z, 'dig') or (#tunnel > 0 and not designate(tunnel, zi, 'dig')) then
            return {ok = false, error = 'the game would not designate the cistern\'s digging'}
        end
        -- (0.104.145) the shaft: a down stair on the source's level, up/down
        -- stairs through the rock, an up stair at the bottom (diagonal to the room)
        if p.shaft then
            for zz = z, zi do
                local ch = zz == zi and 'j' or (zz == z and 'u' or 'i')
                if not designate({{x = p.shaft.x, y = p.shaft.y, text = ch}}, zz, 'dig') then
                    return {ok = false, error = 'the game would not designate the cistern\'s shaft'}
                end
            end
        end
        return advance('digging', {x = wx, y = wy, elevation = ez(z), tunnel = p.tunnel})
    end
    if d.stage == 'digging' then
        local left = 0
        for _, c in ipairs(room_tiles(p.cistern)) do
            local t = tile_info(c.x, c.y, z)
            if t and t.shape == 'WALL' then left = left + 1 end
        end
        local tdone = d.tseg or (#p.tunnel_path - 1)       -- (0.105.38) the tunnel designated so far
        for i = 1, tdone do
            local t = tile_info(p.tunnel_path[i].x, p.tunnel_path[i].y, zi)
            if t and t.shape == 'WALL' then left = left + 1 end
        end
        if left == 0 and tdone < #p.tunnel_path - 1 then
            -- the segment dug: the next one, its rock checked again first
            -- (solid, no water, aquifer or cavern; the plug's tile stays)
            local nxt = math.min(#p.tunnel_path - 1, tdone + CISTERN_SEGMENT)
            local cells = {}
            for i = tdone + 1, nxt do
                local q = p.tunnel_path[i]
                local t = tile_info(q.x, q.y, zi)
                if not tunnel_stretch_ok(t) then
                    return wait(('the tunnel\'s next stretch is no longer solid rock at x%d y%d (water, an aquifer '
                                 .. 'or a cavern): not dug further'):format(q.x, q.y))
                end
                table.insert(cells, {x = q.x, y = q.y, text = 'd'})
            end
            if dry_run then return {ok = true, dry_run = true, stage = 'digging', tunnel_dug = tdone} end
            if not designate(cells, zi, 'dig') then
                return {ok = false, error = 'the game would not designate the cistern\'s tunnel'}
            end
            d.tseg = nxt < #p.tunnel_path - 1 and nxt or nil
            save_cistern(d)
            return wait(('the cistern\'s tunnel: %d of %d tile(s) designated'):format(nxt, #p.tunnel_path - 1))
        end
        if p.shaft then
            for zz = z, zi do
                local t = tile_info(p.shaft.x, p.shaft.y, zz)
                if t and t.shape == 'WALL' then left = left + 1 end
            end
        end
        local top = tile_info(wx, wy, zw)
        if not top or top.shape ~= 'STAIR_DOWN' and top.shape ~= 'STAIR_UPDOWN' then left = left + 1 end
        if left > 0 then
            if not dry_run then mark_lost(d) end
            return wait(('the cistern is being dug: %d tile(s) left'):format(left))
        end
        if dry_run then return {ok = true, dry_run = true, stage = 'build'} end
        local lv = p.lever
        if not lv then
            -- (0.105.33 L5) looked for again (an old plan, or a floor dug since)
            lv = cistern_lever_spot(wx, wy, zw)
            if not lv then return wait('no free floor for the lever near the well (2-3 tiles from it)') end
            p.lever = lv
            save_cistern(d)
        end
        if not place_pieces(d, p, zi, zw) then return {ok = false, error = 'the game would not place the floodgate or the lever'} end
        return advance('building')
    end
    local gate = building_info(p.floodgate.x, p.floodgate.y, zi, 'Floodgate')
    local any_open, feed_blocked = cistern_gate_states(p, gate)
    local lever = p.lever and building_info(p.lever.x, p.lever.y, zw, 'Trap')
    if d.stage == 'building' then
        if not gate or not lever then          -- (0.118y) placed again, as in the linking stage: it was refused for ever
            if not dry_run and not place_pieces(d, p, zi, zw) then
                return {ok = false, error = 'the floodgate or the lever is gone and the game would not place it again'}
            end
            return wait('the floodgate or the lever is gone: placed again')
        end
        if not gate.built or not lever.built then return wait('the floodgate and the lever are being built') end
        if dry_run then return {ok = true, dry_run = true, stage = 'link'} end
        local okg, G = pcall(reqscript, 'ai-gates')
        if not okg then return {ok = false, error = 'ai-gates missing'} end
        local r = G.link_lever(lever.id, gate.id, false)
        if not r.ok then return r end
        d.lever_id, d.gate_id = lever.id, gate.id
        return advance('linking')
    end
    if d.stage == 'linking' then
        -- (0.104.138) the lever (or the gate) itself gone (Teacheroar: "no
        -- lever with id 273", toppled in a tantrum?) used up the 3 relinks on
        -- a building that wasn't there: take the one standing on its spot, or
        -- place it again, and count afresh
        local function gone(id)
            local ok, b = pcall(function() return df.building.find(id) end)
            return ok and id ~= nil and b == nil
        end
        if gone(d.lever_id) or gone(d.gate_id) then
            if dry_run then return wait('the lever or floodgate is gone: placed again') end
            if lever and lever.built and gate and gate.built then
                d.lever_id, d.gate_id, d.relinks = lever.id, gate.id, 0
                save_cistern(d)
                local r = reqscript('ai-gates').link_lever(d.lever_id, d.gate_id, false)
                if not r.ok then return r end
                return wait('the lever or floodgate was replaced: linked again')
            end
            if (not lever and p.lever and not designate({{x = p.lever.x, y = p.lever.y, text = 'Tl'}}, zw, 'build'))
                    or (not gate and not designate({{x = p.floodgate.x, y = p.floodgate.y, text = 'x'}}, zi, 'build')) then
                return {ok = false, error = 'the lever or floodgate is gone and the game would not place it again'}
            end
            d.relinks = 0
            return advance('building')
        end
        local links = reqscript('ai-gates').lever_links()
        local linked = false
        for _, lid in ipairs(links[d.gate_id] or {}) do if lid == d.lever_id then linked = true end end
        if not linked then
            -- (0.104.110) the link job was lost (cancelled, its mechanisms
            -- taken): Teacheroar waited on it 3,259 steps. Asked for again,
            -- 3 times at most
            local pending = false
            pcall(function()
                local lv = df.building.find(d.lever_id)
                for _, j in ipairs(lv and lv.jobs or {}) do
                    if j.job_type == df.job_type.LinkBuildingToTrigger then pending = true end
                end
            end)
            if pending and not dry_run then pcall(function() reqscript('ai-feat-donow').lever_work(d.lever_id) end) end      -- (0.118: one from before too)
            if pending or dry_run then return wait('the lever is being linked to the floodgate') end
            if (math.tointeger(d.relinks) or 0) >= 3 then
                return {ok = false, rejected = true, needs_player = true,
                    error = 'the link from the lever to the floodgate was lost 3 times; '
                    .. 'link it by hand (the lever beside the well)'}
            end
            -- (0.104.141) why the last one was dropped: DF's newest "cancels
            -- Link a Building" announcement, kept for the Needs you line
            pcall(function()
                local reps = df.global.world.status.reports
                for i = #reps - 1, math.max(0, #reps - 400), -1 do
                    local txt = reps[i].text
                    if txt:find('cancels Link') then d.link_why = txt:gsub('^.-cancels ', ''):sub(1, 120) break end
                end
            end)
            local r = reqscript('ai-gates').link_lever(d.lever_id, d.gate_id, false)
            if not r.ok then return r end
            d.relinks = (math.tointeger(d.relinks) or 0) + 1     -- (0.104.138) only a link really asked for
            save_cistern(d)
            return wait(('the lever link was lost: asked for again (%d)'):format(d.relinks))
        end
        if CISTERN_HOLD then return {ok = false, rejected = true, held = true, error = CISTERN_HOLD_WHY} end
        -- (0.104.145) closed all round, and its source still there, before any water
        local sealed, where, gaps = cistern_sealed(p, d.stage)
        if not dry_run and d.unsealed ~= (where or nil) then d.unsealed = where; save_cistern(d) end
        if not sealed then
            -- (0.104.168) the AI walls it up itself where it safely can
            return cistern_close_gaps(d, p, gaps, dry_run, save_cistern)
        end
        if not dry_run and (d.sealing or d.unsealed_why) then d.sealing, d.unsealed_why = nil, nil; save_cistern(d) end
        if p.river then
            -- (r2h1) a river's water beside the plug (frozen, or low: the plug waits)
            local wt = tile_info(p.water.x, p.water.y, zi)
            if not river_water(wt) and not still_water(wt) then
                return wait(wt and wt.material == 'FROZEN_LIQUID' and 'the river beside the plug is frozen: the plug waits for the thaw'
                            or 'the river beside the plug is low or gone: the plug waits for its water')
            end
        elseif iced(tile_info(p.water.x, p.water.y, zi)) then
            -- (0.118y) a pool under ice counted as gone: a cistern linked in winter was given up after 28 of its 84 days
            if not dry_run and d.source_gone_since then d.source_gone_since = nil; save_cistern(d) end
            return wait('the water beside the plug is frozen: the plug waits for the thaw')
        elseif not still_water(tile_info(p.water.x, p.water.y, zi)) then
            -- (fix148 W3) a dead end the brain gives up: waited CISTERN_DRY_DAYS
            -- (a pool low for a while may fill again), then dead (the brain
            -- retires it as for a leak; it was asked for ever before)
            local now_t = game_tick()
            if not dry_run and not d.source_gone_since then d.source_gone_since = now_t; save_cistern(d) end
            local days = math.max(0, (now_t - (math.tointeger(d.source_gone_since) or now_t)) // 1200)
            if days >= CISTERN_DRY_DAYS then
                return {ok = false, rejected = true, dead = true, stage = d.stage, source_gone = days,
                        error = ('the cistern\'s source is gone (no still water beside the plug) for %d days: '
                                 .. 'retire it'):format(days)}
            end
            return {ok = false, rejected = true, waiting = true, stage = d.stage, source_gone = days,
                    error = ('the cistern\'s source is gone (no still water beside the plug) for %d day(s): '
                             .. 'retired after %d'):format(days, CISTERN_DRY_DAYS)}
        end
        if not dry_run and d.source_gone_since then d.source_gone_since = nil; save_cistern(d) end
        if dry_run then return {ok = true, dry_run = true, stage = 'open'} end
        -- (0.104.145, review) the gate stays shut: the plug is dug first with
        -- nobody inside (DFHack dig-now), then the gate opened at once. A miner
        -- digging it by hand had to flee back down a shaft filling faster than
        -- the room, through water a dwarf won't wade
        return advance('opening')
    end
    if d.stage == 'opening' then
        if d.second and not p.gate2 and (second_on ~= false or d.second.gate) then
            local why = reqscript('ai-water-second-gate').before_plug('cistern', _ENV, d, dry_run)
            if not dry_run then save_cistern(d) end
            if why then return wait(why) end
            gate = building_info(p.floodgate.x, p.floodgate.y, zi, 'Floodgate')
            any_open, feed_blocked = cistern_gate_states(p, gate)
        end
        if gate and feed_blocked and d.plug_by_hand then
            local floods = flood_ask(p, dry_run)
            if floods then return wait('the plug waits: ' .. floods) end
            if not dry_run and not lever_pull_pending(d.lever_id) then cistern_feed_pull(d, false, false) end      -- (0.118y) the job dropped or refused: it was waited for, for ever
            return wait('a dwarf is on the way to pull the lever (open the floodgate)')
        end
        -- (0.105.33 L5) the gate open before the plug is dug (the player opened
        -- it, or a late pull did): shut at once, the plug dug with it shut
        if not d.plug_by_hand and any_open and (d.lever_id or p.gate2) then
            if dry_run then return {ok = true, dry_run = true, stage = 'shut'} end
            cancel_lever_pulls(d.lever_id)
            local ok, out = cistern_feed_pull(d, true, true)
            if not ok then return {ok = false, error = 'lever pull failed: ' .. tostring(out)} end
            return wait('the floodgate stood open before the plug was dug: shut at once, the plug next')
        end
        if gate and gate.built and gate.closed and not d.plug_by_hand and d.drain and d.drain.state ~= 'deferred' then
            local draining = drain_step()
            if draining then return draining end
        end
        -- (0.104.0, map safety) the water comes in when the plug is dug: no one
        -- else may be in the cistern or its tunnel then. The plug waits until
        -- both are empty, and what lies there is forbidden (no hauler goes in
        -- for it); only the miner who digs the plug goes in, and out through
        -- the open floodgate
        local inside = cistern_inside(p, z)
        local n = zi == z and units_on_tiles(inside, z)
            or (units_on_tiles(room_tiles(p.cistern), z) + units_on_tiles(cistern_way(p), zi))
        if p.shaft then
            for zz = z, zi do n = n + units_on_tiles({{x = p.shaft.x, y = p.shaft.y}}, zz) end
        end
        for level, cells in pairs(cistern_drain_levels(p.drain)) do n = n + units_on_tiles(cells, level) end
        if n > 0 then
            return wait(('%d creature(s) in the cistern or its tunnel: the plug waits until it is empty'):format(n))
        end
        local sealed, where, gaps = cistern_sealed(p, d.stage)
        if not dry_run and d.unsealed ~= (where or nil) then d.unsealed = where; save_cistern(d) end
        if not sealed then
            -- (0.104.168) the AI walls it up itself where it safely can; the plug waits
            return cistern_close_gaps(d, p, gaps, dry_run, save_cistern)
        end
        if not dry_run and (d.sealing or d.unsealed_why) then d.sealing, d.unsealed_why = nil, nil; save_cistern(d) end
        if type(p.shaft) ~= 'table' then      -- (0.118) no diagonal breaks the pressure here: looked at once more
            local safe, unsafe = water_body_safe(p.water.x, p.water.y, zi)
            if not safe then return wait(unsafe .. ': the plug waits') end
        end
        local floods = flood_ask(p, dry_run)
        if floods then return wait('the plug waits: ' .. floods) end
        if dry_run then return {ok = true, dry_run = true, stage = 'plug'} end
        if zi == z then
            forbid_items_on(inside, z)
        else
            forbid_items_on(room_tiles(p.cistern), z)
            forbid_items_on(cistern_way(p), zi)
        end
        for level, cells in pairs(cistern_drain_levels(p.drain)) do forbid_items_on(cells, level) end
        -- dig-now: the plug gone at once, the gate still shut; then the gate opened
        -- (0.105.40b) the dig guard: a plug by raw adamantine, the spire or the underworld is never dug
        -- (0.105.40b fix) held with the guard's reason (kept: d.guard_held), the
        -- refusal counted once for the tile however often this step runs
        local pos = ('%d,%d,%d'):format(p.plug.x, p.plug.y, zi)
        local deep = dig_check_tiles({{x = p.plug.x, y = p.plug.y}}, zi, (not dry_run) and 'cistern_plug' or nil)
        if deep then
            local why = ('the plug at x%d y%d, elevation %d is left alone (%s): it guards the underworld'):format(
                p.plug.x, p.plug.y, ez(zi), deep)
            local okE, gerr = pcall(function() return util_module().GUARD_ERR end)
            if okE and gerr and deep == gerr then     -- (fix41-ff) a read error: waits, read again next step
                why = ('the plug at x%d y%d, elevation %d waits: %s (read again next time)'):format(
                    p.plug.x, p.plug.y, ez(zi), deep)
            end
            if not dry_run and d.guard_held ~= why then d.guard_held = why; save_cistern(d) end
            return {ok = false, rejected = true, held = true, stage = d.stage, error = why}
        end
        if not dry_run and d.guard_held then d.guard_held = nil; save_cistern(d) end
        if not d.plug_by_hand and gate and gate.closed then
            local swims = swim_ask('plug_waits', p)      -- (0.116) on trial: not opened to what swims there
            if swims then
                local r = wait('the plug waits: ' .. swims)
                r.swim = true
                return r
            end
            local marked = designate({{x = p.plug.x, y = p.plug.y, text = 'd'}}, zi, 'dig')
            local before = tile_info(p.plug.x, p.plug.y, zi)
            local ran, said, code = pcall(dfhack.run_command_silent, 'dig-now', pos, pos)
            local pt = tile_info(p.plug.x, p.plug.y, zi)
            if pt and pt.shape ~= 'WALL' then
                d.plug_fail = nil
                cistern_wake(p)
                local ok, out = cistern_feed_pull(d, false, true)
                if not ok then return {ok = false, error = 'lever pull failed: ' .. tostring(out)} end
                return advance('filling', {plug = 'dug at once', opened = true})
            end
            -- no dig-now here: the old way (the gate opened, a miner digs it),
            -- never down a shaft (the miner would drown fleeing it)
            if p.shaft then
                local seen = plug_words(before, pt, marked, ran, said, code, p.plug.x, p.plug.y, zi)
                d.plug_fail = {n = (math.tointeger(d.plug_fail and d.plug_fail.n) or 0) + 1, why = seen}
                save_cistern(d)
                -- (0.109) the order taken back: left standing, a miner may go down and dig it (E, 29 Nov: refused
                -- at 06:14, the water in by 06:38)
                pcall(function()
                    local W = reqscript('ai-waterworks')
                    W.undesignate({{x = p.plug.x, y = p.plug.y, z = zi}})
                    W.cancel_dig_jobs({{x = p.plug.x, y = p.plug.y, z = zi}})
                    job_tiles(true)
                end)
                return {ok = false, rejected = true, needs_player = true,
                        error = 'DFHack\'s dig-now didn\'t dig the plug, and a miner digging it would drown in the shaft (' .. seen .. ')'}
            end
            d.plug_by_hand = true
            save_cistern(d)
            local ok, out = cistern_feed_pull(d, false, false)
            if not ok then return {ok = false, error = 'lever pull failed: ' .. tostring(out)} end
            return wait('dig-now isn\'t here: the gate opened, a miner digs the plug')
        end
        -- (0.105.33 L5) never by hand down a shaft (the miner would drown in it)
        if p.shaft then
            return {ok = false, rejected = true, needs_player = true,
                    error = 'the plug can\'t be dug by hand: a miner digging it would drown in the shaft'}
        end
        if not designate({{x = p.plug.x, y = p.plug.y, text = 'd'}}, zi, 'dig') then
            if not dry_run then
                d.plug_fail = {n = (math.tointeger(d.plug_fail and d.plug_fail.n) or 0) + 1, why = 'the game takes no mark on it'}
                save_cistern(d)
            end
            return {ok = false, error = 'the game would not designate the plug'}
        end
        return advance('plug')
    end
    local st = cistern_status()
    -- (0.104.145) the leak guard: water over the cistern (on the well's level
    -- over the room or round it) means it is getting out: the floodgate is
    -- shut at once and the player told
    if d.stage ~= 'dig' and d.stage ~= 'digging' and d.stage ~= 'building' and d.stage ~= 'linking' then
        local leak = cistern_leak_at(p)      -- (0.109.2) shared with the report (ai-builder-cistern-status)
        if not leak and d.leak and gate and not any_open then
            -- the water gone from over it and it is closed again: tried once
            -- more (a second leak keeps it shut for good)
            local ok_, where, gaps = cistern_sealed(p, d.stage)
            if ok_ == true and (d.leaks or 0) < 2 and not dry_run then
                d.leak = nil
                d.unsealed, d.sealing, d.unsealed_why = nil, nil, nil
                save_cistern(d)
            elseif ok_ ~= true and (d.leaks or 0) < 2 then
                -- (0.105.36 D3) a gap is why it leaked: walled up by the AI
                -- (the leak kept, so no water comes in until it is closed;
                -- a gap the game won't let it close retires it in the brain)
                if not dry_run then d.unsealed = where or d.unsealed; save_cistern(d) end
                local r = cistern_close_gaps(d, p, gaps, dry_run, save_cistern)
                r.leak, r.leaks = d.leak, math.tointeger(d.leaks)
                return r
            end
        end
        if d.leak and not leak then
            -- (v35 fix) waiting (the brain asks again in 2 days), not a refusal
            return {ok = false, rejected = true, waiting = true, leak = d.leak, leaks = math.tointeger(d.leaks),
                    error = 'the cistern leaked at ' .. d.leak .. ': its floodgate stays shut until it is closed '
                        .. 'all round again'}
        end
        if leak then
            if any_open and (d.lever_id or p.gate2) and not dry_run then cistern_feed_pull(d, true, true) end
            -- (v35 fix) one leak is counted once, not on every step while the water stands over it
            if not d.leak then d.leaks = (d.leaks or 0) + 1 end
            d.leak = leak
            if not dry_run then save_cistern(d) end
            return {ok = false, rejected = true, waiting = true, leak = leak, shut = true,
                    leaks = math.tointeger(d.leaks),
                    error = 'water over the cistern at ' .. leak .. ': its floodgate shut at once'}
        end
    end
    if d.stage == 'plug' then
        local t = tile_info(p.plug.x, p.plug.y, zi)
        if t and t.shape == 'WALL' then return wait('the plug is being dug (then the water comes in)') end
        return advance('filling')
    end
    if d.stage == 'filling' then
        if st.depth < CISTERN_FULL then
            local why = st.path and (' (gate %s; %s)'):format(st.gate or '?', path_words(st.path)) or ''
            if dry_run then return wait(('the cistern is filling: %d/7%s'):format(st.depth, why)) end
            -- (0.119) days with the gate shut, ice or no water by the plug are no days it took none
            local by = d.woken_at and tile_info(p.water.x, p.water.y, zi)
            if d.woken_at and not (gate and gate.built and not feed_blocked and by and by.liquid and not iced(by)) then
                d.woken_at = nil
                save_cistern(d)
            end
            -- (0.104.100) the gate shut (the flood rule, while dwarves stood in deep
            -- water): reopened after CISTERN_REOPEN_DAYS with nobody in deep water
            -- (Teacheroar sat at 5/7 behind a shut gate from 03:18 all night)
            local swims = gate and feed_blocked and swim_ask('held', d)      -- (0.116) ai-cistern-swim opens what it shut
            if swims then return wait(('the cistern is filling: %d/7; %s'):format(st.depth, swims)) end
            if gate and gate.built and feed_blocked and d.lever_id then
                local now_t = game_tick()
                local wet = citizens_in_deep_water()
                if wet > 0 or not d.shut_seen then
                    d.shut_seen = now_t
                    save_cistern(d)
                end
                if (d.reopens or 0) >= CISTERN_MAX_REOPENS then
                    return wait(('the cistern is filling: %d/7, its floodgate shut after %d floods: it stays shut '
                                 .. '(open it by its lever when the cause is found)'):format(st.depth, d.reopens))
                end
                local days = (now_t - d.shut_seen) // 1200
                if wet == 0 and days >= CISTERN_REOPEN_DAYS and not CISTERN_HOLD then
                    if lever_pull_pending(d.lever_id) then
                        return wait('a dwarf is on the way to pull the cistern\'s lever (reopening it)')
                    end
                    -- (0.104.168) never reopened while it isn't closed where the water
                    -- goes (the gate may have been shut for exactly that): closed first
                    local sealed, where, gaps = cistern_sealed(p, d.stage)
                    if not sealed then
                        if not dry_run then d.unsealed = where; save_cistern(d) end
                        return cistern_close_gaps(d, p, gaps, dry_run, save_cistern)
                    end
                    local floods = flood_ask(p, dry_run)
                    if floods then return wait('not opened again: ' .. floods) end
                    d.unsealed, d.sealing, d.unsealed_why = nil, nil, nil
                    -- (0.118y) at once: a dwarf's pull dropped three times counted as three floods, and it stayed shut for good
                    local ok, out = cistern_feed_pull(d, false, true)
                    if not ok then return {ok = false, error = 'lever pull failed: ' .. tostring(out)} end
                    d.reopens, d.shut_seen = (d.reopens or 0) + 1, nil
                    save_cistern(d)
                    return {ok = true, stage = 'filling', reopened = true, depth = st.depth,
                            error = ('the floodgate was shut for a flood; nobody has stood in deep water for %d days: '
                                     .. 'reopened to finish filling (%d of %d)'):format(days, d.reopens, CISTERN_MAX_REOPENS)}
                end
                return wait(('the cistern is filling: %d/7, its floodgate shut (%s): it reopens after %d days with '
                             .. 'nobody in deep water'):format(st.depth, wet > 0 and (wet .. ' in deep water now')
                                                              or (days .. ' day(s) dry so far'), CISTERN_REOPEN_DAYS))
            end
            -- (0.104.94) the source dried up (a surface pool evaporates): after
            -- CISTERN_DRY_DAYS with no water there and none in the cistern, the
            -- floodgate is shut and the cistern retired; the next one is planned
            -- afresh (this room no longer counts as solid rock)
            local src = tile_info(p.water.x, p.water.y, zi)
            -- (r2h1) a river frozen in winter is not dried up: it flows again in spring
            -- (0.118y) nor is a pool
            local frozen = iced(src)
            -- (0.118y) under CISTERN_LOW, not at 0/7 alone: a pool gone after its first water left it at 2/7 for ever
            local dry = st.depth < CISTERN_LOW and not (src and src.liquid) and not frozen
            local now_t = game_tick()
            if frozen and st.depth == 0 then
                return wait(('the cistern is filling: 0/7; its source (%s) is frozen: it fills after the thaw%s')
                            :format(tostring(p.source), why))
            end
            if dry then
                d.dry_since = d.dry_since or now_t
                save_cistern(d)
                if now_t - d.dry_since >= CISTERN_DRY_DAYS * 1200 then
                    -- (0.118y) at once, and not forgotten while it stands open: nothing looks after a retired one's gate
                    if any_open and (d.lever_id or p.gate2) then
                        local ok, out = cistern_feed_pull(d, true, true)
                        if not ok then return {ok = false, error = 'lever pull failed: ' .. tostring(out)} end
                    end
                    local old = site_get(CISTERN_KEY .. '/retired')
                    table.insert(old, {cistern = p.cistern, source = p.source, tunnel_path = p.tunnel_path, intake_z = p.intake_z,
                                       shaft = p.shaft, drain = p.drain, why = 'the source dried up', at = now_t})
                    site_put(CISTERN_KEY .. '/retired', old)
                    site_put(CISTERN_KEY, {})
                    return {ok = true, stage = 'retired', retired = true,
                            error = ('the cistern\'s source (%s) dried up for %d days: its floodgate shut and the cistern '
                                     .. 'retired; the next one is planned afresh'):format(tostring(p.source), CISTERN_DRY_DAYS)}
                end
                return wait(('the cistern is filling: %d/7; its source (%s) is dry for %d day(s)%s')
                            :format(st.depth, tostring(p.source), (now_t - d.dry_since) // 1200, why))
            elseif d.dry_since then
                d.dry_since = nil
                save_cistern(d)
            end
            -- (0.104.96) the tunnel cleared only while there is water to let in
            -- (it ran first and kept the dry check from ever counting)
            -- (0.104.94) a tree grown in the tunnel (a trunk is a wall), or rock
            -- left: felled or dug again
            local blocked = 0
            local way = {}
            for i = 1, #p.tunnel_path - 1 do table.insert(way, p.tunnel_path[i]) end
            table.insert(way, p.plug)
            for _, c in ipairs(way) do
                local t = tile_info(c.x, c.y, zi)
                if t and t.shape == 'WALL' and t.material ~= 'FROZEN_LIQUID' and not t.designated then
                    blocked = blocked + 1
                    if t.material == 'TREE' or t.material == 'ROOT' then
                        fell_tree(c.x, c.y, zi)
                    else
                        designate({{x = c.x, y = c.y, text = 'd'}}, zi, 'dig')
                    end
                end
            end
            if blocked > 0 then
                return wait(('the cistern is filling: %d/7; %d tile(s) on the water\'s way blocked: felled or dug again%s')
                            :format(st.depth, blocked, why))
            end
            -- (0.104.119) water stands no higher than its source: a cistern at
            -- 4/7 or more that hasn't risen for CISTERN_LEVEL_DAYS with its
            -- gate open is as full as it gets (it waited at 5/7 for good)
            local now_t = game_tick()
            if d.depth_seen ~= st.depth or st.gate == 'shut' then
                d.depth_seen, d.depth_tick = st.depth, now_t
                save_cistern(d)
            end
            local still = (now_t - (math.tointeger(d.depth_tick) or now_t)) // 1200
            if not (st.depth >= CISTERN_LEVEL_MIN and still >= CISTERN_LEVEL_DAYS) then
                -- (0.119) the gate open and still filling: the game is told again that the water may flow
                if gate and gate.built and not feed_blocked and src and src.liquid and not frozen then
                    cistern_wake(p)
                    if not d.woken_at then d.woken_at = now_t; save_cistern(d) end
                end
                return wait(('the cistern is filling: %d/7%s'):format(st.depth, why))
            end
        end
        if dry_run then return {ok = true, dry_run = true, stage = 'hole'} end
        -- (0.118y) at once: nothing asked again for a dwarf's pull that was dropped, and hole and well were made over running water
        if any_open then
            local ok, out = cistern_feed_pull(d, true, true)
            if not ok then return {ok = false, error = 'lever pull failed: ' .. tostring(out)} end
        end
        if not designate({{x = wx, y = wy, text = 'h'}}, zw, 'dig') then
            return {ok = false, error = 'the game would not channel the well\'s hole'}
        end
        return advance('hole', {depth = st.depth})
    end
    if d.stage == 'hole' then
        local t = tile_info(wx, wy, zw)
        if t and t.shape ~= 'EMPTY' and t.shape ~= 'RAMP_TOP' then
            if not dry_run then mark_lost(d) end
            return wait('the well\'s hole is being dug')
        end
        if dry_run then return {ok = true, dry_run = true, stage = 'well'} end
        if not designate({{x = wx, y = wy, text = 'l'}}, zw, 'build') then
            return {ok = false, error = 'the game would not place the well'}
        end
        return advance('well')
    end
    if d.stage == 'well' then
        local w = building_info(wx, wy, zw, 'Well')
        if not w then                 -- (0.118y) its site called off or toppled: it was waited for, for ever
            if not dry_run and not designate({{x = wx, y = wy, text = 'l'}}, zw, 'build') then
                return {ok = false, error = 'the game would not place the well'}
            end
            return wait('the well is gone: placed again')
        end
        if not w.built then return wait('the well is being built') end
        return advance('done', {depth = st.depth})
    end
    -- done: keep it topped up
    -- (r33b) top_up_pull: a dwarf's pull, or (instant) the lever at once, the
    -- queued pulls taken away first
    local function top_up_pull(shut, now_)
        if not now_ then return cistern_feed_pull(d, shut, false) end
        local cancelled = lever_pull_pending(d.lever_id) and cancel_lever_pulls(d.lever_id) or nil
        local ok, out = cistern_feed_pull(d, shut, true)
        return ok, out, nil, cancelled
    end
    local lever_ok = cistern_lever_link(d, gate).linked      -- (0.109.2) the link itself, not the saved id
    if gate and gate.built and lever_ok then
        if drain_on ~= false and not any_open and st.drain_pending then
            local previous = d.drain.state
            local draining = drain_step()
            if draining then return draining end
            if d.drain.state ~= previous then return {ok = true, stage = 'done', drain = d.drain.state} end
        end
        if feed_blocked and st.depth < CISTERN_LOW and not CISTERN_HOLD then
            local swims = swim_ask('held', d)
            if swims then return wait('not refilled yet: ' .. swims) end
            local sealed, where, gaps = cistern_sealed(p, d.stage)
            if not sealed then
                if not dry_run then d.unsealed = where; save_cistern(d) end
                -- (0.104.168) the AI walls it up itself where it safely can; not refilled till then
                return cistern_close_gaps(d, p, gaps, dry_run, save_cistern)
            end
            if not dry_run and (d.unsealed or d.sealing or d.unsealed_why) then
                d.unsealed, d.sealing, d.unsealed_why = nil, nil, nil; save_cistern(d)
            end
            local floods = flood_ask(p, dry_run)
            if floods then return wait('not refilled: ' .. floods) end
            if dry_run then return {ok = true, dry_run = true, refill = true, instant = instant and true or nil} end
            local ok, out, pending, cancelled = top_up_pull(false, instant)
            return {ok = ok, stage = 'done', refill = true, depth = st.depth, pending = pending,
                    instant = instant and true or nil, cancelled_pulls = cancelled,
                    error = not ok and out or nil}
        elseif any_open and st.depth >= CISTERN_FULL then
            if dry_run then return {ok = true, dry_run = true, shut = true, instant = instant and true or nil} end
            local ok, out, pending, cancelled = top_up_pull(true, instant)
            return {ok = ok, stage = 'done', shut = true, depth = st.depth, pending = pending,
                    instant = instant and true or nil, cancelled_pulls = cancelled,
                    error = not ok and out or nil}
        end
    end
    -- (fix148 W3) a refill or a shut wanted and no lever the AI can pull: said
    -- so (it said "built and full enough", and the brain asked again for ever)
    if gate and gate.built and not lever_ok
            and ((feed_blocked and st.depth < CISTERN_LOW) or (any_open and st.depth >= CISTERN_FULL)) then
        return {ok = false, rejected = true, done = true, stage = 'done', depth = st.depth, no_lever = true,
                error = 'the cistern\'s floodgate has no lever linked to it: the AI can\'t '
                        .. (gate.closed and 'open it to refill' or 'shut it')}
    end
    return {ok = false, rejected = true, done = true, stage = 'done', depth = st.depth,
            error = 'the cistern is built and full enough'}
end
