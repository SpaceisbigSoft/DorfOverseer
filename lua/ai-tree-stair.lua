--@ module = true
-- ai-tree-stair (0.114): a stair built beside a tree for a citizen who cannot climb down.
--
-- Felling the tree throws him down with it (one or two levels seldom harm; players tell of deaths from tall trees),
-- and nobody may come to fell it. What players build instead is a stair up to him (DF bugs 9252 and 11284, Steam):
-- up stair on the ground, up/down stairs, a down stair on his level, next to him. One level at a time: the next is
-- ordered when the one under it stands, so nobody has to reach a spot in the air.
--
--   build(a)   {unit_id, dry_run}: the site found, the first step ordered; refused with why
--   build{stop = true}  switched off: the unbuilt steps taken back, none laid any more
--   watch()    the look every CHECK ticks while a stair is under way (after a load too): the next step; a danger near:
--              the unbuilt step taken back, ordered again once it is gone; he is down, dead or gone: no more is built
--   report()   {n, list, done, given_up}
--
-- The stair stays: it leads into a crown, not into the fort. A builder goes outside for it: gates_tree_stair_on is on
-- trial (off as shipped, docs/unseen.md).

local U = reqscript('ai-util')

KEY = 'ai-overseer/tree-stairs'
CHECK = 100
UP_MOST = 10                -- levels over the ground
GIVE_UP = 14 * 1200         -- ticks a stair may take
TIMER = TIMER or {}

local function gates() return reqscript('ai-gates') end
local function feat() return reqscript('ai-feat-gates') end
local function group(x, y, z)
    local ok, g = pcall(dfhack.maps.getWalkableGroup, xyz2pos(x, y, z))
    return ok and type(g) == 'number' and g or 0
end

local function book()
    local d = U.site_get(KEY, {})
    d = type(d) == 'table' and d or {}
    d.list, d.done, d.given_up = type(d.list) == 'table' and d.list or {}, d.done or 0, d.given_up or 0
    return d
end

local AIR = {EMPTY = true, RAMP_TOP = true}

-- The column beside pos: open air from his level down to a floor the fort's own can walk to. {x, y, g (ground), z}
function site(G, pos, inside)
    local best
    for dx = -1, 1 do
        for dy = -1, 1 do
            local x, y = pos.x + dx, pos.y + dy
            if dx ~= 0 or dy ~= 0 then
                for z = pos.z, pos.z - UP_MOST, -1 do
                    local t = G.tile(x, y, z)
                    if not t or t.occupied or (t.depth or 0) > 0 or t.material == 'TREE' then break end
                    if t.shape == 'FLOOR' then
                        if z < pos.z and group(x, y, z) == inside and (not best or z > best.g) then best = {x = x, y = y, g = z, z = pos.z} end
                        break
                    elseif not AIR[t.shape] then break end
                end
            end
        end
    end
    return best
end

local function lay(r)
    local B = reqscript('ai-builder')
    local text = r.at == r.g and 'Cu' or r.at == r.z and 'Cd' or 'Cx'
    local ok, st = pcall(B.quickfort_apply, 'build', {{x = 0, y = 0, text = text}}, r.at, r.x, r.y)
    return ok and B.stat(st, 'build_designated') >= 1
end

local function planned(r)
    local ok, b = pcall(dfhack.buildings.findAtTile, xyz2pos(r.x, r.y, r.at))
    return ok and b or nil
end

local function take_back(r)
    local b = planned(r)
    -- only a step of ours: by now something else may stand there
    if b and b:getType() == df.building_type.Construction then pcall(dfhack.buildings.deconstruct, b) end
end

local STAIR = {STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}

-- What a stair under way needs now: 'over' (why), 'wait', 'back' or 'lay'. Moves r.at up when the step stands.
function due(G, r, vis, now)
    local oku, u = pcall(df.unit.find, r.unit)
    if not oku or not u or u.flags1.inactive or dfhack.units.isDead(u) then return 'over', 'gone' end
    local home = G.fort_interior()
    local g = group(u.pos.x, u.pos.y, u.pos.z)
    if u.pos.z <= r.g or (home and g ~= 0 and g == home.group) then return 'over', 'down' end
    if now - r.tick > GIVE_UP or now < r.tick then return 'over', 'late' end
    local t = G.tile(r.x, r.y, r.at)
    local stands = t and STAIR[t.shape]
    if stands and r.at == r.z then r.held = nil return 'wait' end      -- all built: he has only to walk, nothing to hold back
    if not vis then return 'wait' end
    if G.fell_danger(vis, r, now - r.tick) then return 'back' end
    if stands then
        r.at = r.at + 1
        return 'lay'
    end
    return planned(r) and 'wait' or 'lay'
