-- ai-mood-keep (0.110 1.12): what no fort can make in time, put by for the next strange mood.
--
-- Six of the eight moods that failed in the night of 24 Dec lacked silk cloth and three raw green glass. Both were
-- bought (fort A: 7 silk cloths and a raw glass in three years) and gone when the mood came: a cloth in
-- the store is cut for clothes, sutures and bags like any other. So up to `silk` whole silk cloths and `glass` pieces
-- of raw green glass are set aside (DF's forbidden flag, the ids kept in the save), and let go the moment a dwarf
-- is in a strange mood that asks for one: here at each look (ensure), without waiting for the brain.
--   section mood_keep {silk, glass, far, moody}      action mood_keep {silk, glass, release}
-- silk and glass: those a dwarf can walk to; far: put by and shut off now (no good to a mood: `keep` lets them go and
-- puts others by)
--@ module = true

local U = reqscript('ai-util')
KEY = 'ai-overseer/mood-keep'
MAX = 8

local function M() return reqscript('ai-moods') end
local function state()
    local d = U.site_get(KEY, {})
    d = type(d) == 'table' and d or {}
    d.ids = type(d.ids) == 'table' and d.ids or {}
    return d
end

-- (0.118) Does his mood ask for silk cloth or raw green glass (or for cloth or raw glass of no named kind)? What it asks is
-- fixed when it begins (DFHack's strangemood). Returns silk, glass. A mood that wants stone and bone let the silk go for its 4 to 40 days, and
-- a young fort cuts its first silk up within weeks (B and C, winter 250). Anything that can't be read is a yes.
local function asks(u)
    local silk, glass
    local ok, read = pcall(function()
        local reqs = u.job.current_job.job_items
        reqs = reqs.elements or reqs
        if #reqs == 0 then return false end
        silk, glass = false, false
        for _, ji in ipairs(reqs) do
            local t = df.item_type[ji.item_type]
            if t == 'CLOTH' or t == 'THREAD' then
                if ji.flags2.silk or not (ji.flags2.plant or ji.flags2.yarn) then silk = true end
            -- (0: a stone's; 3 green glass; 4 and 5 clear and crystal, which the green one put by is no use for; -1 any)
            elseif t == 'ROUGH' and (ji.mat_type == 3 or ji.mat_type < 0) then glass = true
            end
        end
        return true
    end)
    if not (ok and read == true) then return true, true end
    return silk, glass
end

-- which of what is put by a dwarf in a strange mood (their crafting kinds) may want: {silk = true, glass = true}, or nil
function moody_for()
    local out = {}
    for _, u in ipairs(U.citizens(false, true)) do
        local ok, yes = pcall(function() return u.mood >= 0 and u.mood <= df.mood_type.Fell end)
        if ok and yes then
            local silk, glass = asks(u)
            out.silk, out.glass = out.silk or silk or nil, out.glass or glass or nil
        end
    end
    return next(out) and out or nil
end
function moody() return moody_for() ~= nil end

-- 'silk' or 'glass' for a piece worth putting by, whole; nil else
function kind_of(it, kind)
    local ok, k = pcall(function()
        if kind == 'CLOTH' then
            return it:getTotalDimension() >= M().CLOTH_DIM and M().cloth_kind(it) == 'silk' and 'silk' or nil
        end
        local mi = dfhack.matinfo.decode(it)
        return mi and mi:getToken():find('^GLASS_GREEN') and 'glass' or nil
    end)
    return ok and k or nil
end

-- in the walk of the fort's dwarves? (true when that can't be read)
local function near()
    local okg, g = pcall(function() return reqscript('ai-feat-moods').fort_group() end)
    return function(it)
        if not okg or not g then return true end
        local ok, yes = pcall(function()
            local x, y, z = dfhack.items.getPosition(it)
            return x ~= nil and dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) == g
        end)
        return not ok or yes
    end
end

-- the ones still set aside: {id = kind}; a gone, a used or an already freed one is forgotten
local function held(st, at)
    local out, n = {}, {silk = 0, glass = 0, far = 0}
    at = at or function() return true end
    for key, k in pairs(st.ids) do
        local it = df.item.find(tonumber(key))
        if it and it.flags.forbid and not (it.flags.removed or it.flags.garbage_collect) and n[k] then
            out[key] = k
            if at(it) then n[k] = n[k] + 1 else n.far = n.far + 1 end
        end
    end
    return out, n
end

function ids() return (held(state())) end

function report()
    local st = state()
    local _, n = held(st, next(st.ids) and near() or nil)
    return {silk = n.silk, glass = n.glass, far = n.far, moody = moody()}
end

-- for_mood (0.118): one with a danger near it, on the cistern's tiles or in a sealed cavern stays put by (ai-moods
-- freeable, the test every item freed for a mood passes) and is looked at again; so does the kind no mood asks for (`for_mood`: moody_for).
function release(dry, for_mood)
    local st, n = state(), 0
    local h, left = held(st), {}
    for key, k in pairs(h) do
        local it = df.item.find(tonumber(key))
        local ok, may = pcall(function() return M().freeable(it) end)         -- (unread: let go, a life hangs on it)
        if it and for_mood and (not for_mood[k] or ok and not may) then left[key] = k
        elseif it then
            if not dry then it.flags.forbid = false end
            n = n + 1
        end
    end
    local same = n == 0
    for key in pairs(st.ids) do same = same and left[key] ~= nil end
    if not dry and not same then st.ids = left; U.site_put(KEY, st) end
    return n
end

-- mood_keep{silk, glass, release, dry_run}
function keep(a)
    local dry = a.dry_run == true
    local wants = moody_for()
    if a.release or wants then return {ok = true, released = release(dry, a.release and wants and {silk = true, glass = true} or wants), dry_run = dry or nil} end
    local st = state()
    local at = near()
    local h, n = held(st, at)
    local off = {}
    for key in pairs(n.far > 0 and h or {}) do
        local it = df.item.find(tonumber(key))
        if it and not at(it) then table.insert(off, it) end
    end
    for _, it in ipairs(off) do h[tostring(it.id)] = nil end
    local want = {silk = math.min(MAX, math.tointeger(tonumber(a.silk)) or 0), glass = math.min(MAX, math.tointeger(tonumber(a.glass)) or 0)}
    local new = {}
    for _, kind in ipairs({'CLOTH', 'ROUGH'}) do
        for _, it in ipairs(df.global.world.items.other[kind]) do
            local k = kind_of(it, kind)
            if k and n[k] < want[k] and M().item_standing(it) == 'free' and at(it) then
                h[tostring(it.id)], n[k] = k, n[k] + 1
                table.insert(new, it)
            end
        end
    end
    if not dry then
        -- Let old goods go before dropping their IDs. Save new IDs before forbidding their goods.
        for _, it in ipairs(off) do it.flags.forbid = false end
        st.ids = h
        if U.site_put(KEY, st) == false then
            for _, it in ipairs(off) do it.flags.forbid = true end
            return {ok = false, error = 'the record could not be saved: nothing put by'}
        end
        for _, it in ipairs(new) do it.flags.forbid = true end
    end
    if #new + #off == 0 then return {ok = false, rejected = true, error = 'nothing free to put by', silk = n.silk, glass = n.glass} end
    return {ok = true, kept = #new, let_go = #off > 0 and #off or nil, silk = n.silk, glass = n.glass, dry_run = dry or nil}
end

-- at every look of the watchdog: a mood has begun, all is let go
function ensure()
    local wants = next(state().ids) and moody_for()
    if wants then release(false, wants) end
end
