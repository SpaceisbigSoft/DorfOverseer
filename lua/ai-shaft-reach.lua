-- (0.110 2.1) A cavern well's shaft judged by reach: could a great beast be at the hatch before it is shut?
--
-- Why: 0.105's guard kept every shaft shut while a flying or unseen great beast was anywhere in the cavern layer. In
-- the night of 24 Dec that shut A's three wells from Sandstone 255 to 258 (the beast ~150 tiles off) and B's two for
-- most of 255 and 256, when two patients died of thirst.
--
-- The geometry: the watcher (ai-builder-wells-watch) looks every SHAFT_WATCH_TICKS and shuts the hatch by its lever
-- at once (DFHack `lever pull --instant`; a hatch answers a lever with no delay, a floodgate or bridge after 100
-- ticks: the wiki's Lever page). A step across, along or up is one tile and no creature is faster than one tile a
-- tick (the wiki's Gait page: a speed is ticks per 100 tiles, 100 at least). So a beast that is farther than it can
-- go in TWO looks when it is seen, plus SLACK tiles, is met by a shut hatch even if one look or pull is missed.
--   need(u) = ceil(TWO LOOKS / its fastest gait in ticks a tile) + SLACK      (gait not read: one tile a tick)
-- Read from the caste's raws (body_info.gait_info[gait].full_speed, df.creature.xml): walk, fly, swim, crawl, climb.
-- The straight distance (the largest of across, along, up) is never longer than the way it has to go.
--
--   on(), set(v)           the brain's switch, kept in the save (off until the brain sends it)
--   need(u, great)         tiles, or nil: not a great one, or switched off (the watcher's old ranges)
--   verdict(w, shut)       one shaft's row: {on, clear, read, great = {{id, name, d, need}}}
--@ module = true

KEY = 'ai-overseer/shaft_reach'
LOOKS = 2
SLACK = 20
FASTEST = 100             -- ticks per 100 tiles: DF's own floor
SHUT_MORE = 25            -- a shut hatch opens only with the beast this much further (no flapping at the edge)
ON = ON                   -- nil: not read from the save yet

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-shaft-reach'] = function(sc) if sc == SC_MAP_UNLOADED then ON = nil end end
end

local function B() return BUILDER or reqscript('ai-builder') end

function on()
    if ON == nil then
        local ok, d = pcall(dfhack.persistent.getSiteData, KEY, {})
        ON = (ok and type(d) == 'table' and d.on == true) or false
    end
    return ON
end

function set(v)
    ON = v == true
    pcall(dfhack.persistent.saveSiteData, KEY, {on = ON})
    return ON
end

-- The creature's fastest gait, ticks per 100 tiles; FASTEST when the raws can't be read.
function fastest(u)
    local best
    local ok = pcall(function()
        local gi = df.creature_raw.find(u.race).caste[u.caste].body_info.gait_info
        for i = 0, 4 do
            for _, g in ipairs(gi[i]) do
                local v = g.full_speed
                if type(v) == 'number' and v > 0 and (not best or v < best) then best = v end
            end
        end
    end)
    if not ok or not best then return FASTEST, false end
    return math.max(FASTEST, best), true
end

function tiles_for(speed, beat)
    return math.ceil(LOOKS * beat * 100 / speed) + SLACK
end

function need(u, great)
    if not great or not on() then return nil end
    return tiles_for((fastest(u)), B().SHAFT_WATCH_TICKS or 100)
end

local function feature_at(x, y, z)
    local ok, f = pcall(function() return dfhack.maps.getTileBlock(x, y, z).global_feature end)
    return ok and type(f) == 'number' and f >= 0 and f or nil
end

-- The great dangers loose on the map: {list, whether every unit could be asked}, one walk a report for all shafts.
local function greats()
    local function walk()
        local list, read = {}, true
        for _, u in ipairs(df.global.world.units.active) do
            local okg, great = pcall(dfhack.units.isGreatDanger, u)
            if not okg then read = false elseif great then list[#list + 1] = u end
        end
        return {list = list, read = read}
    end
    local ok, U = pcall(reqscript, 'ai-util')
    local g = ok and type(U) == 'table' and U.report_memo and U.report_memo('great_dangers', walk) or walk()
    return g.list, g.read
end

-- w: {x, y, z (the well), hz (the shaft's bottom)}. Every great beast alive on the map is looked at, seen by the
-- fort or not; one that can't be read makes the verdict unread, and the brain's old rule holds.
function verdict(w, shut)
    local out = {on = on(), clear = true, read = true, great = {}}
    local cave = feature_at(w.x, w.y, w.hz - 1) or feature_at(w.x, w.y, w.hz)
    local beat = B().SHAFT_WATCH_TICKS or 100
    local ok = pcall(function()
        local list, read = greats()
        out.read = read
        for _, u in ipairs(list) do
            if dfhack.units.isActive(u) and not dfhack.units.isDead(u)
                    and not (u.flags1.caged or u.flags1.chained) and u.pos.z < w.z then
                local f = feature_at(u.pos.x, u.pos.y, u.pos.z)
                -- another cavern's is walled off by rock (as the watcher holds it); unknown: counted
                if not (cave and f and f ~= cave) then
                    local d = math.max(math.abs(u.pos.x - w.x), math.abs(u.pos.y - w.y), w.hz - u.pos.z)
                    local speed, read = fastest(u)
                    local n = tiles_for(speed, beat) + (shut and SHUT_MORE or 0)
                    local okn, nm = pcall(dfhack.units.getReadableName, u)
                    if okn and dfhack.df2utf then local c, v = pcall(dfhack.df2utf, nm); if c and v then nm = v end end
                    table.insert(out.great, {id = u.id, name = okn and nm or nil, d = d, need = n,
                                             guessed = (not read) or nil})
                    if d <= n then out.clear = false end
                end
            end
        end
    end)
    if not ok then out.read = false end
    if not out.read then out.clear = false end
    table.sort(out.great, function(a, b) return a.d < b.d end)
    while #out.great > 3 do table.remove(out.great) end
    return out
end
