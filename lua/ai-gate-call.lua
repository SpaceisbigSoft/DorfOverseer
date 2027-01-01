-- ai-gate-call (0.109): those shut out called to the gate that would open for them.
--
-- The bench's Cyclops (23 Dec, scn-20261223230135-a2de): the gate shut on it 26 tiles off with a
-- planter 9 tiles out. A day later it was 65 tiles away and the gate ready to open briefly for
-- whoever stood at it, but nobody did: the alarm's shelter had a patch round where she stood
-- (ai-society cover_cut_off, "free to roam"), so she stayed out there and was killed the day after.
--
-- While ai-feat-gates' waiter answers "nobody at the gate" (the beast is far enough: its own
-- judgement, judge()) or the beast is nearly far enough (EARLY), the patch of those shut out is the open ground at that gate alone. The
-- waiter opens it as before once one stands there. The beast near again, or the wait over: they
-- have the patch where they stand back. Nothing here opens a gate.
--
--   step(G, e, r)       the waiter's answer r for entrance e
--   patch(b, id, g)     the gate's ground drawn into the shelter b for one called: tiles, or nil (cover_cut_off)
--   has(id)             is this citizen called now? (cover_cut_off draws theirs first)
--   send_home(squads)   the outdoor jobs of these squads' members dropped: an order to the gate
--                       or the shelter was given, and a soldier fishes on (the alarm holds civilians only)
-- Off: gates_call_on.
--@module = true

local U = reqscript('ai-util')

HOLD = 600                  -- ticks a call stands unless renewed (each look, 50 ticks, renews it)
OFF_BRIDGE = 2              -- tiles kept clear of a bridge: it does not move with somebody beside it
EARLY = 0.8                 -- of the distance asked of a great danger: called from here on, to be there when the gate can open
LATE = 2 / 3                -- ...nearer than this: the call is over
REST = 200                  -- ticks before a call ended by a danger is made again
RESTS = RESTS or {}         -- [entrance spot] = the tick from which it may call again
CALLS = CALLS or {}         -- [entrance spot] = {ids = {[id] = true}, tiles = {{x, y, z}}, till}

local function feat() return reqscript('ai-feat-gates') end
local function spot_of(e) return ('%s,%s,%s'):format(tostring(e.x), tostring(e.y), tostring(e.z)) end
local function group_at(x, y, z)
    local p = xyz2pos(x, y, z)
    return dfhack.maps.isValidTilePos(p) and dfhack.maps.getWalkableGroup(p) or 0
end

function on()
    local ok, yes = pcall(function() return feat().SWITCH.call ~= false end)
    return ok and yes
end

-- The alarm's burrow when it is the AI's shelter and the alarm is up, or nil.
local function shelter()
    local S = reqscript('ai-society')
    local b = S.find_burrow(S.SHELTER_NAME)
    if not b or df.global.plotinfo.alerts.civ_alert_idx == 0 then return nil end
    for _, id in ipairs(df.global.plotinfo.alerts.list[1].burrows) do if id == b.id then return b, S end end
    return nil
end

local function near_bridge(e, x, y, z)
    for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(list) do
            local b = g.kind == 'bridge' and df.building.find(g.id)
            if b and math.abs(b.z - z) <= 1 and x >= b.x1 - OFF_BRIDGE and x <= b.x2 + OFF_BRIDGE
                    and y >= b.y1 - OFF_BRIDGE and y <= b.y2 + OFF_BRIDGE then return true end
        end
    end
    return false
end

