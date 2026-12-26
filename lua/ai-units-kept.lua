--@module = true
-- ai-units-kept (0.116): which places of world.units.active are worth a look, for the watches that walk it all day.
-- Seventh game: 384 of the 560 units on the list were dead, and stayed on it; the fights' watch asked each of them every
-- 10 ticks, the caverns' seal every 50. The dead and what kind of beast one is do not change between two looks.
--
--   living()        places of all but those read as dead at the last whole walk
--   great(names)    places of those that any of dfhack.units[names] says yes for (the kind of beast: caste flags), dead too
--   each(places)    an iterator (place, unit) over the units there, read afresh
--
-- Places, never units: a unit kept past a tick may be gone. They hold while the list has the same length, the same last
-- unit and the game has made no new unit; then, and every KEEP ticks, all is walked again. Whoever dies between two walks is
-- still looked at (as before); whoever comes is there at once. Anything unread: nil, the caller walks the whole list.

KEEP = 100                    -- one raised from the dead is looked at again this many ticks after at the latest
KIND_KEEP = 1200              -- what kind of beast a unit is (by its id) is asked again after a day
IS_LIST = function(v) return type(v) == 'userdata' end      -- DF's own list, from 0 on (a test's table is walked whole)

LIVING, GREAT, KIND = nil, {}, {}

local function now()
    return df.global.cur_year * 403200 + df.global.cur_year_tick
end

local function mark(v)
    local n = #v
    return n, n > 0 and v[n - 1].id or -1, df.global.unit_next_id
end

local function holds(k, t, n, last, nxt, keep)
    return k ~= nil and k.n == n and k.last == last and k.next == nxt and t >= k.t and t - k.t < keep
end

local function walk(v, n, last, nxt, t, take)
    local at = {}
    for i = 0, n - 1 do
        local u = v[i]
        local ok, yes = pcall(take, u)
        if not ok or yes then at[#at + 1] = i end           -- (unread: looked at)
    end
    return {n = n, last = last, next = nxt, t = t, at = at}
end

function living()
    local ok, at = pcall(function()
        local v = df.global.world.units.active
        if not IS_LIST(v) then return nil end
        local t = now()
        local n, last, nxt = mark(v)
        if not holds(LIVING, t, n, last, nxt, KEEP) then
            local dead = dfhack.units.isDead
            LIVING = walk(v, n, last, nxt, t, function(u) return not dead(u) end)
        end
        return LIVING.at
    end)
    return ok and at or nil
end

function great(names)
    local ok, at = pcall(function()
        local v = df.global.world.units.active
        if not IS_LIST(v) then return nil end
        local key = table.concat(names, ' ')
        local t = now()
        local n, last, nxt = mark(v)
        if not holds(GREAT[key], t, n, last, nxt, KEEP) then
            local k = KIND[key]
            if not k or t < k.t or t - k.t >= KIND_KEEP then k = {t = t, by = {}}; KIND[key] = k end
            GREAT[key] = walk(v, n, last, nxt, t, function(u)
                local id = u.id
                local yes = k.by[id]
                if yes == nil then
                    yes = false
                    local read = true
                    for _, name in ipairs(names) do
                        local okf, r = pcall(dfhack.units[name], u)
                        if okf and r then yes = true break end
                        if not okf and dfhack.units[name] then read = false end
                    end
                    if not yes and not read then return true end      -- (not kept)
                    k.by[id] = yes
                end
                return yes
            end)
        end
        return GREAT[key].at
    end)
    return ok and at or nil
end

function each(places)
    local v = df.global.world.units.active
    local i = 0
    return function()
        i = i + 1
        local p = places[i]
        if p == nil then return nil end
        return p, v[p]
    end
end

function clear() LIVING, GREAT, KIND = nil, {}, {} end

if dfhack and type(dfhack.onStateChange) == 'table' then
    dfhack.onStateChange['ai-units-kept'] = function(sc) if sc == SC_MAP_UNLOADED then clear() end end
end
