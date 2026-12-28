-- ai-bait (0.109; 0.118 prey): the bait room. A short open passage on the ground outside the gates: a living
-- tame animal on a chain at its end, cage traps on every tile that leads to it.
--
--   from above (all on one level, open to the sky; nothing is dug)
--        # # # # #        #  a built fortification: seen through, not walked through
--    ->  T T T a #        T  a cage trap        a  the animal on its chain
--        # # # # #        ->  the only way in (the mouth, i 0)
--
-- Why: until 0.118 a table at the end of a pit was the bait (wiki: building breakers go for furniture). In our ninth
-- game no beast went for it in ten days, twice; the same Cyclops killed five tame animals it could see and hunted a
-- sixth (docs/beasts.md). So the bait lives, is in plain sight from all sides, and can be walked to. The chain
-- keeps it from fleeing; it can step on the last trap, never past the first. Whether a beast comes for it: the
-- bench's beast_bait judges it, and beast_prey for those no trap takes.
-- Whom it holds: creatures without TRAPAVOID (cyclops, giant, ettin, minotaur, and most
-- megabeasts). NOT forgotten beasts and titans: a trap takes one of those only while it is webbed,
-- and nothing here webs. For them: ai-drop. The report names what was caught, and the brain
-- says so when one that avoids traps is about.
-- Safe by its shape: no way from it into the fort, nothing in it shuts, so nobody can be shut in.
-- Traps never spring on the fort's own (dwarves, tame animals, guests).
--
-- One small step at a time, each judged by the MAP (todo): a step that failed, a prey that was killed, a trap taken
-- down is found missing and asked for again.
--
--   plan_site(read, forbid, anchors, usable)   pure: where it fits, or nil and why (the ambush's search too)
--   todo(read, site, look)                     pure: the next stage by what stands
--   step(dry)   the action's next step; report() the section (0.118d: `coming`, the beasts it can hold); bench(units) the bench's facts
--@ module = true

SITE_KEY = 'ai-overseer/prey'      -- (0.118: a key of its own: the old pit's place is no place for this)
TRAPS = 3                      -- tiles of approach, a cage trap on each
APART_MIN, APART_MAX = 12, 24  -- tiles from every surface entrance: not at the door, within the near-gates leash
EDGE = 20                      -- tiles from the map's edge
DANGER_TILES = 40              -- nobody builds with a danger this near
REFUSED_RETRY = 28 * 1200
SEARCH_SECONDS = 2
CATCHES_KEPT = 10
local GROUND = {SOIL = true, STONE = true, MINERAL = true, LAVA_STONE = true, GRASS_LIGHT = true, GRASS_DARK = true,
                GRASS_DRY = true, GRASS_DEAD = true}
local LOOSE = {BOULDER = true, PEBBLES = true, TWIG = true}      -- lies on open ground and is built over
local GREEN = {SHRUB = true, SAPLING = true}
local SHUT = {WALL = true, FORTIFICATION = true}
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

-- site {x, y, z, dx, dy}: the mouth's tile on the ground and the way the passage runs from it
function parts(s)
    local function c(i, side) return {x = s.x + s.dx * i - s.dy * side, y = s.y + s.dy * i + s.dx * side, z = s.z} end
    local p = {top = c(0, 0), traps = {}, bait = c(TRAPS + 1, 0), room = {}, walls = {}, all = {}}
    for i = 1, TRAPS do table.insert(p.traps, c(i, 0)) end
    for i = 1, TRAPS + 1 do table.insert(p.room, c(i, 0)) end
    for i = 1, TRAPS + 2 do table.insert(p.walls, c(i, 1)); table.insert(p.walls, c(i, -1)) end    -- (the corners too: DF walks slantwise)
    table.insert(p.walls, c(TRAPS + 2, 0))
    for i = -1, TRAPS + 2 do for side = -1, 1 do table.insert(p.all, c(i, side)) end end
    return p
end

local function ground_fault(t)
    if not t then return 'off the map' end
    if t.shape ~= 'FLOOR' or not t.outside or t.hidden then return 'no open ground' end
    if t.liquid or t.aquifer then return 'water' end
    if t.building or t.designated or t.feature then return 'ground in use' end
    if not GROUND[t.material] then return 'ground that can\'t be dug' end
end

-- why the passage does not fit here, or nil: flat open ground under all of it and before its mouth
function site_fault(read, _forbid, s)
    for _, c in ipairs(parts(s).all) do
        local t = read(c.x, c.y, c.z)
        local why
        if not t then why = 'off the map'
        elseif not (t.shape == 'FLOOR' or LOOSE[t.shape] or GREEN[t.shape]) or not t.outside or t.hidden then why = 'no open ground'
        elseif t.liquid or t.aquifer then why = 'water'
        elseif t.building or t.designated or t.feature then why = 'ground in use'
        elseif not GROUND[t.material] and not GREEN[t.shape] then why = 'no natural ground' end
        if why then return why .. at_text(c) end
    end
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

-- look(kind, cell) -> 'wall': a wall ordered there; 'trap': {built, loaded, caught}; 'chain': {built, assigned,
-- chained} (the living alone); or nil. Returns {stage, cells, wait}
function todo(read, s, look)
    local p = parts(s)
    local cells, under_way = {}, 0
    for _, c in ipairs(p.walls) do
        local t = read(c.x, c.y, c.z)
        if not t then return {stage = 'walls', wait = 'its tiles can\'t be read'} end
        if not SHUT[t.shape] then
            if look('wall', c) then under_way = under_way + 1 else table.insert(cells, c) end
        end
    end
    if #cells > 0 then return {stage = 'walls', cells = cells} end
    if under_way > 0 then return {stage = 'walls', wait = under_way .. ' wall(s) being built'} end
    -- (the animal last: nothing is baited before every trap is armed; a full trap is not)
    local unbuilt, unloaded = 0, 0
    for _, c in ipairs(p.traps) do
        local t = look('trap', c)
        if not t then table.insert(cells, c)
        elseif not t.built then unbuilt = unbuilt + 1
        elseif t.caught or not t.loaded then unloaded = unloaded + 1 end
    end
    if #cells > 0 then return {stage = 'traps', cells = cells} end
    if unbuilt > 0 then return {stage = 'traps', wait = unbuilt .. ' trap(s) being built'} end
    if unloaded > 0 then return {stage = 'cages', wait = unloaded .. ' trap(s) without an empty cage'} end
    local chain = look('chain', p.bait)
    if not chain then return {stage = 'chain', cells = {p.bait}} end
    if not chain.built then return {stage = 'chain', wait = 'its chain is being set'} end
    if chain.chained then return {stage = 'done'} end
    return {stage = 'prey', wait = chain.assigned and 'its animal is being led there' or nil}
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
function GAME.chains() return free_items('CHAIN') end           -- (ropes too)
local function F() return reqscript('ai-feat-drop') end
function GAME.animal() return F().find_animal() end
-- the animal given to the chain, as DFHack's own zone screen does it (plugins/lua/zone.lua: out of its pen, then
-- building_chainst.assigned); a dwarf leads it there
function GAME.tether(id, p)
    local u, b = df.unit.find(id), dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z))
    if not u or not df.building_chainst:is_instance(b) then return false end
    F().leave_pens(u)
    b.assigned = u
    return true
