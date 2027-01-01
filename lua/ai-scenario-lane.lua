--@module = true
-- A marked copy's main gate, open as far as a raised bridge.
-- Keep the army's orders its own so the place it chooses is evidence.

BEAT, DAY, SLOW = 25, 1200, 100
SETUP, TRIAL, LIMIT = 4 * DAY, 4 * DAY, 28 * DAY
ARMY_MIN, ARMY_MAX, POCKET_MAX = 30, 40, 256

GAME = GAME or {}

local function try(f, ...)
    local ok, a, b = pcall(f, ...)
    if ok then return a, b end
end

local function reject(why) return {ok = false, rejected = true, error = why} end
local function key(p) return ('%d,%d,%d'):format(p.x, p.y, p.z) end
local function pos(p) return {x = p.x, y = p.y, z = p.z} end
local function dist(a, b)
    return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y), math.abs(a.z - b.z))
end

function GAME.now() return reqscript('ai-util').abs_tick() end

function GAME.copy()
    if dfhack.isMapLoaded() then return dfhack.getSavePath() end
end

function GAME.siege() return reqscript('ai-scenario-siege').facts() end

local function center(b) return {x = b.centerx, y = b.centery, z = b.z} end

-- (0.120) Read one entrance before deciding which can serve.
local function serves(G, a, e)
    local fixed = #(e.outer or {}) > 0
    local outer = fixed and e.outer or e.equipment
    if e.sealed == false or not outer or #outer ~= 1 then return nil, 'the main gate needs one outer piece' end
    local inner = fixed and #(e.equipment or {}) == 1 and e.equipment[1] or nil
    if fixed and (not inner or inner.kind ~= 'bridge') then
        return nil, 'the existing gatehouse does not end at one drawbridge'
    end
    local g = outer[1]
    local b = df.building.find(g.id)
    if not b then return nil, 'the outer piece is gone' end
    local native = not fixed and not a.hold_outer and g.kind ~= 'bridge' and not g.well_shaft and G.ai_piece(e, g)
    if not native and g.kind == 'bridge' and not g.drive_lever then
        return nil, 'the outer drawbridge has no mapped lever'
    end
    return {G = G, main = e, outer = g, front = center(b), inner = inner, at = key(e),
            mode = fixed and 'gatehouse' or native and 'siegeway' or 'held line'}
end