end

local function beat()
    if not (dfhack.ai_watched or pcall)(function() return look() end, 'tree_stair') then again() end
end

function again()                      -- the next look; one that fails is not the last
    TIMER.id = dfhack.timeout(CHECK, 'ticks', beat)
end

function look()
    TIMER.id = nil
    local d = book()
    if #d.list == 0 then return 0 end
    local G, F = gates(), feat()
    local okh, halt = pcall(function() return reqscript('ai-status').is_halted() end)
    local vis = okh and halt == false and F.read_dangers() or nil
    local now, kept = U.abs_tick(), {}
    for _, r in ipairs(d.list) do
        local ok, what, why = pcall(due, G, r, vis, now)
        if not ok then what = 'wait' end
        if what == 'over' then
            take_back(r)
            local how = why == 'down' and 'is down again' or why == 'gone' and 'is dead or gone' or 'is still up there: given up'
            if why == 'down' then d.done = d.done + 1 else d.given_up = d.given_up + 1 end
            F.note('tree_stair_over', ('the stair beside the tree at %d,%d,%d: %s %s, %d of %d step(s) begun'):format(
                r.x, r.y, r.g, r.name or 'the dwarf', how, r.at - r.g + 1, r.z - r.g + 1), {unit_id = r.unit})
        else
            if what == 'back' and not r.held then
                take_back(r)
                r.held = true
                F.note('tree_stair_held', ('the stair beside the tree at %d,%d,%d waits: an enemy is near'):format(r.x, r.y, r.g), {unit_id = r.unit})
            elseif what == 'lay' then
                r.held = nil
                lay(r)                                       -- (refused: tried again at the next look)
            end
            table.insert(kept, r)
        end
    end
    d.list = kept
    U.site_put(KEY, d)
    if #kept > 0 then again() end
    return #kept
end

function watch()
    local ok, active = pcall(function() return TIMER.id and dfhack.timeout_active(TIMER.id) end)
    if not (ok and active) then beat() end               -- (a first look that fails is not the last either)
end

-- (0.114 review) The switch off again: nobody is sent out for one any more. What stands stays.
function stop(dry)
    local d = book()
    local n = #d.list
    if n == 0 then return {ok = false, rejected = true, nothing_to_do = true, error = 'no stair is being built'} end
    if dry then return {ok = true, dry_run = true, stopped = n} end
    for _, r in ipairs(d.list) do take_back(r) end
    d.list, d.given_up = {}, d.given_up + n
    U.site_put(KEY, d)
    return {ok = true, stopped = n}
end

function build(a)
    if a.stop == true then return stop(a.dry_run == true) end
    local F = feat()
    local c, refused = F.tree_case(a, 'gates_tree_stair')
    if not c then return refused end
    local d = book()
    for _, r in ipairs(d.list) do
        if r.unit == c.id then watch() return {ok = true, already = true, x = r.x, y = r.y, z = r.g, up = r.z - r.g} end
    end
    local home = c.G.fort_interior()
    if not home then return {ok = false, rejected = true, waiting = true, error = 'the fort\'s own ground could not be read'} end
    local s = site(c.G, c.u.pos, home.group)
    if not s then
        return {ok = false, rejected = true, no_site = true,
                error = 'no open column beside them down to ground the builders can walk to'}
    end
    if a.dry_run == true then return {ok = true, dry_run = true, x = s.x, y = s.y, z = s.g, up = s.z - s.g} end
    local r = {unit = c.id, name = U.name_of(c.u, dfhack.df2utf), x = s.x, y = s.y, g = s.g, z = s.z, at = s.g, tick = U.abs_tick()}
    table.insert(d.list, r)
    if not U.site_put(KEY, d) then
        return {ok = false, rejected = true, waiting = true, error = 'the stair could not be kept in the save: not begun'}
    end
    if not lay(r) then
        table.remove(d.list)
        U.site_put(KEY, d)
        return {ok = false, rejected = true, no_site = true, error = 'the game refused the stair\'s first step'}
    end
    F.note('tree_stair', ('a stair of %d step(s) is built beside the tree at %d,%d,%d: %s can\'t climb down'):format(
        s.z - s.g + 1, s.x, s.y, s.g, r.name or 'a dwarf'), {unit_id = c.id})
    watch()
    return {ok = true, x = s.x, y = s.y, z = s.g, up = s.z - s.g}
end

function report()
    local d = book()
    local out = {n = #d.list, done = d.done, given_up = d.given_up, list = {}}
    for i, r in ipairs(d.list) do
        out.list[i] = {unit_id = r.unit, x = r.x, y = r.y, z = r.g, up = r.z - r.g, at = r.at - r.g, tick = r.tick, held = r.held}
    end
    return out
end
