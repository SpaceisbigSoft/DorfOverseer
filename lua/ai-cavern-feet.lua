-- (0.106 caverns, 23 Dec) The feet of the AI's own cavern stairs walled.
--
-- 5 Dec run (W1 section 4): a cavern well's RESCUE stair (ai-well-safety:
-- dug down from the well's stairs to a stranded dwarf) stayed an open way
-- in to the end of the run: C x130 y128, D x131 y131, E x128 y128 and x134
-- y131, all z137, with only a hatch at z143 over them (E's second unlocked).
-- A forgotten beast breaks hatches. So a constructed wall goes on every open
-- cavern tile beside every step of such a stair (as ai-cavern-junctions'
-- column_walls does for the cavern's own stairs). The well's shaft, its
-- gate and its water are never touched: only the rescue stair is shut in.
--
--   * its hatch is unlocked for the builders (no beast in the caverns, no
--     seal, no danger near, nobody below), OPEN_MAX ticks at most, locked
--     again by ai-well-safety's rescue_close once the walls stand;
--   * open AIR beside the stair (the well's own drop to its lake runs right
--     past it) can't be walled without closing the well: only a flier comes
--     that way, and the locked hatch over the stair faces it as the shaft's
--     hatch does (`air`). (0.113) Whether it holds from below nobody has seen
--     (ai-cavern-lids): such a stair counts shut only by a wall, or with the
--     hatch locked and its well's top step floored over (ai-stair-cut);
--   * the last gap is walled only once all the others stand and nobody is
--     in the caverns; its job is held while its builder or anyone else is on
--     the cavern side;
--   * only walls placed here (`walls` in the save) are held or taken down;
--   * a dwarf stranded beside walls of ours later: one wall taken down for
--     them (open_for, ai-well-safety rescue), built again once they are up.
--   * a hatched stair the junction search found (no well's) gets the same.
--
--   sources(data)            the stairs: {key, kind, project_id, cells, hatch, own}
--   look(src)                {tiles, todo, planned, blocked, air, dug, done, why}
--   capped(x, y, z, data)    the tile is a step of a stair no beast comes up: walled, or its hatch locked and that enough
--   locked(x, y, z, data)    ...of a stair nobody of ours walks up: walled, or its hatch built and locked
--   due(data)                the first stair with something to do, or nil and why
--   step(data, dry_run)      one step ({stage, ...} or nil)
--   watch(data)              the job holds and the time limit (each 50 ticks)
--   holding_open(pid)        its hatch must stay unlocked now (rescue_close asks)
--   open_for(p, target, dry_run)  a wall taken down for the walk group `target`
--   report(data)             rows for the reports
--@ module = true

SITE_KEY = 'ai-overseer/cavern-feet'
WALL_TEXT = 'Cw'
OPEN_MAX = 3 * 1200        -- the hatch open for the builders at most this long at a stretch
REOPEN_AFTER = 2 * 1200    -- then shut this long
REFUSED_TICKS = 1200       -- a tile the game refused: asked again after a day
DANGER_NEAR = 30           -- no start with a danger this near the foot
CLOSE_TILES = 12           -- open: shut whoever is out with a danger this near
local DIR8 = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}}
local STAIR = {STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}
-- a wall is tried on these (the game says no where it won't go)
local TAKES = {FLOOR = true, PEBBLES = true, BOULDER = true, SHRUB = true, SAPLING = true, TWIG = true}

local function U() return reqscript('ai-util') end
local function W() return reqscript('ai-well-safety') end
local function B() return W().builder() end
local function okey(x, y, z) return ('%d,%d,%d'):format(x, y, z) end
local function int(v) return math.tointeger(tonumber(v)) end
local function now() return W().now_tick() end

function load_book()
    local ok, d = pcall(function() return U().site_get(SITE_KEY, {}) end)
    d = ok and type(d) == 'table' and d or {}
    d.open = type(d.open) == 'table' and d.open or {}
    d.refused = type(d.refused) == 'table' and d.refused or {}
    d.walls = type(d.walls) == 'table' and d.walls or {}      -- "x,y,z" -> tick: placed by us
    d.held = type(d.held) == 'table' and d.held or {}         -- "x,y,z" -> job id: suspended by us
    return d
end
local function save_book(d) pcall(function() U().site_put(SITE_KEY, d) end) end

function switched_on()
    local ok, on = pcall(function() return reqscript('ai-cavern-ways').switch('feet') end)
    return not ok or on ~= false
end

-- the AI is acting (not halted, and that could be read)
function acting()
    local ok, halted = pcall(function() return reqscript('ai-status').is_halted() end)
    return ok and halted == false
end

-- == The stairs ==

-- the well's own tiles beside the stair (its shaft, its stair column): never walled
local function well_tiles(p)
    local own = {}
    local g = W().geom(p)
    for z = g.hz, g.top do own[okey(g.x, g.y, z)] = true end
    for _, s in ipairs(g.stairs) do own[okey(s.x, s.y, s.z)] = true end
    return own, {x = g.x, y = g.y, hz = g.hz}
end

local function cells_of(list)
    local out = {}
    for _, c in ipairs(type(list) == 'table' and list or {}) do
        local x, y, z = int(c.x), int(c.y), int(c.z)
        if x and y and z then out[#out + 1] = {x = x, y = y, z = z} end
    end
    return out
end

function sources(data)
    data = data or B().load_projects()
    local out, seen = {}, {}
    local function add(s)
        if #s.cells == 0 then return end
        for _, c in ipairs(s.cells) do s.own[okey(c.x, c.y, c.z)] = true; seen[okey(c.x, c.y, c.z)] = true end
        local f = s.cells[1]
        for _, c in ipairs(s.cells) do if c.z < f.z then f = c end end
        s.foot = {x = f.x, y = f.y, z = f.z}
        s.key = okey(f.x, f.y, f.z)
        out[#out + 1] = s
    end
    for _, p in ipairs(data.list or {}) do
        if W().is_cavern_well(p) then
            local own, drop = well_tiles(p)
            local lists = {}
            if type(p.rescue) == 'table' then lists[1] = {cells = p.rescue.cells, hatch = p.rescue.hatch} end
            -- (a second rescue: the first one's stair is still there)
            for _, o in ipairs(type(p.rescue_old) == 'table' and p.rescue_old or {}) do lists[#lists + 1] = o end
            for _, l in ipairs(lists) do
                local o2 = {}
                for k in pairs(own) do o2[k] = true end
                local h = type(l.hatch) == 'table' and int(l.hatch.x) and not l.hatch.fails and l.hatch or nil
                add({kind = 'well', project_id = p.id, cells = cells_of(l.cells), hatch = h, own = o2, drop = drop, p = p})
            end
        end
    end
    -- a dead-end stair up with a hatch only (ai-cavern-junctions' last pass)
    pcall(function()
        for _, st in pairs(reqscript('ai-cavern-junctions').JSTATE or {}) do
            for _, j in ipairs(st.found or {}) do
                local g = j.gate
                if j.kind == 'stair' and not j.through and type(g) == 'table' and g.build == 'hatch' and g.z >= j.z
                        and not seen[okey(j.x, j.y, j.z)] then
                    local cells = {}
                    for z = g.z, j.z - 60, -1 do
                        local t = B().tile_info(j.x, j.y, z)
                        if not (t and STAIR[t.shape or '']) then break end
                        cells[#cells + 1] = {x = j.x, y = j.y, z = z}
                    end
                    add({kind = 'junction', cells = cells, hatch = g, own = {}})
                end
            end
        end
    end)
    return out
end

-- == What stands round one ==

-- pure but for tile_info/building_on: every tile beside every step
function look(src)
    local bt, bd = B().tile_info, W().building_on
    local r = {tiles = {}, todo = {}, planned = {}, blocked = {}, air = 0, dug = true}
    local function block(x, y, z, why) r.blocked[#r.blocked + 1] = {x = x, y = y, z = z, why = why} end
    for _, c in ipairs(src.cells) do
        local s = bt(c.x, c.y, c.z)
        if not (s and STAIR[s.shape or '']) then r.dug = false end
    end
    if not r.dug then r.why = 'its stair is not dug yet'; return r end
    for _, c in ipairs(src.cells) do
        for _, d in ipairs(DIR8) do
            local x, y, z = c.x + d[1], c.y + d[2], c.z
            if not src.own[okey(x, y, z)] then
                local t = bt(x, y, z)
                if not t then
                    block(x, y, z, 'could not be read')
                elseif t.shape == 'WALL' then
                    if t.feature or t.material == 'CONSTRUCTION' then r.tiles[#r.tiles + 1] = {x = x, y = y, z = z, done = true} end
                elseif src.drop and x == src.drop.x and y == src.drop.y and z < src.drop.hz then
                    -- the well's own drop: never walled
                    if t.liquid or t.shape ~= 'EMPTY' then block(x, y, z, 'the well\'s own water or floor beside the stair')
                    else r.air = r.air + 1 end
                elseif t.feature and t.shape == 'EMPTY' and not t.liquid and not t.building then
                    r.air = r.air + 1
                elseif t.feature then
                    local b = t.building and bd(x, y, z) or nil
                    local g = {x = x, y = y, z = z}
                    if b and b.type == 'Construction' then
                        r.planned[#r.planned + 1] = g
                    elseif t.building then
                        block(x, y, z, 'a building stands there')
                    elseif t.liquid then
                        block(x, y, z, 'water beside the stair')
                    elseif TAKES[t.shape or ''] then
                        r.todo[#r.todo + 1] = g
                    else
                        block(x, y, z, 'a ' .. tostring(t.shape) .. ' takes no wall')
                    end
                    r.tiles[#r.tiles + 1] = g
                end
            end
        end
    end
    -- the foot itself: a step that goes on down into the cavern
    local f, fs = src.foot, bt(src.foot.x, src.foot.y, src.foot.z)
    if fs.shape ~= 'STAIR_UP' then
        local u = bt(f.x, f.y, f.z - 1)
        if not u or u.shape ~= 'WALL' then block(f.x, f.y, f.z - 1, 'the stair goes on down') end
    end
    r.done = #r.todo == 0 and #r.planned == 0 and #r.blocked == 0
    return r
end

-- (0.112) the wall in our own rock (ai-stair-plug); nil when it can't say
local function plug(fn, ...)
    local a = table.pack(...)
    local ok, v = pcall(function() return reqscript('ai-stair-plug')[fn](table.unpack(a, 1, a.n)) end)
    return ok and v or nil
end

-- (0.113) the well's stairs shut at their top, in the fort (ai-stair-cut)
local function cut(fn, ...)
    local a = table.pack(...)
    local ok, v = pcall(function() return reqscript('ai-stair-cut')[fn](table.unpack(a, 1, a.n)) end)
    return ok and v or nil
end

-- its hatch built and locked
local function hatch_shut(src)
    local h = src.hatch and W().building_on(src.hatch.x, src.hatch.y, src.hatch.z) or nil
    return h ~= nil and h.type == 'Hatch' and h.built == true and h.locked == true
end

-- someone below its hatch: on the stair, or in the caverns with a walk to its foot
local function left_below(src)
    local fg = B().walk_group(src.foot.x, src.foot.y, src.foot.z) or 0
    for _, c in ipairs(W().citizens() or {}) do
        for _, q in ipairs(src.cells) do
            if c.x == q.x and c.y == q.y and c.z == q.z then return true end
        end
        if fg ~= 0 and B().walk_group(c.x, c.y, c.z) == fg then
            local t = B().tile_info(c.x, c.y, c.z)
            if t and t.feature then return true end
        end
    end
    return false
end

-- (0.113) its hatch locked, and more than that: no beast can get at it from below, or our floor lies over the well's stairs above
local function lid_holds(src)
    return hatch_shut(src) and (reqscript('ai-cavern-lids').holds(src.hatch, B().tile_info) or cut('floored', src.p) == true)
end

local function step_of(x, y, z, data, shut)
    for _, src in ipairs(sources(data)) do
        for _, c in ipairs(src.cells) do
            if c.x == x and c.y == y and c.z == z then
                local s = plug('find', src.project_id, src.cells)
                return shut(src) or s ~= nil and plug('built', s) == true
            end
        end
    end
    return false
end
function capped(x, y, z, data) return step_of(x, y, z, data, lid_holds) end
function locked(x, y, z, data) return step_of(x, y, z, data, hatch_shut) end

-- == Who and what is about ==

local function cheb(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y), math.abs(a.z - b.z)) end

local function danger_near(foot, tiles)
    local ok, l = pcall(function() return W().dangers() end)
    if not ok or type(l) ~= 'table' then return 'a danger that could not be read' end
    for _, d in ipairs(l) do
        if cheb(d, foot) <= tiles then return tostring(d.name or 'a danger') end
    end
    return nil
end

-- the first citizen on a cavern tile (nil: nobody), skipping `but` ({x, y, z})
local function citizen_below(but)
    for _, c in ipairs(W().citizens() or {}) do
        if not (but and c.x == but.x and c.y == but.y and c.z == but.z) then
            local t = B().tile_info(c.x, c.y, c.z)
            if not t or t.feature then return tostring(c.name or ('unit ' .. tostring(c.id))) end
        end
    end
    return nil
end

-- someone on the stair itself?
local function on_stair(src)
    for _, c in ipairs(W().citizens() or {}) do
        for _, q in ipairs(src.cells) do if c.x == q.x and c.y == q.y and c.z == q.z then return true end end
    end
    return false
end

-- why no way into the caverns is opened now (unknown: as if one were about)
function unsafe(foot)
    -- (0.112) every great beast in another cavern, rock between (caverns_apart_on, off as shipped): the danger near alone counts
    local oka, apart = pcall(function() return reqscript('ai-cavern-apart').frees(foot) end)
    if oka and apart == true then
        local near = danger_near(foot, DANGER_NEAR)
        return near and near .. ' is near its foot' or nil
    end
    local oks, sealed = pcall(function() return next(reqscript('ai-threats').load_state().sealed or {}) ~= nil end)
    if not oks or sealed then return 'the caverns are sealed against a great beast' end
    local okb, l = pcall(function() return reqscript('ai-lure').great_beasts() end)
    if not okb or type(l) ~= 'table' then return 'the great beasts could not be read' end
    for _, b in ipairs(l) do
        if type(b) == 'table' and not b.caged and not b.dead then return tostring(b.name or 'a great beast') .. ' is about' end
    end
    local d = danger_near(foot, DANGER_NEAR)
    if d then return d .. ' is near its foot' end
    return nil
end

-- free building stone (30 is enough to know); tests replace this
function free_stones()
    if STONES_FN then return STONES_FN() end
    local n = 0
    pcall(function()
        for _, kind in ipairs({'BLOCKS', 'BOULDER'}) do
            for _, it in ipairs(df.global.world.items.other[kind]) do
                local okf, free = pcall(U().item_free, it)
                if okf and free then n = n + 1 end
                if n >= 30 then return end
            end
        end
    end)
    return n
end

-- a wall's job: {id, suspended, worker = {x, y, z} | nil, set = fn(bool)} or nil
function wall_job(x, y, z)
    if JOB_FN then return JOB_FN(x, y, z) end
    local out
    pcall(function()
        local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
        if not b or b:getType() ~= df.building_type.Construction or #b.jobs == 0 then return end
        local j = b.jobs[0]
        local w = dfhack.job.getWorker(j)
        out = {id = j.id, suspended = j.flags.suspend and true or false,
               worker = w and {x = w.pos.x, y = w.pos.y, z = w.pos.z} or nil,
               set = function(v) j.flags.suspend = v and true or false end}
    end)
    return out
end

-- its hatch open for the builders; one on the seal's record comes off it first ((0.112) only where the beasts are apart)
local function open_hatch(h, foot)
    pcall(function()
        local A = reqscript('ai-cavern-apart')
        if A.frees(foot) then A.release(h.id) end
    end)
    return W().unlock(h)
end

-- == The step ==

-- what is due for one stair: 'open' (its hatch unlocked), 'walls', or nil and why
local function due_of(src, d, t)
    local r = look(src)
    if not r.dug or r.done then return nil, r.why, r end
    -- (0.112) one with a corridor tile of its own is walled there: no mason goes down to the cavern floor
    local s = plug('find', src.project_id, src.cells)
    if s then
        r.plugged = plug('built', s) == true
        return nil, not r.plugged and 'it is walled in our own rock, at its top' or nil, r
    end
    -- (0.113) the well's stairs shut at their top, or being shut: no mason gets down, so no wall is planned and its hatch stays locked
    if src.kind == 'well' and cut('bars', src.p) then
        return nil, 'its well\'s stairs are shut at their top: no mason gets down to its foot', r
    end
    local todo = {}
    for _, g in ipairs(r.todo) do
        local at = tonumber(d.refused[okey(g.x, g.y, g.z)])
        if not (at and t - at >= 0 and t - at < REFUSED_TICKS) then todo[#todo + 1] = g end
    end
    -- all but the last gap at once; the last one alone, when the others stand and nobody is below
    local last
    if #r.todo + #r.planned > 1 and #todo == #r.todo and #r.planned == 0 then
        last = 1
        for i, g in ipairs(todo) do       -- the last one square to the foot: worked from the stair
            if g.z == src.foot.z and (g.x == src.foot.x or g.y == src.foot.y) then last = i end
        end
        table.remove(todo, last)
    elseif #r.planned > 0 then
        todo = {}
    end
    r.now = todo
    local o = d.open[src.key]
    if #todo == 0 and #r.planned == 0 and not last then
        return nil, r.blocked[1] and r.blocked[1].why or 'the game refused its walls (asked again in a day)', r
    end
    if type(o) == 'table' and o.shut and t - o.shut >= 0 and t - o.shut < REOPEN_AFTER then
        return nil, 'its hatch stays shut a while (it was open for the builders long enough)', r
    end
    local why = unsafe(src.foot)
    if why then return nil, why, r end
    local who = citizen_below()
    if who and (#todo > 0 or not (type(o) == 'table' and o.since)) then return nil, who .. ' is in the caverns: walled once they are up', r end
    if #todo > 0 and free_stones() < #todo then return nil, ('%d stones or blocks wanted for its walls'):format(#todo), r end
    if #todo > 0 then return 'walls', nil, r end
    local h = src.hatch and W().building_on(src.hatch.x, src.hatch.y, src.hatch.z) or nil
    if h and h.locked and src.kind == 'well' then return 'open', nil, r end
    return nil, 'its walls wait for their builders', r
end

function due(data)
    if not switched_on() then return nil, 'switched off' end
    local d, t = load_book(), now()
    local why
    for _, src in ipairs(sources(data)) do
        local what, w, r = due_of(src, d, t)
        if what then return {what = what, src = src, look = r} end
        why = why or w
    end
    return nil, why
end

function step(data, dry_run)
    local first = plug('step', data, dry_run)
    first = first or cut('step', data, dry_run)
    if first then return first end
    local x = due(data)
    if not x then return nil end
    local src, t = x.src, now()
    local d = load_book()
    local out = {stage = x.what, x = src.foot.x, y = src.foot.y, z = src.foot.z, project_id = src.project_id,
                 walls = #(x.look.now or {})}
    if dry_run then return out end
    local placed = 0
    for _, g in ipairs(x.look.now or {}) do
        local ok, st = pcall(B().quickfort_apply, 'build', {{x = 0, y = 0, text = WALL_TEXT}}, g.z, g.x, g.y)
        if ok and B().stat(st, 'build_designated') >= 1 then
            placed = placed + 1
            d.refused[okey(g.x, g.y, g.z)] = nil
            d.walls[okey(g.x, g.y, g.z)] = t
        else
            d.refused[okey(g.x, g.y, g.z)] = t
        end
    end
    out.placed = placed
    if placed == 0 and #x.look.planned == 0 then
        save_book(d)
        out.stage, out.error = 'refused', 'the game would place none of the walls round the stair\'s foot'
        return out
    end
    -- the builders' way down
    local o = type(d.open[src.key]) == 'table' and d.open[src.key].since and d.open[src.key] or nil
    d.open[src.key] = o or {since = t, project_id = src.project_id}
    local h = src.hatch and W().building_on(src.hatch.x, src.hatch.y, src.hatch.z) or nil
    if h and h.locked and src.kind == 'well' then out.unlocked = open_hatch(h, src.foot) and true or false end
    save_book(d)
    pcall(function() W().watch_start() end)
    return out
end

-- any stair open for its builders, or a job of ours held (the watcher goes on for it)
function active()
    if plug('active') or cut('active') then return true end
    local d = load_book()
    return next(d.open) ~= nil or next(d.held) ~= nil
end

function holding_open(pid)
    if not switched_on() then return false end
    for _, o in pairs(load_book().open) do
        if type(o) == 'table' and o.since and o.project_id == pid then return true end
    end
    return false
end

-- The stairs open for their builders: the last gap held for whoever is out,
-- the time and the dangers watched. Returns {held, resumed, shut, done}.
function watch(data)
    plug('watch', data)
    cut('watch', data)
    local d, t = load_book(), now()
    local res = {held = 0, resumed = 0, shut = 0, done = 0}
    if next(d.open) == nil and next(d.held) == nil then return res end
    local act = acting()
    local by, changed = {}, false
    for _, src in ipairs(sources(data)) do by[src.key] = src end
    for key, o in pairs(d.open) do
        local src = by[key]
        if not src then
            d.open[key], changed = nil, true
        elseif o.since then
            local r = look(src)
            if r.dug and #r.todo == 0 and #r.planned == 0 then
                -- walled: the hatch locked again (rescue_close does it too, for the newest stair)
                local h = src.hatch and W().building_on(src.hatch.x, src.hatch.y, src.hatch.z) or nil
                if h and h.built and not h.locked and src.kind == 'well' and not on_stair(src) then W().lock(h) end
                d.open[key], changed = nil, true
                res.done = res.done + 1
            else
                local gaps = #r.todo + #r.planned
                for _, g in ipairs(r.planned) do
                    local k = okey(g.x, g.y, g.z)
                    local j = d.walls[k] and wall_job(g.x, g.y, g.z) or nil
                    if j then
                        -- (its builder on the cavern side counts as well)
                        local why = gaps == 1 and citizen_below() or nil
                        if why and not j.suspended then
                            j.set(true)
                            d.held[k], changed = j.id or true, true
                            res.held = res.held + 1
                        elseif not why and act and d.held[k] and d.held[k] == (j.id or true) then
                            if j.suspended then j.set(false); res.resumed = res.resumed + 1 end
                            d.held[k], changed = nil, true
                        end
                    end
                end
                if act and switched_on() and gaps == 1 and #r.todo == 1 and not citizen_below() and not unsafe(src.foot) then
                    -- the others stand: the last gap, without waiting for the brain's next cycle
                    local g = r.todo[1]
                    local at = tonumber(d.refused[okey(g.x, g.y, g.z)])
                    if not (at and t - at >= 0 and t - at < REFUSED_TICKS) then
                        local okq, st = pcall(B().quickfort_apply, 'build', {{x = 0, y = 0, text = WALL_TEXT}}, g.z, g.x, g.y)
                        local placed = okq and B().stat(st, 'build_designated') >= 1
                        d[placed and 'walls' or 'refused'][okey(g.x, g.y, g.z)] = t
                        changed = true
                        res.placed = placed and 1 or nil
                    end
                end
                local near = danger_near(src.foot, CLOSE_TILES)
                local late = t - o.since >= OPEN_MAX and not citizen_below()
                -- (never on someone halfway up the stair; whoever is still below is let in by the
                -- branch under this one as soon as the danger is gone)
                if (near or late or t < o.since) and not on_stair(src) then
                    local h = src.hatch and W().building_on(src.hatch.x, src.hatch.y, src.hatch.z) or nil
                    if h and h.built and not h.locked and src.kind == 'well' then W().lock(h) end
                    d.open[key], changed = {shut = t, why = near or 'time'}, true
                    res.shut = res.shut + 1
                end
            end
        elseif act and switched_on() and left_below(src) and not unsafe(src.foot) then
            -- shut for a danger with a builder below, the hatch their only way back: the danger is gone
            local h = src.hatch and W().building_on(src.hatch.x, src.hatch.y, src.hatch.z) or nil
            if h and h.locked and src.kind == 'well' then open_hatch(h, src.foot) end
            d.open[key], changed = {since = t, project_id = src.project_id}, true
            res.reopened = (res.reopened or 0) + 1
        elseif left_below(src) then
            res.waiting = (res.waiting or 0) + 1          -- kept on record until they are up
        elseif t - (tonumber(o.shut) or 0) >= REOPEN_AFTER or t < (tonumber(o.shut) or 0) then
            d.open[key], changed = nil, true
        end
    end
    -- a hold whose wall stands or whose job is gone is over
    for k in pairs(d.held) do
        local x, y, z = k:match('^(-?%d+),(-?%d+),(-?%d+)$')
        local j = x and wall_job(int(x), int(y), int(z)) or nil
        if not j or (d.held[k] ~= (j.id or true)) then d.held[k], changed = nil, true end
    end
    if changed then save_book(d) end
    return res
end

-- A dwarf stranded in walk group `target`, one of our walls between them and
-- the stair: that wall taken down (and the hatch unlocked by the caller).
function open_for(p, target, dry_run)
    if not switched_on() then return nil end
    local d = load_book()
    for _, src in ipairs(sources({list = {p}})) do
        if src.kind == 'well' then
            for _, g in ipairs(look(src).tiles) do
                local t = g.done and d.walls[okey(g.x, g.y, g.z)] and B().tile_info(g.x, g.y, g.z)
                if t and t.material == 'CONSTRUCTION' then
                    for _, dd in ipairs(DIR8) do
                        if B().walk_group(g.x + dd[1], g.y + dd[2], g.z) == target then
                            if dry_run then return {ok = true, dry_run = true, unwall = g} end
                            local ok, done = pcall(function() return dfhack.constructions.designateRemove(xyz2pos(g.x, g.y, g.z)) end)
                            if ok and done then
                                local h = src.hatch and W().building_on(src.hatch.x, src.hatch.y, src.hatch.z) or nil
                                if h and h.locked then W().unlock(h) end
                                return {ok = true, unwall = {x = g.x, y = g.y, z = g.z}, project_id = p.id}
                            end
                        end
                    end
                end
            end
        end
    end
    return nil
end

function report(data)
    local d, t = load_book(), now()
    local out, seen = {}, false
    if not switched_on() then return out end
    d.locked = type(d.locked) == 'table' and d.locked or {}      -- the stairs whose hatch stood locked
    for _, src in ipairs(sources(data)) do
        local what, why, r = due_of(src, d, t)
        local o = d.open[src.key]
        local shut, lost = hatch_shut(src), nil
        local lid = r.done == true and r.air > 0 and lid_holds(src)
        if shut and not d.locked[src.key] then d.locked[src.key], seen = true, true end
        if d.locked[src.key] and src.hatch and not W().building_on(src.hatch.x, src.hatch.y, src.hatch.z) then lost = true end
        out[#out + 1] = {x = src.foot.x, y = src.foot.y, z = src.foot.z, kind = src.kind, project_id = src.project_id,
                         hatch_lost = lost,
                         closed = r.plugged == true or r.done == true and (r.air == 0 or lid), walls_left = r.plugged and 0 or #r.todo + #r.planned, blocked = r.blocked[1], air = r.air > 0 and r.air or nil,
                         due = what, why = (not r.done) and why or (r.air > 0 and not shut and 'its hatch is not locked (open air beside the stair)')
                             or (r.done and r.air > 0 and not lid and not r.plugged and 'open air beside the stair: ' .. reqscript('ai-cavern-lids').WHY) or nil,
                         open = type(o) == 'table' and o.since and true or nil}
    end
    if seen then save_book(d) end
    for _, row in ipairs(plug('report', data) or {}) do out[#out + 1] = row end
    for _, row in ipairs(cut('report', data) or {}) do out[#out + 1] = row end
    return out
end