-- The ground outside e, of walk group g, where one counts as standing at the gate. Before a
-- gatehouse's bridge where it has one: round the hatch alone that ground is the far side of
-- the house's own walls, some 15 tiles' walk from the way in (fort B: hatch x108, bridge x112).
function ground(G, e, g)
    local r, seen, out = feat().PULSE_STEPS or 5, {}, {}
    for _, b in ipairs(feat().fronts(e)) do
        for z = b.z - 1, b.z + 1 do
            for y = b.y1 - r, b.y2 + r do
                for x = b.x1 - r, b.x2 + r do
                    local k = G.key(x, y, z)
                    -- (its front: the bridge nearer than any tile of the entrance itself)
                    local d = math.max(b.x1 - x, x - b.x2, b.y1 - y, y - b.y2, 0)
                    local front = not seen[k] and not G.GATES.inside[k]
                    seen[k] = true
                    for ok in pairs(front and e.outs or {}) do
                        local ox, oy = G.unkey(ok)
                        if math.max(math.abs(ox - x), math.abs(oy - y)) <= d then front = false end
                    end
                    if front and group_at(x, y, z) == g and not near_bridge(e, x, y, z) then
                        table.insert(out, {x = x, y = y, z = z})
                    end
                end
            end
        end
    end
    if #out > 0 then return out end
    seen = {}
    local function round(x0, y0, z0)
        for z = z0 - 1, z0 + 1 do
            for y = y0 - r, y0 + r do
                for x = x0 - r, x0 + r do
                    local k = G.key(x, y, z)
                    if not seen[k] then
                        seen[k] = true
                        if not G.GATES.inside[k] and group_at(x, y, z) == g and not near_bridge(e, x, y, z) then
                            table.insert(out, {x = x, y = y, z = z})
                        end
                    end
                end
            end
        end
    end
    for k in pairs(e.outs or {}) do round(G.unkey(k)) end
    for _, p in ipairs(e.equipment or {}) do
        local x, y = p.x1 or p.x, p.y1 or p.y
        if x and p.z then round(x, y, p.z) end
    end
    return out
end

-- The shelter's tiles of walk group g taken out; never one inside the fort (inside: G.GATES.inside).
local function clear(b, g, inside)
    local drop, key = {}, reqscript('ai-gates').key
    for _, blk in ipairs(dfhack.burrows.listBlocks(b)) do
        for y = 0, 15 do
            for x = 0, 15 do
                if dfhack.burrows.isAssignedBlockTile(b, blk, x, y) then
                    local px, py, pz = blk.map_pos.x + x, blk.map_pos.y + y, blk.map_pos.z
                    if group_at(px, py, pz) == g and not inside[key(px, py, pz)] then table.insert(drop, xyz2pos(px, py, pz)) end
                end
            end
        end
    end
    for _, p in ipairs(drop) do dfhack.burrows.setAssignedTile(b, p, false) end
end

local function live(c)
    local left = c.till - U.abs_tick()
    return left > 0 and left <= HOLD
end

local function put(b, tiles)
    for _, t in ipairs(tiles) do dfhack.burrows.setAssignedTile(b, xyz2pos(t.x, t.y, t.z), true) end
    return #tiles
end

-- The walk group of a call's ground now: DF numbers them anew when the walk map changes (a gate, a dig).
local function group_of(c)
    local t = c.tiles[1]
    return group_at(t.x, t.y, t.z)
end

function patch(b, id, g)
    for _, c in pairs(CALLS) do if c.ids[id] and group_of(c) == g and live(c) then return put(b, c.tiles) end end
    return nil
end

function has(id)
    for _, c in pairs(CALLS) do if c.ids[id] and live(c) then return true end end
    return false
end

-- The call over: a patch where each stands again.
function release(spot)
    local c = CALLS[spot]
    if not c then return false end
    CALLS[spot] = nil
    -- Its own tiles, not its walk group's: the gate open, that group is the fort's too, and the whole
    -- shelter went with it. With the alarm over as well: the next one may use the shelter as last drawn.
    local up, S = shelter()
    S = S or reqscript('ai-society')
    local b = up or S.find_burrow(S.SHELTER_NAME)
    if b then
        for _, t in ipairs(c.tiles) do dfhack.burrows.setAssignedTile(b, xyz2pos(t.x, t.y, t.z), false) end
        for _, o in pairs(CALLS) do if live(o) then put(b, o.tiles) end end
        if up then S.cover_cut_off(b) end
    end
    return true
end

