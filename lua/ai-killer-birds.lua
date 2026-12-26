-- ai-killer-birds (0.109.1): the agitated fliers that kill, one by one, and how near one is.
--
-- ai-gates-watch visible_dangers lists small wild animals only as a pack of three, anywhere on the map: one
-- giant cardinal over a dwarf was no danger, three of them 150 tiles off were one for months. Whoever sends
-- somebody out (ai-gear-far, ai-rescue-out, ai-gates-save fell_danger) asks here too: agitated, a flier, of
-- SIZE or more (brain/planner_fliers' floor, wild_pack_member_size: no raven), alive, loose, seen, above ground.
--
--   birds()                  them all: {id, pos}
--   near(p, reach, to, list) the nearest of them to p, or to the straight way from p to `to`: tiles, or nil
--                            when none comes within reach. list: birds() read before, for many questions.
--@module = true

SIZE = 2500

local function read_birds()
    local out = {}
    local ok, active = pcall(function() return df.global.world.units.active end)
    for _, u in ipairs(ok and active or {}) do
        local okb, yes = pcall(function()
            local Un = dfhack.units
            if not Un.isAgitated(u) or not Un.isAlive(u) or u.flags1.caged or u.flags1.chained or Un.isHidden(u)
                    or u.enemy.caste_flags.FLIER ~= true then return false end
            local size = u.body.size_info.size_cur
            local des = dfhack.maps.getTileFlags(u.pos.x, u.pos.y, u.pos.z)
            return size >= SIZE and des ~= nil and not des.subterranean
        end)
        if okb and yes then table.insert(out, {id = u.id, pos = {x = u.pos.x, y = u.pos.y, z = u.pos.z}}) end
    end
    return out
end

function birds()                  -- (0.114) one walk for all who ask in the same look or report; read only
    local ok, U = pcall(reqscript, 'ai-util')
    if ok and type(U) == 'table' and U.look_memo then return U.look_memo('killer_birds', read_birds) end
    return read_birds()
end

function near(p, reach, to, list)
    local passes = to and reqscript('ai-past-beast').passes
    local best
    for _, b in ipairs(list or birds()) do
        local d = to and passes(p, to, b.pos) or math.max(math.abs(p.x - b.pos.x), math.abs(p.y - b.pos.y))
        if d <= reach and (not best or d < best) then best = d end
    end
    return best
end
