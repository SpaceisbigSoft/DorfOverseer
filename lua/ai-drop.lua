-- ai-drop (0.106): the Drop. A great beast in the first cavern is lured onto
-- prepared tiles of the AI's own cavern way (ai-cavern-way: stair, drawbridge
-- on the tunnel's first tile, tunnel, door) and a slab of rock falls on it.
--
--   side view, i = tiles along the tunnel from the stair (i 0)
--   z+3   natural rock (checked, never touched)
--   z+2   stair | lid | gap | F  F  F  P | far gap | rock     F, P: the slab, a dug floor
--   z+1   stair | lid |  .  | .  .  .  S |    .    | rock     S: a support under P, on the lever
--   z     stair | B1  | bait| K  K  K  . |   ...tunnel...  door | cavern
--   z-1, z-2    natural rock (checked: nothing opens below)
--
-- Both rooms are dug off the stair, behind B1 (the fort's side). Every slab
-- tile's neighbour on z+2 is channelled away, the gap last, so only S holds
-- it. The lids are constructed walls: once they stand the rooms are cut off
-- from the stair too, and the hole a fall leaves in the tunnel's roof leads
-- nowhere. B1 raised is the inner barrier; nothing here ever lowers it for a
-- beast: a miss costs a slab, no more.
--
-- Wiki (Cave-in, Support; unchecked in 53.17): a fall kills any creature under
-- it, whatever its size; diagonals hold nothing; a support holds the tile over
-- it and that tile's neighbours.
--
-- Everything is one small step at a time, each judged by the MAP, not by what
-- was asked (todo): a step that failed, or a slab that fell, is simply found
-- missing again, and the same list builds it anew (the second slab is of
-- constructed floors). The brain asks for the steps (planner_drop).
--
-- Armed only by its action, with every fact read and good (arm_why). Then the
-- watcher looks every NEAR_BEAT ticks: the beast on K, nobody of the fort's in
-- the danger zone, B1 up: the lever is pulled at once (ai-gates pull_instant).
-- It disarms itself when a fact goes bad, after ARMED_MAX, and when the brain
-- has not renewed it for RENEW_TICKS (the switch turned off, no brain).
--
--   plan_site(read, forbid, way)   pure: where it fits, or nil and why
--   todo(read, site, b)            pure: the next stage by what stands
--   arm_why(f), verdict(f)         pure: why not armed; pull or not
--   step, arm, disarm, keep        the actions; report() the section
--   held_open()                    the way's door while armed (for ai-lure held_open)
--@ module = true

SITE_KEY = 'ai-overseer/drop'
WATCH_KEY = 'ai_drop_watch'
LEVER_NAME = 'AI drop lever'
BAIT_ZONE = 'AI drop bait'
KILL = 3                       -- kill tiles
PAST = 5                       -- the tunnel's tiles from the first kill tile: K K K P gap... and one of rock
DEPTH_BELOW = 2                -- levels of rock wanted under the tunnel
NEAR_BEAT, FAR_BEAT = 5, 50    -- ticks between looks, a beast within WATCH_TILES or not
WATCH_TILES = 40
SLOW_EVERY = 100               -- ticks between the costlier looks
DAY = 1200
ARMED_MAX = 28 * DAY
REST = 14 * DAY                -- after an arming nothing came to
RENEW_TICKS = 3 * DAY
CLEAN_AFTER = 3 * DAY          -- the dust and what the beast left, before anyone goes in
RESULT_TICKS = 600
WORK_MAX = 3 * DAY             -- the way's hatch open for the builders at a stretch
WORK_REST = DAY
DANGER_TILES = 25
REFUSED_RETRY = 28 * DAY
MISSES_MAX = 3                 -- falls that killed nothing: then no more are built
STALL_DAYS = 30
LOG_KEEP = 20
local NATURAL = {STONE = true, MINERAL = true, SOIL = true, LAVA_STONE = true}
local HOLE = {EMPTY = true, RAMP_TOP = true}
local NB = {{-1, -1}, {0, -1}, {1, -1}, {-1, 0}, {1, 0}, {-1, 1}, {0, 1}, {1, 1}}

local function U() return reqscript('ai-util') end
local function B() return reqscript('ai-builder') end
local function CW() return reqscript('ai-cavern-way') end
local function G() return reqscript('ai-gates') end
local function L() return reqscript('ai-lure') end
local function okey(x, y, z) return ('%d,%d,%d'):format(x, y, z) end
-- (0.109 perf) for the tile reads: reqscript goes to the disk at every call (see ai-bait)
local KEPT = {}
local function kept(name) local m = KEPT[name]; if not m then m = reqscript(name); KEPT[name] = m end return m end
local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end

-- == The site (pure: tiles through read and forbid only) ==

-- the tile i along the tunnel, s to its side, dz levels over it
function cell(s, i, side, dz)
    return {x = s.x + s.dx * i - s.dy * side, y = s.y + s.dy * i + s.dx * side, z = s.z + dz, i = i, s = side, dz = dz}
end

-- the room's tiles on one level: the line from the lid to the far gap, a row each side of the slab
local function foot(s, dz)
    local out = {}
    for i = 1, s.k + KILL + 1 do table.insert(out, cell(s, i, 0, dz)) end
    for i = s.k, s.k + KILL do
        table.insert(out, cell(s, i, 1, dz))
        table.insert(out, cell(s, i, -1, dz))
    end
    return out
end

-- every named part of a site {x, y, z, dx, dy, k, length}
function parts(s)
    local p = {deck = foot(s, 1), upper = foot(s, 2), slab = {}, ring = {}, kill = {}, tunnel = {},
               lids = {cell(s, 1, 0, 1), cell(s, 1, 0, 2)}, gap = cell(s, s.k - 1, 0, 2),
               support = cell(s, s.k + KILL, 0, 1), bait = cell(s, s.k - 1, 0, 0)}
    for i = s.k, s.k + KILL do table.insert(p.slab, cell(s, i, 0, 2)) end
    for i = s.k, s.k + KILL - 1 do table.insert(p.kill, cell(s, i, 0, 0)) end
    -- far end first: a miner's way back is over the slab's near end
    table.insert(p.ring, cell(s, s.k + KILL + 1, 0, 2))
    for i = s.k + KILL, s.k, -1 do
        table.insert(p.ring, cell(s, i, 1, 2))
        table.insert(p.ring, cell(s, i, -1, 2))
    end
    for i = 1, s.length do table.insert(p.tunnel, cell(s, i, 0, 0)) end
    return p
end

-- why a tile is not sound, untouched natural rock, or nil
local function not_rock(t)
    if not t then return 'a tile that can\'t be read' end
    if t.shape ~= 'WALL' or not NATURAL[t.material] then return 'not solid natural rock' end
    if t.liquid or t.magma then return 'water or magma' end
    if t.aquifer then return 'an aquifer' end
    if t.warm then return 'warm stone' end
    if t.feature then return 'the cavern\'s own wall' end
    if t.outside then return 'open to the sky' end
    if t.designated or t.building then return 'a dig mark or a building' end
    return nil
end

local function at_text(c) return (' at x%d y%d z%d'):format(c.x, c.y, c.z) end

local function site_fault(read, forbid, s)
    local room = {}
    for dz = 1, 2 do
        for _, c in ipairs(foot(s, dz)) do room[okey(c.x, c.y, c.z)] = c end
        local st = cell(s, 0, 0, dz)
        room[okey(st.x, st.y, st.z)] = false      -- the way's own stair
    end
    for _, c in pairs(room) do
        if c then
            local why = not_rock(read(c.x, c.y, c.z))
            if why then return why .. at_text(c) end
            why = forbid and forbid(c.x, c.y, c.z)
            if why then return 'the dig guard refuses it: ' .. tostring(why) .. at_text(c) end
            -- nothing in use beside it, nor over it
            for _, n in ipairs(NB) do
                local x, y = c.x + n[1], c.y + n[2]
                if room[okey(x, y, c.z)] == nil then
                    why = not_rock(read(x, y, c.z))
                    if why then return why .. ' beside the room' .. at_text({x = x, y = y, z = c.z}) end
                end
            end
            if c.dz == 2 then
                why = not_rock(read(c.x, c.y, c.z + 1))
                if why then return why .. ' over the room' .. at_text({x = c.x, y = c.y, z = c.z + 1}) end
            end
        end
    end
    -- under the slab: rock beside and below the tunnel, so the fall stops there and opens nothing
    for i = s.k - 1, s.k + KILL + 1 do
        local t = cell(s, i, 0, 0)
        local r = read(t.x, t.y, t.z)
        if not r then return 'a tile that can\'t be read' .. at_text(t) end
        if r.shape == 'WALL' or HOLE[r.shape] or r.liquid then return 'the tunnel is not dug floor' .. at_text(t) end
        if r.building then return 'a building on the tunnel\'s tile' .. at_text(t) end
        for side = -1, 1 do
            for dz = side == 0 and -1 or 0, -DEPTH_BELOW, -1 do
                local c = cell(s, i, side, dz)
                local why = not_rock(read(c.x, c.y, c.z))
                if why then return why .. (dz == 0 and ' beside the tunnel' or ' under the tunnel') .. at_text(c) end
            end
        end
    end
    return nil
end

-- way: ai-cavern-way's plan. {x, y, z, dx, dy, k, length} (k: the first kill tile) or nil and why.
function plan_site(read, forbid, way)
    if type(way) ~= 'table' or type(way.top) ~= 'table' or type(way.tunnel) ~= 'table' or type(way.dir) ~= 'table' then
        return nil, 'no cavern way'
    end
    local n = #way.tunnel
    local z = tonumber(way.bottom_z)
    if not z or way.top.z < z + 3 then return nil, 'the way\'s stair has no two levels over its tunnel' end
    if n < 3 + PAST then return nil, ('the way\'s tunnel is %d tiles long (it takes %d)'):format(n, 3 + PAST) end
    local why
    for k = 3, n - PAST do
        local s = {x = way.top.x, y = way.top.y, z = z, dx = way.dir[1], dy = way.dir[2], k = k, length = n}
        local bad = site_fault(read, forbid, s)
        if not bad then return s end
        why = why or bad
    end
    return nil, why
end

-- == The next step, by what stands (pure) ==

local function kind_of(t)
    if not t then return nil end
    if t.shape == 'WALL' then return t.material == 'CONSTRUCTION' and 'built_wall' or 'rock' end
    if HOLE[t.shape] then return 'hole' end
    return 'floor'
end

-- b: {support, lever = nil | 'planned' | 'built', linked, linking, lids = {planned flags}, in_room (citizens
-- in the rooms), on_slab, shaft (the deck under the slab opened first), planned(cell) (a construction ordered)}. {stage, cells, wait (under way)}
function todo(read, s, b)
    local p = parts(s)
    local lids, open_lids, planned = 0, {}, 0
    for i, c in ipairs(p.lids) do
        local t = read(c.x, c.y, c.z)
        if not t then return {stage = 'unread', wait = true} end
        if kind_of(t) == 'built_wall' then
            lids = lids + 1
            c.marked = t.designated
            table.insert(open_lids, c)
        elseif b.lids and b.lids[i] then planned = planned + 1 end
    end
    local function lists(cells, want)      -- the cells not yet `want`: {to order}, marked ones
        local out, marked = {}, 0
        for _, c in ipairs(cells) do
            local t = read(c.x, c.y, c.z)
            local k = kind_of(t)
            if not k then return nil end
            if not want[k] then
                if t.designated then marked = marked + 1 else
                    c.built = t.material == 'CONSTRUCTION' or nil
                    table.insert(out, c)
                end
            end
        end
        return out, marked
    end
    local function stage(name, cells, marked)
        if not cells then return {stage = 'unread', wait = true} end
        if #cells > 0 then return {stage = name, cells = cells} end
        if (marked or 0) > 0 then return {stage = name, wait = true} end
    end
    local function unlid(why)
        local want = {}
        for _, c in ipairs(open_lids) do if not c.marked then table.insert(want, c) end end
        return {stage = 'open_lids', cells = want, wait = #want == 0 or nil, why = why}
    end
    -- never sealed in: whoever is in a lidded room first
    if (b.in_room or 0) > 0 and lids > 0 then return unlid('someone is shut in the room') end

    local DUG = {floor = true, hole = true, built_wall = true}
    local both = {}
    for _, l in ipairs({p.deck, p.upper}) do for _, c in ipairs(l) do table.insert(both, c) end end
    local r = stage('dig', lists(both, DUG))
    if r then return r end

    -- everything the slab needs
    local FLOOR, OPEN = {floor = true}, {hole = true}
    local solid = {}               -- deck tiles that must be floor (the lids' own aside)
    local shaft = {}
    for _, c in ipairs(p.deck) do
        local under = c.s == 0 and c.i >= s.k and c.i < s.k + KILL
        if c.i > 1 and not (under and b.shaft) then table.insert(solid, c) end
        if under and b.shaft then table.insert(shaft, c) end
    end
    local need
    local missing = lists(solid, FLOOR)
    local gap = kind_of(read(p.gap.x, p.gap.y, p.gap.z))
    local slab = lists(p.slab, FLOOR)
    if not (missing and slab and gap) then return {stage = 'unread', wait = true} end
    local ring, ringing = lists(p.ring, OPEN)
    if #missing > 0 then need = {stage = 'deck', cells = {missing[1]}}
    elseif (#slab > 0 or (b.on_slab or 0) > 0) and gap == 'hole' then need = {stage = 'gap_floor', cells = {p.gap}}
    elseif #slab > 0 then need = {stage = 'slab', cells = {slab[1]}}
    elseif b.support ~= 'built' then need = {stage = 'support', wait = b.support == 'planned' or nil, cells = {p.support}}
    elseif b.lever ~= 'built' then need = {stage = 'lever', wait = b.lever == 'planned' or nil}
    elseif not b.linked then need = {stage = 'link', wait = b.linking or nil}
    else
        need = stage('shaft', lists(shaft, OPEN)) or stage('ring', ring, ringing)
            or stage('cut', lists({p.gap}, OPEN))
    end
    if need then
        if lids > 0 then return unlid('the slab is not whole') end
        if need.cells and b.planned and (need.stage == 'deck' or need.stage == 'gap_floor' or need.stage == 'slab')
                and b.planned(need.cells[1]) then
            need.wait = true
        end
        return need
    end
    if lids < #p.lids then
        if lids + planned >= #p.lids then return {stage = 'lid', wait = true} end
        local cells = {}
        for i, c in ipairs(p.lids) do
            if kind_of(read(c.x, c.y, c.z)) ~= 'built_wall' and not (b.lids and b.lids[i]) then table.insert(cells, c) end
        end
        return {stage = 'lid', cells = cells}
    end
    return {stage = 'ready'}
end

-- Why it is not armed now, or nil. Every fact must be read (nil is no).
function arm_why(f)
    if f.stage ~= 'ready' then return 'it is not built (' .. tostring(f.stage) .. ')' end
    if f.barrier ~= true then return 'the inner barrier is not proven shut' end
    if type(f.below) ~= 'number' then return 'the citizens in the caverns can\'t be counted' end
    if f.below > 0 then return f.below .. ' citizen(s) are in the caverns' end
    if type(f.zone) ~= 'number' then return 'who stands in the tunnel can\'t be read' end
    if f.zone > 0 then return f.zone .. ' of the fort\'s are in the tunnel or the rooms' end
    if f.lever_ok ~= true then return 'its lever does not work the support alone' end
    if not f.beast then return 'no great beast in its cavern' end
    if not f.bait then return 'no bait: no spare animal and no table' end
    if (f.rest or 0) > 0 then return ('it rests %d more day(s)'):format(math.max(1, f.rest // DAY)) end
    return nil
end

-- The watcher's look: 'pull', 'disarm' (and why), 'hold' (and why) or 'wait'
function verdict(f)
    if f.ok ~= true or type(f.folk) ~= 'number' then return 'hold', 'the units can\'t be read' end
    -- (first of all: a beast under the slab is the more to be killed with the barrier in doubt)
    if f.on and f.folk == 0 and f.support == true then return 'pull' end
    if f.barrier ~= true then return 'disarm', 'the inner barrier is not proven shut' end
    if f.on then return 'hold', f.folk > 0 and (f.folk .. ' of the fort\'s in the danger zone') or 'the support is gone' end
    if f.folk > 0 then return 'disarm', f.folk .. ' of the fort\'s in the danger zone' end
    return 'wait'
end

-- == The game (tests replace GAME's functions) ==

GAME = {}
function GAME.tick() return U().abs_tick() end
function GAME.halted() return reqscript('ai-status').is_halted() end
function GAME.read(x, y, z) return try(function() return kept('ai-builder').tile_info(x, y, z) end) end
function GAME.forbid(x, y, z)
    local ok, why = pcall(function() return kept('ai-util').dig_forbidden(x, y, z) end)
    if not ok then return 'the dig guard could not be asked' end
    return why
end
function GAME.load() local d = U().site_get(SITE_KEY, {}); return type(d) == 'table' and d or {} end
function GAME.save(d) U().site_put(SITE_KEY, d, true) end
function GAME.way() return U().site_get(CW().SITE_KEY, {}) end
function GAME.way_status(way) return CW().status(way) end
function GAME.say(text, bad)
    pcall(function() dfhack.gui.showAnnouncement('AI Overseer: ' .. text, bad and COLOR_LIGHTRED or COLOR_YELLOW, true) end)
end

function GAME.building(p, kind)
    local b = try(dfhack.buildings.findAtTile, xyz2pos(p.x, p.y, p.z))
    if not b or try(function() return df.building_type[b:getType()] end) ~= kind then return nil end
    if kind == 'Trap' and try(function() return b.trap_type == df.trap_type.Lever end) ~= true then return nil end
    return {id = b.id, built = try(function() return b:getBuildStage() >= b:getMaxBuildStage() end) == true}
end
-- a construction ordered on the tile and not yet built
function GAME.planned(p) return GAME.building(p, 'Construction') ~= nil end

function GAME.dig(cells, text, dry)
    local a, rel = cells[1], {}
    for _, c in ipairs(cells) do table.insert(rel, {x = c.x - a.x, y = c.y - a.y, text = text}) end
    return (B().qf_try('dig', rel, a.z, a.x, a.y, dry, #rel, false))
end
function GAME.build(text, p, mode)
    mode = mode or 'build'
    return (B().qf_try(mode, {{x = 0, y = 0, text = text}}, p.z, p.x, p.y, false, 1, false))
end
function GAME.unbuild(p)
    return try(function() return dfhack.constructions.designateRemove(xyz2pos(p.x, p.y, p.z)) end) == true
end

function GAME.mechanisms() return try(function() return G().free_mechanism_count(30) end) end
function GAME.lever_spot(s)
    local starts = {}
    for _, u in ipairs(U().citizens(true)) do table.insert(starts, {x = u.pos.x, y = u.pos.y, z = u.pos.z}) end
    return G().lever_spot(starts, cell(s, s.k, 0, 0))
end
-- what the lever works: {target ids}
function GAME.lever_targets(id) return G().lever_targets(G().lever_links(), id) end
function GAME.linking(id)
    return try(function()
        for _, j in ipairs(df.building.find(id).jobs) do
            if j.job_type == df.job_type.LinkBuildingToTrigger then return true end
        end
        return false
    end) == true
end
function GAME.link(lever, support)
    -- (ai-gates links gates: a support is let through for this one call)
    local g = G()
    local t = g.LINK_TARGETS
    local had = t and t.Support
    if t then t.Support = true end
    local ok, r = pcall(g.link_lever, lever, support, false)
    if t then t.Support = had end
    return ok and r or {ok = false, error = tostring(r):sub(1, 160)}
end
function GAME.name_lever(id) pcall(function() df.building.find(id).name = LEVER_NAME end) end
function GAME.pull(id) return G().pull_instant(id) end
-- the support falls when this bit is set (df building_support_flag); a pull that did not take is made good here
function GAME.trigger(id)
    return pcall(function() df.building.find(id).support_flags.triggered = true end)
end

-- the drawbridge up and still, or the tunnel's plug standing: true, false, or nil (unread)
function GAME.barrier(way)
    local up = try(function()
        local f = df.building.find(way.bridge_id).gate_flags
        return f.raised and not f.raising and not f.lowering
    end)
    if up == true then return true end
    local plug = try(function() return reqscript('ai-cavern-plug').look(way) end)
    if type(plug) == 'table' and plug.built and not plug.removing then return true end
    return up
end

function GAME.units() return df.global.world.units.active end
function GAME.pos(u) return u.pos.x, u.pos.y, u.pos.z end
-- true / false, throwing when it can't be read (the caller counts that as unread)
function GAME.dead(u) return dfhack.units.isDead(u) end
function GAME.great(u)
    return dfhack.units.isGreatDanger(u) and not (u.flags1.caged or u.flags1.chained) and not GAME.folk(u)
end
function GAME.folk(u)
    local D = dfhack.units
    return D.isCitizen(u, true) or D.isResident(u, true) or D.isFortControlled(u) or D.isTame(u) or D.isMerchant(u)
        or D.isDiplomat(u) or D.isVisiting(u) or false
end
function GAME.beasts() return L().great_beasts() end
function GAME.below()
    local l = U().citizens(true)
    if type(l) ~= 'table' or #l == 0 then return nil end      -- a fort with no citizens read: unread
    return L().cavern_citizens().n
end
function GAME.dangers(p) return CW().dangers_near(p, DANGER_TILES) end
function GAME.sealed() return next(reqscript('ai-threats').load_state().sealed or {}) ~= nil end

-- can a citizen walk to the stair beside the room?
function GAME.reached(p)
    local function g(x, y, z) return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) end
    local want, n, all = g(p.x, p.y, p.z), 0, 0
    if want == 0 then return false end
    for _, u in ipairs(U().citizens(true)) do
        all = all + 1
        if g(u.pos.x, u.pos.y, u.pos.z) == want then n = n + 1 end
    end
    return n * 2 > all
end
function GAME.pull_hatch(way) return G().pull_instant(way.lever_id) end
function GAME.lock_door(id, locked)
    local b = df.building.find(id)
    if b then return U().lock_door(b, locked, 'lure') end      -- 'lure': the one opener the seal lets through
end
function GAME.hold_door(id, open) return reqscript('ai-feat-drop').hold_door(id, open) end
function GAME.door_locked(id) return try(function() return df.building.find(id).door_flags.forbidden end) end
function GAME.set_gate(open, why) return CW().set_gate(open, why, false) end

-- == The bait: a spare tame animal, else a table ==

-- (its handling in the game: ai-feat-drop, for this file's size)
local function F() return reqscript('ai-feat-drop') end
function GAME.tables() return reqscript('ai-bait').GAME.tables() end
function GAME.find_animal() return F().find_animal() end
function GAME.set_animal(id, p) return F().set_animal(id, p, BAIT_ZONE, GAME.build) end
function GAME.return_animal(b) return F().return_animal(b) end
-- true / false; an error or a unit no longer known: the caller counts it as alive
function GAME.death_cause(id) return df.death_type[df.incident.find(df.unit.find(id).counters.death_id).death_cause] end
function GAME.beast_dead(id) return dfhack.units.isDead(df.unit.find(id)) end
-- a floor tile by the top of the way's stair: where the squads wait, behind the hatch and B1
function GAME.post(top)
    for r = 1, 4 do
        for dy = -r, r do
            for dx = -r, r do
                if math.max(math.abs(dx), math.abs(dy)) == r then
                    local x, y = top.x + dx, top.y + dy
                    local t = GAME.read(x, y, top.z)
                    if t and t.shape == 'FLOOR' and not t.building and not t.liquid
                            and dfhack.maps.getWalkableGroup(xyz2pos(x, y, top.z)) ~= 0 then
                        return {x = x, y = y, z = top.z}
                    end
                end
            end
        end
    end
end
function GAME.animal_pos(id)
    local u = df.unit.find(id)
    if u and not dfhack.units.isDead(u) then return {x = u.pos.x, y = u.pos.y, z = u.pos.z} end
end

-- == What is so now ==

local function log(d, text, extra)
    d.log = type(d.log) == 'table' and d.log or {}
    local e = {tick = try(GAME.tick), text = text}
    for k, v in pairs(extra or {}) do e[k] = v end
    table.insert(d.log, e)
    while #d.log > LOG_KEEP do table.remove(d.log, 1) end
end

-- where a unit is by the site: 'kill', 'zone' (the danger zone), 'room', 'slab', 'stair' or nil
local function places(s)
    local at, p = {}, parts(s)
    for i = s.k - 1, s.k + KILL + 1 do      -- two tiles about the slab, on every level it touches
        for side = -2, 2 do
            for dz = -DEPTH_BELOW, 3 do
                local c = cell(s, i, side, dz)
                at[okey(c.x, c.y, c.z)] = 'zone'
            end
        end
    end
    for _, c in ipairs(p.tunnel) do at[okey(c.x, c.y, c.z)] = 'zone' end
    for _, l in ipairs({p.deck, p.upper}) do for _, c in ipairs(l) do at[okey(c.x, c.y, c.z)] = 'room' end end
    for _, c in ipairs(p.slab) do at[okey(c.x, c.y, c.z)] = 'slab' end
    for _, c in ipairs(p.kill) do at[okey(c.x, c.y, c.z)] = 'kill' end
    return at
end

-- One walk over the units: {ok, folk (the fort's in the danger zone, the bait aside), room, slab, stair,
-- on (a great beast's id on a kill tile), near (the nearest one's distance)}
function look(s, bait_id, top_z)
    local at = places(s)
    local kx, ky = s.x + s.dx * s.k, s.y + s.dy * s.k
    local r = {ok = true, folk = 0, room = 0, slab = 0, stair = 0}
    local ok, err = pcall(function()
        local n = 0
        for _, u in ipairs(GAME.units()) do
            n = n + 1
            local x, y, z = GAME.pos(u)
            local w = at[okey(x, y, z)]
            local d = math.max(math.abs(x - kx), math.abs(y - ky), math.abs(z - s.z))
            local stair = x == s.x and y == s.y and z >= s.z and z < (top_z or s.z)
            if (w or stair or d <= WATCH_TILES) and not GAME.dead(u) then
                if d <= WATCH_TILES and GAME.great(u) then
                    if not r.near or d < r.near then r.near, r.near_id = d, u.id end
                    if w == 'kill' then r.on = u.id end
                elseif (w or stair) and u.id ~= bait_id and GAME.folk(u) then
                    if stair then r.stair = r.stair + 1 else r.folk = r.folk + 1 end
                    if w == 'room' or w == 'slab' then r.room = r.room + 1 end
                    if w == 'slab' then r.slab = r.slab + 1 end
                end
            end
        end
        if n == 0 then error('no units') end
    end)
    if not ok then return {ok = false, error = tostring(err):sub(1, 120)} end
    return r
end

local function barrier(way) return try(GAME.barrier, way) end

-- the tunnel's far end closed too: the way's door locked, or its plug
local function mouth_shut(st)
    if type(st.plug) == 'table' and st.plug.built then return true end
    return st.door ~= nil and st.door.built == true and GAME.door_locked(st.door.id) == true
end

-- the buildings todo() asks about
local function standing(d, who)
    local s = d.site
    local p = parts(s)
    local sup = GAME.building(p.support, 'Support')
    local lev = d.lever and GAME.building(d.lever, 'Trap')
    local b = {support = sup and (sup.built and 'built' or 'planned') or nil, support_id = sup and sup.id,
               lever = lev and (lev.built and 'built' or 'planned') or nil, lever_id = lev and lev.id,
               in_room = who.room, on_slab = who.slab, shaft = d.shaft == true, lids = {}, planned = GAME.planned}
    for i, c in ipairs(p.lids) do b.lids[i] = GAME.planned(c) end
    if b.support == 'built' and b.lever == 'built' then
        b.targets = try(GAME.lever_targets, lev.id)
        for _, id in ipairs(b.targets or {}) do if id == sup.id then b.linked = true end end
        b.linking = not b.linked and GAME.linking(lev.id) or nil
    end
    return b
end

local function layer_beast(way)
    local best
    for _, r in ipairs(try(GAME.beasts) or {}) do
        if r.cavern and not r.caged and r.z and r.z >= (way.z_bottom or way.plan.bottom_z)
                and r.z <= (way.z_top or way.plan.bottom_z) then
            local p = way.plan.door
            local dist = math.max(math.abs(r.x - p.x), math.abs(r.y - p.y))
            if not best or dist < best.d then best = {id = r.id, name = r.name, kind = r.kind, d = dist, x = r.x, y = r.y, z = r.z} end
        end
    end
    return best
end

-- the lever and the support as they were armed, the lever working nothing else
local function as_armed(d, a)
    local ok, b = pcall(standing, d, {})
    return ok and b.support == 'built' and b.support_id == a.support and b.lever == 'built' and b.lever_id == a.lever
        and b.linked == true and #b.targets == 1
end

local function bait_table(s)
    local t = GAME.building(parts(s).bait, 'Table')
    return t and t.built and t or nil
end

local function facts(d, way)
    local who = look(d.site, d.armed and d.armed.bait and d.armed.bait.id, way.plan.top.z)
    if not who.ok then return {stage = 'unread', who = who, job = {stage = 'unread', wait = true}} end
    local b = standing(d, who)
    local job = todo(GAME.read, d.site, b)
    local f = {stage = job.stage, job = job, who = who, b = b, zone = who.folk, barrier = barrier(way),
               below = try(GAME.below),
               lever_ok = b.linked == true and type(b.targets) == 'table' and #b.targets == 1}
    f.rest = math.max(0, (d.rest_until or 0) - GAME.tick())
    if job.stage ~= 'ready' then return f end      -- (the rest walks the units again: only when it is asked)
    f.beast = layer_beast(way)
    f.bait = (d.bait_kind ~= 'table' and try(GAME.find_animal)) and 'animal' or bait_table(d.site) and 'table' or nil
    return f
end

-- == The actions ==

local function wait(why, extra)
    local r = {ok = false, rejected = true, waiting = true, nothing_to_do = true, error = why}
    for k, v in pairs(extra or {}) do r[k] = v end
    return r
end

local function way_ready()
    local way = GAME.way()
    if type(way) ~= 'table' or type(way.plan) ~= 'table' or not way.bridge_id then
        return nil, 'the cavern way and its drawbridge are not built'
    end
    local st = GAME.way_status(way)
    if not (st.bridge and st.bridge.built and st.bridge_linked) then
        return nil, 'the cavern way\'s drawbridge does not work (' .. tostring(st.state) .. ')'
    end
    return way, st
end

-- The hatch over the stair let down again once the builders' work is done, a
-- danger is near or it was long open; never on anybody still below it.
local function close_hatch(d, way, st, who, why)
    if not d.hatch then return false end
    if st.hatch_closed or way.open_for then d.hatch = nil; return true end     -- shut by the way, or its own job's now
    if not who.ok or who.room > 0 or who.stair > 0 then return false end
    if not GAME.pull_hatch(way) then return false end
    d.hatch, d.hatch_rest = nil, GAME.tick() + (why == 'long' and WORK_REST or 0)
    return true
end

-- nil when the builders can get to the room (the hatch opened for them), else what is waited for.
-- B1 stays up all the while.
local function let_in(d, way, st, dry)
    local near = try(GAME.dangers, way.plan.door)
    if not near then return wait('the dangers by the way could not be read') end
    if #near > 0 then return wait(tostring(near[1].name) .. ' is near the cavern way: the Drop\'s builders wait') end
    if try(GAME.reached, cell(d.site, 0, 0, 1)) then return nil end
    if try(GAME.sealed) ~= false then return wait('the seal holds the way\'s hatch: the Drop\'s builders wait') end
    if barrier(way) ~= true then return wait('the way\'s drawbridge is down: the hatch is not opened for the Drop\'s builders') end
    local t = GAME.tick()
    if t < (d.hatch_rest or 0) then return wait('the hatch was open for days: shut for a while') end
    if st.gate == 'pulling' then return wait('the way\'s gate is being pulled') end
    if not st.hatch_closed then return nil end
    if dry then return nil end
    if not GAME.pull_hatch(way) then return {ok = false, error = 'the way\'s hatch would not open for the Drop\'s builders'} end
    d.hatch = {tick = t}
    GAME.save(d)
    watch_start()
    return nil
end

-- The way's door, left locked, given back when no beast is about
function free_door(d, way, st)
    if not d.door_held or d.armed or d.table_open or not st then return false end
    if layer_beast(way) or try(GAME.sealed) ~= false then return false end
    if st.door then
        try(GAME.lock_door, st.door.id, false)
        if GAME.door_locked(st.door.id) == true then return false end      -- (0.117: still locked: tried again)
    end
    d.door_held = nil
    GAME.save(d)
    return true
end

-- Citizens behind the walls: down with them, B1 being up and no seal on, the
-- hatch is opened whatever is near (never sealed in). nil: nobody is; else whether anything was done.
local function let_out(d, dry)
    if type(d.site) ~= 'table' or d.armed then return nil end
    local who = look(d.site)
    if not who.ok or who.room == 0 then return nil end
    local shut, done = false, false
    local way, st = way_ready()
    if way and d.way ~= way.started then way, st = nil, nil end      -- (0.117) another way by now: its door and hatch are not this room's
    local stands, open_roof = false, false
    for _, c in ipairs(parts(d.site).lids) do stands = stands or kind_of(GAME.read(c.x, c.y, c.z)) == 'built_wall' end
    if not stands then return nil end
    for _, c in ipairs(parts(d.site).deck) do open_roof = open_roof or kind_of(GAME.read(c.x, c.y, c.z)) == 'hole' end
    -- (0.117) the tunnel's roof open: its far end shut first; one it can't be shut on, and a danger there: the wall stays till that is gone
    if open_roof and not (way and mouth_shut(st)) then
        if dry then return true end
        if way and st.door and st.door.built and try(GAME.below) == 0 then try(GAME.lock_door, st.door.id, true); d.door_held = true; GAME.save(d) end
        if not (way and mouth_shut(st)) then
            -- (the way's drawbridge broken, or no way at all: still looked at, or whoever is inside stayed there for good)
            local w = way or try(GAME.way)
            local near = try(GAME.dangers, type(w) == 'table' and w.started == d.way and type(w.plan) == 'table' and w.plan.door or cell(d.site, 0, 0, 0))
            if type(near) ~= 'table' or #near > 0 then return false end
        end
    end
    for _, c in ipairs(parts(d.site).lids) do
        local tl = GAME.read(c.x, c.y, c.z)
        if kind_of(tl) == 'built_wall' then
            shut = true
            if not tl.designated then done = dry or GAME.unbuild(c) or done end
        end
    end
    if not shut then return nil end
    if way and st.hatch_closed and try(GAME.reached, cell(d.site, 0, 0, 1)) == false and barrier(way) == true
            and try(GAME.sealed) == false then
        if dry then done = true
        elseif GAME.pull_hatch(way) then d.hatch, done = {tick = GAME.tick()}, true end
    end
    if done and not dry then log(d, 'let out'); GAME.save(d); watch_start() end
    return done
end

local DIG = {dig = 'd', ring = 'h', shaft = 'h'}
local BUILD = {deck = 'Cf', gap_floor = 'Cf', slab = 'Cf', support = 'S', lid = 'Cw'}

-- a = {shaft, bait = 'animal' | 'table'}: the next step of finding, building, cleaning up or building again
function step(a, dry)
    a = a or {}
    local d = GAME.load()
    local t = GAME.tick()
    if d.armed then return wait('it is armed') end
    if d.fired and not d.fired.done then return wait('it has just fallen') end
    local out = let_out(d, dry)
    if out ~= nil then
        if out then return {ok = true, dry_run = dry or nil, stage = 'open_lids'} end
        return wait('the wall is coming down for whoever is in the room')
    end
    if d.fired and t - d.fired.done < CLEAN_AFTER then return wait('it fell: nobody goes in for a while') end
    if (d.misses or 0) >= MISSES_MAX then
        if not dry then
            local w, ws = way_ready()
            if w then free_door(d, w, ws) end
        end
        return {ok = false, rejected = true, given_up = true, error = d.misses .. ' falls killed nothing: no more are built'}
    end
    local way, st = way_ready()
    if not way then return wait(st) end
    if type(d.site) ~= 'table' or d.way ~= way.started then
        if d.refused and d.refused.way == way.started and t - d.refused.tick < REFUSED_RETRY then
            return {ok = false, rejected = true, refused = true, error = 'no place for it: ' .. tostring(d.refused.why)}
        end
        local s, why = plan_site(GAME.read, GAME.forbid, way.plan)
        if not s then
            if not dry then d = {refused = {why = why, tick = t, way = way.started}, log = d.log}; GAME.save(d) end
            return {ok = false, rejected = true, refused = true, error = 'no place for it: ' .. tostring(why)}
        end
        if dry then return {ok = true, dry_run = true, stage = 'site', site = s} end
        d = {site = s, way = way.started, started = t, log = d.log, post = try(GAME.post, way.plan.top)}
        log(d, 'site found', {k = s.k})
        GAME.save(d)
        return {ok = true, stage = 'site', site = s}
    end
    if not dry and t - (d.asked or 0) >= DAY // 2 then d.asked = t; GAME.save(d) end
    d.shaft, d.bait_kind = a.shaft == true or nil, a.bait == 'table' and 'table' or nil
    local f = facts(d, way)
    local job = f.job
    if not dry and d.stage ~= job.stage then d.stage, d.since = job.stage, t; GAME.save(d) end
    if job.stage == 'unread' then return wait('the site or its units could not be read') end
    if job.stage == 'ready' then
        -- (not before: with the tunnel's roof open the way's door is what lets the builders in)
        if not dry then free_door(d, way, st) end
        if f.bait and not d.table_open then
            if not dry and d.hatch and close_hatch(d, way, st, f.who) then GAME.save(d) end
            return {ok = false, rejected = true, nothing_to_do = true, error = 'it is built'}
        end
        return bait_step(d, way, st, f, dry)
    end
    -- someone shut in is let out whatever else waits
    if not (job.stage == 'open_lids' and f.who.room > 0) then
        local w = let_in(d, way, st, dry)
        if w then return w end
    end
    if job.wait then return wait('its ' .. job.stage:gsub('_', ' ') .. ' is under way', {stage = job.stage}) end
    local p = parts(d.site)
    if job.stage == 'open_lids' and f.who.room == 0 then
        -- the tunnel's roof may be open: then the way must be shut at its far end too
        for _, c in ipairs(p.deck) do
            if c.i > 1 and kind_of(GAME.read(c.x, c.y, c.z)) ~= 'floor' and not mouth_shut(st) then
                return wait('the tunnel\'s roof is open and the way\'s door is not shut: the room stays walled')
            end
        end
    elseif job.stage == 'shaft' or job.stage == 'cut' then
        -- the last hold but the support goes: nobody on, under or beside the slab, the way shut at both ends
        if f.who.folk > 0 then return wait('someone is by the slab: the last cut waits') end
        if f.barrier ~= true then return wait('the way\'s drawbridge is down: the last cut waits') end
        if job.stage == 'shaft' and not mouth_shut(st) and not dry and st.door and st.door.built and try(GAME.below) == 0 then
            try(GAME.lock_door, st.door.id, true)            -- (0.117: nothing else locked it before a first slab; free_door gives it back)
            d.door_held = true
            GAME.save(d)
        end
        if job.stage == 'shaft' and not mouth_shut(st) then return wait('the way\'s door is not locked: the roof is not opened') end
    elseif job.stage == 'lid' and f.who.room > 0 then
        return wait('someone is in the room: its walls wait')
    end
    if dry then return {ok = true, dry_run = true, stage = job.stage, cells = job.cells and #job.cells or nil} end
    local ok, why = true, nil
    if DIG[job.stage] then
        local z = job.cells[1].z
        local cells = {}
        for _, c in ipairs(job.cells) do if c.z == z then table.insert(cells, c) end end
        ok = GAME.dig(cells, DIG[job.stage])
    elseif job.stage == 'cut' then
        ok = job.cells[1].built and GAME.unbuild(job.cells[1]) or (not job.cells[1].built and GAME.dig(job.cells, 'h'))
    elseif job.stage == 'open_lids' then
        for _, c in ipairs(job.cells) do ok = GAME.unbuild(c) and ok end
    elseif BUILD[job.stage] then
        for _, c in ipairs(job.cells) do ok = GAME.build(BUILD[job.stage], c) and ok end
    elseif job.stage == 'lever' then
        d.lever = GAME.lever_spot(d.site)
        if not d.lever then return {ok = false, rejected = true, error = 'no place in the fort for its lever'} end
        ok = GAME.build('Tl', d.lever)
    elseif job.stage == 'link' then
        local n = GAME.mechanisms()
        if (n or 0) < 2 then return wait('2 free mechanisms are needed for its link', {mechanisms = n or 0}) end
        GAME.name_lever(f.b.lever_id)
        local r = GAME.link(f.b.lever_id, f.b.support_id)
        ok, why = r.ok, r.error
    end
    if job.stage == 'lid' then d.lidded = t end          -- (0.117: one of the two taken is watched as well)
    if not ok then
        if d.lidded then GAME.save(d); watch_start() end
        return {ok = false, stage = job.stage, error = why or ('the game would not take its ' .. job.stage:gsub('_', ' '))}
    end
    log(d, job.stage)
    GAME.save(d)
    if d.lidded then watch_start() end
    return {ok = true, stage = job.stage}
end

-- No spare animal: a table. Its builders go in by the gate, the door locked.
function bait_step(d, way, st, f, dry)
    local s = d.site
    local t = GAME.building(parts(s).bait, 'Table')
    if d.table_open and t then return wait('the bait\'s table is being set') end      -- (the watcher shuts the gate)
    if not d.table_open and not st.closed then return wait('the way is open: the bait waits') end
    if GAME.tick() < (d.bait_rest or 0) then return wait('the bait\'s table was not built in days: it waits a while') end
    if try(GAME.sealed) ~= false or f.beast then return wait('no bait, and none is set with a beast in the caverns') end
    local near = try(GAME.dangers, way.plan.door)
    if not near or #near > 0 then return wait('a danger is near the way: the bait waits') end
    if (f.below or 1) > 0 then return wait('citizens are in the caverns: the bait waits') end
    if dry then return {ok = true, dry_run = true, stage = 'bait'} end
    -- (0.117) no table in store: the gate stays shut, the brain has one made
    if not t and try(GAME.tables) == 0 then return wait('no free table for the bait', {tables = 0}) end
    if st.closed then
        if not (st.door and st.door.built) then return wait('the way\'s door is not built: the bait waits') end
        local was = GAME.door_locked(st.door.id)
        try(GAME.lock_door, st.door.id, true)
        if GAME.door_locked(st.door.id) ~= true then return wait('the way\'s door did not lock: the bait waits') end
        local r = GAME.set_gate(true, 'lure')
        if not r.ok then
            if was ~= true then try(GAME.lock_door, st.door.id, false) end
            return r
        end
        d.table_open, d.door_held = GAME.tick(), true
        GAME.save(d)
        watch_start()
    end
    if not t and not GAME.build('t', parts(s).bait) then return {ok = false, error = 'the game would not place the bait\'s table'} end
    return {ok = true, stage = 'bait'}
end

local function set_bait(d)
    if d.bait_kind ~= 'table' then
        local id = try(GAME.find_animal)
        if id then
            local ok, b, why = pcall(GAME.set_animal, id, parts(d.site).bait)
            if ok and b then b.kind = 'animal'; return b end
            log(d, 'bait: ' .. tostring(ok and why or b):sub(1, 100))
        end
    end
    return bait_table(d.site) and {kind = 'table'} or nil
end

-- is the bait still there? (an animal: within a tile of its place)
local function bait_there(d)
    local b = d.armed.bait
    if type(b) ~= 'table' then return false end
    if b.kind == 'table' then return bait_table(d.site) ~= nil end
    local p, at = try(GAME.animal_pos, b.id), parts(d.site).bait
    return p ~= nil and p.z == at.z and math.max(math.abs(p.x - at.x), math.abs(p.y - at.y)) <= 1
end

function arm(dry)
    local d = GAME.load()
    if d.armed then return dry and {ok = true, dry_run = true} or keep() end
    if d.table_open then return wait('its bait is being set') end
    if type(d.site) ~= 'table' then return {ok = false, rejected = true, error = 'it is not built'} end
    if d.fired and (not d.fired.done or GAME.tick() - d.fired.done < CLEAN_AFTER) then return wait('it has just fallen') end
    local way, st = way_ready()
    if not way then return wait(st) end
    if d.way ~= way.started then return {ok = false, rejected = true, error = 'the cavern way is another one now'} end
    local f = facts(d, way)
    local why = arm_why(f)
    if why then return wait(why) end
    if dry then return {ok = true, dry_run = true, beast = f.beast} end
    if d.hatch then
        if not close_hatch(d, way, st, f.who) then return wait('the way\'s hatch is still open for its builders') end
        GAME.save(d)
    end
    local t = GAME.tick()
    local b = set_bait(d)
    if not b then GAME.save(d); return wait('no bait could be set') end
    d.armed = {tick = t, renewed = t, beast = f.beast.id, name = f.beast.name, bait = b,
               support = f.b.support_id, lever = f.b.lever_id, door = st.door and st.door.id or nil}
    if d.armed.door then try(GAME.lock_door, d.armed.door, false); try(GAME.hold_door, d.armed.door, true) end
    log(d, 'armed', {beast = f.beast.id, bait = b.kind})
    GAME.save(d)
    GAME.say(('the Drop is armed for %s'):format(tostring(f.beast.name)))
    watch_start()
    return {ok = true, stage = 'armed', beast = f.beast, bait = b.kind}
end

function keep()
    local d = GAME.load()
    if not d.armed then return {ok = false, rejected = true, nothing_to_do = true, error = 'it is not armed'} end
    d.armed.renewed = GAME.tick()
    GAME.save(d)
    watch_start()
    return {ok = true, stage = 'kept'}
end

local function stand_down(d, why, rest)
    local a = d.armed
    d.armed = nil
    if a.door then try(GAME.hold_door, a.door, false); try(GAME.lock_door, a.door, true); d.door_held = true end
    if type(a.bait) == 'table' and a.bait.id then try(GAME.return_animal, a.bait) end
    if rest then d.rest_until = GAME.tick() + rest end
    log(d, 'disarmed: ' .. why)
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

local CODE = {}               -- this load of the file: a newer one takes the loop over

local function fired_look(d, t)
    local a = d.fired
    local s = d.site
    local gone = GAME.building(parts(s).support, 'Support') == nil
    if gone and not a.fell then a.fell = t - a.tick end                      -- pull to fall, ticks
    if not a.killed and not a.other and try(GAME.beast_dead, a.beast) == true then
        -- (0.117) the fall's kill, as the ambush counts it: dead no sooner than it fell, and nothing else named by the game
        a.cause = try(GAME.death_cause, a.beast)
        if gone and (a.cause == nil or tostring(a.cause):gsub('_', '') == 'CAVEIN') then a.killed = t - a.tick else a.other = true end
    end
    if not gone and not a.killed and not a.other then
        -- the pull did not take: once more (DFHack's instant pull gives the lever's state, 0 then 1),
        -- then the support's own bit, each only while the beast is still under it and nobody else is
        local w = look(s, a.bait and a.bait.id)
        if w.ok and w.on and w.folk == 0 and try(GAME.halted) == false and as_armed(d, a) then
            if a.pulls == 1 and t - a.tick >= 10 then
                a.pulls = 2; GAME.pull(a.lever)
            elseif a.pulls == 2 and t - a.tick >= 20 then
                a.pulls = 3; GAME.trigger(a.support)
            end
        end
    end
    if t - a.tick < RESULT_TICKS and not (gone and (a.killed or a.other)) then return end
    a.done = t
    if a.other then
        a.result = 'died otherwise'
        if not gone then d.rest_until = t + DAY end
    elseif not gone then
        -- nothing fell: the trap stands as it was
        a.result = 'no fall'
        d.rest_until = t + DAY
    elseif a.killed then
        a.result = 'killed'
        d.kills, d.misses = (d.kills or 0) + 1, 0
    else
        a.result = 'missed'
        d.misses = (d.misses or 0) + 1
    end
    if a.door then try(GAME.hold_door, a.door, false); try(GAME.lock_door, a.door, true); d.door_held = true end
    if type(a.bait) == 'table' and a.bait.id then try(GAME.return_animal, a.bait) end
    log(d, 'fall: ' .. a.result, {fell = a.fell, killed = a.killed, pulls = a.pulls, beast = a.beast})
    GAME.say(('the Drop on %s: %s'):format(tostring(a.name), a.result), a.result ~= 'killed')
end

-- One look. Returns the ticks to the next one, or nil to stop.
function beat(S)
    local d = GAME.load()
    if type(d.site) ~= 'table' then return nil end
    local t = GAME.tick()
    if d.fired and not d.fired.done then
        fired_look(d, t)
        GAME.save(d)
        return NEAR_BEAT
    end
    local way = GAME.way()
    if type(way) ~= 'table' or type(way.plan) ~= 'table' then return nil end
    if d.armed then
        local a = d.armed
        local over = (t < a.renewed or t - a.renewed >= RENEW_TICKS) and 'the brain no longer asks for it'
            or d.way ~= way.started and 'the cavern way is another one now'
        if over then
            stand_down(d, over)
            GAME.save(d)
            return FAR_BEAT
        end
        -- halted: nothing falls. The barrier stands without us
        if try(GAME.halted) ~= false then S.held = 'the AI is halted'; return FAR_BEAT end
        local w = look(d.site, a.bait and a.bait.id)
        local sup = GAME.building(parts(d.site).support, 'Support')
        local v, why = verdict({barrier = barrier(way), ok = w.ok, folk = w.folk, on = w.on,
                                support = sup ~= nil and sup.built})
        S.near, S.held = w.near, v == 'hold' and why or nil
        if v == 'pull' and not as_armed(d, a) then
            v, why = 'disarm', 'its lever or its support is not the one that was armed'
        end
        if v == 'pull' then
            local ok = GAME.pull(a.lever)
            d.armed = nil
            d.fired = {tick = t, beast = w.on, pulls = 1, pull_ok = ok, lever = a.lever, support = a.support, door = a.door,
                       bait = a.bait, name = a.name}
            log(d, 'pulled', {beast = w.on, ok = ok})
            GAME.save(d)
            return NEAR_BEAT
        end
        if v == 'hold' and (w.on or not w.ok) and (not S.said or t - S.said >= DAY) then S.said = t; log(d, 'held: ' .. why); GAME.save(d) end
        local rest
        if v ~= 'disarm' then
            why = nil
            if not sup or not sup.built then why = 'the support is gone'
            elseif v == 'hold' then why = nil
            elseif not w.near and t - a.tick >= ARMED_MAX then why, rest = 'nothing came', REST
            elseif not S.slow or t - S.slow >= SLOW_EVERY or t < S.slow then
                S.slow = t
                if (try(GAME.below) or 1) > 0 then why = 'citizens in the caverns'
                elseif not layer_beast(way) then why = 'no beast in the cavern any more'
                else
                    if a.door and GAME.door_locked(a.door) == true then try(GAME.lock_door, a.door, false) end
                    if not bait_there(d) and (w.near or 99) > 10 then
                        -- (0.117) the one that strayed goes home first: else it stood in the tunnel for good, its own pen forgotten
                        local was = type(a.bait) == 'table' and a.bait.id and a.bait or nil
                        local home = was and try(GAME.return_animal, was)
                        a.bait = set_bait(d) or false
                        if was and not home and a.bait and a.bait.id == was.id then a.bait.from, a.bait.pen = was.from, was.pen end
                        log(d, a.bait and 'bait replaced' or 'the bait is gone')
                        if not a.bait then why = 'no bait is left' end
                        GAME.save(d)
                    end
                end
            end
        end
        if why then
            stand_down(d, why, rest)
            GAME.save(d)
            return FAR_BEAT
        end
        if a.door then try(GAME.hold_door, a.door, true) end         -- (0.118: the prey in sight; let go, it shuts by itself)
        return (w.near or not w.ok) and NEAR_BEAT or FAR_BEAT
    end
    if d.hatch then
        local st = GAME.way_status(way)
        local who = look(d.site, nil, way.plan.top.z)
        local near = try(GAME.dangers, way.plan.door)
        local long = t - d.hatch.tick >= WORK_MAX
        if st.hatch_closed or long or barrier(way) ~= true or not near or #near > 0 then
            if close_hatch(d, way, st, who, long and 'long' or 'danger') then GAME.save(d) end
        end
    end
    if d.table_open then
        -- set (or not, in WORK_MAX): the gate shut on nobody
        local st = GAME.way_status(way)
        if st.closed or (way.open_for and way.open_for ~= 'lure') then
            d.table_open = nil
            GAME.save(d)
        else
            local set = bait_table(d.site) ~= nil
            if set or t - d.table_open >= WORK_MAX then
                local w = look(d.site, nil, way.plan.top.z)
                if w.ok and w.folk == 0 and w.stair == 0 and try(GAME.below) == 0 then
                    if not set then d.bait_rest = t + WORK_REST; GAME.save(d) end
                    GAME.set_gate(false, 'the Drop\'s bait')
                end
            end
        end
    end
    if d.lidded then
        -- its walls just ordered: who built them from inside is let out
        if let_out(d, false) == nil then
            local n, ordered = 0, false
            for _, c in ipairs(parts(d.site).lids) do
                if kind_of(GAME.read(c.x, c.y, c.z)) == 'built_wall' then n = n + 1
                elseif GAME.planned(c) then ordered = true end          -- (0.117: a wall still on order may be built from inside)
            end
            local w = look(d.site)
            if w.ok and w.room == 0 and (n == 2 or not ordered and t - d.lidded >= STALL_DAYS * DAY) then d.lidded = nil; GAME.save(d) end
        end
    end
    if d.hatch or d.table_open or d.lidded then return FAR_BEAT end
    if d.door_held then
        -- given back by the steps, or here
        if t - (d.asked or 0) >= RENEW_TICKS and try(GAME.halted) == false then free_door(d, way, GAME.way_status(way)) end
        return d.door_held and DAY or nil
    end
    return nil
end

local function timer_on(S)
    if not S.timer then return false end
    if not dfhack.timeout_active then return true end
    return try(dfhack.timeout_active, S.timer) ~= nil
end

function watch_start()
    local S = dfhack[WATCH_KEY]
    if type(S) ~= 'table' or S.code ~= CODE then S = {code = CODE}; dfhack[WATCH_KEY] = S end
    if timer_on(S) then return false end
    local function tick()
        S.timer = nil
        if dfhack[WATCH_KEY] ~= S then return end
        local ok, n = (dfhack.ai_watched or pcall)(function() return beat(S) end, 'drop')
        S.beats, S.last = (S.beats or 0) + 1, try(GAME.tick)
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
    if type(S) == 'table' and S.timer and dfhack.timeout_active then pcall(dfhack.timeout_active, S.timer, nil) end
end

function resume()
    local d = GAME.load()
    if d.armed or d.hatch or d.table_open or d.lidded or d.door_held or (d.fired and not d.fired.done) then watch_start() end
end

-- == What others read ==

function held_open()
    local d = GAME.load()
    return d.armed and d.armed.door and {[d.armed.door] = true} or {}
end

function report()
    local d = GAME.load()
    if type(d.site) ~= 'table' then
        return {state = d.refused and 'refused' or 'none', why = d.refused and d.refused.why or nil,
                retry_ticks = d.refused and math.max(0, REFUSED_RETRY - (GAME.tick() - d.refused.tick)) or nil}
    end
    local t = GAME.tick()
    local s = d.site
    local out = {state = 'building', kills = d.kills or 0, misses = d.misses or 0, hatch_open = d.hatch and true or false,
                 table_open = d.table_open and true or false,
                 door_held = d.door_held and true or false, post = d.post, log = {}, kill = parts(s).kill, bait_tile = parts(s).bait,
                 mechanisms = try(GAME.mechanisms), given_up = (d.misses or 0) >= MISSES_MAX or nil}
    for i = math.max(1, #(d.log or {}) - 5), #(d.log or {}) do table.insert(out.log, d.log[i]) end
    local who = look(s)
    for _, c in ipairs(who.ok and who.room > 0 and not d.armed and parts(s).lids or {}) do
        if kind_of(GAME.read(c.x, c.y, c.z)) == 'built_wall' then out.trapped = true end
    end
    local S = dfhack[WATCH_KEY]
    if type(S) == 'table' then out.watch = {beats = S.beats, last = S.last, near = S.near, held = S.held, error = S.error} end
    local f = d.fired
    if f then
        out.fired = {beast = f.beast, name = f.name, days = (t - f.tick) // DAY, result = f.result, fell_ticks = f.fell,
                     killed_ticks = f.killed, cause = f.cause, pulls = f.pulls}
        if not f.done then out.state = 'fired'; return out end
        if t - f.done < CLEAN_AFTER then out.state = 'resting'; return out end
    end
    local way, st = way_ready()
    if way and d.way ~= way.started and not (d.armed or d.hatch or d.table_open) then
        out.state = 'none'             -- the way is a new one: a new place is looked for
        return out
    end
    if not way or d.way ~= way.started then
        out.state, out.why = 'waiting', way and 'the cavern way is another one now' or st
        if not d.armed then return out end
    end
    if d.armed then
        out.state, out.beast = 'armed', {id = d.armed.beast, name = d.armed.name}
        out.days, out.bait = (t - d.armed.tick) // DAY, type(d.armed.bait) == 'table' and d.armed.bait.kind or nil
        out.renewed_ticks = t - d.armed.renewed
        return out
    end
    local x = facts(d, way)
    out.stage, out.wait, out.beast, out.barrier, out.bait = x.stage, x.job.wait, x.beast, x.barrier, x.bait
    out.in_room = x.who.room
    if x.stage == 'ready' then
        out.state = 'ready'
        if not x.bait then out.tables = try(GAME.tables) end      -- (a walk over the items: only then)
    end
    out.arm_why = arm_why(x)
    if d.since and t - d.since >= STALL_DAYS * DAY and x.stage ~= 'ready' then out.stalled = true end
    return out
end
