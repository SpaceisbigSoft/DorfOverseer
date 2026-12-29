--@module = true
-- Keep spare bolts for a siege. A squad short of bolts has first call on them.

KEY = 'ai-overseer/bolt-store'
CALM, SIEGE = 1200, 100
local WATCH = {}

local function U() return reqscript('ai-util') end
local function TH() return reqscript('ai-thrower') end
local function F() return reqscript('ai-thrower-feed') end

GAME = {}
function GAME.now() return U().abs_tick() end
function GAME.load() return U().site_get(KEY, {}) end
function GAME.save(s) return U().site_put(KEY, s) end
function GAME.engines() return F().GAME.engines(true) end
function GAME.alarm() return TH().GAME.alert() end
function GAME.invaders()
    for _, d in ipairs((reqscript('ai-gates').visible_dangers())) do
        if d.invader == true then return true end
    end
    return false
end
function GAME.item(id) return F().GAME.item(id) end
function GAME.ammo() return TH().GAME.ammo() end
function GAME.excluded()
    local no = TH().claims()
    for _, sq in ipairs(TH().GAME.squads()) do
        for _, id in ipairs(sq.ammo.ammo_items) do no[id] = true end
    end
    for id in pairs(F().held()) do no[id] = true end
    local eq = F().GAME.lists()
    for _, id in ipairs(eq.items_assigned.AMMO) do no[id] = true end
    for _, id in ipairs(eq.items_unmanifested.AMMO) do no[id] = true end
    return no
end
function GAME.units(it)
    if not it or it.subtype.id ~= TH().BOLTS then return nil end
    local f = it.flags
    if not (f.on_ground or f.in_inventory) or f.forbid or f.in_job or f.in_building or f.melt
            or not U().item_free(it, {}) or TH().GAME.holder(it) then return nil end
    return it:getStackSize()
end
function GAME.metal(it) return reqscript('ai-military-gear').metal_token(it) ~= nil end
function GAME.reachable()
    local T, groups = TH(), {}
    for _, u in ipairs(T.GAME.folk()) do
        local g = T.GAME.group(u.pos)
        if g and g > 0 then groups[g] = true end
    end
    return function(it)
        local p = T.GAME.at(it)
        return p ~= nil and groups[T.GAME.group(p)] == true
    end
