-- ai-meal-stacks (0.116): what a stack of cooked meals was the last time it was seen, told when it is gone.
--
-- The new forts lose whole stacks. Most went 16 to 18 days after they were cooked, in the kitchen: rot. Two did not (the
-- Deep mine's 51 after 31 days, 26 Dec; the 26 of the sixth game after 35), and nothing said where they had lain.
--   look()   one reading (ai-food-store's report, once a day): the stacks of MIN servings or more. A stack that was sound at the
--            last look and is now no more, or bears a flag that takes it off the books, is told for TOLD days:
--            {{id, n, days (since first seen), was, now, ago (days since the last look), tick}}; nil: none
--       was.here   days it had lain there, was.prior: the place before that (nil: it was first seen there)
--       was, now   {place, x, y, z, rot (DF's rot counter), flags = 'in_job ...', n}; now = nil: the game has no such item any more
-- Reads only. Kept in memory: a reload begins anew (nothing is told of what went meanwhile).
--@ module = true

MIN, STACKS_MAX, TOLD, DAY = 10, 150, 3, 1200
-- what takes a stack off the fort's books (ai-food-store OFF), and what else may tell why
OFF = {'rotten', 'forbid', 'dump', 'trader', 'owned', 'encased', 'removed', 'garbage_collect'}
MORE = {'in_job', 'on_fire', 'hidden', 'artifact_mood', 'hostile', 'melt'}
SEEN, GONE, LAST = SEEN or {}, GONE or {}, LAST or nil

local U = reqscript('ai-util')
local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end

local function kind_of(b)
    if not b then return nil end
    local k = df.building_type[b:getType()]
    if k == 'Workshop' then return df.workshop_type[b.type] end
    return k
end

-- in what, in whose hands, in which building, on what tile: the first that is so, and the pile a barrel stands on
function place(it)
    local box = try(dfhack.items.getContainer, it)
    local top = box or it
    local who = try(dfhack.items.getHolderUnit, top)
    local x, y, z = dfhack.items.getPosition(it)
    local at = x and try(kind_of, dfhack.buildings.findAtTile(xyz2pos(x, y, z)))
    local out = who and 'in hand' or try(function() return kind_of(dfhack.items.getHolderBuilding(top)) end) or at
    if not out and x then
        out = try(function() return dfhack.maps.getTileFlags(x, y, z).outside end) and 'the ground outside' or 'the floor'
    end
    if box then out = (df.item_type[box:getType()] or 'box'):lower() .. (out and ', ' .. out or '') end
    return out, x, y, z
end

local function row_of(it)
    local on, off = {}, false
    for _, k in ipairs(OFF) do if it.flags[k] then on[#on + 1], off = k, true end end
    for _, k in ipairs(MORE) do if try(function() return it.flags[k] end) then on[#on + 1] = k end end
    local where, x, y, z = place(it)
    return {n = it:getStackSize(), place = where, x = x, y = y, z = z, flags = #on > 0 and table.concat(on, ' ') or nil,
            rot = try(function() return it.rot_timer end)}, off
end

function forget() SEEN, GONE, LAST = {}, {}, nil end

function look()
    local t = U.abs_tick()
    if LAST and t < LAST then forget() end                       -- (an older save)
    local now, k = {}, 0
    for _, it in ipairs(df.global.world.items.other.FOOD) do
        if k >= STACKS_MAX then break end
        if it:getStackSize() >= MIN then
            local r, off = row_of(it)
            if not off then
                k = k + 1; now[it.id] = r
                local e = SEEN[it.id]
                r.from = e and e.from or t
                -- (0.118h) since when it lies here, and where it lay before: of 38 stacks that rotted in the kitchens of 27 Dec 33
                -- were 20 to 165 days old, and one left there rots in 16 to 18
                if e and e.place == r.place and e.x == r.x and e.y == r.y and e.z == r.z then r.here, r.prior = e.here, e.prior
                else r.here, r.prior = t, e and e.place or nil end
            end
        end
    end
    for id, was in pairs(SEEN) do
        if not now[id] then
            local it = df.item.find(id)
            local r, off
            if it then r, off = row_of(it) end
            -- (a stack eaten down to a few is still there and sound; one past STACKS_MAX too)
            if not it or off then
                table.insert(GONE, {id = id, n = was.n, days = (t - was.from) // DAY, ago = (t - LAST) // DAY, tick = t, now = r,
                                    was = {n = was.n, place = was.place, x = was.x, y = was.y, z = was.z, flags = was.flags, rot = was.rot,
                                           here = (LAST - was.here) // DAY, prior = was.prior}})
            end
        end
    end
    SEEN, LAST = now, t
    local keep = {}
    for _, g in ipairs(GONE) do if t - g.tick < TOLD * DAY then keep[#keep + 1] = g end end
    table.sort(keep, function(a, b) if a.tick ~= b.tick then return a.tick > b.tick end return a.id < b.id end)
    for i = #keep, 9, -1 do keep[i] = nil end
    GONE = keep
    return #keep > 0 and keep or nil
end