function GAME.plan(T, a)
    local G = T.gates()
    if not (G and G.GATES and G.GATES.scanned) then return nil, 'the entrances are not mapped yet' end
    local unclear = 'the main gate is unclear (at takes its x,y,z)'
    local depot
    if not a.at then
        local dep = T.depot_built()
        if not dep then return nil, 'no trade depot stands: ' .. unclear end
        depot = center(dep)
    end
    local ways = {}
    for _, e in ipairs(G.GATES.entrances or {}) do
        if e.kind == 'surface' and e.x then
            if a.at then
                if key(e) == a.at then return serves(G, a, e) end
            else
                ways[#ways + 1] = {entrance = e, distance = dist(e, depot)}
            end
        end
    end
    table.sort(ways, function(l, r)
        if l.distance == r.distance then return l.entrance.id < r.entrance.id end
        return l.distance < r.distance
    end)
    local first
    for _, way in ipairs(ways) do
        local p, why = serves(G, a, way.entrance)
        if p then return p end
        first = first or why
    end
    if #ways > 1 then return nil, first .. (' (%d ways in tried)'):format(#ways) end
    return nil, first or unclear
end

-- A moving bridge has not yet made the test's opening or closing.
function GAME.piece(G, g)
    local b = df.building.find(g.id)
    if not b then return nil end
    if g.kind == 'bridge' then
        local f = b.gate_flags
        if f.raising or f.lowering or b:getBuildStage() < b:getMaxBuildStage() then return nil end
        return f.raised
    end
    return G.piece_shut(g, b)
end

local function layer(G, pieces)
    if not pieces or #pieces == 0 then return 0 end
    for _, g in ipairs(pieces) do
        if GAME.piece(G, g) ~= true then return 0 end
    end
    return 1
end

function GAME.other_gates(p)
    local rows, found = {}, false
    if not p.G.GATES.scanned then return nil, 'the entrances are being mapped again' end
    for _, e in ipairs(p.G.GATES.entrances or {}) do
        if e.id == p.main.id then
            found = true
        else
            local n = layer(p.G, e.equipment) + layer(p.G, e.outer)
            if n == 0 or e.sealed == false then return nil, ('entrance %s reads open'):format(e.id) end
            if e.kind ~= 'cavern' then rows[#rows + 1] = {id = e.id, at = pos(e), layers = n} end
        end
    end
    if not found then return nil, 'the main gate is gone from the map' end
    return rows
end

function GAME.close(p)
    local G, was = p.G, p.G.GATES.pull_now
    G.GATES.pull_now = true
    local ok, why = pcall(function()
        for _, e in ipairs(G.GATES.entrances or {}) do G.set_entrance(e, true) end
        G.gates_persist()
    end)
    G.GATES.pull_now = was
    if not ok then error(why) end
end

function GAME.open(p)
    local b = df.building.find(p.outer.id)
    if not b then error('the outer piece is gone') end
    if p.outer.kind == 'bridge' then p.G.pull_instant(p.outer.drive_lever)
    else reqscript('ai-siege-way').GAME.set({g = p.outer, b = b}, false) end
end

local function confined(u, kept)
    return u.flags1.caged or u.flags1.chained or (kept and kept[u.id])
end

local function fields(t, k)
    assert(type(t) == 'table')
    local v = t[k]
    if v == nil then return {} end
    assert(type(v) == 'table')
    return v
end

-- Read the ledgers without the live features' empty defaults for failed reads.
local function read_ledger(U, k, read)
    if U.site_held(k) then
        -- A held write replaces the saved record. Read that exact entry without falling back to disk.
        local held = type(U.SITE_HELD) == 'table' and U.SITE_HELD[k]
        assert(type(held) == 'table')
        return read(held)
    end
    local raw = dfhack.persistent.getSiteDataString(k)
    if raw ~= nil then
        local d = require('json').decode(raw)
        assert(type(d) == 'table')
        read(d)
    end
end

local function confinement()
    local U, W = reqscript('ai-util'), reqscript('ai-feat-weres')
    local K, H = reqscript('ai-killers'), reqscript('ai-threats')
    local kept = {}
    read_ledger(U, W.STATE_KEY, function(d)
        for uid, r in pairs(fields(d, 'inside')) do
            kept[assert(tonumber(uid))] = true
            for _, id in pairs(fields(r, 'babies')) do kept[assert(tonumber(id))] = true end
        end
    end)
    read_ledger(U, K.SITE_KEY, function(d)
        for uid in pairs(fields(d, 'cells')) do kept[assert(tonumber(uid))] = true end
        for uid, r in pairs(fields(d, 'seen')) do
            assert(type(r) == 'table')
            if (r.confidence == 'strong' or r.confidence == 'certain') and not r.exempt then
                kept[assert(tonumber(uid))] = true
            end
        end
    end)
    read_ledger(U, H.STATE_KEY, function(d)
        for uid, c in pairs(fields(d, 'cells')) do
            assert(type(c) == 'table')
            if c.locked then
                local id = assert(tonumber(uid))
                local u = df.unit.find(id)
                if not u or try(H.cell_has, c, u) ~= false then kept[id] = true end
            end
        end
    end)
    return kept
end

local function gate_outside(G, p)
    if not G.GATES.scanned or type(G.GATES.inside) ~= 'table' then return nil end
    if not dfhack.maps.isValidTilePos(p.x, p.y, p.z) then return nil end
    local k = G.key(p.x, p.y, p.z)
    for _, e in ipairs(G.GATES.entrances or {}) do
        if e.porch and e.porch[k] then return true end
    end
    return not G.GATES.inside[k]
end

local function unplaced_reason(unplaced, home, kept)
    local citizens, eligible = try(dfhack.units.getCitizens, true), {}
    for _, u in ipairs(citizens or {}) do eligible[u.id] = true end
    local blocked, waiting, cannot_fetch = {}, {}, false
    local sample_limit = 4
    for _, row in ipairs(unplaced) do
        local u, g = row.unit, row.group
        local readable = g and g > 0 and row.outside ~= nil and row.tile_read
        local reason, hard
        if confined(u, kept) then
            reason, hard = 'confined', readable
        elseif not g or g <= 0 then
            reason = 'no walk area read'
        elseif row.outside == nil or not row.tile_read then
            reason = 'no tile or gate side read'
        elseif citizens and not eligible[u.id] then
            reason, hard = 'outside the citizen fetch list', g ~= home
        elseif row.outside then
            reason = 'outside the mapped gates'
        else
            reason = 'outside the home walk area'
        end
        local list = hard and blocked or waiting
        if hard then cannot_fetch = true end
        if #list < sample_limit then list[#list + 1] = ('unit %d at %s (%s)'):format(u.id, key(u.pos), reason) end
    end
    local shown = {}
    for _, list in ipairs({blocked, waiting}) do
        for _, detail in ipairs(list) do
            if #shown >= sample_limit then break end
            shown[#shown + 1] = detail
        end
    end
    local extra = #unplaced - #shown
    if extra > 0 then shown[#shown + 1] = ('%d more'):format(extra) end
    return table.concat(shown, ', '), cannot_fetch
end

local function resident_list()
    -- The same roster as ai-defence-works.everyone, with IDs kept for the stage report.
    local residents = reqscript('ai-util').citizens(false)
    if type(residents) ~= 'table' or #residents == 0 then return nil end
    local size, count = #residents, 0
    for i, u in pairs(residents) do
        if math.type(i) ~= 'integer' or i < 1 or i > size then return nil end
        local q, flags = u.pos, u.flags1
        if math.type(u.id) ~= 'integer' or not q or (type(flags) ~= 'table' and type(flags) ~= 'userdata') then return nil end
        if math.type(q.x) ~= 'integer' or math.type(q.y) ~= 'integer' or math.type(q.z) ~= 'integer' then return nil end
        count = count + 1
    end
    if count == size then return residents end
end

function GAME.people(T, p)
    local G = p.G
    if not G.GATES.scanned or type(G.GATES.inside) ~= 'table' then return nil, nil, 'the gate map could not be read' end
    local home = T.interior_group()
    if not home or home <= 0 then return nil, nil, 'the fort\'s own walk area could not be read' end
    local residents = try(resident_list)
    if not residents then return nil, nil, 'the resident list could not be read' end
    local people, unplaced = {}, {}
    for _, u in ipairs(residents) do
        local g, outside = T.group(u.pos), gate_outside(G, u.pos)
        if g == home and outside == false then
            people[#people + 1] = pos(u.pos)
        else
            unplaced[#unplaced + 1] = {unit = u, group = g, outside = outside, tile_read = T.outside(u.pos) ~= nil}
        end
    end
    if #unplaced == 0 then return people, home end
    local kept = try(confinement)
    local detail, blocked = unplaced_reason(unplaced, home, kept)
    if not kept then detail = detail .. '. Confinement could not be read' end
    return nil, nil, detail, blocked and kept ~= nil, kept
end

function GAME.fetch(T, p, kept)
    local home = T.interior_group()
    local function source(u)
        if confined(u, kept) then return false end
        local g, outside = T.group(u.pos), gate_outside(p.G, u.pos)
        if not g or g <= 0 or outside == nil or T.outside(u.pos) == nil then return false end
        return outside or g ~= home
    end
    local function destination_outside(q)
        local outside = T.outside(q)
        if outside == false then return gate_outside(p.G, q) end
        return outside
    end
    local safe = setmetatable({kept_now = function() return kept end, outside = destination_outside}, {__index = T})
    return reqscript('ai-scenario-prey').fetch_in(safe, true, source)
end

-- Take the AI's own line and its pocket, including when the bench hurries it.
function GAME.line(p, T)
    local D = reqscript('ai-defence-works')
    for id, w in pairs(D.GAME.load().works or {}) do
        local e = w.kind == 'line' and D.GAME.entrance(w.spot)
        if e and e.id == p.main.id and w.linked_seen then
            local at = w.site.bridge
            local b = dfhack.buildings.findAtTile(xyz2pos(at.x, at.y, at.z))
            if b and df.building_type[b:getType()] == 'Bridge' then
                local lane, n = {}, 0
                for _, k in ipairs(w.site.pocket or {}) do
                    local x, y, z = k:match('^(-?%d+),(-?%d+),(-?%d+)$')
                    if not x or tonumber(z) ~= p.front.z then return nil, 'the second line has no level pocket' end
                    lane[k], n = {x = tonumber(x), y = tonumber(y), z = tonumber(z)}, n + 1
                end
                if n == 0 or n > POCKET_MAX or at.z ~= p.front.z then
                    return nil, 'the second line has no small level pocket'
                end
                return {id = b.id, kind = 'bridge', at = pos(at), work = id}, lane
            end
        end
    end
    local r = D.step('line', p.at, {}, false)
    local h = reqscript('ai-scenario-hurry').stage({what = 'line'}, false, T)
    return nil, r.error or (not h.ok and h.error) or 'waiting for the linked second line'
end

local SIDES = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}

-- With both pieces shut, the pocket must be a small, separate patch of floor.
function GAME.pocket(p, T, home)
    local b = df.building.find(p.inner.id)
    if not b then return nil, 'the inner drawbridge is gone' end
    local a, c = p.front, center(b)
    local dx, dy = c.x - a.x, c.y - a.y
    local span = math.abs(dx) + math.abs(dy)
    if a.z ~= c.z or (dx ~= 0 and dy ~= 0) or span < 2 or span > 40 then
        return nil, 'the gatehouse has no straight level pocket'
    end
    local sx, sy = dx // span, dy // span
    local seed = {x = a.x + sx * (span // 2), y = a.y + sy * (span // 2), z = a.z}
    local g = T.group(seed)
    if not g or g <= 0 or g == home then return nil, 'the closed pocket is not separate from home' end
    local lane, todo, i = {[key(seed)] = seed}, {seed}, 1
    local near_outer, near_inner = false, false
    while todo[i] do
        local tile = todo[i]
        near_outer = near_outer or dist(tile, a) == 1
        near_inner = near_inner or dist(tile, c) == 1
        for _, d in ipairs(SIDES) do
            local q = {x = tile.x + d[1], y = tile.y + d[2], z = tile.z}
            local k = key(q)
            if not lane[k] and T.group(q) == g then
                lane[k], todo[#todo + 1] = q, q
                if #todo > POCKET_MAX then return nil, 'the closed pocket joins other ground' end
            end
        end
        i = i + 1
    end
    if not near_outer or not near_inner then return nil, 'the pocket does not meet both pieces' end
    local probe = {x = a.x - sx, y = a.y - sy, z = a.z}
    local outside = T.group(probe)
    if not outside or outside <= 0 or outside == g or outside == home or T.outside(probe) ~= true then
        return nil, 'the outer approach is not separate while shut'
    end
    return {id = b.id, kind = 'bridge', at = c}, lane, probe
end

function GAME.area(run, home)
    local T, p = run.T, run.plan
    if GAME.piece(p.G, run.bridge) ~= true or GAME.piece(p.G, p.outer) ~= false then return nil end
    local group
    for _, tile in pairs(run.lane) do
        local g = T.group(tile)
        if not g or g == home or (g > 0 and group and g ~= group) then return nil end
        if g > 0 then group = g end
    end
    if not group then return nil end
    if not run.probe then
        for r = 1, 4 do
            for dx = -r, r do
                for dy = -r, r, math.abs(dx) == r and 1 or 2 * r do
                    local q = {x = p.front.x + dx, y = p.front.y + dy, z = p.front.z}
                    if not run.lane[key(q)] and T.group(q) == group and T.outside(q) == true then
                        run.probe = q
                        break
                    end
                end
                if run.probe then break end
            end
            if run.probe then break end
        end
    end
    if run.probe and T.group(run.probe) == group then return group end
end

-- This is the mapped gate comparison. The game's own plans are recorded apart.
local function routes(run, other, people, origin, weight)
    local function to_people(p)
        local d = math.huge
        for _, c in ipairs(people) do d = math.min(d, dist(p, c)) end
        return d
    end
    local front, inner = run.plan.front, run.bridge.at
    local cost = dist(origin, front) + dist(front, inner) + weight + to_people(inner)
    local out = {lane = cost, others = {}}
    for _, r in ipairs(other) do
        local n = dist(origin, r.at) + r.layers * weight + to_people(r.at)
        out.others[#out.others + 1] = {id = r.id, cost = n, layers = r.layers}
        if n <= cost then out.competitor = r.id end
    end
    return out
end

-- The hold belongs to this copy and expires if the looks stop.
function GAME.hold(run)
    local G = run.plan.G
    local M, W = reqscript('ai-military'), reqscript('ai-siege-way')
    local old_gates, old_orders, old_line = G.lure_holds, M.orders, W.step
    local function live()
        local t = try(GAME.now)
        return run.scenes.S == run and not run.done and try(GAME.copy) == run.copy
            and t and t >= run.clock and t - run.clock <= 3 * BEAT
    end
    local function gates()
        local old = old_gates()
        if not live() then return old end
        local keep = {}
        for id, v in pairs(old) do keep[id] = v end
        for _, e in ipairs(G.GATES.entrances or {}) do
            if e.id ~= run.plan.main.id or run.plan.mode ~= 'siegeway' then
                for id in pairs(G.entrance_gate_ids(e)) do keep[id] = true end
            end
        end
        return keep
    end
    local function orders(id, kill, clear, stay_at)
        if live() and not clear and #(kill or {}) > 0 then
            return reject('the lane bench holds the squads inside')
        end
        return old_orders(id, kill, clear, stay_at)
    end
    local function line(id, w, br, works, D, all)
        if live() and run.keep_bridge and id == run.bridge.work and br and br.built then return true end
        return old_line(id, w, br, works, D, all)
    end
    G.lure_holds, M.orders = gates, orders
    if run.plan.mode == 'held line' then W.step = line end
    return function()
        if G.lure_holds == gates then G.lure_holds = old_gates end
        if M.orders == orders then M.orders = old_orders end
        if W.step == line then W.step = old_line end
    end
end

local function unit_row(u, listed, t)
    local dead = dfhack.units.isDead(u)
    local on_map = dfhack.maps.isValidTilePos(u.pos.x, u.pos.y, u.pos.z)
    local r = {id = u.id, at = on_map and pos(u.pos) or nil, dead = dead,
               free = listed and on_map and not dead and dfhack.units.isActive(u)
                   and not u.flags1.caged and not u.flags1.chained}
    if dead then
        r.tick = try(function()
            local inc = df.incident.find(u.counters.death_id)
            return inc and inc.event_year * 403200 + inc.event_time
        end)
        if r.tick and (r.tick < 0 or r.tick > t) then r.tick = nil end
    end
    return r
end

function GAME.invaders(run, siege, t)
    local eligible, civs, rows, listed = {}, {}, {}, {}
    for _, tr in ipairs(siege.tried or {}) do civs[tr.id] = true end
    for _, v in ipairs(df.global.plotinfo.invasions.list) do
        if v.id >= siege.first_id and civs[v.civ_id] and v.flags.siege then eligible[v.id] = v end
    end
    for _, u in ipairs(df.global.world.units.active) do
        local id = u.invasion_id
        if run.known[u.id] or run.attack == id or eligible[id] then
            if run.attack and id ~= run.attack and eligible[id] then return nil, 'a second DF army came' end
            run.attack = run.attack or id
            listed[u.id] = true
            if not run.dead[u.id] then rows[#rows + 1] = unit_row(u, true, t) end
        end
    end
    for id in pairs(run.known) do
        if not listed[id] and not run.dead[id] then
            local u = df.unit.find(id)
            if u and dfhack.units.isDead(u) then rows[#rows + 1] = unit_row(u, false, t) end
        end
    end
    local v = run.attack and eligible[run.attack]
    return rows, nil, v and v.flags.want_parley == true
end

local function finish(run, s, why)
    run.done, s.done, s.invalid = true, true, why
    if run.unmake then run.unmake() end
end

local function pull(run, t)
    if run.pulled then return end
    if GAME.piece(run.plan.G, run.plan.outer) == true then
        run.pulled = t
        GAME.open(run.plan)
    end
end

local function prepare(run, s, t)
    local p = run.plan
    if t - run.start >= SETUP then return finish(run, s, s.why or 'the lane could not be staged') end
    local people, home, detail, blocked, kept = GAME.people(run.T, p)
    local no
    -- The fast void is for setup that has made no live calls.
    if not people and not blocked and kept and run.closed == nil then
        local n
        run.setup_started = true
        n, no = try(GAME.fetch, run.T, p, kept)
        if n then s.fetched = (s.fetched or 0) + n end
        people, home, detail, blocked = GAME.people(run.T, p)
    end
    if not people then
        s.why = 'everybody must be inside before the gates are held' .. (detail and ': ' .. detail or '')
        if no then s.why = s.why .. (detail and '. ' or ': ') .. no end
        if blocked and not run.setup_started then finish(run, s, s.why) end
        return
    end
    if not p.inner and not run.bridge then
        if run.build_at and t - run.build_at < SLOW then return end
        run.build_at = t
        run.setup_started = true
        local bridge, lane = GAME.line(p, run.T)
        if not bridge then s.why = lane return end
        run.bridge, run.lane = bridge, lane
    end
    if not run.closed then
        run.setup_started = true
        GAME.close(p)
        run.closed, run.unmake = t, GAME.hold(run)
        return
    end
    local other, why = GAME.other_gates(p)
    if not other then s.why = why return end
    if not run.pulled and GAME.piece(p.G, p.outer) ~= true then s.why = 'the outer gate did not shut' return end
    if p.inner then
        if not run.bridge then
            if GAME.piece(p.G, p.inner) ~= true then s.why = 'the inner bridge did not rise' return end
            if t - run.closed < SLOW then return end
            local bridge, lane, probe = GAME.pocket(p, run.T, home)
            if not bridge then s.why = lane return end
            run.bridge, run.lane, run.probe = bridge, lane, probe
        end
        pull(run, t)
        if not GAME.area(run, home) then s.why = 'the gatehouse is not open as far as its raised bridge' return end
    end
    if try(run.mark) ~= run.mark_id then return finish(run, s, 'the copy mark changed before the army was asked for') end
    local r = run.invite(run.args, false)
    if not r.ok then return finish(run, s, r.error or 'the army could not be asked for') end
    local siege = GAME.siege()
    local weight = r.was and r.was.dig and r.was.dig.break_
    if not siege or type(siege.first_id) ~= 'number' or type(weight) ~= 'number' or weight <= 0 then
        return finish(run, s, 'the siege or its break cost could not be read')
    end
    run.first_id, run.weight = siege.first_id, weight
    s.asked_at, s.why, s.bridge = t, nil, run.bridge.at
end

local function locate(run, rows, s, t, home)
    local free = {}
    for _, u in ipairs(rows) do
        if not run.known[u.id] then
            run.known[u.id], s.size = true, s.size + 1
            s.arrived = s.arrived or t
        end
        if u.dead and not run.dead[u.id] then
            local at = u.at or run.last_pos[u.id]
            local lane = at and run.lane[key(at)] ~= nil or false
            local tick = u.tick and u.tick >= s.asked_at and u.tick or t
            run.dead[u.id] = true
            s.deaths[#s.deaths + 1] = {id = u.id, tick = tick, seen_at = t, at = at, lane = lane,
                                      sampled_tick = tick ~= u.tick or nil, last_tile = not u.at or nil}
            if lane and u.at then s.lane_dead = s.lane_dead + 1 end
        elseif u.free then
            free[#free + 1] = u
            u.group = run.T.group(u.at)
            if not u.group then error('an invader walk area could not be read') end
            if home and u.group == home then s.reached = u.id end
            s.origin = s.origin or u.at
        end
        if u.at then run.last_pos[u.id] = u.at end
    end
    return free
end

local function measure(run, s, free, t, area, parley)
    local n, near, else_, still, outside, approach, entry = 0, 0, 0, 0, 0, 0, false
    local inside, standing = {}, {}
    for _, u in ipairs(free) do
        local k = key(u.at)
        local lane = run.lane[k] ~= nil
        if area and u.group == area then approach = approach + 1 end
        if lane then
            n, inside[u.id] = n + 1, true
            if area and not run.inside[u.id] and run.from_out[u.id] then
                entry = true
                s.first_at, s.last_entry = s.first_at or t, t
                if not run.entered[u.id] then run.entered[u.id], s.entered = true, s.entered + 1 end
            end
        else
            run.from_out[u.id] = true
            if area and u.group == area then
                outside = outside + 1
                if dist(u.at, run.plan.front) <= 15 then near = near + 1 else else_ = else_ + 1 end
            else
                else_ = else_ + 1
            end
            if run.inside[u.id] and area then s.first_exit = s.first_exit or t end
            local was = run.standing[u.id]
            standing[u.id] = {key = k, since = was and was.key == k and was.since or t}
            if t - standing[u.id].since >= DAY then still = still + 1 end
        end
    end
    run.inside, run.standing = inside, standing
    local valid = area ~= nil and approach > 0 and not parley
    if valid then
        s.peak = math.max(s.peak, n)
        if run.valid then s.open_ticks = s.open_ticks + t - run.sample_at end
    end
    run.valid, run.sample_at = valid, t
    if entry then
        if s.stopped then s.stopped.resumed = t end
        s.stopped, run.quiet = nil, nil
    end
    if valid and outside > 0 and s.first_at then
        run.quiet = run.quiet or {from = t, dead = s.lane_dead}
        if not s.stopped and t - run.quiet.from >= DAY then
            s.stopped = {from = run.quiet.from, at = t, dead = run.quiet.dead, dead_at_end = s.lane_dead}
            s.lulls[#s.lulls + 1] = s.stopped
        end
    else
        run.quiet = nil
    end
    if still > 0 then s.stood_off_at = s.stood_off_at or t end
    local last = s.samples[#s.samples] or {}
    if last.lane ~= n or last.near ~= near or last.elsewhere ~= else_ or last.still ~= still
            or last.open ~= (area ~= nil) or last.parley ~= parley then
        s.samples[#s.samples + 1] = {tick = t, lane = n, near = near, elsewhere = else_, still = still,
                                     open = area ~= nil, parley = parley}
    end
    s.looked = t
    if valid then s.opened_at = s.opened_at or t end
end

local function look(run, s)
    local t = GAME.now()
    if GAME.copy() ~= run.copy then return finish(run, s, 'the copy changed') end
    if try(run.mark) ~= run.mark_id then return finish(run, s, 'the copy mark changed') end
    run.clock = t
    if not run.first_id then return prepare(run, s, t) end
    local siege = GAME.siege()
    if not siege or siege.first_id ~= run.first_id then return finish(run, s, 'the siege record changed') end
    s.meets, s.cuts = siege.meets, siege.cuts
    local rows, why, parley = GAME.invaders(run, siege, t)
    if not rows then return finish(run, s, why) end
    local people, home, detail = GAME.people(run.T, run.plan)
    local free = locate(run, rows, s, t, home)
    local area
    if #free > 0 then
        local p = run.plan
        if not people or s.reached then
            local reason = 'one of ours was outside, reachable, or could not be placed inside'
            return finish(run, s, reason .. (detail and ': ' .. detail or ''))
        end
        local other, no = GAME.other_gates(p)
        if not other then return finish(run, s, no) end
        if p.mode == 'held line' and GAME.piece(p.G, run.bridge) == true then
            run.keep_bridge = true
            pull(run, t)
        end
        area = GAME.area(run, home)
        if s.opened_at and not area then return finish(run, s, 'the lane no longer ends at a raised bridge with its outer gate open') end
        if area and not s.routes and not parley then
            s.routes = routes(run, other, people, s.origin, run.weight)
            if s.routes.competitor then return finish(run, s, 'another mapped gate is as cheap or cheaper') end
        end
        if not area then s.why = reqscript('ai-siege-way').WHY or 'the lane did not stand open to the raised bridge'
        else s.why = parley and 'the army was waiting for a parley' or nil end
    end
    if s.arrived then measure(run, s, free, t, area, parley == true) end
    if siege.state == 'no_army' or siege.state == 'over' or t - run.start >= LIMIT
            or s.opened_at and t - s.opened_at >= TRIAL then finish(run, s) end
end

function stage(a, dry, T, invite, mark)
    if a.at ~= nil and (type(a.at) ~= 'string' or not a.at:match('^%-?%d+,%-?%d+,%-?%d+$')) then
        return reject('open_lane: at is x,y,z')
    end
    if a.hold_outer ~= nil and type(a.hold_outer) ~= 'boolean' then return reject('open_lane: hold_outer is a switch') end
    local copy, token = try(GAME.copy), try(mark)
    if not copy or not token then return reject('open_lane needs a marked copy') end
    local scenes = reqscript('ai-scenario-scenes')
    if scenes.S and scenes.S.op == 'open_lane' and not scenes.S.done then return reject('a lane is staged already') end
    -- (0.120) Include the error when the gate read throws.
    local read, p, why = pcall(GAME.plan, T, a)
    if not read then return reject('the main gate could not be read: ' .. tostring(p):sub(1, 160)) end
    if not p then return reject(why or 'the main gate could not be read') end
    local args = {way = a.way or 'event', civ = a.civ, min_citizens = a.min_citizens}
    if args.way == 'march' then args.min_size, args.max_size = ARMY_MIN, ARMY_MAX end
    local offered = invite(args, true)
    if not offered.ok then return offered end
    local reply = {ok = true, what = 'open_lane', units = {}, spot = p.front, mode = p.mode, gate = p.at}
    if dry then reply.dry_run = true return reply end
    local s = {mode = p.mode, outer = p.front, size = 0, entered = 0, peak = 0, lane_dead = 0,
               fetched = 0, open_ticks = 0, samples = {}, deaths = {}, lulls = {}}
    local run = scenes.begin_scene('open_lane', s, BEAT, function(r, data)
        local ok, err = pcall(look, r, data)
        if not ok then finish(r, data, 'a lane read failed: ' .. tostring(err):sub(1, 180)) end
    end, T)
    run.scenes, run.plan, run.copy, run.mark, run.mark_id, run.invite, run.args = scenes, p, copy, mark, token, invite, args
    run.known, run.dead, run.last_pos, run.inside, run.from_out, run.entered, run.standing = {}, {}, {}, {}, {}, {}, {}
    return reply
end
