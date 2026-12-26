-- ai-last-seen: where a followed creature was last seen alive, so that one the
-- game has taken away altogether can be told to have walked off the map.
--
-- Why (the bench, 23 Dec, 0.106.2): a Cyclops set down 5 tiles from the west
-- edge stood 3 tiles from it 32 ticks later, and 50 ticks after that
-- df.unit.find knew no such unit. DF keeps a unit that left with
-- flags1.inactive only when it is somebody in its history; any other it drops.
-- So the alarm, and the bench, could only say "unknown", for days.
--
--   follow(ids)  look at these every BEAT ticks until each is dead or gone
--   gone(id)     'left'  taken from the game's lists within GAP ticks of a look
--                        that saw it alive, free and at most EDGE tiles from the
--                        map's edge
--                'dead'  the same, last seen dead
--                nil     everything else: still there (hidden too), never
--                        followed, last seen farther in, in a cage or on a chain,
--                        not looked at in time, or a read that failed
--   clear()      forget them all (the map unloads)
-- It only reads the game, so it goes on while the AI is halted.
--@ module = true

local U = reqscript('ai-util')

BEAT = 10
EDGE = 8                 -- tiles; what a quick beast walks in a beat or two
GAP = 100                -- ticks between the last look and the first miss, at most
KEEP = 60                -- creatures remembered

SEEN = SEEN or {rows = {}, order = {}}      -- (kept across commands and a reload)

function clear()
    SEEN.rows, SEEN.order, SEEN.token, SEEN.last = {}, {}, nil, nil
end

local function now_tick() return U.now_tick(nil) end

-- the tiles from the nearest edge of the map, or nil
function edge_distance(x, y)
    local ok, sx, sy = pcall(dfhack.maps.getTileSize)
    if not ok or type(sx) ~= 'number' or type(sy) ~= 'number' then return nil end
    return math.min(x, y, sx - 1 - x, sy - 1 - y)
end

-- in the active list still? nil when it can't be read
local function active(id)
    local ok, yes = pcall(function()
        for _, u in ipairs(df.global.world.units.active) do if u.id == id then return true end end
        return false
    end)
    if not ok then return nil end
    return yes
end

-- one look at one creature; r.over once there is nothing more to see
local function look(id, r, now)
    local okf, u = pcall(df.unit.find, id)
    if not okf then return end
    if u then
        r.over, r.why = nil, nil
        local ok, s = pcall(function()
            local dead, f = dfhack.units.isDead(u), u.flags1
            assert(type(dead) == 'boolean' and type(f.caged) == 'boolean' and type(f.chained) == 'boolean'
                   and type(f.inactive) == 'boolean')
            return {dead = dead, held = f.caged or f.chained, away = f.inactive and not dead,
                    x = u.pos.x, y = u.pos.y, z = u.pos.z, tick = now}
        end)
        r.seen = ok and s or nil               -- a look that failed vouches for nothing
        if r.seen and (r.seen.dead or r.seen.away) then r.over = true end
        -- (0.106.4) alive and off the map, still in the game's list: it left (dropped later, this stands)
        if r.seen and r.seen.away and not r.seen.held then r.why = 'left' end
        return
    end
    if r.over and not (r.seen and r.seen.dead) then return end       -- judged already
    if r.why then return end
    if active(id) ~= false then return end
    r.over = true
    local s = r.seen
    if not s then return end
    if s.dead then r.why = 'dead' return end
    if s.held or s.away or now - s.tick > GAP then return end
    local d = edge_distance(s.x, s.y)
    if d and d <= EDGE then r.why = 'left' end
end

local function fresh(now)
    if SEEN.last and now < SEEN.last then clear() end                -- an older save loaded
    SEEN.last = now
end

local function beat_once()
    local now = now_tick()
    if not now then return true end
    fresh(now)
    local more = false
    for id, r in pairs(SEEN.rows) do
        if not r.over then
            pcall(look, id, r, now)
            more = more or not r.over
        end
    end
    return more
end

local function arm()
    if SEEN.token then return end
    local token = {}
    local function beat()
        if SEEN.token ~= token then return end
        SEEN.token = nil
        local ok, more = (dfhack.ai_watched or pcall)(function() return beat_once() end, 'last_seen')
        if more or not ok then arm() end
    end
    local ok, id = pcall(dfhack.timeout, BEAT, 'ticks', beat)
    if ok and id then SEEN.token = token end
end

function follow(ids)
    local now = now_tick()
    if not now then return end
    fresh(now)
    local more = false
    for _, id in ipairs(ids or {}) do
        local r = SEEN.rows[id]
        if not r then
            r = {}
            SEEN.rows[id] = r
            table.insert(SEEN.order, id)
            while #SEEN.order > KEEP do SEEN.rows[table.remove(SEEN.order, 1)] = nil end
        end
        pcall(look, id, r, now)
        more = more or not r.over
    end
    if more then arm() end
end

function gone(id)
    local r, now = SEEN.rows[id], now_tick()
    if not r or not now or (SEEN.last and now < SEEN.last) then return nil end
    local ok, u = pcall(df.unit.find, id)
    if not ok or u then return nil end
    if not r.why then pcall(look, id, r, now) end
    return r.why
end

-- the last look: {x, y, z, tick}, or nil
function last(id)
    local s = SEEN.rows[id] and SEEN.rows[id].seen
    return s and {x = s.x, y = s.y, z = s.z, tick = s.tick} or nil
end
