-- ai-rescue-out (0.109.1): a wounded dwarf lying outside may be fetched during the alarm, when no enemy is near.
--
-- The alarm keeps the civilians in the AI's shelter, a burrow; DF gives a dwarf kept in a burrow no job
-- outside it (inferred: DF's Recover wounded has no exception we know of). So while the alarm is up nobody
-- goes for one who lies outside, though the gate stands open and the enemy is far off (B, 24 Dec: 20 or
-- so with the labour). Here the few tiles round him are made part of the shelter, no more: DF's own
-- rescuers then may go. Taken out again once he is up, fetched or dead, or a danger comes near.
--
-- Only with a way in (his walk group is the fort's): no gate is opened. Dangers are asked for near him
-- and near the straight way to the nearest gate. One already sent is not called back (DF gives no way to
-- take a rescue off a dwarf without losing it): hence the wide distances. Run by ai-gear-far's timer.
-- (0.118q) And one who lies inside, but in the strip the shelter leaves out round an open way in (12 tiles, 2 levels):
-- 134249, 22 Moonstone 257: 904 tiles left out by the gates at x133 y127 and x108 y149, and a marksdwarf waited 215 hours,
-- his one job marked first seven times, 25 who may carry, till the alarm was over. The same distances hold for him.
-- Off: gear_rescue_on.
--@module = true

local U = reqscript('ai-util')

NEAR, CLOSE = 40, 25              -- tiles: none this near to begin; it ends when one is nearer than the second
FLY_NEAR, FLY_CLOSE = 70, 50      -- ...a flier's
MOST = 3                          -- wounded at once
STRIP, STRIP_Z = 12, 2            -- what the shelter leaves out round an open way in (ai-society-fill)
-- Site data (the tiles are in the save's burrow, so their record is too): unit id -> {tiles, x, y, z}.
-- A record goes only when every tile of it is out of the shelter again.
KEY = 'ai-overseer/rescue-out'
WATCH = WATCH or {offered = 0, fetched = 0, ended = 0}

local function group_at(x, y, z)
    local p = xyz2pos(x, y, z)
    return dfhack.maps.isValidTilePos(p) and dfhack.maps.getWalkableGroup(p) or 0
end

-- the AI's shelter while it is the alarm's burrow and the alarm is up
local function shelter()
    local S = reqscript('ai-society')
    local b = S.find_burrow(S.SHELTER_NAME)
    local idx = df.global.plotinfo.alerts.civ_alert_idx
    if not b or idx == 0 then return nil end
    for _, id in ipairs(df.global.plotinfo.alerts.list[idx].burrows) do if id == b.id then return b end end
    return nil
end

local function lying(u)
    return u.flags1.on_ground and u.health and u.health.flags.needs_healthcare and not dfhack.units.isDead(u)
end

-- (0.116) on a gate's drawbridge: that counts, within the walls or under ground (the depot's road) as well. The shelter
-- leaves it out, so nobody fetched him, and he held the gate open till the enemy came
local function on_gate_bridge(G, x, y, z)
    for _, e in ipairs(G.GATES.entrances or {}) do
        for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
            for _, g in ipairs(list) do
                if g.kind == 'bridge' and g.x1 and z == g.z and x >= g.x1 and x <= g.x2 and y >= g.y1 and y <= g.y2 then return true end
            end
        end
    end
    return false
end

-- (0.118q) Is this tile out of the AI's shelter while the alarm holds the civilians in it? nil: no such alarm
function left_out(x, y, z)
    local b = shelter()
    if not b then return nil end
    return not dfhack.burrows.isAssignedTile(b, xyz2pos(x, y, z))
end

-- (0.118q) in that strip, with the shelter itself close by: with the civilians kept on far levels nobody is sent up to him
local function in_strip(G, b, x, y, z, group)
    local near = false
    for _, e in ipairs(G.GATES.entrances or {}) do
        if e.kind ~= 'cavern' and e.x and math.abs(e.x - x) <= STRIP and math.abs(e.y - y) <= STRIP
            and math.abs((e.z or z) - z) <= STRIP_Z then near = true end
    end
    if not near then return false end
    for dz = -STRIP_Z - 1, STRIP_Z + 1 do
        for dx = -STRIP - 4, STRIP + 4 do
            for dy = -STRIP - 4 + dx % 2, STRIP + 4, 2 do      -- (0.118u) as a chessboard: a corridor one tile wide is met
                local p = xyz2pos(x + dx, y + dy, z + dz)
                if dfhack.maps.isValidTilePos(p) and dfhack.burrows.isAssignedTile(b, p) and group_at(p.x, p.y, p.z) == group then return true end
            end
        end
    end
    return false
end

-- no danger near him or the way home; begun: he is offered already
local function safe(G, p, begun)
    local gate, best
    for _, e in ipairs(G.GATES.entrances or {}) do
        local d = e.kind ~= 'cavern' and e.x and math.max(math.abs(e.x - p.x), math.abs(e.y - p.y))
        if d and (not best or d < best) then gate, best = e, d end
    end
    if not gate then return false end
    local dangers, unread = G.visible_dangers()
    if (unread or 0) > 0 then return false end
    -- (the birds one by one: `dangers` has them as a flock of three only)
    if reqscript('ai-killer-birds').near(p, (begun and FLY_CLOSE or FLY_NEAR) - 1, gate) then return false end
    for _, d in ipairs(dangers) do
        local ok, flies = pcall(function() return df.unit.find(d.id).enemy.caste_flags.FLIER end)
        local far = (not ok or flies) and (begun and FLY_CLOSE or FLY_NEAR) or (begun and CLOSE or NEAR)
        -- (one shut in the caverns, ai-gates-watch sealed_below, is none up here)
        if not d.sealed and reqscript('ai-past-beast').passes(p, gate, d.pos) < far then return false end
    end
    return true
end

-- A record's tiles out of the shelter, whatever walk group they are in by now; true when none is left in it.
local function take_back(b, r)
    local left = false
    for _, t in ipairs(b and r.tiles or {}) do
        local p = xyz2pos(t.x, t.y, t.z)
        local ok, still = pcall(function()
            dfhack.burrows.setAssignedTile(b, p, false)
            return dfhack.burrows.isAssignedTile(b, p)
        end)
        if not ok or still then left = true end
    end
    return not left
end

-- One pass; returns whether to look again.
function look()
    local G = reqscript('ai-gates')
    local home = G.GATES.inside and G.fort_interior() or nil
    local group = home and home.group
    local out = U.site_get(KEY, {})
    local okh, halt = pcall(function() return reqscript('ai-status').is_halted() end)
    local b = shelter()
    local live = b and group and okh and halt == false and U.site_get('ai-overseer/gear-far-off', {}).rescue ~= true
    if not live then
        -- (after a load too: what an alarm before the save left)
        local S, n = reqscript('ai-society'), 0
        for id, r in pairs(out) do if take_back(b or S.find_burrow(S.SHELTER_NAME), r) then out[id] = nil end n = n + 1 end
        if n > 0 then
            U.site_put(KEY, out)
            if b then pcall(S.cover_cut_off, b) end
        end
        return b ~= nil or next(out) ~= nil
    end
    local n, here, changed = 0, {}, false
    for id in pairs(out) do if df.unit.find(tonumber(id)) then n = n + 1 end end
    for _, u in ipairs(dfhack.units.getCitizens(false)) do
        pcall(function()
            local id = tostring(u.id)
            local r = out[id]
            if not r and n >= MOST or not lying(u) then return end
            local x, y, z = dfhack.units.getPosition(u)
            local spanned = x and on_gate_bridge(G, x, y, z)
            if not x or group_at(x, y, z) ~= group then return end
            local within = G.GATES.inside[G.key(x, y, z)] and not spanned       -- (0.118q: in the strip the shelter leaves out)
            if r and math.max(math.abs(r.x - x), math.abs(r.y - y)) > 1 then return end        -- (carried, or crawled off)
            local des = dfhack.maps.getTileFlags(x, y, z)
            if not des or des.subterranean and not spanned and not within or not safe(G, {x = x, y = y, z = z}, r ~= nil) then return end
            if not r then
                if dfhack.burrows.isAssignedTile(b, xyz2pos(x, y, z)) then return end          -- (in it already)
                if within and not in_strip(G, b, x, y, z, group) then return end
                r = {x = x, y = y, z = z, tiles = {}}
                for dx = -1, 1 do
                    for dy = -1, 1 do
                        if group_at(x + dx, y + dy, z) == group and not dfhack.burrows.isAssignedTile(b, xyz2pos(x + dx, y + dy, z)) then
                            table.insert(r.tiles, {x = x + dx, y = y + dy, z = z})
                        end
                    end
                end
                out[id] = r
                if not U.site_put(KEY, out) then out[id] = nil return end            -- (kept first, drawn after)
                n = n + 1
                WATCH.offered = WATCH.offered + 1
                pcall(function()
                    reqscript('ai-feat-gates').note('rescue_out', ('%s lies wounded %s at x%d y%d z%d, no enemy near: he may be fetched during the alarm')
                        :format(U.name_of(u, dfhack.df2utf), within and 'by an open way in, out of the shelter,' or 'outside', x, y, z), {unit = u.id})
                end)
            end
            for _, t in ipairs(r.tiles) do dfhack.burrows.setAssignedTile(b, xyz2pos(t.x, t.y, t.z), true) end   -- (the shelter drawn again)
            here[id] = true
        end)
    end
    for id, r in pairs(out) do
        if not here[id] and take_back(b, r) then
            local u = df.unit.find(tonumber(id))
            local up = u and not dfhack.units.isDead(u) and not lying(u)
            WATCH[up and 'fetched' or 'ended'] = WATCH[up and 'fetched' or 'ended'] + 1
            out[id], changed = nil, true
        end
    end
    if changed then
        U.site_put(KEY, out)
        -- (one cut off meanwhile has his own patch again)
        pcall(function() reqscript('ai-society').cover_cut_off(b) end)
    end
    return true
end
