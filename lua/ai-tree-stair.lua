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
--   watch()    the look every CHECK ticks while a stair is under way (after a load too): the next step; a danger near,
--              or the dangers unread: the unbuilt step taken back, ordered again once it is safe; he is down, dead or
--              gone: no more is built; something else in its way: another column beside him. (0.118) So too for a step that
--              does not get built in STEP_MAX, and when he has gone where the stair does not reach. Over is a stair only
--              once he is off the tree, or has had a way down for a day; not the moment the walk map joins
--   report()   {n, list, done, given_up}
--
-- The stair stays: it leads into a crown, not into the fort. A builder goes outside for it: gates_tree_stair_on is on
-- trial (off as shipped, docs/unseen.md).

local U = reqscript('ai-util')

KEY = 'ai-overseer/tree-stairs'
CHECK = 100
UP_MOST = 10                -- levels over the ground
GIVE_UP = 14 * 1200         -- ticks a stair may take
STEP_MAX = 3 * 1200         -- (0.118) one step of it, or a whole one he does not get onto: another column, or ordered anew
STALLS = 3                  -- so often, with no other column left: given up
OFF_MAX = 300               -- he is out of its reach this long: a column where he is now
WAY_MAX = 1200              -- a way down stands this long and he stays up there of his own will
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
local CROWN = {BRANCH = true, TRUNK_BRANCH = true, TWIG = true}
-- (0.118) ground a construction goes on: a shrub or a sapling goes when it is built (as ai-cavern-feet's walls)
local GROUND = {FLOOR = true, PEBBLES = true, BOULDER = true, SHRUB = true, SAPLING = true}

-- The column beside pos: open air from his level down to a floor the fort's own can walk to. {x, y, g (ground), z}
-- bad: {['x,y'] = true}, columns tried already
function site(G, pos, inside, bad)
    local best
    for dx = -1, 1 do
        for dy = -1, 1 do
            local x, y = pos.x + dx, pos.y + dy
            if (dx ~= 0 or dy ~= 0) and not (bad and bad[x .. ',' .. y]) then
                for z = pos.z, pos.z - UP_MOST, -1 do
                    local t = G.tile(x, y, z)
                    if not t or t.occupied or (t.depth or 0) > 0 or t.material == 'TREE' then break end
                    if GROUND[t.shape] then
                        if z < pos.z and group(x, y, z) == inside and (not best or z > best.g) then best = {x = x, y = y, g = z, z = pos.z} end
                        break
                    elseif not AIR[t.shape] then break end
                end
            end
        end
    end
    return best
end

-- Our own order? By its id. r.asked: ordered (the tile was free just before), its id not known or not saved yet: a
-- construction there is ours. Neither: we ordered nothing here, what stands is somebody else's.
local function mine(r, b)
    return b ~= nil and b:getType() == df.building_type.Construction and (r.bid and b.id == r.bid or not r.bid and r.asked == true)
end

local function there(r) return dfhack.buildings.findAtTile(xyz2pos(r.x, r.y, r.at)) end

local function lay(r)
    local B = reqscript('ai-builder')
    local text = r.at == r.g and 'Cu' or r.at == r.z and 'Cd' or 'Cx'
    r.bid, r.asked = nil, true
    local ok, st = pcall(B.quickfort_apply, 'build', {{x = 0, y = 0, text = text}}, r.at, r.x, r.y)
    if not (ok and B.stat(st, 'build_designated') >= 1) then r.asked = nil return false end
    r.begun = math.max(r.begun or 0, r.at - r.g + 1)
    local okb, b = pcall(there, r)
    if okb and mine(r, b) then r.bid, r.asked = b.id, nil end
    return true
end

-- The unbuilt step taken back (never what somebody else put there). true: none of ours is left there; false: it
-- still stands ordered, or that can't be read: asked again at the next look
local function take_back(r)
    local ok, gone = pcall(function()
        local b = there(r)
        if not mine(r, b) then return true end
        dfhack.buildings.deconstruct(b)
        return not mine(r, there(r))
    end)
    return ok and gone == true
end

-- A stair that joins this level to the ones the way needs: up from the ground, down from his level, both between
local function fits(r, z, shape)
    return shape == 'STAIR_UPDOWN' or z == r.g and shape == 'STAIR_UP' or z == r.z and shape == 'STAIR_DOWN'
end

-- (0.118) still up there: on the stair, on a branch or in the air beside one
local function aloft(G, r, p)
    if p.z <= r.g then return false end
    if p.x == r.x and p.y == r.y then return true end
    local t = G.tile(p.x, p.y, p.z)
    return not t or t.material == 'TREE' or AIR[t.shape] or CROWN[t.shape] or false
end

-- (0.118) he can get onto the stair's top from where he is (g: his walk group): beside it, or his branch runs to it
local function in_reach(r, p, g)
    if p.x == r.x and p.y == r.y then return true end
    if p.z == r.z and math.max(math.abs(p.x - r.x), math.abs(p.y - r.y)) <= 1 then return true end
    for dx = -1, 1 do
        for dy = -1, 1 do
            if g ~= 0 and (dx ~= 0 or dy ~= 0) and group(r.x + dx, r.y + dy, r.z) == g then return true end
        end
    end
    return false
end

-- What a stair under way needs now: 'over' (why), 'wait', 'back' (why) or 'lay'. r.at: the lowest step that does not stand.
function due(G, r, vis, now, halted)
    if r.stopped then return 'over', 'stopped' end
    local oku, u = pcall(df.unit.find, r.unit)
    if not oku or not u or u.flags1.inactive or dfhack.units.isDead(u) then return 'over', 'gone' end
    local home = G.fort_interior()
    local g = group(u.pos.x, u.pos.y, u.pos.z)
    if g ~= 0 and (home and g == home.group or g == group(r.x, r.y, r.g)) then
        -- (0.118) a way down is not down yet: a branch may part again before he goes
        if not aloft(G, r, u.pos) then return 'over', 'down' end
        r.joined = r.joined or now
        if now - r.joined > WAY_MAX or now < r.joined then return 'over', 'way' end
        return 'back', 'joined'
    end
    r.joined = nil
    if u.pos.z <= r.g then return 'over', 'aside' end           -- off the tree, in a pit or on a ledge: no rescue
    if now - r.tick > GIVE_UP or now < r.tick then return 'over', 'late' end
    local at, t = r.g, nil
    while at <= r.z do
        t = G.tile(r.x, r.y, at)
        if not t then return 'back', 'unread' end
        if not fits(r, at, t.shape) then break end
        at = at + 1
    end
    if in_reach(r, u.pos, g) then r.off = nil else r.off = r.off or now end
    if r.off and now - r.off > OFF_MAX and not halted then return 'over', 'moved' end
    if at > r.z then                                          -- all built: he has only to walk, nothing to hold back
        r.at, r.held, r.full = r.z, nil, r.full or now
        if now - r.full > STEP_MAX and not halted then return 'over', 'stalled' end
        return 'wait'
    end
    r.full = nil
    if at ~= r.at then
        if at < r.at and not take_back(r) then return 'back', 'gap' end      -- a lower step is gone: that one first
        r.at, r.bid, r.asked, r.step = at, nil, nil, now
    end
    if not vis then r.step = now return 'back', 'unread' end
    if G.fell_danger(vis, r, now - r.tick) then r.step = now return 'back', 'enemy' end      -- (time held back is no stall)
    r.step = not halted and r.step or now
    local b = there(r)
    if now - r.step > STEP_MAX and (not b or mine(r, b)) then return 'over', 'stalled' end
    if mine(r, b) or halted then return 'wait' end
    if b or not (AIR[t.shape] or at == r.g and GROUND[t.shape]) then return 'over', 'blocked' end
    return 'lay'
end

local ENDED = {down = 'is down again', way = 'has had a way down for a day and stays up there',
               stalled = 'is still up there: its steps were not built in time, or did not reach', gone = 'is dead or gone', aside = 'is off the tree, but not seen back on the fort\'s ground',
               blocked = 'is still up there: something stands in its way and no other place is free'}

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
    -- (halted, or its state unread: nothing new is ordered; the dangers are watched all the same)
    local okh, halt = pcall(function() return reqscript('ai-status').is_halted() end)
    local halted = not (okh and halt == false)
    local okv, vis = pcall(F.read_dangers)
    if not okv then vis = nil end
    local now, kept, lays, say = U.abs_tick(), {}, {}, {}
    for _, r in ipairs(d.list) do
        local ok, what, why = pcall(due, G, r, vis, now, halted)
        if not ok then what, why = 'back', 'unread' end         -- (who can't be judged safe gets nobody sent out)
        if what == 'over' and (why == 'blocked' or why == 'moved' or why == 'stalled') then
            -- another column beside him, by the same deadline
            local freed = why ~= 'stalled' or take_back(r)
            if why == 'stalled' and freed then
                r.bad, r.stalls = type(r.bad) == 'table' and r.bad or {}, (r.stalls or 0) + 1
                r.bad[r.x .. ',' .. r.y] = true
            end
            local oks, s = pcall(function() return site(G, df.unit.find(r.unit).pos, G.fort_interior().group, r.bad) end)
            if why == 'moved' and oks and s then freed = take_back(r) end
            if not freed then
                what = 'back'                   -- (our unbuilt step first: asked again at the next look)
            elseif oks and s then
                r.x, r.y, r.g, r.z, r.at, r.bid, r.asked, r.begun = s.x, s.y, s.g, s.z, s.g, nil, nil, nil
                r.step, r.full, r.off = nil, nil, nil
                what = 'moved'                  -- (ordered at the next look, once the dangers there are judged)
            elseif why == 'moved' then          -- no place where he is: this one goes on, he may come back to it
                r.off, what = now, 'wait'
            elseif why == 'stalled' and r.stalls < STALLS then
                -- no other column: its step ordered anew
                r.bid, r.asked, r.step, r.full, r.bad = nil, nil, now, r.full and now, nil
                what = 'wait'
            end
        end
        if what == 'over' and take_back(r) then
            if why == 'stopped' then goto next_stair end         -- (counted and told when it was stopped)
            if why == 'down' or why == 'way' then d.done = d.done + 1 else d.given_up = d.given_up + 1 end
            table.insert(say, {'tree_stair_over', ('the stair beside the tree at %d,%d,%d: %s %s, %d of %d step(s) begun'):format(
                r.x, r.y, r.g, r.name or 'the dwarf', ENDED[why] or 'is still up there: given up', r.begun or 0, r.z - r.g + 1), {unit_id = r.unit}})
        else
            if what == 'back' then
                if take_back(r) and why ~= 'joined' and not r.held then
                    r.held = true
                    if why == 'enemy' then
                        table.insert(say, {'tree_stair_held', ('the stair beside the tree at %d,%d,%d waits: an enemy is near'):format(r.x, r.y, r.g), {unit_id = r.unit}})
                    end
                end
            elseif what == 'lay' then
                r.held, r.bid, r.asked = nil, nil, true
                table.insert(lays, r)
            end
            table.insert(kept, r)
        end
        ::next_stair::
    end
    d.list = kept
    -- kept in the save first: a step ordered that the save doesn't know would not be found again to take back
    local saved = U.site_put(KEY, d)
    if saved then
        for _, s in ipairs(say) do F.note(s[1], s[2], s[3]) end
        local laid = false
        for _, r in ipairs(lays) do laid = lay(r) or laid end      -- (refused: tried again at the next look)
        if laid then U.site_put(KEY, d) end
    end
    if #kept > 0 or not saved then again() end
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
    -- (an order that can't be taken back yet stays in the book, to be taken back and nothing else)
    local left = {}
    for _, r in ipairs(d.list) do
        if not r.stopped then d.given_up = d.given_up + 1 end
        if not take_back(r) then r.stopped = true; table.insert(left, r) end
    end
    d.list = left
    if not U.site_put(KEY, d) then
        return {ok = false, rejected = true, waiting = true, error = 'that the stairs are stopped could not be kept in the save'}
    end
    if #left > 0 then
        watch()
        return {ok = false, rejected = true, waiting = true, stopped = n - #left, error = #left .. ' order(s) could not be taken back yet: tried again'}
    end
    return {ok = true, stopped = n}
end

function build(a)
    if a.stop == true then return stop(a.dry_run == true) end
    local F = feat()
    local c, refused = F.tree_case(a, 'gates_tree_stair')
    if not c then return refused end
    local d = book()
    for _, r in ipairs(d.list) do
        if r.unit == c.id then
            if a.dry_run ~= true then
                if r.stopped then r.stopped = nil; U.site_put(KEY, d) end
                watch()
            end
            return {ok = true, already = true, dry_run = a.dry_run == true or nil, x = r.x, y = r.y, z = r.g, up = r.z - r.g}
        end
    end
    local home = c.G.fort_interior()
    if not home then return {ok = false, rejected = true, waiting = true, error = 'the fort\'s own ground could not be read'} end
    local s = site(c.G, c.u.pos, home.group)
    if not s then
        return {ok = false, rejected = true, no_site = true,
                error = 'no open column beside them down to ground the builders can walk to'}
    end
    if a.dry_run == true then return {ok = true, dry_run = true, x = s.x, y = s.y, z = s.g, up = s.z - s.g} end
    local r = {unit = c.id, name = U.name_of(c.u, dfhack.df2utf), x = s.x, y = s.y, g = s.g, z = s.z, at = s.g, tick = U.abs_tick(), asked = true}
    table.insert(d.list, r)
    if not U.site_put(KEY, d) then
        return {ok = false, rejected = true, waiting = true, error = 'the stair could not be kept in the save: not begun'}
    end
    if not lay(r) then
        table.remove(d.list)
        U.site_put(KEY, d)
        return {ok = false, rejected = true, no_site = true, error = 'the game refused the stair\'s first step'}
    end
    U.site_put(KEY, d)                    -- (its order's id; unsaved: known by its kind)
    F.note('tree_stair', ('a stair of %d step(s) is built beside the tree at %d,%d,%d: %s can\'t climb down'):format(
        s.z - s.g + 1, s.x, s.y, s.g, r.name or 'a dwarf'), {unit_id = c.id})
    watch()
    return {ok = true, x = s.x, y = s.y, z = s.g, up = s.z - s.g}
end

function report()
    local d = book()
    local out = {n = #d.list, done = d.done, given_up = d.given_up, list = {}}
    for i, r in ipairs(d.list) do
        out.list[i] = {unit_id = r.unit, x = r.x, y = r.y, z = r.g, up = r.z - r.g, at = r.at - r.g, begun = r.begun or 0, tick = r.tick, held = r.held}
    end
    return out
end
