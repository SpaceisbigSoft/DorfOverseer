-- ai-scenario-hatch (0.113): does a locked hatch hold against a beast that comes from below? (brain/scenario_hatch.py;
-- the question every cavern well and rescue stair hangs on: lua/ai-cavern-lids.lua)
--
-- Called by ai-feat-scenario alone, which refuses every fort but a marked copy of the bench's own before it comes here.
--
--   hatch {cover = 'hatch' | 'grate' | 'bars', foot = 'air' | 'stair', flies, race}
--     Under a floor tile of the fort's own, in whole rock: a chamber (5 x 5, two high), a shaft of SHAFT levels up to that
--     tile, the cover on it, an iron one, locked. foot = 'air': an open shaft (a well's) and a beast that flies; 'stair':
--     a stair all the way (a rescue stair's) and one that walks. Both break buildings by the raws, and breathe and
--     web nothing where the world has such a one. There is no other way out: whoever wants up comes by the cover.
--     After HOLD ticks a hatch that still holds is unlocked, once: a beast that does not come up then either never wanted
--     to, and nothing was shown.
--     (0.118) The eighth game's flier stood under the locked hatch for four days without the scene's doing and did not lift it
--     unlocked: a shut hatch joins no walk, and a flier may not look at one. So OPEN_AFTER ticks later (a grate and bars, which
--     have no lock: at once after HOLD) the cover is opened wide, as a well's lever does, and kept so: up it comes, or it never
--     wanted to.
--     flies = true: a flier under a stair too (a rescue stair walled at its foot is open to nothing else).
--     A table stands in the chamber: a beast that breaks it is one that breaks buildings here and now; if it stands to the
--     end, "the hatch held" says less.
-- The record (ai-scenario-scenes facts(), looked at every BEAT ticks): {cover, foot, race, flier, x, y, z, near (tiles, the
--   nearest), under (ticks right below it while it was shut), loose (ticks it was found not locked), aimed_at (DF's own destroy_target names it), broken_at, by = 'beast' | 'ours' |
--   'unknown', beast (where it was then), passed_at (up, the cover still there), relocked, put (times the scene set it right below the cover), by_itself (under, before that), control_at, opened_at (opened wide), gone_at (the beast),
--   witness = 'stands' | 'broken' (by the beast beside it) | 'gone' | nil (none could be put there), witness_at}
--@ module = true

BEAT = 5
SHAFT, HALF = 4, 2             -- levels of the shaft; the chamber's half width
HOLD = 4 * 1200
OPEN_AFTER, OPEN_AGAIN = 1200, 200       -- (0.118) ticks: let go and still below so long: opened wide; between two askings of the game to open it
UNDER_FROM, UNDER_WANT, UNDER_EACH = 1200, 1200, 50     -- ticks: left to itself; wanted right below the cover; between two settings there
FAR = 6                        -- no dwarf so near the tile when it is opened
REACH, LOOKS = 24, 6000        -- tiles from a dwarf looked at; places at most
COVERS = {hatch = {'Hatch', 'HATCH_COVER'}, grate = {'GrateFloor', 'GRATE'}, bars = {'BarsFloor', 'BAR'}}
WITNESS = {'Table', 'TABLE'}

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end
local function reject(why) return {ok = false, rejected = true, error = why} end
local function cheb(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y), math.abs(a.z - b.z)) end

-- == The game (tests replace GAME's functions) ==

GAME = {}
function GAME.now() return df.global.cur_year * 403200 + df.global.cur_year_tick end
function GAME.citizens()
    local out = {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do out[#out + 1] = {x = u.pos.x, y = u.pos.y, z = u.pos.z, unit = u} end
    return out
end
function GAME.group(p) return try(dfhack.maps.getWalkableGroup, xyz2pos(p.x, p.y, p.z)) end
function GAME.tile(x, y, z) return reqscript('ai-builder').tile_info(x, y, z) end
-- a tile of the map made of this type; what it was is given back
function GAME.set(p, name)
    local block = dfhack.maps.getTileBlock(p.x, p.y, p.z)
    local was = block.tiletype[p.x % 16][p.y % 16]
    block.tiletype[p.x % 16][p.y % 16] = type(name) == 'string' and df.tiletype[name] or name
    block.designation[p.x % 16][p.y % 16].hidden = false
    pcall(dfhack.maps.enableBlockUpdates, block, true)
    df.global.world.reindex_pathfinding = true
    return was
end
-- What DFHack's build-now does to one building (scripts/build-now.lua, 53.17-r1), without what it does first: with
-- suspendmanager on, as in the owner's forts, it has every building job weighed anew, and one on a tile marked for smoothing or
-- under an item in use is suspended there and then and passed over, without a word but in the output (the sixth game: three
-- hatches, three times "did not finish it"). Here the piece lies ready and the tile is the scene's own. true, or nil and why
function finish(b)
    local job
    for _, j in ipairs(b.jobs) do if j.job_type == df.job_type.ConstructBuilding then job = j break end end
    if not job then return nil, 'it has no building job' end
    local items = {}
    for _, r in ipairs(job.items) do items[#items + 1] = r.item end
    if #items == 0 then return nil, 'no piece hangs on its job' end
    if not dfhack.job.removeJob(job) then return nil, 'its job could not be ended' end
    for _, it in ipairs(items) do
        if not it.flags.in_building and not dfhack.items.moveToBuilding(it, b, 2) then return nil, 'its piece could not be put in' end
    end
    if b:needsDesign() then
        b.design.flags.built = true
        b.design.hitpoints, b.design.max_hitpoints = 80640, 80640
    end
    b:setBuildStage(b:getMaxBuildStage())
    dfhack.buildings.completeBuild(b)
    df.global.world.reindex_pathfinding = true
    return true
end
-- a piece {building, item} built there and finished at once; its id, or nil and why
local function piece(p, what, name)
    local maker
    for _, u in ipairs(dfhack.units.getCitizens(true)) do if dfhack.units.isAdult(u) then maker = u break end end
    local mi = dfhack.matinfo.find('INORGANIC:IRON')
    if not maker or not mi then return nil, 'no dwarf to make it by, or no iron' end
    local items = dfhack.items.createItem(maker, df.item_type[what[2]], -1, mi.type, mi.index, false)
    if type(items) ~= 'table' or not items[1] then return nil, 'no ' .. name .. ' could be made' end
    local b, why = require('dfhack.buildings').constructBuilding{type = df.building_type[what[1]], pos = xyz2pos(p.x, p.y, p.z), items = {items[1]}}
    if not b then return nil, tostring(why) end
    local ran, done, no = pcall(finish, b)
    local stage, most = b:getBuildStage(), b:getMaxBuildStage()
    if ran and done and stage >= most then return b.id end
    pcall(dfhack.buildings.deconstruct, b)
    return nil, ('it was not finished: %s (stage %d of %d)'):format(tostring(ran and no or not ran and done or 'no error'), stage, most)
end
-- the cover, or another piece `what` ((0.118) ai-scenario-waited's door)
function GAME.build(p, cover, what) return piece(p, what or COVERS[cover], cover) end
function GAME.witness(p) return piece(p, WITNESS, 'table') end
function GAME.standing(id, p)
    local b = df.building.find(id)
    return b ~= nil and b.centerx == p.x and b.centery == p.y and b.z == p.z
end
-- a hatch locked (true) or let go (false); nil: asked. -> locked and closed now (let go: locked still)? A grate and bars: closed?
function GAME.lock(id, cover, on)
    local b = df.building.find(id)
    if cover ~= 'hatch' then return b.gate_flags.closed == true end
    if on ~= nil then
        local D = reqscript('ai-util')         -- the walk map redone by DF (the scene's own hatch: 'cell' opens it past a seal)
        if on then D.shut_door(b, true) end
        D.lock_door(b, on, on and 'seal' or 'cell')
    end
    if on == false then return b.door_flags.forbidden == true end        -- (let go: is it locked all the same?)
    return b.door_flags.forbidden == true and b.door_flags.closed == true
end
-- (0.118) opened as a lever does it (df-structures 53.17-r1: every building's setTriggerState, 0 = open; DF moves it over the next
-- ticks). ask: ask the game; else only read. A hatch that did not move has its flag set. -> true: it reads open
function GAME.open(id, cover, ask, last)
    local b = df.building.find(id)
    if ask then b:setTriggerState(0) end
    if cover == 'hatch' then
        if last and b.door_flags.closed then reqscript('ai-util').shut_door(b, false) end
        return b.door_flags.closed == false
    end
    return b.gate_flags.closed == false
end
-- somebody of ours is to take it down
function GAME.ours(id)
    local b = df.building.find(id)
    for _, j in ipairs(b and b.jobs or {}) do if j.job_type == df.job_type.DestroyBuilding then return true end end
    return false
end
-- {x, y, z, aims (the building it goes for)} of a beast alive, loose and on the map, or nil
function GAME.beast(id)
    local u = df.unit.find(id)
    if not u or not dfhack.units.isActive(u) or dfhack.units.isDead(u) or u.flags1.caged or u.flags1.chained then return nil end
    return {x = u.pos.x, y = u.pos.y, z = u.pos.z, aims = try(function() return u.job.destroy_target.id end)}
end
function GAME.put(id, p) return try(function() return dfhack.units.teleport(df.unit.find(id), xyz2pos(p.x, p.y, p.z)) end) == true end
function GAME.races() return reqscript('ai-beast-invite').beast_races() end
function GAME.quiet(r) return reqscript('ai-scenario-hurry').quiet(r) end
-- the least building-breaking level among its castes
function GAME.breaks(r)
    return try(function()
        local n
        for _, c in ipairs(df.global.world.raws.creatures.all[r.index].caste) do n = math.min(n or 9, c.misc.buildingdestroyer) end
        return n
    end) or 0
end
function GAME.begin(scene, fn, T) return reqscript('ai-scenario-scenes').begin_scene('hatch', scene, BEAT, fn, T) end

-- == Where ==

local function whole(t)
    return t ~= nil and t.shape == 'WALL' and not (t.liquid or t.aquifer or t.warm or t.feature or t.building or t.designated)
        and t.material ~= 'CONSTRUCTION' and t.material ~= 'TREE'
end

PLACES = 3                      -- (0.115) so many places are tried, one after the other
-- a floor tile of the fort's, open all round, with whole rock under it for the shaft and the chamber. skip: {['x,y,z'] = true}
function site(skip)
    local folk, n, main = GAME.citizens(), {}, nil
    for _, c in ipairs(folk) do
        local g = GAME.group(c)
        if g and g > 0 then n[g] = (n[g] or 0) + 1; if not main or n[g] > n[main] then main = g end end
    end
    if not main then return nil, 'where the fort\'s people stand could not be read' end
    local function open(x, y, z)
        for dx = -1, 1 do
            for dy = -1, 1 do
                local t = GAME.tile(x + dx, y + dy, z)
                if not t or t.shape ~= 'FLOOR' or t.building or t.feature or t.outside or t.liquid
                        or GAME.group({x = x + dx, y = y + dy, z = z}) ~= main then return false end
                if dx == 0 and dy == 0 and (t.material == 'CONSTRUCTION' or t.smoothing or t.designated or t.items) then return false end
            end
        end
        return true
    end
    local function rock(x, y, z)
        for dz = 1, SHAFT + 3 do
            for dx = -HALF - 1, HALF + 1 do
                for dy = -HALF - 1, HALF + 1 do if not whole(GAME.tile(x + dx, y + dy, z - dz)) then return false end end
            end
        end
        return true
    end
    local seen, looks = {}, 0
    for r = FAR, REACH do
        for _, c in ipairs(folk) do
            for dx = -r, r do
                for dy = -r, r, math.abs(dx) == r and 1 or 2 * r do
                    local x, y, z = c.x + dx, c.y + dy, c.z
                    local k = x .. ',' .. y .. ',' .. z
                    if not seen[k] and x > HALF + 1 and y > HALF + 1 then
                        seen[k], looks = true, looks + 1
                        if looks > LOOKS then return nil, 'no such place among ' .. LOOKS .. ' looked at' end
                        if not (skip and skip[k]) and open(x, y, z) and rock(x, y, z) then
                            local near = false
                            for _, o in ipairs(folk) do near = near or cheb(o, {x = x, y = y, z = z}) < FAR end
                            if not near then return {x = x, y = y, z = z} end
                        end
                    end
                end
            end
        end
    end
    return nil, 'no floor of the fort\'s with whole rock ' .. SHAFT + 3 .. ' levels under it'
end

-- {{x, y, z, name}}: what is made of the rock, the chamber first, the fort's own tile last
function tiles(p, foot)
    local out, low = {}, p.z - SHAFT - 2
    for dx = -HALF, HALF do
        for dy = -HALF, HALF do
            local mid = foot == 'stair' and dx == 0 and dy == 0
            out[#out + 1] = {x = p.x + dx, y = p.y + dy, z = low, name = mid and 'StoneStairU' or 'StoneFloor1'}
            out[#out + 1] = {x = p.x + dx, y = p.y + dy, z = low + 1, name = mid and 'StoneStairUD' or 'OpenSpace'}
        end
    end
    for z = low + 2, p.z - 1 do out[#out + 1] = {x = p.x, y = p.y, z = z, name = foot == 'stair' and 'StoneStairUD' or 'OpenSpace'} end
    out[#out + 1] = {x = p.x, y = p.y, z = p.z, name = foot == 'stair' and 'StoneStairD' or 'OpenSpace'}
    return out
end

function pick_race(foot, id, flies)
    local loud
    for _, r in ipairs(GAME.races()) do
        if (id == nil or r.id == id) and (r.flier == true) == (flies == true or foot == 'air') and GAME.breaks(r) >= 2 then
            if GAME.quiet(r) then return r end
            loud = loud or r
        end
    end
    return loud
end

-- == What is seen ==

function look(run, s)
    local t, id = GAME.now(), run.beast_id
    local dt = t - (run.looked or run.start)
    local at, up = GAME.beast(id), {x = s.x, y = s.y, z = s.z}
    if s.broken_at or s.passed_at then return end
    local there = GAME.standing(run.cover_id, up)
    -- (0.113) only the time under a shut cover counts: none after it was let go, none while somebody had unlocked it
    local shut = not s.control_at and (not there or GAME.lock(run.cover_id, s.cover) == true)
    if not shut and not s.control_at then s.loose = (s.loose or 0) + dt end
    if s.witness == 'stands' and try(GAME.standing, run.witness_id, run.witness) == false then
        local by = at and cheb(at, run.witness) <= 2 or run.last and cheb(run.last, run.witness) <= 2
        s.witness, s.witness_at = by and 'broken' or 'gone', t
    end
    if at then
        local d = cheb(at, up)
        s.near = math.min(s.near or d, d)
        if at.x == s.x and at.y == s.y and at.z == s.z - 1 and shut then s.under = s.under + dt end
        if at.aims == run.cover_id and not s.aimed_at then s.aimed_at = t end
        -- (0.113 refscene) one that stays in its chamber would show nothing: set right below the cover till it had its time there
        if t - run.start >= UNDER_FROM and s.under < UNDER_WANT and not s.control_at and d > 1 and t - (run.put_at or 0) >= UNDER_EACH then
            run.put_at = t
            if GAME.put(id, {x = s.x, y = s.y, z = s.z - 1}) then
                s.by_itself, s.put = s.by_itself or s.under, (s.put or 0) + 1      -- (0.117: its time there before the scene's first setting)
            end
        end
    end
    if not there then
        local who = at or run.last
        s.broken_at, s.beast = t, who and {x = who.x, y = who.y, z = who.z} or nil
        -- (the beast at it now or a look ago, or DF's own word that it was after it; never when ours were told to take it down)
        local close = who and cheb(who, up) <= 2 or run.last and cheb(run.last, up) <= 1
        s.by = run.ours and 'ours' or (close or run.last and run.last.aims == run.cover_id) and 'beast' or 'unknown'
        return
    end
    run.ours = GAME.ours(run.cover_id)
    if not at then s.gone_at = s.gone_at or t return end
    run.last = at
    -- (a grate opens between two looks: the beast may be through it before it was read open; its four days were over as it was asked)
    if at.z >= s.z and run.asked_at and not s.opened_at and try(GAME.open, run.cover_id, s.cover) == true then
        s.opened_at, s.control_at = run.asked_at, s.control_at or run.asked_at
    end
    if at.z >= s.z then s.passed_at, s.beast = t, {x = at.x, y = at.y, z = at.z} return end
    if s.cover ~= 'hatch' or s.control_at then
        local since = s.cover == 'hatch' and s.control_at + OPEN_AFTER or run.start + HOLD
        if t >= since and not s.opened_at then
            local ask = not run.asked_at or t - run.asked_at >= OPEN_AGAIN
            if ask then run.asked_at = t; run.asks = (run.asks or 0) + 1 end
            if try(GAME.open, run.cover_id, s.cover, ask, ask and run.asks > 2) == true then
                s.opened_at, s.control_at = t, s.control_at or t
                GAME.put(id, {x = s.x, y = s.y, z = s.z - 1})
            end
        elseif s.opened_at and try(GAME.open, run.cover_id, s.cover) == false and (s.cover == 'hatch' or t - run.asked_at >= OPEN_AGAIN) then
            run.asked_at = t                                    -- (shut again behind somebody: a shaft that stands open is what is asked)
            try(GAME.open, run.cover_id, s.cover, true, true)
        end
        return
    end
    if t - run.start >= HOLD then
        if GAME.lock(run.cover_id, s.cover, false) ~= false then return end     -- (locked still: tried again at the next look)
        s.control_at = t
        if s.put then GAME.put(id, {x = s.x, y = s.y, z = s.z - 1}) end
    elseif not shut then        -- (somebody let it go: locked again, and said)
        GAME.lock(run.cover_id, s.cover, true)
        s.relocked = (s.relocked or 0) + 1
    end
end

-- == The op ==

local function place(a, dry, T)
    local cover, foot = a.cover or 'hatch', a.foot or 'air'
    if not COVERS[cover] or foot ~= 'air' and foot ~= 'stair' then return reject('hatch: cover is hatch, grate or bars, foot is air or stair') end
    local g = T.danger_about(false)
    if g then return reject('there is already a threat on the map (' .. T.plain_name(g) .. ')') end
    local race = pick_race(foot, a.race, a.flies)
    if not race then return reject('no forgotten beast of this world ' .. ((a.flies == true or foot == 'air') and 'flies' or 'walks') .. ' and breaks buildings') end
    local p, why = site()
    if not p then return reject(why) end
    if dry then return {ok = true, dry_run = true, race = race.id, spot = p, cover = cover, foot = foot} end
    local was, cover_id, skip, said = {}, nil, {}, nil
    local function undo()
        for i = #was, 1, -1 do pcall(GAME.set, was[i], was[i].was) end
        was = {}
    end
    local ok, err
    for _ = 1, PLACES do
    ok, err = pcall(function()
        for _, c in ipairs(tiles(p, foot)) do was[#was + 1] = {x = c.x, y = c.y, z = c.z, was = GAME.set(c, c.name)} end
        local id, no = GAME.build(p, cover)
        if not id then error(no, 0) end
        cover_id = id
        if GAME.lock(id, cover, true) ~= true then error('the ' .. cover .. ' does not read shut', 0) end
    end)
        if ok or cover_id then break end                        -- (a cover that stands keeps its shaft)
        undo()
        said = (said and said .. '; ' or '') .. ('x%d y%d z%d: %s'):format(p.x, p.y, p.z, tostring(err))
        skip[p.x .. ',' .. p.y .. ',' .. p.z] = true
        local q = site(skip)
        if not q then break end
        p = q
    end
    if not ok then return {ok = false, error = ('the %s over its shaft: %s'):format(cover, cover_id and tostring(err) or said):sub(1, 400)} end
    local corner = {x = p.x - HALF, y = p.y - HALF, z = p.z - SHAFT - 2}
    local witness = try(GAME.witness, corner)
    local low = {x = p.x + HALF, y = p.y + HALF, z = p.z - SHAFT - 2}
    local r = T.put_beast(race.id, low, {flier = race.flier, cover = cover, foot = foot, cover_at = p})
    if not r.ok then r.rejected = nil return r end
    local run = GAME.begin({cover = cover, foot = foot, race = race.id, flier = race.flier == true, x = p.x, y = p.y, z = p.z, under = 0,
        witness = witness and 'stands' or nil}, look, T)
    run.witness_id, run.witness = witness, corner
    run.beast_id, run.cover_id = r.units[1], cover_id
    -- (0.116) no overseer runs beside this scene, and DF loads a save paused: the bench's looks move the game on (the seventh game:
    -- three hatches staged, not a tick after, "the game stood still for 420 s")
    run.alone = true
    return r
end

function stage(a, dry, T)
    local r = place(a, dry, T)
    -- (0.116: as ai-scenario-orders' own: nobody moves the game on before it is staged, so asking the same again would never help)
    if not dry then r.rejected = nil end
    return r
end
