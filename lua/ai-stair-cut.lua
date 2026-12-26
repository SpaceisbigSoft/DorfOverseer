-- ai-stair-cut (0.113): the stairs beside one of the AI's own cavern wells shut at their TOP, in the fort.
--
-- ai-stair-plug (0.112) walls a NEW rescue stair in a corridor tile of its own. A stair dug before it has none, nor has a
-- new one without solid rock beside the well, nor a well given up in a hall. All of them come up into the well's own stair
-- column, and that column has one top step on the fort's level. DFHack 53.17-r1's quickfort (read 25 Dec 2026): dig.lua
-- do_channel takes a natural STAIR_DOWN (not an up/down one), and the top step is one; build.lua
-- is_valid_tile_construction takes open space, and a stair on a constructed floor. So:
--   1. the top step is channelled away, by a miner on the fort's level (nobody goes down);
--   2. a FLOOR is constructed over the hole. No beast breaks a construction; a floor and no wall, for the way from a
--      gallery to the well goes over that very tile;
--   3. a well given up: a floor over its shaft's hole as well, first of all.
-- Somebody stranded below later (well_rescue), somebody caught under it, or a shaft gate that must be mended: a down stair
-- is constructed on that floor, and taken away and floored again once nobody is below.
--
-- What it does not shut: the shaft of a well in use (its water comes up there). Its hatch hangs over open air; whether a
-- beast that flies breaks it from below nobody has seen (ai-cavern-lids): it counts as a way in (`left` = 'shaft').
--
-- Switches: `cut` (on). A hatch on the top step (a hall's well has one) must come off before the step can go: only with
-- `cutlids`, off as shipped, and never with a great beast about.
--
--   sources(data)        {{key, pid, p, why = 'rescue'|'given_up', top, shaft}}
--   step(data, dry)  watch(data)  active()  report(data)     as ai-cavern-feet, which calls them
--   open_for(p, dry)     somebody below: the way opened; nil when it is not shut
--   closed(p)            a given-up well shut for good (read from the tiles)
--   bars(p)              nobody gets down over the top step now: shut, or on its way to be
--@ module = true

SITE_KEY = 'ai-overseer/stair-cut'
DAY = 1200
AGAIN = DAY                -- refused, or marked: asked again after a day
SOON = 100                 -- refused what somebody below needs (a stair, a plan dropped), or a hole's floor: asked again so soon
NEAR = 12                  -- a danger this near the top step: nobody is sent
OPEN_FOR = 3 * DAY         -- opened for somebody: kept open this long at least (a stair down to them is dug meanwhile)
SETTLED = 84 * DAY         -- a well given up this long is not taken up again (ai-builder-wells-place revives one)
FLOOR_MAX = 400            -- tiles of the level looked at for another way to the well
local DIR4 = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}
local DIR8 = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}}
local FLOORS = {FLOOR = true, PEBBLES = true, BOULDER = true}
local HOLE = {EMPTY = true, RAMP_TOP = true}
local GATE_LOST = {none = true, stray = true, no_lever = true, no_hatch = true, unlinked = true}
local GATE_FINE = {open = true, closed = true, pulling = true, none_possible = true}

local function U() return reqscript('ai-util') end
local function W() return reqscript('ai-well-safety') end
local function B() return W().builder() end
local function F() return reqscript('ai-cavern-feet') end
local function k(x, y, z) return ('%d,%d,%d'):format(x, y, z) end
local function int(v) return math.tointeger(tonumber(v)) end
local function switch(name)
    local ok, v = pcall(function() return reqscript('ai-cavern-ways').switch(name) end)
    return ok and v == true
end

function on() return switch('cut') end

function load_book()
    local ok, d = pcall(function() return U().site_get(SITE_KEY, {}) end)
    d = ok and type(d) == 'table' and d or {}
    -- ours: tops cut by us; open: held open since; refused (each by what was asked), marked, lids (a hatch to come off): asked at
    for _, n in ipairs({'ours', 'open', 'refused', 'marked', 'lids'}) do d[n] = type(d[n]) == 'table' and d[n] or {} end
    return d
end
local function save(d)
    local ok, v = pcall(function() return U().site_put(SITE_KEY, d) end)
    return ok and v ~= false
