-- ai-defence-works (0.110): the defence's own works, built one small step at a time and each judged by the MAP,
-- not by what was asked: the refuge (5.2), the second line behind a way in (5.3), the archers' room and a bolt
-- thrower (5.4). ai-defence-plans says where they go and what they are made of; here one engine digs and builds
-- them all, and a watcher works their bridges.
--
--   step(kind, spot, opts, dry)  the next step of a work, its place looked for first (spread over several calls)
--   todo(w, L)                   pure but for the reads: {stage, wait, cells | piece}; what is missing is asked for
--                                again: a mark taken back, a bed carried off, a bridge that fell
--   feed(w)                      loads for the refuge's two piles ordered (ai-defence-audit fill)
--   look()                       the watcher: the bridges raised and lowered (NEVER SEALED IN, below)
--   report()                     the works' rows of the `defence` section
--   boxes()                      the ground the works keep (ai-builder level_areas: no other dig comes near)
--
-- Never sealed in. The refuge's bridge goes up only for a danger INSIDE the fort, with everybody who hides in it
-- or the danger close; it comes down when none is inside any more, for one of the fort's own left before it with
-- no danger near, when it is the shelter no more, and at once when a danger is in the hall itself. The second line
-- follows its way in's own gate, a live danger before it always asked for: up while the gates hold it shut or, its
-- gate gone, while a danger is near; down when that gate opens or no danger is left. Never raised with one of the
-- fort's own between the two. (0.111) One way out is always left: a line is up only while a live danger is NEAR
-- its own way in (a gate shut for one far off does not raise it), and with a danger inside the fort the way
-- farthest from all dangers is let down (kept_way). Neither bridge moves with one of the fort's own on it, beside
-- it or on his way over it (a raise takes some 100 ticks), and one whose dangers can't be read for a day comes down. A bridge up that its lever works no more, or that will not come down, is taken down
-- by hand. Switched off: let down once, then nobody's.
--@ module = true

