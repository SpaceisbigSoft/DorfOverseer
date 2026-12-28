-- (0.111 5.8) Is a great beast below parted by rock from the cavern the AI's way leads to?
--
-- 25 Dec, fort B: Alu, a forgotten beast, sits in Cavern2 and never leaves. For 1,016 days it kept every way into
-- Cavern1 shut, the AI's own finished to its last tile among them. DF's cavern layers lie levels apart, most
-- often with whole levels of rock between them; nothing digs through rock, a flier or a building destroyer neither. So
-- the levels between the two layers are read, the whole map across, hidden tiles too:
--   * one step down from level to level anywhere where nothing can pass: apart, whatever else is there;
--   * else what is open on those levels is followed from the upper layer down: nothing comes through: apart;
--   * a passage, a tile that can't be read, layers that touch, too much to follow: NOT apart (as before 0.111).
-- What the fort dug between them counts as open, doors and hatches too: a beast breaks those. Constructed
-- walls and floors hold (no creature of DF's takes a construction down).
--
-- A beast apart from the way's cavern neither holds the way shut nor has its door locked and its drawbridge
-- raised. It stays shut out of everything else: the seal's other doors are not touched. Read in slices by the way's
-- report, anew each DAY; what a beast is in is read at every look, never kept.
--
--   on()                    the switch (caverns_apart_on, sent as `apart`)
--   between(upper, lower)   pure: {apart = bool, why, level, steps} of two layers {z_top, z_bottom}
--   advance(d, max_s)       a slice of the work for the way's record d
--   beast(b, d)             true: this beast {x, y, z} is in a layer proven apart from the way's
--   free(d)                 true: a great beast is about, and every one is apart from the way's cavern
--   spares(x, y, z)         true: a door or hatch of the way itself, and free: the seal leaves it to the way's rules
--   frees(p)                (0.112) true: as free, for the cavern the tile p lies in
--   lets(x, y, z)           (0.112) true: a cavern well's door or rescue hatch with somebody of ours beyond it, or held for
--                           the builders of the walls at its foot, and frees: the seal leaves it open to them
--   release(id)             (0.112) such a door off the seal's record and unlocked
--   unlock_door(d)          the way's door (and hatch) taken off the seal's record, the door unlocked, when free(d)
--   report(d)               {free, ids, layers = {[name] = {apart, why}}} for the cavern_way section
--@ module = true

DAY = 1200
SLICE_S = 0.03
FOLLOW_MAX = 30000        -- open tiles followed between two layers: more counts as joined
OLD = 3 * DAY             -- an answer this old is none
WORK = WORK or nil        -- {key, pairs = {["Cavern1|Cavern2"] = answer}, run}
-- a tile of these shapes has a floor nothing sinks through; any other shape that is no wall is open below
local FLOORED = {FLOOR = true, BOULDER = true, PEBBLES = true, STAIR_UP = true, RAMP = true, SAPLING = true, SHRUB = true,
                 FORTIFICATION = true, BROOK_BED = true}

local function U() return reqscript('ai-util') end
local function CW() return reqscript('ai-cavern-way') end
local function now() return U().abs_tick() end

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-cavern-apart'] = function(sc) if sc == SC_MAP_UNLOADED then WORK = nil end end
end

function on()
    local ok, v = pcall(function() return reqscript('ai-cavern-ways').switch('apart') end)
    return ok and v ~= false
end

-- == The game (tests replace GAME's functions) ==

GAME = GAME or {}
GAME.layers = GAME.layers or function() return reqscript('ai-bridge').get_layers() end
GAME.layer_at = GAME.layer_at or function(p)
    return reqscript('ai-bridge').REPORT_PART_LOCALS.layer_at({x = p.x, y = p.y, z = p.z}, GAME.layers())
end
GAME.size = GAME.size or function() return df.global.world.map.x_count_block, df.global.world.map.y_count_block end
GAME.beasts = GAME.beasts or function() return reqscript('ai-lure').great_beasts() end
-- a block's 16 x 16 shapes as f(x, y) -> shape (0-15), or nil when the block can't be read
GAME.block = GAME.block or function(bx, by, z)
    local b = dfhack.maps.getTileBlock(bx * 16, by * 16, z)
    if not b then return nil end
    local tts, names = b.tiletype, {}
    return function(x, y)
        local tt = tts[x][y]
        local s = names[tt]
        if s == nil then s = df.tiletype_shape[df.tiletype.attrs[tt].shape] or false; names[tt] = s end
        return s
    end
end

-- == The levels between ==

local function start(upper, lower)
    local top, low = tonumber(upper.z_bottom), tonumber(lower.z_top)
    if not top or not low then return {done = true, apart = false, why = 'the layers\' levels are not known'} end
    if top - low < 2 then return {done = true, apart = false, why = 'the layers touch'} end
    local nx, ny = GAME.size()
    return {top = top, low = low, z = top, bx = 0, by = 0, nx = nx, ny = ny, open = {}, steps = 0, all = {}}
end

-- Blocks until `stop()`; r.done once told.
local function walk(r, stop)
    while not r.done do
        -- the step from level z to z - 1: where something could go down
        local a, b = GAME.block(r.bx, r.by, r.z), GAME.block(r.bx, r.by, r.z - 1)
        if not a or not b then
            r.unread = (r.unread or 0) + 1
        else
            for x = 0, 15 do
                for y = 0, 15 do
                    local s = a(x, y)
                    if s ~= 'WALL' then
                        if not s then r.unread = (r.unread or 0) + 1 end
                        if not FLOORED[s or ''] and b(x, y) ~= 'WALL' then
                            r.steps = r.steps + 1
                            if #r.all < FOLLOW_MAX then r.all[#r.all + 1] = {r.bx * 16 + x, r.by * 16 + y, r.z} end
                        end
                    end
                end
            end
        end
        r.bx = r.bx + 1
        if r.bx >= r.nx then r.bx, r.by = 0, r.by + 1 end
        if r.by >= r.ny then
            if r.steps == 0 and not r.unread then
                r.done, r.apart, r.level = true, true, r.z
                r.why = ('no opening leads down from level %d'):format(r.z)
                return
            end
            r.seen_unread = r.seen_unread or r.unread
            r.levels = r.levels or {}
            r.levels[r.z] = r.steps
            r.by, r.steps, r.unread, r.z = 0, 0, nil, r.z - 1
            if r.z <= r.low then break end
        end
        if stop() then return end
    end
end

-- No level is shut by itself: is what is open on them one way through? Followed from the upper layer's lowest level.
local function follow(r)
    if r.seen_unread then r.apart, r.why = false, ('%d tile(s) or blocks between them could not be read'):format(r.seen_unread); return end
    if #r.all >= FOLLOW_MAX then r.apart, r.why = false, 'too much is open between them to follow'; return end
    local down, memo, seen, queue, head = {}, {}, {}, {}, 1
    local function k(x, y, z) return (z * 4096 + y) * 4096 + x end
    for _, p in ipairs(r.all) do down[k(p[1], p[2], p[3])] = true end
    local W, H = r.nx * 16, r.ny * 16
    local function wall(x, y, z)
        if x < 0 or y < 0 or x >= W or y >= H then return true end
        local bk = k(x // 16, y // 16, z)
        local b = memo[bk]
        if b == nil then b = GAME.block(x // 16, y // 16, z) or false; memo[bk] = b end
        return b ~= false and b(x % 16, y % 16) == 'WALL'
    end
    local function add(x, y, z)
        local n = k(x, y, z)
        if not seen[n] and not wall(x, y, z) then seen[n] = true; queue[#queue + 1] = {x, y, z} end
    end
    -- (from the first level that is all between them; every hole into it from above is a start)
    for _, p in ipairs(r.all) do if p[3] == r.top then add(p[1], p[2], r.top - 1) end end
    while queue[head] do
        local q = queue[head]
        head = head + 1
        if q[3] <= r.low then
            r.apart, r.why = false, ('a passage leads through (x%d y%d z%d)'):format(q[1], q[2], q[3])
            return
        end
        if head > FOLLOW_MAX then r.apart, r.why = false, 'too much is open between them to follow'; return end
        for dy = -1, 1 do for dx = -1, 1 do if dx ~= 0 or dy ~= 0 then add(q[1] + dx, q[2] + dy, q[3]) end end end
        if down[k(q[1], q[2], q[3])] then add(q[1], q[2], q[3] - 1) end
        if q[3] + 1 < r.top and down[k(q[1], q[2], q[3] + 1)] then add(q[1], q[2], q[3] + 1) end
    end
    r.apart, r.why = true, 'what is open between them leads nowhere'
end

function between(upper, lower)
    local r = start(upper, lower)
    if not r.done then
        walk(r, function() return false end)
        if not r.done then follow(r) end
    end
    return {apart = r.apart == true, why = r.why, level = r.level, steps = r.levels}
end

-- == Which layers, and which beasts ==

local function caverns()
    local out = {}
    for _, l in ipairs(GAME.layers().list) do
        if l.z_top and l.z_bottom and tostring(l.name):match('^Cavern') then out[#out + 1] = l end
    end
    table.sort(out, function(a, b) return a.z_top > b.z_top end)
    return out
end

local function key_of(l) return ('%s,%d,%d'):format(l.name, l.z_top, l.z_bottom) end

-- The next pair of neighbours whose answer is missing or a day old: advanced for max_s. true: nothing left to do.
function advance(d, max_s)
    if not on() or type(d) ~= 'table' or type(d.plan) ~= 'table' then return true end
    local ok, all = pcall(function()
        local t, t0 = now(), os.clock()
        local function stop() return os.clock() - t0 >= (max_s or SLICE_S) end
        WORK = WORK or {pairs = {}}
        local l = caverns()
        for i = 1, #l - 1 do
            local key = key_of(l[i]) .. '|' .. key_of(l[i + 1])
            local a = WORK.pairs[key]
            if not a or t < a.at or t - a.at >= DAY then
                if not WORK.run or WORK.run.key ~= key or t < WORK.run.at or t - WORK.run.at >= 2 * DAY then
                    WORK.run = {key = key, at = t, r = start(l[i], l[i + 1])}
                end
                local r = WORK.run.r
                if not r.done then walk(r, stop) end
                if not r.done and r.z > r.low then return false end
                if not r.done then follow(r) end
                WORK.pairs[key] = {at = WORK.run.at, apart = r.apart == true, why = r.why}
                WORK.run = nil
                if stop() then return false end
            end
        end
        return true
    end)
    WORK = WORK or {pairs = {}}
    WORK.error = not ok and tostring(all):sub(1, 140) or nil
    return ok and all
end

-- Every layer proven apart from the way's: {[name] = why}; and what is said of the others
function layers_apart(d)
    local out, said = {}, {}
    if not WORK or not on() then return out, said end
    local l, home, t = caverns(), nil, now()
    for i, c in ipairs(l) do if c.name == d.layer then home = i end end
    if not home then return out, said end
    for _, dir in ipairs({1, -1}) do
        local apart, i = nil, home
        while l[i + dir] do
            local a, b = l[math.min(i, i + dir)], l[math.max(i, i + dir)]
            local v = WORK.pairs[key_of(a) .. '|' .. key_of(b)]
            if v and (t < v.at or t - v.at > OLD) then v = nil end
            apart = apart or (v and v.apart and v.why) or nil        -- (one shut step parts it from all beyond)
            i = i + dir
            if apart then out[l[i].name] = apart end
            said[l[i].name] = {apart = apart ~= nil, why = apart or (v and v.why) or 'not read yet'}
        end
    end
    return out, said
end

function beast(b, d)
    if not on() or type(b) ~= 'table' then return false end
    local ok, v = pcall(function() return layers_apart(d)[GAME.layer_at(b) or ''] ~= nil end)
    return ok and v == true
end

-- The great beasts that count: loose, and in a cavern or a forgotten beast anywhere (as the seal's own list). ids, others
local function sorted_beasts(d)
    local ids, others = {}, 0
    for _, b in ipairs(GAME.beasts()) do
        if not b.caged and (b.cavern or b.kind == 'forgotten beast') then
            if beast(b, d) then ids[#ids + 1] = b.id else others = others + 1 end
        end
    end
    return ids, others
end

function free(d)
    if not on() or type(d) ~= 'table' or not d.layer then return false end
    local ok, v = pcall(function()
        local ids, others = sorted_beasts(d)
        return #ids > 0 and others == 0
    end)
    return ok and v == true
end

-- data: the projects, read already by a caller who asks of many doors (0.118; read only)
function spares(x, y, z, data)
    local d = U().site_get(CW().SITE_KEY, {})
    local p = type(d) == 'table' and d.plan
    if not x then return false end
    if type(p) ~= 'table' then return lets(x, y, z, data) end
    local ours = p.top.x == x and p.top.y == y and p.top.z == z
    for _, c in ipairs(ours and {} or p.tunnel) do if c.x == x and c.y == y and c.z == z then ours = true end end
    if not ours then return lets(x, y, z, data) end
    return free(d)
end

function frees(p)
    if not on() then return false end
    local ok, name = pcall(function() return GAME.layer_at(p) end)
    return ok and tostring(name):match('^Cavern') ~= nil and free({layer = name})
end

-- (0.112, B 257) Alu in Cavern2 kept Cavern1 sealed. A new well's stair hatch was locked on a dwarf and a child for days: he
-- came out by the shaft into Cavern1, the rescue stair dug for him was never walled at its foot (Alu again), and half a
-- year later a forgotten beast of Cavern1 came up it: 33 dead.
function lets(x, y, z, data)
    if not on() then return false end
    local ok, v = pcall(function()
        local WS, F = reqscript('ai-well-safety'), reqscript('ai-cavern-feet')
        data = data or WS.builder().load_projects()
        for _, o in ipairs(WS.fort_doors(data)) do
            if o.x == x and o.y == y and o.z == z then
                if not (o.rescue and F.holding_open(o.project_id)) and not WS.door_blocked(o, nil, data) then return false end
                for _, p in ipairs(data.list or {}) do
                    if p.id == o.project_id then
                        local g = WS.geom(p)
                        return frees({x = g.x, y = g.y, z = g.hz - 1})
                    end
                end
            end
        end
    end)
    return ok and v == true
end

function release(id, dry_run)
    local T = reqscript('ai-threats')
    local td, hit = T.load_state(), false
    for _, rec in pairs(td.sealed or {}) do
        for i = #(type(rec) == 'table' and type(rec.ids) == 'table' and rec.ids or {}), 1, -1 do
            if tonumber(rec.ids[i]) == id then hit = true; if not dry_run then table.remove(rec.ids, i) end end
        end
    end
    if not hit or dry_run then return hit end
    U().site_put(T.STATE_KEY, td)
    pcall(function() T.hold_seal_doors(td) end)       -- (the guard's list without it: it would refuse the unlock)
    local b = df.building.find(id)
    if b then U().lock_door(b, false, 'seal') end
    return true
end

-- A door the seal locked before its beast was known to be apart (or by a version before 0.111)
function unlock_door(d, dry_run)
    if not d.door_id or not free(d) then return false end
    local p = d.plan.door                             -- (a lure's pocket behind it: the lure's)
    if (reqscript('ai-lure').load_state().lures or {})[('%d,%d,%d'):format(p.x, p.y, p.z)] then return false end
    local T = reqscript('ai-threats')
    local td = T.load_state()
    local hit = false
    for _, rec in pairs(td.sealed or {}) do
        if type(rec) == 'table' and type(rec.ids) == 'table' then
            for i = #rec.ids, 1, -1 do
                if tonumber(rec.ids[i]) == d.door_id then
                    hit = true
                    if not dry_run then table.remove(rec.ids, i) end
                end
            end
            local h = d.hatch_id and tostring(d.hatch_id)
            if hit and not dry_run and h and type(rec.pulled) == 'table' then rec.pulled[h] = nil end   -- (its hatch is the way's again)
        end
    end
    if not hit then return false end                  -- (a lure's, or the player's own lock)
    if dry_run then return true end
    U().site_put(T.STATE_KEY, td)
    local b = df.building.find(d.door_id)
    pcall(function() T.hold_seal_doors(td) end)       -- (the guard's list without it: it would refuse the unlock)
    U().lock_door(b, false, 'seal')
    return b ~= nil and b.door_flags.forbidden ~= true
end

function report(d)
    if not on() or type(d) ~= 'table' or not d.layer then return nil end
    advance(d, SLICE_S)
    local ok, out = pcall(function()
        local _, said = layers_apart(d)
        local ids = sorted_beasts(d)
        return {free = free(d) or nil, ids = ids, layers = said, error = WORK and WORK.error or nil}
    end)
    return ok and out or {error = tostring(out):sub(1, 140)}
end