end
function GAME.demands()
    local out, G = {}, reqscript('ai-military-gear')
    for _, sq in ipairs(TH().GAME.squads()) do
        if F().GAME.men(sq) > 0 then
            local a = G.squad_ammo(sq)
            if a then
                assert(type(a.train_metal) == 'number', 'squad bolts unread')
                out[#out + 1] = {id = sq.id, want = a.wanted, have = a.units}
            end
        end
    end
    return out
end

local function state()
    local s = GAME.load()
    return {want = s.want or 0, ids = s.ids or {}}
end

local function row(it, id, excluded)
    local n = not excluded[id] and GAME.units(it)
    if type(n) == 'number' and n > 0 then return {it = it, id = id, units = n} end
end

local function stored(s, excluded)
    local out = {}
    for key in pairs(s.ids) do
        local id = tonumber(key)
        local r = id and row(GAME.item(id), id, excluded)
        if r then out[id] = r end
    end
    return out
end

local function live(s)
    -- DF can give a stack out between looks. Let its claim take effect at once.
    return next(s.ids) and stored(s, GAME.excluded()) or {}
end

function held()
    local out = {}
    for id in pairs(live(state())) do out[id] = true end
    return out
end

function take(id)
    local s = state()
    local key = tostring(id)
    if not s.ids[key] or not live(s)[id] then return false end
    local ids = {}
    for k in pairs(s.ids) do if k ~= key then ids[k] = true end end
    return GAME.save({want = s.want, ids = ids}) == true
end

local function needs(rows)
    local short, urgent, order = 0, false, {}
    for _, r in ipairs(rows) do
        if r.have < r.want then
            short = short + r.want - r.have
            urgent = urgent or 2 * r.have < r.want
            order[#order + 1] = r
        end
    end
    table.sort(order, function(a, b)
        local left, right = a.have * b.want, b.have * a.want
        if left ~= right then return left < right end
        local da, db = a.want - a.have, b.want - b.have
        if da ~= db then return da > db end
        return a.id < b.id
    end)
    local ids = {}
    for i, r in ipairs(order) do ids[i] = r.id end
    return short, urgent, ids
end

function priority() return WATCH.priority or {} end

local function save(s, ids)
    for id in pairs(s.ids) do
        if not ids[id] then return GAME.save({want = s.want, ids = ids}) end
    end
    for id in pairs(ids) do
        if not s.ids[id] then return GAME.save({want = s.want, ids = ids}) end
    end
    return true
end

function look(about)
    local s = state()
    local ok, demand = pcall(GAME.demands)
    local short, urgent, order = needs(ok and demand or {})
    WATCH.priority = (about == true or urgent) and order or {}
    if s.want == 0 or about == true then return save(s, {}) end

    local excluded = GAME.excluded()
    local pool = stored(s, excluded)
    if about == false and ok and short == 0 and GAME.alarm() == false then
        local reachable = GAME.reachable()
        for _, it in ipairs(GAME.ammo()) do
            if not pool[it.id] then
                local r = row(it, it.id, excluded)
                if r and reachable(it) then pool[it.id] = r end
            end
        end
    end

    local rows = {}
    for _, r in pairs(pool) do
        r.metal = GAME.metal(r.it)
        rows[#rows + 1] = r
    end
    table.sort(rows, function(a, b)
        if a.metal ~= b.metal then return a.metal end
        if a.units ~= b.units then return a.units > b.units end
        return a.id < b.id
    end)
    local ids, units, give = {}, 0, urgent and short or 0
    for _, r in ipairs(rows) do
        if give > 0 then
            give = give - r.units
        elseif units + r.units <= s.want then
            ids[tostring(r.id)] = true
            units = units + r.units
        end
    end
    return save(s, ids)
end

local function pulse()
    local s = state()
    if s.want == 0 and next(s.ids) == nil then
        WATCH.priority = nil
        return false
    end
    local now = GAME.now()
    local ok, about = pcall(GAME.invaders)
    if not ok then about = nil end
    local gap = about == true and SIEGE or CALM
    if not WATCH.last or now < WATCH.last or now - WATCH.last >= gap or about ~= WATCH.about then
        WATCH.last, WATCH.about = now, about
        assert(look(about), 'bolt store was not saved')
    end
    return true
end

local function beat(token)
    if WATCH.token ~= token then return end
    WATCH.timer = nil
    local ok, more = (dfhack.ai_watched or pcall)(function() return pulse() end, 'bolt_store')
    WATCH.error = not ok and tostring(more):sub(1, 120) or nil
    if ok and not more then WATCH.token = nil return end
    -- A cheap danger check lets a siege shorten the wait for the next stock count.
    WATCH.timer = dfhack.timeout(SIEGE, 'ticks', function() beat(token) end)
end

function ensure()
    if WATCH.token and WATCH.timer then
        local ok, running = pcall(dfhack.timeout_active, WATCH.timer)
        if not ok or running then return end
    end
    WATCH.token = {}
    beat(WATCH.token)
end

function unload() WATCH = {} end

function set(a)
    local n = type(a.want) == 'number' and math.tointeger(a.want)
    if not n or n < 0 then
        return {ok = false, rejected = true, error = 'bolt_store needs a whole want of zero or more'}
    end
    if a.dry_run == true then return {ok = true, dry_run = true, want = n} end
    local s = state()
    local ok, err = GAME.save({want = n, ids = n > 0 and s.ids or {}})
    if not ok then return {ok = false, error = 'bolt store was not saved: ' .. tostring(err)} end
    if s.want == 0 and n > 0 then WATCH.last = nil end
    pcall(ensure)
    return {ok = true, want = n}
end

function report()
    local s, units = state(), 0
    for _, r in pairs(live(s)) do units = units + r.units end
    return {want = s.want, units = units, throwers = #GAME.engines(), error = WATCH.error}
end