end
local function within(at, t, span) at = tonumber(at); return at ~= nil and t >= at and t - at < span end

-- == The tiles ==

-- a dig job at the tile (a channel, a constructed stair taken away); tests replace it
function dig_jobs(c)
    if DIG_JOBS_FN then return DIG_JOBS_FN(c) end
    local out = {}
    pcall(function()
        for _, j in require('utils').listpairs(df.global.world.jobs.list) do
            if (j.job_type == df.job_type.DigChannel or j.job_type == df.job_type.Dig or j.job_type == df.job_type.RemoveConstruction)
                    and j.pos.x == c.x and j.pos.y == c.y and j.pos.z == c.z then out[#out + 1] = j end
        end
    end)
    return out
end

local function unmark(c)
    if UNMARK_FN then return UNMARK_FN(c) end
    pcall(function()
        dfhack.maps.getTileFlags(c.x, c.y, c.z).dig = df.tile_dig_designation.No
        dfhack.maps.getTileBlock(c.x, c.y, c.z).flags.designated = true
    end)
    local jobs = dig_jobs(c)
    for _, j in ipairs(jobs) do pcall(dfhack.job.removeJob, j) end
    if #jobs > 0 then pcall(function() B().job_tiles(true) end) end
end

-- stair (the natural top step), lid (a hatch on it), marked, hole, planned, shut (our floor), ladder (a constructed
-- stair), taken, undug, unread
local function tile_state(c)
    local t = B().tile_info(c.x, c.y, c.z)
    if not t then return 'unread' end
    local b = W().building_on(c.x, c.y, c.z)
    if b then return b.type == 'Construction' and 'planned' or b.type == 'Hatch' and 'lid' or 'taken', b end
    local built = t.material == 'CONSTRUCTION'
    if t.shape == 'STAIR_DOWN' or t.shape == 'STAIR_UPDOWN' then
        if t.designated or #dig_jobs(c) > 0 then return 'marked' end
        -- (quickfort channels no up/down stair)
        return built and 'ladder' or t.shape == 'STAIR_DOWN' and 'stair' or 'undug'
    end
    if HOLE[t.shape or ''] then return 'hole' end
    if t.shape == 'FLOOR' and built then return t.designated and 'marked' or 'shut' end
    if t.shape == 'WALL' and built then return 'shut' end
    return 'undug'
end

-- == Which wells ==

-- its rescue stairs with no wall of ai-stair-plug's to shut them, not walled whole at the foot
local function old_stair(p)
    local list = {type(p.rescue) == 'table' and p.rescue or nil}
    for _, o in ipairs(type(p.rescue_old) == 'table' and p.rescue_old or {}) do list[#list + 1] = o end
    local bare = {}
    for _, r in ipairs(list) do
        local c = type(r.cells) == 'table' and r.cells[1] or nil
        if c and type(r.plug) ~= 'table' then bare[k(c.x, c.y, c.z)] = true end
    end
    if next(bare) == nil then return false end
    for _, src in ipairs(F().sources({list = {p}})) do
        local c = src.kind == 'well' and src.cells[1] or nil
        if c and bare[k(c.x, c.y, c.z)] then
            local r = F().look(src)
            if r.dug and not (r.done and r.air == 0) then return true end
        end
    end
    return false
end

local function settled(p, t)
    if p.revived or p.unreached then return true end
    local at = tonumber(p.cancelled_tick) or tonumber(p.cancelled_year) and tonumber(p.cancelled_year) * 403200
    return at ~= nil and t - at >= SETTLED
end

-- ai-stair-plug's wall in the gallery is enough for it
local function galleried(p)
    local ok, yes = pcall(function()
        local P = reqscript('ai-stair-plug')
        for _, s in ipairs(P.on() and P.sources({list = {p}}) or {}) do if s.kind == 'gallery' then return true end end
        return false
    end)
    return ok and yes
end

function sources(data)
    local out, t, d = {}, W().now_tick(), load_book()
    for _, p in ipairs((data or B().load_projects()).list or {}) do
        if W().is_cavern_well(p) then
            local g = W().geom(p)
            local top = {x = int(g.lid.x), y = int(g.lid.y), z = int(g.lid.z)}
            local key, why = k(top.x, top.y, top.z), nil
            if p.phase == 'cancelled' and not p.held and B().shaft_bottom_open(p) and settled(p, t) and (d.ours[key] or not galleried(p)) then
                why = 'given_up'
            elseif d.ours[key] or p.phase == 'done' and old_stair(p) then why = 'rescue' end      -- (one of ours is never lost sight of)
            if why then
                out[#out + 1] = {key = key, pid = p.id, p = p, why = why, top = top,
                                 shaft = why == 'given_up' and {x = g.x, y = g.y, z = g.top} or nil}
            end
        end
    end
    return out
end

function closed(p)
    if p.phase ~= 'cancelled' or not W().is_cavern_well(p) then return false end
    local g = W().geom(p)
    if tile_state(g.lid) ~= 'shut' then return false end
    local s = tile_state({x = g.x, y = g.y, z = g.top})
    if s ~= 'undug' then return s == 'shut' end
    -- ('undug' is whatever is not known: only rock or a floor of it keeps anything down, no ramp, no stair)
    local t = B().tile_info(g.x, g.y, g.top)
    return t ~= nil and (t.shape == 'WALL' or FLOORS[t.shape or ''] == true)
end

-- (0.113) our floor (or a wall) lies on the top step of the well's own stairs: whatever breaks a hatch below stays below it
-- (of a given-up well its shaft too: with no well over it that is a hole beside the stairs)
function floored(p)
    if type(p) ~= 'table' or tile_state(W().geom(p).lid) ~= 'shut' then return false end
    return p.phase ~= 'cancelled' or closed(p)
end

-- Nobody gets down over the top step: our floor on it, or it is being taken away (ai-cavern-feet sends no mason, and
-- leaves the rescue stair's hatch locked)
function bars(p)
    if type(p) ~= 'table' or not W().is_cavern_well(p) then return false end
    local top = W().geom(p).lid
    local s = tile_state(top)
    -- (a hatch of ours just taken off: the well's door rule puts none back while the step is to go)
    return s == 'shut' or s == 'stair' and on() and within(load_book().lids[k(int(top.x), int(top.y), int(top.z))], W().now_tick(), AGAIN)
        or load_book().ours[k(int(top.x), int(top.y), int(top.z))] ~= nil and (s == 'marked' or s == 'hole' or s == 'planned')
end

-- == Who is below ==

local function hatches_shut(p)
    for _, src in ipairs(F().sources({list = {p}})) do
        local c = src.kind == 'well' and src.cells[1] or nil
        if c and F().look(src).dug and not F().locked(c.x, c.y, c.z, {list = {p}}) then return false end
    end
    return true
end

local function called(c) return tostring(c.name or ('unit ' .. tostring(c.id))) end      -- (asked for whoever is found alone: a look every 50 ticks)

-- Somebody of ours under the top step: in the stair column, on a rescue stair, in the shaft (`near` = those alone); on the
-- step itself; or on a cavern tile, unless he walks home another way (the rescue stairs' hatches locked, his walk the fort's)
local function beyond(src, near)
    local p, at = src.p, {}
    local g = W().geom(p)
    for _, s in ipairs(g.stairs) do if s.z < src.top.z then at[k(s.x, s.y, s.z)] = true end end
    local list = {p.rescue}
    for _, o in ipairs(type(p.rescue_old) == 'table' and p.rescue_old or {}) do list[#list + 1] = o end
    for _, r in ipairs(list) do
        for _, c in ipairs(type(r) == 'table' and type(r.cells) == 'table' and r.cells or {}) do at[k(c.x, c.y, c.z)] = true end
        if type(r) == 'table' and type(r.plug) == 'table' then at[k(r.plug.x, r.plug.y, r.plug.z)] = true end
    end
    local home, shut
    local all = W().everybody()
    if not all then return not near and 'somebody who could not be read' or nil end
    for _, c in ipairs(all) do
        -- (on the step itself anybody: he would fall)
        if not near and c.x == src.top.x and c.y == src.top.y and c.z == src.top.z then return called(c) end
        if not c.yields and (at[k(c.x, c.y, c.z)] or c.x == g.x and c.y == g.y and c.z >= g.hz - 1 and c.z < g.top) then return called(c) end
        if not near and not c.yields then
            local t = B().tile_info(c.x, c.y, c.z)
            if not t then return called(c) end
            if t.feature then
                if not home then
                    home = {}
                    for _, e in ipairs(DIR8) do
                        local w = B().walk_group(src.top.x + e[1], src.top.y + e[2], src.top.z)
                        if w and w ~= 0 then home[w] = true end
                    end
                    shut = hatches_shut(p)
                end
                if not (shut and home[B().walk_group(c.x, c.y, c.z) or 0]) then return called(c) end
            end
        end
    end
end

-- somebody on the step itself, whoever he is
local function on_step(src)
    for _, c in ipairs(W().everybody() or {}) do
        if c.x == src.top.x and c.y == src.top.y and c.z == src.top.z then return called(c) end
    end
end

-- == May it be begun? ==

-- This level beside the top step and the shaft without them (while there is a hole): the parts it falls into,
-- {{n, seen = {'x,y'}, big = more than was looked at}}
local function parts_without(src)
    local z, g = src.top.z, W().geom(src.p)
    local function walk(x, y)
        if x == src.top.x and y == src.top.y or x == g.x and y == g.y then return false end
        local w = B().walk_group(x, y, z)
        return w ~= nil and w ~= 0
    end
    local want, parts, known = {}, {}, {}
    for _, c in ipairs({src.top, g}) do
        for _, e in ipairs(DIR8) do
            local x, y = c.x + e[1], c.y + e[2]
            if walk(x, y) then want[#want + 1] = {x, y} end
        end
    end
    for _, first in ipairs(want) do
        if not known[first[1] .. ',' .. first[2]] then
            local seen, queue, head = {[first[1] .. ',' .. first[2]] = true}, {first}, 1
            while queue[head] and head <= FLOOR_MAX do
                local q = queue[head]
                head = head + 1
                for _, e in ipairs(DIR8) do
                    local x, y = q[1] + e[1], q[2] + e[2]
                    if not seen[x .. ',' .. y] and walk(x, y) then seen[x .. ',' .. y] = true; queue[#queue + 1] = {x, y} end
                end
            end
            for w in pairs(seen) do known[w] = true end
            parts[#parts + 1] = {n = #queue, seen = seen, big = queue[head] ~= nil}
        end
    end
    return parts
end

-- Whom the hole would part from the fort (nil: nobody): every part but the largest must be small, lead nowhere and be empty
local function parted(src, parts)
    local main = parts[1]
    for _, p in ipairs(parts) do if p.n > main.n then main = p end end
    for _, p in ipairs(parts) do
        if p ~= main then
            if p.big then return 'a part of the fort is reached over that step alone, as far as was looked' end
            for key in pairs(p.seen) do
                local x, y = key:match('^(-?%d+),(-?%d+)$')
                local t = B().tile_info(int(x), int(y), src.top.z)
                if not t or tostring(t.shape):find('^STAIR') or tostring(t.shape):find('^RAMP') then
                    return 'what is reached over that step alone goes on to another level'
                end
            end
            local all = W().everybody()
            if not all then return 'somebody who could not be read may be parted from the fort' end
            for _, c in ipairs(all) do
                if c.z == src.top.z and p.seen[c.x .. ',' .. c.y] then return called(c) .. ' would be parted from the fort' end
            end
        end
    end
end

-- another well of the fort stands with its water (for the day this one can't be reached)
local function other_well(pid, data)
    for _, p in ipairs((data or B().load_projects()).list or {}) do
        if p.kind == 'well' and p.phase == 'done' and p.id ~= pid then
            if not W().is_cavern_well(p) then return true end
            local ok, g = pcall(B().shaft_gate_state, p)
            if ok and type(g) == 'table' and g.state == 'open' then return true end
        end
    end
    return false
end

local function danger_at(c)
    for _, x in ipairs(W().dangers() or {}) do
        if math.max(math.abs(x.x - c.x), math.abs(x.y - c.y), math.abs(x.z - c.z)) <= NEAR then return tostring(x.name or 'a danger') end
    end
end

local function gate_of(p)
    local ok, g = pcall(B().shaft_gate_state, p)
    return ok and type(g) == 'table' and g.state or 'unread'
end

local function floor_beside(c)
    for _, e in ipairs(DIR4) do
        local t = B().tile_info(c.x + e[1], c.y + e[2], c.z)
        if t and (FLOORS[t.shape or ''] or t.shape == 'WALL') then return true end
    end
    return false
end

-- == What is due ==

-- is the way to be open? (somebody below, or its shaft gate to be mended)
local function wanted_open(src, d, t)
    if not d.open[src.key] then return false end
    local since = tonumber(d.open[src.key]) or 0
    local dug = type(src.p.rescue) == 'table' and tonumber(src.p.rescue.tick) or nil
    if dug and dug > since and dug <= t then since = dug end
    if within(since, t, OPEN_FOR) or beyond(src) then return true end
    return src.p.phase == 'done' and not GATE_FINE[gate_of(src.p)]
end

local URGENT = {stair = true, floor = true, drop_plan = true}

local function due_now(src, d, t, data)
    local s = tile_state(src.top)
    local function wait(why) return nil, why, s, src.top end
    if wanted_open(src, d, t) then
        if s == 'shut' or s == 'hole' then
            -- (0.113) no way up for what is about: near it, or anywhere below while nothing but this floor is between
            local near = danger_at(src.top) or s == 'shut'
                and (GATE_LOST[gate_of(src.p)] or not hatches_shut(src.p)) and F().unsafe(src.top)
            if near then return wait('the stair down to them waits: ' .. near) end
            if F().free_stones() < 1 then return wait('a stone or a block is wanted for the stair down to them') end
            return 'stair', nil, s, src.top
        end
        if s == 'planned' and d.ours[src.key] == 'floor' then return 'drop_plan', nil, s, src.top end
        return wait('held open: somebody is below, or its shaft gate is to be mended')
    end
    if s == 'shut' and src.p.phase == 'done' and GATE_LOST[gate_of(src.p)] then
        local why = danger_at(src.top) or F().unsafe(src.top)
        if why then return wait('its shaft gate is lost, and the way down to it stays shut: ' .. why) end
        return F().free_stones() > 0 and 'stair' or nil, nil, s, src.top
    end
    if s == 'shut' and not src.shaft then return nil, nil, s, src.top end
    if s == 'planned' and d.ours[src.key] == 'stair' then return 'drop_plan', nil, s, src.top end
    local near = danger_at(src.top)
    if near then return wait(near .. ' is near it: nobody is sent') end
    if s == 'hole' then                                    -- never left so, whatever else
        local who = beyond(src, true)
        if who then return wait(who .. ' is below it') end
        if F().free_stones() < 1 then return wait('a stone or a block is wanted for its floor') end
        return 'floor', nil, s, src.top
    end
    if src.shaft and tile_state(src.shaft) == 'hole' and floor_beside(src.shaft) then
        local who = beyond(src)
        if who then return wait(who .. ' is still below: shut once everybody is up') end
        if F().free_stones() < 1 then return wait('a stone or a block is wanted for the floor over its shaft') end
        return 'cap', nil, s, src.shaft
    end
    if src.shaft and tile_state(src.shaft) == 'planned' then return wait('the floor over its shaft waits for a mason') end
    if s == 'shut' then return nil, nil, s, src.top end
    if s == 'planned' then return wait('its floor waits for a mason') end
    if s == 'marked' or within(d.marked[src.key], t, AGAIN) then return wait('its top step is being taken away') end
    if s ~= 'stair' and s ~= 'lid' and s ~= 'ladder' then return wait('its top step is not as it was dug') end
    if s == 'lid' then
        if not switch('cutlids') then return wait('a hatch stands on its top step (caverns_cut_lids_on is off)') end
        if within(d.lids[src.key], t, AGAIN) then return wait('the hatch on its top step is to be taken off') end
        local why = F().unsafe(src.top)
        if why then return wait(why) end
    end
    if F().holding_open(src.pid) then return wait('masons are on their way down to wall the foot of its rescue stair') end
    local who = beyond(src)
    if who then return wait(who .. ' is still below: shut once everybody is up') end
    local parts = parts_without(src)
    if src.why == 'rescue' then
        if not GATE_FINE[gate_of(src.p)] then return wait('its shaft gate is still being built from these stairs') end
        if #parts ~= 1 and not other_well(src.pid, data) then
            return wait('the fort\'s only well is reached over that step')
        end
    end
    local apart = parted(src, parts)
    if apart then return wait(apart) end
    if F().free_stones() < 2 then return wait('stones or blocks are wanted for its floor') end
    return s == 'lid' and 'lid' or s == 'ladder' and 'unstair' or 'cut', nil, s, src.top
end

-- -> what ('cap', 'cut', 'lid', 'floor', 'stair', 'unstair', 'drop_plan'), why it waits, the top's state, the tile
-- (a refusal holds back what was refused, nothing else: a floor refused in the morning keeps no stair from somebody below)
local function due_of(src, d, t, data)
    local what, why, s, c = due_now(src, d, t, data)
    if what and within(d.refused[src.key .. ' ' .. what], t, URGENT[what] and SOON or AGAIN) then
        return nil, 'the game refused it (' .. what .. '; asked again in ' .. (URGENT[what] and 'a moment)' or 'a day)'), s, c
    end
    return what, why, s, c
end

local function build(c, text)
    local ok, st = pcall(B().quickfort_apply, 'build', {{x = 0, y = 0, text = text}}, c.z, c.x, c.y)
    return ok and B().stat(st, 'build_designated') >= 1
end

-- (DFHack: true = gone at once, false = its removal is ordered, a dwarf does it; it throws where nothing stands)
local function deconstruct(c)
    if DECONSTRUCT_FN then return DECONSTRUCT_FN(c) end
    local ok, done = pcall(function() return dfhack.buildings.deconstruct(dfhack.buildings.findAtTile(xyz2pos(c.x, c.y, c.z))) end)
    return ok and done ~= nil
end

-- The step ordered away only once it is on record as ours: a hole nobody knows of would never get its floor
local function order_away(src, d, t, order)
    local was, at = d.ours[src.key], d.marked[src.key]
    d.ours[src.key], d.marked[src.key] = 'cut', t
    if save(d) and order() then return true end
    d.ours[src.key], d.marked[src.key] = was, at
    return false
end

-- Our order taken back: a natural step is as it was before us, a constructed stair still ours. -> its state
local function take_back(key, top, d)
    unmark(top)
    d.marked[key] = nil
    local s = tile_state(top)
    if s == 'stair' then d.ours[key] = nil elseif s == 'ladder' then d.ours[key] = 'stair' end
    return s
end

local function carry_out(src, what, c, d, t)
    local ok
    if what == 'cut' then
        ok = order_away(src, d, t, function()
            local r, st = pcall(B().quickfort_apply, 'dig', {{x = 0, y = 0, text = 'h1'}}, c.z, c.x, c.y)
            return r and B().stat(st, 'dig_designated') >= 1
        end)
    elseif what == 'unstair' then
        ok = order_away(src, d, t, function()
            local r, done = pcall(function() return dfhack.constructions.designateRemove(xyz2pos(c.x, c.y, c.z)) end)
            return r and done
        end)
    elseif what == 'lid' then
        ok = deconstruct(c)
        if ok then d.lids[src.key] = t end
    elseif what == 'drop_plan' then
        ok = deconstruct(c)
        if ok then d.ours[src.key] = 'cut' end
    else
        ok = build(c, what == 'stair' and 'Cd' or 'Cf')
        if ok and what ~= 'cap' then d.ours[src.key], d.marked[src.key] = what, nil end
    end
    if ok and what ~= 'stair' and what ~= 'drop_plan' then d.open[src.key] = nil end
    if ok and what == 'stair' then d.open[src.key] = d.open[src.key] or t end
    d.refused[src.key .. ' ' .. what] = not ok and t or nil
    return ok
end

function step(data, dry)
    if not on() then return nil end
    data = data or B().load_projects()
    local d, t = load_book(), W().now_tick()
    for _, src in ipairs(sources(data)) do
        local what, _, _, c = due_of(src, d, t, data)
        if what then
            local out = {stage = 'cut_' .. what, x = c.x, y = c.y, z = c.z, project_id = src.pid}
            if dry then return out end
            local ok = carry_out(src, what, c, d, t)
            save(d)
            if not ok then out.stage, out.error = 'refused', 'the game refused it at the top of the well\'s stairs (' .. what .. ')' end
            pcall(function() W().watch_start() end)
            return out
        end
    end
end

-- The watcher goes on while a top is cut and not yet floored, or held open
function active()
    local d = load_book()
    for key, v in pairs(d.ours) do if v ~= 'done' or d.open[key] then return true end end
    return false
end

-- Each beat of the wells' watcher: somebody who went below after the look is let out; the hole gets its floor at once
function watch(data)
    local d, r = load_book(), {opened = 0, floored = 0}
    if next(d.ours) == nil or not F().acting() then return r end
    data = data or B().load_projects()
    local t, changed = W().now_tick(), false
    for _, src in ipairs(sources(data)) do
        local was = d.ours[src.key]
        if was then
            local s = tile_state(src.top)
            if s == 'shut' and was == 'floor' then d.ours[src.key], was, changed = 'done', 'done', true end
            local who = s ~= 'ladder' and s ~= 'lid' and not d.open[src.key] and (beyond(src, true) or s == 'marked' and on_step(src)) or nil
            if s == 'stair' then
                -- (the order gone, the step still there: nothing of ours left to look after)
                if was == 'cut' and not within(d.marked[src.key], t, AGAIN) then d.ours[src.key], d.marked[src.key], changed = nil, nil, true end
            elseif who and s == 'marked' then
                if was == 'cut' then take_back(src.key, src.top, d); changed = true end
            elseif who then
                d.open[src.key], changed, r.opened = t, true, r.opened + 1
            end
            -- (switched off too: a hole is never left, nor anybody under it)
            if d.open[src.key] and s == 'shut' and not wanted_open(src, d, t) then d.open[src.key], changed = nil, true end
            if s == 'hole' or s == 'planned' or s == 'ladder' or d.open[src.key] then
                local what, _, _, c = due_of(src, d, t, data)
                -- (switched off: a stair of ours is still taken away again; else step() does it)
                if what == 'floor' or what == 'stair' or what == 'drop_plan' or what == 'unstair' and not on() then
                    if carry_out(src, what, c, d, t) then r.floored = r.floored + (what == 'floor' and 1 or 0) end
                    changed = true
                end
            end
        end
    end
    if changed then save(d) end
    return r
end

-- Somebody stranded under this well (ai-well-safety rescue): a stair down again. nil: nothing of ours shuts them in.
function open_for(p, dry)
    if not W().is_cavern_well(p) then return nil end
    local g = W().geom(p)
    local top = {x = int(g.lid.x), y = int(g.lid.y), z = int(g.lid.z)}
    local d, t, key = load_book(), W().now_tick(), k(top.x, top.y, top.z)
    if not d.ours[key] then return nil end
    local s = tile_state(top)
    if s == 'ladder' or s == 'stair' or s == 'lid' then
        if not dry and s ~= 'lid' then d.open[key] = t; save(d) end          -- (kept for them)
        return nil
    end
    if s == 'marked' and d.ours[key] == 'cut' then     -- (not begun: our mark comes off, and the step is kept for them)
        if dry then return nil end
        s = take_back(key, top, d)
        d.open[key] = t
        save(d)
        if s == 'stair' or s == 'ladder' then return nil end
    end
    if s == 'marked' then return {ok = false, rejected = true, digging = true, error = 'the top step of the well\'s stairs is being dug or taken away'} end
    if dry then return {ok = true, dry_run = true, unfloor = top} end
    local before = d.open[key] ~= nil
    d.open[key] = t
    local src = {key = key, pid = p.id, p = p, top = top}
    local what, why = due_of(src, d, t)
    local ok = what and carry_out(src, what, top, d, t)
    save(d)
    pcall(function() W().watch_start() end)
    if ok and not before then return {ok = true, unfloor = top, project_id = p.id} end
    return {ok = false, rejected = true, digging = true, error = 'the well\'s stairs are being opened for them' .. (why and ' (' .. why .. ')' or '')}
end

function report(data)
    if not on() then return {} end
    data = data or B().load_projects()
    local d, t, out = load_book(), W().now_tick(), {}
    for _, src in ipairs(sources(data)) do
        local due, why, s = due_of(src, d, t, data)
        local shut = s == 'shut' and (not src.shaft or closed(src.p))
        out[#out + 1] = {x = src.top.x, y = src.top.y, z = src.top.z, kind = 'top', project_id = src.pid, state = s,
                         closed = shut, due = due, why = why, walls_left = shut and 0 or 1,
                         left = src.why == 'rescue' and 'shaft' or nil}
    end
    return out
end
