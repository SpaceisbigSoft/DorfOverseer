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
-- Which beasts: a great one that flies or climbs. A climber in sight counts at ONE look and SLACK (it has the shaft
-- to climb after the way there): the old 25 tiles were less than a fast one goes between two looks, and with the wide
-- range every well stood shut for the life of one beast 80 tiles off (K48-K4). One that only walks or swims comes up
-- no shaft: the watcher's own near range.
-- The watcher uses the union of its own ranges and this one, so nothing is ever shut later than without it; one test
-- (`row`) serves the watcher, the well_shaft step and the verdict the brain opens by. Short of water (the watcher's
-- `dry`) only the watcher's own ranges count: thirst wins over all but an enemy at the opening.
--
--   on(), set(v)           the brain's switch, kept in the save (off until the brain sends it)
--   row(u, w, shut, all)   {d, need, near} for a great beast that counts for this shaft, or nil
--   verdict(w, shut, opts) one shaft's row: {on, clear, read, great = {{id, name, d, need}}}
--   greats()               the great beasts alive and loose, and whether each could be read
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

function tiles_for(speed, beat, looks)
    return math.ceil((looks or LOOKS) * beat * 100 / speed) + SLACK
end

local function feature_at(x, y, z)
    local ok, f = pcall(function() return dfhack.maps.getTileBlock(x, y, z).global_feature end)
    return ok and type(f) == 'number' and f >= 0 and f or nil
end

local function flies(u)
    local ok, f = pcall(function() return u.enemy.caste_flags.FLIER end)
    if ok and f then return true end
    ok, f = pcall(function() return df.creature_raw.find(u.race).caste[u.caste].flags.FLIER end)
    return ok and f and true or false
end

-- climbing takes a grasping part; not read: it climbs
local function climbs(u)
    local ok, yes = pcall(function()
        for _, bp in ipairs(df.creature_raw.find(u.race).caste[u.caste].body_info.body_parts) do
            if bp.flags.GRASP then return true end
        end
        return false
    end)
    return not ok or yes
end

local function hidden(u)
    local ok, h = pcall(dfhack.units.isHidden, u)
    return not ok or h == true
end

-- w: {x, y, z (the well), hz (the shaft's bottom), looks (LOOKS; a floodgate, 100 ticks to shut: more)}. all: every great beast counts, whatever its feet (the reserve's gate).
function row(u, w, shut, all)
    if u.pos.z >= w.z then return nil end
    if w.reach_cave == nil then w.reach_cave = feature_at(w.x, w.y, w.hz - 1) or feature_at(w.x, w.y, w.hz) or false end
    local f = feature_at(u.pos.x, u.pos.y, u.pos.z)
    -- another cavern's is walled off by rock (as the watcher holds it); unknown: counted, however deep
    if w.reach_cave and f and f ~= w.reach_cave then return nil end
    local looks = w.looks
    if not (all or flies(u)) then
        if not climbs(u) then return nil end
        if not hidden(u) then looks = 1 end          -- in sight: what it can go before the next look
    end
    local speed, read = fastest(u)
    local n = tiles_for(speed, B().SHAFT_WATCH_TICKS or 100, looks) + (shut and SHUT_MORE or 0)
    local d = math.max(math.abs(u.pos.x - w.x), math.abs(u.pos.y - w.y), w.hz - u.pos.z)
    return {d = d, need = n, near = d <= n, guessed = (not read) or nil}
end

local function walk_greats()
    local out, read = {}, true
    local ok = pcall(function()
        for _, u in ipairs(df.global.world.units.active) do
            local okg, great = pcall(dfhack.units.isGreatDanger, u)
            if not okg then read = false
            elseif great and dfhack.units.isActive(u) and not dfhack.units.isDead(u)
                    and not (u.flags1.caged or u.flags1.chained) then table.insert(out, u) end
        end
    end)
    return {list = out, read = ok and read}
end

-- The great dangers loose on the map, and whether every unit could be asked: one walk a report for all shafts;
-- a watcher, outside a report, walks each time (ai-util report_memo).
function greats()
    local ok, U = pcall(reqscript, 'ai-util')
    local g = ok and type(U) == 'table' and U.report_memo and U.report_memo('great_dangers', walk_greats) or walk_greats()
    return g.list, g.read
end

-- opts: {all (as row's), force (asked though switched off: the reserve's gate), greats, read (greats() asked already)}.
-- One beast that can't be read makes the verdict unread, and the brain's old rule holds.
function verdict(w, shut, opts)
    opts = opts or {}
    if not (on() or opts.force) then return {on = false, clear = false, read = false, great = {}} end
    local list, read = opts.greats, opts.read
    if not list then list, read = greats() end
    local out = {on = on(), clear = true, read = read, great = {}}
    for _, u in ipairs(list) do
        local ok, r = pcall(row, u, w, shut, opts.all)
        if not ok then out.read = false
        elseif r then
            local okn, nm = pcall(dfhack.units.getReadableName, u)
            if okn and dfhack.df2utf then local c, v = pcall(dfhack.df2utf, nm); if c and v then nm = v end end
            table.insert(out.great, {id = u.id, name = okn and nm or nil, d = r.d, need = r.need, guessed = r.guessed})
            if r.near then out.clear = false end
        end
    end
    if not out.read then out.clear = false end
    table.sort(out.great, function(a, b) return a.d < b.d end)
    while #out.great > 3 do table.remove(out.great) end
    return out
end
