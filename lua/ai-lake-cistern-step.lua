-- ai-lake-cistern-step: the reserve's work, one step at a time, and its report row.
--
-- (0.112) A part of ai-lake-cistern, not a script of its own: ai-lake-cistern.lua loads it into its own environment, so
-- every name here is reqscript('ai-lake-cistern').name and the names defined there are in reach.

if not LAKE_PART_LOCALS then qerror('ai-lake-cistern-step is a part of ai-lake-cistern; run ai-lake-cistern') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-lake-cistern-step'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local S, zb, T, now, log, lake, search, lake_checked, room, way, gate_of, lever_of, mine, wet, shut_now, must_shut, walls_left, designate_all = LAKE_PART_LOCALS.S, LAKE_PART_LOCALS.zb, LAKE_PART_LOCALS.T, LAKE_PART_LOCALS.now, LAKE_PART_LOCALS.log, LAKE_PART_LOCALS.lake, LAKE_PART_LOCALS.search, LAKE_PART_LOCALS.lake_checked, LAKE_PART_LOCALS.room, LAKE_PART_LOCALS.way, LAKE_PART_LOCALS.gate_of, LAKE_PART_LOCALS.lever_of, LAKE_PART_LOCALS.mine, LAKE_PART_LOCALS.wet, LAKE_PART_LOCALS.shut_now, LAKE_PART_LOCALS.must_shut, LAKE_PART_LOCALS.walls_left, LAKE_PART_LOCALS.designate_all   -- the hub's locals

-- (0.119) a piece placed and not built: its job before other work (asked at every wait: the lease is renewed, and ends with the job)
function work_first(b)
    if b and not b.built then pcall(function() reqscript('ai-feat-donow').work_piece(b.id) end) end
end

