-- ai-cavern-lids (0.113): may a beast below break this hatch, door, grate or these bars? One answer for every file.
--
-- Until 0.113 ai-cavern-ways held a locked hatch over open air for safe from below and ai-cavern-feet called the same
-- hatch breakable. What is known (25 Dec 2026, docs/community.md):
--   * the raws: every forgotten beast and titan is BUILDINGDESTROYER:2; a hatch, a grate, bars are buildings to it;
--   * the wiki (Building destroyer): it must be able to walk to the building's own level, OR stand on a stair or a ramp
--     right under it. So a hatch over a STAIR is within reach from below; one over open air is said not to be;
--   * DF's bug tracker, 3391 (0.31 to 0.34): a player had flying beasts "smash upward through a locked floor hatch";
--     the wiki's old talk page has one voice for each side;
--   * df-structures: a lock is a bit of the building (door_flags.forbidden), nothing that says who may break it;
--   * our own logs: no hatch over a cavern was ever lost, and none was ever seen with a beast right under it.
--   * (0.118) the bench, 26 Dec 2026, 53.17, `hatch_stair`: a locked iron hatch over a stair, a walking forgotten beast
--     right under it for 4755 ticks: it held, and DF never named it as the beast's target; unlocked, the beast was up in 40
--     ticks. `hatch` (open air, a flier, 4735 ticks under it): it held too, but the beast stayed below when it was unlocked,
--     so nothing is known of a shaft. One beast, once, and nothing in that room showed that it breaks anything at all.
-- What a beast ABOVE a hatch or beside a door does (gates, the shelter, the surface) none of these scenes asks.
-- Till they have said more (lua/ai-scenario-hatch.lua) the careful reading. A building destroyer that can be on the tile below it, or on a cavern tile beside it, may break it.
-- A wall, a constructed floor and a raised drawbridge are no such building: they hold.
--
-- This judges only what COUNTS as shut. It opens nothing, and shuts no well: a well's hatch goes on as before by its
-- lever and its watcher, for its water has no other way up.
--
--   careful()              the switch (caverns_lids_on, sent as `lids`; on unless the brain says off)
--   may_break(p, read)     true and how ('below', 'beside', 'unread'), or false. read(x, y, z) -> {shape, cave | feature}
--   holds(p, read, locked) false where it may be broken; true with the switch off (as before 0.113), and, on trial
--                          (caverns_lids_stair_on, sent as `lidstair`), of a hatch known to be locked right over a stair
--@ module = true

WHY = 'only a hatch shuts it, and a beast that breaks buildings may break that from below'
local UP = {STAIR_UP = true, STAIR_UPDOWN = true}
local DIR8 = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}}

function careful()
    local ok, on = pcall(function() return reqscript('ai-cavern-ways').switch('lids') end)
    return not ok or on ~= false
end

local function tiles(read)
    return function(x, y, z)
        local ok, t = pcall(read, x, y, z)
        return ok and type(t) == 'table' and t.shape and t or nil
    end
end

local function beside(p, at)
    for _, d in ipairs(DIR8) do
        local t = at(p.x + d[1], p.y + d[2], p.z)
        if not t then return 'unread' end
        if t.shape ~= 'WALL' and (t.cave or t.feature) then return 'beside' end
    end
end

function may_break(p, read)
    local at = tiles(read)
    local under = at(p.x, p.y, p.z - 1)
    if not under then return true, 'unread' end
    if under.shape ~= 'WALL' then return true, 'below' end
    local how = beside(p, at)
    if how then return true, how end
    return false
end

function holds(p, read, locked)
    if not careful() then return true end
    if not may_break(p, read) then return true end
    if locked ~= true then return false end
    local ok, on = pcall(function() return reqscript('ai-cavern-ways').switch('lidstair') end)
    if not (ok and on == true) then return false end
    local at = tiles(read)
    local under = at(p.x, p.y, p.z - 1)
    return under ~= nil and UP[under.shape] == true and not beside(p, at)      -- (a tile not read: as if broken)
end
