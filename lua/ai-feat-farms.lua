-- ai-feat-farms (0.106): one crop a plot a season, brewing kept going while
-- drink is thin, and the end of the "Drop-off inaccessible" storms.
--
-- The storms (5 Dec, six forts; D's book 10,923 cancels). No stockpile, bin or
-- hospital chest is at fault. A dwarf still carrying something (gear of a squad
-- just left, an empty barrel, goods for a bin) is put in a burrow (the AI's
-- recreation burrow, the alarm's or the weather's shelter); the pile he was
-- going to lies outside it, and DF makes and cancels the same store job every
-- tick, the dwarf standing still (DF bugs 340 and 10122). E, spring 253: Nil
-- put in the recreation burrow, his first cancel 44 ticks later, 2,536 cancels
-- in the next 2,535 ticks. So the hands are emptied: what he carries for that
-- job is laid at his feet, for a hauler who may walk to the pile.
--
-- The brewing: in all six forts the first still stands 12 tiles from the main
-- stair, so an alarm with that stair's gate open left it outside the shelter
-- and nobody brewed (somebody at a still in 0 of 13 alarm snapshots with brew
-- jobs, 54 of 80 calm ones). The still and its plants, barrels
-- and pots are put in the shelter while drink is thin and no danger is near.
--@module = true
PART_VERSION = '0.110.0'

local U = reqscript('ai-util')

LOOK_TICKS = 50          -- the hands are looked at this often
HITS = 3                 -- looks with the same item, the same spot and a new job each time
HIT_TICKS = 600          -- a look older than this no longer counts
AFTER_TICKS = 1200       -- one just freed: his next piece goes at the first look
SPOTS_MAX = 200          -- tiles of plants, barrels and pots put in the shelter at most
SPOT_REACH = 12          -- ... within this many tiles of the still (and a level)
DANGER_REACH = 30        -- a danger this near the still: it stays out of the shelter
PICKS_MAX = 4            -- a plot's crop changed at most this often in one season
TILE_KEY = 'ai-overseer/farms_shelter_tiles'   -- the tiles added to the shelter, in the save
local KEY = 'ai_feat_farms_state'       -- outlives a reload of this file

local function state()
    local S = rawget(_G, KEY)
    if type(S) ~= 'table' then
        S = {gen = 0, hits = {}, freed = 0, last = {}, tiles = {}}
        rawset(_G, KEY, S)
    end
    return S
end

local function now_tick() return U.now_tick(0) end

---------------------------------------------------------------------------
-- One crop a plot a season (ai-builder-farms set_farm_crops asks here).
-- The old test called a crop wrong once the store held no seed of it, but
-- sowing it is what empties the store: 45% of 9,900 changes went back to the
-- crop before. Kept in farm_crops data: picks[plot] = {{n = which season (year
-- * 4 + season), t = {plant indexes it has had}} x 4}.
---------------------------------------------------------------------------

-- Is something sown, growing or being sown on the plot? nil: can't be read.
function sown(b)
    local ok, yes = pcall(function()
        for _, j in ipairs(b.jobs) do
            if df.job_type[j.job_type] == 'PlantSeeds' then return true end
        end
        for _, c in ipairs(b.contained_items) do
            local t = df.item_type[c.item:getType()]
            if t == 'SEEDS' or t == 'PLANT' then return true end
        end
        return false
    end)
    if not ok then return nil end
    return yes
end

-- Sown now, or seen sown within a month (between a harvest and the next sowing)? By this
-- script's own looks, forgotten when it is loaded again.
SOWN_AT = SOWN_AT or {}
local LATELY = 28 * 1200
function sown_lately(b)
    local now = df.global.cur_year * 403200 + df.global.cur_year_tick
    if sown(b) == true then SOWN_AT[b.id] = now return true end
    local at = SOWN_AT[b.id]
    return at ~= nil and now >= at and now - at < LATELY
end

-- The record of plot `key` for season slot s (0-3), whose next (or present)
-- turn is season number n; a new turn starts a new one.
function pick_record(data, key, s, n)
    if type(data.picks) ~= 'table' then data.picks = {} end
    local p = data.picks[key]
    if type(p) ~= 'table' then p = {{}, {}, {}, {}}; data.picks[key] = p end
    local r = p[s + 1]
    if type(r) ~= 'table' or r.n ~= n or type(r.t) ~= 'table' then
        r = {n = n, t = {}}
        p[s + 1] = r
    end
    return r
end

function was_picked(r, idx)
    for _, i in ipairs(r and r.t or {}) do if i == idx then return true end end
    return false
end

-- The candidates this plot has not had this season; none once it has changed
-- PICKS_MAX times.
function fresh(r, cands)
    local out = {}
    if #(r and r.t or {}) > PICKS_MAX then return out end
    for _, c in ipairs(cands) do if not was_picked(r, c.idx) then table.insert(out, c) end end
    return out
end

-- Is the crop that fits the slot still the right one? A later season's is
-- judged when it comes. This season's: seeds in store, or the plot is sown (or
-- can't be read), or nothing else is left to try.
function crop_stands(is_now, seeds, b, others)
    return not is_now or seeds > 0 or others == 0 or sown(b) ~= false
end

-- (0.109.1) Drinks of several kinds. The night of 24 Dec: 25-32 of 28-37 plots in
-- A, B and C grew plump helmets in every season, 97-100% of 1,000-1,400 drinks was
-- their wine, and 43-63 citizens were upset by the same booze for years.
-- set_farm_crops variety gave a second crop one plot at most, so its seeds never
-- multiplied. crop_kinds: how many plots each brewable crop has in each season;
-- other(): the crop to take over a plot of the commonest one, which keeps half
-- the brewing plots; each other crop gets as many plots as its seeds sow (one at least).
function crop_kinds(plots, brews)
    local n, total, main = {[0] = {}, {}, {}, {}}, {}, {}
    for _, b in ipairs(plots) do
        for s = 0, 3 do
            local idx = b.plant_id[s]
            local raw = idx and idx >= 0 and df.plant_raw.find(idx)
            if raw and brews(raw) ~= nil then
                n[s][idx] = (n[s][idx] or 0) + 1
                total[s] = (total[s] or 0) + 1
                local m = main[s]
                if not m or n[s][idx] > n[s][m] or (n[s][idx] == n[s][m] and idx < m) then main[s] = idx end
            end
        end
    end
    local function other(s, cur, cands, tiles)
        if cur ~= main[s] or n[s][cur] - 1 < math.ceil(total[s] / 2) then return nil end
        local best
        for _, c in ipairs(cands) do
            local have = n[s][c.idx] or 0
            if c.brews and c.idx ~= cur and have < math.max(1, c.seeds // math.max(1, tiles)) then
                local bh = best and (n[s][best.idx] or 0)
                if not best or have < bh or (have == bh and (c.seeds > best.seeds
                        or (c.seeds == best.seeds and c.idx < best.idx))) then best = c end
            end
        end
        if best then
            n[s][best.idx] = (n[s][best.idx] or 0) + 1
            n[s][cur] = n[s][cur] - 1
        end
        return best
    end
    return {n = n, main = main, other = other}
end

NEAR_GATE = 25           -- a field under the sky within this of a way in, where there is room: the
                         -- first fit from the north-west corner lay past the leash

-- (0.109.1) Is a tile near one of the surface gates? nil: no gate known.
function near_gate()
    local N, G = reqscript('ai-near-gates'), reqscript('ai-gates').GATES
    local gates = type(G) == 'table' and G.scanned and N.gate_list(G.entrances) or {}
    if #gates == 0 then return nil end
    return function(x, y, z)
        local _, near = N.reach({x = x, y = y, z = z}, gates, NEAR_GATE)
        return near
    end
end

-- (0.109.1) The test for a plot's tile under the sky: a surface crop the fort has
-- seeds of grows in its biome. 3-4 plots in A, B and C lay on the mountain's side of
-- the embark, where none does. nil (no test) while there is no such seed. A tree's
-- seed has no season and is none. drink (a field for other drinks): a crop a still
-- brews that grows this season or the next, else no tile will do.
function surface_grows(seeds, drink)
    local B = reqscript('ai-builder')
    local raws = {}
    for idx, n in pairs(seeds) do
        local raw = n > 0 and df.plant_raw.find(idx)
        local grows = false
        for k = 0, 3 do
            if raw and B.crop_in_season(raw, k) and (not drink or (k - B.current_season()) % 4 <= 1) then grows = true end
        end
        if grows and not B.crop_underground(raw) and (not drink or B.plant_brews(raw) ~= nil) then table.insert(raws, raw) end
    end
    if #raws == 0 then return drink and function() return false end or nil end
    return function(x, y, z)
        local place = B.plot_place(x, y, z)
        if place.under then return true end
        for _, raw in ipairs(raws) do if B.crop_grows_on(raw, place) then return true end end
        return false
    end
end

---------------------------------------------------------------------------
-- The hands
---------------------------------------------------------------------------

local function store_job(j)
    local name = df.job_type[j.job_type]
    return type(name) == 'string' and (name:find('^Store') ~= nil or name == 'DumpItem') and name or nil
end

-- what the unit carries for the job (never a unit, never something on the ground)
local function carried(u, j)
    for _, ref in ipairs(j.items) do
        local it = ref.item
        if it then
            local h = dfhack.items.getHolderUnit(it)
            if h and h.id == u.id then return it end
        end
    end
    return nil
end

-- the burrows he is held in, by name (for the log)
local function held_in(u)
    local out = {}
    pcall(function()
        for _, id in ipairs(u.burrows) do
            local b = df.burrow.find(id)
            table.insert(out, b and b.name or tostring(id))
        end
    end)
    return out
end

-- Is he kept to a burrow, his own or the alarm's? Can't be read: no.
local function confined(u)
    local ok, yes = pcall(function()
        return #u.burrows > 0 or df.global.plotinfo.alerts.civ_alert_idx ~= 0
    end)
    return ok and yes == true
end

-- One look: who stands on the same tile with the same item in his hands and a
-- NEW store job each time. A hauler on his way keeps his job and moves.
function look_hands(dry)
    local S, now = state(), now_tick()
    local out = {ok = true, dry_run = dry or nil, stuck = 0, freed = {}}
    local seen = {}
    for _, u in ipairs(U.citizens(false, true)) do
        local j = u.job.current_job
        local name = j and store_job(j)
        local it = name and confined(u) and carried(u, j) or nil
        if it then
            local h = S.hits[u.id]
            local same = h and h.item == it.id and h.x == u.pos.x and h.y == u.pos.y and h.z == u.pos.z
                and now - h.at >= 0 and now - h.at <= HIT_TICKS
            if not same then
                h = {item = it.id, x = u.pos.x, y = u.pos.y, z = u.pos.z, n = 1, job = j.id, at = now,
                     freed = h and h.freed or nil}
            elseif h.job ~= j.id then
                h.n, h.job, h.at = h.n + 1, j.id, now
            end
            local again = h.freed and now - h.freed >= 0 and now - h.freed <= AFTER_TICKS
            local need = again and 2 or HITS
            if h.n >= need then
                out.stuck = out.stuck + 1
                local rec = {id = u.id, name = U.name_of(u), job = name, item = it.id, burrows = held_in(u),
                             x = u.pos.x, y = u.pos.y, z = u.pos.z, tick = now}
                if not dry then
                    dfhack.job.removeJob(j)
                    if dfhack.items.moveToGround(it, xyz2pos(u.pos.x, u.pos.y, u.pos.z)) then
                        S.freed = S.freed + 1
                        h.freed, h.n = now, 0
                        table.insert(S.last, 1, rec)
                        while #S.last > 8 do table.remove(S.last) end
                        table.insert(out.freed, rec)
                    else
                        S.refused = (S.refused or 0) + 1
                        h.n = 0
                    end
                else
                    table.insert(out.freed, rec)
                end
            end
            if not dry then S.hits[u.id] = h end
        end
        seen[u.id] = true
    end
    for id, h in pairs(S.hits) do
        if not seen[id] or now - h.at > AFTER_TICKS or now < h.at then S.hits[id] = nil end
    end
    return out
end

---------------------------------------------------------------------------
-- The brewing
---------------------------------------------------------------------------

function stills()
    local out = {}
    -- (0.114) the workshops, not every building: the watch asks every 50 ticks
    local ok, shops = pcall(function() return df.global.world.buildings.other.WORKSHOP_ANY end)
    for _, b in ipairs(ok and shops or df.global.world.buildings.all) do
        if b:getType() == df.building_type.Workshop and b.type == df.workshop_type.Still
                and b:getBuildStage() >= b:getMaxBuildStage() then
            table.insert(out, b)
        end
    end
    return out
end

local function brew_job(j)
    return df.job_type[j.job_type] == 'CustomReaction' and tostring(j.reaction_name):find('^BREW_DRINK') ~= nil
end

local function shelter() return reqscript('ai-mood-help').shelter_burrow() end

local function inside(b, x, y, z)
    return dfhack.burrows.isAssignedTile(b, xyz2pos(x, y, z)) == true
end

-- the still's own tiles and one round it, and where its plants, barrels and pots lie
local function still_spots(b)
    local out, seen = {}, {}
    -- never a tile under the open sky (the shelter's own rule): the evil weather's
    -- keep-in uses this burrow too, and plants just gathered lie on the grass
    local function add(x, y, z)
        local k = x .. ',' .. y .. ',' .. z
        if not seen[k] and #out < SPOTS_MAX then
            seen[k] = true
            local ok, d = pcall(dfhack.maps.getTileFlags, xyz2pos(x, y, z))
            if not ok or not d or d.outside ~= false then return end
            table.insert(out, {x = x, y = y, z = z})
        end
    end
    for x = b.x1 - 1, b.x2 + 1 do for y = b.y1 - 1, b.y2 + 1 do add(x, y, b.z) end end
    for _, kind in ipairs({'PLANT', 'PLANT_GROWTH', 'BARREL', 'TOOL'}) do
        for _, it in ipairs(df.global.world.items.other[kind]) do
            if #out >= SPOTS_MAX then break end
            if not it.flags.forbid and (kind ~= 'TOOL' or (it.subtype and it.subtype.id == 'ITEM_TOOL_LARGE_POT')) then
                local x, y, z = dfhack.items.getPosition(it)
                if x and math.abs(z - b.z) <= 1 and math.abs(x - b.centerx) <= SPOT_REACH
                        and math.abs(y - b.centery) <= SPOT_REACH then
                    add(x, y, z)
                end
            end
        end
    end
    return out
end

-- When the shelter was last drawn afresh (ai-society SHELTER_DRAWN_KEY).
local function drawn_at()
    local d = U.site_get('ai-overseer/shelter-drawn', {})
    return type(d) == 'table' and tonumber(d.tick) or 0
end

-- A shelter drawn afresh since cleared every tile added here; what of them it
-- holds now it chose itself, and is no longer this file's to take out.
local function forget_redrawn(S)
    if #S.tiles == 0 then return end
    local at, left = drawn_at(), {}
    for _, t in ipairs(S.tiles) do
        if t.d == nil or t.d == at then table.insert(left, t) end
    end
    if #left < #S.tiles then
        S.tiles = left
        U.site_put(TILE_KEY, left)
    end
end

-- Where the dangers stand, or nil when the units can't be read
-- (ai-util danger_spots says {} then, which would pass for no danger).
local function dangers()
    local ok = pcall(function() return #U.units_active() end)
    if not ok then return nil end
    local okd, spots = pcall(U.danger_spots)
    return okd and type(spots) == 'table' and spots or nil
end

local function any_near(spots, tiles)
    if not spots then return true end
    for _, t in ipairs(tiles) do
        if U.near_danger(spots, t.x, t.y, t.z, DANGER_REACH) ~= false then return true end
    end
    return false
end

-- The brew jobs waiting at the stills go first (DF's "do now"), and with
-- a.shelter the stills left out of the shelter are put in it, no danger near.
function brew_now(a)
    local dry = a.dry_run == true
    local S = state()
    local out = {ok = true, dry_run = dry or nil, stills = 0, first = 0, already = 0, tiles = 0, near_danger = 0}
    local b = a.shelter == true and shelter() or nil
    local spots = b and dangers() or nil
    if b and not dry then forget_redrawn(S) end
    local brews = {}
    for _, w in ipairs(stills()) do
        out.stills = out.stills + 1
        for _, j in ipairs(w.jobs) do
            if brew_job(j) then table.insert(brews, j) end
        end
        if b and not inside(b, w.centerx, w.centery, w.z) then
            local tiles, add, have = still_spots(w), {}, {}
            if any_near(spots, tiles) then            -- every tile, not the still's middle alone
                out.near_danger = out.near_danger + 1
            else
                for _, t in ipairs(S.tiles) do have[t.b .. ',' .. t.x .. ',' .. t.y .. ',' .. t.z] = true end
                for _, t in ipairs(tiles) do
                    if not inside(b, t.x, t.y, t.z) then
                        table.insert(add, t)
                        if not dry and not have[b.id .. ',' .. t.x .. ',' .. t.y .. ',' .. t.z] then
                            table.insert(S.tiles, {b = b.id, x = t.x, y = t.y, z = t.z, d = drawn_at()})
                        end
                    end
                end
                -- the list saved first: a tile put in is always known, and taken out again
                if #add > 0 and not dry and not U.site_put(TILE_KEY, S.tiles) then
                    out.save_failed = true
                    add = {}
                end
                out.tiles = out.tiles + #add
                for _, t in ipairs(dry and {} or add) do
                    dfhack.burrows.setAssignedTile(b, xyz2pos(t.x, t.y, t.z), true)
                end
            end
        end
    end
    if out.stills == 0 then return {ok = false, rejected = true, error = 'the fort has no still'} end
    local r = reqscript('ai-feat-donow').want('water', brews, {dry = dry})     -- (0.109) not all ten at once
    out.first, out.already, out.waiting = r.first, r.already, r.waiting > 0 and r.waiting or nil
    if out.first + r.waiting == 0 and out.tiles == 0 then
        out.ok, out.rejected = false, true
        out.error = out.near_danger > 0 and 'a danger is near the still' or 'nothing to hurry: no brew job waits at a still'
    end
    return out
end

-- (0.109.1) Which plant a brew takes: DF's brewer takes the nearest, and with 2,000
-- plump helmets by the still and 22-68 pig tails the wine is all he ever makes. A
-- brew job nobody has begun is asked for a plant by name (the job's own material,
-- as DF's job details and DFHack's `job item-material` set it).
KIND_KEEP = 10           -- plants of a fibre crop left for the thresher
KIND_JOBS = 3            -- brews named at most in one call, and half the waiting ones

-- the job's plant (its reagent with a drink), nil: not read, begun, or a repeat job
-- (it would ask for the same plant for good)
local function brew_plant(j)
    if j.flags['repeat'] or j.reaction_name ~= 'BREW_DRINK_FROM_PLANT' or #j.items > 0 or dfhack.job.getWorker(j) then return nil end
    for _, el in ipairs(j.job_items.elements) do
        if el.has_material_reaction_product == 'DRINK_MAT' then return el end
    end
    return nil
end

-- the brewable plants free in store that the dwarves can walk to: {{kind, n, x, y, z}}
local function brew_plants()
    local B, raws, out = reqscript('ai-builder'), {}, {}
    local groups = B.citizen_groups()
    local walk = {}                     -- (0.117 speed) a tile's walking area asked once, not for each plant in its barrels
    local function reached(x, y, z)
        local k = (z * 4096 + y) * 4096 + x
        local yes = walk[k]
        if yes == nil then yes = groups[B.walk_group(x, y, z)] == true walk[k] = yes end
        return yes
    end
    for _, it in ipairs(df.global.world.items.other.PLANT) do
        local f = it.flags
        if not (f.forbid or f.dump or f.in_job or f.trader or f.rotten or f.in_building or f.removed) then
            local k = it.mat_index
            if raws[k] == nil then
                local raw = df.plant_raw.find(k)
                raws[k] = raw and B.plant_brews(raw) == 'plant'
                    and {idx = k, mat_type = it.mat_type, id = raw.id, fibre = B.plant_thread(raw) and true or false} or false
            end
            if raws[k] then
                local x, y, z = dfhack.items.getPosition(it)
                if x and reached(x, y, z) and not dfhack.items.getHolderUnit(it) then
                    table.insert(out, {kind = raws[k], n = it:getStackSize(), x = x, y = y, z = z})
                end
            end
        end
    end
    return out
end

-- Of those, the kinds this still may take beside its commonest ({idx, id, stacks,
-- units}, the most units first): from the piles linked to it alone, when any are.
local function still_kinds(w, plants)
    local piles, by, list, out = {}, {}, {}, {}
    for _, p in ipairs(w.profile.links.take_from_pile) do table.insert(piles, p) end
    for _, it in ipairs(plants) do
        local ok = #piles == 0
        for _, p in ipairs(piles) do
            if it.z == p.z and dfhack.buildings.containsTile(p, it.x, it.y) then ok = true break end
        end
        if ok then
            local k = by[it.kind.idx]
            if not k then
                k = {idx = it.kind.idx, mat_type = it.kind.mat_type, id = it.kind.id, fibre = it.kind.fibre, stacks = 0, units = 0}
                by[k.idx] = k
                table.insert(list, k)
            end
            k.stacks, k.units = k.stacks + 1, k.units + it.n
        end
    end
    table.sort(list, function(a, b) return a.units > b.units or (a.units == b.units and a.idx < b.idx) end)
    for i = 2, #list do
        if not list[i].fibre or list[i].units > KIND_KEEP then table.insert(out, list[i]) end
    end
    return out
end

-- Per still {kinds, jobs not named yet}; the brews named already by plant; how many more to name.
local function brew_choice(all)
    local rows, waiting, named, n = {}, 0, {}, 0
    local plants = brew_plants()
    for _, w in ipairs(stills()) do
        local jobs = {}
        for _, j in ipairs(w.jobs) do
            local ok, el = pcall(brew_plant, j)
            if ok and el then
                waiting = waiting + 1
                if el.mat_index == -1 then table.insert(jobs, el)
                else named[el.mat_index], n = (named[el.mat_index] or 0) + 1, n + 1 end
            end
        end
        local ok, kinds = pcall(still_kinds, w, plants)       -- its links can't be read: left alone
        if ok then table.insert(rows, {kinds = kinds, jobs = jobs}) end
    end
    -- (0.111) all: one drink is most of the store and there is plenty: no waiting brew is left to the commonest
    return rows, named, math.max(0, (all and waiting or math.min(KIND_JOBS, (waiting + 1) // 2)) - n), waiting - n
end

-- The jobs of `rows` named, `max` at most (dry: only counted): {named, kinds}, and whether there is another plant at all.
local function name_brews(rows, named, max, dry)
    local out, any = {named = 0, kinds = {}}, false
    for _, r in ipairs(rows) do
        any = any or #r.kinds > 0
        for _, el in ipairs(r.jobs) do
            local best                                         -- the kind asked for least, with a stack left
            for _, k in ipairs(r.kinds) do
                local n = named[k.idx] or 0
                if n < k.stacks and (not best or n < (named[best.idx] or 0)) then best = k end
            end
            if not best or out.named >= max then break end
            if not dry then el.mat_type, el.mat_index = best.mat_type, best.idx end
            named[best.idx] = (named[best.idx] or 0) + 1
            out.named = out.named + 1
            out.kinds[best.id] = (out.kinds[best.id] or 0) + 1
        end
    end
    return out, any
end

function brew_kinds(a)
    local dry = a.dry_run == true
    local rows, named, max = brew_choice(a.all == true)
    local out, any = name_brews(rows, named, max, dry)
    if out.named == 0 then
        return {ok = false, rejected = true, error = not any and 'no other plant to brew in reach of a still'
            or 'no brew job waits that isn\'t begun or named already', stale = not dry and {'farms_kitchen'} or nil}
    end
    out.ok, out.dry_run = true, dry or nil
    if not dry then state().stand = a.all == true and a.stand ~= false and {at = now_tick()} or nil end
    return out
end

-- (0.117) What was asked with `all` stands STAND_DAYS: an order makes its brews one by one as the still gets to them. Fort B,
-- 26 Dec: 22 asks named some 45 of the 70 brews in reach, each once; those made between two asks went to the nearest plump
-- helmets, 52 pig tails lay there all the while, and the wine stayed 90% of one kind. The plants are looked through (11 ms
-- in fort B) only for a brew nobody named, at most each STAND_EVERY ticks; none found: a day's rest.
STAND_DAYS, STAND_EVERY = 7, 300
-- Not with an alarm on (a plant outside is out of the brewers' reach then), nor with less drink a dwarf than the brain's
-- farms_brew_line: whatever plant is nearest then.
STAND_DRINKS = 5
local function stand_waits()
    local ok, yes = pcall(function() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end)
    if ok and yes then return true end
    local okd, thin = pcall(function()
        local n = 0
        for _, it in ipairs(df.global.world.items.other.DRINK) do n = n + it:getStackSize() end
        return n < STAND_DRINKS * #dfhack.units.getCitizens(true)
    end)
    return okd and thin
end
function stand_named()
    local W, t = state().stand, now_tick()
    if not W then return 0 end
    if t < W.at or t - W.at >= STAND_DAYS * 1200 then state().stand = nil return 0 end
    if W.next and t < W.next and W.next - t <= 1200 then return 0 end
    local open = false
    for _, w in ipairs(stills()) do
        for _, j in ipairs(w.jobs) do
            local ok, el = pcall(brew_plant, j)
            if ok and el and el.mat_index == -1 then open = true break end
        end
        if open then break end
    end
    if not open then return 0 end
    if stand_waits() then W.next = t + STAND_EVERY return 0 end
    local rows, named, max = brew_choice(true)
    local n = name_brews(rows, named, max, false).named
    W.n, W.next = (W.n or 0) + n, t + (n > 0 and STAND_EVERY or 1200)
    return n
end

-- (0.111) The empty barrels and large pots a brewer can walk to and take, and how many
-- more lie empty where none does: a brew that finds none is cancelled and made again
-- ("needs empty food storage item"), 25 Dec with 21 counted empty all month.
-- (0.112) How many of those in reach a food pile has claimed (its own empty one, kept till something fills it).
function barrels_free()
    local claimed, held = {}, 0
    pcall(function()
        for _, sp in ipairs(df.global.world.buildings.other.STOCKPILE) do
            for _, id in ipairs(sp.storage.container_item_id) do claimed[id] = true end
        end
    end)
    local groups, B = nil, reqscript('ai-builder')
    groups = B.citizen_groups()
    local free, away, spots = 0, 0, {}
    for _, kind in ipairs({'BARREL', 'TOOL'}) do
        for _, it in ipairs(df.global.world.items.other[kind]) do
            local f = it.flags
            if (kind == 'BARREL' or (it.subtype and it.subtype.id == 'ITEM_TOOL_LARGE_POT'))
                    and not (f.forbid or f.dump or f.in_job or f.trader or f.removed or f.garbage_collect or f.in_building)
                    and #dfhack.items.getContainedItems(it) == 0 then
                local x, y, z = dfhack.items.getPosition(it)
                if x and groups[B.walk_group(x, y, z)] and not dfhack.items.getHolderUnit(it) then
                    free = free + 1
                    if claimed[it.id] then held = held + 1 end
                else
                    away = away + 1
                    if x and #spots < 3 then table.insert(spots, {x, y, z}) end
                end
            end
        end
    end
    return free, away, spots, held
end

-- The containers the piles hold or claim, by id.
local function pile_claims()
    local out = {}
    for _, sp in ipairs(df.global.world.buildings.other.STOCKPILE) do
        for _, id in ipairs(sp.storage.container_item_id) do out[id] = true end
    end
    return out
end

-- The barrel or pot a brew job has taken (DF marks it in_job, so it is counted empty no more), or nil.
local function brew_vessel(j)
    local ok, it = pcall(function()
        for _, r in ipairs(j.items) do
            local i = r.item
            local t = i and i.flags.in_job and df.item_type[i:getType()]      -- (a plant has no subtype: reading it is an error)
            if t == 'BARREL' or (t == 'TOOL' and i.subtype and i.subtype.id == 'ITEM_TOOL_LARGE_POT') then return i end
        end
    end)
    return ok and it or nil
end

-- (0.113) "Needs empty food storage item": what stood empty when DF said so. Until now only the season's state showed a
-- few such lines, and the barrels of another day. Counted within LOOK_TICKS of each cancel, the last BREW_ROWS kept:
--   open: empty, in reach of the brewer, no pile's, in his burrows. One or more: the piles' claims are not the cause.
--   claimed: the same, but a pile holds it. open 0 and claimed 1+: what the claims would do.
--   burrow (outside his burrows), away (he can't walk there), job, barred (forbidden, dumped, a trader's, in a building).
-- And the test the other way: vessel_claimed counts brews that did take a barrel a pile held a look before.
BREW_ROWS = 6
BREW_GAP = 300           -- one count of the barrels in so many ticks at most

function brew_vessels(u, pos)
    local out = {open = 0, claimed = 0, burrow = 0, away = 0, job = 0, barred = 0}
    local B, claims = reqscript('ai-builder'), pile_claims()
    local at = u and u.pos or pos
    local group = at and B.walk_group(at.x, at.y, at.z)
    local groups = group and group ~= 0 and {[group] = true} or B.citizen_groups()
    local mine = {}
    for _, id in ipairs(u and u.burrows or {}) do
        local b = df.burrow.find(id)
        if b then table.insert(mine, b) end
    end
    for _, kind in ipairs({'BARREL', 'TOOL'}) do
        for _, it in ipairs(df.global.world.items.other[kind]) do
            local f = it.flags
            if (kind == 'BARREL' or (it.subtype and it.subtype.id == 'ITEM_TOOL_LARGE_POT'))
                    and not (f.removed or f.garbage_collect) and #dfhack.items.getContainedItems(it) == 0 then
                local x, y, z = dfhack.items.getPosition(it)
                local k = 'open'
                if f.in_job then k = 'job'
                elseif f.forbid or f.dump or f.trader or f.in_building then k = 'barred'
                elseif not x or not groups[B.walk_group(x, y, z)] or dfhack.items.getHolderUnit(it) then k = 'away'
                else
                    local within = #mine == 0
                    for _, b in ipairs(mine) do within = within or inside(b, x, y, z) end
                    if not within then k = 'burrow' elseif claims[it.id] then k = 'claimed' end
                end
                out[k] = out[k] + 1
            end
        end
    end
    out.burrows = #mine > 0 and #mine or nil
    return out
end

local function brewer_named(who)
    for _, u in ipairs(U.citizens()) do
        local ok, name = pcall(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end)
        if ok and name ~= '' and who:sub(1, #name) == name then return u end
    end
end

function watch_brews()
    local S, now = state(), now_tick()
    local W = S.brews
    if not W then W = {n = 0, open = 0, claimed_only = 0, none = 0, rows = {}, took = 0, took_claimed = 0, seen = {}} S.brews = W end
    -- the brews that have their barrel: a pile's a look ago, or nobody's?
    local list, waiting = {}, 0
    for _, w in ipairs(stills()) do
        for _, j in ipairs(w.jobs) do if brew_job(j) then table.insert(list, j) end end
    end
    local seen = {}
    for _, j in ipairs(list) do
        local it = brew_vessel(j)
        if it then
            seen[j.id] = true
            if W.claims and not W.seen[j.id] then
                W.took = W.took + 1
                if W.claims[it.id] then W.took_claimed = W.took_claimed + 1 end
            end
        else waiting = waiting + 1 end
    end
    W.seen = seen
    W.claims = waiting > 0 and pile_claims() or nil         -- only while a brew may take one before the next look
    -- the cancels since the last look
    local reps = df.global.world.status.reports
    local newest = #reps > 0 and reps[#reps - 1].id or -1
    local last = W.last
    W.last = newest
    if not last or newest <= last then return end
    for i = #reps - 1, math.max(0, #reps - 200), -1 do
        local r = reps[i]
        if r.id <= last then break end
        local text = dfhack.df2utf(r.text)
        local who = text:lower():find('empty food storage', 1, true) and text:match('^(.-) cancels ')
        if who then
            W.n = W.n + 1
            if not W.at or now - W.at >= BREW_GAP or now < W.at then
                W.at = now
                local u = brewer_named(who)
                local row = brew_vessels(u, r.pos)
                row.tick, row.late, row.who = now, now - (r.year * 403200 + r.time), u and u.id or nil
                row.jobs, row.waiting, row.reserved = #list, waiting, (reserved())
                local oka, alarm = pcall(function() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end)
                row.alarm = oka and alarm or nil
                local why = row.open > 0 and 'open' or row.claimed > 0 and 'claimed_only' or 'none'
                W[why] = W[why] + 1
                table.insert(W.rows, 1, row)
                while #W.rows > BREW_ROWS do table.remove(W.rows) end
            end
        end
    end
end

-- (0.112) DF's own "reserved barrels": the piles claim no empty one while this many or fewer are free.
-- What the AI set is kept in the save, so that it is known from a player's.
RESERVE_KEY = 'ai-overseer/farms_reserved'
function reserved()
    local ok, n = pcall(function() return df.global.plotinfo.stockpile.reserved_barrels end)
    if not ok or type(n) ~= 'number' then return nil end
    return n, n > 0 and U.site_get(RESERVE_KEY, {}).n == n or nil
end

function reserve(a)
    local n = math.tointeger(tonumber(a.n))
    if not n or n < 0 or n > 50 then return {ok = false, rejected = true, error = 'farms_reserve needs n, 0 to 50'} end
    local was, ours = reserved()
    if not was then return {ok = false, error = 'the reserved barrels can\'t be read'} end
    if was == n then return {ok = false, rejected = true, error = 'as many are reserved already'} end
    if was > 0 and not ours then return {ok = false, rejected = true, error = 'the player reserved ' .. was .. ' barrels: left so'} end
    if a.dry_run ~= true then
        if not U.site_put(RESERVE_KEY, {n = n}) then return {ok = false, error = 'could not be saved'} end
        df.global.plotinfo.stockpile.reserved_barrels = n
    end
    return {ok = true, was = was, n = n, dry_run = a.dry_run == true or nil}
end

-- A danger come near the tiles put in the shelter for the stills: out again.
local function watch_tiles()
    local S = state()
    forget_redrawn(S)
    if #S.tiles == 0 then return end
    if not any_near(dangers(), S.tiles) then return end
    local left = {}
    for _, t in ipairs(S.tiles) do
        local b = df.burrow.find(t.b)
        if b then pcall(dfhack.burrows.setAssignedTile, b, xyz2pos(t.x, t.y, t.z), false) end
        if b and inside(b, t.x, t.y, t.z) then table.insert(left, t) end      -- tried again at the next look
    end
    S.taken_back = (S.taken_back or 0) + #S.tiles - #left
    S.tiles = left
    U.site_put(TILE_KEY, left)
end

-- (0.111) one under the open sky never joins the shelter (still_spots): not asked for all alarm long
local function roofed(w)
    local ok, d = pcall(dfhack.maps.getTileFlags, xyz2pos(w.centerx, w.centery, w.z))
    return ok and d ~= nil and d.outside == false
end

function report()
    local S = state()
    local out = {freed = S.freed, refused = S.refused, last = S.last, watching = S.timer ~= nil, error = S.error,
                 named_standing = S.stand and (S.stand.n or 0) or nil,        -- (0.117) brews named between two asks
                 shelter_tiles = #S.tiles, taken_back = S.taken_back, stills = 0, brew_jobs = 0, brew_waiting = 0}
    pcall(function() out.full_hands = reqscript('ai-full-hands').report() end)      -- (0.118)
    local b = shelter()
    local okb, free, away, spots, claimed = pcall(barrels_free)
    if okb then out.barrels_free, out.barrels_away, out.barrels_where = free, away, away > 0 and spots or nil end
    if okb then out.barrels_held = claimed end
    out.barrels_reserved, out.barrels_reserved_ai = reserved()
    local W = S.brews
    if W then
        out.no_vessel = {n = W.n, open = W.open, claimed_only = W.claimed_only, none = W.none, rows = W.rows,
                         took = W.took, took_claimed = W.took_claimed, error = S.brews_error}
    elseif S.brews_error then out.no_vessel = {error = S.brews_error} end
    local okh, held = pcall(function() return reqscript('ai-feat-donow').held() end)
    held = okh and held or {}                   -- (0.109) asked for, and waiting its turn
    for _, w in ipairs(stills()) do
        out.stills = out.stills + 1
        if b and roofed(w) and not inside(b, w.centerx, w.centery, w.z) then out.stills_outside = (out.stills_outside or 0) + 1 end
        for _, j in ipairs(w.jobs) do
            if brew_job(j) then
                out.brew_jobs = out.brew_jobs + 1
                if brew_vessel(j) then              -- (0.113) by its order: these wait for no barrel any more
                    out.brew_holding = out.brew_holding or {}
                    local k = tostring(j.order_id or -1)
                    out.brew_holding[k] = (out.brew_holding[k] or 0) + 1
                end
                if not dfhack.job.getWorker(j) then
                    out.brew_waiting = out.brew_waiting + 1
                    if not j.flags.do_now and not held[tostring(j.id)] then out.brew_not_first = (out.brew_not_first or 0) + 1 end
                end
            end
        end
    end
    return out
end

-- What a kitchen ban would still do now: the kinds in store no ban of the AI's
-- holds, and the units of worthier food left for the cooks (kitchen_cheap lets
-- its ban go when they run short). The brain asks for a ban only on these.
function kitchen_report()
    local B = reqscript('ai-bridge')
    local holds = B.kitchen_holds_load(true)
    local held = {}
    for _, h in pairs(holds) do held[h.t .. ':' .. h.s .. ':' .. h.mt .. ':' .. h.mi] = true end
    local keys, kept, stacks = B.cheap_cook_kinds(3)
    local out = {cheap_new = 0, cheap_kept = kept, drinks_new = 0, cook_stacks = stacks}
    pcall(function()            -- (0.109.1) kinds of plant to brew beside the commonest
        local rows, named, max, open = brew_choice()
        out.brew_kinds = {}
        -- (0.113) how many brews farms_brew_kinds would name now, and with `all` (game 4: 20 of 42 asks refused, none was open)
        local n2 = {}
        for k, n in pairs(named) do n2[k] = n end
        out.brew_open = {some = name_brews(rows, named, max, true).named, all = name_brews(rows, n2, open, true).named}
        for _, r in ipairs(rows) do for _, k in ipairs(r.kinds) do out.brew_kinds[k.id] = k.units end end
    end)
    for _, k in ipairs(keys) do
        if not held[k.t .. ':' .. k.s .. ':' .. k.mt .. ':' .. k.mi] then out.cheap_new = out.cheap_new + 1 end
    end
    for _, it in ipairs(df.global.world.items.other.DRINK) do
        local k = df.item_type.DRINK .. ':-1:' .. it.mat_type .. ':' .. it.mat_index
        if not held[k] then held[k] = true; out.drinks_new = out.drinks_new + 1 end
    end
    return out
end

---------------------------------------------------------------------------

local function halted()              -- can't be read: taken as halted
    local ok, yes = pcall(function() return reqscript('ai-status').is_halted() end)
    return not ok or yes ~= false
end

local function look(gen)
    local S = state()
    if S.gen ~= gen or not dfhack.isMapLoaded() then return end       -- a newer load, or unloaded
    local ok, err = (dfhack.ai_watched or pcall)(function()
        watch_tiles()                                  -- only ever safer: while halted too
        if S.off ~= true and not halted() then look_hands(false); stand_named() end
    end, 'full_hands')
    if S.off ~= true and not halted() then             -- (0.118) told by DF's reports: the look above freed nobody in games 7 and 8
        (dfhack.ai_watched or pcall)(function() return reqscript('ai-full-hands').look(false) end, 'full_hands_told')
    end
    S.error = not ok and tostring(err):sub(1, 160) or nil
    local okb, errb = (dfhack.ai_watched or pcall)(function() return watch_brews() end, 'brews')               -- (0.113) reads only
    S.brews_error = not okb and tostring(errb):sub(1, 160) or nil
    if not halted() then (dfhack.ai_watched or pcall)(function() return reqscript('ai-magma-orders').daily() end, 'magma_orders') end
    S.timer = dfhack.timeout(LOOK_TICKS, 'ticks', function() look(gen) end)
end

function start()
    local S = state()
    if S.timer then pcall(dfhack.timeout_active, S.timer, nil) end
    S.gen = S.gen + 1
    S.hits, S.tiles = {}, U.site_get(TILE_KEY, {})
    pcall(function() S.off = reqscript('ai-builder').farm_crops_data().hands_off == true end)
    look(S.gen)
end

function stop()
    local S = state()
    S.gen = S.gen + 1
    pcall(function() reqscript('ai-full-hands').unload() end)
    if S.timer then pcall(dfhack.timeout_active, S.timer, nil); S.timer = nil end
end

-- {on = bool}: the crops settled once a season and the hands' watch, on or off
-- (the brain's farms_on), kept in the save.
function mode(a)
    if type(a.on) ~= 'boolean' then return {ok = false, rejected = true, error = 'farms_mode needs on = true or false'} end
    if a.dry_run == true then return {ok = true, dry_run = true, on = a.on} end
    local B = reqscript('ai-builder')
    local d = B.farm_crops_data()
    d.settle, d.hands_off = a.on, not a.on
    U.site_put(B.FARM_CROPS_KEY, d)
    state().off = not a.on
    return {ok = true, on = a.on}
end

FEATURE = {
    name = 'farms',
    actions = {farms_brew_now = brew_now, farms_brew_kinds = brew_kinds, farms_mode = mode, farms_reserve = reserve,
               farms_free_hands = function(a) return look_hands(a.dry_run == true) end},
    dry_ok = {'farms_brew_now', 'farms_brew_kinds', 'farms_mode', 'farms_free_hands', 'farms_reserve'},
    sections = {farms_watch = function() return report() end, farms_kitchen = function() return kitchen_report() end},
    pulse = {'farms_watch'},
    on_load = start,
    on_unload = stop,
}
