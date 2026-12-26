-- ai-ambush (0.109): the ambush. A baited dead end outside the gates with a slab of rock over it, for
-- a great beast no cage trap takes (forgotten beasts and titans carry TRAPAVOID).
--
--   side view, i = tiles from the stair (i 0); nothing of it touches the fort or a cavern
--   ground   ==stair========================  the only opening
--   z+3        stair | rock (the roof)
--   z+2        stair | lid | gap | F  F  F  P | gap | rock     F, P: the slab, a dug floor
--   z+1        stair | lid |  .  | hole (3) S |  .  | rock     S: a support under P, on a lever inside
--   z          stair |  .  |  .  | K  K  K  T | rock           K: the kill tiles, T: a table
--   z-1, z-2   rock (checked)
--
-- Why this form (docs/beasts.md): a fall kills whatever stands under it, of any size and any stuff (wiki
-- Cave-in, Trap design; unproven in 53.17: the bench's beast_ambush judges it). A drawbridge neither
-- moves nor crushes under such a size, the webs a cage trap needs can't be had by themselves, and
-- crossbows need dwarves in its sight. The room is a dead end: to break the table the beast has to stand on the
-- last kill tile, so a slow fall finds it there still.
--
-- The rooms, the slab, its support and the lids are ai-drop's (parts, todo, and its hands on the game);
-- the place is found by ai-bait's search. Its own: the pit, the bait, the watcher.
--
-- All of it is dug in peace (DANGER_TILES), a small step at a time, each judged by the MAP. For the
-- fight nobody is needed: the watcher sees the beast on K and nobody of the fort's near, and springs the
-- lever itself (ai-gates pull_instant, as for the gates: no dwarf walks to it).
-- Refused: any planned or neighbouring tile that is open, wet, warm or a cavern's, DEPTH_BELOW levels
-- under it too; the ground round it is read again before every step, every arming and every pull (spoilt),
-- and kept from the AI's own digs (ai-util dig_keep_off): the fort's tunnels stop short of it.
-- Armed only by its action, renewed by the brain about daily; not renewed for RENEW_TICKS (switched off,
-- no brain): it stands down. Halted: nothing falls.
--
--   site_fault(read, forbid, s), spoilt(read, s), todo(read, s, b)   pure
--   step(dry), arm(dry), disarm(why, dry)   the actions; report() the section; bench(units) the bench's
--@ module = true

SITE_KEY = 'ai-overseer/ambush'
WATCH_KEY = 'ai_ambush_watch'
LEVER_NAME = 'AI ambush lever'
LEVELS = 4                     -- the ground's level over the tunnel's
FIRST = 3                      -- the first kill tile
LENGTH = 6                     -- the tunnel; its last tile is the table's
DEPTH_BELOW = 2
DAY = 1200
NEAR_BEAT, FAR_BEAT = 5, 100   -- ticks between looks, a beast within WATCH_TILES or not
WATCH_TILES = 40               -- (a level counts three: a beast deep in a cavern is not near)
SLOW_EVERY = 600
RENEW_TICKS = 3 * DAY
RESULT_TICKS = 600
CLEAN_AFTER = 3 * DAY          -- the dust, and what the beast left
REFUSED_RETRY = 28 * DAY
MISSES_MAX = 3                 -- falls that killed nothing, or pulls that dropped nothing
LID_DAYS = 30
KILLS_KEPT, LOG_KEEP = 10, 12
local NATURAL = {STONE = true, MINERAL = true, SOIL = true, LAVA_STONE = true}
local DOWN = {STAIR_DOWN = true, STAIR_UPDOWN = true}
local UP = {STAIR_UP = true, STAIR_UPDOWN = true}
local HUNG = {shaft = true, ring = true, cut = true, lid = true, ready = true}   -- ai-drop's stages from the link on

local function U() return reqscript('ai-util') end
local function D() return reqscript('ai-drop') end
local function BA() return reqscript('ai-bait') end
local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end
local function key(c) return ('%d,%d,%d'):format(c.x, c.y, c.z) end
local function at_text(c) return (' at x%d y%d z%d'):format(c.x, c.y, c.z) end

-- == The site (pure) ==

-- ai-drop's shape of a site, from the ground tile of the stair
function site_of(g) return {x = g.x, y = g.y, z = g.z - LEVELS, dx = g.dx, dy = g.dy, k = FIRST, length = LENGTH} end

local function all_cells(s)
    local p, list = D().parts(s), {}
    for dz = 0, LEVELS - 1 do table.insert(list, D().cell(s, 0, 0, dz)) end
    for _, l in ipairs({p.tunnel, p.deck, p.upper}) do for _, c in ipairs(l) do table.insert(list, c) end end
    local set = {}
    for _, c in ipairs(list) do set[key(c)] = true end
    return list, set, p
end

-- why a tile can't stay the pit's wall, or nil
local function not_shut(t)
    if t.feature then return 'a cavern or a deep vein' end
    if t.liquid then return 'water or magma' end
    if t.shape ~= 'WALL' then return 'an open space' end
end
local function not_rock(t)
    if t.aquifer then return 'an aquifer' end
    if t.warm then return 'warm stone' end
    return not_shut(t) or (not NATURAL[t.material] and 'no natural rock') or (t.designated and 'a dig already ordered') or nil
end

-- The rock round the pit: fault(tile) on each. Returns why, and true when a tile could not be read.
local function round_fault(read, s, fault)
    local list, set, p = all_cells(s)
    local function look(c, where)
        local t = read(c.x, c.y, c.z)
        if not t then return 'a tile that can\'t be read' .. at_text(c), true end
        local why = fault(t)
        if why then return why .. where .. at_text(c) end
    end
    for _, c in ipairs(list) do
        for dx = -1, 1 do
            for dy = -1, 1 do
                local n = {x = c.x + dx, y = c.y + dy, z = c.z}
                if not set[key(n)] then
                    local why, unread = look(n, ' beside it')
                    if why then return why, unread end
                end
            end
        end
    end
    for _, c in ipairs(p.upper) do
        local why, unread = look({x = c.x, y = c.y, z = c.z + 1}, ' over it')
        if why then return why, unread end
    end
    for i = -1, LENGTH + 1 do
        for side = -1, 1 do
            for dz = -DEPTH_BELOW, -1 do
                local why, unread = look(D().cell(s, i, side, dz), ' under it')
                if why then return why, unread end
            end
        end
    end
end

-- why it does not fit in untouched ground, or nil
function site_fault(read, forbid, s)
    local top = read(s.x, s.y, s.z + LEVELS)
    if not top or top.shape ~= 'FLOOR' or not top.outside or top.building or top.designated or top.liquid then
        return 'no open ground' .. at_text({x = s.x, y = s.y, z = s.z + LEVELS})
    end
    for _, c in ipairs((all_cells(s))) do
        local t = read(c.x, c.y, c.z)
        local why = not t and 'a tile that can\'t be read' or t and not_rock(t) or forbid(c.x, c.y, c.z)
        if why then return tostring(why) .. at_text(c) end
    end
    return (round_fault(read, s, not_rock))
end

-- something has opened beside, over or under it since: why, and true when that can't be told
function spoilt(read, s) return round_fault(read, s, not_shut) end
-- the same, and a dig ordered in that rock: it would open it (the fort's own tunnel, say)
function dug_at(read, s)
    return round_fault(read, s, function(t) return not_shut(t) or (t.designated and 'a dig ordered') or nil end)
end
-- the rock round it: {["x,y,z"] = true}, kept from every dig of the AI's (ai-util dig_keep_off)
function shell(s)
    local out = {}
    round_fault(function(x, y, z) out[key({x = x, y = y, z = z})] = true; return {shape = 'WALL'} end, s, function() end)
    return out
end

-- == What is to be done (pure: by what stands) ==

-- b: ai-drop's (support, lever, linked, linking, lids, in_room, on_slab, planned) and bait = nil | 'planned' |
-- 'built'. Returns {stage, digs = {{x, y, z, key}} | cells, wait}; stages: dig, ai-drop's, bait, ready
function todo(read, s, b)
    local digs, open = {}, 0
    local function want(c, k, done)
        local t = read(c.x, c.y, c.z)
        if not t then return false end
        if not done(t) then
            open = open + 1
            if not t.designated then table.insert(digs, {x = c.x, y = c.y, z = c.z, key = k}) end
        end
        return true
    end
    local p = D().parts(s)
    local ok = true
    for dz = LEVELS, 0, -1 do
        local k = dz == LEVELS and 'j' or dz == 0 and 'u' or 'i'
        ok = want(D().cell(s, 0, 0, dz), k, function(t)
            return (k == 'u' or DOWN[t.shape]) and (k == 'j' or UP[t.shape]) or false
        end) and ok
    end
    for _, c in ipairs(p.tunnel) do ok = want(c, 'd', function(t) return t.shape ~= 'WALL' end) and ok end
    if not ok then return {stage = 'unread', wait = true} end
    b.shaft = true                              -- nothing between the slab and the beast
    local job = D().todo(read, s, b)
    if job.stage == 'open_lids' and (b.in_room or 0) > 0 then return job end      -- never sealed in: first
    if open > 0 then return {stage = 'pit', digs = digs, wait = #digs == 0 or nil} end
    -- the table before the slab hangs free, so that nobody has to walk under it
    if HUNG[job.stage] and b.bait ~= 'built' then return {stage = 'bait', cells = {D().cell(s, LENGTH, 0, 0)},
                wait = b.bait == 'planned' or nil} end
    return job
end

-- == The game's side (tests replace these; the rest is ai-drop's and ai-bait's GAME) ==

GAME = GAME or {}
function GAME.load() local d = U().site_get(SITE_KEY, {}); return type(d) == 'table' and d or {} end
function GAME.save(d) U().site_put(SITE_KEY, d) end
function GAME.great(u)
    local G = dfhack.units
    return (G.isGreatDanger(u) or G.isSemiMegabeast(u)) and not (u.flags1.caged or u.flags1.chained) and not D().GAME.folk(u)
end
function GAME.hidden(u) return dfhack.units.isHidden(u) end
function GAME.keep_off(tiles) U().dig_keep_off('ambush', tiles, 'the rock round the ambush\'s pit') end
-- what the game says it died of ('CAVEIN' under a fall), or nil
function GAME.death_cause(id)
    return try(function() return df.death_type[df.incident.find(df.unit.find(id).counters.death_id).death_cause] end)
end
function GAME.name_lever(id) pcall(function() df.building.find(id).name = LEVER_NAME end) end

local function G() return D().GAME end
local function read(x, y, z) return G().read(x, y, z) end

local function log(d, text, more)
    d.log = type(d.log) == 'table' and d.log or {}
    local e = {tick = try(G().tick), text = text}
    for k, v in pairs(more or {}) do e[k] = v end
    table.insert(d.log, e)
    while #d.log > LOG_KEEP do table.remove(d.log, 1) end
end

-- One walk over the units: {ok, folk (the fort's where the fall or the beast would find them), room, slab,
-- on (a great beast's id on a kill tile), in_pit = {ids}, near (the nearest one's distance)}
local function look(s, ids)
    -- (its own tiles alone: a fort's room behind the rock beside it is not in the way)
    local list, _, p = all_cells(s)
    local at, pit = {}, {[key(D().cell(s, 0, 0, 0))] = true}
    for _, c in ipairs(list) do at[key(c)] = 'zone' end
    for _, c in ipairs(p.tunnel) do pit[key(c)] = true end
    at[key(D().cell(s, 0, 0, LEVELS))] = 'zone'
    for _, l in ipairs({p.deck, p.upper}) do for _, c in ipairs(l) do at[key(c)] = 'room' end end
    for _, c in ipairs(p.slab) do at[key(c)] = 'slab' end
    for _, c in ipairs(p.kill) do at[key(c)] = 'kill' end
    local mine = {}
    for _, id in ipairs(ids or {}) do mine[id] = true end
    local mid = D().cell(s, FIRST + 1, 0, 0)
    local r = {ok = true, folk = 0, room = 0, slab = 0, in_pit = {}}
    local ok, err = pcall(function()
        local n = 0
        for _, u in ipairs(G().units()) do
            n = n + 1
            local x, y, z = G().pos(u)
            local dist = math.max(math.abs(x - mid.x), math.abs(y - mid.y), 3 * math.abs(z - mid.z))
            -- (0.109 perf) the tile's name made only near it: every tile of the pit is (a look every 5 ticks, all units)
            local here = dist <= WATCH_TILES and key({x = x, y = y, z = z}) or nil
            local w = here and at[here]
            if (w or dist <= WATCH_TILES) and not G().dead(u) then
                if pit[here] and mine[u.id] then table.insert(r.in_pit, u.id) end
                if GAME.great(u) then
                    if (not r.near or dist < r.near) and (w or not GAME.hidden(u)) then r.near = dist end
                    if w == 'kill' then r.on, r.name = u.id, try(function() return BA().GAME.unit(u.id).name end) end
                elseif w and G().folk(u) then
                    r.folk = r.folk + 1
                    if w == 'room' or w == 'slab' then r.room = r.room + 1 end
                    if w == 'slab' then r.slab = r.slab + 1 end
                end
            end
        end
        if n == 0 then error('no units') end
    end)
    if not ok then return {ok = false, error = tostring(err):sub(1, 120), in_pit = {}} end
    return r
end

local function standing(d, who)
    local s, g = d.site, G()
    local p = D().parts(s)
    local function state(b) return b and (b.built and 'built' or 'planned') or nil end
    local sup, lev = g.building(p.support, 'Support'), d.lever and g.building(d.lever, 'Trap') or nil
    local b = {support = state(sup), support_id = sup and sup.id, lever = state(lev), lever_id = lev and lev.id,
               bait = state(g.building(D().cell(s, LENGTH, 0, 0), 'Table')),
               in_room = who.room or 0, on_slab = who.slab or 0, lids = {}, planned = g.planned}
    for i, c in ipairs(p.lids) do b.lids[i] = g.planned(c) end
    if b.support == 'built' and b.lever == 'built' then
        b.targets = try(g.lever_targets, lev.id) or {}
        for _, id in ipairs(b.targets) do if id == sup.id then b.linked = true end end
        b.linking = not b.linked and g.linking(lev.id) or nil
    end
    return b
end

-- the lever and support that were armed, the lever working nothing else
local function as_armed(d, a)
    local ok, b = pcall(standing, d, {})
    return ok and b.support == 'built' and b.support_id == a.support and b.lever == 'built' and b.lever_id == a.lever
        and b.linked == true and #b.targets == 1
end

local function facts(d)
    local who = look(d.site)
    if not who.ok then return {who = who, job = {stage = 'unread', wait = true}} end
    local b = standing(d, who)
    return {who = who, b = b, job = todo(read, d.site, b)}
end

-- == The actions ==

local function wait(why, more)
    local r = {ok = false, rejected = true, waiting = true, nothing_to_do = true, error = why}
    for k, v in pairs(more or {}) do r[k] = v end
    return r
end

local function stand_down(d, why) d.armed = nil; log(d, 'disarmed: ' .. why) end

local function find_place(d, dry)
    local g, t = BA().GAME, G().tick()
    if d.refused and t - d.refused.tick < REFUSED_RETRY then
        return {ok = false, rejected = true, refused = true, error = 'no place for the ambush: ' .. tostring(d.refused.why)}
    end
    local anchors, home = g.anchors(), try(g.home)
    if not anchors then return wait('the entrances are not mapped yet') end
    if not home then return wait('where the citizens can walk could not be read') end
    local state, at, why, walked = BA().find_site('ambush', read, G().forbid, anchors,
        function(r, forbid, c) return site_fault(r, forbid, site_of(c)) end, t)
    if BA().not_yet(state) then return BA().not_yet(state) end
    if state == 'late' then why, walked = 'the search took too long', true end
    if not at and #anchors > 0 and not walked then
        return wait('no open ground near the entrances can be walked to now (the gates are shut?)')
    end
    if not at then
        if not dry then d.refused = {why = why, tick = t}; GAME.save(d) end
        return {ok = false, rejected = true, refused = true, error = 'no place for the ambush: ' .. why}
    end
    local s = site_of(at)
    local list, _, p = all_cells(s)
    if dry then
        return {ok = true, dry_run = true, stage = 'site', site = s, stair = D().cell(s, 0, 0, LEVELS), kill = p.kill,
                bait = D().cell(s, LENGTH, 0, 0), digs = #list + 1, needs = {mechanisms = 3, tables = 1, supports = 1, walls = 2}}
    end
    d.site, d.refused, d.lever = s, nil, nil
    log(d, 'site found')
    GAME.save(d)
    GAME.keep_off(shell(s))
    return {ok = true, stage = 'site', site = s}
end

local DIG = {dig = 'd', ring = 'h', shaft = 'h'}
local BUILD = {deck = 'Cf', gap_floor = 'Cf', slab = 'Cf', support = 'S', lid = 'Cw', bait = 't'}

local function dig_levels(cells, text)
    local by, ok = {}, true
    for _, c in ipairs(cells) do
        local k = c.z .. (c.key or text)
        by[k] = by[k] or {}
        table.insert(by[k], c)
    end
    for _, l in pairs(by) do ok = G().dig(l, l[1].key or text) and ok end
    return ok
end

-- the next step of finding, building, or building again after a fall. rescue: only whoever is shut in, let out
function step(dry, rescue)
    local d, t = GAME.load(), G().tick()
    if type(d.site) ~= 'table' then return not rescue and find_place(d, dry) or wait('no site') end
    local s = d.site
    local f = facts(d)
    local job = f.job
    if job.stage == 'unread' then return wait('the site or its units could not be read') end
    local letting_out = job.stage == 'open_lids' and f.who.room > 0
    if not letting_out then
        if rescue then return wait('nobody is shut in') end
        if d.fired and not d.fired.done then return wait('it has just fallen') end
        if d.fired and t - d.fired.done < CLEAN_AFTER then return wait('it fell: nobody goes in for a while') end
    end
    local near = try(BA().GAME.dangers, D().cell(s, 0, 0, LEVELS))
    if type(near) ~= 'table' then return wait('the dangers near could not be read') end
    if #near > 0 then return wait(('the ambush\'s builders wait: %s is %s tiles from it'):format(tostring(near[1].name), tostring(near[1].d))) end
    if not letting_out then
        if (d.misses or 0) >= MISSES_MAX then
            return {ok = false, rejected = true, given_up = true, error = d.misses .. ' falls killed nothing: no more are built'}
        end
        if job.stage == 'pit' and #job.digs == LEVELS + 1 + LENGTH then
            local why = site_fault(read, G().forbid, s)
            if why then
                if not dry then d.site = nil; log(d, 'its place is taken: ' .. why); GAME.save(d); GAME.keep_off(nil) end
                return {ok = false, rejected = true, error = 'its place is taken: ' .. why}
            end
        end
        local why, unread = spoilt(read, s)
        if unread then return wait(why) end
        if why then return {ok = false, rejected = true, spoilt = true, error = 'the ground round the ambush is no longer whole: ' .. why} end
        why = dug_at(read, s)
        if why then return wait('the ambush waits: ' .. why) end
    end
    if job.stage == 'ready' then return {ok = true, stage = 'ready', nothing = true} end
    if job.wait then return wait('its ' .. job.stage:gsub('_', ' ') .. ' is under way', {stage = job.stage}) end
    if (job.stage == 'cut' or job.stage == 'shaft') and f.who.folk > 0 then return wait('someone is by the slab: the cut waits', {stage = job.stage}) end
    if job.stage == 'lid' and f.who.room > 0 then return wait('someone is in the rooms: their walls wait', {stage = 'lid'}) end
    local free = job.stage == 'link' and (try(G().mechanisms) or 0)
    if free and free < 2 then return wait('2 free mechanisms are needed for its link', {stage = 'link', mechanisms = free}) end
    if dry then return {ok = true, dry_run = true, stage = job.stage, tiles = job.digs and #job.digs or job.cells and #job.cells or nil} end
    if d.armed then stand_down(d, 'something of it is missing') end
    local ok, why = true, nil
    if job.stage == 'pit' then ok = dig_levels(job.digs)
    elseif DIG[job.stage] then ok = dig_levels(job.cells, DIG[job.stage])
    elseif job.stage == 'cut' and not job.cells[1].built then ok = dig_levels(job.cells, 'h')
    elseif job.stage == 'cut' or job.stage == 'open_lids' then
        for _, c in ipairs(job.cells) do ok = G().unbuild(c) and ok end
    elseif BUILD[job.stage] then
        for _, c in ipairs(job.cells) do ok = G().build(BUILD[job.stage], c) and ok end
    elseif job.stage == 'lever' then
        d.lever = G().lever_spot(s)
        if not d.lever then return {ok = false, rejected = true, error = 'no place in the fort for its lever'} end
        ok = G().build('Tl', d.lever)
    elseif job.stage == 'link' then
        GAME.name_lever(f.b.lever_id)
        local r = G().link(f.b.lever_id, f.b.support_id)
        ok, why = r.ok, r.error
    else ok, why = false, 'an unknown step: ' .. tostring(job.stage) end
    if ok then log(d, job.stage) end
    if job.stage == 'lid' then d.lidded = t end          -- (watched, the brain on or off: whoever built them from inside)
    GAME.save(d)
    if d.lidded then watch_start() end
    if not ok then return {ok = false, stage = job.stage, error = why or ('the game would not take its ' .. job.stage:gsub('_', ' '))} end
    return {ok = true, stage = job.stage}
end

-- why it is not armed now, or nil: every fact read and good
local function arm_why(d, f)
    if d.fired and (not d.fired.done or G().tick() - d.fired.done < CLEAN_AFTER) then return 'it has just fallen' end
    if (d.misses or 0) >= MISSES_MAX then return 'its falls killed nothing' end
    if f.job.stage ~= 'ready' then return 'it is not built (' .. tostring(f.job.stage) .. ')' end
    if #f.b.targets ~= 1 then return 'its lever works something else too' end
    if f.who.folk > 0 then return f.who.folk .. ' of the fort\'s are in it' end
    local why = dug_at(read, d.site)
    return why and 'the ground round it is not whole: ' .. why or nil
end

-- armed, or its arming renewed
function arm(dry)
    local d = GAME.load()
    if type(d.site) ~= 'table' then return {ok = false, rejected = true, error = 'it is not built'} end
    if not d.armed then
        local f = facts(d)
        local why = arm_why(d, f)
        if why then return wait(why) end
        if dry then return {ok = true, dry_run = true, stage = 'armed'} end
        d.lidded = nil                                   -- (its walls stand and nobody is in)
        d.armed = {tick = G().tick(), support = f.b.support_id, lever = f.b.lever_id}
        log(d, 'armed')
    elseif dry then return {ok = true, dry_run = true, stage = 'kept'} end
    d.armed.renewed = G().tick()
    GAME.save(d)
    watch_start()
    return {ok = true, stage = 'armed'}
end

function disarm(why, dry)
    local d = GAME.load()
    if not d.armed then return {ok = false, rejected = true, nothing_to_do = true, error = 'it is not armed'} end
    if dry then return {ok = true, dry_run = true} end
    stand_down(d, tostring(why or 'asked'):sub(1, 60))
    GAME.save(d)
    return {ok = true, stage = 'disarmed'}
end

-- == The watcher ==

local CODE = {}                -- this load of the file: a newer one takes the loop over

local function fired_look(d, t)
    local a, g = d.fired, G()
    local gone = g.building(D().parts(d.site).support, 'Support') == nil
    if gone and not a.fell then a.fell = t - a.tick end
    if not a.killed and not a.other and try(g.beast_dead, a.beast) == true then
        -- the fall's kill: dead no sooner than it fell, and nothing else named by the game
        a.cause = GAME.death_cause(a.beast)
        if gone and (a.cause == nil or a.cause:gsub('_', '') == 'CAVEIN') then a.killed = t - a.tick else a.other = true end
    end
    local late = t - a.tick >= RESULT_TICKS
    if not (gone or a.killed or a.other or late) then
        -- the pull did not take: once more, then the support's own bit, each only while that same beast still
        -- stands there alone and the ground is whole
        local w = look(d.site)
        if w.ok and w.on == a.beast and w.folk == 0 and try(g.halted) == false and as_armed(d, a) and not spoilt(read, d.site) then
            if a.pulls == 1 and t - a.tick >= 10 then a.pulls = 2; g.pull(a.lever)
            elseif a.pulls == 2 and t - a.tick >= 20 then a.pulls = 3; g.trigger(a.support) end
        end
    end
    if not late and not (gone and (a.killed or a.other)) then return end
    a.done = t
    if a.killed then
        a.result, d.misses = 'killed', 0
        d.killed = type(d.killed) == 'table' and d.killed or {}
        table.insert(d.killed, {id = a.beast, name = a.name, tick = t, cause = a.cause})
        while #d.killed > KILLS_KEPT do table.remove(d.killed, 1) end
    elseif a.other then a.result = 'died otherwise'
    else a.result, d.misses = gone and 'missed' or 'no fall', (d.misses or 0) + 1 end
    log(d, 'fall: ' .. a.result, {fell = a.fell, killed = a.killed, cause = a.cause, pulls = a.pulls, beast = a.beast})
    g.say(('the ambush on %s: %s'):format(tostring(a.name or 'a great beast'), a.result), a.result ~= 'killed')
end

-- One look. Returns the ticks to the next one, or nil to stop.
function beat(S)
    local d, t, g = GAME.load(), G().tick(), G()
    if type(d.site) ~= 'table' then return nil end
    if d.fired and not d.fired.done then
        fired_look(d, t)
        GAME.save(d)
        return NEAR_BEAT
    end
    local a = d.armed
    if not a and d.lidded then
        -- its walls ordered: whoever is behind them let out, until they stand (or none is ordered) and nobody is
        if try(g.halted) ~= false then return FAR_BEAT end
        step(false, true)
        d = GAME.load()
        local w, open = look(d.site), 0
        for _, c in ipairs(D().parts(d.site).lids) do if g.planned(c) then open = open + 1 end end
        if w.ok and w.room == 0 and (open == 0 or t - d.lidded >= LID_DAYS * DAY) then d.lidded = nil; GAME.save(d) end
        return d.lidded and FAR_BEAT or nil
    end
    if not a then return nil end
    if t < a.renewed or t - a.renewed >= RENEW_TICKS then
        stand_down(d, 'the brain no longer asks for it')
        GAME.save(d)
        return nil
    end
    if try(g.halted) ~= false then S.held = 'the AI is halted'; return FAR_BEAT end
    local w = look(d.site)
    S.near, S.held = w.near, nil
    if not w.ok then S.held = 'the units can\'t be read'; return NEAR_BEAT end
    local slow = not S.slow or t < S.slow or t - S.slow >= SLOW_EVERY
    if w.on or slow then
        local why, unread = spoilt(read, d.site)
        if unread then S.held = why; return w.near and NEAR_BEAT or FAR_BEAT end
        if why or not as_armed(d, a) then
            stand_down(d, why and 'the ground round it is not whole: ' .. why or 'its lever or its support is not the one that was armed')
            GAME.save(d)
            return nil
        end
    end
    if slow then S.slow = t end
    if w.on and w.folk > 0 then
        S.held = w.folk .. ' of the fort\'s in it'
        if not S.said or t - S.said >= DAY then S.said = t; log(d, 'held: ' .. S.held); GAME.save(d) end
    elseif w.on then
        d.armed = nil
        d.fired = {tick = t, beast = w.on, name = w.name, pulls = 1, pull_ok = g.pull(a.lever), lever = a.lever, support = a.support}
        log(d, 'pulled', {beast = w.on, ok = d.fired.pull_ok})
        GAME.save(d)
        return NEAR_BEAT
    end
    return w.near and NEAR_BEAT or FAR_BEAT
end

function watch_start()
    local S = dfhack[WATCH_KEY]
    if type(S) ~= 'table' or S.code ~= CODE then S = {code = CODE}; dfhack[WATCH_KEY] = S end
    if S.timer and (not dfhack.timeout_active or try(dfhack.timeout_active, S.timer) ~= nil) then return false end
    local function tick()
        S.timer = nil
        if dfhack[WATCH_KEY] ~= S then return end
        local ok, n = (dfhack.ai_watched or pcall)(function() return beat(S) end, 'ambush')
        S.beats, S.last = (S.beats or 0) + 1, try(G().tick)
        S.error = not ok and tostring(n):sub(1, 160) or nil
        if not ok then n = FAR_BEAT end
        if n then S.timer = dfhack.timeout(n, 'ticks', tick) end
    end
    S.timer = dfhack.timeout(NEAR_BEAT, 'ticks', tick)
    return true
end

function watch_stop()
    local S = dfhack[WATCH_KEY]
    dfhack[WATCH_KEY] = nil
    try(GAME.keep_off, nil)
    if type(S) == 'table' and S.timer and dfhack.timeout_active then pcall(dfhack.timeout_active, S.timer, nil) end
end

function resume()
    local d = GAME.load()
    GAME.keep_off(type(d.site) == 'table' and shell(d.site) or nil)
    if d.armed or d.lidded or (d.fired and not d.fired.done) then watch_start() end
end

-- == What others read ==

function report()
    local d, t = GAME.load(), G().tick()
    local out = {state = 'none', misses = d.misses, killed = d.killed}
    if type(d.site) ~= 'table' then
        if d.refused then
            out.state, out.why = 'refused', d.refused.why
            out.retry_ticks = math.max(0, REFUSED_RETRY - (t - d.refused.tick))
        end
        return out
    end
    local s = d.site
    out.mechanisms, out.tables = try(G().mechanisms), try(BA().GAME.tables)      -- (a walk over the items: only with a site)
    try(GAME.keep_off, shell(s))
    out.stair, out.log = D().cell(s, 0, 0, LEVELS), {}
    for i = math.max(1, #(d.log or {}) - 5), #(d.log or {}) do table.insert(out.log, d.log[i]) end
    out.given_up = (d.misses or 0) >= MISSES_MAX or nil
    local S = dfhack[WATCH_KEY]
    if type(S) == 'table' then out.watch = {beats = S.beats, last = S.last, near = S.near, held = S.held, error = S.error} end
    local f = facts(d)
    out.state, out.stage, out.wait = f.job.stage == 'ready' and 'ready' or 'building', f.job.stage, f.job.wait
    out.trapped = f.job.stage == 'open_lids' and (f.who.room or 0) > 0 or nil
    if d.fired then
        out.fired = {beast = d.fired.beast, name = d.fired.name, result = d.fired.result, fell_ticks = d.fired.fell,
                     killed_ticks = d.fired.killed, cause = d.fired.cause, pulls = d.fired.pulls}
        if not d.fired.done then out.state = 'fired'; return out end
        if t - d.fired.done < CLEAN_AFTER then out.state = 'resting'; return out end
    end
    local why, unread = spoilt(read, s)
    if why and not unread then out.state, out.why = 'spoilt', why; return out end
    if d.armed then
        out.armed, out.renewed_ticks = true, t - d.armed.renewed
        if out.state == 'ready' then out.state = 'armed' end
    elseif out.state == 'ready' then out.arm_why = arm_why(d, f) end
    return out
end

-- the bench's facts: ready only once armed; which of these units are in the pit
function bench(units)
    local r, d = report(), GAME.load()
    r.state = r.state == 'armed' and 'ready' or r.state == 'ready' and 'not armed' or r.state
    r.inside = type(d.site) == 'table' and look(d.site, units).in_pit or {}
    return r
end
