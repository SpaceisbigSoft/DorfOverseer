-- ai-bait (0.109): the bait room. A dead end dug off the open ground outside the gates,
-- cage traps on its only approach, a table at its end.
--
--   side view (nothing of it touches the fort)
--   z     ==ground== stair ==ground================
--   z-1        rock  stair | T T T T | table | rock        T: a cage trap
--
-- Why: a beast that breaks buildings (DF: caste misc.buildingdestroyer) goes for furniture it can
-- walk to when no dwarf is in its sight, and tables are among what it breaks (wiki Building
-- destroyer, Trap design; written for older versions, unproven in 53.17: the bench's beast_bait
-- judges it). With the gates shut the room is what it can reach. It must cross every trap to
-- stand beside the table, and one trap holds any size.
-- Whom it holds: creatures without TRAPAVOID (cyclops, giant, ettin, minotaur, and most
-- megabeasts). NOT forgotten beasts and titans: a trap takes one of those only while it is webbed,
-- and nothing here webs. For them: ai-drop. The report names what was caught, and the brain
-- says so when one that avoids traps is about.
-- Safe by its shape: no way from it into the fort, nothing in it shuts, so nobody can be shut in.
-- Traps never spring on the fort's own (dwarves, tame animals, guests).
--
-- One small step at a time, each judged by the MAP (todo): a step that failed, a table that was
-- broken, a trap taken down is found missing and asked for again.
--
--   plan_site(read, forbid, anchors, usable)   pure: where it fits, or nil and why
--   todo(read, site, look)                     pure: the next stage by what stands
--   step(dry)   the action's next step; report() the section; bench(units) the bench's facts
--@ module = true

SITE_KEY = 'ai-overseer/bait'
TRAPS = 4                      -- tiles of approach, a cage trap on each
APART_MIN, APART_MAX = 12, 24  -- tiles from every surface entrance: not at the door, within the near-gates leash
EDGE = 20                      -- tiles from the map's edge
DANGER_TILES = 40              -- nobody builds with a danger this near
REFUSED_RETRY = 28 * 1200
SEARCH_SECONDS = 2
REDIGS_MAX = 5
CATCHES_KEPT = 10
local NATURAL = {STONE = true, MINERAL = true, SOIL = true, LAVA_STONE = true}
local GROUND = {SOIL = true, STONE = true, MINERAL = true, LAVA_STONE = true, GRASS_LIGHT = true, GRASS_DARK = true,
                GRASS_DRY = true, GRASS_DEAD = true}
local DOWN = {STAIR_DOWN = true, STAIR_UPDOWN = true}
local UP = {STAIR_UP = true, STAIR_UPDOWN = true}
local DIRS = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}

