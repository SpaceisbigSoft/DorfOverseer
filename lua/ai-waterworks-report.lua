-- ai-waterworks-report: the report: each work's stage and what it waits for, and the refusals.
--
-- (0.113) A part of ai-waterworks, not a script of its own: ai-waterworks.lua loads it into its own environment, so
-- every name here is reqscript('ai-waterworks').name and the names defined there are in reach. Split off ai-waterworks-steps.

if not WATERWORKS_PART_LOCALS then qerror('ai-waterworks-report is a part of ai-waterworks; run ai-waterworks') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-waterworks-report'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local dug, undug, seg_cells, left_to_dig, depth_at = WATERWORKS_PART_LOCALS.dug, WATERWORKS_PART_LOCALS.undug, WATERWORKS_PART_LOCALS.seg_cells, WATERWORKS_PART_LOCALS.left_to_dig, WATERWORKS_PART_LOCALS.depth_at

-- (0.118g) Which tile of `cells` on level z the game takes no digging on, and what is there: at, what, changed (the ground is no
-- longer what the plan was made on: dug by somebody else, built on, wet). The ninth game's farm room was refused five times in 30
-- days, and nothing said by which of its 26 tiles.
function dig_refused_at(cells, z)
    local first, what
    for _, c in ipairs(cells) do
        if c.z == z then
            local t = T(c.x, c.y, c.z)
            local rocky = c.text ~= 'h' and c.text ~= 'j'          -- (a stair down or a channel may begin on a floor)
            local bad = not t and 'no tile' or t.liquid and 'liquid' or t.building and 'a building'
                or rocky and t.shape ~= 'WALL' and ('no rock any more (%s)'):format(tostring(t.shape):lower()) or nil
            if bad then return c, bad, true end
            if not first then
                local ok, yes = pcall(function() return reqscript('ai-builder').qf_try('dig', {{x = c.x, y = c.y, text = c.text}}, z, 0, 0, true, 1, true) end)
                if ok and not yes then
                    first, what = c, dig_guard_why(c.x, c.y, c.z)
                    what = what or ('%s of %s%s%s%s refused'):format(tostring(t.shape):lower(), tostring(t.material):lower(), t.designated and ', marked' or '',
                                                                     t.hidden and ', unseen' or '', job_on(c.x, c.y, c.z) and ', a job on it' or '')
                end
            end
        end
    end
    return first, what, false
end

-- (0.118o) a first digging refused at level z: the levels marked before it (designate_all goes from the highest down) let go
-- again, of these cells alone. Left, they were dug under a work still 'planned', and its next try found its own floor.
function undo_marks(cells, z)
    local ours = {}
    for _, c in ipairs(cells) do if c.z > z then table.insert(ours, c) end end
    return undesignate(ours)
end

-- (0.118g) a plan nothing was dug of yet, its ground changed under it: forgotten, and planned anew at once
function plan_afresh(st, id, p, at, what, kind, opts)
    st.works[id] = nil
    save_state(st)
    local why = ('%s at x%d y%d, elevation %d'):format(what, at.x, at.y, ez(at.z))
    log_line(('%s planned anew, its ground is not what it was: %s'):format(id, why))
    local r = step(kind, opts)
    r.afresh = why
    return r
end