function step(opts)
    opts = type(opts) == 'table' and opts or {}
    local dry = opts.dry_run == true
    pcall(function() B().OFFSET = B().elevation_offset() end)
    local d = load_state()
    -- (0.117) its gate gone with the lake let in and no wall up: `close` took that for shut, and its shaft stayed a way up
    local function gone()
        local p = d.plan
        if not p or not (d.stage == 'filling' or d.stage == 'done' or d.stage == 'drain') or p.seal and S().walled(_ENV, p) then return false end
        local g, unread = gate_of(p)
        return not unread and not (g and g.type == 'Floodgate')
    end
    if opts.close and not S().ends(d) and not gone() then return close(d, dry) end
    if opts.tanks == 'off' or opts.tanks == 'on' then return tanks(opts.tanks == 'on', dry) end
    if (d.off or opts.close) and not dry then d.off = opts.close or nil; save_state(d) end
    local function out(t) t.stage = t.stage or d.stage; return t end
    local function wait(why, more)
        local r = {ok = false, rejected = true, waiting = true, stage = d.stage, error = why}
        for k, v in pairs(more or {}) do r[k] = v end
        return r
    end
    local function go(stage, more)
        if not dry then d.stage, d.since, d.fails = stage, now(), nil; save_state(d) end
        local r = {ok = true, stage = stage, dry_run = dry or nil}
        for k, v in pairs(more or {}) do r[k] = v end
        return r
    end
    local function refused(why)
        if not dry then d.fails = (d.fails or 0) + 1; save_state(d) end
        return {ok = false, stage = d.stage, error = why, fails = d.fails}
    end
    if not d.plan then
        if d.none and now() - (d.none_at or 0) < RETRY_DAYS * 1200 and now() >= (d.none_at or 0) and not opts.again then
            return {ok = false, rejected = true, permanent = true, error = d.none}
        end
        if type(opts.caverns) == 'table' then
            ONLY = {}
            for _, c in ipairs(opts.caverns) do ONLY[tostring(c)] = true end
        else ONLY = nil end
        if SEAL ~= (opts.seal == true) then SEAL, SEARCH = opts.seal == true, nil end
        local st, plan, why, whole = search()
        if st == 'looking' then return {ok = false, rejected = true, waiting = true, searching = true, error = 'looking for a place beside the cavern lake'} end
        if not plan then
            if whole and not dry then d = {none = why, none_at = now()}; save_state(d) end
            return {ok = false, error = 'no reserve beside a cavern lake: ' .. tostring(why), permanent = whole or nil}
        end
        if dry then return {ok = true, dry_run = true, stage = 'dig', plan = plan} end
        d = {plan = plan, stage = 'dig', since = now(), begun = now()}
        if opts.second_gate ~= false then
            local ok, G = pcall(reqscript, 'ai-water-second-gate')
            if ok and G and G.before_plug then d.second = {} end
        end
        local good, z = designate_all(plan)
        if not good then return refused(('the game would not designate its digging on level %s'):format(tostring(z))) end
        save_state(d)
        return {ok = true, stage = 'dig', x = plan.x, y = plan.y, elevation = plan.zw + (B().OFFSET or 0), depth = plan.zw - plan.zr,
                tunnel = #plan.tunnel, gallery = #plan.gallery}
    end
    local p = d.plan
    local gate, lever = gate_of(p), lever_of(p)
    local function second_stands_open() return p.gate2 and LAKE_PART_LOCALS.backup_open(p) end
    local function open_feed()
        if p.gate2 then return reqscript('ai-water-second-gate').operate('reserve', B(), d, false, true) end
        return B().pull(d.lever_id, true)
    end
    -- the gate gone once the plug is dug: the shaft is a way up: the well down, a built floor over it
    local wall_up = p.seal and S().walled(_ENV, p)
    if (d.stage == 'filling' or d.stage == 'done') and not wall_up and not (gate and gate.type == 'Floodgate') then
        if dry then return out{ok = true, dry_run = true, cap = true} end
        if second_stands_open() then shut_now(p, d); watch_start() end
        log('its gate is gone: the well is closed')
        return go('capping', {why = 'the gate is gone'})
    end
    if d.stage == 'dig' then
        local left = dig_left(p)
        if left > 0 then
            if not dry then designate_all(p) end        -- (what the game took off is marked again; the rest is left)
            if d.left ~= left and not dry then d.left, d.left_at = left, now(); save_state(d) end
            return wait(('%d tile(s) left to dig'):format(left), {left = left})
        end
        if dry then return go('gate') end
        if not mark({{x = p.gate.x, y = p.gate.y, text = 'x'}}, p.zr, 'build')
                or not mark({{x = p.lever.x, y = p.lever.y, text = 'Tl'}}, p.zw, 'build') then
            return refused('the game would not place the floodgate or the lever')
        end
        return go('gate')
    end
    -- its gate or lever gone, built anew, or their link lost: mended before the next stage's own work (nil: they stand)
    local function mend()
        for _, w in ipairs({{gate, p.gate, 'x', p.zr, 'floodgate'}, {lever, p.lever, 'Tl', p.zw, 'lever'}}) do
            local b, at, key_, z, name = w[1], w[2], w[3], w[4], w[5]
            if not b then
                if not dry and not mark({{x = at.x, y = at.y, text = key_}}, z, 'build') then
                    return refused('the game would not place its ' .. name)
                end
                return wait('its ' .. name .. ' is placed again')
            end
        end
        if not (gate.built and lever.built) then return wait('its floodgate and lever are being built') end
        for _, id in ipairs((reqscript('ai-gates').lever_links() or {})[gate.id] or {}) do
            if id == lever.id then
                if (d.lever_id ~= lever.id or d.gate_id ~= gate.id) and not dry then
                    d.lever_id, d.gate_id = lever.id, gate.id
                    save_state(d)
                end
                return nil
            end
        end
        local job
        pcall(function()
            for _, j in ipairs(lever.b.jobs) do if j.job_type == df.job_type.LinkBuildingToTrigger then job = job or j end end
        end)
        if job then
            -- (1 Jan 2027) night 7's Merchant city waited 386 times, from late winter to autumn, on one job nobody took with
            -- 14 dwarves in reach. Two weeks untaken (a guess): taken back and asked anew; twice so, the dry place is given up.
            local id, l = job.id, d.link
            if type(l) ~= 'table' or l.id ~= id or now() < l.at then
                l = {id = id, at = now(), again = type(l) == 'table' and l.again or 0}
                if not dry then d.link = l; save_state(d) end
            end
            local okw, worker = pcall(function() return dfhack.job.getWorker(job) end)
            if not (okw and worker == nil) then        -- somebody at it, or unread: the two weeks begin anew
                l.at = now()
                if not dry then d.link = l; save_state(d) end
            end
            if okw and worker == nil and now() - l.at >= 14 * 1200 and not dry then
                local okr, gone = pcall(function() return dfhack.job.removeJob(job) end)
                if okr and gone ~= false then
                    if l.again >= 2 and (d.stage == 'gate' or d.stage == 'link') then
                        save_state({none = 'nobody linked its lever in six weeks', none_at = now()})
                        return {ok = false, error = 'the reserve is given up: nobody linked its lever in six weeks'}
                    end
                    d.link = {id = -1, at = now(), again = l.again + 1}
                    save_state(d)
                    return wait('the link at its lever lay two weeks: taken back, asked anew')
                end
            end
            if not dry then pcall(function() reqscript('ai-feat-donow').lever_work(lever.id) end) end      -- (0.118: a link asked for by an older bridge too)
            local okl, look = pcall(function() return reqscript('ai-feat-donow').lever_look(lever.id) end)
            return wait('the lever is being linked', {lever_job = okl and look or nil})
        end
        if dry then return wait('its lever wants a link') end
        local r = reqscript('ai-gates').link_lever(lever.id, gate.id, false)
        if not r.ok then return refused(tostring(r.error)) end
        d.lever_id, d.gate_id, d.stage = lever.id, gate.id, d.stage == 'gate' and 'link' or d.stage
        save_state(d)
        return wait('the lever is being linked')
    end
    -- the gate pulled to the state wanted: nil once it stands so
    local function try(want_shut)
        if (gate.closed and true or false) == want_shut and not gate.opening and not gate.closing then
            if d.tries and not dry then d.tries, d.pulled = nil, nil; save_state(d) end
            return nil
        end
        if gate.opening or gate.closing then return wait('the gate moves') end
        if d.pulled and now() >= d.pulled and now() - d.pulled < 600 then return wait('the gate is being tried') end
        if (d.tries or 0) >= TRIES then
            -- dry all round still: the place is given up (its rock let go), another is looked for in time
            if not dry then
                save_state({none = ('its gate did not answer its lever in %d pulls'):format(d.tries), none_at = now()})
            end
            return {ok = false, error = 'the reserve is given up: its gate never answered its lever', dry_run = dry or nil}
        end
        if not dry then
            pcall(B().cancel_lever_pulls, d.lever_id)
            B().pull(d.lever_id, true)
            d.pulled, d.tries = now(), (d.tries or 0) + 1
            save_state(d)
        end
        return wait(want_shut and 'its gate is being shut' or 'its gate is being opened', {tries = d.tries})
    end
    -- everything that must be so before water is let in, at the first opening and at every refill (nil: it is)
    local function may_open()
        if not lake(T(p.water.x, p.water.y, p.zr)) then return wait('the lake stands low beside its plug') end
        local seen, bad = lake_checked(p)
        if seen == 'looking' then return wait('its lake is walked once more') end
        if not seen then return wait('no water is let in: ' .. bad, {lake_bad = bad}) end
        local n = anybody_below(p, d.stage ~= 'plug')
        if n > 0 then return wait(('%d below: no water is let in'):format(n)) end
        local leak = leaky(p)
        if leak then return wait(leak .. ': no water is let in', {open_at = leak}) end
        local why = danger_at(p, not gate.closed)
        if why then return wait('no water is let in: ' .. why, {danger = why}) end
        local ok, floods, detail = pcall(function()
            return reqscript('ai-water-safe-works').ask('reserve', p, {dry_run = dry, required = p.gate2 or p.check_stuck})
        end)
        if (p.gate2 or p.check_stuck) and (not ok or (detail and detail.broken)) then
            return wait('no water is let in: the intake check broke')
        end
        if ok and floods then return wait('no water is let in: ' .. floods) end
        return nil
    end
    -- its well placed when it is not there (nil: it stands)
    local function well_up()
        local w = bld(p.x, p.y, p.zw)
        if not w then
            if not dry and not mark({{x = p.x, y = p.y, text = 'l'}}, p.zw, 'build') then return refused('the game would not place its well') end
            return out{ok = true, well = true, dry_run = dry or nil}
        end
        if not w.built then
            if not dry then work_first(w) end
            return wait('its well is being built')
        end
        return nil
    end
    if d.stage == 'gate' or d.stage == 'link' then return mend() or go('try_open') end
    if d.stage == 'try_open' or d.stage == 'tunnel' or d.stage == 'try_shut' then
        local r = mend()
        if r then return r end
        if d.stage == 'try_open' then return try(false) or go('tunnel') end
        if d.stage == 'tunnel' then
            if wet(way(p), p.zr) then
                if not dry then shut_now(p, d); watch_start() end
                return wait('water in its tunnel: its gate is shut', {open_at = 'its tunnel'})
            end
            local left = walls_left(way(p, 2), p.zr)
            if left == 0 then
                if d.second and not p.gate2 and (opts.second_gate ~= false or d.second.gate) then
                    local why = reqscript('ai-water-second-gate').before_plug('reserve', B(), d, dry)
                    if not dry then save_state(d); watch_start() end
                    if why then return wait(why) end
                end
                return go('try_shut')
            end
            local held = try(false)
            if held then return held end
            if not dry then
                watch_start()
                -- (0.117) by DFHack, from the gate on: the watcher shuts the gate at the first water, and a miner stood behind it
                if B().units_on_tiles(way(p), p.zr) > 0 then return wait('somebody stands behind its gate') end
                for _, c in ipairs(way(p, 2)) do
                    local t = T(c.x, c.y, p.zr)
                    if t and t.shape == 'WALL' and not dig_now(c.x, c.y, p.zr, 'd') then return refused('dig-now did not dig its tunnel') end
                    if wet({c}, p.zr) then break end
                end
                left = walls_left(way(p, 2), p.zr)
            end
            return wait(('its tunnel towards the lake is being dug: %d left'):format(left), {left = left})
        end
        if not gate.closed and B().units_on_tiles(way(p), p.zr) > 0 then return wait('somebody stands behind its gate') end
        local held = try(true)
        if held then return held end
        if B().units_on_tiles(way(p, 2), p.zr) > 0 then      -- walked in as it shut: let out, and tried again
            if not dry then d.stage = 'try_open'; save_state(d) end
            return wait('somebody stands behind its gate: it opens again')
        end
        if not dry then d.proven = now() end
        return go('shaft', {proven = true})
    end
    if d.stage == 'shaft' then
        -- from the bottom up, a level at a time, from the stair beside it; the well's own floor last
        for z = zb(p) + 1, p.seal and p.zw - 1 or p.zw do
            local t = T(p.x, p.y, z)
            if t and t.shape ~= 'EMPTY' and t.shape ~= 'RAMP_TOP' then
                if t.designated or B().job_tiles()[p.x .. ',' .. p.y .. ',' .. z] then
                    return wait(('its shaft is being dug: %d level(s) left'):format(p.zw - z + 1))
                end
                local n = 0
                for zz = zb(p), p.zw - 1 do n = n + B().units_on_tiles({{x = p.x, y = p.y}}, zz) end
                if n > 0 then return wait('somebody stands under its shaft') end
                if not dry and not mark({{x = p.x, y = p.y, text = 'h1'}}, z, 'dig') then
                    return refused('the game would not dig its shaft')
                end
                return out{ok = true, level = z, left = p.zw - z + 1, dry_run = dry or nil}
            end
        end
        return go('top')
    end
    if d.stage == 'top' then
        local t = T(p.stair.x, p.stair.y, p.zw)
        if t and (t.shape == 'EMPTY' or t.shape == 'RAMP_TOP') then return go('floor') end
        local n = anybody_below(p)
        if n > 0 then return wait(('%d below: the stair stays until they are up'):format(n)) end
        local bad = open_at(p)
        if bad then return wait('it is open at ' .. bad .. ': nothing is closed or let in', {open_at = bad}) end
        if B().units_on_tiles({p.stair}, p.zw) > 0 then return wait('somebody stands on its stair') end
        if dry then return go('floor') end
        -- in this very moment, with nobody below: a miner sent to it takes days, and a hauler goes down meanwhile
        if not dig_now(p.stair.x, p.stair.y, p.zw, 'h1') then return refused('dig-now did not take its stair away') end
        return go('floor')
    end
    if d.stage == 'floor' or d.stage == 'capping' then
        local cap = d.stage == 'capping'
        local at = cap and {x = p.x, y = p.y} or p.stair
        local t = T(at.x, at.y, p.zw)
        local b = bld(at.x, at.y, p.zw)
        if cap and b and b.type == 'Well' then
            if not dry then pcall(dfhack.buildings.deconstruct, b.b) end
            return wait('its well is being taken down')
        end
        local below = not cap and anybody_below(p, d.after ~= nil) or 0
        local function up_again() if not dry then take_up(at, p.zw) end end
        local stair = t and (t.shape == 'STAIR_DOWN' or t.shape == 'STAIR_UPDOWN')
        if stair and below == 0 then
            up_again()
            return wait('everybody is up: its stair is taken away again')
        elseif stair then
            return wait(('%d below come up its stair'):format(below), {below = below})
        elseif t and t.shape == 'FLOOR' and not b then
            if below == 0 then
                local after = d.after
                if not dry then d.after, d.work = nil, nil end
                return go(cap and 'capped' or after or 'well')
            end
            up_again()
            return wait(('%d below its floor: it is taken up again'):format(below), {below = below})
        end
        if below > 0 then              -- somebody fell in, or was not seen: their way out first
            if b and not d.way_out then
                if not dry then pcall(dfhack.buildings.deconstruct, b.b) end
                return wait(('%d below: no floor yet'):format(below), {below = below})
            elseif not b and not dry then
                if not mark({{x = at.x, y = at.y, text = 'Cd'}}, p.zw, 'build') then
                    return refused('the game would not build a stair for who is below')
                end
                d.way_out = true
                save_state(d)
            elseif b and not dry then work_first(b) end
            return wait(('%d below: a stair is built for them'):format(below), {below = below})
        end
        if not b then
            if not dry and not mark({{x = at.x, y = at.y, text = 'Cf'}}, p.zw, 'build') then
                return refused('the game would not floor over its stair')
            end
            if not dry and d.way_out then d.way_out = nil; save_state(d) end
            return out{ok = true, floor = true, dry_run = dry or nil}
        end
        if not dry then work_first(b) end
        return wait('a floor is being built over it')
    end
    -- somebody fell down the open shaft while its well was awaited: the stair back first (`floor`), then all of it again
    if (d.stage == 'well' or d.stage == 'plug') and anybody_below(p) > 0 then return go('floor') end
    -- (0.111) in the full room, its gate shut or walled: they can climb to the landing, a stair is built for them
    if p.seal and not d.after and (d.stage == 'done' or d.stage == 'filling') and gate_shut(gate, wall_up) and anybody_below(p, true) > 0 then
        if not dry then d.after = d.stage end
        return go('floor')
    end
    if d.stage == 'well' and p.seal then
        local why, bad = S().open_shaft(_ENV, p, dry)
        if why then return bad and refused(why) or wait(why) end
    end
    if d.stage == 'well' then return well_up() or go('plug') end
    if d.stage == 'capped' then return {ok = false, rejected = true, stage = d.stage, error = 'the reserve is closed for good'} end
    if d.stage == 'plug' then
        if opts.open_caverns ~= true then return wait('it is dug and dry: its water waits for leave to open the cavern', {asks_cavern = true}) end
        local r = mend()
        if r then return r end
        if not d.proven then return go('try_open') end
        if d.second and not p.gate2 and d.second.phase ~= 'single' and (opts.second_gate ~= false or d.second.gate) then
            return wait('the second gate must finish its test while the dry tunnel is accessible')
        end
        if not gate.closed or gate.opening or second_stands_open() then
            if not dry then shut_now(p, d) end
            return wait('its gate is shut first')
        end
        r = well_up() or may_open()
        if r then return r end
        local deep = mine(B().dig_check_tiles, {{x = p.plug.x, y = p.plug.y}}, p.zr, (not dry) and 'lake_cistern' or nil)
        if deep then return wait('its plug is left alone: ' .. tostring(deep)) end
        if dry then return out{ok = true, dry_run = true, plug = true} end
        B().forbid_items_on(room(p), zb(p)); B().forbid_items_on(way(p), p.zr)
        if not dig_now(p.plug.x, p.plug.y, p.zr, 'd') then return refused('dig-now did not dig its plug') end
        pcall(function() reqscript('ai-waterworks').wake_flow(p.plug.x, p.plug.y, p.zr) end)      -- (0.117: the lake may lie in the next block)
        d.open_since, d.held = now(), nil
        go('filling')
        watch_start()                      -- (before the pull: a gate that opens is watched, whatever the pull answers)
        local ok = open_feed()
        return {ok = true, stage = 'filling', opened = ok and true or false}
    end
    -- filling, done, and between them the wall towards the lake
    local depth = depth_of(p)
    if p.seal and (S().STAGES[d.stage] or wall_up or d.stage == 'done' and opts.seal == true) then
        local r = S().after({L = _ENV, d = d, p = p, dry = dry, wait = wait, go = go, refused = refused, gate = gate, now = now, depth = depth,
                             second_open = second_stands_open(),
                             seal = opts.seal == true, leave = opts.open_caverns == true, up = wall_up, mend = mend, well_up = well_up, LOW = LOW,
                             shut = function() shut_now(p, d); watch_start() end, danger = function() return opts.close and 'switched off' or danger_at(p, false) end})
        r.depth = depth
        return r
    end
    if not gate.closed or gate.opening or second_stands_open() then
        local partial = p.gate2 and (gate.closed or reqscript('ai-water-second-gate').state_of(p) ~= 'open')
        local why
        if d.stage == 'done' then
            if not partial or depth >= LOW then why = 'full' end
        else
            why = must_shut(p, d)
        end
        if not why and partial then
            local held = opts.open_caverns ~= true and wait('its water waits for leave to open the cavern', {asks_cavern = true}) or may_open()
            if held then
                if not dry then shut_now(p, d); watch_start() end
                return held
            end
            if dry then return out{ok = true, dry_run = true, open = true, depth = depth} end
            if d.stage == 'done' then
                d.open_since = now()
                go('filling')
            end
            watch_start()
            local ok, error_ = open_feed()
            return wait(ok and 'both floodgates are being opened to fill the reserve' or tostring(error_), {depth = depth})
        end
        if not why and now() - (d.open_since or now()) > FILL_DAYS * 1200 then
            why = 'it does not fill'
            if not dry then d.slow, d.low_at = now(), now(); go('done') end
        end
        if not why then
            if not dry then
                watch_start()
                if d.shut_since then d.shut_since = nil; save_state(d) end
            end
            return wait(('it fills: %d/7'):format(depth), {depth = depth})
        end
        -- it must shut. One that will not (its lever or link gone): mended while there is time, then the fort is
        -- closed off from it: a day against a danger, two weeks when it is only full
        local since = d.shut_since or now()
        if now() - since > (why == 'full' and 14 or 1) * 1200 then
            if dry then return out{ok = true, dry_run = true, cap = true} end
            log('its gate does not shut: the well is closed')
            return go('capping', {why = 'its gate does not shut'})
        end
        if not dry then
            d.shut_since = since
            if why ~= 'full' then d.held, d.held_at = why, d.held and d.held_at or now() end
            save_state(d)
            shut_now(p, d)
            watch_start()
            mend()
        end
        return wait(('%d/7, its gate is being shut: %s'):format(depth, why), {depth = depth, danger = why ~= 'full' and why or nil, shutting = true})
    end
    if d.shut_since and not dry then d.shut_since = nil; save_state(d) end
    local r = mend() or well_up()
    if r then r.depth = depth return r end
    if d.stage == 'filling' and depth >= full_at(p) then
        if not dry then d.held, d.held_at, d.open_since, d.filled, d.slow = nil, nil, nil, now(), nil end
        return go(p.seal and opts.seal and 'drain' or 'done', {depth = depth})
    end
    -- (0.111) a danger has held it half full for weeks: walled up as it is, the rest another time
    if p.seal and opts.seal and d.stage == 'filling' and d.held and depth >= 3 and now() - (tonumber(d.held_at) or now()) > S().HELD_DAYS * 1200 then
        if not dry then d.low_at, d.held, d.held_at = now(), nil, nil end
        return go('drain', {depth = depth})
    end
    if d.stage == 'done' and depth >= LOW then
        return {ok = false, rejected = true, done = true, stage = 'done', depth = depth, error = 'the reserve stands full enough'}
    end
    if d.slow and now() >= d.slow and now() - d.slow < FILL_DAYS * 1200 then
        return wait(('%d/7: it did not fill in %d days; tried again in time'):format(depth, FILL_DAYS), {depth = depth})
    end
    if opts.open_caverns ~= true then return wait('its water waits for leave to open the cavern', {asks_cavern = true, depth = depth}) end
    r = may_open()
    if r then
        r.depth = depth
        if not dry and r.danger and d.held ~= r.danger then d.held, d.held_at = r.danger, d.held and d.held_at or now(); save_state(d) end
        return r
    end
    if dry then return out{ok = true, dry_run = true, open = true, depth = depth} end
    d.held, d.held_at, d.slow, d.open_since = nil, nil, nil, now()
    if d.stage ~= 'filling' then d.stage, d.since = 'filling', now() end
    save_state(d)
    watch_start()
    local ok, e = open_feed()
    return {ok = ok and true or false, stage = 'filling', opened = true, depth = depth, error = not ok and tostring(e) or nil}
end

-- == The report ==

function report()
    local d = load_state()
    local out = {stage = d.stage, none = d.none, none_at = d.none_at}
    local p = d.plan
    if not p then out.searching = searching(); return out end
    out.well = {x = p.x, y = p.y, z = p.zw}
    out.off, out.lake_z = d.off, p.zr
    if p.seal then out.sealed, out.seal = S().walled(_ENV, p), true; out.wet = S().STAGES[d.stage] and S().wet(_ENV, p) or nil end
    if d.stage == 'done' or d.tanks_off then
        pcall(function() out.tanks = B().filled_wells_keep(false, true) end)
        out.tanks_off = d.tanks_off
    end
    if p.seal and (AFTER[d.stage] or d.after) then local n = anybody_below(p, true); out.below = n > 0 and n or nil end
    out.levels, out.tunnel, out.cavern = p.zw - p.zr, #p.tunnel, p.cavern
    out.since, out.begun, out.proven, out.filled, out.held, out.fails, out.slow = d.since, d.begun, d.proven, d.filled, d.held, d.fails, d.slow
    local g = gate_of(p)
    out.gate = g and (not g.built and 'planned' or g.closed and 'shut' or 'open') or 'none'
    if p.gate2 and out.gate == 'shut' and LAKE_PART_LOCALS.backup_open(p) then out.gate = 'open' end
    if d.second then reqscript('ai-water-second-gate').report(B(), d, out) end
    if d.stage == 'dig' then out.left = dig_left(p) elseif d.stage == 'tunnel' then out.left = walls_left(way(p, 2), p.zr)
    elseif d.stage == 'shaft' then
        out.left = 0
        for z = zb(p) + 1, p.seal and p.zw - 1 or p.zw do
            local t = T(p.x, p.y, z)
            if t and t.shape ~= 'EMPTY' and t.shape ~= 'RAMP_TOP' then out.left = out.left + 1 end
        end
    end
    if d.stage == 'filling' or d.stage == 'done' or d.after or p.seal and S().STAGES[d.stage] then
        out.depth = depth_of(p)
        out.unwatched = (out.gate == 'open' and not WATCH.on) or nil
        out.watch_error, out.pull_failed = WATCH.error, WATCH.failed
        local w = bld(p.x, p.y, p.zw)
        out.well_built = w ~= nil and w.type == 'Well' and w.built == true
    end
    if d.stage == 'well' or d.stage == 'floor' or d.stage == 'top' or d.stage == 'shaft' then
        out.well_placed = bld(p.x, p.y, p.zw) ~= nil
    end
    if d.stage == 'gate' then
        local f, r = B().count_items('FLOODGATE')
        out.floodgates_free, out.floodgates_reserved = f, r
        out.mechanisms_free = #(reqscript('ai-gates').free_mechanisms(3, nil) or {})
    end
    return out
end
