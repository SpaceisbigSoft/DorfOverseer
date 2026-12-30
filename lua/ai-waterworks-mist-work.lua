-- ai-waterworks-mist-work (0.109): the mist work built and run: its steps, its two gates, the alarm, the watcher
-- and the report's row. The plan, the settings (MIST_*) and the hooks are in ai-waterworks-mist.lua, whose head
-- draws the work and tells its rules.
--
-- A part of ai-waterworks, not a script of its own (split out of ai-waterworks-mist.lua at the size limit):
-- ai-waterworks.lua loads it right after ai-waterworks-mist into its own environment, so every name here is
-- reqscript('ai-waterworks').name and the names defined there are in reach.

if not WATERWORKS_PART_LOCALS then qerror('ai-waterworks-mist-work is a part of ai-waterworks; run ai-waterworks') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-waterworks-mist-work'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local key, depth_at, designate_all, undug = WATERWORKS_PART_LOCALS.key, WATERWORKS_PART_LOCALS.depth_at, WATERWORKS_PART_LOCALS.designate_all, WATERWORKS_PART_LOCALS.undug

-- == The steps ==

local function mdug(t, c)
    if not t then return false end
    if c.text == 's' then return t.smoothed == true or t.shape == 'FORTIFICATION' end
    if c.text == 'F' then return t.shape == 'FORTIFICATION' end
    return #undug({c}) == 0
end
local function still_undug(cells) local out = {}; for _, c in ipairs(cells) do if not mdug(T(c.x, c.y, c.z), c) then table.insert(out, c) end end return out end
-- those of them the game took the order off (damp or warm stone found, a job called off)
local function order_lost(cells)
    local out = {}
    for _, c in ipairs(cells) do
        local t = T(c.x, c.y, c.z)
        if t and not t.designated and not t.smoothing and not job_on(c.x, c.y, c.z) then table.insert(out, c) end
    end
    return out
end
local function gate_a(p) return building(p.gate2.x, p.gate2.y, p.gate2.z, 'Floodgate') end
local function gate_b(p) return building(p.gate.x, p.gate.y, p.gate.z, 'Floodgate') end

-- both gates shut at once, every pull on its way called off: true when one stood open. A gate already
-- closing is left alone: a second pull would open it again.
function mist_shut(wk)
    local was = false
    for _, g in ipairs({{gate_b(wk.plan), wk.lever_id}, {gate_a(wk.plan), wk.lever2_id}}) do
        if g[2] then
            cancel_pulls(g[2])
            local m = g[1] and g[1].built and (gate_moving(g[1].id) or (g[1].closed and 'closed' or 'open'))
            if m == 'open' or m == 'opening' then pull(g[2], true) end
            was = was or (m and m ~= 'closed') or false
        end
    end
    return was
end
-- a gate opened by a dwarf at its lever: true once it is open
local function open_gate(g, lever)
    if not g.closed then return true end
    if gate_moving(g.id) ~= 'opening' then pull(lever, false) end      -- (a pull already asked for counts)
    return false
end

-- water in the fall now, or at the end of its feed (the fall comes in gulps: all of it is empty for moments)
local function fall_wet(p)
    if p.feed_end and depth_at(p.feed_end) > 0 then return true end
    for _, l in ipairs({p.landing, p.falls}) do for _, c in ipairs(l) do if depth_at(c) > 0 then return true end end end
    return false
end

-- a citizen on one of these tiles
local function folk_on(tiles)
    local set = {}
    for _, c in ipairs(tiles) do set[key(c.x, c.y, c.z)] = true end
    for _, c in ipairs(citizens() or {}) do if set[key(c.x, c.y, c.z)] then return true end end
    return false
end

