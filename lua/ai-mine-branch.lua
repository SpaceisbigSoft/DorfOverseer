--@ module = true
-- Plan and stage an ore branch behind a tested inner bridge.
VERSION_MARK = '0.110.0'

function enabled(on, folk, mining, caution, has_metal)
    return on and folk >= 30 and (mining >= 40 or caution >= 40) and has_metal
end

function quiet(tiles, beds)
    for _, p in ipairs(tiles) do
        for _, b in ipairs(beds) do
            if math.max(math.abs(p.x - b.x), math.abs(p.y - b.y), math.abs(p.z - b.z)) < 9 then return false end
        end
    end
    return true
end

function site(home, path, beds)
    local a, b = path[1], path[2]
    if not (a and b and a.z == home.z and b.z == home.z) then return end
    local dx, dy = a.x - home.x, a.y - home.y
    if math.abs(dx) + math.abs(dy) ~= 1 or b.x ~= a.x + dx or b.y ~= a.y + dy then return end
    if not quiet(path, beds) then return end
    return {x = a.x, y = a.y, z = a.z, dx = dx, dy = dy, half = 0, home = 'near', who = 'mine'}
end

local function waiting(why)
    return {ok = false, waiting = true, rejected = true, error = why}
end

local function result(step) return {ok = true, mine_branch = step} end

local function abandon(plan, g, dry, why)
    if not dry then
        plan.abandoned = why
        if not g.save(plan) then return waiting('the mine abandonment could not be saved') end
    end
    return waiting(why)
end

function start(plan, g, dry)
    local approach = {plan.tiles[1], plan.tiles[2]}
    if not g.mark(approach, true) then return waiting('the mine entrance cannot be dug safely') end
    if not dry then
        if not g.save(plan) then return waiting('the mine plan could not be saved') end
        if not g.mark(approach, false) then return waiting('the mine entrance could not be marked') end
    end
    return result('approach')
end

function advance(plan, g, dry)
    if plan.abandoned then return waiting(plan.abandoned) end
    if not plan.bridge then
        if not g.approach_ready(plan) then return start(plan, g, dry) end
        local asked = g.ask(plan.site, dry)
        if asked and asked.terminal then return abandon(plan, g, dry, asked.error) end
        if not (asked and asked.ok and asked.id) then return waiting(asked and asked.error or 'the mine bridge was refused') end
        if not dry then
            plan.bridge = asked.id
            if not g.save(plan) then return waiting('the mine bridge could not be saved') end
        end
        return result('bridge')
    end
    local stage = g.bridge_state(plan.bridge)
    if stage == nil then return abandon(plan, g, dry, 'the saved mine bridge no longer exists') end
    if stage == 'given_up' then return abandon(plan, g, dry, 'the mine bridge was given up') end
    if stage ~= 'ready' then return waiting('the mine bridge must first be tested and lowered') end
    local safe, bypass = g.still_safe(plan)
    if bypass then return abandon(plan, g, dry, 'a new opening bypasses the mine bridge') end
    if not safe then return waiting('the mine branch no longer fits behind its bridge') end
    local rest = {}
    for i = 3, #plan.tiles do rest[#rest + 1] = plan.tiles[i] end
    if not g.mark(rest, true) then return waiting('the mine rock cannot be dug safely now') end
    if not dry then
        if not g.mark(rest, false) then return waiting('the mine rock could not be marked') end
        plan.released = true
        if not g.save(plan) then return waiting('the release of the mine branch could not be saved') end
    end
    return result('ore')
end
