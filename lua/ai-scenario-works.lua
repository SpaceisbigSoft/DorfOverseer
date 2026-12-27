-- ai-scenario-works (0.111, package 8.1): the works bench. One water or magma work on a marked copy, from the plan
-- to the end, and a leak forced while its gate stands open (brain/scenario_works.py judges it).
--
-- Called by ai-feat-scenario alone, which refuses every fort but a marked copy of the bench's own.
--
--   works {kind = 'irrigation' | 'moat' | 'magma' | 'pump' | 'mist' | 'goods', leak = nil | 'filling' | 'after', quick = true, parts = true,
--          pressure_step, high = 1, forge, shop}
--     a pool is set into whole rock (the moat: into open ground) where the AI's own planner then finds a work beside
--     it: the place is tried on paper first (the planner reads the map through ai-waterworks' T), so a place that is
--     refused leaves no mark. Then the AI's own first step is made; the overseer asks for the rest, as in any fort.
--     forge: the magma forge hall (magma_forge_on), its pool 5 x 5 and 3 levels high; else the one-pit workshop
--     (0.112) pump: a pool 1 to 3 levels (high) under the lowest fort floor; power = true: once the stack is done its power is
--            asked for as well (a wheel on a river, else a windmill). mist: no pool, the fort's own river: the fort plans it
--            itself (mist_on), only looked at here. goods: OBSIDIAN obsidian boulders laid down; what is made of obsidian and of glass
--            from then on is counted. job = true (a magma shop): all charcoal and coke forbidden, one piece ordered at the forge
--     (0.118) banks = true (the moat): the pool is laid as a river's bed, and the tile of it the survey names is one no channel gets to
--            (its far corner: fort B's drawn brook had a tree beside its): a place counts only if the moat is refused there without
--            `banks` (moat_banks_on) and planned with it
--     quick: what is marked for the work is dug by DFHack (the digging has been seen in games, the water has not)
--     parts: the floodgate, hatch and mechanisms laid down inside, of a stone that stands magma; an anvil and boulders for a magma shop
--     high:  levels the pool stands (3: over the farm room's hall; with pressure_step the step round a corner is tried)
--     leak:  'filling': a tile of rock beside the gate, on the fort's side, opened as the gate first opens (the hall:
--            as it opens after the breach, not in its proof)
--            'after': beside the work's water once it is done and its gate stands open
-- facts()  {kind, id, stage, why, stages = {stage = tick}, gate, opened_at, shut_at, dose, leak = {at, wet_at,
--          shut_at, tiles}, hurt, error, broken}. Ticks are the game's own.
--@ module = true

BEAT, LOOK = 50, 10            -- ticks between looks; once a leak is made
FAILS = 20
MOAT_DAYS = 40                 -- the moat's scene lasts so long (brain/scenario_works.py)
TRIES, SECONDS = 24, 4         -- places tried on paper at most, and how long
S = S or nil

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end
local function reject(why) return {ok = false, rejected = true, error = why} end
local function now() return df.global.cur_year * 403200 + df.global.cur_year_tick end
local function key(x, y, z) return x .. ',' .. y .. ',' .. z end
local N8 = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}}

function works() return reqscript('ai-waterworks') end
WORK_KINDS = {pump = {w = 5, h = 5}, irrigation = {w = 5, h = 5}, moat = {w = 7, h = 7}, magma = {w = 4, h = 4}, hall = {w = 5, h = 5}}      -- (hall: magma with `forge`)

---------------------------------------------------------------------------
-- The pool: on paper, then in the rock
---------------------------------------------------------------------------

-- the tiles of a pool at x, y (its corner) whose floor is on level z: {{x, y, z, sky}}
local function pool_tiles(k, x, y, z, high, outside, river)
    local out = {}
    for zz = z, z + high - 1 do
        for xx = x, x + k.w - 1 do for yy = y, y + k.h - 1 do table.insert(out, {x = xx, y = yy, z = zz, low = zz == z, river = river}) end end
    end
    if outside then
        for xx = x, x + k.w - 1 do for yy = y, y + k.h - 1 do table.insert(out, {x = xx, y = yy, z = z + 1, sky = true}) end end
    end
    return out
end

local function whole(t) return t ~= nil and t.shape == 'WALL' and not t.liquid and not t.aquifer and not t.feature and not t.building
    and not t.designated and t.material ~= 'TREE' and t.material ~= 'CONSTRUCTION' end

