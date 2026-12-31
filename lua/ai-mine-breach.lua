--@ module = true
-- Decisions for a mine's breach, retreat and retirement.
VERSION_MARK = '0.110.0'

local RETREAT, DAYS = 100, 84 * 1200

local function clear_retreat(s)
    s.wait_at, s.stranded = nil, nil
end

local function close(s, v, g)
    if not v.bridge or v.up then return end
    local safe = g.safety()
    if not safe or not safe.egress or safe.occupied or safe.enemy_home then
        clear_retreat(s)
        return
    end
    if #safe.outside == 0 then
        clear_retreat(s)
        return true, 'the miners are home'
    end
    local names, last = {}, 0
    for _, p in ipairs(safe.outside) do
        if not p.dist then clear_retreat(s); return end
        last = math.max(last, p.dist)
        names[#names + 1] = p.name or ('dwarf ' .. tostring(p.id))
    end
    if not safe.nearest or safe.nearest >= last then clear_retreat(s); return end
    if not s.wait_at or v.now < s.wait_at then s.wait_at = v.now; return end
    if v.now - s.wait_at < RETREAT then return end
    local list = table.concat(names, ', ')
    if s.stranded ~= list then
        g.note(names)
        s.stranded = list
    end
    return true, 'the danger will reach the mine bridge first'
end

local function retire(s, v, g, recalled)
    if not v.empty then
        if s.empty_at then s.empty_at = nil; g.save() end
        return
    end
    if not s.empty_at or v.now < s.empty_at then s.empty_at = v.now; g.save(); return end
    if v.caution < 50 or v.now - s.empty_at < DAYS or not v.clear or v.up then return end
    local safe = g.safety(true)
    if not safe or not safe.egress or safe.occupied then return end
    if not g.clear_goods() or #safe.outside > 0 then return end
    if (not recalled and not g.recall()) or not g.walls(true) then return end
    local marked, standing = g.walls(false)
    if not (marked and standing) then return end
    s.retired, s.walls_confirmed = true, true
    s.active, s.was_up, s.opening = nil, nil, nil
    g.save()
end

function look(s, v, g)
    if not v.on or s.retired then return end
    if not v.bridge then clear_retreat(s) end
    local new_breach = v.breach and not (s.seen and s.seen[v.breach])
    local new_enemy = v.enemy and (not s.enemy_seen or not v.clear and not s.enemy_near)
    if v.readable ~= false and not v.enemy and s.enemy_seen then
        s.enemy_seen, s.enemy_near = nil, nil
        g.save()
    end
    if new_breach or (new_enemy and not s.active) then
        s.active = true
        if v.enemy then s.enemy_seen, s.enemy_near = true, not v.clear or nil end
        s.opening = new_breach or s.opening
        if new_breach then s.seen = s.seen or {}; s.seen[v.breach] = true end
        if not g.save() then return end
    end
    if s.active then
        if v.up and not s.was_up then s.was_up = true; g.save() end
        if not g.recall() then
            if v.up and v.clear then return false, 'the mine danger has gone' end
            return
        end
        if new_enemy and v.clear then return end
        if v.clear and (s.was_up or not s.opening or not v.bridge) then
            if v.up then return false, 'the mine danger has gone or drawn back' end
            if v.enemy then return end    -- still on mining ground, even beyond the bridge's hold distance
            if not v.retiring and g.restore() then
                s.active, s.was_up, s.opening = nil, nil, nil
                clear_retreat(s)
                g.save()
            else
                -- An empty mine can be sealed with its unsafe marks still held in the recall record.
                retire(s, v, g, true)
            end
            return
        end
        if v.readable ~= false then return close(s, v, g) end
        clear_retreat(s)
        return
    end
    return retire(s, v, g)
end
