-- ai-far-rescue (0.115): a dwarf lost on a cavern's floor far from any well (more than ai-well-safety's RESCUE_NEAR) let up
-- through a lock of two barriers, one of them always shut. Off as shipped (caverns_far_rescue_on, sent as `far`).
--
-- He need not be fetched where he stands: whoever stands on that floor can walk to any stair that comes down on it. So the
-- stair goes down beside one of the AI's own cavern wells whose stair can reach his ground (ai-well-safety rescue_plan), however far off.
--   the inner barrier   the well's own door or stair hatch (p.fort_door), on the fort's side
--   the outer barrier   a new hatch on the rescue stair's top step, below the corridor tile that is walled afterwards (ai-stair-plug),
--                       and (0.118) a second one on the step under it: shut and opened together, so that one broken leaves one
-- Stage by stage (p.rescue_far.stage):
--   dig      the corridor tile and the stair, but for its last step in rock alone: nothing is opened
--   hatch    the two outer hatches built
--   break    ONE more step ordered, to bring a miner in. As soon as he is past the inner barrier (or anybody on the stair) it is
--            locked behind him; the steps that open the cavern are ordered only once it reads locked AND closed.
--            Looked at every BREAK_BEAT ticks: from the inner barrier to that step is always WALK_MIN tiles or more
--            (locked, but held open by somebody or something in it, is not shut: no more is dug, the other one is shut and waits)
--   open     the outer hatch open, the inner barrier locked; the lost are held to a burrow of the lock's own tiles
--   (end)    all up, or OPEN_MAX over, or a danger that stays: the outer hatch locked FIRST, the inner barrier opened after it;
--            with both hatches gone or not to be locked the inner barrier stays locked for good (the corridor tile walled ends it);
--            ai-stair-plug then walls the corridor tile once nobody is below. Nothing opened yet: whoever is on the stair is let
--            up first, both barriers open on rock
-- Refused where one of the two could not hold: the well's door locked already by another rule, an earlier rescue stair of the well
-- not shut, a way past the door into the lock, no step to bring the miner in with. No other rule unlocks the inner barrier (holds).
-- (0.118) A hatch destroyed: the other one is shut (whoever is still on the stair let up first, unless something is near), and then
-- the inner barrier opens for everybody in the lock; once it is empty it is locked until the danger is gone. The rescue ends there.
-- BOTH destroyed: the inner barrier stays locked, whoever is inside (`damaged`: the fort goes first). Such a lock no longer holds up
-- a rescue by another well, and since its stair is open to the cavern, those in it can be fetched there like anybody lost.
-- What no lock holds against: a beast that breaks buildings can break the hatches and then the door. So nothing is begun or opened
-- while one is within BREAKER_NEAR of the stair or the lost, and one that comes so near shuts the hatches.
-- A danger within SHUT_NEAR of the stair shuts the outer hatch (with somebody still on the stair only within SHUT_ANYWAY), and
-- it opens again only with none within CLEAR_NEAR (somebody still on the stair: none within SHUT_NEAR). Nothing is begun or opened while a great beast lives in the caverns that
-- ai-cavern-apart has not proven parted from this one, or while one can't be read (one up in the open counts too).
-- No soldier is sent and nobody is sent out onto the cavern's floor: only the stair's own miner goes to its foot.
--
--   on()                       the switch
--   start(x, y, z, dry_run, skip)   the well_rescue action with far = true; skip: ids left alone (on a mission)
--   beat()                     one look (its own timer while a rescue runs; ai-well-safety's watcher starts it again after a load)
--   active(p)                  this well's stair is in its hands: rescue and rescue_close keep off
--   holds(id)                  ai-util lock_door: this building is the inner barrier now, nobody else unlocks it
--   report(data)               {project_id, stage, since, wait, lost, inner, outer, both} or nil
--@ module = true

BURROW_NAME = 'AI cavern lock'
DAY = 1200
BEAT = 50
BREAK_BEAT = 10
WALK_MIN = 4               -- tiles from the inner barrier to the first step that opens the cavern
CLEAR_NEAR = 30            -- no danger this near (levels too) when the way is begun or opened
SHUT_NEAR = 20
SHUT_ANYWAY = 12
BREAKER_NEAR = 60          -- (0.118) one that breaks buildings: this far
IDLE_MAX = DAY // 4        -- the miner off the stair with the last steps ordered: this long the door waits for him to go on
LET_OUT = DAY              -- a hatch gone: the door stands open this long at most for those in the lock
GUARD_MAX = 3 * DAY        -- and is locked this long at most once they are out, while a danger is near
DIG_MAX = 14 * DAY         -- the stair or the hatch not ready by then: given up, nothing opened
BREAK_MAX = 7 * DAY
OPEN_MAX = 2 * DAY         -- the longest anybody waits inside the lock
STATE = STATE or {timer = nil}

local DIR8 = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}}
local STAIR = {STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}
local PRIORITY = '1'

local function W() return reqscript('ai-well-safety') end
local function B() return W().builder() end
local function k(c) return c.x .. ',' .. c.y .. ',' .. c.z end
local function now() return W().now_tick() end

function on()
    local ok, v = pcall(function() return reqscript('ai-cavern-ways').switch('far') end)
    return ok and v == true
end

local function halted()
    local ok, yes = pcall(function() return reqscript('ai-status').is_halted() end)
    return not ok or yes == true
end

function active(p) return type(p) == 'table' and type(p.rescue_far) == 'table' and p.rescue_far.stage ~= nil end

-- the rescue under way (a lock that lost both its hatches is only guarded: none)
local function current(data)
    for _, p in ipairs(data.list or {}) do if active(p) and not p.rescue_far.damaged then return p, p.rescue_far end end
end