-- What a retired work still has to dig is called off (0.118: from step, its file over its room).
function dig_called_off(wk, id)
    -- (0.105.38 review) a long dig retired half-done: what is designated
    -- and not dug yet is called off (the tunnel goes no nearer its
    -- source), and the half-dug tunnel is recorded and logged
    local p = wk.plan
    if type(p) == 'table' and p.stages and (wk.stage == 'digging' or (wk.stage == 'held' and wk.seg)) then
        local seg = math.min(#p.stages, math.tointeger(wk.seg) or 1)
        local upto = p.stages[seg][2]
        local designated, open = {}, nil
        for k = 1, upto do table.insert(designated, p.dig[k]) end
        local left = undug(designated)
        -- (review) the floodgate's floor too, once designated
        local cancel = {}
        for _, c in ipairs(left) do table.insert(cancel, c) end
        if wk.dig2 then for _, c in ipairs(undug(p.dig2)) do table.insert(cancel, c) end end
        local n_off = #cancel > 0 and undesignate(cancel) or 0
        local n_jobs = #cancel > 0 and cancel_dig_jobs(cancel) or 0
        if not (seg == #p.stages and #left == 0) then     -- (review) all dug: no half-dug tunnel
            for k = upto, 1, -1 do
                local c = p.dig[k]
                if dug(T(c.x, c.y, c.z), c.text) then open = {x = c.x, y = c.y, z = c.z} break end
            end
            wk.half_dug = {dug = #designated - #left, of = #p.dig, segment = seg, segments = #p.stages,
                           called_off = n_off, jobs_removed = n_jobs, last = open}
            log_line(('%s retired half-dug: %d of %d tiles dug (segment %d of %d), %d designation(s) and %d dig job(s) called off%s')
                :format(id, wk.half_dug.dug, #p.dig, seg, #p.stages, n_off, n_jobs,
                        open and (', its end at x%d y%d elevation %d'):format(open.x, open.y, ez(open.z)) or ''))
        end
    end
    if type(p) == 'table' and not p.stages and (wk.stage == 'digging' or wk.stage == 'held') and p.dig then
        -- (0.111) a short work's digging called off too, not left for the miners
        local cancel = undug(p.dig)
        for _, c in ipairs(wk.dig2 and undug(p.dig2) or {}) do table.insert(cancel, c) end
        if #cancel > 0 then undesignate(cancel); cancel_dig_jobs(cancel) end
    end
end

-- The report: each work's stage and what it waits for, and the refusals.
function report()
    local st = load_state()
    pcall(works_watch_resume, st)          -- (0.111)
    local out = {works = {}, refused = {}}
    local parts          -- (13c) the parts in store, counted once a report (not once a work)
    local links          -- (0.105.33) the levers' links, fetched once a report (not once a work)
    for id, wk in pairs(st.works) do
        if wk.lever_id and not links then links = lever_links() or {} end
        local p = wk.plan or {}
        local g = p.gate and building(p.gate.x, p.gate.y, p.gate.z, 'Floodgate')
        local row = {kind = wk.kind, stage = wk.stage, why = wk.why, depth = wk.depth, wet = wk.wet,
                     stalled = wk.stalled or nil, slow = wk.slow or nil, shut = wk.shut,
                     manual = wk.manual, manual_since = wk.manual_since,
                     gate = g and (g.built and (g.closed and 'shut' or 'open') or 'planned') or nil,
                     linked = wk.lever_id and is_linked(wk.lever_id, wk.gate_id, links) or nil,
                     link_pending = wk.stage == 'linking' and link_pending(wk.lever_id) or nil,      -- (0.118y) its 2 mechanisms are at the job
                     path_tiles = wk.path and wk.path.tiles, lift = p.lift, power = p.power, wheel = p.wheel,
                     shop = p.shop, bridge = p.bridge and (p.bridge.drawbridge and 'drawbridge' or 'bridge') or nil,
                     lever_at = p.lever and {x = p.lever.x, y = p.lever.y, e = ez(p.lever.z)} or nil,
                     -- (R29 W3) the emergency gate: proven (seen open, then shut by its lever), or under test
                     gate_proven = type(wk.gate_proven) == 'table' and wk.gate_proven or nil,
                     gate_test = wk.gate_test and 'testing' or (wk.gate_test_failed and 'failed') or nil,
                     lever_name = p.lever and p.lever.name or nil,
                     gate_at = p.gate and {x = p.gate.x, y = p.gate.y, e = ez(p.gate.z)} or nil}
        if p.style == 'hall' then
            row.style, row.form, row.shops, row.breached = p.style, p.form, #(p.finish or {}), wk.breached_at and true or nil
            row.feed, row.level = p.feed, p.gate and ez(p.gate.z) or nil
            if wk.stage == 'done' then
                for _, c in ipairs(p.holes or {}) do if depth_at(c) < FORGE_WANT then row.low = true end end
            end
        end
        if wk.kind == 'power' then
            -- (0.105.37 E3) the power: its source, the power check, on or off
            row.source, row.need, row.have, row.wheels = p.source, p.need, p.have, p.wheels
            row.engaged = wk.stage == 'running' and wk.engaged ~= false or nil
            row.power, row.power_need = wk.power, wk.power_need
            row.still = wk.still_from and true or nil
            row.paused = wk.stage == 'running' and wk.paused or nil      -- (0.105.37 fix) a still wheel: why
        end
        -- (0.105.119 item39) what a digging or building step still waits on, as the
        -- step counts it: the brain doesn't ask while it waits (D: "# tile(s) left
        -- to dig" 43 times in 3.5 h; B/C: "being built: the floodgate")
        pcall(function()
            if wk.kind == 'power' or not p.dig then return end
            if wk.stage == 'digging' then
                local seg = p.stages and (wk.seg or 1) < #p.stages
                local n = left_to_dig(seg and seg_cells(p, wk.seg or 1) or p.dig)
                if n == 0 and not seg and p.dig2 and wk.dig2 then n = left_to_dig(p.dig2) end
                row.dig_left = n
                -- (R29 W3) magma: dug, it waits for magma-safe parts the brain then orders
                if n == 0 and not seg and wk.kind == 'magma' then row.magma_parts = magma_parts(); row.magma_stones = magma_safe_stones() end
                -- (0.109 u3) tiles whose designation the game took off (warm stone found): the brain asks the step again
                if n > 0 and (p.style == 'hall' or marks_again()) then row.dig_again = #forge_undesignated(seg and seg_cells(p, wk.seg or 1) or left_to_dig(p.dig) == 0 and p.dig2 or p.dig) end
            elseif wk.stage == 'building' and p.gate and p.lever then
                local n = 0
                local g = building(p.gate.x, p.gate.y, p.gate.z, 'Floodgate')
                local l = building(p.lever.x, p.lever.y, p.lever.z, 'Trap')
                if not g or not l or #works_missing(p) > 0 then return end   -- (gone: the step says so)
                local left = {}         -- (R29 W3) which pieces: the brain orders the missing parts
                if not g.built then n = n + 1; table.insert(left, 'Floodgate') end
                if not l.built then n = n + 1; table.insert(left, 'Lever') end
                for _, b in ipairs(p.builds or {}) do
                    local bb = building(b.x, b.y, b.z, b.kind)
                    if not bb or not bb.built then n = n + 1; table.insert(left, b.kind) end
                end
                row.build_left = n
                row.build_wait = #left > 0 and left or nil
            end
        end)
        pcall(function()
            -- (0.118y) while it is dug too: the brain has its floodgate made meanwhile
            if wk.stage == 'linking' or wk.stage == 'building' or wk.stage == 'digging' then
                if not parts then
                    local B = reqscript('ai-builder')
                    -- (R29 W3) the reserved ones too (a part carried to its job), and hatch
                    -- covers: the brain orders a part only when none is free or on its way
                    local fg, fg_res = B.count_items('FLOODGATE')
                    local mech, mech_res = B.count_items('TRAPPARTS')
                    local hatch, hatch_res = B.count_items('HATCH_COVER')
                    parts = {floodgates = fg, floodgates_res = fg_res, mechanisms = mech, mechanisms_res = mech_res,
                             hatches = hatch, hatches_res = hatch_res, pipes = B.count_items('PIPE_SECTION')}
                end
                row.floodgates_free, row.mechanisms_free, row.pipes_free = parts.floodgates, parts.mechanisms, parts.pipes
                row.floodgates_reserved, row.mechanisms_reserved = parts.floodgates_res, parts.mechanisms_res
                row.hatches_free, row.hatches_reserved = parts.hatches, parts.hatches_res
            end
        end)
        pcall(brook_row, row, wk, st)          -- (0.111)
        if wk.kind == 'mist' then pcall(mist_row, row, wk) end      -- (0.109 u2) its own facts over these
        out.works[id] = row
    end
    for id, r in pairs(st.refused) do out.refused[id] = r end
    return out
end
