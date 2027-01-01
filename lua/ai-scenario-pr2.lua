--@module = true
PART_VERSION = '0.110.0'

local UNSAFE = {ShearCreature = true, SlaughterAnimal = true, ButcherAnimal = true, Hunt = true,
                Fish = true, CatchLiveFish = true, PrepareRawFish = true}
local GARMENTS = {ARMOR = true, PANTS = true, SHOES = true, GLOVES = true, HELM = true}
local MEAL_PARTS = {PLANT = true, PLANT_GROWTH = true, EGG = true}
local HISTORY_BATCH = 60  -- a guess for limiting each live history read
local MAX_CANCEL = 8  -- a guess for the size of the one copied-queue test
local HAUL_TILES = 15  -- a guess matching the near-end of other outside scenes

local function jobs()
    local at, out = df.global.world.jobs.list.next, {}
    while at do
        local j = at.item
        if j then out[j.id] = j end
        at = at.next
    end
    return out
end

local function unsafe(j)
    local k = df.job_type[j.job_type]
    return UNSAFE[k] or k == 'CustomReaction' and j.reaction_name == 'TAN_A_HIDE'
end

local function reanimates(p)
    local x, y = dfhack.maps.getTileBiomeRgn(p.x, p.y, p.z)
    if not x then return nil end
    local ok, biome = pcall(dfhack.maps.getRegionBiome, x, y)
    if not ok or not biome then biome = dfhack.maps.getRegionBiome(xy2pos(x, y)) end
    local region = biome and df.world_region.find(biome.region_id)
    if region then return region.reanimating == true end
end

local function haunted()
    local read = false
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        local yes = reanimates(u.pos)
        if yes == true then return true end
        if yes == false then read = true end
    end
    return false, read and 'no citizen was on a verified reanimating tile' or 'the reanimation biome could not be read'
end

local function free(it)
    local f = it.flags
    return not (f.removed or f.garbage_collect or f.rotten or f.trader or f.foreign or f.hostile)
end

local function parts()
    local items = df.global.world.items.other
    local out, counts = {}, {}
    for _, kind in ipairs({'CORPSEPIECE', 'CORPSE'}) do
        for _, it in ipairs(items[kind]) do
            if free(it) and it.unit_id >= 0 then
                counts[it.unit_id] = (counts[it.unit_id] or 0) + 1
                if kind == 'CORPSEPIECE' and it.corpse_flags.rottable then out[#out + 1] = it end
            end
        end
    end
    return out, counts
end

local function distance(a, b)
    return a.z == b.z and math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) or math.huge
end