local function U() return reqscript('ai-util') end
local function B() return reqscript('ai-builder') end
-- (0.109 perf) the tile reads' own hold on the two: reqscript looks the script's file up on the disk at every call
-- (DFHack: each script path tried, the file's date read twice), and a search reads thousands of tiles. The module's
-- table stays the same when DFHack loads a changed file again; every other call here still asks
local KEPT = {}
local function kept(name) local m = KEPT[name]; if not m then m = reqscript(name); KEPT[name] = m end return m end
local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end
local function at_text(c) return (' at x%d y%d z%d'):format(c.x, c.y, c.z) end

-- == The site (pure) ==

-- site {x, y, z, dx, dy}: the stair's tile on the ground and the way the room runs under it
function parts(s)
    local function c(i, dz) return {x = s.x + s.dx * i, y = s.y + s.dy * i, z = s.z + dz} end
    local p = {top = c(0, 0), foot = c(0, -1), traps = {}, bait = c(TRAPS + 1, -1), room = {}}
    for i = 1, TRAPS do table.insert(p.traps, c(i, -1)) end
    for i = 1, TRAPS + 1 do table.insert(p.room, c(i, -1)) end
    return p
end

local function rock_fault(t)
    if not t then return 'off the map' end
    if t.aquifer then return 'an aquifer' end
    if t.liquid then return 'water or magma' end
    if t.feature then return 'a cavern or a deep vein' end
    if t.shape ~= 'WALL' then return 'an open space' end
    if t.warm then return 'warm stone' end
end

local function ground_fault(t)
    if not t then return 'off the map' end
    if t.shape ~= 'FLOOR' or not t.outside or t.hidden then return 'no open ground' end
    if t.liquid or t.aquifer then return 'water' end
    if t.building or t.designated or t.feature then return 'ground in use' end
    if not GROUND[t.material] then return 'ground that can\'t be dug' end
end

-- rock all round: one approach, and never a way into the fort. A wall marked to be dug, or built by
-- the fort (its other side is a room), is no rock.
function round_fault(read, p)
    local dug, cells = {}, {p.foot, table.unpack(p.room)}
    for _, c in ipairs(cells) do dug[c.x .. ',' .. c.y] = true end
    for _, c in ipairs(cells) do
        for dx = -1, 1 do
            for dy = -1, 1 do
                if not dug[(c.x + dx) .. ',' .. (c.y + dy)] then
                    local t = read(c.x + dx, c.y + dy, c.z)
                    local why = rock_fault(t) or (t.designated and 'a dig already ordered')
                        or (t.material == 'CONSTRUCTION' and 'a built wall')
                    if why then return why .. ' beside it' .. at_text(c) end
                end
            end
        end
    end
end

-- (0.117) the rock round it: {["x,y,z"] = true}, kept from the AI's digs (as the ambush's); and what has opened in it since, or nil
function shell(s)
    local p, own, out = parts(s), {}, {}
    local cells = {p.foot, table.unpack(p.room)}
    for _, c in ipairs(cells) do own[c.x .. ',' .. c.y .. ',' .. c.z] = true end
    for _, c in ipairs(cells) do
        for dx = -1, 1 do for dy = -1, 1 do
            local k = (c.x + dx) .. ',' .. (c.y + dy) .. ',' .. c.z
            if not own[k] then out[k] = {x = c.x + dx, y = c.y + dy, z = c.z} end
        end end
    end
    return out
end
function spoilt(read, s)
    for _, c in pairs(shell(s)) do
        local t = read(c.x, c.y, c.z)
        if t and t.shape ~= 'WALL' then return 'another way into it' .. at_text(c) end
    end
    for _, c in ipairs(parts(s).room) do               -- and through its roof
        local t = read(c.x, c.y, c.z + 1)
        if t and (t.shape == 'EMPTY' or t.shape == 'RAMP_TOP' or DOWN[t.shape]) then return 'a hole over it' .. at_text(c) end
    end
end

-- why the room does not fit here, or nil
function site_fault(read, forbid, s)
    local p = parts(s)
    local why = ground_fault(read(p.top.x, p.top.y, p.top.z))
    if why then return why .. at_text(p.top) end
    local cells = {p.foot}
    for _, c in ipairs(p.room) do table.insert(cells, c) end
    for _, c in ipairs(cells) do
        local t = read(c.x, c.y, c.z)
        why = rock_fault(t) or (t.designated and 'a dig already ordered') or (not NATURAL[t.material] and 'no natural rock')
            or forbid(c.x, c.y, c.z)
        if why then return why .. at_text(c) end
        -- the roof stays: no hole, water or building over it
        local up = read(c.x, c.y, c.z + 1)
        if not up or up.shape == 'EMPTY' or up.shape == 'RAMP_TOP' or up.shape == 'RAMP' or DOWN[up.shape] then
            return 'a hole over it' .. at_text(c)
        end
        if up.liquid or up.aquifer or up.building or (up.designated and c ~= p.foot) then return 'water, a building or a dig over it' .. at_text(c) end
    end
    return round_fault(read, p)
end