local function call(G, e)
    local b, S = shelter()
    if not b then return 0 end
    local wait = (RESTS[spot_of(e)] or 0) - U.abs_tick()
    if wait > 0 and wait <= REST then return 0 end
    local st = G.stranded_citizens() or {}
    local rows, fort = st.list or {}, st.interior and st.interior.group
    -- (levels counted: distance_to looks three up and down, so one on a hillside was farther than any enemy)
    local function far(pos) return feat().reach_distance(G, e, pos) or math.huge end
    local vis = G.visible_dangers()
    local spot, ids, g, n = spot_of(e), {}, nil, 0
    for _, r in ipairs(rows) do
        -- (nearer the gate than any enemy is, so on the way he does not walk into it; one walk group a call)
        local mine = r.entrance and r.entrance.id == e.id and r.by_ai and not r.in_cavern and (r.group or 0) > 0
            and (g == nil or r.group == g) and r.group ~= fort      -- (a gate still on its way shut: one group yet)
        if mine then
            local d = far(r)
            for _, v in ipairs(vis) do if not v.sealed and far(v.pos) <= d then mine = false end end
        end
        if mine then ids[r.id], g, n = true, r.group, n + 1 end
    end
    if n == 0 then release(spot) return 0 end
    local was = CALLS[spot]
    local same = was and group_of(was) == g
    for id in pairs(ids) do if not (was and was.ids[id]) then same = false end end
    if same and live(was) then
        was.till = U.abs_tick() + HOLD
        put(b, was.tiles)                 -- (a shelter drawn for an opening that is over had none of it)
        return n
    end
    local tiles = ground(G, e, g)
    if #tiles == 0 then release(spot) return 0 end
    if was then release(spot) end         -- (those of another walk group: their own patch back)
    CALLS[spot] = {ids = ids, tiles = tiles, till = U.abs_tick() + HOLD}
    clear(b, g, G.GATES.inside)
    put(b, tiles)
    S.cover_cut_off(b)                  -- (another walk group's patch stands; one not called has the gate's too)
    feat().note('call', ('%d citizen(s) shut outside called to the gate at %s: it opens briefly once one stands there')
        :format(n, spot), {spot = spot, n = n})
    return n
end

function step(G, e, r)
    if not on() then return release(spot_of(e)) end
    if r.nobody_at_gate then return call(G, e) end
    if r.ok then return end                                   -- (opened for who came: they walk in)
    local far = r.great and r.great_needs and r.great / r.great_needs
    if not (r.unknown or r.nearest) and far and far >= EARLY then return call(G, e) end
    -- the beast nearer than two thirds of the distance asked of it, or an enemy at the gate
    if (r.unknown or r.nearest or far and far < LATE) and release(spot_of(e)) then
        RESTS[spot_of(e)] = U.abs_tick() + REST
    elseif not (r.unknown or r.nearest) and far and far >= LATE then
        local c = CALLS[spot_of(e)]                             -- (between the two: the call stands as it is)
        if c and live(c) then c.till = U.abs_tick() + HOLD end
    end
end

-- Calls whose wait has ended, let go.
function sweep(waits)
    for spot in pairs(CALLS) do if not waits[spot] then release(spot) end end
end

-- Jobs a soldier is left at (ai-feat-arrivals KEEP_JOBS).
local KEEP = {'Rest', 'Sleep', 'Wounded', 'Patient', 'Water', 'Food', 'Strange', 'Lever', 'Drink', 'Eat'}

-- His outdoor job dropped: was there one?
function drop_out(G, u)
    if not G.GATES.inside or G.GATES.inside[G.key(u.pos.x, u.pos.y, u.pos.z)] then return false end
    local job = u.job.current_job
    if not job or u.mood >= 0 then return false end
    local name = tostring(df.job_type[job.job_type])
    for _, k in ipairs(KEEP) do if name:find(k, 1, true) then return false end end
    return U.drop_job(u, true) and true or false      -- (0.109.1: a surgeon stays at his patient)
end

function send_home(squads)
    local n = 0
    local G = reqscript('ai-gates')
    local want = {}
    for _, id in ipairs(squads) do want[id] = true end
    for _, u in ipairs(on() and dfhack.units.getCitizens(false) or {}) do
        pcall(function() if want[u.military.squad_id] and not U.fetching_gear(u) and drop_out(G, u) then n = n + 1 end end)
    end
    pcall(function() reqscript('ai-past-beast').start() end)      -- (0.109 canfight) no unarmed one past a beast
    return n
end

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-gate-call'] = function(sc) if sc == SC_MAP_UNLOADED then CALLS, RESTS = {}, {} end end
end
