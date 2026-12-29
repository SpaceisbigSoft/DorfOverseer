-- (0.105.46, I4) A fallen fort and its migrants.
--
-- Why: D (the Hermit hold) sat at 15 dwarves for ten years, then 8: DF sent
-- it no migrants. After the first two waves DF sends migrants by the wealth
-- the fort created, as the outgoing dwarven caravan reports it, and only
-- under the population cap (the AI's cap rule, ai-society get_popcap). When
-- the brain (brain/planner_recovery.py) finds a fallen fort with its cap
-- open and nobody coming for half a year, it calls a wave with DFHack's own
-- `force Migrants` (the script queues DF's own Migrants event for the fort's
-- civilisation; DF makes the wave).
--
--   report()            the `migration` section: {force = 'force' | nil (the
--                       script that can call a wave), queued (Migrants events
--                       waiting in DF's timed events), civ (the fort's
--                       civilisation found), hermit_tool (DFHack's own
--                       `hermit` is on: it turns migrants away; nil unknown),
--                       (0.119) events, word, fort, answer: see word_home()}
--   call_migrants(dry)  the `call_migrants` action: refused while a wave is
--                       already queued; a dry run says what it would run
--
-- Every read is behind pcall (fields this DF may name otherwise).
--@module = true

CARAVAN_UNITS_MAX = 60     -- (r2 h9) merchants (and their animals) told to leave in one go at most

-- The DFHack script that calls a migrant wave, or nil.
local function force_script()
    local ok, path = pcall(function() return dfhack.findScript('force') end)
    if ok and path then return 'force' end
    return nil
end

-- DF's Migrants events already queued (a called wave not yet arrived).
local function queued()
    local n = 0
    local ok = pcall(function()
        local want = df.timed_event_type.Migrants
        for _, ev in ipairs(df.global.timed_events) do
            if ev.type == want then n = n + 1 end
        end
    end)
    return ok and n or nil
end

-- DFHack's own hermit tool (it blocks caravans, migrants and diplomats): on,
-- off, or nil when this DFHack can't say.
local function hermit_on()
    local ok, on = pcall(function()
        if not dfhack.findScript('hermit') then return false end
        local h = reqscript('hermit')
        if type(h.isEnabled) == 'function' then return h.isEnabled() == true end
        return nil
    end)
    if ok then return on end
    return nil
end

-- --- (r2 h9) the caravans and their merchants --------------------------------------
--
-- B (15 Nov run): the y251 caravan said "will be leaving soon" and never
-- embarked; its two merchants were still on the map in y261, the fort's 325
-- goods stayed locked in the depot, and for ten years no caravan and no
-- migrant came (12 waves called by force Migrants brought nobody). DF's own
-- bug 12624 has caravans stuck "Leaving" for years with the same signs. The
-- trade module (ai-trade.lua) sees only caravans coming or at the depot; this
-- reads them all (DF's plotinfo.caravans) with the merchants still on the
-- map, whether each can walk off it (ai-way-out's edge groups), for the
-- brain's migrant drought (brain/planner_outside.py).
--
--   caravans()          {{entity, own (the fort's civ), state (DF's trade
--                       state's name), days_left, tribute, merchants (on the
--                       map, alive), can_leave (of those, how many stand in a
--                       walk group that reaches the map's edge; nil unknown)}}
--   free_caravan(e, d, step)  the `free_caravan` action: the merchants of a
--                       caravan that is Leaving (or out of time) told to walk
--                       off the map as DFHack's own emigration does
--                       (flags1.forest, the leave countdown); only those who
--                       can reach the edge; refused for a caravan coming or
--                       trading. (0.105.97) `step` escalates (the brain's
--                       planner_outside picks it, each once the one before
--                       failed for a while): 'walk' (nil: the above), 'edge'
--                       (each merchant that can reach the edge teleported to
--                       the nearest map-edge tile of its own walk group, then
--                       told to leave: none fighting or held), 'dismiss' (no
--                       merchant of it left on the map and DF still holds it
--                       Leaving: DFHack's `fix/stuck-merchants`, only while no
--                       merchant of ANY caravan is on the map as its docs ask,
--                       then `caravan leave <id>`; what each returned is said),
--                       (0.118c) 'depot' (trading or leaving: a merchant who can
--                       reach neither the depot nor the edge, his fellows there,
--                       taken to them), (0.119 n4) for one shut in, leaving:
--                       'open' (the AI's own shut surface gate beside his ground,
--                       by its lever, ai-way-out open_way: never with an enemy
--                       near), 'lift' (taken to a free border tile under the sky
--                       with no walkable way; never a wagon, 3 x 3)

local function trade_state_name(c)
    local ok, n = pcall(function() return df.caravan_state.T_trade_state[c.trade_state] end)
    if ok and n then return tostring(n) end
    local okr, v = pcall(function() return c.trade_state end)
    return okr and tostring(v) or '?'
end

-- the merchants (and their pack animals: DF flags them merchants too) on the
-- map, alive, by their civilisation
local function merchants_by_civ()
    local by = {}
    local read = pcall(function()
        for _, u in ipairs(df.global.world.units.active) do
            pcall(function()
                if u.flags1.merchant and not u.flags1.left and not u.flags1.inactive
                        and not (dfhack.units.isDead and dfhack.units.isDead(u)) then
                    local list = by[u.civ_id] or {}
                    table.insert(list, u)
                    by[u.civ_id] = list
                end
            end)
        end
    end)
    return by, read
end

-- the map's edge groups (ai-way-out), or nil; (0.105.73) fresh: read again
-- unless read this tick, for a "can't leave" verdict (DF renumbers its walk
-- groups: the cache missed them, live 22 Nov)
local function edges(fresh)
    local ok, g = pcall(function()
        local W = reqscript('ai-way-out')
        if fresh and W.edge_groups_fresh then return W.edge_groups_fresh() end
        return W.edge_groups()
    end)
    if ok and type(g) == 'table' then return g end
    return nil
end

local function can_leave(u, eg)
    if not eg then return nil end
    local ok, g = pcall(function() return dfhack.maps.getWalkableGroup(u.pos) end)
    if not ok or type(g) ~= 'number' or g == 0 then return false end
    return eg[g] == true
end

-- (0.105.73) the edges for these merchants: the cache, read again first when
-- any would read "can't leave"
local function edges_for(list)
    local eg = edges()
    if not eg then return edges(true) end
    for _, u in ipairs(list) do
        if can_leave(u, eg) == false then return edges(true) or eg end
    end
    return eg
end

local function mkpos(x, y, z)
    if type(xyz2pos) == 'function' then return xyz2pos(x, y, z) end
    return {x = x, y = y, z = z}
end

-- a merchant never moved: one fighting, or a prisoner (caged, chained, in a
-- cage); nil when free
local function held(u)
    local okp, pris = pcall(function() return u.flags1.caged or u.flags1.chained end)
    if okp and pris then return 'prisoner' end
    local okc, ct = pcall(function() return dfhack.units.getContainer(u) end)
    if okc and ct then return 'prisoner' end
    local oko, opp = pcall(function() return u.opponent.unit_id end)
    if oko and type(opp) == 'number' and opp ~= -1 then return 'combat' end
    return nil
end

-- (0.119) the game's wagon is EQUIPMENT_WAGON: looked for as WAGON, it was taken for a merchant (the night of 28 Dec: 145
-- moves in three forts, all in caravans of peoples that bring wagons, the same one again two days later)
local function wagon(u)
    local ok, w = pcall(function() return df.creature_raw.find(u.race).creature_id:find('WAGON$') ~= nil end)
    return ok and w
end

-- (0.119 n4) In the four games of 28 Dec those were no wagons but one of the yaks before each ("who": "YAK 17702", 31 times). By DFHack's
-- own teleport (53.17, Units.cpp) a draft animal is its wagon's rider; moved alone it was cut off again two days later each time.
-- 'wagon': before a wagon on the map; 'gone': its wagon has left without it (it does not walk by itself then); nil: neither
local function hitched(u)
    local ok, h = pcall(function()
        local id = u.relationship_ids[df.unit_relationship_type.RiderMount]
        if type(id) ~= 'number' or id < 0 then return nil end
        local m = df.unit.find(id)
        if not m or m.flags1.left or m.flags1.inactive then return 'gone' end
        return wagon(m) and 'wagon' or nil
    end)
    return ok and h or nil
end

-- (0.118c) The merchants of a caravan at the depot who stand where they can reach neither their fellows there nor the map's
-- edge, and the depot tiles they can be taken to. Game 8's Garden fort: one stood in a pool from day 17 of the visit, DF's
-- trade screen said "still unloading" for the whole month, nothing was sold, and he froze there with his guard.
-- {} , nil while no fellow of theirs is at a depot.
local function cut_off(list)
    local deps, there, goal = {}, nil, nil
    pcall(function() for _, b in ipairs(df.global.world.buildings.other.TRADE_DEPOT) do table.insert(deps, b) end end)
    local function group(p)
        local ok, g = pcall(function() return dfhack.maps.getWalkableGroup(p) end)
        return ok and type(g) == 'number' and g or 0
    end
    for _, u in ipairs(list) do
        for _, b in ipairs(deps) do
            if not goal and not wagon(u) and u.pos.z == b.z and u.pos.x >= b.x1 and u.pos.x <= b.x2 and u.pos.y >= b.y1 and u.pos.y <= b.y2
                    and group(u.pos) ~= 0 then
                there, goal = group(u.pos), {x = u.pos.x, y = u.pos.y, z = u.pos.z}
            end
        end
    end
    if not goal then return {}, nil end
    local out, eg = {}, nil
    for _, u in ipairs(list) do
        if group(u.pos) ~= there and not wagon(u) and not held(u) and hitched(u) ~= 'wagon' then
            eg = eg or edges_for(list)
            if can_leave(u, eg) == false then table.insert(out, u) end
        end
    end
    return out, goal
end

-- step 'depot': those taken to their fellows
local function to_depot(state, list, dry)
    local cut, goal = cut_off(list)
    if #cut == 0 then return {ok = false, rejected = true, step = 'depot', error = 'none of its merchants is cut off from the depot'} end
    local moved, who = 0, {}
    for i, u in ipairs(cut) do
        if i > CARAVAN_UNITS_MAX then break end
        pcall(function() table.insert(who, ('%s %d'):format(df.creature_raw.find(u.race).creature_id, u.id)) end)
        if dry then
            moved = moved + 1
        else
            local okt, done = pcall(function() return dfhack.units.teleport(u, mkpos(goal.x, goal.y, goal.z)) end)
            if okt and done ~= false then moved = moved + 1 end
        end
    end
    return {ok = moved > 0, rejected = moved == 0 or nil, step = 'depot', state = state, dry_run = dry or nil, moved = moved, who = who,
            error = moved == 0 and 'DFHack could not move them' or nil}
end

-- --- (0.119 n4) shut in, leaving ----------------------------------------------------------
--
-- The Monastery, y251-254: a wagon was taken to the map's edge and left, one of its yaks stayed at x1 y77 z168, one tile from
-- the border, on ground with no way. No gate was in its way. Each step passed it over as "no way out" and the player was asked for
-- 886 days; no caravan of that people came again and another people's, long gone, could not be dismissed.

-- what is under him, for the report: DF's tile shape, water, a building
local function ground_of(p)
    local bits = {}
    pcall(function() table.insert(bits, tostring(df.tiletype_shape[df.tiletype.attrs[dfhack.maps.getTileType(p.x, p.y, p.z)].shape])) end)
    pcall(function()
        local d, o = dfhack.maps.getTileFlags(p.x, p.y, p.z)
        if d.flow_size > 0 then table.insert(bits, ('%s %d/7'):format((d.liquid_type == true or d.liquid_type == 1) and 'magma' or 'water', d.flow_size)) end
        if (tonumber(o.building) or 0) ~= 0 then table.insert(bits, 'building ' .. tonumber(o.building)) end
        if d.hidden then table.insert(bits, 'hidden') end
    end)
    return table.concat(bits, ', ')
end

local function group_of(p)
    local ok, g = pcall(function() return dfhack.maps.getWalkableGroup(p) end)
    return ok and type(g) == 'number' and g or 0
end

-- the surface entrances the AI itself holds shut that border walk group g ({entrance id}); the caverns' are never among them
local function our_gates(g)
    local out, seen = {}, {}
    if g == 0 then return out end
    pcall(function()
        local G = reqscript('ai-gates')
        for _, p in ipairs((reqscript('ai-way-out').shut_by(G, G.lever_links()))) do
            local b = p.ai and not seen[p.entrance] and df.building.find(p.id)
            if b then
                -- his ground beside it; under it only where it lies in the floor (a hatch)
                for z = p.kind == 'hatch' and b.z - 1 or b.z, b.z do for x = b.x1 - 1, b.x2 + 1 do for y = b.y1 - 1, b.y2 + 1 do
                    if not seen[p.entrance] and group_of(mkpos(x, y, z)) == g then
                        seen[p.entrance] = true
                        table.insert(out, p.entrance)
                    end
                end end end
            end
        end
    end)
    return out
end

-- the merchants with no way to the edge that a step may help: none fighting or held, none before a wagon still here
local function shut_in(list, eg)
    local out = {}
    for _, u in ipairs(list) do
        if can_leave(u, eg) == false and not held(u) and hitched(u) ~= 'wagon' then table.insert(out, u) end
    end
    return out
end

local function shut_report(e, list, eg)
    local shut = shut_in(list, eg)
    if #shut == 0 then return end
    e.shut, e.shut_in = #shut, {}
    for i, u in ipairs(shut) do
        local g = group_of(u.pos)
        if not wagon(u) then e.shut_lift = true end
        if #our_gates(g) > 0 then e.shut_ours = true end
        if i <= 3 then
            local r = {id = u.id, x = u.pos.x, y = u.pos.y, z = u.pos.z, group = g, ground = ground_of(u.pos), wagon = hitched(u)}
            pcall(function() r.race = df.creature_raw.find(u.race).creature_id end)
            table.insert(e.shut_in, r)
        end
    end
end

-- is this caravan done trading (DF's Leaving, or out of time and not coming)?
local function leaving(c, state)
    if state == 'Leaving' then return true end
    local ok, t = pcall(function() return c.time_remaining end)
    return ok and type(t) == 'number' and t <= 0 and state ~= 'Approaching'
end

-- CARAVANS_READ (0.119 n4): was all of it read? A failed read is not "no caravan"
function caravans()
    local out = {}
    local by, whole = merchants_by_civ()
    local okc, civ = pcall(function() return df.global.plotinfo.civ_id end)
    local read = pcall(function()
        for _, c in ipairs(df.global.plotinfo.caravans) do
            local state = trade_state_name(c)
            local e = {entity = c.entity, own = okc and c.entity == civ or nil, state = state}
            pcall(function() e.days_left = math.floor(c.time_remaining / 1200) end)
            pcall(function() e.tribute = c.flags.tribute or nil end)
            local list = by[c.entity] or {}
            e.merchants = #list
            if #list > 1 and state ~= 'Approaching' then          -- (0.118c)
                local okx, cut = pcall(cut_off, list)
                if okx and #cut > 0 then e.cut_off = #cut end
            end
            if #list > 0 and leaving(c, state) then
                local leg = edges_for(list)
                local n, known = 0, leg ~= nil
                for _, u in ipairs(list) do if can_leave(u, leg) then n = n + 1 end end
                e.can_leave = known and n or nil
                if known and n < #list then pcall(shut_report, e, list, leg) end      -- (0.119 n4)
                e.leaving = true
            elseif leaving(c, state) then
                e.leaving = true
            end
            table.insert(out, e)
        end
    end)
    CARAVANS_READ = read and whole
    return out
end

-- (0.105.97) the caravan of this civilisation and its index in DF's list
-- (DFHack's `caravan` command numbers them by that index)
local function find_caravan(entity)
    local c, idx
    pcall(function()
        for i, x in ipairs(df.global.plotinfo.caravans) do
            if x.entity == entity then c, idx = x, i end
        end
    end)
    return c, idx
end

-- --- (0.105.97) the escalation: taken to the edge, then dismissed -------------------
--
-- B (23 Nov): a caravan stuck "Leaving" 118 days with 2 merchants on the map
-- (DF bug 12624), told to walk off twice and staying: no caravan and no
-- migrant came since. The AI now takes them to the map's edge itself, and
-- when DF still holds the caravan once they are gone, runs DFHack's own fixes.

-- the walk group of a tile (tests replace this)
function edge_group_at(x, y, z)
    local ok, g = pcall(function() return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) end)
    return ok and type(g) == 'number' and g or 0
end

-- Pure: the border tiles of a W x H map on level z with a walk group ({x, y, z, g}).
function edge_tiles_at(W, H, z, at)
    local out = {}
    local function look(x, y)
        local g = at(x, y, z)
        if type(g) == 'number' and g ~= 0 then table.insert(out, {x = x, y = y, z = z, g = g}) end
    end
    for x = 0, W - 1 do
        look(x, 0)
        if H > 1 then look(x, H - 1) end
    end
    for y = 1, H - 2 do
        look(0, y)
        if W > 1 then look(W - 1, y) end
    end
    return out
end

-- Pure: the nearest border tile of walk group g to pos, on the nearest level
-- (lo..hi) that has one; memo keeps each level's tiles (one read a level for
-- all the merchants). nil: none.
function edge_tile_near(W, H, lo, hi, at, pos, g, memo)
    memo = memo or {}
    local span = math.max(pos.z - lo, hi - pos.z, 0)
    for dz = 0, span do
        local best, bd
        local zs = dz == 0 and {pos.z} or {pos.z - dz, pos.z + dz}
        for _, z in ipairs(zs) do
            if z >= lo and z <= hi then
                local list = memo[z]
                if not list then
                    list = edge_tiles_at(W, H, z, at)
                    memo[z] = list
                end
                for _, t in ipairs(list) do
                    if t.g == g then
                        local d = math.abs(t.x - pos.x) + math.abs(t.y - pos.y)
                        if not bd or d < bd then best, bd = t, d end
                    end
                end
            end
        end
        if best then return best end
    end
    return nil
end

local function map_box()
    local ok, W, H, Z = pcall(function()
        local m = df.global.world.map
        return m.x_count, m.y_count, m.z_count
    end)
    if not ok or type(W) ~= 'number' or W <= 0 then return nil end
    local lo, hi = 0, Z - 1
    pcall(function()
        local z = reqscript('ai-way-out').EDGE.z     -- the levels the edge groups were read on
        if type(z) == 'table' and type(z[1]) == 'number' and type(z[2]) == 'number' then lo, hi = z[1], z[2] end
    end)
    return W, H, lo, hi
end

local function walk_off(u)
    pcall(function() u.flags1.forest = true end)
    pcall(function() u.animal.leave_countdown = 2 end)
end

-- step 'edge': each merchant (and pack animal) that can reach the edge, not
-- fighting, not held, teleported to the nearest edge tile of its own walk
-- group and told to leave at once
local function to_edge(entity, state, list, dry)
    local eg = edges_for(list)
    if not eg then return {ok = false, error = 'the map edge groups could not be read'} end
    local W, H, lo, hi = map_box()
    if not W then return {ok = false, error = 'the map could not be read'} end
    local memo, moved, shut, kept, notile, failed = {}, 0, 0, 0, 0, 0
    local team = 0               -- (0.119 n4) the animals before a wagon: DFHack moves them with it
    for _, u in ipairs(list) do
        if moved >= CARAVAN_UNITS_MAX then break end
        local why = held(u)
        local can = can_leave(u, eg)
        if why then
            kept = kept + 1
        elseif hitched(u) == 'wagon' then
            team = team + 1
        elseif not can then
            shut = shut + 1
        else
            local okg, g = pcall(function() return dfhack.maps.getWalkableGroup(u.pos) end)
            local okt, t = pcall(edge_tile_near, W, H, lo, hi, edge_group_at,
                                 {x = u.pos.x, y = u.pos.y, z = u.pos.z}, okg and g or 0, memo)
            if not okg or not okt or not t then
                notile = notile + 1
            elseif dry then
                moved = moved + 1
            else
                local okm, done = pcall(function() return dfhack.units.teleport(u, mkpos(t.x, t.y, t.z)) end)
                if okm and done ~= false then
                    walk_off(u)
                    moved = moved + 1
                else
                    failed = failed + 1
                end
            end
        end
    end
    local function nz(n) return n > 0 and n or nil end
    local out = {step = 'edge', state = state, dry_run = dry or nil, moved = moved, told = moved, shut = nz(shut),
                 held = nz(kept), team = nz(team), no_tile = nz(notile), failed = nz(failed)}
    if moved == 0 then
        out.ok, out.rejected = false, true
        out.error = ('%d merchant(s) on the map, none taken to the edge (%d with no way out, %d fighting or held, '
                     .. '%d with no edge tile, %d teleports failed)'):format(#list, shut, kept, notile, failed)
        return out
    end
    out.ok = true
    return out
end

-- (0.119 n4) a border tile he can be set down on: ground (no branch), walked, under the sky, dry, nobody and nothing there
local GROUND = {FLOOR = true, RAMP = true, BOULDER = true, PEBBLES = true, SAPLING = true, SHRUB = true,
                STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}
local function spot_free(t)
    local ok, free = pcall(function()
        local d, o = dfhack.maps.getTileFlags(t.x, t.y, t.z)
        return d.outside and not d.hidden and d.flow_size == 0 and not o.unit and not o.unit_grounded
            and (tonumber(o.building) or 0) == 0
            and GROUND[df.tiletype_shape[df.tiletype.attrs[dfhack.maps.getTileType(t.x, t.y, t.z)].shape]] == true
    end)
    return ok and free
end
LIFT_DANGER = 15

-- the nearest one with no danger near; also whether a danger was all that spoke against one
local function lift_spot(pos, eg, box, memo, dangers)
    local near, near_danger = false, reqscript('ai-util').near_danger
    for dz = 0, math.max(pos.z - box.lo, box.hi - pos.z, 0) do
        local best, bd
        for _, z in ipairs(dz == 0 and {pos.z} or {pos.z - dz, pos.z + dz}) do
            if z >= box.lo and z <= box.hi then
                memo[z] = memo[z] or edge_tiles_at(box.W, box.H, z, edge_group_at)
                for _, t in ipairs(memo[z]) do
                    local d = math.abs(t.x - pos.x) + math.abs(t.y - pos.y)
                    if eg[t.g] and (not bd or d < bd) and spot_free(t) then
                        if near_danger(dangers, t.x, t.y, t.z, LIFT_DANGER) then near = true else best, bd = t, d end
                    end
                end
            end
        end
        if best then return best, near end
    end
    return nil, near
end

-- a draft animal whose wagon has left: DF moves it with the wagon only. The link undone as DFHack's own teleport does it for a rider
local function unhitch(u)
    pcall(function()
        u.flags1.rider = false
        u.relationship_ids[df.unit_relationship_type.RiderMount] = -1
        local all = df.global.world.units.other.ANY_RIDER
        for i = #all - 1, 0, -1 do if all[i] == u then all:erase(i) end end
    end)
end

-- steps 'open', 'lift' (waiting: a danger is near; asked again, no try spent)
local function free_shut(step, state, list, dry)
    local eg = edges_for(list)
    if not eg then return {ok = false, waiting = true, step = step, error = 'the map edge groups could not be read'} end
    local shut = shut_in(list, eg)
    local out = {step = step, state = state, dry_run = dry or nil, shut = #shut, moved = 0, opened = 0, who = {}}
    local why
    -- a creature that could not be read may be a danger
    local okd, dangers, unread = pcall(function() return reqscript('ai-util').danger_spots_read() end)
    if not okd or type(dangers) ~= 'table' or (unread or 0) > 0 then
        return {ok = false, waiting = true, step = step, error = 'the dangers could not all be read'}
    end
    if #shut == 0 then why = 'none of its merchants is shut in' end
    if step == 'open' then
        local seen = {}
        for _, u in ipairs(shut) do
            for _, id in ipairs(our_gates(group_of(u.pos))) do
                if not seen[id] then
                    seen[id] = true
                    local ok, r = pcall(function() return reqscript('ai-way-out').open_way(id, {dry_run = dry}) end)
                    if ok and r.ok and (dry or (r.opened or 0) + (tonumber(r.waiting) or 0) > 0) then
                        out.opened = out.opened + 1
                        if not dry then walk_off(u) end
                    else
                        why = ok and r.error or ok and 'the gate did not open' or tostring(r)
                        out.waiting = ok and r.waiting == true or out.waiting
                    end
                end
            end
        end
        why = why or 'no shut gate of the AI\'s beside them'
    else
        local W, H, lo, hi = map_box()
        if not W then return {ok = false, waiting = true, step = step, error = 'the map could not be read'} end
        local memo = {}
        local n = 0
        for _, u in ipairs(shut) do
            if wagon(u) then
                why = why or 'a wagon needs more room than a border tile'
                goto next
            end
            n = n + 1
            if n > CARAVAN_UNITS_MAX then break end
            local from, stray = {x = u.pos.x, y = u.pos.y, z = u.pos.z}, hitched(u) == 'gone'
            local t, near = lift_spot(from, eg, {W = W, H = H, lo = lo, hi = hi}, memo, dangers)
            local done = t and dry
            if t and not dry then
                local okm, r = pcall(function() return dfhack.units.teleport(u, mkpos(t.x, t.y, t.z)) end)
                done = okm and r ~= false
            end
            if done then
                out.moved = out.moved + 1
                table.insert(out.who, ('%d: x%d y%d z%d to x%d y%d z%d'):format(u.id, from.x, from.y, from.z, t.x, t.y, t.z))
                if not dry then
                    if stray then unhitch(u) end
                    walk_off(u)
                end
            else
                why = t and 'DFHack could not move them' or 'no free tile at the map\'s edge without a danger near'
                if not t and near then out.waiting = true end
            end
            ::next::
        end
    end
    out.ok = out.moved + out.opened > 0
    if out.ok then out.waiting = nil else out.rejected, out.error = true, why end
    return out
end

-- a DFHack command run, its answer kept (short)
local function run_cmd(name, ...)
    local okc, out, rv = pcall(dfhack.run_command_silent, name, ...)
    local words = table.concat({name, ...}, ' ')
    if not okc then return {cmd = words, ok = false, out = tostring(out):sub(1, 200)} end
    return {cmd = words, ok = rv == (CR_OK or 0), rv = tonumber(rv) or nil, out = tostring(out or ''):sub(1, 200)}
end

local function has_script(name)
    local ok, p = pcall(function() return dfhack.findScript(name) end)
    return ok and p ~= nil and p ~= false
end

-- step 'dismiss': no merchant of it on the map, DF still holding it Leaving
local function dismiss(entity, idx, dry)
    local by = merchants_by_civ()
    if by[entity] and #by[entity] > 0 then
        return {ok = false, rejected = true, step = 'dismiss',
                error = #by[entity] .. ' of its merchant(s) still on the map: not dismissed'}
    end
    local others = 0
    for _, l in pairs(by) do others = others + #l end
    local ran, skipped = {}, nil
    -- DFHack's docs: fix/stuck-merchants is never run with any merchant on the map
    if others > 0 then
        skipped = others .. ' merchant(s) of another caravan on the map: fix/stuck-merchants not run'
    elseif not has_script('fix/stuck-merchants') then
        skipped = 'this DFHack has no fix/stuck-merchants'
    elseif dry then
        table.insert(ran, run_cmd('fix/stuck-merchants', '-n'))    -- its own dry run: lists, changes nothing
    else
        table.insert(ran, run_cmd('fix/stuck-merchants'))
    end
    if not has_script('caravan') then
        skipped = (skipped and skipped .. '; ' or '') .. 'this DFHack has no caravan command'
    elseif type(idx) == 'number' and not dry then
        table.insert(ran, run_cmd('caravan', 'leave', tostring(idx)))
    end
    local any = false
    for _, x in ipairs(ran) do if x.ok then any = true end end
    local c2 = find_caravan(entity)
    local still = c2 ~= nil and leaving(c2, trade_state_name(c2)) or false
    local out = {step = 'dismiss', dry_run = dry or nil, ran = ran, skipped = skipped, still = still, index = idx}
    if not any then
        out.ok = false
        out.error = 'nothing could be run' .. (skipped and (': ' .. skipped) or '')
        return out
    end
    out.ok = true
    return out
end

function free_caravan(entity, dry, step)
    if step ~= nil and not ({walk = 1, edge = 1, dismiss = 1, depot = 1, open = 1, lift = 1})[step] then
        return {ok = false, rejected = true, error = 'free_caravan step is walk, edge, dismiss, depot, open or lift, not ' .. tostring(step)}
    end
    local c, idx = find_caravan(entity)
    if not c then return {ok = false, rejected = true, error = 'no caravan of entity ' .. tostring(entity)} end
    local state = trade_state_name(c)
    if step == 'depot' then return to_depot(state, merchants_by_civ()[entity] or {}, dry) end      -- (0.118c) trading ones too
    if not leaving(c, state) then
        return {ok = false, rejected = true, error = 'that caravan is ' .. tostring(state) .. ', not leaving: left to trade'}
    end
    if step == 'dismiss' then return dismiss(entity, idx, dry) end
    local list = merchants_by_civ()[entity] or {}
    if #list > 0 and step == 'edge' then return to_edge(entity, state, list, dry) end
    if #list > 0 and (step == 'open' or step == 'lift') then return free_shut(step, state, list, dry) end
    if #list == 0 then return {ok = false, rejected = true, error = 'none of its merchants is on the map'} end
    local eg = edges_for(list)
    local told, shut = 0, 0
    for _, u in ipairs(list) do
        if told >= CARAVAN_UNITS_MAX then break end
        local can = can_leave(u, eg)
        if can == false then
            shut = shut + 1
        else
            if not dry then walk_off(u) end
            told = told + 1
        end
    end
    if told == 0 then
        return {ok = false, rejected = true, shut = shut,
                error = shut .. ' merchant(s) on the map, none with a way to the map edge'}
    end
    return {ok = true, dry_run = dry or nil, told = told, shut = shut > 0 and shut or nil, state = state,
            step = 'walk'}
end

-- (0.119) What DF goes by when it looks for migrants. Three Deep mines of 28 Dec 2026 got nobody for a year (five waves each, two of
-- them called) and no log kept what the home civilisation had been told.
--   events   DF's Migrants events waiting: {{season = 0-3, tick = of the season}}: a look for migrants, not a wave under way
--   word     what the home civilisation last heard of the fort (historical_entity.activity_stats, bay12's `lastreport`): year and season
--            it came, people, waves (migrant_wave_idx: DFHack's reading; bay12's own name is age_in_years), wealth, imported,
--            exported, deaths; nil: never heard
--   fort     the same of the fort as it stands (plotinfo.tasks), what a caravan would tell today
--   answer   DF's last message on migrants: {said = 'came' | 'nobody', year, tick}
local function stats(a)
    local o = {}
    pcall(function() o.people = tonumber(a.population) end)
    pcall(function() o.waves = tonumber(a.migrant_wave_idx) end)
    pcall(function() o.deaths = tonumber(a.total_deaths) end)
    pcall(function() o.wealth = tonumber(a.wealth.total) end)
    pcall(function() o.imported = tonumber(a.wealth.imported) end)
    pcall(function() o.exported = tonumber(a.wealth.exported) end)
    return next(o) and o or nil
end

local ANSWERS = {D_NO_MIGRANT_ARRIVAL = 'nobody', D_MIGRANTS_ARRIVAL = 'came', D_MIGRANT_ARRIVAL = 'came',
                 MIGRANT_ARRIVAL = 'came', D_MIGRANT_ARRIVAL_DISCOURAGED = 'came'}
LOOKED, ANSWER, OF_SITE, WHEN = nil, nil, nil, nil        -- the last message looked at, the last answer found (each message is looked at once)

local function last_answer()
    pcall(function()
        local rs = df.global.world.status.announcements          -- not .reports: a fight's blows push the rest out of that one
        local top = #rs > 0 and rs[#rs - 1].id or -1
        local site = df.global.plotinfo.site_id
        local now = df.global.cur_year * 403200 + df.global.cur_year_tick
        if site ~= OF_SITE or (LOOKED and top < LOOKED) or (WHEN and now < WHEN) then     -- another fort, an older save
            LOOKED, ANSWER, OF_SITE = nil, nil, site
        end
        WHEN = now
        for i = #rs - 1, 0, -1 do
            local r = rs[i]
            if LOOKED and r.id <= LOOKED then break end
            local said = ANSWERS[df.announcement_type[r.type]]
            if said then ANSWER = {said = said, year = r.year, tick = r.time}; break end
        end
        LOOKED = top
    end)
    return ANSWER
end

function word_home(out)
    pcall(function()
        local list = {}
        for _, ev in ipairs(df.global.timed_events) do
            if ev.type == df.timed_event_type.Migrants then
                table.insert(list, {season = tonumber(ev.season), tick = (tonumber(ev.season_ticks) or 0) * 10})
            end
        end
        if #list > 0 then out.events = list end
    end)
    pcall(function()
        local civ = df.historical_entity.find(df.global.plotinfo.civ_id)
        local w = civ.activity_stats and stats(civ.activity_stats)
        if not w then return end
        pcall(function() w.year = tonumber(civ.last_report_year) end)
        pcall(function() w.season = tonumber(civ.last_report_season) end)
        out.word = w
    end)
    pcall(function() out.fort = stats(df.global.plotinfo.tasks) end)
    out.answer = last_answer()
end

function report()
    local out = {force = force_script(), queued = queued(), hermit_tool = hermit_on()}
    word_home(out)
    pcall(function()
        out.civ = df.historical_entity.find(df.global.plotinfo.civ_id) ~= nil
    end)
    -- (r2 h9) every caravan DF holds, with its merchants still on the map
    local okc, cs = pcall(caravans)
    if not okc or not CARAVANS_READ then out.caravans_unread = true end
    if okc and type(cs) == 'table' and #cs > 0 then out.caravans = cs end
    return out
end

function call_migrants(dry)
    local name = force_script()
    if not name then
        return {ok = false, error = 'this DFHack has no force script to call a migrant wave'}
    end
    local before = queued()
    if before and before > 0 then
        return {ok = false, rejected = true, error = 'a migrant wave is already on its way', queued = before}
    end
    if dry then return {ok = true, dry_run = true, script = name, queued = before} end
    local out, rv = dfhack.run_command_silent(name, 'Migrants')
    if rv ~= (CR_OK or 0) then
        return {ok = false, error = name .. ' Migrants failed: ' .. tostring(out):sub(1, 160)}
    end
    local after = queued()
    if after ~= nil and after <= (before or 0) then
        return {ok = false, error = name .. ' Migrants queued no wave: ' .. tostring(out):sub(1, 160)}
    end
    return {ok = true, script = name, queued = after}
end