-- The nearest place APART_MIN..APART_MAX tiles from an entrance and no nearer to any other.
-- anchors {{x, y, z}}; usable(p): may this ground tile be the stair (its walk area, a zone, the edge);
-- fault: another pit's own site_fault (ai-ambush); breath: pauses the search (find_site), which then has no deadline.
function plan_site(read, forbid, anchors, usable, clock, fault, breath)
    if #anchors == 0 then return nil, 'no surface entrance is mapped' end
    clock = clock or os.clock
    local stop, memo = clock() + SEARCH_SECONDS, {}
    local function R(x, y, z)
        local k = x .. ',' .. y .. ',' .. z
        if memo[k] == nil then memo[k] = read(x, y, z) or false end
        return memo[k] or nil
    end
    local last
    for r = APART_MIN, APART_MAX do
        for _, a in ipairs(anchors) do
            for _, dz in ipairs({1, 0, 2, -1, -2}) do
                if not breath and clock() > stop then return nil, 'the search was cut short: ' .. (last or 'no open ground near') end
                for dx = -r, r do
                    for dy = -r, r, (math.abs(dx) == r) and 1 or 2 * r do
                        if breath then breath() end
                        local s = {x = a.x + dx, y = a.y + dy, z = a.z + dz}
                        local far = true
                        for _, b in ipairs(anchors) do
                            if math.max(math.abs(s.x - b.x), math.abs(s.y - b.y)) < APART_MIN then far = false end
                        end
                        if far and not ground_fault(R(s.x, s.y, s.z)) and usable(s) then
                            for _, d in ipairs(DIRS) do
                                local site = {x = s.x, y = s.y, z = s.z, dx = d[1], dy = d[2]}
                                local why = (fault or site_fault)(R, forbid, site)
                                if breath then breath(true) end      -- (a whole pit's tiles: a long round)
                                if not why then return site end
                                last = why
                            end
                        end
                    end
                end
            end
        end
    end
    return nil, last or ('no open ground %d-%d tiles from an entrance'):format(APART_MIN, APART_MAX)
end

-- == What is to be done (pure: by what stands) ==

-- look(kind, cell) -> {built, loaded, caught} or nil. Returns {stage, digs = {{cell, key}}, cells, wait}
function todo(read, s, look)
    local p = parts(s)
    local digs, open = {}, 0
    local function want(c, key, done)
        local t = read(c.x, c.y, c.z)
        if not t then return false end
        if not done(t) then
            open = open + 1
            if not t.designated then table.insert(digs, {x = c.x, y = c.y, z = c.z, key = key}) end
        end
        return true
    end
    local ok = want(p.top, 'j', function(t) return DOWN[t.shape] end)
    ok = want(p.foot, 'u', function(t) return UP[t.shape] end) and ok
    for _, c in ipairs(p.room) do ok = want(c, 'd', function(t) return t.shape ~= 'WALL' end) and ok end
    if not ok then return {stage = 'dig', wait = 'its tiles can\'t be read'} end
    if open > 0 then return {stage = 'dig', digs = digs, wait = #digs == 0 and 'being dug' or nil} end
    -- (the table last: nothing is baited before every trap is armed; a full trap is not)
    local cells, unbuilt, unloaded = {}, 0, 0
    for _, c in ipairs(p.traps) do
        local t = look('trap', c)
        if not t then table.insert(cells, c)
        elseif not t.built then unbuilt = unbuilt + 1
        elseif t.caught or not t.loaded then unloaded = unloaded + 1 end
    end
    if #cells > 0 then return {stage = 'traps', cells = cells} end
    if unbuilt > 0 then return {stage = 'traps', wait = unbuilt .. ' trap(s) being built'} end
    if unloaded > 0 then return {stage = 'cages', wait = unloaded .. ' trap(s) without an empty cage'} end
    local bait = look('bait', p.bait)
    if not bait then return {stage = 'bait', cells = {p.bait}} end
    if not bait.built then return {stage = 'bait', wait = 'its table is being set'} end
    return {stage = 'done'}
end

-- == The game's side (tests replace these) ==

GAME = GAME or {}
function GAME.tick() return U().abs_tick() end
function GAME.read(x, y, z) return try(function() return kept('ai-builder').tile_info(x, y, z) end) end
function GAME.forbid(x, y, z)
    local ok, why = pcall(function() return kept('ai-util').dig_forbidden(x, y, z) end)
    if not ok then return 'the dig guard could not be asked' end
    return why
end
function GAME.load() local d = U().site_get(SITE_KEY, {}); return type(d) == 'table' and d or {} end
function GAME.save(d) U().site_put(SITE_KEY, d) end
-- the surface entrances, or nil when they are not mapped
function GAME.anchors()
    return try(function()
        local GT = reqscript('ai-gates').GATES
        if not GT.scanned then return nil end
        local out = {}
        for _, e in ipairs(GT.entrances) do
            if e.kind ~= 'cavern' and math.tointeger(e.x) then table.insert(out, {x = e.x, y = e.y, z = e.z}) end
        end
        return out
    end)
end
-- the walk area most of the citizens stand in
function GAME.home()
    local n, best = {}, nil
    for _, u in ipairs(U().citizens(true)) do
        local g = try(dfhack.maps.getWalkableGroup, xyz2pos(u.pos.x, u.pos.y, u.pos.z)) or 0
        if g ~= 0 then
            n[g] = (n[g] or 0) + 1
            if not best or n[g] > n[best] then best = g end
        end
    end
    return best
end
function GAME.group(p) return try(dfhack.maps.getWalkableGroup, xyz2pos(p.x, p.y, p.z)) end
function GAME.free_ground(p)
    local d = try(function() return kept('ai-last-seen').edge_distance(p.x, p.y) end)
    return d ~= nil and d >= EDGE and not kept('ai-builder').tile_taken(p.x, p.y, p.z)
end
function GAME.keep_off(tiles) U().dig_keep_off('bait', tiles, 'the rock round the bait room') end
function GAME.dangers(p) return reqscript('ai-cavern-way').dangers_near(p, DANGER_TILES) end
function GAME.mechanisms() return try(function() return reqscript('ai-gates').free_mechanism_count(30) end) end
local function free_items(kind)
    return try(function()
        local n = 0
        for _, it in ipairs(df.global.world.items.other[kind]) do if U().item_free(it) then n = n + 1 end end
        return n
    end)
end
function GAME.tables() return free_items('TABLE') end
function GAME.cages() return free_items('CAGE') end
function GAME.look(kind, p)
    local b = try(dfhack.buildings.findAtTile, xyz2pos(p.x, p.y, p.z))
    if not b then return nil end
    local ty = try(function() return df.building_type[b:getType()] end)
    local built = try(function() return b:getBuildStage() >= b:getMaxBuildStage() end) == true
    if kind == 'bait' then return ty == 'Table' and {built = built} or nil end
    if ty ~= 'Trap' or try(function() return b.trap_type == df.trap_type.CageTrap end) ~= true then return nil end
    local out = {built = built}
    pcall(function()
        for _, ci in ipairs(b.contained_items) do
            if ci.item:getType() == df.item_type.CAGE then
                local ref = dfhack.items.getGeneralRef(ci.item, df.general_ref_type.CONTAINS_UNIT)
                if ref then out.caught = ref.unit_id else out.loaded = true end
            end
        end
    end)
    return out
end
function GAME.unit(id)
    return try(function()
        local u = df.unit.find(id)
        return {name = dfhack.df2utf(dfhack.units.getReadableName(u)), pos = {x = u.pos.x, y = u.pos.y, z = u.pos.z},
                great = dfhack.units.isGreatDanger(u) or dfhack.units.isSemiMegabeast(u)}
    end)
end
function GAME.dig(cells, dry)
    -- (a level at a time: quickfort's cells are of one level)
    local by = {}
    for _, c in ipairs(cells) do by[c.z] = by[c.z] or {}; table.insert(by[c.z], c) end
    for _, l in pairs(by) do
        local a, rel = l[1], {}
        for _, c in ipairs(l) do table.insert(rel, {x = c.x - a.x, y = c.y - a.y, text = c.key}) end
        if not B().qf_try('dig', rel, a.z, a.x, a.y, dry, #rel, false) then return false end
    end
    return true
end
function GAME.build(text, p, dry)
    return (B().qf_try('build', {{x = 0, y = 0, text = text}}, p.z, p.x, p.y, dry, 1, false))
end

-- == The action ==

local function wait(why, more)
    local r = {ok = false, waiting = true, error = why}
    for k, v in pairs(more or {}) do r[k] = v end
    return r
end

-- one danger near p, or why that can't be told
local function danger_near(p)
    local l = try(GAME.dangers, p)
    if type(l) ~= 'table' then return 'the dangers near could not be read' end
    if #l > 0 then return ('%s is %s tiles from it'):format(tostring(l[1].name), tostring(l[1].d)) end
end

-- (0.109 w2) plan_site on the fort's own ground, spread over several calls (ai-slices hunt). name: whose site;
-- fault as plan_site's; tick: the game's. Returns the hunt's state, then site, why, whether any open ground could be walked to
function find_site(name, read, forbid, anchors, fault, tick)
    local home, walked = nil, false
    local function usable(p)
        if GAME.group(p) ~= home then return false end
        walked = true
        return try(GAME.free_ground, p) == true
    end
    local function find(breath)
        home = try(GAME.home)
        local site, why = plan_site(read, forbid, anchors, usable, nil, fault, breath and function()
            if breath() then home = try(GAME.home) or home end       -- (a dig meanwhile numbers the walking areas anew)
        end)
        return site, why, walked
    end
    local ok, S = pcall(reqscript, 'ai-slices')
    if not ok or type(S) ~= 'table' or type(S.hunt) ~= 'function' then return 'done', find() end
    local asked = {}
    for _, a in ipairs(anchors) do table.insert(asked, ('%d,%d,%d'):format(a.x, a.y, a.z)) end
    return S.hunt(name, {key = table.concat(asked, ' '), now = tick or GAME.tick(), fn = find, check = function(site)
        if not site then return true end
        home = try(GAME.home)
        return usable(site) and (fault or site_fault)(read, forbid, site) == nil
    end})
end

-- the answer while a site is looked for, or when it was not found in the end; nil: there is one, or a plain no
function not_yet(state)
    if state == 'looking' then return {ok = false, rejected = true, searching = true, error = 'a place for it is being looked for'} end
    if state == 'changed' then return {ok = false, rejected = true, error = 'the ground changed while a place for it was looked for'} end
end

function step(dry)
    local d = GAME.load()
    if type(d.site) ~= 'table' then
        local anchors, home = GAME.anchors(), try(GAME.home)
        if not anchors then return wait('the entrances are not mapped yet') end
        if not home then return wait('where the citizens can walk could not be read') end
        local state, site, why, walked = find_site('bait', GAME.read, GAME.forbid, anchors)
        if not_yet(state) then return not_yet(state) end
        if state == 'late' then why, walked = 'the search took too long', true end
        if not site and #anchors > 0 and not walked then
            return wait('no open ground near the entrances can be walked to now (the gates are shut?)')
        end
        if not site then
            if not dry then d.refused = {why = why, tick = GAME.tick()}; GAME.save(d) end
            return {ok = false, rejected = true, error = 'no place for the bait room: ' .. why}
        end
        local p = parts(site)
        if dry then
            return {ok = true, dry_run = true, stage = 'site', site = site, stair = p.top, traps = p.traps, bait = p.bait,
                    digs = TRAPS + 3, needs = {mechanisms = TRAPS, cages = TRAPS, tables = 1}}
        end
        d.site, d.refused, d.tick = site, nil, GAME.tick()
        GAME.save(d)
    end
    local p = parts(d.site)
    local why = danger_near(p.top)
    if why then return wait('the bait room waits: ' .. why) end
    local job = todo(GAME.read, d.site, GAME.look)
    local open = job.stage ~= 'dig' and spoilt(GAME.read, d.site)
    if open then return {ok = false, rejected = true, spoilt = true, error = 'the bait room is not whole any more: ' .. open} end
    if job.stage == 'done' then return {ok = true, stage = 'done', nothing = true} end
    if job.wait then return wait(job.wait, {stage = job.stage}) end
    if job.stage == 'dig' then
        -- (the ground may have changed since it was chosen: only untouched rock is dug)
        if #job.digs == TRAPS + 3 then
            local bad = site_fault(GAME.read, GAME.forbid, d.site)
            if bad then
                if not dry then d.site, d.refused = nil, {why = bad, tick = 0}; GAME.save(d) end
                return {ok = false, rejected = true, error = 'its place is taken: ' .. bad}
            end
        else
            -- half dug, and marks were taken off again: the same checks for what is left, REDIGS_MAX times
            local bad = round_fault(GAME.read, p)
            for _, c in ipairs(job.digs) do
                local t = GAME.read(c.x, c.y, c.z)
                bad = bad or (c.z == p.top.z and ground_fault(t)) or (c.z ~= p.top.z and (rock_fault(t) or GAME.forbid(c.x, c.y, c.z))) or nil
            end
            if not bad and (d.redigs or 0) >= REDIGS_MAX then bad = 'its dig is taken back each time' end
            if bad then
                if not dry then d.site, d.redigs, d.refused = nil, nil, {why = bad, tick = GAME.tick()}; GAME.save(d) end
                return {ok = false, rejected = true, error = 'the bait room is given up here: ' .. bad}
            end
            if not dry then d.redigs = (d.redigs or 0) + 1; GAME.save(d) end
        end
        if not GAME.dig(job.digs, dry) then return {ok = false, error = 'the game would not take the dig'} end
        return {ok = true, dry_run = dry or nil, stage = 'dig', tiles = #job.digs, stair = p.top}
    end
    if job.stage == 'bait' then
        if not GAME.build('t', p.bait, dry) then return {ok = false, error = 'the game would not place the table'} end
        return {ok = true, dry_run = dry or nil, stage = 'bait', bait = p.bait}
    end
    local free, n = GAME.mechanisms(), 0
    if not free then return wait('the mechanisms could not be counted') end
    if free < 1 then return wait('no mechanism is free', {stage = 'traps'}) end
    for i, c in ipairs(job.cells) do
        if i <= free and GAME.build('Tc', c, dry) then n = n + 1 end
    end
    if n == 0 then return {ok = false, error = 'the game would not place a cage trap'} end
    return {ok = true, dry_run = dry or nil, stage = 'traps', placed = n, left = #job.cells - n}
end

-- == What others read ==

function report()
    local d = GAME.load()
    local out = {state = 'none'}
    if type(d.site) ~= 'table' then
        try(GAME.keep_off, nil)              -- (0.117: the rock of a site given up is anybody's again)
        if d.refused then
            out.state, out.why = 'refused', d.refused.why
            -- (a date not read, or an older save loaded: tried again now)
            local now, at = GAME.tick(), d.refused.tick
            out.retry_ticks = now and at and now >= at and math.max(0, REFUSED_RETRY - (now - at)) or 0
        end
        return out
    end
    out.mechanisms, out.tables, out.cages = GAME.mechanisms(), GAME.tables(), GAME.cages()    -- (a walk over the items: only with a site)
    local p = parts(d.site)
    local job = todo(GAME.read, d.site, GAME.look)
    out.state = job.stage == 'done' and 'ready' or 'building'
    try(GAME.keep_off, shell(d.site))
    local open = job.stage ~= 'dig' and spoilt(GAME.read, d.site)
    if open then out.state, out.why = 'spoilt', open end
    out.stage, out.wait, out.stair, out.bait = job.stage, job.wait, p.top, GAME.look('bait', p.bait) ~= nil
    out.traps = {planned = TRAPS, built = 0, loaded = 0, full = 0}
    out.missing = job.stage == 'traps' and job.cells and #job.cells or nil
    -- (the report is where a catch is written down: DF takes the full cage off the trap later)
    local kept, new = type(d.caught) == 'table' and d.caught or {}, false
    for _, c in ipairs(p.traps) do
        local t = GAME.look('trap', c)
        if t and t.built then out.traps.built = out.traps.built + 1 end
        if t and t.loaded then out.traps.loaded = out.traps.loaded + 1 end
        if t and t.caught then
            out.traps.full = out.traps.full + 1
            local known = false
            for _, k in ipairs(kept) do if k.id == t.caught then known = true end end
            if not known then
                local u = GAME.unit(t.caught) or {}
                table.insert(kept, {id = t.caught, name = u.name, great = u.great or nil, tick = GAME.tick()})
                while #kept > CATCHES_KEPT do table.remove(kept, 1) end
                new = true
            end
        end
    end
    if new then d.caught = kept; GAME.save(d) end
    out.caught = kept
    return out
end

-- (the bench) the room's traps are looked at the very tick this unit is caged: a hauler can take the
-- full cage away between two of the bench's looks, and the catch would be told as one elsewhere
local FOLLOW
function follow_catch(id)
    local token = {}
    FOLLOW = token
    local function look()
        if FOLLOW ~= token then return end
        local u = df.unit.find(id)
        if not u or dfhack.units.isDead(u) then return end
        if u.flags1.caged then pcall(report) return end
        dfhack.timeout(1, 'ticks', look)
    end
    look()
end

-- the bench's facts: the report's, and which of these units stand in the room now
function bench(units)
    local r = report()
    local d = GAME.load()
    r.inside = {}
    if type(d.site) ~= 'table' then return r end
    local p = parts(d.site)
    for _, id in ipairs(units or {}) do
        local u = GAME.unit(id)
        for _, c in ipairs(u and u.pos and {p.foot, table.unpack(p.room)} or {}) do
            if u.pos.x == c.x and u.pos.y == c.y and u.pos.z == c.z then table.insert(r.inside, id) end
        end
    end
    r.near = try(function() return reqscript('ai-beast-stay').approach(units, p.traps[1]) end)          -- (0.118)
    return r
end