-- whole rock (the moat's pool: open ground over it) with a ring of the same round it
local function ground_for(W, k, x, y, z, high, outside)
    for zz = z - 1, z + high - (outside and 1 or 0) do
        for xx = x - 1, x + k.w do for yy = y - 1, y + k.h do
            if not whole(W.T(xx, yy, zz)) then return false end
        end end
    end
    if outside then
        for xx = x - 1, x + k.w do for yy = y - 1, y + k.h do
            local t = W.T(xx, yy, z + 1)
            if not t or not t.outside or t.liquid or t.building or not (t.shape == 'FLOOR' or t.shape == 'SHRUB' or t.shape == 'PEBBLES') then return false end
        end end
    end
    return true
end

-- f() with the pool on the map as the planner reads it, and what its survey would say of it; the real reads are back after
-- (0.118g) only: the pool's tiles by their keys, the one still water the planner may take: every other reads as salt (liquid all
-- the same). Fort B has a pond of its own under its wells, eleven tiles of 2/7: both farm rooms of the ninth game were planned on
-- it, z 167, the bench's pools at z 170 and 166 left full and untouched
local function on_paper(W, tiles, survey, magma, f, only)
    local real, last = W.T, W.water_survey
    local read = real
    if only then
        read = function(x, y, z)
            local t = real(x, y, z)
            if t and t.liquid and not t.magma and not only[key(x, y, z)] then t.salt = true end
            return t
        end
        W.T = read
    end
    if tiles then
        local pool = {}
        for _, c in ipairs(tiles) do
            pool[key(c.x, c.y, c.z)] = c.sky and {shape = 'EMPTY', material = 'AIR', outside = true}
                or {shape = c.low and 'FLOOR' or 'EMPTY', material = c.river and 'RIVER' or 'STONE', liquid = true, depth = 7, magma = magma or nil}
        end
        W.T = function(x, y, z)
            local v = pool[key(x, y, z)]
            if not v then return read(x, y, z) end
            local c = {}
            for a, b in pairs(v) do c[a] = b end
            return c
        end
    end
    W.water_survey = function() return survey end
    -- the hall's search in one go: between two calls it would read the map without the pool on it
    local SL, on, secs = try(reqscript, 'ai-slices'), nil, W.FORGE_SECONDS
    if type(SL) == 'table' then on, SL.HUNT_ON = SL.HUNT_ON, false end
    W.FORGE_SECONDS = 2
    local ok, r = pcall(f)
    W.T, W.water_survey, W.FORGE_SECONDS = real, last, secs
    if type(SL) == 'table' then SL.HUNT_ON = on end
    if not ok then return {ok = false, error = tostring(r):sub(1, 200)} end
    return r
end

