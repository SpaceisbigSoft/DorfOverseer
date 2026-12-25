-- ai-pace-watch: (0.107.2) a few counts for the overseer's status poll, so that
-- something urgent starts a cycle at once and not at the next game day
-- (brain/urgent_pace.py). One walk over the active units, flags only:
--   foes     dangers in sight (on the map, not caged or chained, not hidden)
--   hurt     citizens who lost a quarter of their blood or more
--   mad      citizens berserk
--   inside   (0.109.4) invaders within the walls, as ai-breach-watch counted them last
--   changed  anyone in another shape than their own (a werebeast)
-- It only reads the game. A unit that can't be read is not counted; a walk that
-- fails gives nil, which the brain takes for "not known".
--@ module = true

BLOOD = 0.75

local function field(u, f)
    local ok, v = pcall(f, u)
    if ok then return v end
    return nil
end

function counts()
    local ok, out = pcall(function()
        local un, c = dfhack.units, {foes = 0, hurt = 0, mad = 0, changed = 0}
        for _, u in ipairs(df.global.world.units.active) do
            pcall(function()
                if u.flags1.inactive or un.isDead(u) then return end
                local own = un.isCitizen(u, true)
                    or field(u, function(x) return x.mood == df.mood_type.Berserk and reqscript('ai-berserk').was_own(x) end)
                if field(u, function(x) return x.enemy.normal_race ~= -1 and x.enemy.normal_race ~= x.race end) then
                    c.changed = c.changed + 1
                end
                if own then
                    if field(u, function(x) return x.mood == df.mood_type.Berserk end) then c.mad = c.mad + 1 end
                    if field(u, function(x) return x.body.blood_max > 0 and x.body.blood_count < BLOOD * x.body.blood_max end) then
                        c.hurt = c.hurt + 1
                    end
                elseif not (u.flags1.caged or u.flags1.chained) and un.isDanger(u) and not un.isHidden(u) then
                    c.foes = c.foes + 1
                end
            end)
        end
        c.inside = field(nil, function() return reqscript('ai-breach-watch').NOW end)
        return c
    end)
    return ok and out or nil
end