haunted_jobs = {}
function haunted_jobs.anchor(T)
    local live, why = haunted()
    if not live then return nil, why end
    local U, target = reqscript('ai-util'), nil
    local candidates, counts = parts()
    for _, it in ipairs(candidates) do
        local u = df.unit.find(it.unit_id)
        local x, y, z = U.item_pos(it)
        local p = x and {x = x, y = y, z = z}
        if p and counts[it.unit_id] == 1 and T.outside(p) == false and reanimates(p) == true
                and u and dfhack.units.isDead(u) == true and dfhack.units.isUndead(u) == false then
            target = {part = it.id, unit = u.id, pos = p}
            break
        end
    end
    if not target then return nil, 'no unique rottable indoor raw part with a known dead source on reanimating ground' end
    local id = {}
    for key, j in pairs(jobs()) do
        if unsafe(j) and not dfhack.job.getWorker(j) then id[#id + 1] = key end
    end
    if #id == 0 then return nil, 'no queued unclaimed unsafe animal-work jobs were found' end
    if #id > MAX_CANCEL then return nil, 'the unsafe queue has more than eight unclaimed jobs' end
    table.sort(id)
    target.jobs, target.witness = id, {part = target.part, unit = target.unit, queued = #id}
    return target
end

-- Try DF's own cancellation on the copied queue. A successful call is verified against later jobs.
function haunted_jobs.start(a)
    local live = jobs()
    a.accepted = {}
    for _, id in ipairs(a.jobs) do
        local j = live[id]
        if j and unsafe(j) and not dfhack.job.getWorker(j) then
            local ok, gone = pcall(dfhack.job.removeJob, j)
            if ok and gone ~= false then a.accepted[#a.accepted + 1] = id end
        end
    end
    if #a.accepted == 0 then return nil, 'DF did not accept cancellation of any of the selected jobs' end
    return true
end

function haunted_jobs.read(a, seen, T)
    local current, cancelled, unsafe_now = jobs(), 0, 0
    for _, id in ipairs(a.accepted) do if not current[id] then cancelled = cancelled + 1 end end
    for _, j in pairs(current) do if unsafe(j) then unsafe_now = unsafe_now + 1 end end
    local u, raised = df.unit.find(a.unit), seen.raw_raised or 0
    if not u then return nil, 'the raw part’s native source unit is no longer readable' end
    if not dfhack.units.isDead(u) and dfhack.units.isActive(u) and dfhack.units.isUndead(u)
            and distance(u.pos, a.pos) <= 1 and T.outside(u.pos) == false and not df.item.find(a.part) then raised = 1 end
    return {part = a.part, source_unit = a.unit, queued = #a.jobs, cancelled = cancelled, raw_raised = raised,
            unsafe_now = unsafe_now, queue_clear = unsafe_now == 0 and 1 or 0}
end

local function safe_meal(it)
    if #it.ingredients == 0 then return nil end
    for _, ingredient in ipairs(it.ingredients) do
        if not MEAL_PARTS[df.item_type[ingredient.item_type]] then return false end
        local m = dfhack.matinfo.decode(ingredient.mat_type, ingredient.mat_index)
        if not m or not m.material then return nil end
    end
    return true
end

plant_supply = {}
function plant_supply.anchor()
    local live, why = haunted()
    if not live then return nil, why end
    local site, makers, events = dfhack.world.getCurrentSite(), {}, df.global.world.history.events
    if not site or not events then return nil, 'the native site or production history is unreadable' end
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if u.hist_figure_id >= 0 then makers[u.hist_figure_id] = true end
    end
    if not next(makers) then return nil, 'no native citizen maker identity is readable' end
    local cursor = #events
    return {site = site.id, makers = makers, cursor = cursor, previous = cursor > 0 and events[cursor-1].id or nil,
            made = {}, cooked = {}, unknown = 0, witness = {site = site.id, history_start = cursor}}
end

function plant_supply.read(a)
    local events = df.global.world.history.events
    if not events or #events < a.cursor or a.previous and events[a.cursor-1].id ~= a.previous then
        return nil, 'the native production history changed behind the probe cursor'
    end
    local upto = math.min(#events, a.cursor + HISTORY_BATCH)
    for i = a.cursor, upto - 1 do
        local ev = events[i]
        local kind = df.history_event_type[ev:getType()]
        local item = kind == 'MASTERPIECE_CREATED_ITEM' and GARMENTS[df.item_type[ev.item_type]]
        local food = kind == 'MASTERPIECE_CREATED_FOOD'
        if (item or food) and ev.site == a.site and a.makers[ev.maker] then
            local it = df.item.find(ev.item_id)
            local value, read
            if it and free(it) and it.maker == ev.maker and it.masterpiece_event == ev.id then
                if item and it:getType() == ev.item_type then
                    local cloth = reqscript('ai-moods').cloth_kind(it)
                    read, value = cloth ~= nil, cloth == 'plant'
                elseif food and it:getType() == df.item_type.FOOD then
                    value = safe_meal(it)
                    read = value ~= nil
                end
            end
            if read then
                if item then a.made[it.id] = value else a.cooked[it.id] = value end
            else
                a.unknown = a.unknown + 1
            end
        end
    end
    a.cursor, a.previous = upto, upto > 0 and events[upto-1].id or nil
    local function tally(items)
        local yes, all = 0, 0
        for _, good in pairs(items) do
            if good then yes = yes + 1 end
            all = all + 1
        end
        return yes, all
    end
    local clothes, garment_witness = tally(a.made)
    local food, meal_witness = tally(a.cooked)
    return {plant_clothes = clothes, safe_food = food, garment_witness = garment_witness,
            meal_witness = meal_witness, unverified_products = a.unknown, history_waiting = #events - upto}
end

moon_recall = {try_later = true}
function moon_recall.anchor(T)
    local W = reqscript('ai-feat-weres')
    local d, phase = W.load_state(), W.phase_now()
    if phase == nil then return nil, 'the native moon phase could not be read' end
    if W.danger(phase) then return nil, 'the moon danger window had already begun' end
    local gates = T.gates().GATES.entrances
    local function remote(p)
        local seen = false
        for _, e in ipairs(gates) do
            if e.kind == 'surface' then
                seen = true
                if math.max(math.abs(e.x - p.x), math.abs(e.y - p.y)) < HAUL_TILES then return false end
            end
        end
        return seen
    end
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        local suspect, cursed = d.suspects[tostring(u.id)], T.were_cursed(u)
        if (suspect or cursed == true) and T.outside(u.pos) == true and remote(u.pos) then
            local j = u.job.current_job
            local worker = j and dfhack.job.getWorker(j)
            if j and worker and worker.id == u.id and df.job_type.attrs[j.job_type].type == df.job_type_class.Hauling
                    and j.pos.x >= 0 and T.outside(j.pos) == true then
                return {unit = u.id, job = j.id, phase = phase, witness = {unit = u.id, hauling_job = j.id, moon = phase}}
            end
        end
    end
    return nil, 'no known exposed citizen was working a native outdoor hauling job before the danger window'
end

function moon_recall.start(a)
    local W = reqscript('ai-feat-weres')
    local watch = W.watch()
    if watch.probe_haul then return nil, 'a vault hauling probe is already watching this copy' end
    a.probe = {unit = a.unit, job = a.job}
    watch.probe_haul = a.probe
    return true
end

function moon_recall.stop(a)
    local watch = reqscript('ai-feat-weres').watch()
    if watch.probe_haul == a.probe then watch.probe_haul = nil end
end

function moon_recall.read(a, seen, T)
    local W = reqscript('ai-feat-weres')
    local u, phase = df.unit.find(a.unit), W.phase_now()
    if not u or phase == nil then return nil, 'the marked hauler or moon phase is no longer readable' end
    local d, j = W.load_state(), u.job.current_job
    local entry = d.inside[tostring(u.id)]
    local v = entry and d.vaults[entry.key]
    local inside, sealed = 0, seen.sealed or 0
    local before = seen.before_seal or 0
    local receipt = a.probe and a.probe.receipt
    if not receipt and (not j or j.id ~= a.job) then return nil, 'the original haul ended without a native recall or cancellation witness' end
    if receipt and (receipt.unit ~= a.unit or receipt.job ~= a.job) then return nil, 'the native recall receipt has a different worker or job' end
    local at = receipt and receipt.arrived
    if receipt and (receipt.unread or at and receipt.phase == nil) then return nil, 'the moon phase of the verified vault recall is unreadable' end
    if at and v and at.x == v.x and at.y == v.y and at.z == v.z and u.pos.x == v.x and u.pos.y == v.y and u.pos.z == v.z then
        if a.vault and a.vault ~= entry.key then return nil, 'the marked hauler changed vault assignments during the observations' end
        a.vault = entry.key
        inside = 1
        local shut = W.shut(v)
        if shut == nil then return nil, 'the marked hauler’s vault seal is unreadable' end
        if shut then sealed = 1 elseif sealed == 0 then before = 1 end
    end
    return {unit = a.unit, hauling_job = a.job, moon = phase, stage_moon = a.phase,
            recall_moon = at and receipt.phase or nil, recall_tick = at and receipt.tick or nil,
            moon_seen = (W.danger(phase) or seen.moon_seen == 1) and 1 or 0,
            job_released = receipt and receipt.release == 'released' and 1 or 0,
            job_cancelled = receipt and receipt.release == 'cancelled' and 1 or 0, native_recall = at and 1 or 0,
            inside = math.max(inside, seen.inside or 0), early = at and not W.danger(receipt.phase) and 1 or 0,
            before_seal = before, sealed = sealed}
end
