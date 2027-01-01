--@ module = true
PART_VERSIONS = {['ai-ready-bolts'] = '0.110.0'}

local KEY, NAME = 'ai-overseer/ready-bolts', 'AI ready bolts'
local LOOK = 50 -- guess: ticks between refill checks
local DIRS = {North = {0, -1}, South = {0, 1}, West = {-1, 0}, East = {1, 0}}
local STEPS = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}
local timer
GAME = {}

local function U() return reqscript('ai-util') end
local function W() return reqscript('ai-defence-works') end
local function B() return reqscript('ai-builder') end
local function DECK() return reqscript('ai-fire-deck') end
local function at(x, y, z) return {x = x, y = y, z = z} end
local function b_at(p) return dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z)) end
local function no_conflict(claim, p)
    return not claim or not (claim(p.x, p.y, p.z) or claim(p.x, p.y, p.z + 1))
end

local function pile_safe(b)
    if b.storage.max_bins ~= 0 or b.stockpile_flag.use_links_only ~= true then return false end
    for k, v in pairs(b.settings.flags) do
        if k ~= 'ammo' and v == true then return false end
    end
    return true
end

function pile_right(b) return b.settings.flags.ammo == true and pile_safe(b) end

function pile_set(b)
    b.stockpile_flag.use_links_only = true
    b.storage.max_bins = 0
    for k, v in pairs(b.settings.flags) do
        if type(v) == 'boolean' then b.settings.flags[k] = k == 'ammo' end
    end
end

function flank(e, dx, dy, clear, want, accept)
    local loader = at(e.x - 2 * dx, e.y - 2 * dy, e.z)
    if not clear(loader) then return end
    local cross = at(e.x - 3 * dx, e.y - 3 * dy, e.z)
    if not clear(cross) then return end
    for _, side in ipairs({1, -1}) do
        local p = at(cross.x + side * dy, cross.y - side * dx, e.z)
        if (not want or p.x == want.x and p.y == want.y and p.z == want.z) and clear(p)
                and (not accept or accept(p, loader)) then return p, loader end
    end
end

function GAME.on() return reqscript('ai-defence-audit').switch('ready_bolts') end
function GAME.load() return U().site_get(KEY, {}) end
function GAME.save(d) return U().site_put(KEY, d) end
function GAME.calm()
    if reqscript('ai-feat-wood').alarmed() or reqscript('ai-status').is_halted() then return false end
    local threats = reqscript('ai-feat-gates').read_dangers()
    return type(threats) == 'table' and #threats == 0
end

local function covered(p)
    local t, roof = B().tile_info(p.x, p.y, p.z), B().tile_info(p.x, p.y, p.z + 1)
    return t and t.shape == 'FLOOR' and t.outside == false and not (t.liquid or t.hidden or t.designated or t.feature)
        and roof and not (roof.hidden or roof.liquid or roof.designated)
        and (roof.shape == 'FLOOR' or roof.shape == 'WALL')
end

local function direction(b) return DIRS[df.siegeengine_orientation[b.resting_orientation]] end
local function centre(b) return at(b.centerx, b.centery, b.z) end

function GAME.pile(d)
    local p, b = d.pos, d.pile and df.building.find(d.pile)
    if b and p and b:getType() == df.building_type.Stockpile and b.name == NAME
        and b.x1 == p.x and b.x2 == p.x and b.y1 == p.y and b.y2 == p.y and b.z == p.z then return b end
end

local function local_check(b, e, home, own, aim, claim, want, accept)
    local dir = direction(b)
    if not dir then return end
    local v = centre(b)
    local dx, dy = dir[1], dir[2]
    if v.z ~= e.z or (aim.x - v.x) * dx + (aim.y - v.y) * dy < 1
        or math.abs((aim.x - v.x) * dy - (aim.y - v.y) * dx) > 1 or aim.z ~= v.z + 1 then return end
    local function rear(q)
        return q.z == v.z and (q.x - v.x) * dx + (q.y - v.y) * dy < 0 and home(q)
    end
    return flank(v, dx, dy, function(p)
        local old = own and own.x1 == p.x and own.y1 == p.y and own.z == p.z
        return home(p) and covered(p) and no_conflict(claim, p) and not B().wagon_way_at(p.x, p.y, p.z)
            and (old or not B().tile_taken(p.x, p.y, p.z) and not b_at(p))
    end, want, function(p, loader) return accept(p, loader, rear) end)