local function all_active(data)
    local out = {}
    for _, p in ipairs(data.list or {}) do if active(p) then out[#out + 1] = p end end
    return out
end

local function say(text, p)
    pcall(function() W().WELL_SAFETY_LOCALS.log('rescue', text, {project_id = p.id}) end)
end

-- == Who and what is about ==

-- the great beasts that may come here: a name, or nil
local function beast_about(foot)
    local ok, l = pcall(function() return reqscript('ai-lure').great_beasts() end)
    if not ok or type(l) ~= 'table' then return 'a great beast (they could not be read)' end
    for _, b in ipairs(l) do
        if type(b) ~= 'table' then return 'a great beast (they could not be read)' end
        if not b.caged and not b.dead then
            local oka, apart = pcall(function() return reqscript('ai-cavern-apart').frees(foot) end)
            if oka and apart == true then return nil end
            return tostring(b.name or 'a great beast')
        end
    end
end

-- the nearest danger to any of these tiles: name, tiles (levels count too)
local function nearest(cells)
    local ok, l = pcall(W().dangers)
    if not ok or type(l) ~= 'table' then return 'dangers that could not be read', 0 end
    local who, bd
    for _, d in ipairs(l) do
        for _, c in ipairs(cells) do
            local dd = math.max(math.abs(d.x - c.x), math.abs(d.y - c.y), math.abs(d.z - c.z))
            if not bd or dd < bd then who, bd = tostring(d.name or 'a danger'), dd end
        end
    end
    return who, bd
end

-- (0.118) one that breaks buildings within r tiles of these: its name, or nil (one whose kind can't be read counts)
local function breaker(cells, r)
    local ok, l = pcall(W().dangers)
    if not ok or type(l) ~= 'table' then return 'dangers that could not be read' end
    for _, d in ipairs(l) do
        local near = false
        for _, c in ipairs(cells) do near = near or math.max(math.abs(d.x - c.x), math.abs(d.y - c.y), math.abs(d.z - c.z)) <= r end
        if near then
            local breaks = d.breaks
            if breaks == nil and d.id then
                local okd, v = pcall(function() return reqscript('ai-lure').destroyer(df.unit.find(d.id)) end)
                breaks = not okd or v ~= false
            end
            if breaks then return tostring(d.name or 'a danger') .. ' (it breaks buildings)' end
        end
    end
end

local function set_of(cells)
    local s = {}
    for _, c in ipairs(cells) do s[k(c)] = true end
    return s
end

-- he is on his way to dig one of these tiles, or at it
local function digs_at(c, tiles)
    if c.digs ~= nil then return c.digs end
    local ok, yes = pcall(function()
        local j = c.u.job.current_job
        return j ~= nil and tiles[k(j.pos)] == true
    end)
    return ok and yes == true
end

local function called(c) return tostring(c.name or ('unit ' .. tostring(c.id))) end

-- The lock's own tiles above the outer hatch: the gallery past the door, the well's stairs, the corridor tile.
function lock_tiles(p, plug)      -- (global: the bench's scene reads it, ai-scenario-fetch)
    local out, door = {}, p.fort_door
    if door.kind == 'door' then
        for _, c in ipairs(type(p.gallery) == 'table' and p.gallery or {}) do
            if not (c.x == door.x and c.y == door.y) then out[#out + 1] = {x = c.x, y = c.y, z = p.z} end
        end
    end
    for _, s in ipairs(p.shaft_stairs or {}) do
        if door.kind == 'door' or not (s.x == door.x and s.y == door.y and s.z == door.z) then out[#out + 1] = {x = s.x, y = s.y, z = s.z} end
    end
    if plug then out[#out + 1] = {x = plug.x, y = plug.y, z = plug.z} end
    return out
end

local function shape(c)
    local t = B().tile_info(c.x, c.y, c.z)
    return t and not t.designated and t.shape or nil
end

local function all_dug(cells)
    for _, c in ipairs(cells) do if not STAIR[shape(c) or ''] and shape(c) ~= 'FLOOR' then return false end end
    return true
end

-- a step that lets the cavern in once it is dug: anything but rock on its level round it
local opens
-- the cavern is open below the hatch: a step dug that touches more than rock (one that can't be read counts)
local function broken_in(f)
    local own = set_of(f.cells)
    own[k(f.plug)] = true
    for _, l in ipairs({f.blind, f.rest}) do
        for _, c in ipairs(l) do
            local t = B().tile_info(c.x, c.y, c.z)
            if not t or t.shape ~= 'WALL' and (c.x == f.foot.x and c.y == f.foot.y and c.z == f.foot.z or opens(c, own)) then return true end
        end
    end
    return false
end

function opens(c, own)
    for _, d in ipairs(DIR8) do
        local n = {x = c.x + d[1], y = c.y + d[2], z = c.z}
        local t = B().tile_info(n.x, n.y, n.z)
        if not own[k(n)] and (not t or t.shape ~= 'WALL') then return true end
    end
    return false
end

-- the steps still to be dug called off, their jobs too: true when none is left (nobody digs through behind our back)
local function undig(f)
    if not f.ordered then return true end
    local left = {}
    for _, c in ipairs(f.rest) do
        local t = B().tile_info(c.x, c.y, c.z)
        if t and t.shape == 'WALL' then left[#left + 1] = c end
    end
    if #left == 0 then return true end
    local ok, gone = pcall(function()
        local WW = reqscript('ai-waterworks')
        WW.undesignate(left)
        WW.cancel_dig_jobs(left)
        for _, c in ipairs(left) do
            if B().tile_info(c.x, c.y, c.z).designated or WW.job_on(c.x, c.y, c.z) then return false end
        end
        return true
    end)
    return ok and gone
end

local function inner(p)
    local st, _, b = W().door_state(p)
    return b, st
end

-- a barrier that holds: locked, and closed (one with somebody or something in it stands open, locked or not)
local function firm(b) return b ~= nil and b.built == true and b.locked == true and b.closed ~= false end

-- The inner barrier is not to be opened by anybody else. (called at every unlock of the AI's: nothing read while no rescue runs)
local OURS = false
function holds(id)
    if OURS or id == nil then return false end
    local Bm = B()
    for _, p in ipairs(all_active(Bm.projects_read_only and Bm.projects_read_only() or Bm.load_projects())) do
        local i = p.rescue_far.held and inner(p)
        if i and i.id == id then return true end
    end
    return false
end

local function open_inner(p, f)
    local i = inner(p)
    if i and i.locked then
        OURS = true
        pcall(W().unlock, i)
        OURS = false
        i = inner(p)
    end
    if i and i.locked then return false end
    f.locked_inner, f.held = nil, nil
    return true
end

local function hatch_on(t)
    local b = t and W().building_on(t.x, t.y, t.z) or nil
    return b and b.type == 'Hatch' and b.built and b or nil
end

-- the outer hatches that stand: the top step's first; and whether that is all of them
local function hatches(f)
    local out = {}
    for _, t in ipairs({f.shut_by or false, f.deep or false}) do
        local b = t and hatch_on(t)
        if b then b.at_z = t.z; out[#out + 1] = b end
    end
    return out, #out == (f.deep and 2 or 1)
end

-- (0.119) somebody of ours on the lower hatch's step, the upper one over him: both locked shut him in between, on one tile
local function between(f)
    if not hatch_on(f.deep) or not hatch_on(f.shut_by) then return nil end
    for _, c in ipairs(W().everybody() or W().keepers()) do if k(c) == k(f.deep) and not c.berserk then return c end end
end

-- all of them locked, read again: true when one at least holds. (0.119) The upper one stays open for whoever is between them, once
-- the lower one holds
local function shut_outer(f)
    local mid = between(f)
    if mid then
        local low = hatch_on(f.deep)
        if not low.locked then W().lock(low) end
        if firm(hatch_on(f.deep)) then
            local top = hatch_on(f.shut_by)
            if top.locked then W().unlock(top) end
            return true
        end
    end
    for _, b in ipairs((hatches(f))) do if not b.locked then W().lock(b) end end
    for _, b in ipairs((hatches(f))) do if firm(b) then return true end end
    return false
end

local function open_outer(f)
    for _, b in ipairs((hatches(f))) do if b.locked then W().unlock(b) end end
end

local function outer_locked(f)
    for _, b in ipairs((hatches(f))) do if b.locked then return true end end
    return false
end

-- the fort's own walk group, or nil
local function fort_group()
    local ok, g = pcall(function() return reqscript('ai-gates').fort_interior().group end)
    return ok and type(g) == 'number' and g ~= 0 and g or nil
end

-- (0.118) a tile of a lock whose rescue runs, or that lost its hatches: whoever is there is behind a barrier, not outside the fort
function in_lock(x, y, z)
    local Bm = B()
    for _, p in ipairs(all_active(Bm.projects_read_only and Bm.projects_read_only() or Bm.load_projects())) do
        local f, key = p.rescue_far, k({x = x, y = y, z = z})
        if f.held and (set_of(lock_tiles(p, f.plug))[key] or set_of(f.cells or {})[key]) then return true end
    end
    return false
end

-- == The plan ==

local function refuse(why, more)
    local r = {ok = false, rejected = true, error = why, far = true}
    for a, v in pairs(more or {}) do r[a] = v end
    return r
end

-- an earlier rescue stair of this well that nothing shuts now: the words, or nil
function older_open(p)
    local list = {type(p.rescue) == 'table' and p.rescue or nil}
    for _, o in ipairs(type(p.rescue_old) == 'table' and p.rescue_old or {}) do list[#list + 1] = o end
    for _, r in ipairs(list) do
        local top = type(r.cells) == 'table' and r.cells[1]
        if top and shape(top) ~= 'WALL' and not (type(r.plug) == 'table' and shape(r.plug) == 'WALL') then
            if not firm(hatch_on(top)) and not firm(hatch_on(r.deep)) then
                return ('an earlier way up beside it (x%d y%d z%d) is not shut'):format(top.x, top.y, top.z)
            end
        end
    end
end

-- A way into the lock past its door (ground beside the gallery, the stairs or the corridor tile that is not the lock's): words, or nil.
-- The well's own shaft is watched by its own hatch, an earlier stair is shut (older_open).
function way_round(p, plug, cells)
    local g, door = W().geom(p), p.fort_door
    local tiles = lock_tiles(p, plug)
    local own = set_of(tiles)
    own[k(door)] = true
    for _, c in ipairs(cells) do own[k(c)] = true end
    for _, c in ipairs(type(p.gallery) == 'table' and p.gallery or {}) do own[k({x = c.x, y = c.y, z = p.z})] = true end
    local list = {type(p.rescue) == 'table' and p.rescue or nil}
    for _, o in ipairs(type(p.rescue_old) == 'table' and p.rescue_old or {}) do list[#list + 1] = o end
    for _, r in ipairs(list) do
        for _, c in ipairs(type(r.cells) == 'table' and r.cells or {}) do own[k(c)] = true end
        if type(r.plug) == 'table' then own[k(r.plug)] = true end
    end
    local function down(s) return s == 'STAIR_DOWN' or s == 'STAIR_UPDOWN' end
    local function up(s) return s == 'STAIR_UP' or s == 'STAIR_UPDOWN' end
    for _, c in ipairs(tiles) do
        local over, below, s = {x = c.x, y = c.y, z = c.z + 1}, {x = c.x, y = c.y, z = c.z - 1}, shape(c)
        if not own[k(over)] and up(s) and down(shape(over)) or not own[k(below)] and down(s) and up(shape(below)) then
            return ('a stair at x%d y%d z%d leads past its door into the lock'):format(c.x, c.y, c.z)
        end
        for _, d in ipairs(DIR8) do
            local n = {x = c.x + d[1], y = c.y + d[2], z = c.z}
            if not own[k(n)] and not (n.x == g.x and n.y == g.y) then
                local t = B().tile_info(n.x, n.y, n.z)
                if not t or t.shape ~= 'WALL' then return ('ground at x%d y%d z%d leads past its door into the lock'):format(n.x, n.y, n.z) end
            end
        end
    end
end

-- the stair beside this well to the walk group: {plug, blind, rest, foot} or nil, why
function plan_at(p, target)
    local _, st = inner(p)
    if st == 'locked' then return nil, 'its well\'s own door is locked already, by another rule or the player: the lock is not ours to work' end
    if st ~= 'built' then return nil, 'its well has no door or hatch of its own at the fort\'s end' end
    local bad = older_open(p)
    if bad then return nil, bad end
    local okc, bars = pcall(function() return reqscript('ai-stair-cut').bars(p) end)
    if okc and bars then return nil, 'its well\'s stairs are shut at their top' end
    local plan, why = W().rescue_plan(p, target)
    if not plan then return nil, why end
    if not plan.plug then return nil, 'no corridor tile in rock beside the well\'s stairs to wall behind them' end
    local own, blind, rest = set_of(plan.cells), {}, {}
    own[k(plan.plug)] = true
    for _, c in ipairs(plan.cells) do
        if #rest > 0 or c.z == plan.foot.z or opens(c, own) then rest[#rest + 1] = c else blind[#blind + 1] = c end
    end
    if #blind == 0 then return nil, 'its first step would open the cavern already: no room for a hatch over it' end
    if #blind == 1 then return nil, 'no step to bring the miner in with before the one that opens the cavern' end
    if #blind == 2 then return nil, 'no room for a second hatch under the first before the step that opens the cavern' end
    local walk = #blind + 1                             -- the corridor tile and the blind steps, then the well's own stairs
    for _, s in ipairs(p.shaft_stairs) do
        if s.z < p.fort_door.z or p.fort_door.kind == 'door' then walk = walk + 1 end
    end
    if walk < WALK_MIN then return nil, 'the lock would be too short' end
    bad = way_round(p, plan.plug, plan.cells)
    if bad then return nil, bad end
    table.insert(rest, 1, table.remove(blind))      -- (the step that brings the miner in: rock alone round it)
    return {plug = plan.plug, blind = blind, rest = rest, cells = plan.cells, foot = plan.foot}
end

local function order(cells, dry)
    for _, c in ipairs(cells) do
        local ok, st
        if dry then ok, st = pcall(B().quickfort_apply, 'dig', {{x = 0, y = 0, text = c.key .. PRIORITY}}, c.z, c.x, c.y, 'run', true)
        else ok, st = pcall(B().quickfort_apply, 'dig', {{x = 0, y = 0, text = c.key .. PRIORITY}}, c.z, c.x, c.y) end
        if not ok or B().stat(st, 'dig_designated') ~= 1 then return c end
    end
end

-- A stair of an earlier far rescue still comes down on their ground: its wall taken down first, then the lock used again.
local function reopen(data, p, target, lost, from, dry_run)
    local r = type(p.rescue) == 'table' and p.rescue.far and type(p.rescue.cells) == 'table' and p.rescue or nil
    if not r or type(r.plug) ~= 'table' or type(r.hatch) ~= 'table' then return nil end
    local foot = r.cells[#r.cells]
    local theirs = B().walk_group(foot.x, foot.y, foot.z) == target
    for _, d in ipairs(DIR8) do theirs = theirs or B().walk_group(foot.x + d[1], foot.y + d[2], foot.z) == target end
    -- (0.118: one of its two hatches gone: that lock is not used again, another stair is dug)
    local i, two = inner(p), {shut_by = r.hatch, deep = r.deep}
    if not theirs or not all_dug(r.cells) or not i or not hatch_on(r.hatch) or not hatch_on(r.deep) then return nil end
    if i.locked then return refuse('its well\'s own door is locked already, by another rule or the player: the lock is not ours to work', {waiting = true}) end
    local bad = way_round(p, r.plug, r.cells)
    if bad then return refuse(bad, {no_way = true}) end
    local b = beast_about(foot)
    local who, dd = nearest({from, foot, r.cells[1]})
    if not b and dd and dd <= CLEAR_NEAR then b = who end
    b = b or breaker({from, foot, r.cells[1]}, BREAKER_NEAR)
    if b then return refuse(b .. ' is about: the way up stays shut', {waiting = true, danger = b}) end
    if not dry_run and not shut_outer(two) then return refuse('the hatch over the stair does not shut: its wall stays', {waiting = true}) end
    local ok, down = pcall(function() return reqscript('ai-stair-plug').open_for(p, target, dry_run) end)
    if ok and down and (down.ok or down.digging) then down.far = true return down end
    if shape(r.plug) ~= 'FLOOR' then
        -- (0.118) digging only where something is: a wall the game won't take down held up every other well for ever
        local tt = B().tile_info(r.plug.x, r.plug.y, r.plug.z)
        return refuse(ok and down and down.error or 'the wall on their way up is not down yet',
                      tt and tt.designated and {digging = true} or {waiting = true})
    end
    local out = {ok = true, far = true, again = true, project_id = p.id, lost = #lost, dry_run = dry_run or nil}
    if dry_run then return out end
    local ids = {}
    for _, c in ipairs(lost) do ids[#ids + 1] = c.id end
    p.rescue_far = {stage = 'open', since = now(), at = now(), lost = ids, plug = r.plug, blind = {r.cells[1]}, cells = r.cells,
                    rest = {table.unpack(r.cells, 2)}, ordered = 'all', foot = {x = foot.x, y = foot.y, z = foot.z}, shut_by = r.hatch, deep = r.deep, from = from}
    hold(lock_tiles(p, r.plug), ids, true)
    B().save_projects(data, true)
    ensure()
    return out
end

function start(x, y, z, dry_run, skip)
    if not on() then return refuse('the far rescue is switched off (caverns_far_rescue_on)', {off = true}) end
    if not (x and y and z) then return refuse('well_rescue needs x, y, z (where the lost one stands)') end
    local data = B().load_projects()
    local busy = current(data)
    if busy then return refuse(('a way up is being made already (cavern well %d)'):format(busy.id), {digging = true}) end
    local target = B().walk_group(x, y, z)
    if not target or target == 0 then return refuse(('nobody can stand at x%d y%d z%d'):format(x, y, z), {waiting = true}) end
    local lost, away = {}, {}
    local fort = fort_group()
    for _, id in ipairs(type(skip) == 'table' and skip or {}) do away[tonumber(id) or id] = true end
    for _, c in ipairs(W().keepers()) do
        local t = B().tile_info(c.x, c.y, c.z)
        -- (0.118) an old tunnel joined to the cavern's floor, or a lock that lost its hatches: down there all the same
        if not away[c.id] and t and (t.feature or fort and target ~= fort) and B().walk_group(c.x, c.y, c.z) == target then lost[#lost + 1] = c end
    end
    if #lost == 0 then return refuse(('nobody of the fort\'s stands on the cavern ground at x%d y%d z%d now'):format(x, y, z), {waiting = true}) end
    -- the nearest well whose stair can come down on their ground
    local wells, why = {}, 'the fort has no cavern well'
    for _, p in ipairs(data.list or {}) do
        if W().is_cavern_well(p) and p.phase == 'done' and not active(p) then
            local g = W().geom(p)
            if z < g.hz then wells[#wells + 1] = {p = p, d = math.max(math.abs(g.x - x), math.abs(g.y - y))} end
        end
    end
    table.sort(wells, function(a, b) if a.d ~= b.d then return a.d < b.d end return a.p.id < b.p.id end)
    local held                                   -- (0.118) an old way up that only waits is said when no other well has one
    for _, w in ipairs(wells) do
        local again = reopen(data, w.p, target, lost, {x = x, y = y, z = z}, dry_run)
        if again and (again.ok or again.digging or again.danger) then return again end
        if again then
            why = again.error or why
            if again.waiting then held = held or again end
            goto next_well
        end
        local p, plan, no = w.p, nil, nil
        plan, no = plan_at(p, target)
        why = no or why
        if plan then
            local spots = {{x = x, y = y, z = z}, plan.foot, plan.blind[1]}
            local b = beast_about(plan.foot) or breaker(spots, BREAKER_NEAR)
            if b then return refuse(b .. ' is about: no way up is opened', {waiting = true, danger = b}) end
            local who, dd = nearest(spots)
            if dd and dd <= CLEAR_NEAR then
                return refuse(('%s is %d tiles from them or the stair\'s place: not begun until it is gone'):format(who, dd), {waiting = true, danger = who})
            end
            local digs = {{x = plan.plug.x, y = plan.plug.y, z = plan.plug.z, key = 'd'}}
            for _, c in ipairs(plan.blind) do digs[#digs + 1] = c end
            local bad = order(digs, true) or order(plan.rest, true)
            if bad then return refuse(('the game would not dig the way up at x%d y%d z%d'):format(bad.x, bad.y, bad.z), {no_way = true}) end
            local out = {ok = true, far = true, project_id = p.id, stair = #plan.cells, tiles_off = w.d, lost = #lost, dry_run = dry_run or nil,
                         foot = {x = plan.foot.x, y = plan.foot.y, z = plan.foot.z}}
            if dry_run then return out end
            local missed = order(digs)
            if missed then                        -- (0.118) no way up on the books that was never ordered whole
                pcall(function() local WW = reqscript('ai-waterworks') WW.undesignate(digs) WW.cancel_dig_jobs(digs) end)
                return refuse(('the game did not take the digging at x%d y%d z%d'):format(missed.x, missed.y, missed.z), {waiting = true})
            end
            local ids = {}
            for _, c in ipairs(lost) do ids[#ids + 1] = c.id end
            p.rescue_far = {stage = 'dig', since = now(), at = now(), lost = ids, plug = plan.plug, blind = plan.blind, rest = plan.rest,
                            cells = plan.cells, foot = {x = plan.foot.x, y = plan.foot.y, z = plan.foot.z}, from = {x = x, y = y, z = z}}
            B().save_projects(data, true)
            say(('cavern well %d: a way up dug for %s, lost %d tiles off: %d steps, the last %d behind two barriers')
                :format(p.id, called(lost[1]), w.d, #plan.cells, #plan.rest), p)
            ensure()
            return out
        end
        ::next_well::
    end
    return held or refuse(why, {no_way = true})
end

-- == The burrow that brings them into the lock ==

local function society() return reqscript('ai-society') end

function hold(tiles, ids, yes)
    if HOLD_FN then return HOLD_FN(tiles, ids, yes) end
    return pcall(function()
        local S = society()
        local b = S.find_burrow(BURROW_NAME)
        if not b and not yes then return end
        b = b or S.new_burrow(BURROW_NAME)
        dfhack.burrows.clearTiles(b)
        dfhack.burrows.clearUnits(b)
        if not yes then return end
        for _, c in ipairs(tiles) do dfhack.burrows.setAssignedTile(b, xyz2pos(c.x, c.y, c.z), true) end
        for _, id in ipairs(ids) do
            local u = df.unit.find(id)
            if u then dfhack.burrows.setAssignedUnit(b, u, true) end
        end
    end)
end

-- == The beat ==

local function guard_inner(p, f)
    local i = inner(p)
    if not i then return false end
    if not i.locked then W().lock(i); f.locked_inner = true; i = inner(p) end
    f.held = i ~= nil and i.locked == true or nil              -- (whoever locked it: nobody else opens it now)
    return i ~= nil and i.locked == true, firm(i)
end

-- somebody of ours on the stair, below the hatch or on its step
-- (0.119) z: from this level down alone
local function on_steps(f, z)
    local steps = set_of(f.cells)
    for _, c in ipairs(W().everybody() or W().keepers()) do if steps[k(c)] and not c.berserk and (not z or c.z <= z) then return c end end
end

-- The end: the outer hatch locked, read again, and only then the inner barrier opened. false: not yet.
local function close(p, f, result)
    f.result = f.result or result
    if f.stage ~= 'closing' then f.stage, f.at = 'closing', now() end
    local list, whole = hatches(f)
    local called_off = undig(f)
    local opened = broken_in(f)
    if opened and not whole then f.lost_hatch = true end
    local on = #list > 0 and on_steps(f)
    local under = on and called_off and not opened and on
    if under then                                             -- (rock below him: nobody is shut under the hatch for nothing)
        open_outer(f)
        if f.locked_inner then open_inner(p, f) end
        f.wait = called(under) .. ' is still on the stair, nothing is opened below: let up first'
        return false
    end
    -- (0.118) one hatch destroyed, somebody still on the stair: he comes up past the other one, the door shut, if nothing is near
    -- (0.119: above the hatch that is left he is in the lock already: it was opened again for nobody)
    if on and f.lost_hatch then on = on_steps(f, list[1].at_z) end
    if on and f.lost_hatch and now() - f.at < DAY // 2 then
        local _, dn = nearest(f.cells)
        local _, tight = guard_inner(p, f)
        if tight and not (dn and dn <= SHUT_ANYWAY) and not breaker(f.cells, SHUT_NEAR) then
            open_outer(f)
            f.wait = 'a hatch is gone: ' .. called(on) .. ' is let up past the other one first'
            return false
        end
    end
    -- (0.119) somebody on the lower hatch's step keeps it from closing: let up past the upper one, the door shut; never left between them
    local mid = opened and whole and now() - f.at < DAY and between(f)
    local low = mid and hatch_on(f.deep)
    if low and not low.locked then W().lock(low); low = hatch_on(f.deep) end
    if low and not firm(low) then
        local top = hatch_on(f.shut_by)
        local _, dn = nearest(f.cells)
        local _, tight = guard_inner(p, f)
        if tight and not (dn and dn <= SHUT_ANYWAY) and not breaker(f.cells, SHUT_NEAR) then
            if top.locked then W().unlock(top) end
        elseif not top.locked then W().lock(top) end
        f.wait = called(mid) .. ' stands on the lower hatch: let up past the upper one first'
        return false
    end
    -- one of the two barriers stays shut: without the outer one the inner is not opened again, however quiet the cavern is
    if not shut_outer(f) and (opened or not called_off) and shape(f.plug) ~= 'WALL' then
        f.wait = 'the hatches over the stair are gone or will not shut: the well\'s own door stays locked'
        guard_inner(p, f)
        if opened and not f.damaged then                      -- (0.118) guarded from here on; another well's rescue may begin
            f.damaged, f.released = true, true
            hold({}, f.lost, false)
        end
        return false
    end
    f.wait = nil
    local tiles = lock_tiles(p, f.plug)
    -- something of theirs inside the lock itself: neither opens
    local d, dd = nearest(tiles)
    -- (0.118) in it, or on the hatch's own tile: one just under the locked hatch is a tile from the corridor and outside
    if #list > 0 and f.cells and f.cells[1] then
        local on_hatch, hd = nearest({f.cells[1]})
        if hd == 0 then d, dd = on_hatch, 0 end
    end
    if opened and dd and dd <= 0 then f.wait = d .. ' is inside the lock'; guard_inner(p, f); return false end
    local inside, i = nil, inner(p)
    local home = set_of(tiles)
    -- (0.119) the upper hatch gone: whoever stands on its step, above the one that is left, is in the lock too
    if f.lost_hatch and list[1] then for _, c in ipairs(f.cells) do if c.z > list[1].at_z then home[k(c)] = true end end end
    for _, c in ipairs(W().keepers()) do if home[k(c)] then inside = c end end
    -- (0.118) a hatch was destroyed and the lock is empty: its door shut too while the one that did it may be near
    if f.lost_hatch and not inside and now() - f.at < GUARD_MAX and shape(f.plug) ~= 'WALL' then
        local near = dd and dd <= CLEAR_NEAR and d or breaker(f.cells, BREAKER_NEAR)
        if near then
            f.wait = near .. ' is about and a hatch is gone: the empty lock stays shut at both ends'
            guard_inner(p, f)
            return false
        end
    end
    if i and i.locked and (f.locked_inner or inside) and not open_inner(p, f) and inside then
        f.wait = 'the well\'s own door is held locked by another rule: ' .. called(inside) .. ' waits in the lock'      -- (asked again each beat)
        return false
    end
    if not f.released then hold(tiles, f.lost, false); f.released = true end
    if f.lost_hatch and inside and now() - f.at < LET_OUT then
        f.wait = 'a hatch is gone: the other one is shut, the door open for ' .. called(inside)
        return false
    end
    p.rescue_far_last = {result = f.result, tick = now(), days = (now() - f.since) // DAY, lost = #f.lost}
    p.rescue_far = nil
    say(('cavern well %d: the way up for the lost is shut again: %s'):format(p.id, p.rescue_far_last.result), p)
    return true
end

-- one look at the running rescue
function look(p, f)
    local t = now()
    if halted() then return close(p, f, 'the AI is halted') end
    if not on() then return close(p, f, 'switched off') end
    if f.stage == 'closing' then return close(p, f, f.result) end
    local cits = W().keepers()
    local at, living = {}, {}
    for _, c in ipairs(cits) do at[c.id] = c end
    for _, id in ipairs(f.lost) do if at[id] then living[#living + 1] = at[id] end end
    if #living == 0 then return close(p, f, 'nobody left to fetch') end
    f.wait = nil
    if f.stage == 'dig' then
        if t - f.at > DIG_MAX then return close(p, f, 'the stair was not dug in time') end
        if shape(f.plug) == 'WALL' or shape(f.plug) == nil or not all_dug(f.blind) then return false end
        local top = f.blind[1]
        local low = f.blind[2]
        if not low then return close(p, f, 'a stair begun before there were two hatches') end      -- (0.119) an old save's
        for _, c in ipairs({low, top}) do
            local ok, st = pcall(B().quickfort_apply, 'build', {{x = 0, y = 0, text = 'H'}}, c.z, c.x, c.y)
            if not ok or B().stat(st, 'build_designated') ~= 1 then return close(p, f, 'the game would place no hatch over the stair') end
        end
        f.stage, f.at, f.shut_by, f.deep = 'hatch', t, {x = top.x, y = top.y, z = top.z}, {x = low.x, y = low.y, z = low.z}
        return true
    end
    local _, whole = hatches(f)
    if f.stage == 'hatch' then
        if t - f.at > DIG_MAX then return close(p, f, 'the hatches were not built in time') end
        if not whole then return false end
        local b = beast_about(f.foot) or breaker({f.foot, f.blind[1]}, BREAKER_NEAR)
        local d, dd = nearest({f.foot, f.blind[1]})
        if b or dd and dd <= CLEAR_NEAR then f.wait = (b or d) .. ': not opened'; return true end
        -- both are seen to shut before anything is dug below them
        shut_outer(f)
        for _, h in ipairs((hatches(f))) do
            if not firm(h) then f.wait = 'the hatch over the stair does not shut: nothing is dug below it'; return true end
        end
        -- the last of the digging is ordered only now, both barriers standing; the stair goes on the books the seal and the wall read
        f.ordered = 'lead'                                    -- (the first of them alone: it brings the miner in)
        if order({f.rest[1]}) then return close(p, f, 'the game would not dig the last steps') end
        if type(p.rescue) == 'table' and type(p.rescue.cells) == 'table' then
            p.rescue_old = type(p.rescue_old) == 'table' and p.rescue_old or {}
            table.insert(p.rescue_old, {cells = p.rescue.cells, hatch = p.rescue.hatch, deep = p.rescue.deep, plug = p.rescue.plug})
        end
        p.rescue = {cells = f.cells, plug = f.plug, x = f.from.x, y = f.from.y, z = f.from.z, tick = t, tries = 1, hatch = f.shut_by, deep = f.deep, far = true}
        open_outer(f)                                         -- for the miner: there is nothing but rock below it yet
        f.stage, f.at = 'break', t
        return true
    end
    -- from here on the cavern may be open below the outer hatches
    if not whole then return close(p, f, 'a hatch over the stair is gone') end
    local on_stair, steps = nil, set_of(f.cells)
    for _, c in ipairs(cits) do if steps[k(c)] then on_stair = c end end
    local broken = broken_in(f)
    local d, dd = nearest(f.cells)
    local b = beast_about(f.foot)
    b = b or breaker(f.cells, on_stair and SHUT_NEAR or BREAKER_NEAR)
    local far = outer_locked(f) and (on_stair and SHUT_NEAR or CLEAR_NEAR) or on_stair and SHUT_ANYWAY or SHUT_NEAR      -- (shut at one, open at a farther one)
    local shut = b ~= nil or dd ~= nil and dd <= far
    local function wait_for_door()                            -- (locked, but somebody or something stands in it)
        shut_outer(f)
        f.wait = 'the well\'s own door is locked but does not close, something is in it: the hatch is shut'
        return true
    end
    if f.stage == 'break' then
        local inside, in_it = on_stair ~= nil, false
        local home, rest = set_of(lock_tiles(p, f.plug)), set_of(f.rest)
        for _, c in ipairs(cits) do in_it = in_it or home[k(c)] == true end
        for _, c in ipairs(cits) do                           -- the miner is let up with the others, and whoever else went in
            if steps[k(c)] or k(c) == k(f.plug) or home[k(c)] and digs_at(c, rest) then
                inside = true
                local known = false
                for _, id in ipairs(f.lost) do known = known or id == c.id end
                if not known then f.lost[#f.lost + 1] = c.id end
            end
        end
        local good, tight = true, true
        if inside or broken then
            f.idle = nil
            good, tight = guard_inner(p, f)
            if not good then
                shut_outer(f)
                return close(p, f, 'the well\'s own door will not lock')
            end
            f.shut_since = f.shut_since or t
            if tight and f.ordered ~= 'all' then              -- the door shut behind him: only now the steps that open the cavern
                f.ordered = 'all'
                if order({table.unpack(f.rest, 2)}) then return close(p, f, 'the game would not dig the last steps') end
            end
        elseif f.locked_inner or f.held then                  -- he went back up without having opened anything
            -- (0.118) not with the steps that open the cavern still ordered: he goes on with them behind the locked door, or they are
            -- called off before it opens
            f.idle = f.idle or t
            local go = f.ordered ~= 'all'
            if not go and in_it and t - f.idle < IDLE_MAX then
                f.wait = 'the miner is off the stair: the door waits for him to go on'
            elseif not go and undig(f) then
                if shape(f.rest[1]) ~= 'WALL' then return close(p, f, 'the miner left before the last steps') end
                f.ordered, go = 'lead', true
                if order({f.rest[1]}) then return close(p, f, 'the game would not dig the last steps') end
            elseif not go then
                f.wait = 'the last steps could not be called off: the well\'s own door stays locked'
            end
            if go and open_inner(p, f) then f.shut_since, f.idle = nil, nil end
        end
        if not tight then wait_for_door()
        elseif shut then
            shut_outer(f)
            f.wait = tostring(b or d) .. ' is about: the hatch is shut'
        else open_outer(f) end
        if t - f.at > BREAK_MAX or f.shut_since and t - f.shut_since > OPEN_MAX then return close(p, f, 'the last steps were not dug in time') end
        if tight and broken and all_dug(f.rest) then
            f.stage, f.at = 'open', t
            hold(lock_tiles(p, f.plug), f.lost, true)
        end
        return true
    end
    -- open
    local good, tight = guard_inner(p, f)
    if not good then
        shut_outer(f)
        return close(p, f, 'the well\'s own door will not lock')
    end
    local up, home, fort = 0, set_of(lock_tiles(p, f.plug)), nil
    for _, c in ipairs(living) do
        -- up: in the lock, or on the fort's own ground (0.118: an old tunnel or a ledge down there is no home, joined to the stair or not)
        local yes = home[k(c)] == true
        if not yes and not steps[k(c)] then
            local ti = B().tile_info(c.x, c.y, c.z)
            if ti and not ti.feature then
                if fort == nil then fort = fort_group() or false end
                yes = fort and B().walk_group(c.x, c.y, c.z) == fort
            end
        end
        if yes then up = up + 1 end
    end
    if up == #living and not on_stair then return close(p, f, ('%d up'):format(up)) end
    if t - f.at > OPEN_MAX and not (on_stair and t - f.at < OPEN_MAX + DAY // 2 and not (dd and dd <= SHUT_ANYWAY)) then
        return close(p, f, ('%d of %d came up in time'):format(up, #living))
    end
    if not tight then return wait_for_door() end
    if shut then
        shut_outer(f)
        f.wait = tostring(b or d) .. ' is about: the hatch is shut'
    else open_outer(f) end
    return true
end

function beat()
    local Bm = B()
    local kept = type(Bm.watch_projects) == 'function' and type(Bm.watch_projects_save) == 'function'
    local data = kept and Bm.watch_projects(STATE) or Bm.load_projects()       -- (decoded again only once anybody saved them)
    local list = all_active(data)
    if #list == 0 then return false end
    local changed, fast, bad = false, false, nil
    for _, p in ipairs(list) do
        local f = p.rescue_far
        local function mark()
            local out = {tostring(p.rescue_far ~= nil), #(f.lost or {})}
            for _, n in ipairs({'stage', 'wait', 'at', 'locked_inner', 'held', 'ordered', 'shut_since', 'idle', 'damaged', 'released', 'lost_hatch'}) do
                out[#out + 1] = tostring(f[n])
            end
            return table.concat(out, '|')
        end
        local was = mark()
        local ok, err = pcall(look, p, f)                     -- (one that fails keeps no other from its look)
        if not ok then bad = bad or err end
        changed = changed or mark() ~= was
        fast = fast or active(p) and not f.damaged and (f.stage == 'break' or f.stage == 'open' or f.stage == 'closing')
    end
    if changed or STATE.unsaved then
        if kept then Bm.watch_projects_save(STATE, data) else Bm.save_projects(data, true) end
    end
    if bad then error(bad, 0) end
    return #all_active(data) > 0, fast
end

local function tick()
    STATE.timer = nil
    local ok, more, fast = (dfhack.ai_watched or pcall)(function() return beat() end, 'far_rescue')
    if not ok then STATE.error = tostring(more):sub(1, 160) else STATE.error = nil end
    if not ok or more then STATE.timer = dfhack.timeout((not ok or fast) and BREAK_BEAT or BEAT, 'ticks', tick) end
end

-- the timer runs while a rescue does (ai-well-safety's watcher asks on every beat: after a load it starts it again)
function ensure(data)
    if STATE.timer then
        local ok, alive = pcall(function() return dfhack.timeout_active(STATE.timer) end)
        if not ok or alive then return false end
    end
    if data and #all_active(data) == 0 then return false end
    STATE.timer = dfhack.timeout(BREAK_BEAT, 'ticks', tick)
    return true
end

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-far-rescue'] = function(sc) if sc == SC_MAP_UNLOADED then STATE = {timer = nil} end end
end

function report(data)
    data = data or B().load_projects()
    local p, f = current(data)
    local list = all_active(data)
    if not p and list[1] then p, f = list[1], list[1].rescue_far end
    if not p then
        for _, q in ipairs(data.list or {}) do
            if type(q.rescue_far_last) == 'table' then
                local l = q.rescue_far_last
                return {project_id = q.id, stage = 'over', result = l.result, tick = l.tick, days = l.days, both = false}
            end
        end
        return nil
    end
    local both, damaged = false, {}
    for _, q in ipairs(list) do
        local g = q.rescue_far
        local held = firm((inner(q)))
        for _, h in ipairs((hatches(g))) do held = held or firm(h) end
        if not held and g.stage ~= 'dig' and g.stage ~= 'hatch' and broken_in(g) then both = true end
        if g.damaged then
            local n, own = 0, set_of(lock_tiles(q, g.plug))
            for _, c in ipairs(W().keepers()) do if own[k(c)] then n = n + 1 end end
            damaged[#damaged + 1] = {project_id = q.id, inside = n}
        end
    end
    local i, n = inner(p), #hatches(f)
    return {project_id = p.id, stage = f.damaged and 'damaged' or f.stage, since = f.since, lost = #f.lost, wait = f.wait, error = STATE.error,
            inner = i and (i.locked and 'locked' or 'open') or 'none', outer = n > 0 and (outer_locked(f) and 'locked' or 'open') or 'none',
            hatches = n, both = both, damaged = #damaged > 0 and damaged or nil}
end
