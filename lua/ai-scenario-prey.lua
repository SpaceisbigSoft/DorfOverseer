-- ai-scenario-prey (0.118): where the bench sets a beast down so that it has the prey in its sight.
--
-- The ninth game's beasts were set down 15-25 tiles from a bait they could not see, and wandered: the scenes said nothing of
-- whether a beast comes for an animal it does see. (ai-feat-scenario near_spot, ai-beast-invite spot; the look: ai-beast-stay sees)
--
--   spot(b, g)      for the bait room (b its facts, g the mouth's walk area): PREY_NEAR..PREY_FAR tiles from the animal, in
--                   its sight, away from the gates if it can be; nil: none (the old ring is taken then)
--   in_sight(near)  near = 'drop': a test of a cavern tile, does it see the Drop's bait (its door as if open); nil: not known
--@ module = true

PREY_NEAR, PREY_FAR = 9, 14
GATE_FAR = 15              -- tiles from every way in: not at the gate before it is shut
EDGE_MIN = 20
local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end

function spot(b, g)
    local a = b.prey_at
    if type(a) ~= 'table' or not g or g <= 0 then return nil end
    local SP, L, BS = reqscript('ai-spawn'), reqscript('ai-last-seen'), reqscript('ai-beast-stay')
    local gates = try(function() return reqscript('ai-bait').GAME.anchors() end) or {}
    local second
    for r = PREY_FAR, PREY_NEAR, -1 do
        for dx = -r, r do
            for dy = -r, r, (math.abs(dx) == r) and 1 or 2 * r do
                local p = {x = a.x + dx, y = a.y + dy, z = a.z}
                if (L.edge_distance(p.x, p.y) or 0) >= EDGE_MIN and SP.standable(p.x, p.y, p.z, true)
                        and try(dfhack.maps.getWalkableGroup, xyz2pos(p.x, p.y, p.z)) == g and try(BS.sees, p, a) then
                    local far = true
                    for _, e in ipairs(gates) do
                        if math.max(math.abs(e.x - p.x), math.abs(e.y - p.y)) < GATE_FAR then far = false end
                    end
                    if far then return p end
                    second = second or p
                end
            end
        end
    end
    return second
end

function in_sight(near)
    if near ~= 'drop' then return nil end
    return try(function()
        local D, BS = reqscript('ai-drop'), reqscript('ai-beast-stay')
        local s = D.GAME.load().site
        local bait = D.parts(s).bait
        return function(p)
            -- (past the tunnel's far end only: the tunnel itself and the stair see the animal too, on the wrong side of the slab)
            local along = (p.x - s.x) * s.dx + (p.y - s.y) * s.dy
            return along > s.length and try(BS.sees, p, bait, true) == true
        end
    end)
end
