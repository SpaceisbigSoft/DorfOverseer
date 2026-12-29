--@module = true
-- ai-held-watch (0.119 n5): the alarm is down though a beast that breaks doors or hurls fire stands outside the shut
-- gates (brain/planner_alarm_walled.py: "shut in, life goes on"). The brain looks a few times a day; this looks every
-- 50 ticks (asked by ai-feat-arrivals), and the alarm goes up when one of them
--   is within `near` tiles of a way in it may break or burn (a level counts 3), or
--   stands on the fort's own ground (`home`), however far: a hatch broken, a gate open.
-- Told by the action alarm_watch, `held`; kept in memory only: the brain tells it again after a reload.
--   read(h)        the brain's words checked: a table, or nil and why
--   set(ids, h)    watch these; set() ends it
--   sig()          what is watched, for the report ("near;home;x,y,z,ids;..."), or nil
--   look(now, sound)

local HELD = nil

local function spot(v)
    if type(v) ~= 'table' then return nil end
    local x, y, z = math.tointeger(tonumber(v[1])), math.tointeger(tonumber(v[2])), math.tointeger(tonumber(v[3]))
    return x and y and z and {x = x, y = y, z = z} or nil
end

function read(h)
    if type(h) ~= 'table' or type(h.ways) ~= 'table' or #h.ways == 0 or #h.ways > 40 then return nil, 'held needs ways, 1 to 40' end
    local near = math.tointeger(tonumber(h.near))
    if not near or near < 1 or near > 200 then return nil, 'held needs near, 1 to 200 tiles' end
    local out = {near = near, ways = {}, home = spot(h.home)}
    for _, v in ipairs(h.ways) do
        local p = spot(v)
        if not p then return nil, 'a way in is not a place' end
        local names = {}
        for i = 4, #v do                        -- (whom this way must fear: a door-breaker does a raised bridge no harm; none named = all)
            local id = math.tointeger(tonumber(v[i]))
            if not id then return nil, 'a way in names no beast' end
            p.ids = p.ids or {}
            p.ids[id] = true
            table.insert(names, id)
        end
        p.sig = table.concat(names, ',')
        table.insert(out.ways, p)
    end
    return out
end

function set(ids, h)
    HELD = ids and h and {ids = ids, near = h.near, ways = h.ways, home = h.home, eps = {}} or nil
end

function sig()
    if not HELD then return nil end
    local h = HELD.home
    local t = {tostring(HELD.near), h and ('%d,%d,%d'):format(h.x, h.y, h.z) or '-'}
    for _, w in ipairs(HELD.ways) do table.insert(t, ('%d,%d,%d'):format(w.x, w.y, w.z) .. (w.sig ~= '' and ',' .. w.sig or '')) end
    return table.concat(t, ';')
end

-- Can it walk to the fort's inside? Only a yes counts: unread, or no ground under it, is none.
local function walks_in(p, home)
    if not home then return false end
    local ok, v = pcall(function()
        local a, b = dfhack.maps.getWalkableGroup(p), dfhack.maps.getWalkableGroup(xyz2pos(home.x, home.y, home.z))
        return type(a) == 'number' and a ~= 0 and a == b
    end)
    return ok and v or false
end

function look(now, sound)
    if not HELD or df.global.plotinfo.alerts.civ_alert_idx ~= 0 then return end
    for _, id in ipairs(HELD.ids) do
        local u = df.unit.find(id)
        if u and not dfhack.units.isDead(u) and not u.flags1.inactive and not u.flags1.caged and not u.flags1.chained then
            local best
            for _, w in ipairs(HELD.ways) do
                if not w.ids or w.ids[id] then
                    local d = math.max(math.abs(u.pos.x - w.x), math.abs(u.pos.y - w.y)) + 3 * math.abs(u.pos.z - w.z)
                    if not best or d < best then best = d end
                end
            end
            if best and (best <= HELD.near) or walks_in(u.pos, HELD.home) then
                local ep = HELD.eps[id]
                if not ep then
                    local okn, name = pcall(reqscript('ai-util').name_of, u)
                    ep = {id = id, kind = 'great beast', name = okn and tostring(name):sub(1, 60) or 'a beast', alarm_tries = 0}
                    HELD.eps[id] = ep
                end
                if now >= (ep.alarm_next or 0) then
                    ep.alarm_tries = 0                       -- (asked as long as it is near: an arrival's tries run out)
                    sound(ep)
                    if ep.alarm_tick then HELD = nil return end      -- (up: the brain's from here; it tells again when it is down)
                end
            end
        end
    end
end
