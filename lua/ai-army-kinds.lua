-- ai-army-kinds (0.112, 5.5): who in an army on the map can open a way of their own, and where they are at it.
--
-- DF 53's siege: trolls with great picks dig, engineers build stairs and floors over a moat, rams break constructions
-- and buildings (the wiki's word; no game of ours has shown any of them yet). A shut gate holds none of these off.
-- What a watcher on the wall would see, no more: units in sight (not hidden) and rock being cut beside them; DF's own
-- plan of the army's way, and what it will do next, is not read.
--
--   report()  {ok, kinds = {digger, ram, engineer, breaker = how many in sight}, units = {{id, kind}},
--              digs = {{x, y, z, to = {x, y, z, d}}}}
--             digs: a wall tile in DF's list of tiles the army is cutting (invasion_info.dig_progress), still a wall, an
--             invader in sight within AT tiles of it; one a cluster. `to`: the nearest tile inside the fort, d tiles off
--             (missing: none within FAR). ok = false: the units or the attacks were not read.
--@ module = true

AT, APART, FAR = 3, 6, 14
UNITS_MAX, DIGS_MAX, CUTS_MAX = 60, 4, 24

local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end

GAME = GAME or {}
-- the attacks under way: {id = {{x, y, z}}} the tiles DF lists as being cut
function GAME.attacks()
    local out = {}
    for _, v in ipairs(df.global.plotinfo.invasions.list) do
        local tiles = {}
        try(function()
            for i = 0, math.min(v.next_dig_progress_ind, 300) - 1 do
                if v.dig_progress_x[i] >= 0 then
                    table.insert(tiles, {x = v.dig_progress_x[i], y = v.dig_progress_y[i], z = v.dig_progress_z[i]})
                end
            end
        end)
        out[v.id] = tiles
    end
    return out
end
-- the invaders in sight: {{id, x, y, z, attack, role, pick, breaker}}
function GAME.units()
    local d, out = dfhack.units, {}
    for _, u in ipairs(df.global.world.units.active) do
        if u.invasion_id >= 0 and d.isActive(u) and not d.isDead(u) and not d.isHidden(u) and not u.flags1.caged
                and not u.flags1.chained and not d.isCitizen(u, true) and not d.isOwnCiv(u) then
            table.insert(out, {id = u.id, x = u.pos.x, y = u.pos.y, z = u.pos.z, attack = u.invasion_id,
                role = try(function() return df.army_controller_section_role_type[u.invasion_role] end),
                pick = try(function()
                    for _, inv in ipairs(u.inventory) do
                        if inv.mode == df.inv_item_role_type.Weapon and df.item_type[inv.item:getType()] == 'WEAPON'
                                and df.job_skill[inv.item.subtype.skill_melee] == 'MINING' then return true end
                    end
                    return false
                end),
                breaker = try(function()
                    return (df.creature_raw.find(u.race).caste[u.caste].misc.buildingdestroyer or 0) > 0
                end)})
        end
    end
    return out
end
function GAME.wall(p)
    local tt = dfhack.maps.getTileType(p.x, p.y, p.z)
    return tt ~= nil and df.tiletype_shape[df.tiletype.attrs[tt].shape] == 'WALL'
end
-- is this tile inside the fort? nil: not mapped
function GAME.inside(x, y, z)
    local G = reqscript('ai-gates')
    if not (G.GATES and G.GATES.inside) then return nil end      -- (0.119: a gate broken, the old map holds)
    return G.GATES.inside[G.key(x, y, z)] == true
end

-- what this one opens a way with (nil: nothing but an open door)
function kind_of(u)
    if u.pick then return 'digger' end
    if u.role == 'RAM' then return 'ram' end
    if u.role == 'ENGINEER' then return 'engineer' end
    if u.breaker then return 'breaker' end
end

local function near(a, b, far) return math.abs(a.z - b.z) <= 1 and math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) <= far end

-- the nearest tile inside: rings outward, the tile's own level before the one above and below
local function way_in(p)
    for r = 1, FAR do
        for _, dz in ipairs({0, -1, 1}) do
            for dx = -r, r do
                for dy = -r, r do
                    if math.max(math.abs(dx), math.abs(dy)) == r then
                        local yes = GAME.inside(p.x + dx, p.y + dy, p.z + dz)
                        if yes == nil then return nil end
                        if yes then return {x = p.x + dx, y = p.y + dy, z = p.z + dz, d = r} end
                    end
                end
            end
        end
    end
end

-- the wall tiles being cut with one of them in sight beside it, no two within `apart` (0: every one)
function cuts(units, attacks, apart)
    local out = {}
    for id, tiles in pairs(attacks) do
        for _, p in ipairs(tiles) do
            local by, known = false, false
            for _, u in ipairs(units) do by = by or u.attack == id and near(u, p, AT) end
            for _, q in ipairs(by and out or {}) do known = known or near(p, q, apart) end
            if by and not known and #out < CUTS_MAX and try(GAME.wall, p) then table.insert(out, p) end
        end
    end
    return out
end

-- for the breach's watch, every 100 ticks: only where, no search for the way in
function where()
    local units = try(GAME.units)
    if not units or #units == 0 then return {} end
    return cuts(units, try(GAME.attacks) or {}, 2)
end

function report()
    local units, attacks = try(GAME.units), try(GAME.attacks)
    if not units or not attacks then return {ok = false, kinds = {}, units = {}, digs = {}} end
    local out = {ok = true, kinds = {}, units = {}, digs = {}}
    for _, u in ipairs(units) do
        local k = kind_of(u)
        if k then
            out.kinds[k] = (out.kinds[k] or 0) + 1
            if #out.units < UNITS_MAX then table.insert(out.units, {id = u.id, kind = k}) end
        end
    end
    local all = cuts(units, attacks, 0)
    for _, p in ipairs(all) do p.to = try(way_in, p) end
    table.sort(all, function(a, b)
        local da, db = a.to and a.to.d or 99, b.to and b.to.d or 99
        if da ~= db then return da < db end
        if a.z ~= b.z then return a.z > b.z end
        if a.y ~= b.y then return a.y < b.y end
        return a.x < b.x
    end)
    for _, p in ipairs(all) do
        local known = false
        for _, q in ipairs(out.digs) do known = known or near(p, q, APART) end
        if not known and #out.digs < DIGS_MAX then table.insert(out.digs, p) end
    end
    return out
end
