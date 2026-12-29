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
-- (0.119 n4) The close look and the spell. Two looks of 100 ticks at a beast of 225 ticks per 100 tiles make 109 tiles to
-- shut at and 134 to open at; a map is 144 to 192 tiles from its middle to its edge, so a fort in the middle of one kept every
-- cavern well shut for the life of one flier or climber anywhere below it (28 Dec: fort A, four seasons; Monastery from
-- 23 Moonstone on, the beast 88 to 117 tiles off). The tiles come from the beat, so the beat is what is shortened:
--   * close look: while a hatch stands open and a great beast lives in the caverns, it is looked at every CLOSE_TICKS as
--     well, by the same test. It opens nothing: it only shuts sooner (thirst's `dry` opens at 40 tiles, 44 of which that
--     beast flew between two looks of 100).
--   * spell: the brain asks for ONE shaft for SPELL_MOST ticks, while a patient thirsts. For it a great beast counts at two
--     CLOSE looks at DF's own top speed (one tile a tick, whatever its raws say) and SLACK: shut at 40, opened from 65.
--     It ends by itself, on a load, and at once when a close look came late or failed (LATE): the wide marks shut then.
--     Not before SPELL_REST after the last. Off as shipped (water_shaft_spell_on): the lid is shut before the beast is
--     there; whether the beast then breaks it from below no game has shown (ai-cavern-lids).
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
CLOSE_TICKS = 10          -- the close look's beat
CLOSE_LATE = 30           -- a gap between two of them longer than this: not to be trusted
DISTRUST = 33600          -- ...for this long (28 days)
SPELL_MOST = 2400
SPELL_REST = 1200
CLOSE = CLOSE or {}       -- {timer, at, n (units on the map at the last walk), ids (the great ones), late (tick), why}
SPELL = SPELL or {}       -- {id, till, rest (the tick before which none begins)}
ON = ON                   -- nil: not read from the save yet

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-shaft-reach'] = function(sc) if sc == SC_MAP_UNLOADED then ON, CLOSE, SPELL = nil, {}, {} end end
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

local function now_abs() return B().WELLS_PART_LOCALS.abs_now() end

local function distrusted(now)
    return CLOSE.late ~= nil and now >= CLOSE.late and now - CLOSE.late < DISTRUST
end

-- No close look can be relied on: the spell ends here and its hatch is shut in this tick, wherever the beast is.
function distrust(now, why)
    CLOSE.late, CLOSE.why = now, tostring(why):sub(1, 120)
    local id = SPELL.id
    if not id then return end
    SPELL = {rest = now + SPELL_REST}
    pcall(function()
        local b = B()
        local data = b.watch_projects(b.SHAFT_WATCH)
        for _, w in ipairs(b.shaft_linked(data)) do
            if w.id == id and not w.shut then
                b.shaft_shut(w, {v = {great = true, by_reach = true}}, now)
                b.watch_projects_save(b.SHAFT_WATCH, data)
            end
        end
    end)
end

function spelled(id)
    if id == nil or SPELL.id ~= id then return false end
    local ok, now = pcall(now_abs)
    if not ok or distrusted(now) then return false end
    if now >= SPELL.till or now < SPELL.till - SPELL_MOST then
        SPELL = {rest = SPELL.till + SPELL_REST}
        return false
    end
    return true
end

-- The brain's word: a shaft's id, or false (nobody thirsts now). What the wide marks alone saw of a beast no longer keeps
-- that shaft shut; what was at its opening does.
function spell(id)
    local now = now_abs()
    if id == false then
        if SPELL.id then SPELL = {rest = now + SPELL_REST} end
        return false
    end
    if type(id) ~= 'number' or not on() or distrusted(now) or SPELL.id or (SPELL.rest and now < SPELL.rest
            and SPELL.rest - now <= SPELL_MOST + SPELL_REST) then return false end
    SPELL = {id = id, till = now + SPELL_MOST}
    local w = B().SHAFT_WATCH
    local g = type(w) == 'table' and (w.gates or {})[id]
    if g and g.seen_far then g.seen, g.seen_wall, g.seen_far = nil, nil, nil end
    return true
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
    local beat = B().SHAFT_WATCH_TICKS or 100
    if not all and spelled(w.id) then speed, beat, looks = FASTEST, CLOSE_TICKS, LOOKS end
    local n = tiles_for(speed, beat, looks) + (shut and SHUT_MORE or 0)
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

-- ---- the close look ----------------------------------------------------------------------------------

