-- ai-far-rescue (0.115): a dwarf lost on a cavern's floor far from any well (more than ai-well-safety's RESCUE_NEAR) let up
-- through a lock of two barriers, one of them always shut. Off as shipped (caverns_far_rescue_on, sent as `far`).
--
-- He need not be fetched where he stands: whoever stands on that floor can walk to any stair that comes down on it. So the
-- stair goes down beside one of the AI's own cavern wells whose stair can reach his ground (ai-well-safety rescue_plan), however far off.
--   the inner barrier   the well's own door or stair hatch (p.fort_door), on the fort's side
--   the outer barrier   a new hatch on the rescue stair's top step, below the corridor tile that is walled afterwards (ai-stair-plug)
-- Stage by stage (p.rescue_far.stage):
--   dig      the corridor tile and the stair, down to the last step that touches rock alone: nothing is opened
--   hatch    the outer hatch built
--   break    the rest ordered; as soon as its miner is past the inner barrier (or anybody on the stair) it is locked behind him,
--            so the cavern is opened into the lock, never into the fort. Looked at every BREAK_BEAT ticks: from the inner
--            barrier to the first open step is always WALK_MIN tiles or more, a longer walk than that
--   open     the outer hatch open, the inner barrier locked; the lost are held to a burrow of the lock's own tiles
--   (end)    all up, or OPEN_MAX over, or a danger that stays: the outer hatch locked FIRST, the inner barrier opened after it;
--            with that hatch gone or not to be locked the inner barrier stays locked for good (the corridor tile walled ends it);
--            ai-stair-plug then walls the corridor tile once nobody is below
-- A danger within SHUT_NEAR of the stair shuts the outer hatch (with somebody still on the stair only within SHUT_ANYWAY), and
-- it opens again only with none within CLEAR_NEAR. Nothing is begun or opened while a great beast lives in the caverns that
-- ai-cavern-apart has not proven parted from this one, or while one can't be read (one up in the open counts too).
-- No soldier is sent and nobody is sent out onto the cavern's floor: only the stair's own miner goes to its foot.
--
--   on()                       the switch
--   start(x, y, z, dry_run)    the well_rescue action with far = true
--   beat()                     one look (its own timer while a rescue runs; ai-well-safety's watcher starts it again after a load)
--   active(p)                  this well's stair is in its hands: rescue and rescue_close keep off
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

local function current(data)
    for _, p in ipairs(data.list or {}) do if active(p) then return p, p.rescue_far end end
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
local function lock_tiles(p, plug)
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

local function any_dug(cells)
    for _, c in ipairs(cells) do
        local t = B().tile_info(c.x, c.y, c.z)             -- (ordered and still rock: not dug)
        if not t or t.shape ~= 'WALL' then return true end
    end
    return false
end

-- a step that lets the cavern in once it is dug: anything but rock on its level round it
local function opens(c, own)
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

local function outer(f)
    local t = f.shut_by
    local b = t and W().building_on(t.x, t.y, t.z) or nil
    return b and b.type == 'Hatch' and b.built and b or nil
end

-- == The plan ==

local function refuse(why, more)
    local r = {ok = false, rejected = true, error = why, far = true}
    for a, v in pairs(more or {}) do r[a] = v end
    return r
end

-- the stair beside this well to the walk group: {plug, blind, rest, foot} or nil, why
function plan_at(p, target)
    local _, st = inner(p)
    if st ~= 'built' and st ~= 'locked' then return nil, 'its well has no door or hatch of its own at the fort\'s end' end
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
    local walk = #blind + 1                             -- the corridor tile and the blind steps, then the well's own stairs
    for _, s in ipairs(p.shaft_stairs) do
        if s.z < p.fort_door.z or p.fort_door.kind == 'door' then walk = walk + 1 end
    end
    if walk < WALK_MIN then return nil, 'the lock would be too short' end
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
    local i, h = inner(p), W().building_on(r.hatch.x, r.hatch.y, r.hatch.z)
    if not theirs or not all_dug(r.cells) or not i or not h or h.type ~= 'Hatch' or not h.built then return nil end
    local b = beast_about(foot)
    local who, dd = nearest({from, foot, r.cells[1]})
    if b or dd and dd <= CLEAR_NEAR then return refuse((b or who) .. ' is about: the way up stays shut', {waiting = true, danger = b or who}) end
    if not dry_run and not h.locked then W().lock(h) end
    local ok, down = pcall(function() return reqscript('ai-stair-plug').open_for(p, target, dry_run) end)
    if ok and down then down.far = true return down end
    if shape(r.plug) ~= 'FLOOR' then return refuse('the wall on their way up is not down yet', {digging = true}) end
    local out = {ok = true, far = true, again = true, project_id = p.id, lost = #lost, dry_run = dry_run or nil}
    if dry_run then return out end
    local ids = {}
    for _, c in ipairs(lost) do ids[#ids + 1] = c.id end
    p.rescue_far = {stage = 'open', since = now(), at = now(), lost = ids, plug = r.plug, blind = {r.cells[1]}, cells = r.cells,
                    rest = {table.unpack(r.cells, 2)}, foot = {x = foot.x, y = foot.y, z = foot.z}, shut_by = r.hatch, from = from}
    hold(lock_tiles(p, r.plug), ids, true)
    B().save_projects(data)
    ensure()
    return out
end

function start(x, y, z, dry_run)
    if not on() then return refuse('the far rescue is switched off (caverns_far_rescue_on)', {off = true}) end
    if not (x and y and z) then return refuse('well_rescue needs x, y, z (where the lost one stands)') end
    local data = B().load_projects()
    local busy = current(data)
    if busy then return refuse(('a way up is being made already (cavern well %d)'):format(busy.id), {digging = true}) end
    local target = B().walk_group(x, y, z)
    if not target or target == 0 then return refuse(('nobody can stand at x%d y%d z%d'):format(x, y, z), {waiting = true}) end
    local lost = {}
    for _, c in ipairs(W().keepers()) do
        local t = B().tile_info(c.x, c.y, c.z)
        if t and t.feature and B().walk_group(c.x, c.y, c.z) == target then lost[#lost + 1] = c end
    end
    if #lost == 0 then return refuse(('nobody of the fort\'s stands on the cavern ground at x%d y%d z%d now'):format(x, y, z), {waiting = true}) end
    -- the nearest well whose stair can come down on their ground
    local wells, why = {}, 'the fort has no cavern well'
    for _, p in ipairs(data.list or {}) do
        if W().is_cavern_well(p) and p.phase == 'done' then
            local g = W().geom(p)
            if z < g.hz then wells[#wells + 1] = {p = p, d = math.max(math.abs(g.x - x), math.abs(g.y - y))} end
        end
    end
    table.sort(wells, function(a, b) if a.d ~= b.d then return a.d < b.d end return a.p.id < b.p.id end)
    for _, w in ipairs(wells) do
        local again = reopen(data, w.p, target, lost, {x = x, y = y, z = z}, dry_run)
        if again then return again end
        local p, plan, no = w.p, nil, nil
        plan, no = plan_at(p, target)
        why = no or why
        if plan then
            local spots = {{x = x, y = y, z = z}, plan.foot, plan.blind[1]}
            local b = beast_about(plan.foot)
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
            order(digs)
            local ids = {}
            for _, c in ipairs(lost) do ids[#ids + 1] = c.id end
            p.rescue_far = {stage = 'dig', since = now(), at = now(), lost = ids, plug = plan.plug, blind = plan.blind, rest = plan.rest,
                            cells = plan.cells, foot = {x = plan.foot.x, y = plan.foot.y, z = plan.foot.z}, from = {x = x, y = y, z = z}}
            B().save_projects(data)
            say(('cavern well %d: a way up dug for %s, lost %d tiles off: %d steps, the last %d behind two barriers')
                :format(p.id, called(lost[1]), w.d, #plan.cells, #plan.rest), p)
            ensure()
            return out
        end
    end
    return refuse(why, {no_way = true})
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
    return i ~= nil and i.locked == true
end

-- The end: the outer hatch locked, read again, and only then the inner barrier opened. false: not yet.
local function close(p, f, result)
    f.result = f.result or result
    if f.stage ~= 'closing' then f.stage, f.at = 'closing', now() end
    local o = outer(f)
    if o and not o.locked then W().lock(o); o = outer(f) end
    local called_off = undig(f)
    local opened = any_dug(f.rest)
    -- one of the two stays shut: without the outer one the inner is not opened again, however quiet the cavern is
    if (opened or not called_off) and not (o and o.locked) and shape(f.plug) ~= 'WALL' then
        f.wait = 'the hatch over the stair is gone or will not lock: the well\'s own door stays locked'
        guard_inner(p, f)
        return false
    end
    f.wait = nil
    local tiles = lock_tiles(p, f.plug)
    -- something of theirs inside the lock itself: neither opens
    local d, dd = nearest(tiles)
    if opened and dd and dd <= 1 then f.wait = d .. ' is inside the lock'; return false end
    local i = inner(p)
    if i and i.locked and f.locked_inner then W().unlock(i) end
    hold(tiles, f.lost, false)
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
        local ok, st = pcall(B().quickfort_apply, 'build', {{x = 0, y = 0, text = 'H'}}, top.z, top.x, top.y)
        if not ok or B().stat(st, 'build_designated') ~= 1 then return close(p, f, 'the game would place no hatch over the stair') end
        f.stage, f.at, f.shut_by = 'hatch', t, {x = top.x, y = top.y, z = top.z}
        return true
    end
    local o = outer(f)
    if f.stage == 'hatch' then
        if t - f.at > DIG_MAX then return close(p, f, 'the hatch was not built in time') end
        if not o then return false end
        local b = beast_about(f.foot)
        local d, dd = nearest({f.foot, f.blind[1]})
        if b or dd and dd <= CLEAR_NEAR then f.wait = (b or d) .. ': not opened'; return true end
        -- the last of the digging is ordered only now, both barriers standing; the stair goes on the books the seal and the wall read
        f.ordered = true
        if order(f.rest) then return close(p, f, 'the game would not dig the last steps') end
        if type(p.rescue) == 'table' and type(p.rescue.cells) == 'table' then
            p.rescue_old = type(p.rescue_old) == 'table' and p.rescue_old or {}
            table.insert(p.rescue_old, {cells = p.rescue.cells, hatch = p.rescue.hatch, plug = p.rescue.plug})
        end
        p.rescue = {cells = f.cells, plug = f.plug, x = f.from.x, y = f.from.y, z = f.from.z, tick = t, tries = 1, hatch = f.shut_by, far = true}
        if o.locked then W().unlock(o) end                    -- for the miner: there is nothing but rock below it yet
        f.stage, f.at = 'break', t
        return true
    end
    -- from here on the cavern may be open below the outer hatch
    if not o then return close(p, f, 'the hatch over the stair is gone') end
    local on_stair, steps = nil, set_of(f.cells)
    for _, c in ipairs(cits) do if steps[k(c)] then on_stair = c end end
    local broken = any_dug(f.rest)
    local d, dd = nearest(f.cells)
    local b = beast_about(f.foot)
    local shut = b ~= nil or (dd ~= nil and dd <= ((on_stair and SHUT_ANYWAY) or (o.locked and CLEAR_NEAR) or SHUT_NEAR))
    if f.stage == 'break' then
        local inside = on_stair ~= nil
        local home, rest = set_of(lock_tiles(p, f.plug)), set_of(f.rest)
        for _, c in ipairs(cits) do                           -- the miner is let up with the others, and whoever else went in
            if steps[k(c)] or k(c) == k(f.plug) or home[k(c)] and digs_at(c, rest) then
                inside = true
                local known = false
                for _, id in ipairs(f.lost) do known = known or id == c.id end
                if not known then f.lost[#f.lost + 1] = c.id end
            end
        end
        if inside or broken then
            if not guard_inner(p, f) then
                W().lock(o)
                return close(p, f, 'the well\'s own door will not lock')
            end
            f.shut_since = f.shut_since or t
        elseif f.locked_inner then                            -- he went back up without having opened anything
            local i = inner(p)
            if i and i.locked then W().unlock(i) end
            f.locked_inner, f.shut_since = nil, nil
        end
        if shut then
            if not o.locked then W().lock(o) end
            f.wait = tostring(b or d) .. ' is about: the hatch is shut'
        elseif o.locked then W().unlock(o) end
        if t - f.at > BREAK_MAX or f.shut_since and t - f.shut_since > OPEN_MAX then return close(p, f, 'the last steps were not dug in time') end
        if broken and all_dug(f.rest) then
            f.stage, f.at = 'open', t
            hold(lock_tiles(p, f.plug), f.lost, true)
        end
        return true
    end
    -- open
    if not guard_inner(p, f) then
        W().lock(o)
        return close(p, f, 'the well\'s own door will not lock')
    end
    local up, home = 0, set_of(lock_tiles(p, f.plug))
    for _, c in ipairs(living) do
        local ti = B().tile_info(c.x, c.y, c.z)
        if home[k(c)] or not steps[k(c)] and not (ti and ti.feature) then up = up + 1 end
    end
    if up == #living and not on_stair then return close(p, f, ('%d up'):format(up)) end
    if t - f.at > OPEN_MAX and not (on_stair and t - f.at < OPEN_MAX + DAY // 2 and not (dd and dd <= SHUT_ANYWAY)) then
        return close(p, f, ('%d of %d came up in time'):format(up, #living))
    end
    if shut then
        if not o.locked then W().lock(o) end
        f.wait = tostring(b or d) .. ' is about: the hatch is shut'
    elseif o.locked then W().unlock(o) end
    return true
end

function beat()
    local Bm = B()
    local kept = type(Bm.watch_projects) == 'function' and type(Bm.watch_projects_save) == 'function'
    local data = kept and Bm.watch_projects(STATE) or Bm.load_projects()       -- (decoded again only once anybody saved them)
    local p, f = current(data)
    if not p then return false end
    local function mark() return table.concat({tostring(p.rescue_far ~= nil), tostring(f.stage), tostring(f.wait), tostring(f.at),
                                               tostring(f.locked_inner), tostring(f.shut_since), #f.lost}, '|') end
    local was = mark()
    look(p, f)
    if mark() ~= was or STATE.unsaved then
        if kept then Bm.watch_projects_save(STATE, data) else Bm.save_projects(data) end
    end
    return active(p), active(p) and (p.rescue_far.stage == 'break' or p.rescue_far.stage == 'open' or p.rescue_far.stage == 'closing')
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
    if data and not current(data) then return false end
    STATE.timer = dfhack.timeout(BREAK_BEAT, 'ticks', tick)
    return true
end

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-far-rescue'] = function(sc) if sc == SC_MAP_UNLOADED then STATE = {timer = nil} end end
end

function report(data)
    local p, f = current(data or B().load_projects())
    if not p then
        for _, q in ipairs((data or {}).list or {}) do
            if type(q.rescue_far_last) == 'table' then
                local l = q.rescue_far_last
                return {project_id = q.id, stage = 'over', result = l.result, tick = l.tick, days = l.days, both = false}
            end
        end
        return nil
    end
    local i, o = inner(p), outer(f)
    local broken = f.stage ~= 'dig' and f.stage ~= 'hatch' and any_dug(f.rest)
    return {project_id = p.id, stage = f.stage, since = f.since, lost = #f.lost, wait = f.wait, error = STATE.error,
            inner = i and (i.locked and 'locked' or 'open') or 'none', outer = o and (o.locked and 'locked' or 'open') or 'none',
            both = broken and not (i and i.locked) and not (o and o.locked) or false}
end