-- what is wrong now, or nil: water where the hall is walked, the chamber full, a citizen in deep water in it
function mist_alarm(p)
    local wet, one = 0, nil
    for _, l in ipairs({p.guard, p.zone}) do for _, c in ipairs(l) do
        local v = depth_at(c)
        if v > MIST_SPLASH_DEPTH then return 'water stands on the hall\'s floor', c end
        if v > 0 then wet, one = wet + 1, c end
    end end
    if wet > MIST_SPLASH then return ('water on %d tiles of the hall\'s floor'):format(wet), one end
    local full = 0
    for _, c in ipairs(p.chamber) do if depth_at(c) >= 6 then full, one = full + 1, c end end
    if full > 0 and full * 2 >= #p.chamber then return 'the wells under the openings fill: the drain is stopped', one end
    local mine = {}
    for _, c in ipairs(p.tiles) do mine[key(c.x, c.y, c.z)] = true end
    for _, c in ipairs(citizens() or {}) do
        if mine[key(c.x, c.y, c.z)] and depth_at(c) >= 4 then return 'a citizen in deep water', c end
    end
end

function mist_step(opts)
    local st = load_state()
    local wk, dry = st.works.mist, opts.dry_run == true
    local function save() if not dry then st.works.mist = wk; save_state(st) end end
    local function wait(why) return {ok = false, rejected = true, waiting = true, stage = wk.stage, error = why} end
    local function advance(stage, extra)
        if not dry then wk.stage, wk.since = stage, now(); save() end
        local out = {ok = true, kind = 'mist', stage = stage, dry_run = dry or nil}
        for k, v in pairs(extra or {}) do out[k] = v end
        return out
    end
    local function hold(why)
        if not dry then mist_shut(wk); wk.stage, wk.why = 'held', why; save(); mist_watch_start() end
        return {ok = false, rejected = true, stage = 'held', error = why}
    end
    if opts.shut or opts.retire then
        if not wk then return {ok = false, rejected = true, error = 'no mist work to shut'} end
        if dry then return {ok = true, dry_run = true, stage = wk.stage} end
        local was = mist_shut(wk)
        if opts.retire then
            local cells = wk.stage == 'digging' and still_undug(wk.plan.dig) or {}
            undesignate(cells); cancel_dig_jobs(cells)
            wk.stage, wk.why, wk.shut = 'retired', opts.why or 'retired', nil
            st.retired_n = type(st.retired_n) == 'table' and st.retired_n or {}
            st.retired_n.mist = (math.tointeger(st.retired_n.mist) or 0) + 1
            st.refused.mist = {tick = now(), why = 'retired: ' .. wk.why, retired = st.retired_n.mist}
        else
            wk.shut, wk.shut_at, wk.shut_open = opts.why or 'shut', now(), wk.shut_open or was or nil
            wk.shuts = (wk.shuts or 0) + (opts.why ~= 'switched off' and 1 or 0)
            if wk.shuts >= SHUTS_MAX then wk.stage, wk.why = 'held', ('shut %d times (%s)'):format(wk.shuts, wk.shut) end
        end
        save()
        mist_watch_start()                      -- (it sees to it that both do shut)
        return {ok = true, stage = wk.stage, shut = true}
    end
    if not wk or wk.stage == 'retired' then
        local n = type(st.retired_n) == 'table' and math.tointeger(st.retired_n.mist) or 0
        if n >= RETIRE_MAX then return {ok = false, rejected = true, retired = n, error = ('retired %d times already: not begun again'):format(n)} end
        local p, why, later, looking = plan_mist({forms = opts.forms, size = opts.size, seed = opts.seed})
        if not p then
            if not dry then
                local old = type(st.refused.mist) == 'table' and st.refused.mist or {}
                st.refused.mist = {tick = now(), why = why, later = later or nil, times = not later and old.why == why and (tonumber(old.times) or 1) + 1 or 1}
                save_state(st)
            end
            return {ok = false, rejected = true, error = why, later = later or nil, searching = looking or nil}
        end
        if dry then return {ok = true, dry_run = true, stage = 'planned', plan = p, path = p.path} end
        st.refused.mist = nil
        wk = {kind = 'mist', plan = p, path = p.path, phase = 0}
        return advance('planned', {path = p.path, trial = p.trial, form = p.form})
    end
    local p = wk.plan
    if wk.stage == 'held' then return {ok = false, rejected = true, stage = 'held', error = wk.why} end
    if wk.stage == 'planned' or wk.stage == 'digging' then
        if wk.stage == 'digging' then
            local rest = still_undug(p.dig)
            local n, lost = #rest, order_lost(rest)
            if #lost > 0 and not dry then
                local digs = lost[1].text ~= 's' and lost[1].text ~= 'F'
                local bad = digs and next_segment_bad(p, lost)
                if bad then return hold(('%s, ordered again: %s'):format(p.phases[wk.phase].name, bad)) end
                if not designate_all(lost, 'dig') then return wait('an order the game took off could not be given again') end
            end
            if n > 0 then return wait(('%d tile(s) left to dig: %s'):format(n, p.phases[wk.phase].name)) end
        end
        local nx = p.phases[(wk.phase or 0) + 1]
        -- something may have been opened beside what is dug or still to dig: dry or not, it would be a way in
        local path = path_check(p, true)
        if not path.ok then
            return hold(('before %s: %s at x%d y%d, elevation %d'):format(nx and nx.name or 'its floodgates', path.why, path.at.x, path.at.y, path.at.e))
        end
        if not nx then return advance('building') end
        if nx.cells[1].text ~= 's' and nx.cells[1].text ~= 'F' then
            local bad = next_segment_bad(p, nx.cells)
            if bad then return hold(('before %s: %s'):format(nx.name, bad)) end
        end
        if dry then return {ok = true, dry_run = true, stage = 'digging'} end
        local ok, z = designate_all(nx.cells, 'dig')
        if not ok then return {ok = false, error = ('the game would not designate %s (elevation %d)'):format(nx.name, ez(z))} end
        wk.phase, p.dig = (wk.phase or 0) + 1, nx.cells
        return advance('digging', {phase = nx.name})
    end
    if wk.stage == 'building' then
        -- the grate, then gate A with its lever and link, opened again, then gate B: whoever builds one
        -- always stands on the fort's side of what is already shut
        local grate = building(p.grate.x, p.grate.y, p.grate.z, 'GrateWall')
        local function place(cells, what)
            if dry then return {ok = true, dry_run = true, stage = 'building'} end
            if not designate_all(cells, 'build') then return {ok = false, error = 'the game would not place ' .. what} end
            save()
            return wait(what .. ' placed')
        end
        if not grate then return place({{x = p.grate.x, y = p.grate.y, z = p.grate.z, text = 'W'}}, 'the intake\'s grate') end
        if not grate.built then return wait('being built: the intake\'s grate') end
        for _, g in ipairs({{at = p.gate2, lever = p.lever2, name = 'gate A', id = 'lever2_id'}, {at = p.gate, lever = p.lever, name = 'gate B', id = 'lever_id'}}) do
            local b, l = building(g.at.x, g.at.y, g.at.z, 'Floodgate'), building(g.lever.x, g.lever.y, g.lever.z, 'Trap')
            local cells = {}
            if not b then table.insert(cells, {x = g.at.x, y = g.at.y, z = g.at.z, text = 'x'}) end
            if not l then table.insert(cells, {x = g.lever.x, y = g.lever.y, z = g.lever.z, text = 'Tl'}) end
            if #cells > 0 then return place(cells, g.name .. ' and its lever') end
            -- never sealed in: someone between gate B, just built, and the grate
            if g.id == 'lever_id' and b.built and b.closed and folk_on(p.upstream) and not dry then
                if not (wk[g.id] and is_linked(l.id, b.id)) then remove_building(b.id)
                elseif gate_moving(b.id) ~= 'opening' then pull(l.id, true) end
                return wait('someone stands behind gate B: let out')
            end
            if not (b.built and l.built) then return wait('being built: ' .. g.name .. (l.built and '' or ', its lever')) end
            if not is_linked(l.id, b.id) then
                if dry then return {ok = true, dry_run = true, stage = 'building'} end
                if link_pending(l.id) then return wait(g.name .. '\'s lever is being linked') end
                set_name(l.id, g.lever.name)
                local r = link(l.id, b.id)
                if not r.ok then return r end
                wk[g.id] = l.id
                if g.id == 'lever_id' then wk.gate_id = b.id end
                save()
                return wait(g.name .. '\'s lever is to be linked')
            end
            if g.id == 'lever2_id' and not gate_b(p) and not dry and not open_gate(b, l.id) then return wait('gate A is opened for gate B\'s builder') end
        end
        return advance('filling', {})
    end
    -- from here water may be in the feed
    local a, b = gate_a(p), gate_b(p)
    if not a or not b then return hold('a floodgate is gone') end
    if wk.shut then
        local again = opts.reopen == true or (type(opts.why) == 'string' and opts.why:match('^reopen') ~= nil)
        if not again then return wait(('the floodgates are shut (%s)'):format(wk.shut)) end
        if wk.shut ~= 'switched off' and now() - (wk.shut_at or 0) < REOPEN_AFTER_DAYS * DAY then
            return wait(('shut (%s) under %d days ago: not opened yet'):format(wk.shut, REOPEN_AFTER_DAYS))
        end
        if dry then return {ok = true, dry_run = true, stage = wk.stage, reopen = true} end
        if mist_shut(wk) then return wait('waiting for both floodgates to shut before they are opened again') end
        wk.shut, wk.shut_at, wk.shut_open, wk.run, wk.run_at = nil, nil, nil, nil, now()
        wk.open_from, wk.gate_test = nil, nil          -- (what was waited for before the shut)
        save()
        return {ok = true, stage = wk.stage, reopened = true}
    end
    local why, at = mist_alarm(p)
    if why then
        if dry then return wait(why) end
        return mist_step({shut = true, why = ('%s at x%d y%d'):format(why, at.x, at.y)})
    end
    -- the water let in: shut both, dig the plug, A alone, then B
    if not mdug(T(p.plug.x, p.plug.y, p.plug.z), p.plug) then
        if folk_on(p.upstream) then
            if not dry and b.closed and gate_moving(b.id) ~= 'opening' then pull(wk.lever_id, true) end
            return wait('someone is in the feed: let out first')
        end
        local path = path_check(p)
        if not path.ok then return wait(('the plug waits: %s at x%d y%d, elevation %d'):format(path.why, path.at.x, path.at.y, path.at.e)) end
        -- once more, over what was really dug (in slices; what was dug meanwhile begins it again)
        local state, bad = mist_hunt('mist-trial', key(p.plug.x, p.plug.y, p.plug.z), function(breath) return (mist_trial(p, breath)) end,
            function(same) return same(p.tiles) and same(p.guard) and same(p.zone) end)
        if state == 'late' then return hold('the water\'s last trial, over what was dug, came to no end') end
        if state ~= 'done' then return wait('the water\'s last trial, over what was dug, is being run') end
        if bad then return hold(bad) end
        local floods = works_flood(p, dry)
        if floods then return wait(floods) end
        if dry then return {ok = true, dry_run = true, stage = 'filling', plug = true} end
        if mist_shut(wk) then return wait('both floodgates are shut before the plug is dug') end
        local gwhy = dig_guard_why(p.plug.x, p.plug.y, p.plug.z, 'waterworks_plug')
        if gwhy then return hold('the plug is left alone: ' .. gwhy) end
        designate({{x = p.plug.x, y = p.plug.y, text = 'd'}}, p.plug.z, 'dig')
        dig_now(p.plug.x, p.plug.y, p.plug.z)
        if not mdug(T(p.plug.x, p.plug.y, p.plug.z), p.plug) then
            -- nobody can walk to it, behind the grate and two shut gates: only dig-now digs it
            undesignate({p.plug}); cancel_dig_jobs({p.plug})
            wk.plug_tries = (wk.plug_tries or 0) + 1
            if wk.plug_tries >= 3 then return hold('the plug could not be dug (DFHack dig-now, 3 times)') end
            save()
            return wait('DFHack dig-now did not dig the plug: tried again')
        end
        wk.thoughts_before = (function() local ok, n = pcall(waterfall_thoughts); return ok and n or nil end)()
        wk.run_at = now()
        save()
        return {ok = true, stage = 'filling', plug_dug = true}
    end
    local function dry_side() return not fall_wet(p) end
    if not wk.run then                          -- A held alone (the river stands before it), now open it behind a shut B
        if dry then return {ok = true, dry_run = true, stage = wk.stage} end
        if not b.closed then
            if gate_moving(b.id) ~= 'closing' then pull(wk.lever_id, true) end
            return wait('gate B is shut first')
        end
        if a.closed then
            if not wk.gate_b_held and not dry_side() then return wait('the last water runs off') end
            local floods = works_flood(p, dry)          -- (0.120) every reopening too
            if floods then return wait(floods) end
            open_gate(a, wk.lever2_id)
            wk.open_from = wk.open_from or now()
            save()
            if now() - wk.open_from > FILL_STALL_DAYS * DAY then return hold('gate A was not opened: can a dwarf reach its lever?') end
            return wait('a dwarf is on the way to open gate A')
        end
        wk.open_from = nil
        wk.run, wk.run_at = 'A', now()
        save()
        mist_watch_start()
        return {ok = true, stage = wk.stage, opening = 'A'}
    end
    if wk.run == 'A' then
        if depth_at(p.between) == 0 then
            local src = T(p.src.x, p.src.y, p.src.z)
            if not (src and src.liquid) then return wait('the river is frozen or dry') end
            if now() - (wk.run_at or now()) > FILL_STALL_DAYS * DAY then return hold('no water came through gate A') end
            return wait('water on its way to gate B')
        end
        if dry then return {ok = true, dry_run = true, stage = wk.stage} end
        if not dry_side() and not wk.gate_b_held then return hold('water got past gate B while it was shut') end
        wk.gate_b_held = wk.gate_b_held or now()
        -- (0.111) the feed, the wells and the drain stood open while gate A was waited for: nobody may be in them now.
        -- The hall's own level is not asked: the niche is where they are meant to walk
        local ways = {}
        for _, c in ipairs(p.tiles) do if c.z ~= p.site.z then table.insert(ways, c) end end
        if folk_on(ways) then
            cancel_pulls(wk.lever_id)
            return wait('someone is in the feed, the wells or the drain: gate B waits until they are out')
        end
        if not open_gate(b, wk.lever_id) then
            wk.open_from = wk.open_from or now()
            save()
            if now() - wk.open_from > FILL_STALL_DAYS * DAY then return hold('gate B was not opened: can a dwarf reach its lever?') end
            return wait('gate A stands open and gate B holds: a dwarf is on the way to open it')
        end
        wk.open_from = nil
        wk.run, wk.run_at = 'B', now()
        save()
        return {ok = true, stage = wk.stage, opening = 'B'}
    end
    if wk.stage == 'filling' then
        wk.depth = depth_at(p.landing[1])
        if fall_wet(p) and not dry then wk.wet_at = wk.wet_at or now() end
        if not wk.wet_at then
            if now() - (wk.run_at or now()) > FILL_STALL_DAYS * DAY then return hold('no water reached the fall') end
            return wait('water on its way to the fall')
        end
        if now() - wk.wet_at < MIST_TEST_DAYS * DAY then save() return wait('the fall runs: watched for ' .. MIST_TEST_DAYS .. ' days') end
        return advance('done')
    end
    -- done: the emergency stop tried once, both gates by their own levers at once, then opened again
    if not wk.gate_proven and not dry then
        if not wk.gate_test then
            wk.gate_test = now()
            mist_shut(wk)
            save()
            return wait('the emergency gate test: both floodgates are being shut by their levers')
        end
        if a.closed and b.closed then
            wk.gate_proven = {tick = now(), lever = wk.lever_id, gate = wk.gate_id, stage = 'done', at = {x = p.gate.x, y = p.gate.y, e = ez(p.gate.z)}}
            wk.gate_test, wk.run, wk.run_at = nil, nil, now()
            save()
            return {ok = true, stage = 'done', gate_test = 'passed', opening = true}
        end
        if now() - wk.gate_test > 3 * DAY then return hold('the emergency gate test failed: a floodgate did not shut') end
        return wait('the emergency gate test: waiting for the floodgates to shut')
    end
    mist_watch_start()
    return {ok = false, rejected = true, waiting = true, stage = 'done', error = 'the mist work is done (no leak)'}
