--@ module = true
-- Prove the fort can still walk to a dry map edge with all proposed closures.
VERSION_MARK = '0.110.0'
local MAX_TILES = 20000    -- (guess) how far a single outlet proof may search

local function key(p) return p.x .. ',' .. p.y .. ',' .. p.z end

local function open(t)
    return t and t.walk and not (t.hidden or t.feature or t.special or t.liquid)
end

function new(home, width, height, blocked)
    local denied = {}
    for _, p in ipairs(blocked) do denied[key(p)] = true end
    return {home = home, width = width, height = height, denied = denied,
            seen = {}, halls = {}, outside = {}, head = 1, count = 0}
end

local function at_edge(s, p, t)
    return (t.outside or t.canopy) and
           (p.x == 0 or p.y == 0 or p.x == s.width - 1 or p.y == s.height - 1)
end

function step(s, game, deadline)
    local function add(x, y, z, prev)
        if s.count >= MAX_TILES then return end
        local p = {x = x, y = y, z = z}
        local k = key(p)
        if s.seen[k] or s.denied[k] then return end
        local t = game.T(x, y, z)
        if not open(t) then return end
        local node = {pos = p, prev = prev}
        s.seen[k], s.count = true, s.count + 1
        if t.outside or t.canopy then
            s.outside[#s.outside + 1] = node
        else
            s.halls[#s.halls + 1] = node
        end
    end
    if s.count == 0 then add(s.home.x, s.home.y, s.home.z) end
    while not s.path and s.count < MAX_TILES and os.clock() < deadline do
        local node = table.remove(s.outside)
        if not node then node = s.halls[s.head]; s.head = s.head + 1 end
        if not node then return false, false, true end
        local p = node.pos
        local t = game.T(p.x, p.y, p.z)
        if open(t) then
            if at_edge(s, p, t) then
                s.path = {}
                while node do
                    s.path[#s.path + 1] = node.pos
                    node = node.prev
                end
                break
            end
            game.moves(p.x, p.y, p.z, t, function(x, y, z) add(x, y, z, node) end)
        end
    end
    if not s.path then
        if s.count >= MAX_TILES then return false, false, true end
        return false
    end
    -- Check the saved route again on the live map, including every stair or ramp step.
    local last
    for _, p in ipairs(s.path) do
        local t = game.T(p.x, p.y, p.z)
        if not open(t) or (not last and not at_edge(s, p, t)) then return false, true end
        if last then
            local joins
            game.moves(p.x, p.y, p.z, t, function(x, y, z)
                if x == last.x and y == last.y and z == last.z then joins = true end
            end)
            if not joins then return false, true end
        end
        last = p
    end
    return true
end
