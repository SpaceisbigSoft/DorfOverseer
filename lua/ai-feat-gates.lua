-- ai-feat-gates: a gate opened for citizens shut out, judged and looked after.
--
-- (0.105.153, plan 23 Dec; reports R3 4.1, W1 5) What the 5 Dec run showed:
--   * B: a titan about 200 tiles off barred open_entrance for nine days ("a
--     great danger is in sight", no distance): a marksdwarf stood on the hatch
--     itself and died there. judge(): each great danger by its distance and its
--     way to this entrance; a gate is then opened briefly (the pulse) and only
--     for a citizen a few steps from it, shut again, and who came in is told.
--   * B, C, E: a hatch pulled open read open, DF's walk map stayed split at it.
--     The verdict was read in the same tick as the pull (DF redoes its map only
--     when time runs) and never again, and the cure pulled the lever twice in
--     one tick, so DF never saw it shut; C twice read it shut a day later. The
--     split watch: after every opening pull the two sides are read again as
--     time runs; still split: DF asked again, the tile's occupancy set again,
--     then the lever pulled shut and, some ticks later, open; at last given up
--     and told (the brain then takes the piece down).
--   * a danger or distance that couldn't be read counted as none: refused now,
--     tried again by the waiter; after UNREAD_LIMIT read another way.
--   * an entrance action names its spot as well as its number (entrance_for).
--   * a dwarf up a tree is no "no path": said, and the tree felled.
-- ai-gates-stuck, -watch and ai-way-out call in here when switched on; off (or
-- this file missing) they do as before.
--@module = true

PART_VERSION = '0.110.0'

local U = reqscript('ai-util')

SWITCH = SWITCH or {on = true, pulse = true, split = true, let_in = true, lost_close = true, canopy = true, call = true, second_way = true, past = true, sealed = true, race = true, sortie = true}

-- distances (tiles, across; a level counts as a tile) and times (ticks)
GREAT_MIN = 60           -- a great danger with a way here: never nearer than this
GREAT_MAX = 200          -- ...and never asked to be farther than this
GREAT_UNSEEN = 100       -- ...its speed not seen yet (taken as a fast one: 6 ticks a tile)
GREAT_NO_WAY = 30        -- ...with no way to this entrance (another walk group, no flier)
LEAD_TICKS = 600         -- the time it must need to get here
LEAD_BRIDGE = 350        -- ...when only the raised bridge in front keeps it off: 100 ticks down, the walk in, 100 up
FLIER_FACTOR = 1.5
PULSE_STEPS = 5          -- a citizen this near the gate is "at the gate"
PULSE_LOOK = 10
PULSE_TIME = 200         -- open this long at most
PULSE_TIME_SPLIT = 600   -- ...while the split watch still works at the gate, or a bridge moves
SHUT_LOOKS = 60          -- looks for the gate to read shut again, then it is told
WAIT_LOOK = 50
WAIT_TIME = 2400         -- the waiter goes on this long after the brain last asked
WAIT_AGAIN = 200         -- after a pulse nobody came in by
UNREAD_LIMIT = 600       -- dangers unread this long: read another way
RAW_NEAR = 100           -- that way: any strange creature this near keeps it shut
SPLIT_LOOK = 25
SPLIT_CYCLES = 4         -- the lever pulled shut and open this often at most
SPLIT_REPULLS = 3        -- a gate that reads shut again pulled open this often
HOT_NEAR = 20            -- no lever pulled with an enemy this near the gate...
HOT_REST = 100           -- ...looked at again after this
SPLIT_UNREAD = 12        -- looks with a side unread
GAVE_UP_REST = 1200      -- a split given up on: no more pulls for a day (seven days the second time)
LOG_MAX = 12

ST = ST or {pulse = nil, wait = {}, split = {}, cure = {}, seen = {}, log = {}, n = {}}

local function gates()
    local ok, G = pcall(function() return reqscript('ai-gates') end)
    return ok and type(G) == 'table' and type(G.GATES) == 'table' and G or nil
end

local function now()
    local ok, t = pcall(U.abs_tick)
    return ok and type(t) == 'number' and t or nil
end

local function halted(G)
    local ok, yes = pcall(G.ai_halted)
    return ok and yes == true
end

local function count(k, n) ST.n[k] = (ST.n[k] or 0) + (n or 1) end

-- One line of what was done, for the report and the brain's journal.
local function log(kind, text, extra)
    local row = {tick = now() or 0, kind = kind, text = text}
    for k, v in pairs(extra or {}) do row[k] = v end
    ST.seq = (ST.seq or 0) + 1
    row.seq = ST.seq
    table.insert(ST.log, row)
    while #ST.log > LOG_MAX do table.remove(ST.log, 1) end
    return row
end

note = log          -- (0.106.3, ai-gates let_in_look)

local function announce(text, good)
    pcall(function() dfhack.gui.showAnnouncement('AI Overseer: ' .. text, good and COLOR_GREEN or COLOR_YELLOW, true) end)
end

-- One timer a name: a second start is no second timer, a reload (ST kept)
-- finds the one that runs.
local timer
timer = function(name, ticks, fn)
    ST.timers = ST.timers or {}
    local id = ST.timers[name]
    if id ~= nil then
        local ok, active = pcall(dfhack.timeout_active, id)
        if ok and active then return id end
    end
    local mine
    mine = dfhack.timeout(ticks, 'ticks', function()
        if not ST.timers or ST.timers[name] ~= mine then return end     -- (one from before an unload)
        ST.timers[name] = nil
        -- (one that throws is looked at again: a gate it holds open or shut stays looked after)
        local ok, err = pcall(fn)
        if not ok then
            ST.error = tostring(err):sub(1, 160)
            timer(name, ticks, fn)
        end
    end)
    ST.timers[name] = mine
    return mine                   -- nil: the game gave none
end

function on() return SWITCH.on == true end

---------------------------------------------------------------------------
-- Which entrance: the number and the spot
---------------------------------------------------------------------------

local function parse_spot(spot)
    if type(spot) ~= 'string' then return nil end
    local x, y, z = spot:match('^%s*(-?%d+)%s*,%s*(-?%d+)%s*,%s*(-?%d+)%s*$')
    return tonumber(x), tonumber(y), tonumber(z)
end

-- Every tile of an entrance: its inside line, the tiles just outside, its
-- hatches and its gates' own tiles. fn(x, y, z); true from it ends the walk.
local function each_tile(G, e, fn)
    for _, k in ipairs(e.inside_list or {}) do if fn(G.unkey(k)) then return true end end
    for k in pairs(e.outs or {}) do if fn(G.unkey(k)) then return true end end
    for _, k in ipairs(e.hatch_keys or {}) do if fn(G.unkey(k)) then return true end end
    for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(list) do
            local x1, y1 = g.x1 or g.x, g.y1 or g.y
            if x1 and y1 and g.z then
                for x = x1, g.x2 or x1 do
                    for y = y1, g.y2 or y1 do if fn(x, y, g.z) then return true end end
                end
            end
        end
    end
    return false
end

-- The entrance at a spot: the one whose first tile it is; else the one it is
-- a tile of (the first tile moves along the same opening with where the map
-- of the inside began). nil: none, or two could be meant. (Never the nearest
-- one: with A gone its neighbour B would be taken for it.)
function entrance_at(spot)
    local G = gates()
    local x, y, z = parse_spot(spot)
    if not G or not (x and y and z) then return nil end
    local list = G.GATES.entrances or {}
    for _, e in ipairs(list) do if e.x == x and e.y == y and e.z == z then return e end end
    local hit
    for _, e in ipairs(list) do
        if each_tile(G, e, function(a, b, c) return a == x and b == y and c == z end) then
            if hit then return nil end
            hit = e
        end
    end
    return hit
end

-- The entrance an action means: by its spot when it carries one (the numbers
-- are list places a scan gives anew), else by its number. nil and the refusal.
function entrance_for(id, spot)
    local G = gates()
    local list = G and G.GATES.entrances or {}
    if spot ~= nil then
        local e = entrance_at(spot)
        if e then return e end
        -- (the brain's report is behind this map, not the map behind the fort: read
        -- again, not scanned again; a scan each time could move the spot again, for ever)
        count('moved')
        return nil, {ok = false, rejected = true, waiting = true, moved = true, stale = {'entrances'}, entrance_spot = tostring(spot):sub(1, 40),
                     error = ('entrance moved: no entrance at %s now (%d mapped)')
                         :format(tostring(spot):sub(1, 40), #list)}
    end
    for _, e in ipairs(list) do if e.id == id then return e end end
    return nil, {ok = false, rejected = true, error = 'no entrance ' .. tostring(id)}
end

-- (for the bridge) An action that carries entrance_spot given the number the
-- entrance has now. The refusal, or nil to go on. ID_IS_ENTRANCE: the actions
-- whose plain `id` is an entrance's number.
ID_IS_ENTRANCE = {open_entrance = true, way_out_open = true, mission_way = true}
function pin_entrance(action)
    if type(action.entrance_spot) ~= 'string' then return nil end
    -- (a lever's link job is found by its lever; the entrance it might serve is only a word)
    if action.link_lever ~= nil then return nil end
    local field = action.entrance_id ~= nil and 'entrance_id' or (ID_IS_ENTRANCE[action.type] and 'id') or nil
    local G = gates()
    if not field or not G or not G.GATES.entrances then return nil end
    local e, no = entrance_for(action[field], action.entrance_spot)
    if not e then return no end
    action[field] = e.id
    return nil
end

local function entrance_holding(G, id)
    for _, e in ipairs(G.GATES.entrances or {}) do
        for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
            for _, g in ipairs(list) do if g.id == id then return e, g end end
        end
    end
    return nil
end

---------------------------------------------------------------------------
-- The danger to one entrance
---------------------------------------------------------------------------

-- The dangers in sight, or nil and why: a list that failed, one with no
-- place, or a creature that couldn't be read at all (visible_dangers counts them).
function read_dangers()
    local G = gates()
    if not G then return nil, 'no gates module' end
    local ok, vis, unread = pcall(G.visible_dangers)
    if not ok or type(vis) ~= 'table' then return nil, 'the dangers in sight could not be read' end
    if type(unread) == 'number' and unread > 0 then return nil, ('%d creature(s) could not be read'):format(unread) end
    for _, d in ipairs(vis) do
        local okp, place = pcall(function() return d.pos.x + d.pos.y + d.pos.z end)
        if not okp or type(place) ~= 'number' then return nil, 'a danger\'s place could not be read' end
    end
    return vis
end

-- Tiles from an entrance's nearest tile, levels counted too: a beast ten
-- levels down the slope is near, not "nowhere" (ai-gates distance_to looks
-- three levels up and down only). nil: the entrance has no tile to measure from.
function reach_distance(G, e, pos)
    local best = math.huge
    each_tile(G, e, function(x, y, z)
        local d = math.max(math.abs(x - pos.x), math.abs(y - pos.y), math.abs(z - pos.z))
        if d < best then best = d end
        return false
    end)
    return best < math.huge and best or nil
end

local function wgroup(p)
    local ok, g = pcall(function() return dfhack.maps.getWalkableGroup(xyz2pos(p.x, p.y, p.z)) end)
    return ok and type(g) == 'number' and g or 0
end

-- A flier? true when it can't be read.
local function flier(id)
    local ok, f = pcall(function() return df.unit.find(id).enemy.caste_flags.FLIER end)
    if ok and type(f) == 'boolean' then return f end
    return true
end

-- Has it a way to this entrance? false only when both groups are read and
-- none of the entrance's own is the danger's.
local function has_way(G, e, pos)
    local g = wgroup(pos)
    if g == 0 then return true end
    local read, same = 0, false
    each_tile(G, e, function(x, y, z)
        local eg = wgroup({x = x, y = y, z = z})
        if eg ~= 0 then read = read + 1 end
        if eg == g then same = true end
        return same           -- (no cap: 60 tiles of a wide entrance's inside line, read first, hid the outside's)
    end)
    return same or read == 0
end

-- (0.109) The gates in front of an entrance (a gatehouse's bridge): their boxes.
function fronts(e)
    local out = {}
    for _, g in ipairs(SWITCH.call ~= false and e.outer or {}) do
        pcall(function()
            local b = g.x1 and g or df.building.find(g.id)
            if b.x1 + b.y1 + b.x2 + b.y2 + b.z then table.insert(out, {x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2, z = b.z}) end
        end)
    end
    return out
end

-- Is the danger on the ground before a raised bridge? The tiles of the entrance are then the
-- pocket behind it, a walk group of their own: the bench's Cyclops, beside the planter it
-- killed 18 tiles from the gate, read as "no way here" (23 Dec).
local function before_bridge(e, pos)
    local g = wgroup(pos)
    for _, b in ipairs(g ~= 0 and fronts(e) or {}) do
        for x = b.x1 - 1, b.x2 + 1 do
            for y = b.y1 - 1, b.y2 + 1 do
                if (x < b.x1 or x > b.x2 or y < b.y1 or y > b.y2) and wgroup({x = x, y = y, z = b.z}) == g then return true end
            end
        end
    end
    return false
end

-- Ticks a tile, the fastest walk seen between two of this module's reads.
local function note_speed(d, t)
    if d.id == nil or t == nil then return nil end
    local p = ST.seen[d.id]
    if p and t < p.t then p = nil end
    if p and t - p.t >= 40 and t - p.t <= 400 then
        local moved = math.max(math.abs(d.pos.x - p.x), math.abs(d.pos.y - p.y))
        if moved >= 4 and moved <= 200 then
            local tpt = (t - p.t) / moved
            p.tpt = p.tpt and math.min(p.tpt, tpt) or tpt
        end
    end
    if not p or t - p.t >= 40 then
        ST.seen[d.id] = {x = d.pos.x, y = d.pos.y, z = d.pos.z, t = t, tpt = p and p.tpt or nil}
    end
    return ST.seen[d.id].tpt
end

-- Pure: how far a great danger must be. tpt: ticks a tile seen (nil: unseen);
-- lead: the time it must need (nil: LEAD_TICKS).
function great_needs(way, flies, tpt, lead)
    if flies ~= true and way == false then return GREAT_NO_WAY end
    local need = GREAT_UNSEEN
    if type(tpt) == 'number' and tpt > 0 then need = math.ceil((lead or LEAD_TICKS) / tpt) end
    if flies ~= false then need = math.ceil(need * FLIER_FACTOR) end
    return math.max(GREAT_MIN, math.min(GREAT_MAX, need))
end

-- The great dangers' standing to entrance e: {nearest, need, name-less rows...}
-- or nil, why (a distance unread). near: the first too near, or nil.
-- lead: {[id as text] = ticks}, the leads the brief opening under way was judged by (out.lead: this
-- look's): each danger's own, or a second one with a way here all along was let nearer too.
local function great_look(G, e, vis, lead)
    local out = {n = 0, lead = {}}
    local t = now()
    for _, d in ipairs(vis) do
        if d.great or (d.great_below and e.kind == 'cavern') then      -- (0.109.1) shut in the caverns: a danger at their gates only
            out.n = out.n + 1
            local dist = reach_distance(G, e, d.pos)
            if not dist then return nil, 'the distance to the gate could not be read' end
            local flies = flier(d.id)
            local way = flies or has_way(G, e, d.pos)
            local id = tostring(d.id)
            local mine = lead and lead[id]
            if not way and before_bridge(e, d.pos) then way, mine = true, LEAD_BRIDGE end
            out.lead[id] = mine
            local need = great_needs(way, flies, note_speed(d, t), mine)
            if not out.nearest or dist < out.nearest then out.nearest = dist end
            local short = need - dist
            if not out.short or short > out.short then
                out.short, out.dist, out.need, out.way, out.flies = short, dist, need, way, flies
            end
        end
    end
    return out
end

-- The citizens standing outside within PULSE_STEPS of the entrance's outer
-- tiles or its gates (one on the hatch itself counts). {{id, unit}}, or nil
-- when it can't be read.
local function outside_now(G, u)
    local k = G.key(u.pos.x, u.pos.y, u.pos.z)
    if not G.GATES.inside[k] then return true end
    for _, e in ipairs(G.GATES.entrances or {}) do if e.porch and e.porch[k] then return true end end
    return false
end

function waiting_at(G, e)
    local out = {}
    local ok = pcall(function()
        local near = {}
        for k in pairs(e.outs or {}) do local x, y, z = G.unkey(k); table.insert(near, {x, y, z}) end
        for _, g in ipairs(e.equipment or {}) do
            local x, y = g.x1 or g.x, g.y1 or g.y
            if x and g.z then table.insert(near, {x, y, g.z}) end
        end
        -- (the whole box, as ai-gate-call's ground: off two of its corners one called stood there unseen)
        for _, b in ipairs(fronts(e)) do
            for x = b.x1, b.x2 do for y = b.y1, b.y2 do table.insert(near, {x, y, b.z}) end end
        end
        for _, u in ipairs(dfhack.units.getCitizens(true)) do
            if outside_now(G, u) then
                for _, t in ipairs(near) do
                    if math.abs(u.pos.z - t[3]) <= 1 and math.max(math.abs(u.pos.x - t[1]), math.abs(u.pos.y - t[2])) <= PULSE_STEPS then
                        table.insert(out, u.id)
                        break
                    end
                end
            end
        end
    end)
    return ok and out or nil
end

-- The other way to read the dangers, for when the first has failed for
-- UNREAD_LIMIT ticks: plain fields only, and every live creature that isn't
-- known to be the fort's or tame counts. The distance of the nearest, or
-- nothing near (math.huge); nil: the list of creatures itself can't be read.
function raw_nearest(G, e)
    local best = math.huge
    local ok = pcall(function()
        local civ = df.global.plotinfo.civ_id
        for _, u in ipairs(df.global.world.units.active) do
            local function yes(fn) local o, v = pcall(fn); return o and v == true end
            local okp, pos = pcall(function() return {x = u.pos.x + 0, y = u.pos.y + 0, z = u.pos.z + 0} end)
            -- (one whose place can't be read could be the beast: no answer, unless it is known to be the fort's)
            if not okp and not yes(function() return civ >= 0 and u.civ_id == civ end) then error('a creature with no place') end
            if okp then
                local gone = yes(function() return u.flags2.killed end) or yes(function() return u.flags1.inactive end)
                local ours = yes(function() return civ ~= nil and civ >= 0 and u.civ_id == civ end)
                    or yes(function() return u.flags1.tame end)
                local held = yes(function() return u.flags1.caged end) or yes(function() return u.flags1.chained end)
                if not gone and not ours and not held then
                    local d = reach_distance(G, e, pos)
                    if d == nil then error('no tile') end
                    if d < best then best = d end
                end
            end
        end
    end)
    return ok and best or nil
end

local function wait_key(e) return ('%s,%s,%s'):format(tostring(e.x), tostring(e.y), tostring(e.z)) end

local function refuse(error_text, t)
    t = t or {}
    t.ok, t.rejected, t.waiting, t.error = false, true, true, error_text
    return t
end

-- May entrance e be opened for the citizens shut out? {ok, nearest, pulse
-- (open it only briefly), who}, or the refusal (always `waiting`: looked at
-- again). o.long: a way that stays open (off the map): a great danger refuses it.
function judge(e, o)
    o = o or {}
    local G = gates()
    if not G then return refuse('the gates could not be read', {unknown = true}) end
    if ST.pulse then return refuse('another gate is open briefly: this one after it', {busy = true}) end
    for id, it in pairs(ST.split) do
        if it.phase == 'shut' and entrance_holding(G, id) == e then
            return refuse('its gate is being shut and opened again to free it', {busy = true})
        end
    end
    local vis, why = read_dangers()
    local look
    local nearest = math.huge
    if vis then
        for _, d in ipairs(vis) do
            local okd, dd = pcall(G.distance_to, e, d.pos)
            if not okd or type(dd) ~= 'number' then vis, why = nil, 'the distance to the gate could not be read' break end
            if dd < nearest then nearest = dd end
        end
    end
    if vis then
        look, why = great_look(G, e, vis)
        if not look then vis = nil end
    end
    local raw
    if not vis then
        local w = ST.wait[wait_key(e)]
        local t = now()
        local since = w and w.unread_since
        if o.long or not SWITCH.pulse or not (since and t and t - since >= UNREAD_LIMIT) then
            return refuse(('%s: not opened (unknown is no "safe"); read again in %d ticks'):format(why, WAIT_LOOK),
                          {unknown = true})
        end
        raw = raw_nearest(G, e)
        if not raw then return refuse(why .. ', nor the list of creatures: not opened; tried again', {unknown = true}) end
        if raw <= RAW_NEAR then
            return refuse(('%s, and a creature is %d tiles from this entrance: not opened'):format(why, raw),
                          {unknown = true, nearest = raw})
        end
        count('raw_read')
        look, nearest = {n = 1, nearest = raw < math.huge and raw or nil}, raw
    end
    if not raw and nearest <= (G.IMMINENT or 12) then
        return refuse(('an enemy is %d tiles from this entrance'):format(nearest), {nearest = nearest})
    end
    if look.n > 0 and (o.long or not SWITCH.pulse) then return refuse('a great danger is in sight', {great = look.nearest}) end
    if look.n > 0 and look.short and look.short > 0 then
        return refuse(('a great danger is %d tiles from this entrance (opened with it %d or more tiles off%s)')
            :format(look.dist, look.need, look.flies and ', a flier' or look.way == false and ', no way here' or ''),
            {great = look.dist, great_needs = look.need})
    end
    -- (0.111) the watcher would shut it at its next look, before anybody shut out is there
    local okr, late = pcall(function() return look.n == 0 and not raw and not o.long and SWITCH.race ~= false and reqscript('ai-gate-race').futile(G, e, vis) end)
    if okr and late then
        return refuse(('an enemy %d tiles from this entrance is nearer to it than those shut out'):format(nearest), {nearest = nearest, race = true})
    end
    local out = {ok = true, nearest = nearest < math.huge and nearest or nil}
    if look.n > 0 then
        local who = waiting_at(G, e)
        if not who then return refuse('the citizens at this gate could not be read', {unknown = true}) end
        if #who == 0 then
            return refuse('a great danger is on the map: the gate opens briefly once a citizen stands at it, and none does yet',
                          {nobody_at_gate = true, great = look.nearest})
        end
        out.pulse, out.who, out.great, out.raw, out.lead = true, who, look.nearest, raw and true or nil, look.lead
    end
    return out
end

-- A gate of the entrance that is gone (toppled, taken down): its id, or nil.
function missing_piece(e)
    for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(list) do
            local ok, b = pcall(df.building.find, g.id)
            if not ok or not b then return g.id end
        end
    end
    return nil
end

---------------------------------------------------------------------------
-- The waiter: a refused opening looked at again every WAIT_LOOK ticks (the
-- brain's own look comes some 1,300 ticks later)
---------------------------------------------------------------------------

local wait_look

function wait_for(e, r, cavern_ok)
    local t = now()
    if not t then return end
    local k = wait_key(e)
    local w = ST.wait[k] or {id = e.id, spot = k, since = t, tries = 0}
    ST.wait[k] = w
    if not ST.in_waiter then w['until'] = t + WAIT_TIME end
    w.cavern_ok = cavern_ok == true
    w.why = tostring(r.error or ''):sub(1, 120)
    if r.unknown then w.unread_since = w.unread_since or t else w.unread_since = nil end
    timer('wait', WAIT_LOOK, function() wait_look() end)
end

wait_look = function()
    local G = gates()
    local t = now()
    if not G or not t then ST.wait = {} return end
    local left = false
    local keys = {}
    for k in pairs(ST.wait) do table.insert(keys, k) end
    table.sort(keys)
    for _, k in ipairs(keys) do
        local w = ST.wait[k]
        local e = entrance_at(w.spot)
        local who = e and waiting_at(G, e)
        if not e or not on() or t < w.since then
            ST.wait[k] = nil
        elseif t > w['until'] and (not who or #who == 0) then
            -- (kept past it only for a citizen seen standing at the gate, whether or not the brain is there to ask)
            ST.wait[k] = nil
        elseif halted(G) or ST.pulse or t < (w.not_before or 0) then
            left = true
        else
            w.tries = w.tries + 1
            ST.in_waiter = true
            local ok, r = pcall(G.open_entrance, e.id, false, w.cavern_ok, w.spot)
            ST.in_waiter = nil
            -- (0.109) nobody at a gate that could open: those shut out are called to it
            if ok and type(r) == 'table' then pcall(function() reqscript('ai-gate-call').step(G, e, r) end) end
            if ok and type(r) == 'table' and r.ok then
                count('opened_by_waiter')
                if not (ST.pulse and ST.pulse.key == k) then ST.wait[k] = nil else left = true end
            elseif ok and type(r) == 'table' and not r.waiting then
                ST.wait[k] = nil               -- a plain refusal (the player's gate, no such entrance)
            else
                left = true
            end
        end
    end
    if left then timer('wait', WAIT_LOOK, function() wait_look() end) end
    pcall(function() reqscript('ai-gate-call').sweep(ST.wait) end)
end

---------------------------------------------------------------------------
-- The pulse: open briefly, then shut again and see who came in
---------------------------------------------------------------------------

local pulse_look

-- An entrance's gates worked at once, no dwarf sent to a lever.
local function set_at_once(G, e, close)
    G.GATES.pull_now = true
    local ok, n = pcall(G.set_entrance, e, close)
    G.GATES.pull_now = nil
    return ok and n or 0
end
set_now = set_at_once

-- The pulse is kept with the save from before the gate opens until it is seen
-- shut again: the opening clears the watcher's own booking, so a save and load
-- in between would leave the gate open with the beast about (resume).
PULSE_KEY = 'ai-overseer/gates-pulse'

-- Called by open_entrance before it opens e for a pulse. j: judge's answer.
-- True once the promise to shut it again is in the save; else nothing is opened.
function begin(e, j)
    local G = gates()
    if not G or ST.pulse then return false end
    local P = {id = e.id, key = wait_key(e), start = now() or 0, who = j.who, great = j.great, lead = j.lead, phase = 'open', looks = 0,
               pieces = {}}
    for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(list) do
            if not g.well_shaft and G.ai_piece(e, g) then table.insert(P.pieces, g.id) end
        end
    end
    P.piece = P.pieces[1]
    if not P.piece or not U.site_put(PULSE_KEY, {pulse = P}) then return false end
    ST.pulse = P
    local okt, id = pcall(timer, 'pulse', PULSE_LOOK, function() pulse_look() end)
    if not okt or id == nil then           -- nobody would shut it again: not opened
        ST.pulse = nil
        U.site_put(PULSE_KEY, {})
        return false
    end
    count('pulses')
    return true
end

-- (for unstick_gate) A piece of the entrance open briefly now: the pulse's to
-- work, never pulled or taken down by another step meanwhile.
function pulse_owns(id)
    for _, pid in ipairs(ST.pulse and ST.pulse.pieces or {}) do if pid == id then return true end end
    return false
end

-- (for open_all: all clear, a sortie, the AI stopping) Every gate is opened on
-- purpose: no pulse shuts one again after it, nor after a load.
function release()
    if ST.pulse or next(U.site_get(PULSE_KEY, {})) ~= nil then U.site_put(PULSE_KEY, {}) end
    ST.pulse, ST.wait = nil, {}
end

-- The gates the split watch has shut and is about to open again, by building
-- id, kept with the save the same way (its next look lost, they stay shut).
SPLIT_KEY = 'ai-overseer/gates-split'
local function keep_split(more)
    local ids = {}
    for id, it in pairs(ST.split) do if it.phase == 'shut' then table.insert(ids, id) end end
    for id in pairs(ST.split_due or {}) do if not (ST.split[id] and ST.split[id].phase == 'shut') then table.insert(ids, id) end end
    if more then table.insert(ids, more) end
    table.sort(ids)
    local text = table.concat(ids, ',')
    if text == (ST.split_kept or '') then return true end
    if not U.site_put(SPLIT_KEY, {ids = ids}) then return false end
    ST.split_kept = text
    return true
end

-- The entrance shut by the AI again, whatever the split watch was doing at it:
-- its pieces booked as the AI's first (the opening unbooked them; one the
-- split watch had shut just now would read as the player's and stay unbooked).
local function shut_again(G, P, e)
    G.GATES.mine = type(G.GATES.mine) == 'table' and G.GATES.mine or {}
    G.GATES.closed = G.GATES.closed or {}
    for _, id in ipairs(P.pieces) do
        ST.split[id] = nil
        G.GATES.mine[id] = true
    end
    keep_split()
    G.GATES.closed[e.id] = true
    if G.GATES.opening then G.GATES.opening[e.id] = nil end
    set_at_once(G, e, true)
end

-- After a load (or this file loaded anew): a pulse the save still holds is
-- ended, its gate shut. Needs the map of the entrances; made here if there is none.
local function resume_split()
    if not ST.split_due then
        ST.split_due = {}
        local rec = U.site_get(SPLIT_KEY, {})
        local ids = type(rec) == 'table' and type(rec.ids) == 'table' and rec.ids or {}
        for _, id in ipairs(ids) do ST.split_due[id] = true end
        ST.split_kept = table.concat(ids, ',')
    end
    if next(ST.split_due) == nil then return end
    local G = gates()
    if not G then return end
    if not G.GATES.scanned then pcall(G.scan) end
    if not G.GATES.scanned then return end
    for id in pairs(ST.split_due) do
        local _, g = entrance_holding(G, id)
        local okb, b = pcall(df.building.find, id)
        -- (in the shut phase: its next look opens it, or books it with an enemy near; one booked shut is left so)
        if g and okb and b and ours(g) and G.door_shut(b) and not ST.split[id] and new_watch(g, b) then
            ST.split[id].phase = 'shut'
            count('split_resumed')
        end
        ST.split_due[id] = nil
    end
    keep_split()
end

function resume()
    resume_split()
    if ST.pulse then return false end
    local rec = U.site_get(PULSE_KEY, {})
    local P = type(rec) == 'table' and rec.pulse or nil
    if type(P) ~= 'table' or type(P.pieces) ~= 'table' or not P.pieces[1] then return false end
    local G = gates()
    if not G then return false end
    if not G.GATES.scanned then pcall(G.scan) end
    if not G.GATES.scanned then return false end           -- (each report tries again: note_report)
    P.who = type(P.who) == 'table' and P.who or {}
    P.start, P.piece = tonumber(P.start) or 0, P.pieces[1]
    P.phase, P.why, P.looks, P.open_ticks = 'shut', 'resuming after a load', 0, math.max(0, (now() or 0) - P.start)
    ST.pulse = P
    count('resumed')
    timer('pulse', PULSE_LOOK, function() pulse_look() end)
    return true
end

-- Must the open gate be shut now? why, or nil. Dangers unread: yes.
local function pulse_danger(G, e, lead)
    local vis, why = read_dangers()
    if not vis then
        local raw = raw_nearest(G, e)
        return (not raw or raw <= RAW_NEAR) and why or nil
    end
    for _, d in ipairs(vis) do
        local okd, dd = pcall(G.distance_to, e, d.pos)
        if not okd or type(dd) ~= 'number' then return 'the distance to the gate could not be read' end
        if dd <= (G.IMMINENT or 12) then return ('an enemy %d tiles off'):format(dd) end
    end
    local look, why2 = great_look(G, e, vis, lead)
    if not look then return why2 end
    -- it was far enough when the gate opened: shut once it has used up a third of the way
    if look.short and look.short > 0 and look.dist < math.max(GREAT_NO_WAY, look.need * 2 / 3) then
        return ('a great danger %d tiles off'):format(look.dist)
    end
    return nil
end

local function names_of(ids)
    local out = {}
    for _, id in ipairs(ids) do
        local ok, n = pcall(function()
            local n = dfhack.units.getReadableName(df.unit.find(id))
            return dfhack.df2utf and dfhack.df2utf(n) or n
        end)
        table.insert(out, ok and tostring(n):sub(1, 40) or ('unit ' .. tostring(id)))
    end
    return table.concat(out, ', ')
end

local function still_outside(G, ids)
    local want, out = {}, {}
    for _, id in ipairs(ids) do want[id] = true end
    local ok = pcall(function()
        for _, u in ipairs(dfhack.units.getCitizens(true)) do
            if want[u.id] and outside_now(G, u) then table.insert(out, u.id) end
        end
    end)
    return ok and out or nil
end

pulse_look = function()
    local P = ST.pulse
    local G = gates()
    if not P then return end
    if not G then timer('pulse', PULSE_LOOK, function() pulse_look() end) return end     -- (kept: looked at again)
    P.looks = P.looks + 1
    local t = now() or (P.start + P.looks * PULSE_LOOK)
    local e
    for _, id in ipairs(P.pieces) do e = e or entrance_holding(G, id) end
    if not e then
        ST.pulse = nil
        U.site_put(PULSE_KEY, {})
        G.GATES.rescan = true
        log('pulse_lost', 'a gate opened for citizens at it is gone from the map: the entrances are mapped again', {spot = P.key})
        return
    end
    if P.phase == 'open' then
        local out = still_outside(G, P.who)
        local why = pulse_danger(G, e, P.lead)
        if not why and out and #out == 0 then why = 'everyone is in' end
        if not why then
            local working = false
            for id in pairs(ST.split) do if entrance_holding(G, id) == e then working = true end end
            for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
                for _, g in ipairs(list) do if g.kind == 'bridge' then working = true end end
            end
            if t - P.start >= (working and PULSE_TIME_SPLIT or PULSE_TIME) then why = 'the time is up' end
        end
        if why then
            P.phase, P.why, P.open_ticks, P.looks = 'shut', why, t - P.start, 0
            P.out = out
        end
    end
    if P.phase == 'shut' then
        -- (each look: a bridge waits for whoever stands on it; one shut already is not pulled again)
        shut_again(G, P, e)
        local open = false
        for _, id in ipairs(P.pieces) do
            local _, g = entrance_holding(G, id)
            local okb, b = pcall(df.building.find, id)
            if g and okb and b and G.piece_shut(g, b) ~= true then open = true end
        end
        if open and P.looks % SHUT_LOOKS == 0 then
            -- (a bridge held by who stands on it, a lever that would not be pulled: told, and tried on)
            log('pulse_not_shut', ('the gate at %s, opened briefly with a great danger on the map, does not read shut after %d '
                .. 'looks: tried on'):format(P.key, P.looks), {spot = P.key, not_shut = true})
            announce(('the gate at %s does not shut again: tried on'):format(P.key), false)
        end
        if not open then
            ST.pulse = nil
            U.site_put(PULSE_KEY, {})
            local out = still_outside(G, P.who) or P.out or P.who
            local came = #P.who - #out
            count('came_in', came)
            if came == 0 then count('nobody_came') end
            local text = ('the gate at %s opened %d ticks for %s with a great danger %s tiles off: %d came in, %d still outside; %s (%s)')
                :format(P.key, P.open_ticks or 0, names_of(P.who), tostring(P.great or '?'), came, #out, 'shut again', P.why)
            log('pulse', text, {spot = P.key, came_in = came, still_out = #out})
            announce(text, came > 0)
            local w = ST.wait[P.key]
            if #out > 0 then
                w = w or {id = e.id, spot = P.key, since = t, tries = 0, ['until'] = t + WAIT_TIME}
                w.not_before = t + WAIT_AGAIN
                ST.wait[P.key] = w
                timer('wait', WAIT_LOOK, function() wait_look() end)
            else
                ST.wait[P.key] = nil
            end
            pcall(G.gates_persist)
            return
        end
    end
    timer('pulse', PULSE_LOOK, function() pulse_look() end)
end

---------------------------------------------------------------------------
-- The split watch: an open door or hatch whose two sides must be one walk group
---------------------------------------------------------------------------

local split_look

local function occ_name(x, y, z)
    local ok, n = pcall(function()
        local _, occ = dfhack.maps.getTileFlags(x, y, z)
        return df.tile_building_occ[occ.building]
    end)
    return ok and n or nil
end

local function may_pull(id)
    local c = ST.cure[id]
    if not c or (c.how ~= 'gave_up' and c.how ~= 'stays_shut') then return true end
    local t = now()
    return t ~= nil and (t < c.tick or t - c.tick >= GAVE_UP_REST * ((c.times or 1) > 1 and 7 or 1))
end

-- Worked by the AI's own lever for this entrance?
function ours(g) return g.lever_driven == true and g.drive_lever ~= nil and g.drive_ai == true end

-- Watch this piece, just opened (or found split). o.look: only read and ask DF
-- to redo its map, no lever pulled (a cavern's way, one nobody opened).
function watch(g, b, o)
    if not on() or not SWITCH.split then return false end
    if g.kind ~= 'door' and g.kind ~= 'hatch' then return false end
    local it = ST.split[g.id]
    if it and it.phase == 'shut' then return true end       -- (its own pull on the way back open)
    -- only a lever is worked, and only the AI's: DF's walk groups pass a lock, so
    -- locking a plain door cures nothing (and a save in between would leave it locked)
    if not ours(g) then o = {look = true} end
    return new_watch(g, b, o)
end

function new_watch(g, b, o)
    local x, y, z = g.x or g.x1 or b.x1, g.y or g.y1 or b.y1, g.z or b.z
    ST.split[g.id] = {id = g.id, kind = g.kind, x = x, y = y, z = z, lever = g.lever_driven and g.drive_lever or nil,
                      driven = g.lever_driven == true, start = now() or 0, phase = 'open', looks = 0, splits = 0, joined = 0, unread = 0,
                      cycles = 0, repulls = 0, look_only = (o and o.look) or not may_pull(g.id) or nil}
    timer('split', SPLIT_LOOK, function() split_look() end)
    return true
end

local function split_done(it, how, text)
    ST.split[it.id] = nil
    local t = now() or 0
    local old = ST.cure[it.id]
    if how == 'joined' then
        ST.cure[it.id] = nil
        if it.cycles > 0 or it.splits > 0 or it.repulls > 0 then
            count('cured')
            log('split_cured', ('the %s at %d,%d,%d: its two sides are one walk group again %d ticks after it opened (%d time(s) '
                .. 'shut and open again, %d pull(s) because it read shut)'):format(it.kind, it.x, it.y, it.z, t - it.start,
                it.cycles, it.repulls), {id = it.id, cycles = it.cycles, ticks = t - it.start, occ = it.occ})
        else
            count('joined')
        end
        return
    end
    count(how)
    -- only looked at, nothing pulled: the earlier verdict stands
    if it.look_only and old then return end
    ST.cure[it.id] = {how = how, tick = t, cycles = it.cycles, repulls = it.repulls, x = it.x, y = it.y, z = it.z,
                      look_only = it.look_only, occ = it.occ, times = (old and old.how == how and (old.times or 1) or 0) + 1}
    log('split_' .. how, ('the %s at %d,%d,%d %s'):format(it.kind, it.x, it.y, it.z, text), {id = it.id, cycles = it.cycles, occ = it.occ})
    announce(('the %s at x%d y%d %s'):format(it.kind, it.x, it.y, text), false)
end

local function pull_it(G, it) return it.lever ~= nil and G.pull_instant(it.lever) or false end

local function split_one(G, it)
    local okb, b = pcall(df.building.find, it.id)
    if not okb or not b then
        ST.split[it.id] = nil
        G.GATES.rescan = true
        return
    end
    local e, g = entrance_holding(G, it.id)
    if not e then
        -- no entrance holds it now (a rescan dropped it): never left shut by our own pull
        if it.phase == 'shut' and G.door_shut(b) then pull_it(G, it) end
        ST.split[it.id] = nil
        return
    end
    if (not on() or not SWITCH.split) and it.phase ~= 'shut' then ST.split[it.id] = nil return end
    if G.GATES.closed and G.GATES.closed[e.id] and not (G.GATES.opening and G.GATES.opening[e.id]) then
        ST.split[it.id] = nil                 -- shut on purpose meanwhile: theirs (its booking opens it again)
        return
    end
    local sealed = G.seal_has(G.seal_holds(), g)
    if sealed and it.phase ~= 'shut' then ST.split[it.id] = nil return end
    if halted(G) and it.phase ~= 'shut' then return end
    -- (the dangers are read only when something would be pulled)
    local function is_hot()
        local vis = read_dangers()
        for _, d in ipairs(vis or {}) do
            if math.max(math.abs(d.pos.x - it.x), math.abs(d.pos.y - it.y), math.abs(d.pos.z - it.z)) <= HOT_NEAR then return true end
        end
        return vis == nil
    end
    local shut
    if it.driven then shut = G.door_shut(b)
    else local ok, f = pcall(function() return b.door_flags.forbidden end); if ok then shut = f == true end end
    it.looks = it.looks + 1
    if it.phase == 'shut' then
        -- (halted too: opening what it shut itself is a release, as the watcher's own looks do)
        -- (during a pulse the danger is the pulse's to judge: it shuts and books the gate at its next look)
        if ST.pulse and entrance_holding(G, ST.pulse.piece) == e and pulse_danger(G, e, ST.pulse.lead) then return end
        if sealed or is_hot() then
            -- an enemy came while it was shut: left shut, and booked as the AI's so that it is opened again
            G.GATES.closed = G.GATES.closed or {}
            G.GATES.mine = type(G.GATES.mine) == 'table' and G.GATES.mine or {}
            G.GATES.closed[e.id], G.GATES.mine[it.id] = true, true
            ST.split[it.id] = nil
            log('split_held', ('the %s at %d,%d,%d stays shut: an enemy came near while it was being freed')
                :format(it.kind, it.x, it.y, it.z), {id = it.id})
            pcall(G.gates_persist)
            return
        end
        if shut ~= false then pull_it(G, it) end
        it.phase, it.splits, it.joined = 'open', 0, 0
        return
    end
    if shut == nil then
        it.unread = it.unread + 1
    elseif shut then
        -- meant open, reads shut (C, 14 and 17 Moonstone: a day after the double pull)
        if not it.driven then ST.split[it.id] = nil return end    -- locked by another rule: theirs
        if it.look_only then return split_done(it, 'stays_shut', 'reads shut') end
        if is_hot() then it.rest = (now() or 0) + HOT_REST return end
        if it.repulls >= SPLIT_REPULLS or not it.lever then
            return split_done(it, 'stays_shut', ('reads shut again after %d pull(s) of its lever: the way is NOT open'):format(it.repulls))
        end
        it.repulls = it.repulls + 1
        pull_it(G, it)
        return
    else
        local split = G.piece_sides(it.kind, it.x, it.y, it.z) and G.sides_split(it.kind, it.x, it.y, it.z)
        if split == nil then
            it.unread = it.unread + 1
        elseif split == false then
            it.joined = it.joined + 1
            if it.joined >= 2 then return split_done(it, 'joined') end
        else
            it.joined, it.splits = 0, it.splits + 1
            if it.splits == 2 then
                -- what DFHack does for a finished building (Buildings.cpp markBuildingTiles):
                -- the tile's occupancy set from the building's state, then the walk map redone
                it.occ = tostring(occ_name(it.x, it.y, it.z)) .. '->'
                pcall(function() b:updateOccupancy(it.x, it.y) end)
                it.occ = it.occ .. tostring(occ_name(it.x, it.y, it.z))
            elseif it.splits >= 4 and is_hot() then
                it.rest = (now() or 0) + HOT_REST
            elseif it.splits >= 4 then
                if it.look_only then
                    return split_done(it, 'left_split', 'reads open but its two sides are still two walk groups: nobody can pass it')
                elseif it.cycles >= SPLIT_CYCLES then
                    return split_done(it, 'gave_up', ('reads open but its two sides are still two walk groups after %d time(s) shut '
                        .. 'and open again: nobody can pass it; it has to be taken down'):format(it.cycles))
                end
                if not keep_split(it.id) then it.rest = (now() or 0) + HOT_REST return end    -- not kept in the save: not shut
                it.cycles = it.cycles + 1
                if pull_it(G, it) then it.phase = 'shut' end
                return
            end
            pcall(G.repath)
        end
    end
    if it.unread >= SPLIT_UNREAD then
        split_done(it, 'unread', 'was opened, and whether its two sides join cannot be read')
    end
end

split_look = function()
    local G = gates()
    if not G then timer('split', SPLIT_LOOK, function() split_look() end) return end
    local ids = {}
    for id in pairs(ST.split) do table.insert(ids, id) end
    table.sort(ids)
    for _, id in ipairs(ids) do
        local ok, err = true, nil
        local t, rest = now(), ST.split[id].rest
        if not (rest and t and t < rest and rest - t <= HOT_REST) then ok, err = pcall(split_one, G, ST.split[id]) end
        if not ok and ST.split[id] then
            ST.split[id].unread = ST.split[id].unread + 1
            ST.error = tostring(err):sub(1, 160)
            if ST.split[id].unread >= SPLIT_UNREAD then split_done(ST.split[id], 'unread', 'could not be looked after: ' .. ST.error) end
        end
    end
    keep_split()
    if next(ST.split) ~= nil then timer('split', SPLIT_LOOK, function() split_look() end) end
end

-- At each report: a split the report found and nobody watches is watched (a
-- cavern's way, or with the watcher armed: only read), what became of it on its row.
function note_report(G)
    pcall(resume)
    pcall(function() reqscript('ai-past-beast').start() end)      -- (0.109; it stops by itself with no squad called in)
    pcall(function() G.fell_watch() end)
    -- a look that was lost (the game gave no timer): taken up again
    if ST.pulse then timer('pulse', PULSE_LOOK, function() pulse_look() end) end
    if next(ST.split) ~= nil then timer('split', SPLIT_LOOK, function() split_look() end) end
    if next(ST.wait) ~= nil then timer('wait', WAIT_LOOK, function() wait_look() end) end
    for id, c in pairs(ST.cure) do
        local okb, b = pcall(df.building.find, id)
        if okb and not b then ST.cure[id] = nil end
    end
    for _, e in ipairs(G.GATES.entrances or {}) do
        for _, p in ipairs(e.split or {}) do
            local _, g = entrance_holding(G, p.id)
            if g and not ST.split[p.id] and not halted(G) and not (G.GATES.closed and G.GATES.closed[e.id]) then
                local okb, b = pcall(df.building.find, p.id)
                if okb and b then watch(g, b, {look = e.kind == 'cavern' or G.GATES.armed == true}) end
            end
            local c = ST.cure[p.id]
            p.cure = c and {how = c.how, cycles = c.cycles, times = c.times, tick = c.tick} or nil
            p.watched = ST.split[p.id] and true or nil
        end
    end
end

---------------------------------------------------------------------------
-- A citizen who can't walk in from where they stand
---------------------------------------------------------------------------

LEDGE_TILES = 60

local function tile_of(G, x, y, z)
    local ok, t = pcall(G.tile, x, y, z)
    return ok and t or nil
end

-- Why no way leads in from here: {kind = 'tree'|'water'|'air'|'ledge', tile,
-- up (levels above the ground under it, for a tree)}, or nil (ground like any other).
function perch(G, pos, group)      -- (0.109.1) beside: the crown's tile they hold on to, from the air next to it
    local t = tile_of(G, pos.x, pos.y, pos.z)
    if not t then return nil end
    local mat, shape = t.material, t.shape
    local what = tostring(shape) .. ' ' .. tostring(mat)
    if mat == 'TREE' or shape == 'BRANCH' or shape == 'TRUNK_BRANCH' or shape == 'TWIG' then
        local up = 0
        for dz = 1, 15 do
            local d = tile_of(G, pos.x, pos.y, pos.z - dz)
            if not d then break end
            up = dz
            if d.material ~= 'TREE' and d.shape ~= 'EMPTY' and d.shape ~= 'NONE' then break end
        end
        return {kind = 'tree', tile = what, up = up}
    end
    if group == 0 and (shape == 'EMPTY' or shape == 'RAMP_TOP') then
        for dx = -1, 1 do
            for dy = -1, 1 do
                local n = tile_of(G, pos.x + dx, pos.y + dy, pos.z)
                if n and n.material == 'TREE' then
                    local up = 1
                    for dz = 1, 15 do
                        up = dz
                        local d = tile_of(G, pos.x, pos.y, pos.z - dz)
                        if not d or (d.material ~= 'TREE' and d.shape ~= 'EMPTY' and d.shape ~= 'RAMP_TOP' and d.shape ~= 'NONE') then break end
                    end
                    return {kind = 'tree', tile = what, up = up, beside = {x = pos.x + dx, y = pos.y + dy, z = pos.z}}
                end
            end
        end
    end
    if (t.depth or 0) >= 4 then return {kind = 'water', tile = what} end
    if group == 0 then return {kind = 'air', tile = what} end
    -- a small patch of its own walk group: a ledge, a roof, a pit
    local seen, queue, n = {}, {{pos.x, pos.y, pos.z}}, 0
    seen[G.key(pos.x, pos.y, pos.z)] = true
    local head = 1
    while queue[head] do
        local x, y, z = table.unpack(queue[head])
        head, n = head + 1, n + 1
        if n > LEDGE_TILES then return nil end
        for dz = -1, 1 do
            for dx = -1, 1 do
                for dy = -1, 1 do
                    local k = G.key(x + dx, y + dy, z + dz)
                    if not seen[k] and wgroup({x = x + dx, y = y + dy, z = z + dz}) == group then
                        seen[k] = true
                        table.insert(queue, {x + dx, y + dy, z + dz})
                    end
                end
            end
        end
    end
    return {kind = 'ledge', tile = what, tiles = n}
end

-- The tree under a citizen marked for felling (a woodcutter outside must do
-- it, and the dwarf in it falls with it: only for one out for days, no enemy near).
function fell_tree(a)
    local G = gates()
    local id = math.tointeger(tonumber(a.unit_id))
    if not id then return {ok = false, rejected = true, error = 'gates_fell_tree needs unit_id'} end
    if not G then return {ok = false, rejected = true, error = 'no gates module'} end
    local oku, u = pcall(df.unit.find, id)
    local okc, citizen = pcall(function() return dfhack.units.isCitizen(u) end)
    if not oku or not u or not okc or not citizen then return {ok = false, rejected = true, error = 'no such citizen'} end
    local p = perch(G, u.pos, wgroup(u.pos))
    if not p or p.kind ~= 'tree' then
        return {ok = false, rejected = true, not_in_tree = true, error = 'they are not up a tree now'}
    end
    -- still cut off now, by the game's own look (on a branch with a way down they walk)
    local oks, st = pcall(G.stranded_citizens)
    local cut_off, stuck = false, 0
    for _, r in ipairs(oks and type(st) == 'table' and st.list or {}) do
        if r.id == id and r.cause == 'no_path' and r.perch and r.perch.kind == 'tree' then cut_off, stuck = true, tonumber(r.out_ticks) or 0 end
    end
    if not cut_off then
        return {ok = false, rejected = true, waiting = true, error = 'that they are cut off up there could not be confirmed'}
    end
    local vis, why = read_dangers()
    if not vis then return {ok = false, rejected = true, waiting = true, error = why .. ': no tree is marked now'} end
    local dd = G.fell_danger(vis, u.pos, stuck)
    if dd then return {ok = false, rejected = true, waiting = true, error = ('an enemy is %d tiles from the tree'):format(dd)} end
    local hold = p.beside or u.pos
    local okp, plant = pcall(dfhack.maps.getPlantAtTile, hold.x, hold.y, hold.z)
    if not okp or not plant then return {ok = false, rejected = true, error = 'the tree could not be found'} end
    local at = {x = plant.pos.x, y = plant.pos.y, z = plant.pos.z}
    local okm, marked = pcall(dfhack.designations.isPlantMarked, plant)
    if okm and marked then return {ok = true, already = true, tree = at, up = p.up} end
    local okk, can = pcall(dfhack.designations.canMarkPlant, plant)
    if okk and can == false then return {ok = false, rejected = true, tree = at, error = 'that tree cannot be marked for felling'} end
    if a.dry_run == true then return {ok = true, dry_run = true, tree = at, up = p.up} end
    if not G.fell_book({x = at.x, y = at.y, z = at.z, unit = id, tick = now(), stuck = stuck}) then
        return {ok = false, rejected = true, waiting = true, error = 'the mark could not be kept in the save: not made'}
    end
    local okf, done = pcall(dfhack.designations.markPlant, plant)
    pcall(G.fell_watch)
    if not okf or done == false then return {ok = false, error = 'the game would not mark the tree', tree = at} end
    count('trees')
    log('tree', ('the tree at %d,%d,%d is marked for felling: %s is up in it'):format(at.x, at.y, at.z, names_of({id})), {unit_id = id})
    return {ok = true, tree = at, up = p.up}
end

---------------------------------------------------------------------------

local function try_race() local ok, r = pcall(function() return reqscript('ai-gate-race').report() end); return ok and r or nil end

-- What the report shows (the entrances report's `gates_watch`).
function section()
    local out = {on = SWITCH.on, pulse_on = SWITCH.pulse, split_on = SWITCH.split, let_in_on = SWITCH.let_in ~= false,
                 lost_close_on = SWITCH.lost_close ~= false, canopy_on = SWITCH.canopy ~= false, call_on = SWITCH.call ~= false, second_way_on = SWITCH.second_way ~= false, past_on = SWITCH.past ~= false, sealed_on = SWITCH.sealed ~= false, race_on = SWITCH.race ~= false, sortie_on = SWITCH.sortie ~= false, race = try_race(), n = {}, log = {}, error = ST.error}
    for k, v in pairs(ST.n) do out.n[k] = v end
    for i, r in ipairs(ST.log) do out.log[i] = r end
    for _, it in pairs(ST.split) do
        out.watching = out.watching or {}
        table.insert(out.watching, {id = it.id, phase = it.phase, cycles = it.cycles, repulls = it.repulls, looks = it.looks})
    end
    for id, c in pairs(ST.cure) do
        out.stuck = out.stuck or {}
        table.insert(out.stuck, {id = id, how = c.how, x = c.x, y = c.y, z = c.z, cycles = c.cycles, tick = c.tick, times = c.times})
    end
    for _, w in pairs(ST.wait) do
        out.waiting = out.waiting or {}
        table.insert(out.waiting, {spot = w.spot, why = w.why, tries = w.tries, since = w.since, unread_since = w.unread_since})
    end
    if ST.pulse then out.open_now = {spot = ST.pulse.key, since = ST.pulse.start, phase = ST.pulse.phase} end
    return out
end

function switch(a)
    if a.dry_run ~= true then
        for _, k in ipairs({'on', 'pulse', 'split', 'let_in', 'lost_close', 'canopy', 'call', 'second_way', 'past', 'sealed', 'race', 'sortie'}) do if type(a[k]) == 'boolean' then SWITCH[k] = a[k] end end
        if not SWITCH.on then ST.wait = {} end          -- (a pulse or a pull under way is still seen through)
        if not SWITCH.on or SWITCH.call == false then      -- (0.109) those called to a gate: their ground back at once
            pcall(function() reqscript('ai-gate-call').sweep({}) end)
        end
    end
    return {ok = true, on = SWITCH.on, pulse = SWITCH.pulse, split = SWITCH.split, let_in = SWITCH.let_in, dry_run = a.dry_run or nil}
end

local function unload()
    for _, id in pairs(ST.timers or {}) do pcall(dfhack.timeout_active, id, nil) end
    ST = {pulse = nil, wait = {}, split = {}, cure = {}, seen = {}, log = {}, n = {}}
end

-- (its own too, should the loader not be there: nothing of one fort is carried to another)
if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-feat-gates'] = function(sc)
        if sc == SC_MAP_UNLOADED then unload() end
        -- (some frames on, after ai-gates' own look at the save)
        if sc == SC_MAP_LOADED then pcall(dfhack.timeout, 20, 'frames', function() pcall(resume) end) end
    end
end

FEATURE = {
    name = 'gates',
    actions = {gates_fell_tree = fell_tree, gates_switch = switch},
    dry_ok = {'gates_fell_tree', 'gates_switch'},
    halted_ok = {},
    sections = {},                 -- (shown in the `entrances` report as `gates_watch`)
    pulse = {},
    on_load = function()
        resume()      -- a gate left open by a pulse shut; else nothing runs until one is opened or refused
        pcall(function() gates().fell_watch() end)
        pcall(function() reqscript('ai-past-beast').start() end)      -- (0.109.1) an order of before the save: watched again without a report
    end,
    on_unload = unload,
}