SITE_KEY = 'ai-overseer/defence'
DAY = 1200
RETRY = 84 * DAY               -- a place looked for in vain: again after a season
REDIGS_MAX = 6                 -- its marks taken back so often: given up
TRIES_MAX = 4                  -- a piece the game would not place so often: left out (given up when it must stand)
PIECES_STEP = 6
MECHANISMS = 3                 -- a lever's one, its link's two
BEDS_AFTER = 3                 -- the refuge's step with its piles: beds and dormitory come after
BEAT, CALM_BEAT = 25, 200
NEAR_BRIDGE = 12               -- a danger so near the refuge's bridge: up, whoever is out
LET_IN = 25                    -- ...none within this: down for one left outside
LINE_NEAR, LINE_FAR = 40, 60    -- the gate of a way in gone: up for a danger within the one, down past the other
CROSS_STEPS = 14               -- (0.111) one of ours whose way leads over the bridge within so many steps: it waits
LINE_HOLD = 300                -- ...and at least so long as it was
STUCK_MAX = 20                 -- beats a bridge that should come down stays up: taken down by hand (a dwarf's work)
SWITCH_OF = {refuge = 'refuge', line = 'line', room = 'archers', bolts = 'archers', siegeway = 'siegeway'}
KINDS = {refuge = 'the refuge', line = 'the second line', room = 'the archers\' room', bolts = 'a bolt thrower'}
HAD = HAD or nil               -- the works as last read or written (the watcher's)

local KEPT = {}
local function kept(name) local m = KEPT[name]; if not m then m = reqscript(name); KEPT[name] = m end return m end
local function U() return reqscript('ai-util') end
local function B() return reqscript('ai-builder') end
local function G() return reqscript('ai-gates') end
local function P() return reqscript('ai-defence-plans') end
local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end
local function at_text(c) return (' at x%d y%d z%d'):format(c.x, c.y, c.z) end
local function spot_of(e) return ('%d,%d,%d'):format(e.x, e.y, e.z) end

-- == The game (tests replace these) ==

GAME = GAME or {}
function GAME.tick() return U().abs_tick() end
function GAME.on(kind) return reqscript('ai-defence-audit').switch(SWITCH_OF[kind]) end
function GAME.load() local d = U().site_get(SITE_KEY, {}); return type(d) == 'table' and d or {} end
function GAME.save(d) U().site_put(SITE_KEY, d, true) end
function GAME.read(x, y, z) return try(function() return kept('ai-builder').tile_info(x, y, z) end) end
function GAME.forbid(x, y, z)
    local ok, why = pcall(function() return kept('ai-util').dig_forbidden(x, y, z) end)
    if not ok then return 'the dig guard could not be asked' end
    return why
end
-- a job stands on the tile (DF clears some marks once it has made the job)
function GAME.job(c) return try(function() return B().job_tiles()[('%d,%d,%d'):format(c.x, c.y, c.z)] end) ~= nil end
function GAME.dig(cells, dry)
    local a, rel = cells[1], {}
    -- (0.114) before the quarries and storage at DF's own level: the refuge lay 28 days behind them (ai-dig-stale)
    local D = try(function() local D = reqscript('ai-dig-stale') return D.is_on() and D or nil end)
    for _, c in ipairs(cells) do table.insert(rel, {x = c.x - a.x, y = c.y - a.y, text = c.k .. (D and c.k == 'd' and D.WANTED or '')}) end
    return (B().qf_try('dig', rel, a.z, a.x, a.y, dry, 1, false))
end
-- (0.112) quickfort takes every engine for 3x3 (its build.lua, 53.17) and asked nine free tiles of a bolt thrower, which
-- stands on one: "build_unsuitable 6". It is placed as quickfort would, one tile big
function GAME.thrower(p, dry)
    local pos = xyz2pos(p.x, p.y, p.z)
    if dfhack.buildings.findAtTile(pos) then return false, 'another building stands on the tile' end
    if not dfhack.buildings.checkFreeTiles(pos, {x = 1, y = 1}) then return false, 'the tile is no free floor' end
    if dry then return true end
    require('dfhack.buildings')
    local b, why = dfhack.buildings.constructBuilding({type = df.building_type.SiegeEngine, subtype = df.siegeengine_type.BoltThrower, pos = pos})
    if not b then return false, tostring(why) end
    pcall(function()
        local bp = require('plugins.buildingplan')
        if bp.isEnabled() and bp.isPlannableBuilding(b:getType(), b:getSubtype(), -1) then bp.addPlannedBuilding(b) end
    end)
    return true
end
function GAME.build(p, dry)
    if p.text == 'it' then return GAME.thrower(p, dry) end
    local ok, run, st = B().qf_try(p.mode, {{x = 0, y = 0, text = p.text}}, p.z, p.x, p.y, dry, 1, false)
    if ok then return true end
    -- (0.111) what quickfort counted, for the reason told
    local said = {}
    if type(st) == 'table' then
        for k, v in pairs(st) do
            local n = type(v) == 'table' and tonumber(v.value) or tonumber(v)
            if n and n > 0 then table.insert(said, tostring(k) .. ' ' .. n) end
        end
        table.sort(said)
    elseif st ~= nil then said[1] = tostring(st):sub(1, 60) end
    return false, tostring(run) .. ' run' .. (#said > 0 and ': ' .. table.concat(said, ', ') or '')
end
-- what stands for a piece: {id, built, b} or nil
function GAME.look(p)
    if p.kind == 'Construction' then
        local t = GAME.read(p.x, p.y, p.z)
        if t and t.shape == 'WALL' then return {built = true} end
    end
    local list = {}
    if p.kind == 'Zone' then
        list = try(dfhack.buildings.findCivzonesAt, xyz2pos(p.x, p.y, p.z)) or {}
    elseif p.kind == 'Stockpile' then
        for _, b in ipairs(try(function() return df.global.world.buildings.other.STOCKPILE end) or {}) do
            if b.z == p.z and p.x >= b.x1 and p.x <= b.x2 and p.y >= b.y1 and p.y <= b.y2 then table.insert(list, b) end
        end
    else
        list = {try(dfhack.buildings.findAtTile, xyz2pos(p.x, p.y, p.z))}
    end
    for _, b in ipairs(list) do
        local kind = try(function() return df.building_type[b:getType()] end)
        local right = kind == p.kind or p.kind == 'Zone' and kind == 'Civzone'
        if right and p.trap then right = try(function() return df.trap_type[b.trap_type] end) == p.trap end
        if right then
            return {id = b.id, b = b, built = p.mode ~= 'build' or try(function() return b:getBuildStage() >= b:getMaxBuildStage() end) == true}
        end
    end
end
function GAME.taken(p) return try(dfhack.buildings.findAtTile, xyz2pos(p.x, p.y, p.z)) ~= nil end
function GAME.placed(p)           -- the new building named, and set right
    local r = GAME.look(p)
    if not r or not r.b then return end
    if p.name then pcall(function() r.b.name = p.name end) end
    if p.kind == 'Stockpile' then GAME.pile_set(r.b, p.n) end
    if p.kind == 'SiegeEngine' then pcall(function() reqscript('ai-siege').engine_set(r.b, p.out, p.name) end) end
end

-- a pile of the refuge: drink alone, or prepared meals alone (written and read back: a new pile's lists may still
-- be empty; asked again at each feed)
function GAME.pile_right(b, what)
    return try(function()
        local f = b.settings.food
        local function on(v) return v == true or v == 1 end
        return on(f.prepared_meals) == (what == 'meals') and #f.drink_plant > 0 and on(f.drink_plant[0]) == (what == 'drink')
            and (#f.meat == 0 or not on(f.meat[0]))
    end) == true
end
function GAME.pile_set(b, what)
    if what == 'bolts' then return end
    pcall(function()
        local f = b.settings.food
        for k in pairs(f) do
            pcall(function()
                local v = f[k]
                if type(v) == 'userdata' or type(v) == 'table' then
                    local want = what == 'drink' and (k == 'drink_plant' or k == 'drink_animal')
                    for i = 0, #v - 1 do if type(v[i]) == 'number' then v[i] = want and 1 or 0 else v[i] = want end end
                end
            end)
        end
        if type(f.prepared_meals) == 'number' then f.prepared_meals = what == 'meals' and 1 or 0 else f.prepared_meals = what == 'meals' end
    end)
    pcall(function() b.storage.max_bins = 0 end)
    pcall(function() b.storage.max_barrels = 0 end)     -- (drink comes in its own; the setting only sends for empty ones)
end

-- the units of a kind (DRINK, FOOD) lying in a pile
function GAME.stock(b, kind)
    local n = 0
    pcall(function()
        local function look(it)
            if not it.flags.forbid and df.item_type[it:getType()] == kind then n = n + it:getStackSize() end
        end
        for _, it in ipairs(dfhack.buildings.getStockpileContents(b)) do
            look(it)
            pcall(function() for _, c in ipairs(dfhack.items.getContainedItems(it)) do look(c) end end)
        end
    end)
    return n
end
-- (0.113) No links. A pile with one take-from link takes everything from its links alone, the empty barrels too (players,
-- Dec 2022), and the four links made here brought nothing in 27 days. The loads are ordered (ai-defence-audit fill); what
-- lies loose, and empty barrels, come by the game's own hauling. Links of an older version taken off: how many
function GAME.unlink(b) return reqscript('ai-pile-links').unlink_pile(b) end

function GAME.lever_spot(w)
    local starts = {}
    for _, u in ipairs(U().citizens(true)) do table.insert(starts, {x = u.pos.x, y = u.pos.y, z = u.pos.z}) end
    G().cache, G().edge_cache = {}, {}
    return G().lever_spot(G().fort_starts(starts), w.at)
end
function GAME.linked(lever, target)
    for _, l in ipairs(G().lever_links()[target] or {}) do if l == lever then return true end end
    return false
end
function GAME.linking(lever)
    return try(function()
        for _, j in ipairs(df.building.find(lever).jobs) do
            if j.job_type == df.job_type.LinkBuildingToTrigger then return true end
        end
        return false
    end) == true
end
function GAME.link(lever, target) return G().link_lever(lever, target, false) end
function GAME.mechanisms() return try(function() return G().free_mechanism_count(30) end) end

-- the ways in as last mapped: {{x, y, z, id, e}} or nil
function GAME.entrance(spot)
    local GT = G().GATES
    if not GT.scanned then return nil, 'the entrances are not mapped yet' end
    local best, bd
    local x, y, z = tostring(spot):match('^(%-?%d+),(%-?%d+),(%-?%d+)$')
    x, y, z = tonumber(x), tonumber(y), tonumber(z)
    for _, e in ipairs(GT.entrances or {}) do      -- (a wall built moves an entrance's first tile a little)
        if x and e.kind ~= 'cavern' and math.abs(e.z - z) <= 1 then
            local d = math.max(math.abs(e.x - x), math.abs(e.y - y))
            if d <= 3 and (not bd or d < bd) then best, bd = e, d end
        end
    end
    if best then return best end
    return nil, 'no such way in any more'
end

-- == The searches ==

local function group(x, y, z) return try(dfhack.maps.getWalkableGroup, xyz2pos(x, y, z)) end

-- the fort's floor deep enough, best level first: under every way in from the surface, near the beds, wide of the gates
DEEP = 4
function GAME.anchors(breath)
    local GT, home = G().GATES, reqscript('ai-defence-audit').home_group()
    if not GT.scanned or not GT.inside then return nil, 'the entrances are not mapped yet' end
    if not home then return nil, 'where the citizens can walk could not be read' end
    local low
    for _, e in ipairs(GT.entrances) do if e.kind ~= 'cavern' and (not low or e.z < low) then low = e.z end end
    if not low then return nil, 'no way in is mapped' end
    local beds, n = 0, 0
    pcall(function() for _, b in ipairs(df.global.world.buildings.other.BED) do beds, n = beds + b.z, n + 1 end end)
    local bz = n > 0 and beds / n or low - DEEP - 2
    local by = {}
    for k in pairs(GT.inside) do
        local x, y, z = kept('ai-gates').unkey(k)
        if z <= low - DEEP and (x + y) % 2 == 0 then by[z] = by[z] or {}; table.insert(by[z], {x = x, y = y, z = z}) end
    end
    local zs = {}
    for z in pairs(by) do table.insert(zs, z) end
    table.sort(zs, function(a, b) local da, db = math.abs(a - bz), math.abs(b - bz); if da ~= db then return da < db end return a < b end)
    local out = {}
    for _, z in ipairs(zs) do
        table.sort(by[z], function(a, b) if a.x ~= b.x then return a.x < b.x end return a.y < b.y end)
        for _, a in ipairs(by[z]) do
            if breath then breath() end
            local t = GAME.read(a.x, a.y, a.z)
            if t and t.shape == 'FLOOR' and not t.building and not t.liquid and not t.feature and group(a.x, a.y, a.z) == home then
                table.insert(out, a)
            end
        end
    end
    return out
end

-- searches spread over calls (ai-slices hunt): state, site, why
local function hunt(name, key, fn, check)
    local ok, S = pcall(reqscript, 'ai-slices')
    if not ok or type(S) ~= 'table' or type(S.hunt) ~= 'function' then return 'done', fn() end
    return S.hunt(name, {key = key, now = GAME.tick(), fn = fn, check = check})
end

-- where a bolt thrower fits behind an opening of this way in that stands already (ai-siege's own survey of it)
local BOLT_FLOOR = {FLOOR = true, BOULDER = true, PEBBLES = true}      -- (0.111: a ramp is walkable too, and takes no engine)
function GAME.bolt_spot(e, bad)
    local S, inside, key, memo = reqscript('ai-siege'), G().GATES.inside, G().key, {}
    if not inside then return nil end
    local function T(x, y, z)
        local k = key(x, y, z)
        if memo[k] == nil then memo[k] = S.tile(x, y, z) or false end
        return memo[k] or nil
    end
    local _, lists = S.survey(e, inside, T, {})
    local function free(x, y)
        local t = T(x, y, e.z)
        return t and BOLT_FLOOR[t.shape] and not t.outside and not t.liquid and not t.occupied and not t.designated and inside[key(x, y, e.z)] == true
    end
    local last
    return P().bolt_site(lists.posts, function(x, y)
        local t = T(x, y, e.z)
        return t and t.shape == 'FORTIFICATION'
    end, free, function(x, y) local t = T(x, y, e.z); return t and t.walk end, function(x, y)
        if bad and bad[('%d,%d,%d'):format(x, y, e.z)] then last = last or 'the game would not place it' return false end
        local ok, why = GAME.build({mode = 'build', text = 'it', x = x, y = y, z = e.z}, true)
        if not ok then last = 'the game would not place it' .. (why and ' (' .. why .. ')' or '') .. at_text({x = x, y = y, z = e.z}) end
        return ok
    end), last
end

function GAME.find(kind, w, opts)
    local Pl, shun = P(), GAME.load().shun or {}
    local function forbid(x, y, z)          -- (0.114) a place given up because no miner could dig it: not chosen again
        for _, b in ipairs(shun) do
            if z == b.z and x >= b.x1 - 1 and x <= b.x2 + 1 and y >= b.y1 - 1 and y <= b.y2 + 1 then return 'given up before' end
        end
        return GAME.forbid(x, y, z)
    end
    if kind == 'refuge' then
        if not G().GATES.scanned then return nil, nil, 'the entrances are not mapped yet' end
        local n = math.max(12, math.min(150, math.floor(tonumber(opts.n) or 40)))
        return hunt('defence-refuge', 'n' .. (n // 10) .. (#shun > 0 and '/' .. #shun or ''), function(breath)
            local a, why = GAME.anchors(breath)
            if not a then return nil, why end
            if #a == 0 then return nil, 'the fort has no floor ' .. DEEP .. ' levels under its ways in' end
            return Pl.refuge_site({read = GAME.read, forbid = forbid, anchors = a, breath = breath}, n)
        end)
    end
    local e, why = GAME.entrance(w.spot)
    if not e then return nil, nil, why end
    if kind == 'line' then
        return hunt('defence-line', w.spot, function(breath)
            local starts = {}
            for _, u in ipairs(U().citizens(true)) do table.insert(starts, {x = u.pos.x, y = u.pos.y, z = u.pos.z}) end
            local KZ = reqscript('ai-killzone')
            local M = KZ.game_map(G(), G().fort_starts(starts))
            return Pl.line_site(e, M, {KZ.walk_in(e, M)}, breath)
        end)
    elseif kind == 'room' then
        local g = e.gatehouse_bridge or e
        local GT, home = G().GATES, reqscript('ai-defence-audit').home_group()
        return hunt('defence-room', w.spot .. (#shun > 0 and '/' .. #shun or ''), function(breath)
            return Pl.room_site({read = GAME.read, forbid = forbid, breath = breath,
                                 inside = function(x, y, z) return GT.inside[G().key(x, y, z)] == true and group(x, y, z) == home end}, g)
        end)
    elseif kind == 'bolts' then
        local s, no = GAME.bolt_spot(e, GAME.load().bad)
        return 'done', s, no or 'no opening with two free floor tiles in line behind it'
    end
end

-- == The next step ==

local WALLED = {WALL = true}
local function dug(t, k)
    if k == 'd' then return not WALLED[t.shape] end
    if t.shape == 'FORTIFICATION' then return true end
    if k == 's' then return t.smoothed == true or t.shape ~= 'WALL' end
    return false
end

-- w: the work's record; L its layout. {stage = 'dig' | 'build' | 'link' | 'done', cells | pieces, wait}
function todo(w, L)
    local most = 1
    for _, l in ipairs({L.digs, L.pieces}) do for _, c in ipairs(l) do most = math.max(most, c.p) end end
    local bridge, lever
    for p = 1, most do
        local open, cells = 0, {}
        for _, c in ipairs(L.digs) do
            if c.p == p then
                local t = GAME.read(c.x, c.y, c.z)
                if not t then return {stage = 'dig', wait = 'its tiles can\'t be read'} end
                if not dug(t, c.k) then
                    open = open + 1
                    if not t.designated and not t.smoothing and not GAME.job(c) then table.insert(cells, c) end
                end
            end
        end
        if open > 0 then
            return {stage = 'dig', phase = p, open = open, cells = #cells > 0 and cells or nil,
                    wait = #cells == 0 and (open .. ' tile(s) being dug or carved') or nil}
        end
        local missing, building, first = {}, 0, nil
        for _, c in ipairs(L.pieces) do
            if c.p == p and not (w.skip and w.skip[c.n]) then
                if c.spot then local s = w.lever; c.x, c.y, c.z = s and s.x, s and s.y, s and s.z end
                local r = c.x and GAME.look(c) or nil
                if not r then table.insert(missing, c)
                elseif not r.built then building, first = building + 1, first or c
                elseif c.n == 'bridge' then bridge = r elseif c.n == 'lever' then lever = r end
                if (c.n == 'bridge' or c.n == 'lever') and not (r and r.built) then w.linked_seen = nil end   -- (lost: linked anew)
            end
        end
        if #missing > 0 then return {stage = 'build', phase = p, pieces = missing} end
        if building > 0 then return {stage = 'build', phase = p, wait = ('%s being built'):format(first.n), waits_for = first} end
        if L.lever and bridge and lever and not w.linked_seen then
            if GAME.linked(lever.id, bridge.id) then w.linked_seen = true
            elseif GAME.linking(lever.id) then return {stage = 'link', wait = 'its lever is being linked'}
            else return {stage = 'link', lever = lever.id, bridge = bridge.id} end
        end
    end
    return {stage = 'done'}
end

-- == The action ==

local function layout_of(w) return P().LAYOUTS[w.kind](w.site) end
local function id_of(kind, spot) return kind == 'refuge' and 'refuge' or kind .. ':' .. tostring(spot) end

local function load() local d = GAME.load(); d.works = d.works or {}; d.no = d.no or {}; HAD = d; return d end
local function save(d) GAME.save(d); HAD = d end
-- (0.112) a way in moves a tile when its gate changes: what was said of the ground there holds for it still
local function near_no(d, kind, spot)
    local x, y, z = tostring(spot):match('^(%-?%d+),(%-?%d+),(%-?%d+)$')
    if not x then return nil end
    for id, no in pairs(d.no) do
        local k, a, b, c = id:match('^(%a+):(%-?%d+),(%-?%d+),(%-?%d+)$')
        if k == kind and tonumber(c) == tonumber(z) and math.max(math.abs(a - x), math.abs(b - y)) <= 3 then return no end
    end
end
-- (0.112) a bolt thrower refused before 0.112 was asked for quickfort's nine tiles: no word on the one it takes
local function old_no(id, no) return id:find('^bolts') ~= nil and not no.v and tostring(no.why):find('build_unsuitable') ~= nil end
local function wait(why, more)
    local r = {ok = false, waiting = true, rejected = true, error = why}
    for k, v in pairs(more or {}) do r[k] = v end
    return r
end

local function refuse(d, id, w, why, dry)
    if not dry then
        local n = d.no[id] and d.no[id].n or 0
        d.no[id] = {why = tostring(why):sub(1, 160), tick = GAME.tick(), n = n + 1, v = 2}
        if w and w.site then            -- (what stands of it stays; the record goes, unless its bridge works)
            if w.linked_seen then w.given_up = d.no[id].why else d.works[id] = nil end
        end
        save(d)
    end
    return {ok = false, rejected = true, refused = true, error = ('no %s: %s'):format((KINDS[w.kind]):gsub('^the ', ''):gsub('^a ', ''), why)}
end

function step(kind, spot, opts, dry)
    if not KINDS[kind] then return {ok = false, rejected = true, error = 'no such work'} end
    if kind ~= 'refuge' and type(spot) ~= 'string' then return {ok = false, rejected = true, error = 'which way in?'} end
    local d, id = load(), id_of(kind, spot)
    local w = d.works[id] or {kind = kind, spot = spot}
    if opts and opts.move then return reqscript('ai-dig-stale').move(id, dry) end      -- (0.114) another place
    if w.given_up then return {ok = false, rejected = true, error = 'given up: ' .. w.given_up} end
    if not w.site then
        local no = d.no[id] or near_no(d, kind, spot)
        if no and old_no(kind, no) then no = nil end
        local t = GAME.tick()
        if no and t >= no.tick and t - no.tick < RETRY * math.min(4, no.n or 1) then
            return {ok = false, rejected = true, refused = true, error = 'no place for it: ' .. no.why}
        end
        local state, site, why = GAME.find(kind, w, opts or {})
        if state == nil then return wait(why or 'nothing is mapped yet') end
        if state == 'looking' then return {ok = true, searching = true, stage = 'search', dry_run = dry or nil} end
        if state == 'changed' then return wait('the ground changed while its place was looked for') end
        if state == 'late' then why = 'the search took too long' end
        if not site then return refuse(d, id, w, why or 'no place', dry) end
        w.site, w.since = site, t
        w.at = w.kind == 'refuge' and {x = site.x, y = site.y, z = site.z} or nil
        if not w.at then local x, y, z = spot:match('^(%-?%d+),(%-?%d+),(%-?%d+)$'); w.at = {x = tonumber(x), y = tonumber(y), z = tonumber(z)} end
        if dry then return {ok = true, dry_run = true, stage = 'site', site = site} end
        d.works[id], d.no[id] = w, nil
        save(d)
    end
    local L = layout_of(w)
    local was = w.linked_seen
    local j = todo(w, L)
    if w.linked_seen ~= was and not dry then save(d) end          -- (0.111 review: a lever linked anew was known in this copy alone)
    if j.stage == 'done' then
        if not w.done and not dry then w.done = GAME.tick(); save(d) end
        if kind == 'refuge' then return feed(w, L, dry) end
        return {ok = false, rejected = true, nothing_to_do = true, stage = 'done', error = 'it stands'}
    end
    -- (0.113) its bridge and piles stand, only beds are missing: filled meanwhile (the fourth game: 16 days lost to them)
    if kind == 'refuge' and j.stage == 'build' and j.phase > BEDS_AFTER and w.linked_seen and not dry then
        local ok, f = pcall(feed, w, L)
        d = load(); w = d.works[id] or w
        if j.wait and ok and (f.made or 0) > 0 then return {ok = true, stage = 'feed', made = f.made, why = f.why, wait = j.wait} end
    end
    if j.wait then
        if not dry then save(d) end
        return wait(j.wait, {stage = j.stage})
    end
    if j.stage == 'dig' then
        -- only sound rock is marked, whatever was seen when the place was chosen
        local bad
        if w.site and (w.redigs or 0) >= REDIGS_MAX then bad = 'its digging is taken back each time' end
        for _, c in ipairs(j.cells) do
            local t = GAME.read(c.x, c.y, c.z)
            local why = P().rock_fault(t, c.k == 'd' and (GAME.read(c.x, c.y, c.z + 1) or false) or nil) or GAME.forbid(c.x, c.y, c.z)
            if why then bad = bad or (why .. at_text(c)) end
        end
        if bad then return refuse(d, id, w, bad, dry) end
        if not GAME.dig(j.cells, dry) then
            if not dry then w.redigs = (w.redigs or 0) + 1; save(d) end
            return {ok = false, error = 'the game would not take the dig', stage = 'dig'}
        end
        if not dry then
            if #j.cells < j.open or w.marked and w.marked[tostring(j.phase)] then w.redigs = (w.redigs or 0) + 1 end
            w.marked = w.marked or {}
            w.marked[tostring(j.phase)] = true
            save(d)
        end
        return {ok = true, dry_run = dry or nil, stage = 'dig', tiles = #j.cells, at = {x = j.cells[1].x, y = j.cells[1].y, z = j.cells[1].z}}
    end
    if j.stage == 'link' then
        local free = GAME.mechanisms()
        if free and free < 2 then return wait('its lever\'s link takes 2 mechanisms, ' .. free .. ' free', {stage = 'link', mechanisms = 2 - free}) end
        if dry then return {ok = true, dry_run = true, stage = 'link'} end
        local r = GAME.link(j.lever, j.bridge)
        return {ok = r.ok == true, error = r.error, stage = 'link'}
    end
    local n, failed, why = 0, {}, nil
    for i, c in ipairs(j.pieces) do
        if n >= PIECES_STEP then break end
        if c.spot and not c.x then
            local s = GAME.lever_spot(w)
            if s then
                c.x, c.y, c.z = s.x, s.y, s.z
                if not dry then w.lever = {x = s.x, y = s.y, z = s.z} end
            end
        end
        if not c.x then why = 'no free floor for its lever where the dwarves are'; failed[#failed + 1] = c
        else
            local built, said = GAME.build(c, dry)
            if built then
                n = n + 1
                if not dry then
                    GAME.placed(c)
                    if w.tries then w.tries[c.n] = nil end
                end
            else
                if c.spot and not dry then w.lever = nil end
                why = ('the game would not place the %s%s%s'):format(c.n, at_text(c), said and ' (' .. said .. ')' or '')
                failed[#failed + 1] = c
            end
        end
    end
    if not dry and kind == 'bolts' and #failed > 0 then
        -- (0.111) one tile and nothing dug for it: this one is no good, another behind an opening is looked for (none: it rests)
        d.bad = d.bad or {}
        d.bad[spot_of(failed[1])] = GAME.tick()
        d.works[id] = nil
        save(d)
        return wait(why .. ': another place is looked for', {stage = 'search'})
    end
    if not dry then
        w.tries, w.skip = w.tries or {}, w.skip or {}
        for _, c in ipairs(failed) do
            w.tries[c.n] = (w.tries[c.n] or 0) + 1
            if w.tries[c.n] >= TRIES_MAX then
                if c.must then return refuse(d, id, w, why, dry) end
                w.skip[c.n] = true
            end
        end
        save(d)
    end
    if n == 0 then return {ok = false, error = why, stage = 'build'} end
    return {ok = true, dry_run = dry or nil, stage = 'build', placed = n, what = j.pieces[1].n}
end

-- the refuge's piles set right and linked: {ok, drink, meals, links}
MEALS_WANT = 2                 -- a head, kept in store (the pile's room is for MEALS_EACH)
function GAME.fill(w, rows, dry) return reqscript('ai-defence-audit').fill(w, rows, dry) end
function GAME.save_work(w) local d = load(); d.works.refuge = w; save(d) end
function feed(w, L, dry)
    local made, out = 0, {ok = false, stage = 'feed'}
    for _, p in ipairs(L.pieces) do
        if p.kind == 'Stockpile' then
            local r = GAME.look(p)
            if r and r.b then
                local kind = p.n == 'drink' and 'DRINK' or 'FOOD'
                out[p.n] = GAME.stock(r.b, kind)
                if not dry then
                    if not GAME.pile_right(r.b, p.n) then GAME.pile_set(r.b, p.n) end
                    local rec = type(w.fill) == 'table' and w.fill[p.n]        -- (0.115) linked by the fill itself: until it is full
                    local ok, k = true, 0
                    if not (type(rec) == 'table' and rec.linked) then ok, k = pcall(GAME.unlink, r.b) end
                    if ok then made = made + k else out.error = tostring(k):sub(1, 120) end
                end
            end
        end
    end
    out.unlinked = made > 0 and made or nil
    local rows = {}
    for _, p in ipairs(L.pieces) do
        local r = p.kind == 'Stockpile' and GAME.look(p)
        if r and r.b then table.insert(rows, {n = p.n, kind = p.n == 'drink' and 'DRINK' or 'FOOD', b = r.b, want = w.site.n * (p.n == 'drink' and P().DRINKS_EACH or MEALS_WANT)}) end
    end
    local okf, f = pcall(GAME.fill, w, rows, dry)
    if not okf then out.error = tostring(f):sub(1, 160); f = {made = 0, heading = 0} elseif not dry then GAME.save_work(w) end
    out.made, out.heading, out.taken, out.why = f.made, f.heading, f.taken, f.why
    out.ok = made > 0 or f.made > 0 or dry == true
    if not out.ok then out.rejected, out.waiting = true, true; out.error = out.error or f.why or 'its piles hold what they should' end
    return out
end

-- == The bridges ==

-- the dangers that can matter to a door inside the fort: {{x, y, z, inside}}
function GAME.dangers()
    local out = {}
    for _, v in ipairs((G().visible_dangers())) do
        if not v.sealed then
            local inside, major = G().inside_fort(v.pos) == true, v.invader or v.great or v.smash
            -- (0.112) a were, a berserk dwarf, the walking dead or an agitated beast INSIDE: `minor`, the refuge's alone
            -- (in six years of four forts they, not armies, killed the civilians who died under an alarm)
            if major or inside then
                table.insert(out, {x = v.pos.x, y = v.pos.y, z = v.pos.z, inside = inside, minor = not major or nil})
            end
        end
    end
    return out
end
local function majors(dangers)
    local out = {}
    for _, v in ipairs(dangers) do if not v.minor then table.insert(out, v) end end
    return out
end
-- (0.112) why this one will not come, whoever calls: nil when he can. home: the hall's walk area while its bridge is
-- down (nil: not known). DF's alarm moves nobody out of a sickbed, a mood or a chain, and a baby is carried.
PARCHED, STARVED = 40000, 65000      -- (DF: dehydrated at 50,000, starving at 75,000)
function who_stays(u, home)
    if try(dfhack.units.isBaby, u) == true then return 'baby' end
    if try(function() return u.flags1.caged or u.flags1.chained end) == true then return 'held' end
    local mood = try(function() return u.mood end)
    if type(mood) == 'number' and mood >= 0 and mood <= 4 then return 'mood' end
    local job = try(function() return u.job.current_job and df.job_type[u.job.current_job.job_type] or nil end)
    if job == 'Rest' then return 'patient' end
    if job ~= 'Sleep' and (try(function() return u.counters.unconscious end) or 0) > 0 then return 'patient' end
    if home and home ~= 0 then
        local g = GAME.group(u.pos)
        if g and g ~= 0 and g ~= home then return 'cut_off' end
    end
end
-- those who hide: the citizens in no squad, and children; and the fort's guests who live here (`guest`: let in when
-- they stand before the bridge, waited for by nobody). {{x, y, z, stays, guest, thirst, hunger}}
function GAME.hiders(home, lie)      -- lie: {[unit id]}, those lying on the bridge: carried in, not waited for
    local out, own = {}, {}
    local function add(u, guest)
        if u.military.squad_id ~= -1 then return end
        table.insert(out, {x = u.pos.x, y = u.pos.y, z = u.pos.z, guest = guest, stays = lie and lie[u.id] and 'on_bridge' or who_stays(u, home),
                           thirst = try(function() return u.counters2.thirst_timer end),
                           hunger = try(function() return u.counters2.hunger_timer end)})
    end
    for _, u in ipairs(U().citizens(true)) do own[u.id] = true; add(u) end
    for _, u in ipairs(try(function() return U().citizens(false) end) or {}) do if not own[u.id] then add(u, true) end end
    return out
end
function GAME.everyone()
    local out = {}
    for _, u in ipairs(U().citizens(false)) do      -- (0.112: those who live here without being citizens too)
        table.insert(out, {x = u.pos.x, y = u.pos.y, z = u.pos.z, outside = G().inside_fort(u.pos) == false})
    end
    return out
end
function GAME.home() return reqscript('ai-defence-audit').home_group() end
function GAME.group(p) return reqscript('ai-defence-audit').group_of(p.x, p.y, p.z) end
function GAME.up(r) return r.b.gate_flags.raised and not r.b.gate_flags.lowering or r.b.gate_flags.raising or false end
function GAME.moving(r) return r.b.gate_flags.raising or r.b.gate_flags.lowering or false end
-- (a lowering waits only for somebody under it: those who wait beside it to get out must not keep it up)
-- (0.111) is one of the fort's own (not a danger) about to walk over the bridge? units, b: DF's or a test's
function crossing(units, b, own)
    local function on(x, y, z) return z == b.z and x >= b.x1 and x <= b.x2 and y >= b.y1 and y <= b.y2 end
    for _, u in ipairs(units) do
        local ok, yes = pcall(function()
            local px, py, pz = u.path.path.x, u.path.path.y, u.path.path.z
            if #px == 0 then return false end
            for i = 0, math.min(#px, CROSS_STEPS) - 1 do if on(px[i], py[i], pz[i]) then return own(u) end end
            return false
        end)
        if ok and yes then return true end
    end
    return false
end
function GAME.hold(r, close, but)
    if close then
        -- (unlike a gate's: no enemy near by outweighs whoever is about to step on it. but: {[unit id]} not counted)
        if G().bridge_hold(r.b, true, but) then return true end
        local w = G().bridge_watch(r.b, but)
        if w.person or w.unknown then return true end
        local civ = try(function() return df.global.plotinfo.civ_id end)
        return crossing(df.global.world.units.active, r.b, function(u)
            return not (but and but[u.id]) and not dfhack.units.isDead(u) and not dfhack.units.isDanger(u) and (dfhack.units.isCitizen(u, true) or civ ~= nil and u.civ_id == civ)
                and try(dfhack.units.isAnimal, u) ~= true
        end)
    end
    -- (0.115) nor with one of ours on his way under it: a pull refused for him would count as a bridge that is stuck
    local w = try(function() return G().bridge_watch(r.b) end) or {}            -- (nor a caravan's: bridge_pull_hold waits for it too)
    return G().bridge_occupied(r.b) == true or G().own_on_bridge(r.b) == true or w.cross == true or w.merchant == true
end
function GAME.lying() return reqscript('ai-lying-clear') end          -- (0.116)
function GAME.unbuild(r) return try(dfhack.buildings.deconstruct, r.b) ~= nil end
function GAME.pull(lever) return G().pull_instant(lever) end
-- is the shelter drawn over the refuge now? (the brain's pick)
function GAME.in_use() return GAME.on('refuge') and try(function() return reqscript('ai-shelter-plan').current_pick().box ~= nil end) == true end
-- the way in's own gate: 'shut', 'open', or 'gone' (nothing there closes it)
function GAME.gate(w)
    local e = GAME.entrance(w.spot)
    if not e then return 'gone' end
    local n, shut = 0, 0
    for _, g in ipairs(e.equipment or {}) do
        local b = df.building.find(g.id)
        if b then
            n = n + 1
            if G().piece_shut(g, b) ~= false then shut = shut + 1 end
        end
    end
    if n == 0 then return 'gone' end
    return shut == n and 'shut' or 'open'
end

local function dist(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) + 3 * math.abs(a.z - b.z) end
local function in_box(b, p) return p.z == b.z and p.x >= b.x1 and p.x <= b.x2 and p.y >= b.y1 and p.y <= b.y2 end

-- f: {up, in_use, dangers, hiders, bridge, safe (box), left(what): the units in its pile}: true raise, false lower, nil as it is; and why
function refuge_wants(f)
    local near, inside
    for _, v in ipairs(f.dangers) do
        if in_box(f.safe, v) then return false, 'a danger is in the hall itself' end
        if v.inside and (f.in_use or not v.minor) then
            inside = true
            local d = dist(v, f.bridge)
            if not near or d < near then near = d end
        end
    end
    if not inside then return false, 'no danger is inside the fort' end
    local out_, waiting, home, ahead = 0, false, 0, false
    for _, c in ipairs(f.hiders) do
        if in_box(f.safe, c) then
            home = home + 1
            -- (0.112) never starved in: with the pile bare a parched one gets out while he can still walk
            if (c.thirst or 0) >= PARCHED and f.left and f.left('drink') == 0 then return false, 'nothing is left to drink in the hall' end
            if (c.hunger or 0) >= STARVED and f.left and f.left('meals') == 0 then return false, 'nothing is left to eat in the hall' end
        elseif not c.stays then
            -- (0.112: one in a sickbed, a mood or a chain is not waited for; he kept it down till the danger was 12 tiles off)
            if not c.guest then out_ = out_ + 1 end
            -- (0.111 review: on the bridge's own level; and one the danger has overtaken is not waited for)
            local d = c.z == f.bridge.z and dist(c, f.bridge)
            if d and d <= 6 then waiting = true; ahead = ahead or d + 1 < near end
        end
    end
    if f.up then
        if near > LET_IN and not f.in_use then return false, 'it is the shelter no more' end
        if waiting and near > LET_IN then return false, 'one of the fort\'s own waits before it' end
        return nil
    end
    if home == 0 then return nil end                                  -- (an empty hall is nobody's)
    if near <= NEAR_BRIDGE and not ahead then return true, 'a danger is close' end
    if f.in_use and out_ == 0 then return true, 'all who hide are in' end
end

-- f: {up, gate, dangers {x, y, z, inside, front (between the opening and the line)}, pocket (own people there),
-- outside (own people out of the fort), at, bridge, age (ticks since it last moved; nil: long)}
function line_wants(f)
    local near, close, front           -- the nearest danger to the way in; to the bridge itself; one between the two
    for _, v in ipairs(f.dangers) do
        if v.front or not v.inside then
            front = front or v.front
            local d, b = v.front and 0 or dist(v, f.at), dist(v, f.bridge)
            if not near or d < near then near = d end
            if not close or b < close then close = b end
        end                            -- (one behind the line already: it is no line against that, but a way out)
    end
    if not near then return false, 'no danger is before it' end
    if f.pocket > 0 then
        -- (0.111: behind their shut gate, no danger with them: let on in, however near it stands outside)
        if f.up and (close > NEAR_BRIDGE or f.gate == 'shut' and not front) then return false, 'one of the fort\'s own is before it' end
        return nil
    end
    if f.gate == 'open' then return false, 'its way in is open' end
    -- (0.111) one danger inside the fort: this is the way out that is kept (kept_way chose it)
    if f.keep and (f.up and close > LET_IN or not f.up and close > NEAR_BRIDGE) then return false, 'a danger is inside: the one way out kept' end
    if f.keep and f.up and close > NEAR_BRIDGE then return nil end
    if f.gate == 'shut' then
        -- (0.111) shut for a danger far off, it is a way out all the same: up only while a live one is near it
        if near <= LINE_NEAR then return true, 'its way in is shut and a danger is near' end
        if near > LINE_FAR and (not f.age or f.age >= LINE_HOLD) then return false, 'no danger is near' end
        return nil
    end
    if (f.outside or 0) > 0 and close > NEAR_BRIDGE then return false, 'the fort\'s own are outside' end
    if near <= LINE_NEAR then return true, 'its gate is gone and a danger is near' end
    if near > LINE_FAR and (not f.age or f.age >= LINE_HOLD) then return false, 'no danger is near' end
end

-- (0.111) with a danger inside the fort one way in is kept as the way out: the one farthest from every danger
-- (one kept already stays so until a danger is at its bridge; of two alike one with no line). ways: {{id, far, line}},
-- far: tiles from the nearest danger to its bridge, or to its opening (huge: none). Its id when it has a line, or nil.
function kept_way(ways, before)
    local best
    for _, w in ipairs(ways) do
        if w.id == before and w.far > NEAR_BRIDGE then best = w break end
        if not best or w.far > best.far or w.far == best.far and (best.line and not w.line or (not best.line) == (not w.line) and w.id < best.id) then best = w end
    end
    if best then return best.line and best.id or nil, best.id end
end

-- every way in from the surface: {{x, y, z}}
function GAME.ways()
    local out = {}
    for _, e in ipairs(G().GATES.entrances or {}) do if e.kind ~= 'cavern' then table.insert(out, {x = e.x, y = e.y, z = e.z}) end end
    return out
end
local function way_out(d, dangers)
    local inside, ways, lines = false, {}, {}
    for _, v in ipairs(dangers) do inside = inside or v.inside end
    if not inside then KEPT_WAY = nil return nil end
    local function far(p)
        local best = math.huge
        for _, v in ipairs(dangers) do best = math.min(best, dist(v, p)) end
        return best
    end
    for id, w in pairs(d.works) do
        if w.kind == 'line' and w.site and w.linked_seen then
            table.insert(lines, w.at)
            table.insert(ways, {id = id, far = far(w.site.bridge), line = true})
        end
    end
    for _, e in ipairs(try(GAME.ways) or {}) do
        local lined = false
        for _, l in ipairs(lines) do lined = lined or math.abs(l.z - e.z) <= 1 and math.max(math.abs(l.x - e.x), math.abs(l.y - e.y)) <= 3 end
        if not lined then table.insert(ways, {id = '~' .. spot_of(e), far = far(e)}) end
    end
    table.sort(ways, function(a, b) return a.id < b.id end)
    local line
    line, KEPT_WAY = kept_way(ways, KEPT_WAY)
    return line
end
KEPT_WAY = nil

-- how many of the fort's own stand before the line: on the ground it was planned with, or (once it is up) in the
-- walk area before its bridge and cut off from the others (a room dug there since)
local function before_line(w, folk, up, gate)
    local n, set = 0, {}
    for _, k in ipairs(w.site.pocket or {}) do set[k] = true end
    local mine, home
    if up and gate == 'shut' then
        local b = w.site.bridge
        for dx = -1, 1 do for dy = -1, 1 do
            local p = {x = b.x + dx, y = b.y + dy, z = b.z}
            if not mine and set[spot_of(p)] then local g = GAME.group(p); if g and g ~= 0 then mine = g end end
        end end
        home = GAME.home()
    end
    for _, c in ipairs(folk) do
        if set[spot_of(c)] or mine and home and mine ~= home and GAME.group(c) == mine then n = n + 1 end
    end
    return n, set
end

-- (0.112) the hall's walk area; the units in one of its piles (nil: no pile read)
local function hall_group(L) return try(GAME.group, {x = L.hall.x1 + 1, y = L.hall.y1 + 1, z = L.hall.z}) end
local function in_store(L, n)
    for _, p in ipairs(L.pieces) do
        if p.n == n then
            local r = GAME.look(p)
            return r and r.b and r.built and GAME.stock(r.b, n == 'drink' and 'DRINK' or 'FOOD') or nil
        end
    end
end

LAST = nil                     -- what the watcher did last, for the report
MEM = {}                       -- [work's id] = {stuck, moved}: the watcher's own (each report reads the works from the save anew)
-- true: look again soon; and whether anything is left to watch
function look()
    local d = HAD or load()
    local dangers, folk, kept_out, asked
    local busy, watching = false, false
    for id, w in pairs(d.works) do
        if w.site and (w.kind == 'refuge' or w.kind == 'line') then
            local mem = MEM[id] or {}
            MEM[id] = mem
            local okw, err = pcall(function()
                local L = layout_of(w)
                local br, lv, at
                for _, p in ipairs(L.pieces) do
                    if p.spot and w.lever then p.x, p.y, p.z = w.lever.x, w.lever.y, w.lever.z end
                    if p.n == 'bridge' then br, at = GAME.look(p), p elseif p.n == 'lever' then lv = p.x and GAME.look(p) end
                end
                local works = br and br.built and lv and lv.built and w.linked_seen and GAME.linked(lv.id, br.id)
                if w.kind == 'line' then                              -- (0.114) its way in left open to an army: ai-siege-way
                    local okh, held, new = pcall(function() return reqscript('ai-siege-way').step(id, w, br, works, _ENV, d.works) end)
                    if not okh then LOOK_ERROR = tostring(held):sub(1, 160); held = type(w.way) == 'table' and w.way.open == true end
                    if new then save(d) end
                    if held then busy, watching = true, true return end
                end
                if not (br and br.built) then mem.stuck = nil return end
                local up, on = GAME.up(br) == true, GAME.on(w.kind)
                if not on and not up then return end                -- (switched off and let down: nobody's any more)
                watching = true
                local want, why, lie
                if not on then want, why = false, 'switched off'
                elseif not works then
                    -- it can't be shut again, and must not stay shut
                    if up then want, why = false, 'its lever works it no more' end
                else
                    if not dangers then
                        local okd, v = pcall(GAME.dangers)
                        if okd then dangers = v; mem.blind = nil
                        else
                            LOOK_ERROR = tostring(v):sub(1, 160)
                            local t = GAME.tick()
                            if not mem.blind or mem.blind > t then mem.blind = t end
                        end
                    else mem.blind = nil end
                    if not dangers then
                        -- (never sealed in: nobody can say what it is up for any more)
                        if up and GAME.tick() - mem.blind >= DAY then want, why = false, 'the dangers can\'t be read for a day'
                        else return end
                    end
                    if not dangers then
                        -- (decided above)
                    else
                    local major = majors(dangers)
                    if w.kind == 'line' and not asked then asked, kept_out = true, way_out(d, major) end
                    if w.kind == 'refuge' then
                        for _, v in ipairs(not up and dangers or {}) do lie = lie or v.inside and try(function() return GAME.lying().in_way(br.b, 'refuge\'s bridge') end) end
                        want, why = refuge_wants({up = up, in_use = GAME.in_use(), dangers = dangers, hiders = GAME.hiders(not up and hall_group(L) or nil, lie),
                                                  bridge = at, safe = L.safe, left = function(n) return in_store(L, n) end})
                    else
                        folk = folk or GAME.everyone()
                        local gate = GAME.gate(w)
                        local pocket, set = before_line(w, folk, up, gate)
                        local rows, out_ = {}, 0
                        for _, v in ipairs(major) do table.insert(rows, {x = v.x, y = v.y, z = v.z, inside = v.inside, front = set[spot_of(v)]}) end
                        for _, c in ipairs(folk) do if c.outside then out_ = out_ + 1 end end
                        local t = GAME.tick()
                        want, why = line_wants({up = up, gate = gate, dangers = rows, pocket = pocket, outside = out_, at = w.at, bridge = at,
                                                keep = kept_out == id, age = mem.moved and t >= mem.moved and t - mem.moved or nil})
                        if want and not up then try(function() GAME.lying().line(br.b, set, GAME.home()) end) end
                    end
                    end
                end
                if want == nil or want == up then mem.stuck = nil return end
                busy = true
                if not want or not next(lie or {}) then lie = nil end
                if GAME.moving(br) or GAME.hold(br, want, lie) then return end
                if lie and (try(function() GAME.lying().refuge(br.b, lie, L.hall) end) == 0 or GAME.hold(br, want)) then return end
                if works and GAME.pull(lv.id) then
                    LAST = {id = id, up = want, why = why, tick = GAME.tick()}
                    mem.moved = GAME.tick()
                    d.moves = (d.moves or 0) + 1
                    w.moves = (w.moves or 0) + 1
                    if (mem.stuck or 0) == 0 then save(d) end
                end
                if want == false then
                    mem.stuck = (mem.stuck or 0) + 1
                    local t = GAME.tick()
                    local ordered = mem.razed == br.id and t >= mem.razed_at and t - mem.razed_at < DAY      -- (a dwarf is on his way: once a day)
                    if (not works or mem.stuck >= STUCK_MAX) and not ordered then          -- never sealed in: the bridge itself goes
                        if GAME.unbuild(br) then
                            mem.razed, mem.razed_at = br.id, t
                            LAST = {id = id, up = false, taken_down = true, why = why, tick = GAME.tick()}
                            mem.stuck, w.downs = nil, (w.downs or 0) + 1
                            save(d)
                        end
                    end
                end
            end)
            if not okw then LOOK_ERROR = tostring(err):sub(1, 160); watching = true end
        end
    end
    return busy or dangers ~= nil and #dangers > 0, watching
end
LOOK_ERROR = nil

-- (switched off) the shelter is no longer the refuge's hall
function leave_refuge()
    local SP = reqscript('ai-shelter-plan')
    local p = SP.current_pick()
    if p and p.box then return SP.pick(nil, {clear = true}, false) end
end

WATCH, TIMER = WATCH or 0, TIMER or nil
function watch_start()
    WATCH = WATCH + 1
    local mine = WATCH
    local function beat()
        if mine ~= WATCH then return end
        local ok, busy, watching = (dfhack.ai_watched or pcall)(function() return look() end, 'refuge_bridges')
        if ok and not watching then TIMER = nil return end
        TIMER = dfhack.timeout((not ok or busy) and BEAT or CALM_BEAT, 'ticks', beat)
    end
    beat()
end
function watch_ensure()
    if TIMER ~= nil and try(dfhack.timeout_active, TIMER) ~= nil then return end
    local d = HAD or load()
    for _, w in pairs(d.works) do
        if w.site and (w.kind == 'refuge' or w.kind == 'line') then watch_start() return end
    end
end
function unload() pcall(function() reqscript('ai-siege-way').unload() end); WATCH, TIMER, HAD, LAST, MEM, KEPT_WAY = WATCH + 1, nil, nil, nil, {}, nil end

-- == What others read ==

function boxes()
    local out = {}
    for _, w in pairs((HAD or load()).works) do
        pcall(function() for _, b in ipairs(layout_of(w).boxes) do table.insert(out, b) end end)
    end
    return out
end

function posts(e)                 -- the archers' room of this way in, once its openings stand
    local w
    for _, o in pairs((HAD or load()).works) do
        if o.kind == 'room' and math.abs(o.at.z - e.z) <= 1 and math.max(math.abs(o.at.x - e.x), math.abs(o.at.y - e.y)) <= 3 then w = o end
    end
    if not w then return {} end
    local L = layout_of(w)
    for _, c in ipairs(L.digs) do
        local t = GAME.read(c.x, c.y, c.z)
        if not t or not dug(t, c.k) then return {} end
    end
    return L.posts
end

function refuge_box()             -- behind the refuge's bridge, once it has one that works; and its level
    local w = (HAD or load()).works.refuge
    if w and w.linked_seen and GAME.on('refuge') then return layout_of(w).safe end
end

function report()
    local d = load()
    local out, t = {works = {}, last = LAST, moves = d.moves, look_error = LOOK_ERROR}, GAME.tick()
    for id, w in pairs(d.works) do
        local L = layout_of(w)
        local was = w.linked_seen
        local ok, j = pcall(todo, w, L)
        if w.linked_seen ~= was then save(d) end
        local r = {id = id, kind = w.kind, spot = w.spot, x = w.at.x, y = w.at.y, z = w.site.z or w.site.bridge and w.site.bridge.z,
                   days = math.max(0, (t - (w.since or t)) // DAY), given_up = w.given_up, moves = w.moves, linked = w.linked_seen == true or nil, taken_down = w.downs}
        if ok then
            r.state, r.stage, r.wait, r.phase = j.stage == 'done' and 'ready' or 'building', j.stage, j.wait, j.phase
            r.mechanisms = (j.stage == 'link' and 2) or (j.stage == 'build' and j.pieces and L.lever and not w.linked_seen and MECHANISMS) or nil
            r.wants = j.pieces and j.pieces[1].n or j.waits_for and j.waits_for.n or nil
        else r.state, r.wait = 'unread', tostring(j):sub(1, 120) end
        r.small = w.site.small
        if w.kind == 'line' then r.bridge, r.walls, r.traps, r.way = w.site.bridge, #w.site.walls, #w.site.traps, GAME.on('siegeway') and try(function() return reqscript('ai-siege-way').row(w) end) or nil end
        pcall(function()
            for _, p in ipairs(L.pieces) do
                if p.n == 'bridge' then local b = GAME.look(p); if b and b.b and b.built then r.up = GAME.up(b) == true end end
            end
        end)
        if w.kind == 'refuge' then
            r.box, r.n, r.level, r.mouth = L.safe, w.site.n, w.site.z, L.mouth
            r.beds, r.want_drink, r.want_meals = 0, w.site.n * P().DRINKS_EACH, w.site.n * MEALS_WANT
            for _, p in ipairs(L.pieces) do
                local b = GAME.look(p)
                if b and b.built then
                    if p.kind == 'Bed' then r.beds = r.beds + 1 end
                    if p.n == 'drink' then r.drink = GAME.stock(b.b, 'DRINK') elseif p.n == 'meals' then r.meals = GAME.stock(b.b, 'FOOD') end
                end
            end
            -- (0.112) hiders: those who can come; stays: the others, by why
            local home, can, stays, any = 0, 0, {}, false
            for _, c in ipairs(GAME.hiders(r.up == false and hall_group(L) or nil)) do
                if c.guest then                                       -- (no bed of the refuge's is counted for them)
                elseif in_box(L.safe, c) then home, can = home + 1, can + 1
                elseif c.stays then stays[c.stays] = (stays[c.stays] or 0) + 1; any = true
                else can = can + 1 end
            end
            r.empty = type(w.fill) == 'table' and w.fill.why or nil                -- (0.112) what keeps its piles from filling
            r.inside, r.hiders, r.stays, r.in_use = home, can, any and stays or nil, GAME.in_use()
        end
        table.insert(out.works, r)
    end
    table.sort(out.works, function(a, b) return a.id < b.id end)
    out.refused = {}
    for id, no in pairs(d.no) do
        if not d.works[id] and not old_no(id, no) then
            out.refused[id] = {why = no.why, retry_days = math.max(0, math.ceil((RETRY * math.min(4, no.n or 1) - (t - no.tick)) / DAY))}
        end
    end
    if next(out.refused) == nil then out.refused = nil end
    return out
end

-- (0.111, brain/scenario_defence.py) what the bench asks at each look: does every bridge that should come down come
-- down, and is anybody shut in or out by one meanwhile. ready: the refuge and a line stand and work.
-- {state, up = {ids}, refuge_up, cut = {ids of citizens}, before, moves, taken_down, kept, dangers}
function bench()
    local d = load()
    local folk, out = {}, {state = 'building', up = {}, cut = {}, moves = d.moves or 0, taken_down = 0, kept = KEPT_WAY, error = LOOK_ERROR}
    for _, u in ipairs(U().citizens(false)) do table.insert(folk, {id = u.id, x = u.pos.x, y = u.pos.y, z = u.pos.z}) end
    local okd, dangers = pcall(GAME.dangers)
    out.dangers = okd and #majors(dangers) or nil
    local have, home = {}, GAME.home()
    for id, w in pairs(d.works) do
        if (w.kind == 'refuge' or w.kind == 'line') and w.site then
            out.taken_down = out.taken_down + (w.downs or 0)
            local L, up = layout_of(w), nil
            for _, p in ipairs(L.pieces) do
                if p.n == 'bridge' then local r = GAME.look(p); if r and r.built then up = GAME.up(r) == true end end
            end
            if up ~= nil and w.linked_seen and (w.kind == 'line' or w.done) then have[w.kind] = true end
            if up then
                table.insert(out.up, id)
                if w.kind == 'refuge' then out.refuge_up = true end
                for _, c in ipairs(folk) do
                    local n
                    if w.kind == 'line' then n = before_line(w, {c}, true, GAME.gate(w))
                    else n = home and not in_box(L.safe, c) and dist(c, {x = L.mouth.x, y = L.mouth.y, z = L.mouth.z}) <= 6 and 1 or 0 end
                    if n > 0 then table.insert(out.cut, c.id) end
                end
            end
        end
    end
    if have.refuge and have.line then out.state = 'ready' end
    table.sort(out.up)
    return out
end
