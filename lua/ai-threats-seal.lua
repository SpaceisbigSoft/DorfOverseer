-- ai-threats-seal: seal_cavern (a cavern's openings walled or opened by
-- lever) and the creatures that breathe fire (fire_breath_of,
-- mark_fire_breathers).
--
-- (0.105.119) A part of ai-threats (split off ai-threats-actions when it
-- reached the size limit), not a script of its own: ai-threats.lua loads it
-- into its own environment, right after ai-threats-actions, so every name
-- here is reqscript('ai-threats').name and the names defined there are in
-- reach.

if not PART_LOCALS then qerror('ai-threats-seal is a part of ai-threats; run ai-threats') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-threats-seal'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local U, report_citizens, now_tick, name_of, save_state, okey, watcher_held, lure_open_ids, insane_held, citizens = PART_LOCALS.U, PART_LOCALS.report_citizens, PART_LOCALS.now_tick, PART_LOCALS.name_of, PART_LOCALS.save_state, PART_LOCALS.okey, PART_LOCALS.watcher_held, PART_LOCALS.lure_open_ids, PART_LOCALS.insane_held, PART_LOCALS.citizens   -- (0.105.119) the hub's and earlier parts' locals

-- (0.105.0 review) a citizen down in the cavern (on a cavern tile between
-- its levels, z1..z2): the seal would shut them out on the far side.
-- (r138 G2) far: {zs = {{lo, hi}, ...} (the great beasts' own cavern layers'
-- levels), groups = {[walk group] = true} (the beasts' walk groups)}: only a
-- citizen in a beast's own layer, or one it can walk to, counts (A, 29 Nov:
-- the seal refused for a dwarf in Cavern1 with the beast in Cavern2). nil
-- (a beast's layer can't be told): every citizen in z1..z2, as before.
function citizen_in_cavern(z1, z2, far)
    if not z1 or not z2 then return nil end
    local lo, hi = math.min(z1, z2), math.max(z1, z2)
    local gids = cavern_gids()          -- (0.105.51) a cavern layer's tile, not the surface river's
    local zs = type(far) == 'table' and type(far.zs) == 'table' and far.zs or nil
    local groups = type(far) == 'table' and type(far.groups) == 'table' and far.groups or {}
    local ok, who = pcall(function()
        for _, u in ipairs(report_citizens(true)) do
            local p = u.pos
            if p.z >= lo and p.z <= hi and on_cavern_tile(p.x, p.y, p.z, gids) then
                if not zs then return u end
                for _, r in ipairs(zs) do
                    local a, b = tonumber(r[1] or r.z1), tonumber(r[2] or r.z2)
                    if a and b and p.z >= math.min(a, b) and p.z <= math.max(a, b) then return u end
                end
                local okg, g = pcall(dfhack.maps.getWalkableGroup, xyz2pos(p.x, p.y, p.z))
                if okg and g and g ~= 0 and groups[g] then return u end
            end
        end
    end)
    return ok and who or nil
end

-- (fb-round workers) Every citizen on a cavern tile between z1..z2 (any
-- layer): the ones the recall calls up. {} without levels.
function citizens_in_caverns(z1, z2)
    if not z1 or not z2 then return {} end
    local lo, hi = math.min(z1, z2), math.max(z1, z2)
    local gids = cavern_gids()
    local out = {}
    pcall(function()
        for _, u in ipairs(report_citizens(true)) do
            local p = u.pos
            if p.z >= lo and p.z <= hi and on_cavern_tile(p.x, p.y, p.z, gids) then table.insert(out, u) end
        end
    end)
    return out
end

-- (fb-round workers) The seal locks now, whatever the recall's wait: one of
-- the plan's beasts (beast_ids) within the recall's NEAR_TILES of a way down
-- (the seal's tiles and the openings on record). Its name, or nil.
local function recall_lock_now(opts, tiles, d)
    local ways = {}
    for _, p in ipairs(tiles or {}) do table.insert(ways, p) end
    for _, o in pairs(type(d) == 'table' and type(d.openings) == 'table' and d.openings or {}) do
        if type(o) == 'table' and tonumber(o.x) then table.insert(ways, {x = o.x, y = o.y, z = o.z}) end
    end
    if #ways == 0 then return nil end
    local okr, R = pcall(reqscript, 'ai-cavern-recall')
    if not okr then return nil end
    for _, id in ipairs(type(opts.beast_ids) == 'table' and opts.beast_ids or {}) do
        local hit
        pcall(function()
            local u = df.unit.find(tonumber(id))
            if u and not dfhack.units.isDead(u) and R.near_way({x = u.pos.x, y = u.pos.y, z = u.pos.z}, ways,
                    tonumber(opts.recall_near) or R.NEAR_TILES) then
                hit = name_of(u)
            end
        end)
        if hit then return hit end
    end
    return nil
end

-- (fb-round fix, verifier 141 #1) The recall burrow let go (every member
-- out, its tiles cleared). Never raises; nothing on a dry run.
local function recall_release(why, dry_run)
    if dry_run then return nil end
    local ok, r = pcall(function() return reqscript('ai-cavern-recall').release(false, why) end)
    return ok and r or nil
end

-- (r138 G2) The far-side test's beast facts from the planner's opts:
-- {zs, groups} (the groups read from the beasts' own tiles now), or nil
-- when no layer was given (the whole range counts).
local function far_side_of(opts)
    if type(opts) ~= 'table' or type(opts.beast_zs) ~= 'table' or #opts.beast_zs == 0 then return nil end
    local far = {zs = {}, groups = {}}
    for _, r in ipairs(opts.beast_zs) do
        if type(r) == 'table' then
            local a, b = tonumber(r[1] or r.z1), tonumber(r[2] or r.z2)
            if a and b then table.insert(far.zs, {a, b}) end
        end
    end
    if #far.zs == 0 then return nil end
    for _, id in ipairs(type(opts.beast_ids) == 'table' and opts.beast_ids or {}) do
        pcall(function()
            local u = df.unit.find(tonumber(id))
            if u then
                local g = dfhack.maps.getWalkableGroup(xyz2pos(u.pos.x, u.pos.y, u.pos.z))
                if g and g ~= 0 then far.groups[g] = true end
            end
        end)
    end
    return far
end

-- The caverns sealed: the doors and hatches on the given tiles (the way
-- down to the cavern: where the fort's ground meets it, the stair column)
-- locked; open: unlocked (only those the AI locked). (0.105.0 review) only
-- on those very tiles (no longer every door within a tile of them), and
-- refused while a citizen is down in the cavern (z1..z2: its levels).
-- (0.105.26) openings: every opening on record too (state.openings), but
-- never a cavern well's shaft hatch (its lever and the shaft watcher work
-- it, and the bucket needs it open whenever no great beast is about); a
-- door or hatch on a lever is shut by that lever (a lock does nothing to
-- it) when the lever works nothing else, and opened by it again after. The
-- doors and hatches found are put on record as openings. Said in the game.
local function announce(text, color)
    pcall(function() dfhack.gui.showAnnouncement('AI Overseer: ' .. text, color or COLOR_YELLOW, true) end)
end

-- a lever that works this building and nothing else, or nil
local function own_lever(bid)
    local ok, lid = pcall(function()
        local G = reqscript('ai-gates')
        local links = G.lever_links()
        for _, l in ipairs(links[bid] or {}) do
            local targets = G.lever_targets(links, l)
            if #targets == 1 and targets[1] == bid then return l end
        end
    end)
    return ok and lid or nil
end

-- (r140 G7) The seal's locked doors handed to ai-util's door guard: no other
-- rule unlocks them while the seal is in place (lock_door refuses an unlock
-- whose `why` isn't 'seal'). d: the state, as it stands.
function hold_seal_doors(d)
    local ids = {}
    pcall(function() for id in pairs(seal_holds(d or load_state()).locked) do ids[id] = true end end)
    pcall(function() U.hold_seal_doors(ids) end)
    return ids
end

-- (r140 G7) A building destroyer breaks doors and hatches (B, 29 Nov: door
-- 609 found unlocked before each of three seals, the beast came up it): a
-- drawbridge it can't break is raised too where the way down has one. The
-- cavern entrances (ai-gates) holding one of these doors: their bridges on
-- a lever, not raised, nobody of the fort's on or beside them (bridge_hold),
-- raised at once. {[bridge id] = lever}, and how many could not be.
-- (0.118) put on record as a seal that stands: what the last one left behind (a bridge still up, `opening`) is a new one now
local function live(rec, t)
    if rec.opening then rec.opening, rec.tick = nil, t end
    return rec
end

RAISE_AGAIN = 300              -- ticks after a pull before the bridge is judged by its flags again
local function raise_way_bridges(ids, rec, dry_run)
    local raised, failed, down = {}, 0, {}
    pcall(function()
        local G = reqscript('ai-gates')
        for _, e in ipairs(type(G.GATES) == 'table' and G.GATES.entrances or {}) do
            local ours = false
            for _, g in ipairs(e.kind == 'cavern' and e.equipment or {}) do
                if ids[g.id] then ours = true end
            end
            -- (0.118y) one that would not rise is asked again though the way's door is broken since
            for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
                for _, g in ipairs(list) do if type(rec.unraised) == 'table' and rec.unraised[tostring(g.id)] then ours = true end end
            end
            if ours then
                for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
                    for _, g in ipairs(list) do
                        if g.kind == 'bridge' and g.lever_id and not raised[g.id]
                                and not (type(rec.raised_at) == 'table' and rec.raised_at[tostring(g.id)]      -- (0.118: pulled just now;
                                         and now_tick() - rec.raised_at[tostring(g.id)] < RAISE_AGAIN) then       -- else looked at again: down once more, or its lever out of step)
                            local b = df.building.find(g.id)
                            local okr, up = pcall(function()
                                local f = b.gate_flags
                                return f.raised and not f.lowering or f.raising
                            end)
                            if b and okr and not up then
                                local okh, held = pcall(G.bridge_hold, b, true)
                                if not okh or held then
                                    failed, down[tostring(g.id)] = failed + 1, true
                                elseif dry_run then
                                    raised[g.id] = g.lever_id
                                else
                                    local okp, done = pcall(G.pull_instant, g.lever_id)
                                    if okp and done then raised[g.id] = g.lever_id else failed, down[tostring(g.id)] = failed + 1, true end
                                end
                            end
                        end
                    end
                end
            end
        end
    end)
    return raised, failed, down
end

-- (item12) The recall alone: a great beast below the fort hasn't seen, one
-- that can't walk to the dwarves (C 5 Dec: Knotechoes hidden in Cavern2,
-- planters at work in Cavern1 for 14 days; when it could reach them the seal
-- was refused for them and three were killed). Every citizen on a cavern
-- tile is called up (the recall burrow) and nothing is locked: nobody shut
-- out, no wait begun. The plan is kept (recall_only) so the recall isn't
-- released as planless; the watcher leaves it be; the planner renews it each
-- cycle, opens it (seal_cavern open: nothing sealed, the recall released)
-- once no great beast is left, or replaces it with a real seal.
function recall_only(d, rec, layer, t, z1, z2, dry_run)
    if rec and not rec.opening then
        return {ok = false, rejected = true, nothing_to_do = true, recall_only = true,
                error = 'the ways into the caverns are sealed already: no recall alone'}
    end
    local below = citizens_in_caverns(z1, z2)
    -- (0.109.4) and those in the cavern way's own dug tunnel, whom the planner counts as beyond its gate:
    -- no cavern tile, so nobody was called up (B, 24 Dec 06:34-07:20: 29 calls, 0 below, 0 called up)
    pcall(function()
        local CW, have = reqscript('ai-cavern-way'), {}
        for _, u in ipairs(below) do have[u.id] = true end
        for _, u in ipairs(CW.beyond(U.site_get(CW.SITE_KEY, {}), false).us or {}) do
            if not have[u.id] then table.insert(below, u) end
        end
    end)
    local cr = {ok = true, added = 0}
    if #below > 0 then
        local okr, r = pcall(function() return reqscript('ai-cavern-recall').call_up(below, dry_run) end)
        cr = okr and type(r) == 'table' and r or {ok = false, error = tostring(r):sub(1, 120)}
    end
    if not dry_run then
        local prev = d.seal_plan
        d.seal_plan = {layer = layer, z1 = z1, z2 = z2, recall = true, recall_only = true, tick = t}
        d.seal_wait = nil          -- a real seal later waits on its own
        save_state(d)
        if type(prev) == 'table' and not prev.recall_only then pcall(seal_watch_stop, 'recall only') end
    end
    return {ok = cr.ok ~= false, recall_only = true, below = #below, called_up = cr.added, names = cr.names,
            members = cr.members, recall_error = cr.error, dry_run = dry_run or nil,
            error = cr.ok == false and ('the recall failed: ' .. tostring(cr.error)) or nil}
end

-- (r138 G2) opts: {shut_out (the far-side refusal skipped: whoever is below
-- is let back in by their gate once no great danger is in the caverns),
-- beast_zs = {{z1, z2}, ...} and beast_ids (the far side per layer:
-- citizen_in_cavern), watcher (the call is the seal watcher's own)}. The
-- planner's last call is kept (d.seal_plan) for the watcher to repeat; a
-- dry run stops the watcher.
function seal_cavern(layer, tiles, open, dry_run, z1, z2, openings, opts)
    opts = type(opts) == 'table' and opts or {}
    local d = load_state()
    local t = now_tick()
    -- (0.105.139) a dry run touches nothing, the live watcher included
    local rec = type(d.sealed[layer]) == 'table' and d.sealed[layer] or nil
    if open then
        if not rec then
            -- (fb-round fix, verifier 141 #1/#2) nothing sealed: the plan, its wait and the
            -- recall dropped all the same (a kill plan's open left them, the watcher locked later)
            if not dry_run then
                if d.seal_plan or d.seal_wait then
                    d.seal_plan, d.seal_wait = nil, nil
                    save_state(d)
                    seal_watch_stop('opened (nothing sealed)')
                end
                recall_release('the ways into the caverns opened', dry_run)
            end
            return {ok = false, rejected = true, nothing_to_do = true, error = 'the AI sealed nothing there'}
        end
        -- (0.105.26 seal fix) an entrance the gate watcher holds shut (an
        -- ordinary danger at it) is left shut: the watcher opens it later
        local watched = watcher_held()
        local n, kept = 0, 0
        if not dry_run then
            -- (r140 G7) the guard let go of this layer's doors first (the others' kept)
            d.sealed[layer] = nil
            hold_seal_doors(d)
            d.sealed[layer] = rec
        end
        for _, bid in ipairs(rec.ids or {}) do
            pcall(function()
                local b = df.building.find(bid)
                if b and watched[b.id] then
                    kept = kept + 1
                elseif b then
                    if not dry_run then U.lock_door(b, false, 'seal') end -- (0.105.47) ai-util: the walk map redone
                    n = n + 1
                end
            end)
        end
        for sid, lever in pairs(type(rec.pulled) == 'table' and rec.pulled or {}) do
            pcall(function()
                local b = df.building.find(tonumber(sid))
                if b and watched[b.id] then
                    kept = kept + 1
                elseif b and b.door_flags.closed then
                    if not dry_run then reqscript('ai-gates').pull_instant(lever) end
                    n = n + 1
                end
            end)
        end
        -- (r140 G7) a drawbridge the seal raised against a building destroyer: lowered again;
        -- (r140 verifier) not onto a dwarf: bridge_hold asked first, as every other lowering
        -- does; one held (or a pull that failed) stays on record, tried at the next open
        local still = {}
        for sid, lever in pairs(type(rec.raised) == 'table' and rec.raised or {}) do
            pcall(function()
                local G = reqscript('ai-gates')
                local b = df.building.find(tonumber(sid))
                if b and watched[b.id] then
                    kept = kept + 1
                elseif b and b.gate_flags.raising and not b.gate_flags.raised then
                    kept, still[sid] = kept + 1, lever              -- (0.118) on its way up yet: lowered at the next open
                elseif b and b.gate_flags.raised then
                    local okh, held = pcall(G.bridge_hold, b, false)
                    if not okh or held then
                        kept = kept + 1
                        still[sid] = lever
                    else
                        local okp, done = true, true
                        if not dry_run then okp, done = pcall(G.pull_instant, lever) end
                        if okp and done ~= false then n = n + 1 else still[sid] = lever end
                    end
                end
            end)
        end
        local left = next(still) ~= nil
        if not dry_run then
            d.sealed[layer] = nil
            if left then d.sealed[layer] = {ids = {}, raised = still, tick = rec.tick, opening = true} end
            d.seal_plan, d.seal_wait = nil, nil        -- (r138 G2) nothing for the watcher to hold
            seal_watch_stop('opened')
            pcall(function() reqscript('ai-feat-seal').opened() end)          -- (0.110) the walls at its doors down
            -- (fb-round workers) the dwarves called up may go down again
            recall_release('the ways into the caverns opened', dry_run)
            save_state(d)
            announce(('the ways into the caverns opened again (%s): no great beast left'):format(tostring(layer)),
                     COLOR_GREEN)
        end
        return {ok = true, unlocked = n, layer = layer, watcher_kept = kept > 0 and kept or nil, dry_run = dry_run or nil,
                bridges_held = left and true or nil}
    end
    if opts.recall_only then return recall_only(d, rec, layer, t, z1, z2, dry_run) end
    if not dry_run and not opts.watcher then
        -- (fix2way, re-verify #3) a wait left by a plan gone or stale (the AI halted, the
        -- brain away, a reload) is no wait for this beast's dwarves: it runs from now
        local prev = d.seal_plan
        if type(prev) ~= 'table' or t - (tonumber(prev.tick) or t) > SEAL_PLAN_STALE then d.seal_wait = nil end
        -- (r138 G2) the planner's call, for the watcher to repeat between its cycles
        local keep = {}
        for _, p in ipairs(tiles or {}) do table.insert(keep, {x = p.x, y = p.y, z = p.z}) end
        d.seal_plan = {layer = layer, tiles = keep, z1 = z1, z2 = z2, openings = openings and true or nil,
                       beast_zs = type(opts.beast_zs) == 'table' and opts.beast_zs or nil,
                       beast_ids = type(opts.beast_ids) == 'table' and opts.beast_ids or nil,
                       shut_out = opts.shut_out and true or nil, tick = t,
                       recall = opts.recall and true or nil,                      -- (fb-round workers)
                       recall_ticks = tonumber(opts.recall_ticks) or nil,
                       recall_near = tonumber(opts.recall_near) or nil,
                       destroyer = opts.destroyer and tostring(opts.destroyer) or nil}   -- (r140 G7)
    end
    -- (fb-round workers) the recall: every citizen on a cavern tile is called up
    -- (the "AI cavern recall" burrow), and the seal waits for them until nobody
    -- is below, the wait (recall_ticks) is over, or the beast comes near a way
    -- down; then it locks, whoever is still below shut out (let back in later)
    local recalled
    -- (fb-round fix, verifier 141 #5) a seal already on record waits on nobody: a door
    -- found unlocked again is locked at once (the dwarves below were called up then)
    -- (fix2way, re-verify #6) a record of bridges left raised at an opening is no seal
    local sealed_now = rec and not rec.opening
    if opts.recall and sealed_now and not opts.shut_out then
        -- (the first lock called them up and shut out whoever stayed: no second wait)
        opts = setmetatable({shut_out = true}, {__index = opts})
    end
    if opts.recall and not sealed_now then
        local below = citizens_in_caverns(z1, z2)
        if #below > 0 then
            local okr, cr = pcall(function() return reqscript('ai-cavern-recall').call_up(below, dry_run) end)
            cr = okr and type(cr) == 'table' and cr or {ok = false, error = tostring(cr):sub(1, 120)}
            local since = tonumber(d.seal_wait) or t
            recalled = {below = #below, called_up = cr.added, names = cr.names, recall_error = cr.error,
                        waited = t - since}
            local limit = tonumber(opts.recall_ticks) or SEAL_WAIT_TICKS
            local near = recall_lock_now(opts, tiles, d)
            -- (fb-round fix) only those the burrow can hold hold the wait (a soldier on
            -- duty, a patient, a dwarf in a mood below: shut out, let back in later)
            local waitable = tonumber(cr.recallable) or #below
            recalled.recallable = waitable
            if not opts.shut_out then
                if waitable > 0 and not near and t - since < limit then
                    if not dry_run then
                        d.seal_wait = since
                        save_state(d)
                        if not opts.watcher then seal_watch_start() end
                    end
                    local first = name_of(below[1])
                    return {ok = false, rejected = true, waiting = true, recalling = true, far_side = true,
                            who = first, below = #below, called_up = cr.added, names = cr.names,
                            recall_error = cr.error, wait_since = not dry_run and since or nil,
                            wait_left = limit - (t - since),
                            error = first .. (#below > 1 and (' and ' .. (#below - 1) .. ' other(s)') or '')
                                .. ' in the caverns: called up; the ways down lock once they are out (at most '
                                .. (limit - (t - since)) .. ' more ticks)'}
                end
                opts = setmetatable({shut_out = true}, {__index = opts})
            end
            recalled.lock_why = near and (near .. ' came near a way down')
                or (waitable == 0 and 'nobody below the recall can call up (on duty, a patient, a mood)')
                or (t - since >= limit and ('the wait of ' .. limit .. ' ticks is over'))
                or 'the fort could not wait on them'
        end
    end
    local far = far_side_of(opts)
    local inside = citizen_in_cavern(z1, z2, far)
    if inside and not opts.shut_out then
        if not dry_run then
            d.seal_wait = tonumber(d.seal_wait) or t      -- (r138 G2) the first refusal: the wait runs from it
            save_state(d)
            if not opts.watcher then seal_watch_start() end
        end
        return {ok = false, rejected = true, waiting = true, far_side = true, who = name_of(inside),
                per_layer = far and true or nil, wait_since = not dry_run and d.seal_wait or nil,
                error = name_of(inside) .. ' is down in ' .. tostring(layer) .. ': not sealed while a dwarf is on the far side'}
    end
    local shut_out_who = inside and name_of(inside) or nil
    if not dry_run then
        d.seal_wait = nil
        if not opts.watcher then seal_watch_start() end
    end
    local skip, list, given = {}, {}, {}
    for _, o in pairs(d.openings) do
        if type(o) == 'table' and o.kind == 'well' and o.x then skip[okey(o.x, o.y, o.z)] = true end
    end
    for _, p in ipairs(tiles or {}) do
        local x, y, z = tonumber(p.x), tonumber(p.y), tonumber(p.z)
        if x and y and z then
            table.insert(list, {x = x, y = y, z = z})
            given[okey(x, y, z)] = true
        end
    end
    -- (0.118 speed) the projects and the citizens once for all the openings, as openings_report does: outside a report each
    -- opening had the whole record copied for it one to four times, twice a day under a standing seal
    local ctx = {}
    pcall(function() ctx.data = reqscript('ai-builder').load_projects() end)
    local well_kept, well_why, well_dwarf = 0, nil, 0
    if openings then
        for _, o in pairs(d.openings) do
            if type(o) == 'table' and o.x and o.kind ~= 'well' then
                -- (0.105.47, K48-K4) a cavern well's door with a dwarf beyond it, or
                -- whose shaft gate keeps the cavern out: left open. (r2h7) by
                -- seal_lockable, the test the openings report gives the brain
                local okl, can, why, blocked, code = pcall(seal_lockable, o, nil, ctx)
                if okl and not can and (code == 'blocked' or code == 'skip') then
                    well_kept = well_kept + 1
                    if blocked then
                        well_dwarf = well_dwarf + 1
                        well_why = tostring(why)
                    else
                        well_why = well_why or tostring(why)
                    end
                elseif not okl or can then
                    table.insert(list, {x = o.x, y = o.y, z = o.z})
                end
                -- (not lockable for want of a door: nothing to add; the walk below finds nothing there either)
            end
        end
    end
    local found, at, unbuilt = {}, {}, 0
    for _, p in ipairs(list) do
        if not skip[okey(p.x, p.y, p.z)] then
            pcall(function()
                local b = dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z))
                if b and (b:getType() == df.building_type.Door or b:getType() == df.building_type.Hatch) then
                    -- (0.119) one ordered, not built yet, is not locked: it came to stand locked over the mechanic beneath it
                    local oku, un = pcall(function() return b:getBuildStage() < b:getMaxBuildStage() end)
                    if oku and un then unbuilt = unbuilt + 1 return end
                    found[b.id] = b
                    at[b.id] = p
                end
            end)
        end
    end
    -- (0.111) the AI's own way into a cavern that rock parts from every beast there is: left to the way's own rules
    pcall(function()
        for id, b in pairs(found) do
            if reqscript('ai-cavern-apart').spares(b.centerx, b.centery, b.z, ctx.data) then found[id] = nil end
        end
    end)
    rec = rec or {ids = {}, tick = t}
    rec.pulled = type(rec.pulled) == 'table' and rec.pulled or {}
    -- (r140 G7) the doors on the seal's own record looked at first: one gone
    -- (broken, deconstructed) or found unlocked again (B, 29 Nov 15:46: door
    -- 609 "1 open" before each of three seals) is said, "open or lost", and
    -- one that stands is locked again even when no tile or opening names it
    local open_or_lost = {}
    -- (0.109.5) each one written down for the brain's journal, with who may have opened it (not one a lure holds open)
    local okd, SD = pcall(reqscript, 'ai-seal-doors')
    SD = not dry_run and okd and type(SD) == 'table' and SD or nil
    local seen, held_open = {}, SD and lure_open_ids() or {}
    local function see(b, id, why)
        if SD and not seen[id] and not held_open[id] then pcall(function() seen[id] = SD.look(b, id, why) end) end
    end
    local function where(b, id)
        local ok, w = pcall(function() return ('x%d y%d z%d'):format(b.centerx, b.centery, b.z) end)
        return ok and w or ('building ' .. tostring(id))
    end
    for _, id in ipairs(rec.ids) do
        local okb, b = pcall(df.building.find, tonumber(id) or id)
        b = okb and b or nil
        if not b then
            table.insert(open_or_lost, {id = id, why = 'lost'})
            see(nil, id, 'lost')
        else
            local okf, f = pcall(function() return b.door_flags.forbidden end)
            if okf and not f then
                table.insert(open_or_lost, {id = id, why = 'found open', at = where(b, id)})
                see(b, id, 'found open')
                local oku, un = pcall(function() return b:getBuildStage() < b:getMaxBuildStage() end)      -- (0.112) one not built yet holds no lock
                if not dry_run and not held_open[id] and not (oku and un) then pcall(function() reqscript('ai-feat-seal').found_open(id) end) end   -- (0.110) walled
                if not (oku and un) then found[b.id] = found[b.id] or b end
            end
        end
    end
    if not dry_run then
        -- a door gone is said once, then off the record (the doors rule builds the way's door again)
        local keep = {}
        for _, id in ipairs(rec.ids) do
            local okb, b = pcall(df.building.find, tonumber(id) or id)
            if okb and b then table.insert(keep, id) end
        end
        -- (0.118) ...but the way it shut stays on the seal's own record (ai-feat-seal: `lost`, till a door locks there again)
        if #keep < #rec.ids then pcall(function() reqscript('ai-feat-seal').doors_lost(rec, keep) end) end
        rec.ids = keep
    end
    local have, n, already, adopted, pull_failed = {}, 0, 0, 0, 0
    for _, id in ipairs(rec.ids) do have[id] = true end
    -- (0.105.26 seal fix) one the gate watcher already holds shut goes on
    -- the record too, so the watcher doesn't open it while the beast is about
    local watched = watcher_held()
    local insane = insane_held()      -- (0.105.40b fix) ai-insane's locks: the seal's now
    local lure = lure_open_ids()      -- (0.105.45) a lure's open door is left to the lure
    for id in pairs(lure) do found[id] = nil end
    local locked_now = {}
    for id, b in pairs(found) do
        local lever = own_lever(id)
        if lever then
            local okc, c = pcall(function() return b.door_flags.closed end)
            if okc and not c then
                -- (0.105.33 review) counted only when the pull worked (a failed
                -- pull said "locked" and the opening still read unsealed)
                if not dry_run then
                    local okp, pulled = pcall(function() return reqscript('ai-gates').pull_instant(lever) end)
                    if okp and pulled then
                        rec.pulled[tostring(id)] = lever
                        n = n + 1
                    else
                        pull_failed = pull_failed + 1
                    end
                else
                    n = n + 1
                end
            elseif okc then
                already = already + 1
                if watched[id] and rec.pulled[tostring(id)] == nil then
                    if not dry_run then rec.pulled[tostring(id)] = lever end
                    adopted = adopted + 1
                end
            end
        else
            local okf, f = pcall(function() return b.door_flags.forbidden end)
            if okf and not f then
                if not dry_run then
                    U.lock_door(b, true, 'seal') -- (0.105.47) ai-util: the walk map redone
                    if not have[id] then table.insert(rec.ids, id); have[id] = true; pcall(function() reqscript('ai-feat-seal').door_at(b) end) end
                    locked_now[id] = b
                end
                n = n + 1
            elseif okf then
                already = already + 1
                if (watched[id] or insane[id]) and not have[id] then
                    if not dry_run then table.insert(rec.ids, id); have[id] = true; pcall(function() reqscript('ai-feat-seal').door_at(b) end) end
                    adopted = adopted + 1
                end
            end
        end
        local p = at[id]
        if p and given[okey(p.x, p.y, p.z)] and not dry_run then
            note_opening(d, p.x, p.y, p.z, 'way_down', tostring(layer), t)
        end
    end
    -- (r140 G7) each lock read back: one that still reads unlocked is locked
    -- once more, and said "open or lost" if it won't hold
    for id, b in pairs(locked_now) do
        local okf, f = pcall(function() return b.door_flags.forbidden end)
        if not (okf and f) then
            pcall(U.lock_door, b, true, 'seal')
            okf, f = pcall(function() return b.door_flags.forbidden end)
            if not (okf and f) then
                n = n - 1
                table.insert(open_or_lost, {id = id, why = 'would not lock', at = where(b, id)})
                see(b, id, 'would not lock')
            end
        end
    end
    for id, row in pairs(seen) do                   -- (0.109.5) as it reads now, after the lock
        pcall(function()
            local b = df.building.find(id)
            SD.note(row, b and b.door_flags.forbidden == true)
        end)
    end
    -- (29 Nov, the forgotten-beast round: the stair group) the cavern way's own
    -- drawbridge in its tunnel raised whenever the seal locks, whatever the
    -- beast (B: Crawledace and Shoreperplex came through the way's door, which
    -- a forgotten beast breaks and which was found unlocked again and again).
    -- Not on the seal's record: the way's gate stays shut after the seal lifts
    -- (the cavern way opens it for a job), so the release doesn't lower it.
    local cw_bridge = nil
    pcall(function()
        cw_bridge = reqscript('ai-cavern-way').shut_bridge(dry_run, layer)
    end)
    if type(cw_bridge) == 'table' then
        n = n + (tonumber(cw_bridge.raised) or 0)
        if (tonumber(cw_bridge.failed) or 0) > 0 then
            table.insert(open_or_lost, {id = cw_bridge.id, why = 'drawbridge would not raise'
                .. (cw_bridge.waits and (' (' .. cw_bridge.waits .. ')') or ''), at = 'the cavern way\'s tunnel'})
        end
    end
    -- (G1, 2 Dec) the cavern way with no working drawbridge: its door does not
    -- hold (A 08:51: "locked already" while a forgotten beast came up it, 29 dead).
    -- Said as not held ("open or lost") and walled shut now (lua/ai-cavern-plug.lua)
    local cw_plug = nil
    pcall(function() cw_plug = reqscript('ai-cavern-plug').seal_plug(dry_run, layer) end)
    if type(cw_plug) == 'table' and cw_plug.unheld then
        table.insert(open_or_lost, {why = cw_plug.unheld, at = 'the cavern way'})
    end
    -- (r140 G7) a building destroyer: the doors may not hold. A drawbridge on
    -- the way is raised too, and the seal on record says it may not hold
    local destroyer = opts.destroyer and tostring(opts.destroyer) or nil
    local raised_n, raise_failed = 0, 0
    if destroyer then
        local ids = {}
        for id in pairs(found) do ids[id] = true end
        for _, id in ipairs(rec.ids) do ids[tonumber(id) or id] = true end
        local raised, failed, held_down = raise_way_bridges(ids, rec, dry_run)
        raise_failed = failed
        if not dry_run then rec.unraised = failed > 0 and held_down or nil end
        for bid, lever in pairs(raised) do
            raised_n = raised_n + 1
            if not dry_run then
                rec.raised = type(rec.raised) == 'table' and rec.raised or {}
                rec.raised[tostring(bid)] = lever
                rec.raised_at = type(rec.raised_at) == 'table' and rec.raised_at or {}
                rec.raised_at[tostring(bid)] = t
            end
        end
        n = n + raised_n
        if not dry_run then rec.holds, rec.destroyer = false, destroyer:sub(1, 80) end
    elseif not dry_run then
        rec.holds, rec.destroyer = nil, nil
    end
    if not dry_run then     -- (0.118w) the locks stand, but a piece on a lever did not move: tried again soon
        rec.short = (pull_failed > 0 or raise_failed > 0 or type(cw_bridge) == 'table' and (tonumber(cw_bridge.failed) or 0) > 0) or nil
    end
    local lost_n = #open_or_lost
    local lost_text = nil
    if lost_n > 0 then
        local words = {}
        for i, r in ipairs(open_or_lost) do
            if i > 3 then break end
            table.insert(words, (r.at or ('building ' .. tostring(r.id))) .. ' ' .. r.why)
        end
        lost_text = ('%d open or lost (%s)'):format(lost_n, table.concat(words, '; '))
    end
    local holds_text = destroyer and (destroyer .. ' breaks buildings: the doors may not hold'
        .. (raised_n > 0 and (', ' .. raised_n .. ' drawbridge(s) raised') or '')) or nil
    local function finish(r)
        r.open_or_lost = lost_n > 0 and open_or_lost or nil
        r.open_or_lost_text = lost_text
        if destroyer then r.seal_holds = false end
        r.destroyer = destroyer
        r.holds_note = holds_text
        r.raised = raised_n > 0 and raised_n or nil
        if type(cw_bridge) == 'table' and ((tonumber(cw_bridge.raised) or 0) > 0 or cw_bridge.up) then
            r.way_bridge = cw_bridge.up and 'raised already' or 'raised'
        end
        r.raise_failed = raise_failed > 0 and raise_failed or nil
        if type(cw_plug) == 'table' and (cw_plug.held or cw_plug.unheld) then   -- (G1)
            r.way_held = cw_plug.held or false
            r.way_plug = cw_plug.plug
            if cw_plug.unheld then r.seal_holds = false end
        end
        if recalled then                 -- (fb-round workers) who was called up, who is still below, how long
            r.recall = recalled
            r.left_below = #citizens_in_caverns(z1, z2)
        end
        -- (fb-round fix, verifier 141 #1) the ways are locked: the dwarves inside need no
        -- burrow (whoever is below is shut out and let back in by their gate later)
        if not dry_run and (d.sealed[layer] or (r.nothing_to_do and already > 0)) then
            local rr = recall_release('the ways into the caverns are locked', dry_run)
            if type(rr) == 'table' and (tonumber(rr.released) or 0) > 0 then r.recall_released = rr.released end
        end
        if not dry_run then hold_seal_doors(d) end
        return r
    end
    if n == 0 and adopted > 0 then
        -- everything locked already, some by the gate watcher: on the seal's record now
        if not dry_run then
            d.sealed[layer] = live(rec, t)
            save_state(d)
        end
        return finish({ok = true, locked = 0, adopted = adopted, layer = layer, dry_run = dry_run or nil})
    end
    if n == 0 and well_kept > 0 and already == 0 and pull_failed == 0 and lost_n == 0 then
        -- (0.105.51) the only ways down on record are cavern wells' doors, left
        -- open (their shaft gate keeps the cavern out, or a dwarf is beyond):
        -- said as such, not "no door or hatch" (the planner leaves them out too)
        if not dry_run then save_state(d) end
        return finish({ok = false, rejected = true, well_kept = well_kept, nothing_lockable = true,   -- (r2h7)
                nothing_to_do = well_dwarf == 0 or nil, waiting = well_dwarf > 0 or nil,
                error = 'only cavern well doors on the way down, left open: ' .. tostring(well_why):sub(1, 100)})
    end
    if n == 0 and unbuilt > 0 and already == 0 and pull_failed == 0 and lost_n == 0 then      -- (0.119)
        if not dry_run then save_state(d) end
        return finish({ok = false, rejected = true, waiting = true, error = 'the door or hatch on the way down is not built yet: locked once it stands'})
    end
    if n == 0 then
        if not dry_run then
            if destroyer and already > 0 then d.sealed[layer] = live(rec, t) end
            save_state(d)          -- (the openings found are kept)
        end
        -- (r140 G7) never a silent "locked already" when a door on record is gone or won't lock
        return finish({ok = false, rejected = true,
                nothing_to_do = (already > 0 and pull_failed == 0 and lost_n == 0) or nil,
                pull_failed = pull_failed > 0 and pull_failed or nil,
                nothing_lockable = (already == 0 and pull_failed == 0 and lost_n == 0) or nil,   -- (r2h7) the brain stops asking
                error = (lost_text and ('the way down is ' .. lost_text
                            .. (already > 0 and ('; ' .. already .. ' other door(s) locked') or '')))
                    or pull_failed > 0 and (pull_failed .. ' lever(s) on the way down would not pull: the doors stay open')
                    or already > 0 and 'every door and hatch on the way down is locked already'
                    or 'no door or hatch on the way down to lock'})
    end
    if not dry_run then
        d.sealed[layer] = live(rec, t)
        save_state(d)
        announce(('%d way(s) into the caverns locked against a great beast (%s)'):format(n, tostring(layer))
                 .. (lost_text and ('; ' .. lost_text) or '')
                 .. (holds_text and ('; ' .. holds_text) or '')
                 .. (shut_out_who and ('; ' .. shut_out_who .. ' is below: let back in by their gate once the caverns hold no great danger') or ''),
                 (destroyer or lost_text) and COLOR_LIGHTRED or nil)
    end
    return finish({ok = true, locked = n, adopted = adopted > 0 and adopted or nil, layer = layer, dry_run = dry_run or nil,
            shut_out = shut_out_who and true or nil, shut_out_who = shut_out_who,
            pull_failed = pull_failed > 0 and pull_failed or nil,
            well_kept = well_kept > 0 and well_kept or nil})   -- (0.105.47) a well's door left: a dwarf beyond it
end

-- (r138 G2) The seal watcher. The planner proposes the seal at its own pace
-- (a cycle every 100-1200 ticks); D, E and F (29 Nov) lost dwarves while the
-- way down stood open between cycles. Every SEAL_WATCH_TICKS, while the
-- planner's last seal call is on record (d.seal_plan) and a forgotten beast
-- or other great danger that can walk to the dwarves, or flies, is on the
-- map, the same seal is run again here (its far side per layer, its
-- shut_out); a far-side refusal that has lasted SEAL_WAIT_TICKS is run with
-- shut_out. Inert when the AI is halted, after a dry run, and once the seal
-- is opened (its plan cleared). Started by seal_cavern (not a dry run).
SEAL_WATCH_TICKS = 50
SEAL_WAIT_TICKS = 200          -- (the planner's SEAL_WAIT_TICKS too)
SEAL_WATCH = SEAL_WATCH or {on = false}
local SEAL_GREAT = {'isForgottenBeast', 'isTitan', 'isMegabeast', 'isDemon', 'isGreatDanger'}

local function seal_watch_alive()
    if not (SEAL_WATCH.on and SEAL_WATCH.timer) then return false end
    if type(dfhack.timeout_active) ~= 'function' then return true end
    local ok, active = pcall(dfhack.timeout_active, SEAL_WATCH.timer)
    return (ok and active) and true or false
end

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-threats-seal'] = function(sc)
        if sc == SC_MAP_UNLOADED then SEAL_WATCH = {on = false} end
    end
end

local function seal_halted()
    local ok, yes = pcall(function() return reqscript('ai-status').is_halted() end)
    return ok and yes == true
end

-- the beasts a lure pocket holds (cut off: no seal for them)
local function lure_held()
    local out = {}
    pcall(function()
        for _, rec in pairs(reqscript('ai-lure').load_state().lures or {}) do
            if type(rec) == 'table' and rec.held_beast ~= nil then out[tonumber(rec.held_beast) or rec.held_beast] = true end
        end
    end)
    return out
end

-- Pure: does this great beast call for the seal now? b: {great, flier, reach}
function seal_watch_wants(b)
    return type(b) == 'table' and b.great == true and (b.flier == true or b.reach == true)
end

-- The first loose great danger on the map that can walk to the dwarves or
-- flies (hidden ones too: an unseen flier counts): {id, name, flier, reach}, or nil.
-- (0.105.139, the verifier) only the plan's own beasts (beast_ids), or a great
-- danger within the plan's cavern levels (z1..z2): a titan on the surface days
-- after the plan's beast died never seals the caverns with dwarves below.
SEAL_PLAN_STALE = 3600        -- a plan not renewed by the planner for 3 days: dropped
function seal_watch_danger(plan)
    plan = type(plan) == 'table' and plan or {}
    local ids = {}
    for _, id in ipairs(type(plan.beast_ids) == 'table' and plan.beast_ids or {}) do
        if tonumber(id) then ids[tonumber(id)] = true end
    end
    local z1, z2 = tonumber(plan.z1), tonumber(plan.z2)
    if z1 and z2 and z1 > z2 then z1, z2 = z2, z1 end
    local function ours(u)
        if ids[u.id] then return true end
        return z1 ~= nil and z2 ~= nil and u.pos.z >= z1 and u.pos.z <= z2 + 3
    end
    -- (0.115) whose z and id fit is asked first, and where the citizens walk only once a great danger of the plan's is
    -- found: the look came every 50 ticks, took 4 ms and nearly always ended with none. The same answer, read now.
    local groups, failed
    -- (0.116) their walk groups alone: whether each stands under the sky was read too, and asked by nobody here
    local function citizens_groups()
        if not groups then
            local ok, g = pcall(function()
                local out = {}
                for _, u in ipairs(report_citizens(true)) do
                    local p = u.pos
                    local okg, n = pcall(dfhack.maps.getWalkableGroup, xyz2pos(p.x, p.y, p.z))
                    if okg and n and n ~= 0 then out[n] = true end
                end
                return out
            end)
            if not ok then failed = tostring(g) end
            groups = ok and g or {}
        end
        return groups
    end
    local held
    local found
    -- (0.116) the great ones of the list alone (ai-units-kept: what kind of beast one is stays; whoever comes is there at
    -- once): 560 were asked at each look for some eight. What moves and dies is read now, as before
    local okk, K = pcall(reqscript, 'ai-units-kept')
    local places = okk and type(K) == 'table' and K.great and K.great(SEAL_GREAT) or nil
    pcall(function()
        local walk, list, from = ipairs(df.global.world.units.active)
        if places then walk, list, from = K.each(places) end
        for _, u in walk, list, from do
            local okb, hit = pcall(function()
                if not ours(u) then return nil end
                if not dfhack.units.isActive(u) or dfhack.units.isDead(u) then return nil end
                if u.flags1.caged or u.flags1.chained or dfhack.units.isCitizen(u, true) then return nil end
                local great = false
                for _, f in ipairs(SEAL_GREAT) do
                    local okf, v = pcall(dfhack.units[f], u)
                    if okf and v then great = true; break end
                end
                if not great then return nil end
                held = held or lure_held()
                if held[u.id] then return nil end
                local okfl, fl = pcall(function() return u.enemy.caste_flags.FLIER end)
                local b = {great = true, flier = (okfl and fl) and true or false, id = u.id}
                local mine = ids[u.id]                      -- (0.116) his reach is not asked for: he counts whatever it is
                local okg, g = pcall(dfhack.maps.getWalkableGroup, xyz2pos(u.pos.x, u.pos.y, u.pos.z))
                b.reach = (not mine and okg and g and g ~= 0 and citizens_groups()[g] == true) and true or false
                -- (0.116) in a lake whose shore the dwarves walk: as if it stood on it (the shallows by another bank too)
                if not mine and okg and not b.reach and not b.flier then pcall(function() b.reach = reqscript('ai-swim').lands(u, citizens_groups()) == true end) end
                -- (r140 G7) the plan's own beast counts whatever its walk group says:
                -- the seal's lock is what parts it from the dwarves (D, 29 Nov: door
                -- 919 read unlocked with the watcher on, the beast "out of reach")
                if mine then b.reach = true; b.planned = true end
                if seal_watch_wants(b) then
                    b.name = name_of(u)
                    return b
                end
            end)
            if okb and hit then found = hit; return end
        end
    end)
    if failed and not found then error(failed, 0) end       -- (as before: citizens that can't be read are the watch's error)
    return found
end

-- Is the seal on record still in place (every door it locked locked, every
-- hatch it pulled shut)? Openings come and go: the full seal runs at least
-- every SEAL_WATCH_FULL ticks all the same.
SEAL_WATCH_FULL = 600
SEAL_WATCH_SHORT = 100         -- (0.118w) ...so soon when a lever or drawbridge on the way did not shut (somebody on it)
local function seal_in_place(rec)
    if type(rec) ~= 'table' or rec.opening then return false end           -- (0.118) what the last seal left is none
    local ok, yes = pcall(function()
        for _, id in ipairs(rec.ids or {}) do
            local b = df.building.find(id)
            if not b or not b.door_flags.forbidden then return false end        -- (0.118: broken: the full seal says so, and lets it go)
        end
        for sid in pairs(type(rec.pulled) == 'table' and rec.pulled or {}) do
            local b = df.building.find(tonumber(sid))
            if b and not b.door_flags.closed then return false end
        end
        return true
    end)
    return ok and yes == true
end

-- One beat (also called by the tests): what was done, or why nothing.
function seal_watch_beat()
    if seal_halted() then SEAL_WATCH.halted = true; return {skipped = 'halted'} end
    SEAL_WATCH.halted = nil
    local d = load_state()
    local plan = d.seal_plan
    -- (r140 G7) the guard's list kept (a reload empties it); (r140 verifier) before
    -- the no-plan return too: a save with no seal on record holds no door
    hold_seal_doors(d)
    if type(plan) ~= 'table' or not plan.layer then
        SEAL_WATCH.on = false
        -- (fb-round fix, verifier 141 #1/#2) no plan: no wait kept, nobody held in the recall
        if d.seal_wait ~= nil then d.seal_wait = nil; save_state(d) end
        recall_release('no seal on record', false)
        return {skipped = 'no seal on record'}
    end
    local t = now_tick()
    local rec = d.sealed[plan.layer]
    -- (0.105.139) a plan the planner hasn't renewed for SEAL_PLAN_STALE, or whose beasts are gone with
    -- nothing sealed: dropped and the watcher stopped (the planner's next seal records a new one)
    local function drop(why)
        d.seal_plan, d.seal_wait = nil, nil
        save_state(d)
        seal_watch_stop(why)
        recall_release(why, false)      -- (fb-round fix) whatever is sealed: nobody stays held
        return {skipped = why}
    end
    if t - (tonumber(plan.tick) or t) > SEAL_PLAN_STALE then return drop('the seal plan is stale') end
    if plan.recall_only then            -- (item12) nothing to lock: the planner keeps it
        seal_watch_stop('recall only')
        return {skipped = 'recall only'}
    end
    pcall(function() reqscript('ai-feat-seal').beat() end)            -- (0.110) walls where a lock alone holds
    local in_place = seal_in_place(rec)
    if in_place and t - (SEAL_WATCH.full or -1e9) < (rec.short and SEAL_WATCH_SHORT or SEAL_WATCH_FULL) then return {skipped = 'in place'} end
    local hit = seal_watch_danger(plan)
    if not hit then
        if not rec then return drop('no danger and nothing sealed') end
        return {skipped = 'no danger'}
    end
    local wait = tonumber(d.seal_wait)
    -- (fb-round workers) a recall's wait is its own (recall_ticks); seal_cavern judges it
    local limit = plan.recall and (tonumber(plan.recall_ticks) or SEAL_WAIT_TICKS) or SEAL_WAIT_TICKS
    local shut = plan.shut_out == true or (wait ~= nil and t - wait >= limit)
    local tiles = {}
    for _, p in ipairs(type(plan.tiles) == 'table' and plan.tiles or {}) do
        if tonumber(p.x) and tonumber(p.y) and tonumber(p.z) then table.insert(tiles, {x = p.x, y = p.y, z = p.z}) end
    end
    SEAL_WATCH.full = t
    local ok, r = pcall(seal_cavern, plan.layer, tiles, false, false, plan.z1, plan.z2, plan.openings == true,
                        {shut_out = shut, beast_zs = plan.beast_zs, beast_ids = plan.beast_ids, watcher = true,
                         destroyer = plan.destroyer, recall = plan.recall, recall_ticks = plan.recall_ticks,
                         recall_near = plan.recall_near})
    r = ok and r or {ok = false, error = tostring(r):sub(1, 160)}
    if rec and not in_place then
        -- (r140 G7) a door the seal locked found open between beats: counted, with who
        -- asked ai-util for an unlock it refused (none: DF, or the beast, opened it)
        SEAL_WATCH.found_open = (SEAL_WATCH.found_open or 0) + 1
        local okg, g = pcall(function() return U.seal_door_guard() end)
        SEAL_WATCH.refused = okg and type(g) == 'table' and g.refused or nil
    end
    if r.ok and (r.locked or 0) > 0 then
        SEAL_WATCH.last = {tick = t, unit = hit.id, locked = r.locked, shut_out = r.shut_out}
    end
    r.danger = hit.name
    return r
end

-- (fb-round fix, verifier 141 #1) The recall's state for the report, and
-- the paths the watcher can't see: after a reload (the watcher's timer is
-- gone) a live plan restarts the watcher; no plan, or a stale one: the
-- recall released; members gone, dead, in a mood, on duty or in a bed let
-- out (ai-cavern-recall sweep). Called by the threats survey. Never raises.
function recall_report(d)
    local okr, R = pcall(reqscript, 'ai-cavern-recall')
    if not okr or type(R) ~= 'table' then return {error = 'ai-cavern-recall could not be loaded'} end
    d = type(d) == 'table' and d or load_state()
    local st = R.status()
    local plan = d.seal_plan
    local t = now_tick()
    local why
    if type(plan) ~= 'table' or not plan.layer then
        why = 'no seal plan on record (a reload, or the beast gone)'
    elseif t - (tonumber(plan.tick) or t) > SEAL_PLAN_STALE then
        why = 'the seal plan is stale'
    end
    if why and d.seal_wait ~= nil then          -- (fix2way, re-verify #3) no stale wait left
        d.seal_wait = nil
        save_state(d)
    end
    if not st.on then
        return {on = false, last = st.last}
    end
    if not why and not plan.recall_only and not seal_halted() and not seal_watch_alive() then
        pcall(seal_watch_start)          -- (a reload: the watcher runs again and judges the plan)
    end
    if why then
        local rr = recall_release(why, false)
        return {on = false, released = type(rr) == 'table' and rr.released or nil, why = why}
    end
    local oks, sw = pcall(R.sweep, false)
    st = R.status()
    return {on = st.on, members = st.members, since = st.since, names = st.names,
            waited = st.since and (t - st.since) or nil,
            swept_out = oks and type(sw) == 'table' and (sw.out or 0) > 0 and sw.out or nil,
            watcher = seal_watch_alive() or nil}
end

local function seal_watch_tick()
    SEAL_WATCH.timer = nil
    if not SEAL_WATCH.on then return end
    local ok, err = (dfhack.ai_watched or pcall)(function() return seal_watch_beat() end, 'cavern_seal')
    SEAL_WATCH.error = (not ok) and tostring(err):sub(1, 160) or nil
    if SEAL_WATCH.on then SEAL_WATCH.timer = dfhack.timeout(SEAL_WATCH_TICKS, 'ticks', seal_watch_tick) end
end

function seal_watch_start()
    if seal_watch_alive() then return false end
    SEAL_WATCH.on, SEAL_WATCH.stopped = true, nil
    local ok, id = pcall(dfhack.timeout, SEAL_WATCH_TICKS, 'ticks', seal_watch_tick)
    SEAL_WATCH.timer = ok and id or nil
    if not ok then SEAL_WATCH.on, SEAL_WATCH.error = false, 'dfhack.timeout: ' .. tostring(id):sub(1, 120) end
    return ok
end

function seal_watch_stop(why)
    SEAL_WATCH.on, SEAL_WATCH.stopped = false, why
    if SEAL_WATCH.timer and type(dfhack.timeout_active) == 'function' then pcall(dfhack.timeout_active, SEAL_WATCH.timer, nil) end
    SEAL_WATCH.timer = nil
end

-- (0.105.40b) A creature that breathes, spits or hurls fire (a dragon, a fire
-- imp, a generated beast with a fire breath), or burns to the touch: no melee
-- squad goes at it (the fire takes a squad in its armour before it lands a
-- blow; brain/planner_firebreath.py). Read from its caste's raws: each natural
-- ability (caste.body_info.interactions, CAN_DO_INTERACTION) whose CDI:FLOW is
-- DRAGONFIRE, FIREJET or FIREBALL (interaction.material_breath), or whose
-- interaction's material target emits one of those (a generated beast's);
-- the caste flag IMMOLATE. One answer per race and caste, kept for the
-- session (raws don't change while a world is loaded).
-- Returns 'breath' / 'jet' / 'fireball' / 'burns', or false.
FIRE_BREATH_CACHE = FIRE_BREATH_CACHE or {}
local FIRE_FLOW_HOW = {DRAGONFIRE = 'breath', FIREJET = 'jet', FIREBALL = 'fireball'}

-- (fix41) the cache belongs to one world: another save loaded in the same
-- DFHack session has other races under the same numbers (generated beasts)
function fire_breath_of(race, caste)
    -- (r1g9) the world by its name, not the save folder an autosave renames
    local okw, world = pcall(function() return U.world_name() end)
    if not okw or type(world) ~= 'string' then
        okw, world = pcall(function() return df.global.world.cur_savegame.save_dir end)
    end
    world = tostring(okw and world or '?')
    if FIRE_BREATH_WORLD ~= world then
        FIRE_BREATH_CACHE, FIRE_BREATH_WORLD = {}, world
    end
    local key = tostring(race) .. ':' .. tostring(caste)
    local v = FIRE_BREATH_CACHE[key]
    if v ~= nil then return v end
    v = false
    local fire = {}
    pcall(function()
        for name, how in pairs(FIRE_FLOW_HOW) do
            local e = df.breath_attack_type[name]
            if e ~= nil then fire[e] = how end
        end
    end)
    local okc, c = pcall(function() return df.creature_raw.find(race).caste[caste] end)
    if okc and c then
        pcall(function()
            for _, a in ipairs(c.body_info.interactions) do
                local info = a.interaction
                local how = fire[info.material_breath]
                if not how then
                    pcall(function()
                        local it = df.interaction.find(info.type_id)
                        for _, t in ipairs(it and it.targets or {}) do
                            local okb, b = pcall(function() return t.breath_attack_type end)
                            if okb and b ~= nil and fire[b] then how = fire[b]; break end
                        end
                    end)
                end
                if how then v = how; return end
            end
        end)
        if not v then
            local oki, imm = pcall(function() return c.flags.IMMOLATE end)
            if oki and imm then v = 'burns' end
        end
    end
    FIRE_BREATH_CACHE[key] = v
    return v
end

-- (0.105.40b) The others_on_map report's threats marked: fire_breather = true
-- and fire_how for each one that breathes fire (nothing added to the others,
-- so a report without one is as before). Returns how many were marked.
function mark_fire_breathers(o)
    local n = 0
    for _, t in ipairs(type(o) == 'table' and type(o.threats) == 'table' and o.threats or {}) do
        local u = type(t) == 'table' and t.id ~= nil and df.unit.find(t.id) or nil
        if u then
            local okf, how = pcall(fire_breath_of, u.race, u.caste)
            if okf and how then
                t.fire_breather, t.fire_how = true, how
                n = n + 1
            end
        end
    end
    return n
end