local function middle()
    local W, n, sx, sy, zs = works(), 0, 0, 0, {}
    for _, c in ipairs(W.citizens() or {}) do
        n, sx, sy = n + 1, sx + c.x, sy + c.y
        table.insert(zs, c.z)
    end
    if n == 0 then return nil end
    table.sort(zs)
    return {x = sx // n, y = sy // n, low = zs[1], high = zs[#zs]}
end

function W_floor(x, y, z)
    local t = works().T(x, y, z)
    return t ~= nil and t.shape == 'FLOOR' and not t.outside and not t.building and not t.liquid
end

-- (0.118) the one-pit forge's stair comes up two tiles north-west of its pit (ai-waterworks magma_at): its places
-- under the floors of the fort's lowest level first, or it is dug where nobody can walk to it. true: stopped
local function under_floors(W, k, mid, levels, f)
    local function rocky(x1, y1, x2, y2, z)
        for x = x1, x2 do for y = y1, y2 do if not whole(W.T(x, y, z)) then return false end end end
        return true
    end
    for r = 0, 24 do for dx = -r, r do for dy = -r, r, (math.abs(dx) == r) and 1 or math.max(1, 2 * r) do
        local sx, sy = mid.x + dx, mid.y + dy
        for _, z in ipairs(W_floor(sx, sy, mid.low) and levels or {}) do
            local ok = rocky(sx, sy, sx + 4, sy + 4, z + 1)
            for zz = z + 2, mid.low - 1 do ok = ok and rocky(sx, sy, sx, sy, zz) end
            for i = 1, ok and 4 or 0 do
                local d = N8[i]
                local mx, my = sx + 2 - 4 * d[1], sy + 2 - 4 * d[2]           -- (the shore, four tiles from the pit)
                local x, y = d[1] == 1 and mx - k.w + 1 or d[1] == -1 and mx or mx - 1, d[2] == 1 and my - k.h + 1 or d[2] == -1 and my or my - 1
                if f(x, y, z, {bodies = {}, waters = {}, magma = {top_nearest = {x = mx, y = my, z = z}}}) then return true end
            end
        end
    end end end
    return false
end

-- each place worth a look: f(x, y, z, survey) -> true to stop
local function places(kind, k, high, mid, f, banks)
    local W = works()
    if kind == 'moat' then
        for _, e in ipairs(W.entrances()) do
            for _, side in ipairs(W.moat_sides(e)) do
                for far = 9, 27, 3 do
                    for _, off in ipairs({-12, 8, -20, 16, -3}) do
                        local cx, cy = e.x + side.dir[1] * far - side.dir[2] * off, e.y + side.dir[2] * far + side.dir[1] * off
                        local x, y, z = cx - k.w // 2, cy - k.h // 2, side.z - 1
                        -- the pool's tile nearest to the gate stands for the river
                        local n = {x = math.max(x, math.min(x + k.w - 1, e.x)), y = math.max(y, math.min(y + k.h - 1, e.y)), z = z}
                        if banks then n = {x = n.x == x and x + k.w - 1 or x, y = n.y == y and y + k.h - 1 or y, z = z} end      -- (across the water from the gate)
                        if f(x, y, z, {bodies = {{kind = 'river', nearest = n, tiles = k.w * k.h, z1 = z, z2 = z}}, waters = {}}) then return end
                    end
                end
            end
        end
        return
    end
    if kind == 'pump' then
        -- from each fort floor that could be over its stair: the pool where the stack's line begins (the pump stack's part)
        for r = 0, 24 do for dx = -r, r do for dy = -r, r, (math.abs(dx) == r) and 1 or math.max(1, 2 * r) do
            local cx, cy = mid.x + dx, mid.y + dy
            local t = W_floor(cx, cy, mid.low)
            for i = 1, t and 4 or 0 do for _, s in ipairs({1, -1}) do
                local d = N8[i]
                local sx, sy = cx + 2 * d[2] * s - 4 * d[1], cy - 2 * d[1] * s - 4 * d[2]
                local far = high % 2 == 1 and 8 or 1
                if W_floor(sx + far * d[1], sy + far * d[2], mid.low) then
                    local x, y = d[1] == 1 and sx - k.w + 1 or d[1] == -1 and sx or sx - 2, d[2] == 1 and sy - k.h + 1 or d[2] == -1 and sy or sy - 2
                    local z = mid.low - 1 - high
                    if f(x, y, z, {bodies = {{kind = 'pool', tiles = k.w * k.h, nearest = {x = sx, y = sy, z = z}}}, waters = {}}) then return end
                end
            end end
        end end end
        return
    end
    local levels = {}
    if high > 1 and kind == 'magma' then levels = {mid.low - 3, mid.low - 5}
    elseif kind == 'magma' then for z = mid.low - 3, mid.low - 9, -2 do table.insert(levels, z) end
    else for z = mid.high, math.max(mid.low, mid.high - 3), -1 do table.insert(levels, z - 1) end end
    if kind == 'magma' and high == 1 and under_floors(W, k, mid, levels, f) then return end
    -- (0.118g) a second and a third time a tile aside: three places of fort B had whole rock on the coarse net, none for the high pond
    for aside = 0, kind == 'irrigation' and 2 or 0 do for r = 6 + aside, 24, 3 do
        for _, z in ipairs(levels) do
            for dx = -r, r, 3 do for dy = -r, r, (math.abs(dx) == r) and 3 or 2 * r do
                local x, y = mid.x + dx, mid.y + dy
                local shore = {x = dx < 0 and x + k.w - 1 or x, y = y + 1, z = z}
                local survey = {bodies = {}, waters = {}, magma = kind == 'magma' and {top_nearest = shore} or nil}
                if kind == 'magma' and high > 1 then
                    local n = {x = shore.x, y = shore.y, z = z + high - 1, d = r}
                    survey.waters[1] = {kind = 'magma', magma = 'pool', d = r, tiles = k.w * k.h * high, volume = 7 * k.w * k.h * high,
                                        nearest = n, top = n, z1 = z, z2 = z + high - 1}
                end
                if f(x, y, z, survey) then return end
            end end
        end
    end end
end

