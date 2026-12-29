-- ai-thrower-feed (0.118n2): a stack of bolts no squad may claim, kept for the AI's bolt thrower till it has eaten its fill.
--
-- The scene `thrower` (B, 27 Dec): 240 looks with every bolt on a squad's list, no loading job; the claim taken off four stacks, the
-- job stood at 63 looks of 63, a worker on it at 3, and 25 bolts were in it after 1.3 days. So DF posts the job for unclaimed bolts
-- alone, and then it waits for hands. Here, while such an engine holds under FILL:
--   hold    one stack in its reach that nobody carries, fetches or has on a job is its own: a free one, else one off a squad's list
--           (the range's before the fight's), and only while that squad keeps FIGHT bolts a man. assign_bolts leaves it alone (held);
--           DF may list it again, so it is taken off at every look. The squads' wishes (`amount`) are not touched: the brain reads them
--   first   its loading job before other work (ai-feat-donow, class guard: the flag comes off with the job, or its lease). The job is
--           given to nobody by name: of 32 loads handed out so (addWorker) two came (ai-defence-audit, 26 Dec)
-- The civilians' alarm, the switch off, the engine full, gone or set not in use: the hold ends, the squads have it all.
--   settle(on)   from ai-feat-defence's ensure;   held()  {[item id] = true};   state()  {[engine id] = {item, at}}
--@module = true

KEY = 'ai-overseer/thrower-feed'
FILL, FIGHT, LOOK = 50, 25, 100          -- bolts in it; bolts a man the squad keeps; ticks between two looks

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end