local function close_alive()
    if not CLOSE.timer then return false end
    if type(dfhack.timeout_active) ~= 'function' then return true end
    local ok, a = pcall(dfhack.timeout_active, CLOSE.timer)
    return (ok and a) and true or false
end

-- The great ones by id: a unit's own address may be gone by the next look. Walked again when the map's count changed
-- (one more came up) and with every beat of the watcher.
local function close_greats(fresh)
    local active = df.global.world.units.active
    if fresh or not CLOSE.ids or CLOSE.n ~= #active then
        local list, read = greats()
        if not read then error('a unit could not be read') end
        CLOSE.ids, CLOSE.n = {}, #active
        for _, u in ipairs(list) do table.insert(CLOSE.ids, u.id) end
    end
    local out = {}
    for _, id in ipairs(CLOSE.ids) do
        local u = df.unit.find(id)
        if u and dfhack.units.isActive(u) and not dfhack.units.isDead(u) and not (u.flags1.caged or u.flags1.chained) then
            table.insert(out, u)
        end
    end
    return out
end

-- One look: true while there is something to look at.
local function close_pass(fresh)
    local b = B()
    local data = b.watch_projects(b.SHAFT_WATCH)
    local open = {}
    for _, w in ipairs(b.shaft_linked(data)) do if not w.shut then table.insert(open, w) end end
    if #open == 0 then return false end
    local list = close_greats(fresh)
    if #list == 0 then return false end
    local now, saved = now_abs(), false
    for i, hit in pairs(b.shaft_threats(open, list)) do
        if hit.v and hit.v.great and b.shaft_shut(open[i], hit, now) then saved = true end
    end
    if saved then b.watch_projects_save(b.SHAFT_WATCH, data) end
    return true
end

local function close_tick()
    CLOSE.timer = nil
    if not on() or not B().SHAFT_WATCH.on then CLOSE.at = nil; return end
    local now = now_abs()
    if CLOSE.at and now - CLOSE.at > CLOSE_LATE then distrust(now, (now - CLOSE.at) .. ' ticks between two close looks') end
    CLOSE.at = now
    local ok, more = (dfhack.ai_watched or pcall)(function() return close_pass(false) end, 'well_hatches_close')
    if not ok then distrust(now, more) end
    if ok and more then CLOSE.timer = dfhack.timeout(CLOSE_TICKS, 'ticks', close_tick) else CLOSE.at = nil end
end

-- Asked by the watcher's every beat and by whatever has just opened a hatch: looks at once, and goes on every CLOSE_TICKS
-- while a hatch stands open and a great beast lives. One that should run and does not: distrusted.
function close_start()
    if not on() then return false end
    local now = now_abs()
    local alive = close_alive() or (CLOSE.at ~= nil and now >= CLOSE.at and now - CLOSE.at <= CLOSE_TICKS)      -- (due in this very tick)
    if CLOSE.at and not alive then distrust(now, 'the close look had stopped') end
    local ok, more = pcall(close_pass, true)
    if not ok then distrust(now, more) end
    if alive then return true end
    CLOSE.at = nil
    if ok and more then
        CLOSE.at, CLOSE.timer = now, dfhack.timeout(CLOSE_TICKS, 'ticks', close_tick)
        if not CLOSE.timer then CLOSE.at = nil; distrust(now, 'no timer') end
    end
    return CLOSE.timer ~= nil
end

-- For the report: {close (it runs), late (why it is not trusted), spell (the shaft), left, rest (ticks)}
function close_state()
    local now = now_abs()
    local id = SPELL.id
    if id and not spelled(id) then id = nil end
    local rest = SPELL.rest and SPELL.rest > now and SPELL.rest - now <= SPELL_MOST + SPELL_REST and SPELL.rest - now or nil
    return {close = close_alive(), late = distrusted(now) and (CLOSE.why or 'late') or nil, spell = id,
            left = id and SPELL.till - now or nil, rest = rest}
end

-- opts: {all (as row's), force (asked though switched off: the reserve's gate), greats, read (greats() asked already)}.
-- One beast that can't be read makes the verdict unread, and the brain's old rule holds.
function verdict(w, shut, opts)
    opts = opts or {}
    if not (on() or opts.force) then return {on = false, clear = false, read = false, great = {}} end
    local list, read = opts.greats, opts.read
    if not list then list, read = greats() end
    local out = {on = on(), clear = true, read = read, great = {}}
    if w.id then local okc, c = pcall(close_state); out.close = okc and c or nil end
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
