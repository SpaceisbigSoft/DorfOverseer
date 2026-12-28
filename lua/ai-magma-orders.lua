--@module = true
PART_VERSION = '0.110.0'
-- ai-magma-orders (0.118e): an order that burns fuel, given to the magma shop of its kind.
--
-- An order of no shop is the manager's to hand out, to any forge or smelter there is: the magma forge may stand idle
-- while another burns charcoal, or finds none (works_job, 27 Dec: two fuel forges beside the new magma one, every coal
-- forbidden, one iron craft on order, nothing made in 32 days). manager_order.workshop_id (df.workquota.xml: the order
-- of one shop, as made in that shop's own window) names the shop.
--
--   pick(kind)               the shop of this kind with the fewest orders of its own that can work now, and their number:
--                            built, no taking-down asked, magma FORGE_WANT deep under it, a citizen can
--                            walk to it; nil and why
--   give(order, kind, share) the order made that shop's. share (there is fuel left): not past SHARE_MAX orders, so the
--                            fuel shops work beside it. {shop} or {why}

DEEP = 4            -- magma this deep (of 7) under a tile of the shop
SHARE_MAX = 3

GAME = GAME or {}
function GAME.shops() return reqscript('ai-hazards').magma_shops() end
function GAME.building(id) return df.building.find(id) end
function GAME.tile(x, y, z) return reqscript('ai-waterworks').T(x, y, z) end
function GAME.orders() return df.global.world.manager_orders.all end
function GAME.group(x, y, z) return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) end
function GAME.groups() return reqscript('ai-bridge').citizen_walk_groups() end
function GAME.tick() return reqscript('ai-util').abs_tick() end
function GAME.mine() return reqscript('ai-bridge').ai_orders().ids end

local function each(s, dz, f)
    for x = s.x1, s.x2 do for y = s.y1, s.y2 do if f(x, y, s.z + dz) then return true end end end
    return false
end

function depth(s)
    local best = 0
    each(s, -1, function(x, y, z)
        local t = GAME.tile(x, y, z)
        if t and t.liquid and t.magma then best = math.max(best, t.depth or 0) end
    end)
    return best
end

function reached(s)
    local gs = GAME.groups()
    return gs ~= nil and each(s, 0, function(x, y, z) local g = GAME.group(x, y, z) return g and g ~= 0 and gs[g] == true end)
end

-- why this shop can't work now, or nil; and true when that is only not known (the citizens' places could not be read)
function idle_why(s)
    local b = GAME.building(s.id)
    if not b then return 'gone' end
    if b:getBuildStage() < b:getMaxBuildStage() then return 'not built yet' end
    for _, j in ipairs(b.jobs) do if df.job_type[j.job_type] == 'DestroyBuilding' then return 'being taken down' end end
    local d = depth(s)
    if d < DEEP then return ('its magma stands %d/7'):format(d) end
    if not GAME.groups() then return 'where the citizens can walk is not known', true end
    if not reached(s) then return 'out of the citizens\' reach' end
end

function pick(kind)
    local tied, best, least, why = {}, nil, nil, 'no ' .. tostring(kind)
    for _, o in ipairs(GAME.orders()) do if o.workshop_id ~= -1 then tied[o.workshop_id] = (tied[o.workshop_id] or 0) + 1 end end
    for _, s in ipairs(GAME.shops()) do
        if s.kind == kind then
            local no = idle_why(s)
            local n = tied[s.id] or 0
            if no then why = no elseif not best or n < least then best, least = s, n end
        end
    end
    if not best then return nil, why end
    return best, least
end

function give(order, kind, share)
    local s, n = pick(kind)
    if not s then return {why = n} end
    if share and n >= SHARE_MAX then return {why = 'it has orders enough, and there is fuel'} end
    order.workshop_id = s.id
    return {shop = s.id}
end

-- (0.118q) the AI's orders (mine: {[id as text] = true}) at a magma shop that can't work any more are anyone's again: they
-- stood there until the stuck orders were cleared, 28 days. Looked at with each new order and once a day (daily); how many.
-- One whose shop is no longer there at all is let go too; one of a shop nothing is known against stays
function loosen(mine)
    local n, why = 0, {}
    for _, s in ipairs(GAME.shops()) do
        local no, unknown = idle_why(s)
        why[s.id] = no and not unknown
    end
    for _, o in ipairs(GAME.orders()) do
        local id = o.workshop_id
        if id ~= -1 and mine[tostring(o.id)] and (why[id] or why[id] == nil and not GAME.building(id)) then o.workshop_id = -1; n = n + 1 end
    end
    return n
end

-- (0.118) once a game day, from ai-feat-farms' look: in the games of 26 Dec up to 28 days passed without a new order
DAY = 1200
function daily()
    local t = GAME.tick()
    if LOOKED and t >= LOOKED and t - LOOKED < DAY then return 0 end
    LOOKED = t
    return loosen(GAME.mine())
end