end

-- == The watcher: the emergency stop, and who passes ==

function mist_beat(S)
    local st = load_state()
    local wk = st.works.mist
    if type(wk) ~= 'table' or type(wk.plan) ~= 'table' then return nil end
    local p, t = wk.plan, now()
    if S.last and t < S.last then S.next, S.count, S.bad = nil, nil, 0 end      -- (an earlier save was loaded)
    S.last = t
    -- shut, held or retired: a pull can fail, so the gates are looked at until both are shut
    if wk.stage == 'held' or wk.stage == 'retired' then return mist_shut(wk) and MIST_BEAT or nil end
    if wk.stage ~= 'filling' and wk.stage ~= 'done' then return nil end
    if wk.shut then mist_shut(wk) else
        local why, at = mist_alarm(p)
        -- twice in a row: a splash that dries is no flood
        S.bad = why and (S.bad or 0) + 1 or 0
        if S.bad >= 2 then
            S.bad = 0
            mist_step({shut = true, why = ('%s at x%d y%d'):format(why, at.x, at.y)})
            log_line(('mist: %s at x%d y%d: both floodgates shut'):format(why, at.x, at.y))
            return MIST_BEAT
        end
    end
    if t >= (S.next or 0) then
        S.next = t + 2 * MIST_BEAT
        local n = S.count
        if not n then n = {passes = 0, in_mist = 0, who = {}, seen = {}, from = t}; S.count = n end
        n.ran = n.ran or not wk.shut and fall_wet(p) or nil
        local zone = {}
        for _, c in ipairs(p.zone) do zone[key(c.x, c.y, c.z)] = true end
        local okm, mist = pcall(mist_tiles)
        mist = okm and mist or {}
        for _, u in ipairs(folk()) do
            if zone[key(u.x, u.y, u.z)] then
                local wet = false
                for dx = -1, 1 do for dy = -1, 1 do wet = wet or mist[key(u.x + dx, u.y + dy, u.z)] == true end end
                if not n.seen[u.id] or t - n.seen[u.id] >= MIST_PASS_TICKS then
                    n.passes = n.passes + 1
                    if wet then n.in_mist = n.in_mist + 1; n.who[u.id] = true end
                end
                n.seen[u.id] = t
            end
        end
        if t - n.from >= DAY then                -- a day's count kept: running, or shut (what passes anyway)
            local on = not wk.shut and n.ran == true
            local m = wk.benefit or {on = {days = 0, passes = 0, in_mist = 0}, off = {days = 0, passes = 0, in_mist = 0}, dwarves = 0}
            local d = on and m.on or m.off
            d.days, d.passes, d.in_mist = d.days + 1, d.passes + n.passes, d.in_mist + n.in_mist
            local k = 0
            for _ in pairs(n.who) do k = k + 1 end
            if on then m.dwarves = k end         -- different dwarves in the mist, the last day it ran
            local ok2, th = pcall(waterfall_thoughts)
            m.thoughts = ok2 and th or nil
            wk.benefit = m
            save_state(st)
            S.count = nil
        end
    end
    return MIST_BEAT