end

local function rear_walk(p, rear, claim)
    local open, seen = {p}, {[p.x .. ',' .. p.y] = true}
    local i = 1
    while i <= #open do
        local q = open[i]
        i = i + 1
        for _, m in ipairs(STEPS) do
            local t = at(q.x + m[1], q.y + m[2], q.z)
            local key = t.x .. ',' .. t.y
            if not seen[key] and math.abs(t.x - p.x) + math.abs(t.y - p.y) <= 6 and rear(t) and covered(t) and no_conflict(claim, t)
                and not B().wagon_way_at(t.x, t.y, t.z) then
                seen[key] = true
                open[#open + 1] = t
            end
        end
    end
    return function(q) return q.z == p.z and seen[q.x .. ',' .. q.y] == true end
end

function GAME.site(d, own, accept)
    local home, aim, e = DECK().bolt_approach()
    if not home then return end
    local engine = reqscript('ai-thrower-feed').GAME.engine(d.engine, true)
    if not engine then return end
    local claim = reqscript('ai-dry-front-claims').blocker()
    local walk
    -- A saved pile keeps its exact flank. A new pile can try either flank with its source.
    local p, loader = local_check(engine, e, home, own, aim, claim, d.pos, function(site, stand, rear)
        local candidate = rear_walk(site, rear, claim)
        if accept and not accept(site, stand, candidate) then return false end
        walk = candidate
        return true
    end)
    return p, loader, walk
end

local function source_ok(b, p, loader, home)
    if not b or b:getType() ~= df.building_type.Stockpile or b.name == NAME or b.z ~= p.z or not b.settings.flags.ammo then return false end
    -- Guess: only small source piles a short covered walk behind the loader.
    if (b.x2 - b.x1 + 1) * (b.y2 - b.y1 + 1) > 16 then return false end
    for y = b.y1, b.y2 do
        for x = b.x1, b.x2 do
            local q = at(x, y, b.z)
            if math.abs(x - p.x) + math.abs(y - p.y) > 6 or not home(q) or not covered(q)
                or not dfhack.maps.canWalkBetween(xyz2pos(loader.x, loader.y, loader.z), xyz2pos(x, y, b.z)) then return false end
        end
    end
    return true
end

function GAME.source(d, p, loader, home)
    if d.source then
        local b = df.building.find(d.source)
        if source_ok(b, p, loader, home) then return b end
    end
end

function GAME.link(pile, src)
    local links = reqscript('ai-pile-links')
    links.unlink_pile(pile, function(other) return other.id ~= src.id end)
    links.link_piles(src, pile)
    pile.settings.flags.ammo = true
end

function GAME.stop(pile)
    pile.settings.flags.ammo = false
    pile.stockpile_flag.use_links_only = true
    reqscript('ai-pile-links').unlink_pile(pile)
    local link = df.global.world.jobs.list.next
    while link do
        local j = link.item
        link = link.next
        if j and j.job_type == df.job_type.StoreItemInStockpile and j.pos.x == pile.x1 and j.pos.y == pile.y1 and j.pos.z == pile.z then
            pcall(dfhack.job.removeJob, j)
        end
    end
end

function refill(b, d)
    local ok, src = pcall(function()
        if not GAME.on() or not GAME.calm() or not pile_safe(b) then return end
        local p, loader, home = GAME.site(d, b)
        if p then return GAME.source(d, p, loader, home) end
    end)
    if ok and src then GAME.link(b, src); return true end
    if b.settings.flags.ammo or not b.stockpile_flag.use_links_only
        or #b.links.take_from_pile > 0 or #b.links.give_to_pile > 0 then
        GAME.stop(b)
    end
    return false
end

function check()
    local d = GAME.load()
    local b = GAME.pile(d)
    if b then refill(b, d) end
    return b ~= nil
end

function ensure()
    if timer then return end
    local ok, keep = pcall(check)
    if not ok or keep then timer = dfhack.timeout(LOOK, 'ticks', function() timer = nil; ensure() end) end
end

function unload() timer = nil end

local function choose_source(p, loader, home)
    for _, source in ipairs(df.global.world.buildings.other.STOCKPILE) do
        if source_ok(source, p, loader, home) then return source.id end
    end
end

local function place(dry)
    if not GAME.on() or not GAME.calm() then return {ok = false, waiting = true, error = 'ready bolts wait for calm'} end
    local d = GAME.load()
    local b = GAME.pile(d)
    if b then
        local p, loader, home = GAME.site(d, b)
        if not p then return {ok = false, waiting = true, error = 'the saved bolt flank is unavailable'} end
        if not GAME.source(d, p, loader, home) then d.source = choose_source(p, loader, home) end
        if not d.source then return {ok = false, waiting = true, error = 'no covered ammunition source'} end
        if not dry then
            if not GAME.save(d) then return {ok = false, error = 'could not save the verified bolt source'} end
            refill(b, d)
        end
        return {ok = true, pile = b.id, dry_run = dry or nil}
    end
    local p, had_flank
    d = {}
    for _, engine in ipairs(reqscript('ai-thrower-feed').GAME.engines(true)) do
        d.engine = engine.id
        p = GAME.site(d, nil, function(site, stand, walk)
            had_flank = true
            d.source = choose_source(site, stand, walk)
            return d.source ~= nil
        end)
        if p then break end
    end
    if not p then
        return {ok = false, waiting = true, error = had_flank and 'no covered ammunition source'
            or 'no covered flank and clear loader behind the firing deck'}
    end
    local piece = {x = p.x, y = p.y, z = p.z, text = 'z', mode = 'place', kind = 'Stockpile', n = 'ready_bolts', name = NAME}
    local ok, why = W().GAME.build(piece, true)
    if not ok then return {ok = false, error = why} end
    if dry then return {ok = true, dry_run = true, pos = p, source = d.source} end
    d.pos = p
    local live, stand, walk
    if GAME.calm() then live, stand, walk = GAME.site(d) end
    if not live then return {ok = false, error = 'the ready bolt flank changed after its dry run'} end
    if not GAME.source(d, live, stand, walk) then return {ok = false, waiting = true, error = 'no covered ammunition source'} end
    if not W().GAME.build(piece, false) then return {ok = false, error = 'the game refused the ready bolt pile'} end
    local found = W().GAME.look(piece)
    if not found or not found.b then return {ok = false, error = 'new ready bolt pile not read back'} end
    b = found.b
    local set, good = pcall(function()
        W().GAME.placed(piece)
        return W().GAME.pile_right(b, 'ready_bolts')
    end)
    d.pile, d.loader = b.id, stand
    if not set or not good or not GAME.save(d) then
        pcall(dfhack.buildings.deconstruct, b)
        return {ok = false, error = 'could not verify and save the dedicated bin-free pile'}
    end
    ensure()
    return {ok = true, pile = b.id, source = d.source}
end

function boxes()
    local d, out = GAME.load(), {}
    if not GAME.pile(d) then return out end
    local loader = d.loader
    local engine = reqscript('ai-thrower-feed').GAME.engine(d.engine, true)
    local dir = engine and direction(engine)
    if dir then loader = at(engine.centerx - 2 * dir[1], engine.centery - 2 * dir[2], engine.z) end
    local function add(p)
        for z = p.z, p.z + 1 do
            out[#out + 1] = {x1 = p.x, x2 = p.x, y1 = p.y, y2 = p.y, z = z, why = 'the ready bolt flank'}
        end
    end
    add(d.pos)
    if loader then
        add(loader)
        if dir then add(at(loader.x - dir[1], loader.y - dir[2], loader.z)) end
    end
    return out
end

function step(dry)
    local ok, result = pcall(place, dry)
    if not ok then result = {ok = false, waiting = true, error = 'ready bolt pile could not be checked'} end
    if result.waiting then result.rejected = true end
    return result
end

function report()
    local d = GAME.load()
    local b = GAME.pile(d)
    if b then
        local n, source = 0, nil
        for _, s in ipairs(b.links.take_from_pile) do if s.id == d.source then source = s.id end end
        for _, it in ipairs(dfhack.buildings.getStockpileContents(b)) do
            if it.flags.on_ground and not it.flags.forbid and it:getType() == df.item_type.AMMO
                and it.subtype.id == reqscript('ai-thrower').BOLTS then n = n + it:getStackSize() end
        end
        return {id = b.id, source = source, loose = pile_safe(b), paused = b.settings.flags.ammo ~= true, units = n,
                piles = #df.global.world.buildings.other.STOCKPILE}
    end
    return {piles = #df.global.world.buildings.other.STOCKPILE}
end