end
function GAME.look(kind, p)
    local b = try(dfhack.buildings.findAtTile, xyz2pos(p.x, p.y, p.z))
    if not b then return nil end
    local ty = try(function() return df.building_type[b:getType()] end)
    local built = try(function() return b:getBuildStage() >= b:getMaxBuildStage() end) == true
    if kind == 'wall' then return ty == 'Construction' and {built = false} or nil end
    if kind == 'chain' then
        if ty ~= 'Chain' then return nil end
        local function id(k) return try(function() local u = b[k]; return u and not dfhack.units.isDead(u) and u.id or nil end) end
        return {built = built, assigned = id('assigned'), chained = id('chained')}
    end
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
-- (0.119) who sits in a cage, and where: {{id, x, y, z}}. 28 Dec: a Cyclops was caged on the room's own ground; at the next look
-- 2 of its 3 traps were loaded and none full: the full cage is no longer among the trap's own items, and the catch was told as one elsewhere. ids: the bench's own, by the tile they stood on too
function GAME.caged(ids)
    local mine, out = {}, {}
    for _, id in ipairs(ids or {}) do mine[id] = true end
    for _, u in ipairs(df.global.world.units.active) do
        if u.flags1.caged and not dfhack.units.isDead(u) then
            local x, y, z = dfhack.units.getPosition(u)           -- (a caged one's: its cage's)
            if x then table.insert(out, {id = u.id, x = x, y = y, z = z}) end
            if mine[u.id] then table.insert(out, {id = u.id, x = u.pos.x, y = u.pos.y, z = u.pos.z}) end
        end
    end
    return out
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
            return {ok = true, dry_run = true, stage = 'site', site = site, mouth = p.top, traps = p.traps, bait = p.bait, walls = p.walls,
                    needs = {mechanisms = TRAPS, cages = TRAPS, chains = 1, animals = 1, stones = #p.walls}}
        end
        d.site, d.refused, d.tick = site, nil, GAME.tick()
        GAME.save(d)
    end
    local p = parts(d.site)
    local why = danger_near(p.top)
    if why then return wait('the bait room waits: ' .. why) end
    local job = todo(GAME.read, d.site, GAME.look)
    if job.stage == 'done' then return {ok = true, stage = 'done', nothing = true} end
    if job.wait then return wait(job.wait, {stage = job.stage}) end
    if job.stage == 'walls' then
        -- (the ground may have changed since it was chosen: checked again before the first of it)
        local bad = #job.cells == #p.walls and site_fault(GAME.read, GAME.forbid, d.site)
        if bad then
            if not dry then d.site, d.refused = nil, {why = bad, tick = 0}; GAME.save(d) end
            return {ok = false, rejected = true, error = 'its place is taken: ' .. bad}
        end
        local n = 0
        for _, c in ipairs(job.cells) do if GAME.build('CF', c, dry) then n = n + 1 end end
        if n == 0 then return {ok = false, error = 'the game would not place its walls'} end
        return {ok = true, dry_run = dry or nil, stage = 'walls', placed = n, left = #job.cells - n, mouth = p.top}
    end
    if job.stage == 'chain' then
        if not GAME.build('v', p.bait, dry) then return {ok = false, error = 'the game would not place the chain'} end
        return {ok = true, dry_run = dry or nil, stage = 'chain', bait = p.bait}
    end
    if job.stage == 'prey' then
        local id = try(GAME.animal)
        if not id then return wait('no animal to spare for it', {stage = 'prey'}) end
        if not dry and try(GAME.tether, id, p.bait) ~= true then return {ok = false, error = 'the animal could not be given to the chain'} end
        return {ok = true, dry_run = dry or nil, stage = 'prey', animal = id}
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

-- (0.118d) the great beasts loose on the map that a cage trap takes: {{id, name, pos}}
function GAME.beasts()
    local out = {}
    for _, u in ipairs(df.global.world.units.active) do
        if dfhack.units.isAlive(u) and not u.flags1.caged and not u.flags1.chained and not dfhack.units.isHidden(u)
                and (dfhack.units.isGreatDanger(u) or dfhack.units.isSemiMegabeast(u)) and not dfhack.units.isCitizen(u, true)
                and not dfhack.units.isTame(u) and df.creature_raw.find(u.race).caste[u.caste].flags.TRAPAVOID == false then
            table.insert(out, {id = u.id, name = dfhack.df2utf(dfhack.units.getReadableName(u)), pos = {x = u.pos.x, y = u.pos.y, z = u.pos.z}})
        end
    end
    return out
end
-- tiles from p to the nearest of ours whom one standing at p can walk to (the gates as they stand); nil: nobody; an error: not read
function GAME.folk(p)
    local g, best = dfhack.maps.getWalkableGroup(xyz2pos(p.x, p.y, p.z)), nil
    if g == 0 then error('it stands on no walk area') end
    for _, u in ipairs(U().citizens(true)) do
        if dfhack.maps.getWalkableGroup(xyz2pos(u.pos.x, u.pos.y, u.pos.z)) == g then
            local d = math.max(math.abs(u.pos.x - p.x), math.abs(u.pos.y - p.y), math.abs(u.pos.z - p.z))
            best = best and math.min(best, d) or d
        end
    end
    return best
end
-- those beasts and the room: {id, name, d, way, p, sees (ai-beast-stay approach), folk: tiles to the nearest of ours it can walk to,
-- false: nobody}. One of whom that can't be read has no folk: the soldiers are not held back for it (planner_bait_leave)
local function coming(p)
    local list = try(GAME.beasts)
    if not list or #list == 0 then return nil end
    local ids, by = {}, {}
    for _, b in ipairs(list) do table.insert(ids, b.id); by[b.id] = b end
    local rows = try(function() return reqscript('ai-beast-stay').approach(ids, p.traps[1], p.bait) end) or {}
    for _, r in ipairs(rows) do
        local ok, n = pcall(GAME.folk, by[r.id].pos)
        r.name = by[r.id].name
        if ok then r.folk = n or false end
    end
    return rows
end

function report(ids)
    local d = GAME.load()
    local out = {state = 'none'}
    if type(d.site) ~= 'table' then
        if d.refused then
            out.state, out.why = 'refused', d.refused.why
            -- (a date not read, or an older save loaded: tried again now)
            local now, at = GAME.tick(), d.refused.tick
            out.retry_ticks = now and at and now >= at and math.max(0, REFUSED_RETRY - (now - at)) or 0
        end
        return out
    end
    out.mechanisms, out.chains, out.cages = GAME.mechanisms(), GAME.chains(), GAME.cages()    -- (a walk over the items: only with a site)
    local p = parts(d.site)
    local job = todo(GAME.read, d.site, GAME.look)
    out.state = job.stage == 'done' and 'ready' or 'building'
    -- bait: the prey lives and is on its chain
    out.stage, out.wait, out.mouth, out.prey_at = job.stage, job.wait, p.top, p.bait
    out.bait = (GAME.look('chain', p.bait) or {}).chained ~= nil
    if job.stage == 'prey' and not job.wait then out.no_animal = try(GAME.animal) == nil or nil end
    out.traps = {planned = TRAPS, built = 0, loaded = 0, full = 0}
    out.missing = job.stage == 'traps' and job.cells and #job.cells or nil
    -- (the report is where a catch is written down: DF takes the full cage off the trap later)
    local kept, new = type(d.caught) == 'table' and d.caught or {}, false
    local function caught(id)
        for _, k in ipairs(kept) do if k.id == id then return end end
        local u = GAME.unit(id) or {}
        table.insert(kept, {id = id, name = u.name, great = u.great or nil, tick = GAME.tick()})
        while #kept > CATCHES_KEPT do table.remove(kept, 1) end
        new = true
    end
    local caged = try(GAME.caged, ids) or {}
    for _, c in ipairs(p.traps) do
        for _, r in ipairs(caged) do if r.x == c.x and r.y == c.y and r.z == c.z then caught(r.id) end end
        local t = GAME.look('trap', c)
        if t and t.built then out.traps.built = out.traps.built + 1 end
        if t and t.loaded then out.traps.loaded = out.traps.loaded + 1 end
        if t and t.caught then
            out.traps.full = out.traps.full + 1
            caught(t.caught)
        end
    end
    if new then d.caught = kept; GAME.save(d) end
    out.caught = kept
    if out.traps.loaded > 0 and out.bait then out.coming = coming(p) end        -- (0.118d)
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
        if u.flags1.caged then pcall(report, {id}) return end
        dfhack.timeout(1, 'ticks', look)
    end
    look()
end

-- the bench's facts: the report's, and which of these units stand in the room now
function bench(units)
    local r = report(units)
    local d = GAME.load()
    r.inside = {}
    if type(d.site) ~= 'table' then return r end
    local p = parts(d.site)
    for _, id in ipairs(units or {}) do
        local u = GAME.unit(id)
        for _, c in ipairs(u and u.pos and p.room or {}) do
            if u.pos.x == c.x and u.pos.y == c.y and u.pos.z == c.z then table.insert(r.inside, id) end
        end
    end
    r.near = try(function() return reqscript('ai-beast-stay').approach(units, p.traps[1], p.bait) end)          -- (0.118)
    return r
end