end

local MIST_CODE = {}
function mist_watch_start()
    if not dfhack.timeout then return false end
    local S = dfhack[MIST_KEY]
    if type(S) ~= 'table' or S.code ~= MIST_CODE then S = {code = MIST_CODE}; dfhack[MIST_KEY] = S end
    if S.timer and (not dfhack.timeout_active or dfhack.timeout_active(S.timer) ~= nil) then return false end
    local function tick()
        S.timer = nil
        if dfhack[MIST_KEY] ~= S then return end
        local ok, n = (dfhack.ai_watched or pcall)(function() return mist_beat(S) end, 'mist')
        S.error = not ok and tostring(n):sub(1, 160) or nil
        if not ok then n = MIST_BEAT end
        if n then S.timer = dfhack.timeout(n, 'ticks', tick) end
    end
    S.timer = dfhack.timeout(MIST_BEAT, 'ticks', tick)
    return true
end
function mist_resume()
    local wk = load_state().works.mist
    if type(wk) == 'table' and wk.lever2_id then mist_watch_start() end      -- (it stops by itself when there is nothing to watch)
end

-- the report's row (steps: report), its own part
function mist_row(row, wk)
    local p = wk.plan
    mist_resume()                               -- (after a load the watcher is started again by the first report)
    row.form, row.fall, row.streams, row.trial = p.form, p.fall, #p.landing, p.trial
    row.feed_tiles, row.drain_tiles, row.at = p.feed_tiles, p.drain_tiles, {x = p.site.x, y = p.site.y, e = ez(p.site.z)}
    row.benefit, row.thoughts_before = wk.benefit, wk.thoughts_before
    local a = gate_a(p)
    row.gate2 = a and (a.built and (a.closed and 'shut' or 'open') or 'planned') or nil
    row.flowing, row.gate_b_held = fall_wet(p), wk.gate_b_held and true or nil
    local S = dfhack[MIST_KEY]
    if type(S) == 'table' then row.watch_error = S.error end
    if wk.stage == 'digging' then
        local rest = still_undug(p.dig)
        row.dig_left, row.phase, row.dig_again = #rest, p.phases[wk.phase].name, #order_lost(rest) > 0 or nil
    end
    -- done and let run, but not running yet: the steps that open it are still to be asked for
    row.restarting = wk.stage == 'done' and not wk.shut and not wk.gate_test and wk.run ~= 'B' or nil
    if wk.stage == 'building' then
        local l = {}
        for _, q in ipairs({{p.grate, 'GrateWall'}, {p.gate2, 'Floodgate'}, {p.lever2, 'Trap'}, {p.gate, 'Floodgate'}, {p.lever, 'Trap'}}) do
            local bb = building(q[1].x, q[1].y, q[1].z, q[2])
            if not (bb and bb.built) then table.insert(l, q[2] == 'Trap' and 'Lever' or q[2]) end
        end
        row.build_wait = #l > 0 and l or nil
        local waiting = false           -- a piece placed and not built: nothing to ask until it is
        for _, q in ipairs({{p.grate, 'GrateWall'}, {p.gate2, 'Floodgate'}, {p.lever2, 'Trap'}, {p.gate, 'Floodgate'}, {p.lever, 'Trap'}}) do
            local bb = building(q[1].x, q[1].y, q[1].z, q[2])
            if bb and not bb.built then waiting = true end
        end
        row.build_left = waiting and #l or 0
        pcall(function() row.grates_free, row.grates_reserved = reqscript('ai-builder').count_items('GRATE') end)
    end
end