-- == The game (tests replace GAME's functions) ==

GAME = {}
function GAME.now() return reqscript('ai-util').abs_tick() end
function GAME.load() return reqscript('ai-util').site_get(KEY, {}) or {} end
function GAME.save(d) reqscript('ai-util').site_put(KEY, d) end
function GAME.thrower() return reqscript('ai-thrower') end
-- The store counts standing engines even when loading is switched off.
function GAME.engine(id, include_off)
    local b = df.building.find(id)
    if b and b:getType() == df.building_type.SiegeEngine and b.type == df.siegeengine_type.BoltThrower
            and b:getBuildStage() >= b:getMaxBuildStage()
            and (include_off or df.siegeengine_action[b.action] ~= 'NotInUse') then return b end
    return false
end
function GAME.engines(include_off)
    local out = {}
    for id in pairs(reqscript('ai-siege').PART_LOCALS.engine_ids()) do
        local b = GAME.engine(id, include_off)
        if b then out[#out + 1] = b end
    end
    return out
end
function GAME.store() return reqscript('ai-bolt-store') end
function GAME.inside(b)
    local n = 0
    for _, c in ipairs(b.contained_items) do
        if c.use_mode == df.building_item_role_type.TEMP then n = n + c.item:getStackSize() end
    end
    return n
end
function GAME.item(id) return df.item.find(id) end
function GAME.men(sq)
    local n = 0
    for _, pos in ipairs(sq.positions) do if pos.occupant ~= -1 then n = n + 1 end end
    return n
end
function GAME.lists() return df.global.plotinfo.equipment end
function GAME.first(j) return reqscript('ai-feat-donow').want('guard', {j}) end

local function has(v, id) for _, x in ipairs(v) do if x == id then return true end end return false end
local function take_out(v, id)
    local n = 0
    for i = #v - 1, 0, -1 do if v[i] == id then v:erase(i) n = n + 1 end end
    return n
end
local function put_in(v, id)               -- (DF searches these by id: in order)
    if has(v, id) then return end
    local at = #v
    for i = 0, #v - 1 do if v[i] > id then at = i break end end
    v:insert(at, id)
end

-- off every squad's list, and on DF's list of the free
function unclaim(id)
    local n = 0
    for _, sq in ipairs(GAME.thrower().GAME.squads()) do
        for _, a in ipairs(sq.ammo.ammunition) do n = n + take_out(a.assigned, id) end
    end
    if n > 0 then
        local eq = GAME.lists()
        take_out(eq.items_assigned.AMMO, id)
        put_in(eq.items_unassigned.AMMO, id)
    end
    return n
end

-- does this stack still lie there for the engine?
local function lies(it, TH, ways)
    local f = it.flags
    if f.removed or f.garbage_collect or f.in_building or f.forbid or f.dump or f.melt or f.trader or f.hostile then return false end
    if TH.GAME.holder(it) then return false end
    local p = TH.GAME.at(it)
    return p ~= nil and ways[TH.GAME.group(p)] == true, p
end

local function bolts(it, TH) return try(function() return it.subtype.id end) == TH.BOLTS end

-- whose each listed stack is, and how many bolts he can spare. (0.118o) What a squad keeps for the fight is counted in the bolts it may
-- fight with: those for practice alone are no part of it, and none of them is missed there
local function owners(TH)
    local owner = {}
    for _, sq in ipairs(TH.GAME.squads()) do
        local units = 0
        for _, a in ipairs(sq.ammo.ammunition) do
            for _, id in ipairs(a.flags.use_combat and a.assigned or {}) do
                local it = GAME.item(id)
                if it and bolts(it, TH) then units = units + it:getStackSize() end
            end
        end
        local spare = units - FIGHT * GAME.men(sq)
        for _, a in ipairs(sq.ammo.ammunition) do
            for _, id in ipairs(a.assigned) do
                owner[id] = {spare = a.flags.use_combat and spare or math.huge, range = a.flags.use_training == true,
                             fetched = has(sq.ammo.ammo_items, id)}
            end
        end
    end
    for _, a in ipairs(TH.GAME.hunters()) do for _, id in ipairs(a.assigned) do owner[id] = {spare = -1} end end
    return owner
end
local function spared(o, it) return not o or not o.fetched and o.spare >= it:getStackSize() end

-- Use loose spare bolts first, then the store, then what a squad can spare.
local function pick(b, TH, ways, taken, owner, reserve, use_store)
    local best = nil
    for _, it in ipairs(TH.GAME.ammo()) do
        local o, kept = owner[it.id], reserve[it.id]
        if bolts(it, TH) and not taken[it.id] and not it.flags.in_job
                and (not kept or use_store and not o) and spared(o, it) then
            local ok, p = lies(it, TH, ways)
            if ok then
                local r = {id = it.id, store = kept, rank = kept and 1 or not o and 0 or o.range and 2 or 3,
                           d = math.max(math.abs(p.x - b.centerx), math.abs(p.y - b.centery)) + 5 * math.abs(p.z - b.z)}
                if not best or r.rank < best.rank or r.rank == best.rank and (r.d < best.d or r.d == best.d and r.id < best.id) then best = r end
            end
        end
    end
    return best
end

function state() return GAME.load() end
function held()
    local out = {}
    for _, h in pairs(GAME.load()) do if h.item then out[h.item] = true end end
    return out
end

LAST = nil
function settle(on)
    local t = GAME.now()
    if on and LAST and t >= LAST and t - LAST < LOOK then return end
    LAST = t
    local was = GAME.load()
    local TH = GAME.thrower()
    if not on or TH.GAME.alert() then
        if next(was) ~= nil then GAME.save({}) end
        return
    end
    local store = try(GAME.store)
    local reserve
    local now, taken, changed = {}, {}, false
    for _, h in pairs(was) do if h.item then taken[h.item] = true end end
    for _, b in ipairs(GAME.engines()) do
        local k = tostring(b.id)
        if GAME.inside(b) < FILL then
            local ways, h, owner = TH.beside(b), was[k], owners(TH)
            local it = h and GAME.item(h.item)
            -- (0.118o) DF listed it again, and now a hunter has it or its squad can't miss it: theirs (but one on a job already is waited for)
            local free = it and spared(owner[h.item], it)
            if not it or not lies(it, TH, ways) or not free and not it.flags.in_job then
                reserve = reserve or (store and store.held()) or {}
                local r = pick(b, TH, ways, taken, owner, reserve, true)
                -- The store saves its release before this engine can hold the stack.
                if r and r.store and try(store.take, r.id) ~= true then
                    r = pick(b, TH, ways, taken, owner, reserve, false)
                end
                free = true
                h = r and {item = r.id, at = t} or nil
                if h then taken[h.item], changed = true, true end
            end
            if h then
                now[k] = h
                if free then unclaim(h.item) end
            end
            local j = TH.load_job(b)
            if j and not j.flags.suspend and not TH.GAME.worker(j) then GAME.first(j) end
        end
    end
    for k in pairs(was) do if not now[k] then changed = true end end
    if changed then GAME.save(now) end
end