-- nil and why, or {tiles, survey, plan}
function find(kind, opts, high, power)
    local W, k = works(), WORK_KINDS[opts.forge and 'hall' or kind]
    local mid = middle()
    if not mid then return nil, 'no citizens' end
    local tried, stop, found, why = 0, os.clock() + (opts.forge and 3 or power and 2 or 1) * SECONDS, nil, nil
    places(kind, k, high, mid, function(x, y, z, survey)
        if tried >= TRIES * (power and 6 or 1) or os.clock() > stop then return true end
        local deep = kind == 'pump' and 1 or high              -- (the pump's `high` is its lift)
        if not ground_for(W, k, x, y, z, deep, kind == 'moat') then return false end
        tried = tried + 1
        local tiles = pool_tiles(k, x, y, z, deep, kind == 'moat', opts.banks)
        local dry = {dry_run = true}
        for a, b in pairs(opts) do dry[a] = b end
        local own
        if kind == 'irrigation' then
            own = {}
            for _, c in ipairs(tiles) do own[key(c.x, c.y, c.z)] = true end
        end
        local r = on_paper(W, tiles, survey, kind == 'magma', function() return W.step(kind, dry) end, own)
        local src = own and r.ok and r.plan and r.plan.src
        if src and not own[key(src.x, src.y, src.z)] then r = {ok = false, error = 'the fort\'s own water would feed it, not the pool'} end
        if r.ok and r.plan and power then          -- (0.112) and its power on paper too
            local pr = on_paper(W, tiles, survey, false, function()
                local pl, no = W.plan_power({plan = r.plan})
                return {ok = pl ~= nil, error = no}
            end)
            if not pr.ok then r = {ok = false, error = 'its power: ' .. tostring(pr.error)} end
        end
        if r.ok and r.plan and opts.banks then     -- (0.118) no test of the other banks where the named tile will do
            dry.banks = nil
            if on_paper(W, tiles, survey, false, function() return W.step(kind, dry) end).ok then r = {ok = false, error = 'the bank the survey names will do there'} end
        end
        if r.ok and r.plan then found = {tiles = tiles, survey = survey, plan = r.plan, own = own} return true end
        why = why or r.error
    end, opts.banks)
    if found then return found end
    return nil, tried == 0 and 'no whole rock for a pool near the fort' or ('%d places tried on paper: %s'):format(tried, tostring(why))
end

-- (0.117) a tile of the work dug now, when it is marked or a dig job was made of the mark (DF takes the mark off then: such
-- tiles waited for a miner); never a hole under somebody
function dig_quick(W, c)
    local tt = W.T(c.x, c.y, c.z)
    if not tt or not (tt.designated or W.job_on(c.x, c.y, c.z)) then return end
    if c.text == 'h' then
        for _, u in ipairs(W.citizens() or {}) do if u.x == c.x and u.y == c.y and u.z == c.z then return end end
    end
    W.dig_now(c.x, c.y, c.z)
end

-- a tile of rock made floor or open space; the rest of what the game keeps of it as DFHack's own tools leave it
function open_tile(c)
    local b = dfhack.maps.getTileBlock(c.x, c.y, c.z)
    local d = dfhack.maps.getTileFlags(c.x, c.y, c.z)
    if not b or not d then return false end
    b.tiletype[c.x % 16][c.y % 16] = (c.sky or c.low == false) and df.tiletype.OpenSpace or c.river and df.tiletype.RiverN or df.tiletype.StoneFloor1
    d.dig, d.hidden = df.tile_dig_designation.No, false
    dfhack.maps.enableBlockUpdates(b, true, true)
    return true
end

local function fill(tiles, magma)
    local L, wet = reqscript('modtools/spawn-liquid'), 0
    for _, c in ipairs(tiles) do if not open_tile(c) then return false end end
    for _, c in ipairs(tiles) do
        if not c.sky then
            L.spawnLiquid(xyz2pos(c.x, c.y, c.z), 7, magma and df.tile_liquid.Magma or df.tile_liquid.Water)
            local t = works().T(c.x, c.y, c.z)
            if t and t.liquid and (t.magma == true) == magma then wet = wet + 1 end
        end
    end
    return wet > 0, wet
end

-- the work's parts at a dwarf inside, all of one stone that stands magma; the fort's own stay where they are
-- (0.118) a lever and its link want three mechanisms: fort B's siege lane, wells and gates take twenty before them (the eighth game:
-- 27 days for a link, and a leak's scene has 40)
WORK_ITEMS = {{'FLOODGATE', 1}, {'TRAPPARTS', 24}, {'HATCH_COVER', 1}}
SHOP_PARTS = {{'ANVIL', 1}, {'BOULDER', 4}}
PUMP_ITEMS = {{'TRAPPARTS', 8}, {'BLOCKS', 6}, {'PIPE_SECTION', 6}, {'TRAPCOMP', 6, 'ITEM_TRAPCOMP_ENORMOUSCORKSCREW'}}      -- (a pump: a block, a pipe, a corkscrew; axles, wheel and mill are the fort's own work)
JOB_ITEMS = {{'BAR', 2}}
STONES = {'BAUXITE', 'DOLOMITE', 'OBSIDIAN', 'ALUNITE', 'ANORTHOSITE'}
-- (from the raws' own list, as ai-military-uniforms does: findSubtype gave none there)
function subtype_of(id)
    for i, d in ipairs(df.global.world.raws.itemdefs.trapcomps) do if d.id == id then return d.subtype or i end end
end
local function safe_stone(W)
    for _, s in ipairs(STONES) do
        local mi = dfhack.matinfo.find('INORGANIC:' .. s)
        local h = mi and try(function() return mi.material.heat end)
        if h and W.magma_safe_heat({mat_fixed_temp = h.mat_fixed_temp, melting_point = h.melting_point, boiling_point = h.boiling_point,
                                    ignite_point = h.ignite_point, heatdam_point = h.heatdam_point}) then return mi end
    end
end
local function lay_parts(W, shop)
    local maker
    for _, u in ipairs(dfhack.units.getCitizens(true)) do if dfhack.units.isAdult(u) then maker = u break end end
    local stone = safe_stone(W)
    if not maker or not stone then return 0, 'no dwarf to lay them by, or no stone in this world that stands magma' end
    local n, want = 0, {table.unpack(WORK_ITEMS)}
    for _, p in ipairs(shop == 'pump' and PUMP_ITEMS or shop == 'job' and JOB_ITEMS or {}) do table.insert(want, p) end
    if shop == 'pump' then shop = nil end
    for _, p in ipairs(shop and SHOP_PARTS or {}) do table.insert(want, p) end
    for _, p in ipairs(want) do
        local mi = (p[1] == 'ANVIL' or p[1] == 'BAR') and dfhack.matinfo.find('INORGANIC:IRON') or stone
        for _ = 1, p[2] do
            local ok, items = pcall(dfhack.items.createItem, maker, df.item_type[p[1]], p[3] and subtype_of(p[3]) or -1, mi.type, mi.index, false)
            if not ok or type(items) ~= 'table' or #items == 0 then return n, 'createItem ' .. p[1] .. ': ' .. tostring(items):sub(1, 80) end
            for _, it in ipairs(items) do it.flags.forbid = false; n = n + 1 end
        end
    end
    return n
end

---------------------------------------------------------------------------
-- The leak, and what is seen
---------------------------------------------------------------------------

-- a tile of whole rock beside the work's own water, on the fort's side of its gate, that touches nothing else open
function leak_tile(W, p)
    local mine, up = {}, {[key(p.plug.x, p.plug.y, p.gate.z)] = true}
    for _, c in ipairs(p.tiles) do mine[key(c.x, c.y, c.z)] = true end
    for _, c in ipairs(p.upstream or {}) do up[key(c.x, c.y, c.z)] = true end
    local best, near
    for _, c in ipairs(p.wet) do
        if not up[key(c.x, c.y, c.z)] and not (c.x == p.gate.x and c.y == p.gate.y) then
            for i = 1, 4 do
                local x, y, ok = c.x + N8[i][1], c.y + N8[i][2], true
                ok = not mine[key(x, y, c.z)] and whole(W.T(x, y, c.z))
                for _, d in ipairs(ok and N8 or {}) do
                    local k = key(x + d[1], y + d[2], c.z)
                    if up[k] or not mine[k] and not whole(W.T(x + d[1], y + d[2], c.z)) then ok = false end
                end
                local far = math.max(math.abs(x - p.gate.x), math.abs(y - p.gate.y))
                if ok and (not near or far < near) then best, near = {x = x, y = y, z = c.z, low = true}, far end
            end
        end
    end
    return best
end

local COAL = {}
local function each_item(kind, f) for _, it in ipairs(df.global.world.items.other[kind]) do f(it) end end
local function token(it) return try(function() return dfhack.matinfo.decode(it):getToken() end) or '' end

-- (0.117) a bar on its way to the pile burns in no furnace; a job that can't be read is taken for one that burns it
local function hauled(it)
    return try(function()
        local j = dfhack.items.getSpecificRef(it, df.specific_ref_type.JOB).data.job
        return df.job_type.attrs[j.job_type].type == df.job_type_class.Hauling
    end) == true
end

-- one piece ordered at the magma forge with no fuel to be had; {asked, done, fuel, made, error}
local function forge_job(run, W, t)
    local j = run.job
    if not j then
        j = {asked = t, made = 0}
        run.job = j
        each_item('BAR', function(it)                       -- (COAL:CHARCOAL, COAL:COKE)
            if token(it):find('^COAL') and not it.flags.forbid then it.flags.forbid = true end
        end)
        j.next = df.global.item_next_id
        local out = try(dfhack.run_command_silent, 'workorder', '{"amount_total":1,"job":"MakeCrafts","material":"INORGANIC:IRON"}')
        if out == nil then j.error = 'the order could not be placed' end
        return
    end
    if j.done then return end
    -- (0.117) a fort with no fuel burns new: forbidden as it comes; only what a job had taken by then is fuel that was to be had
    j.fuel = j.fuel or 0
    -- which forge works iron crafts: the magma forge's own, or another's
    try(function()
        for _, w in ipairs(df.global.world.buildings.other.WORKSHOP_MAGMA_FORGE) do
            for _, job in ipairs(w.jobs) do
                if job.job_type == df.job_type.MakeCrafts and job.flags.working then j.at_forge = j.at_forge or t end
            end
        end
    end)
    each_item('BAR', function(it)
        if token(it):find('^COAL') and not it.flags.forbid then
            if it.flags.in_job and not hauled(it) then j.fuel = j.fuel + 1 end
            it.flags.forbid = true
        end
    end)
    for _, kind in ipairs(CRAFTS) do each_item(kind, function(it)
        if it.id >= j.next and token(it) == 'INORGANIC:IRON' then j.done, j.made = t, j.made + 1 end
    end) end
end
CRAFTS = {'FIGURINE', 'AMULET', 'SCEPTER', 'CROWN', 'RING', 'EARRING', 'BRACELET'}
OBSIDIAN = 30                  -- boulders laid down: the AI's rule wants 12 free, and other benches take of them once they are allowed
GOODS_KEPT = {'FIGURINE', 'AMULET', 'SCEPTER', 'CROWN', 'RING', 'EARRING', 'BRACELET', 'TOY', 'INSTRUMENT', 'TOTEM', 'SMALLGEM'}
GLASS = {'ROUGH', 'FLASK', 'WINDOW', 'GOBLET', 'BOX', 'TRAPPARTS'}

-- what was made of obsidian and of glass since it was staged
local function look_goods(run, t)
    run.stage, run.stages.planned = run.stage or 'planned', run.stages.planned or t
    local n, glass = 0, 0
    for _, kind in ipairs(CRAFTS) do each_item(kind, function(it) if it.id >= run.next and token(it) == 'INORGANIC:OBSIDIAN' then n = n + 1 end end) end
    for _, kind in ipairs(GLASS) do each_item(kind, function(it) if it.id >= run.next and token(it):find('^GLASS') then glass = glass + 1 end end) end
    run.goods = {obsidian = n, glass = glass}
end

-- the stack's power, asked for once the stack is done, and what its machine shows
local function look_power(run, W, t)
    local st = W.load_state()
    local pw = st.works.power
    if pw and pw.stage ~= 'retired' then run.power_begun = true
    elseif not run.power_begun then pw = nil end          -- (0.117: an older stack's, also after a refused try)
    if not pw and st.works.pump.stage == 'done' and not st.works.pump.shut and (run.power_try or 0) <= t then
        run.power_try = t + 1200
        run.power = {asked = run.power and run.power.asked or t}
        local r = W.step('power', {})
        if not r.ok then run.power.refused = tostring(r.error):sub(1, 200) end
        return
    end
    if not pw then return end
    if run.quick and pw.stage == 'digging' then
        for _, l in ipairs({pw.plan.dig, pw.plan.dig2 or {}}) do for _, c in ipairs(l) do dig_quick(W, c) end end
    end
    run.power = {asked = run.power and run.power.asked or t, stage = pw.stage, why = pw.why, source = pw.plan.source, cur = pw.power, need = pw.power_need,
                 paused = pw.paused, running = pw.stage == 'running' and (run.power and run.power.running or t) or nil}
end

local function look(run)
    local W, t = works(), now()
    if run.kind == 'goods' then return look_goods(run, t) end
    local wk = W.load_state().works[run.id]
    if type(wk) ~= 'table' then run.why = run.kind == 'mist' and 'no mist work begun yet' or 'the work is gone from the record' return end
    if wk.stage ~= run.stage then run.stage = wk.stage; run.stages[wk.stage] = run.stages[wk.stage] or t end
    run.why, run.dose, run.held_shut = wk.why, wk.dose, wk.shut
    local p = wk.plan
    if run.quick and wk.stage == 'digging' then
        for _, l in ipairs({p.dig, wk.dig2 and p.dig2 or {}}) do
            for _, c in ipairs(l) do dig_quick(W, c) end
        end
    end
    local g = W.building(p.gate.x, p.gate.y, p.gate.z, 'Floodgate')
    local was = run.gate
    run.gate = W.gate_state(g)
    if run.gate == 'open' and was ~= 'open' then run.opened_at = run.opened_at or t end
    if run.gate == 'closed' and was and was ~= 'closed' then run.shut_at = t end
    -- nobody may stand in it
    local at = {}
    for _, c in ipairs(p.tiles) do at[key(c.x, c.y, c.z)] = true end
    if run.leak then at[key(run.leak.x, run.leak.y, run.leak.z)] = true end
    for _, c in ipairs(W.citizens() or {}) do
        if at[key(c.x, c.y, c.z)] then
            local tt = W.T(c.x, c.y, c.z)
            if tt and tt.liquid and (tt.magma or (tt.depth or 0) >= 4) then run.hurt[key(c.x, c.y, c.z)] = t end
        end
    end
    if run.ask_power then look_power(run, W, t) end
    if run.ask_job and wk.stage == 'done' then forge_job(run, W, t) end
    if run.kind == 'mist' then
        local row = {}
        pcall(W.mist_row, row, wk)
        if row.flowing then run.flowing = run.flowing or t end
    end
    local lk = run.leak
    if not lk and run.want == 'filling' and wk.stage == 'filling' and (run.gate == 'opening' or run.gate == 'open')
                and (p.style ~= 'hall' or wk.breached_at)
            or not lk and run.want == 'after' and wk.stage == 'done' and run.gate == 'open' and wk.gate_proven then
        local c = leak_tile(W, p)
        if not c then run.no_leak = 'no whole rock beside its water' return end
        if open_tile(c) then
            W.wake_flow(c.x, c.y, c.z)
            run.leak = {x = c.x, y = c.y, z = c.z, at = t, tiles = 0}
        end
        return
    end
    if lk then
        local n = 0
        for _, d in ipairs({{0, 0}, table.unpack(N8)}) do
            local k = key(lk.x + d[1], lk.y + d[2], lk.z)
            local tt = not (at[k] and not (d[1] == 0 and d[2] == 0)) and W.T(lk.x + d[1], lk.y + d[2], lk.z)
            if tt and tt.liquid then n = n + 1 end
        end
        lk.tiles = math.max(lk.tiles, n)
        if n > 0 and not lk.wet_at then lk.wet_at, lk.gate = t, run.gate end      -- (0.117: the gate as it got wet)
        if lk.wet_at and not lk.shut_at and run.gate == 'closed' then lk.shut_at = t end
    end
end

local function follow(run)
    local function beat()
        if S ~= run or dfhack.isMapLoaded() ~= true then return end
        local ok, err = pcall(look, run)
        if ok then run.looked, run.fails = now(), 0
        else
            run.error, run.fails = tostring(err):sub(1, 200), (run.fails or 0) + 1
            if run.fails >= FAILS then run.broken = true return end
        end
        dfhack.timeout((run.gate == 'opening' or run.leak and not run.leak.shut_at) and LOOK or BEAT, 'ticks', beat)
    end
    dfhack.timeout(LOOK, 'ticks', beat)
end

---------------------------------------------------------------------------
-- The staging
---------------------------------------------------------------------------

-- no pool: the fort's own mist work looked at, or a pile of obsidian laid down
function watch_only(a, dry)
    local W = works()
    if a.kind == 'mist' and W.load_state().works.mist then return reject('this fort has a mist work already') end
    if dry then return {ok = true, dry_run = true, kind = a.kind} end
    local n, short, kept = 0, nil, 0
    if a.kind == 'goods' then
        local mi = dfhack.matinfo.find('INORGANIC:OBSIDIAN')
        for _, u in ipairs(mi and dfhack.units.getCitizens(true) or {}) do
            if n == 0 and dfhack.units.isAdult(u) then
                for _ = 1, OBSIDIAN do
                    local ok, items = pcall(dfhack.items.createItem, u, df.item_type.BOULDER, -1, mi.type, mi.index, false)
                    if ok and type(items) == 'table' then n = n + #items else short = tostring(items):sub(1, 80) end
                end
            end
        end
        if n == 0 then return {ok = false, error = 'no obsidian could be laid down: ' .. tostring(short)} end
        -- (0.117) crafts are ordered only by a fort short of goods to sell: fort B had 463 where it wants 198, every season
        -- for three years. Those it has are forbidden on the copy (its cups are not: the dwarves drink from them)
        for _, kind in ipairs(GOODS_KEPT) do each_item(kind, function(it)
            if not it.flags.forbid and not it.flags.artifact and not it.flags.trader then it.flags.forbid, kept = true, kept + 1 end
        end) end
    end
    S = {kind = a.kind, id = a.kind, start = now(), stages = {}, hurt = {}, next = df.global.item_next_id}
    follow(S)
    return {ok = true, what = 'works', name = a.kind, units = {}, parts = n, forbidden = kept > 0 and kept or nil}
end

function stage(a, dry, T)
    if a.kind == 'mist' or a.kind == 'goods' then return watch_only(a, dry) end
    local kind, k = a.kind, WORK_KINDS[a.kind]
    if not k then return reject('works: kind irrigation, moat, magma, pump, mist or goods') end
    if a.leak ~= nil and a.leak ~= 'filling' and a.leak ~= 'after' then return reject('works: leak filling or after') end
    if a.forge ~= nil and (type(a.forge) ~= 'table' or kind ~= 'magma') then return reject('works: forge is a table, for magma') end
    local high = math.tointeger(tonumber(a.high or a.forge and 3 or 1))
    if not high or high < 1 or high > 4 or (high > 1 and kind ~= 'irrigation' and kind ~= 'pump' and not a.forge) then return reject('works: high 1-4, the farm room\'s pond alone') end
    local g = T.danger_about(false)
    if g then return reject('there is already a threat on the map (' .. T.plain_name(g) .. ')') end
    if kind == 'moat' and df.global.cur_year_tick >= 302400 - MOAT_DAYS * 1200 then return reject('it is winter within ' .. MOAT_DAYS .. ' days: a pool outside would freeze') end
    local W = works()
    local id = kind == 'magma' and 'magma:' .. (a.shop or 'MagmaForge') or kind
    local old = W.load_state().works[id]
    if old and old.stage ~= 'retired' then return reject('this fort has such a work under way already (' .. tostring(old.stage) .. ')') end
    local power = a.power == true and W.load_state().works.power
    if power and power.stage ~= 'retired' then return reject('this fort has a powered stack already (' .. tostring(power.stage) .. ')') end
    local opts = {shop = a.shop, forge = a.forge, pressure_step = a.pressure_step == true, plain = true, banks = kind == 'moat' and a.banks == true or nil}
    local at, why = find(kind, opts, high, a.power == true)
    if not at then return reject('works: ' .. why) end
    local spot = {x = at.tiles[1].x, y = at.tiles[1].y, z = at.tiles[1].z}
    if dry then return {ok = true, dry_run = true, kind = kind, spot = spot, dig = #at.plan.dig} end
    local ok, wet = fill(at.tiles, kind == 'magma')
    if not ok then return {ok = false, error = 'the pool does not read back as full'} end
    -- (0.118g) the bench's magma is no spill: the hazards' rule saw 22 tiles "where no magma belongs", and shut the forge hall's gate
    -- the moment its proof had opened it, for as long as the pool stood
    if kind == 'magma' then pcall(function() reqscript('ai-hazards').known_magma(at.tiles) end) end
    -- (the pool is real now: only the survey's word for it is still ours)
    local r = on_paper(W, nil, at.survey, false, function() return W.step(kind, opts) end, at.own)
    if not r.ok then return {ok = false, error = 'the pool is there, but the first step was refused: ' .. tostring(r.error):sub(1, 200)} end
    local n, short = 0, nil
    if a.parts ~= false then n, short = lay_parts(W, kind == 'pump' and 'pump' or a.job and 'job' or kind == 'magma') end
    S = {kind = kind, id = id, start = now(), quick = a.quick ~= false, want = a.leak, stages = {}, hurt = {},
         ask_power = a.power == true, ask_job = a.job == true}
    look(S)
    follow(S)
    return {ok = true, what = 'works', name = id, units = {}, spot = spot, pool = wet, parts = n, parts_short = short, dig = #at.plan.dig}
end

function facts()
    if not S or S.start > now() then return nil end
    local n = 0
    for _ in pairs(S.hurt) do n = n + 1 end
    return {kind = S.kind, id = S.id, stage = S.stage, why = S.why, shut = S.held_shut, stages = S.stages, gate = S.gate, opened_at = S.opened_at,
            shut_at = S.shut_at, dose = S.dose, leak = S.leak, power = S.power, job = S.job, goods = S.goods, flowing = S.flowing, no_leak = S.no_leak, hurt = n, error = S.error,
            broken = S.broken or now() - (S.looked or S.start) > (FAILS + 1) * BEAT or nil}
end
