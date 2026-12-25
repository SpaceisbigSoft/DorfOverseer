-- ai-defence-breach (0.110 5.5): a wall opened from outside while invaders are about, found and closed after.
--
-- An army with diggers (DF 53) needs no gate. ai-breach-watch sees an invader once he IS inside; this sees the
-- hole. The ways in are mapped when the first invader comes in sight (`known`: whatever the fort itself opened
-- before is no hole). While every one of those is shut, an invader outside whose walk area is the citizens' own has
-- a way in nobody mapped: the entrances are mapped anew at once, and one that was not there before is the hole.
-- Without that sign no new way in is ever taken for one. Not asked of a tile's look: of DF's own walking areas,
-- which a raised bridge and a shut hatch part.
-- (0.112) Or they were seen cutting: the tiles besiegers in sight work at (ai-army-kinds) are kept (`cut`), and a way
-- in that was not there before beside one of them is the hole whatever the gates do: with the squads out the gate
-- stands open, and a tunnel dug meanwhile was nobody's news.
--   look()    each LOOK ticks while an invader is in sight, else every CALM ticks (then only `known` is kept)
--   mend(dry) the hole walled up once no invader is left: reinforced walls where metal is to spare, else plain
--             ones; only with another way out that a walk through the fort reaches with these walls standing, and
--             that is open now. Without one the hole is left to the gates' rules. Then the entrances are mapped again.
--   report()  {open = {x, y, z, tick, tiles, mending}, unmapped, last}
--@ module = true

KEY = 'ai-overseer/defence-breach'
LOOK, CALM = 100, 600
AGAIN = 1200                  -- between two mappings of a siege in which nothing new was found
APART = 5                     -- tiles from every known way in: another one
MEND_MAX = 8                  -- tiles walled; a wider hole is the gates' rules' (a line further in)
MEND_TRIES = 4
CUTS_MAX = 40
SOON = 300                    -- ...and after another tile they cut is through (d.at: the tiles under their picks; d.due)

local function U() return reqscript('ai-util') end
local function G() return reqscript('ai-gates') end
local function A() return reqscript('ai-defence-audit') end
local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end

GAME = GAME or {}
function GAME.tick() return U().abs_tick() end
function GAME.load() local d = U().site_get(KEY, {}); return type(d) == 'table' and d or {} end
function GAME.save(d) U().site_put(KEY, d) end
function GAME.on() return A().switch('breach') end
-- the invaders in sight, thieves aside: {{x, y, z, inside, group}}; nil: not read
function GAME.invaders()
    return try(function()
        local out = {}
        for _, v in ipairs((G().visible_dangers())) do
            if v.invader then
                local u = df.unit.find(v.id)
                local thief = try(function() return reqscript('ai-threats').unit_thief_kind(u) end)
                if not thief then
                    table.insert(out, {x = v.pos.x, y = v.pos.y, z = v.pos.z, inside = G().GATES.inside
                        and G().GATES.inside[G().key(v.pos.x, v.pos.y, v.pos.z)] == true,
                        group = A().group_of(v.pos.x, v.pos.y, v.pos.z)})
                end
            end
        end
        return out
    end)
end
-- where besiegers in sight cut the rock now, and whether this tile is still a wall (nil: not read)
function GAME.cuts() return try(function() return reqscript('ai-army-kinds').where() end) or {} end
function GAME.solid(p) return try(function() return reqscript('ai-army-kinds').GAME.wall(p) end) end
function GAME.home() return A().home_group() end
-- {spots = {{x, y, z, tiles = {{x, y, z}}, deep_road, sealed}}, shut (every one of them)} or nil: not mapped
function GAME.ways()
    local GT = G().GATES
    if not GT.scanned then return nil end
    local out = {}
    for _, e in ipairs(GT.entrances or {}) do
        if e.kind ~= 'cavern' then
            local tiles = {}
            for _, k in ipairs(e.inside_list or {}) do
                local x, y, z = G().unkey(k)
                table.insert(tiles, {x = x, y = y, z = z})
            end
            table.insert(out, {x = e.x, y = e.y, z = e.z, tiles = tiles, deep_road = e.deep_road, sealed = e.sealed,
                               shut = GT.closed ~= nil and GT.closed[e.id] == true})
        end
    end
    return {spots = out}
end
-- with these tiles walled, can the citizens still get out to open ground? 'open', 'shut' (by a gate that is shut
-- now), or nil: no other way
function GAME.way_out(tiles)
    local g, blocked = G(), {}
    for _, p in ipairs(tiles) do blocked[g.key(p.x, p.y, p.z)] = true end
    local starts = {}
    for _, u in ipairs(U().citizens(true)) do table.insert(starts, {x = u.pos.x, y = u.pos.y, z = u.pos.z}) end
    g.cache, g.edge_cache = {}, {}
    local _, _, openings = g.explore(g.fort_starts(starts), blocked)
    local best
    for _, o in ipairs(openings or {}) do
        if o.kind == 'surface' then
            local x, y, z = g.unkey(o.inside)
            local shut = false
            for _, e in ipairs(g.GATES.entrances or {}) do
                if g.GATES.closed and g.GATES.closed[e.id] and math.abs(e.z - z) <= 1
                        and math.max(math.abs(e.x - x), math.abs(e.y - y)) <= 3 then shut = true end
            end
            if not shut then return 'open' end
            best = 'shut'
        end
    end
    return best
end
function GAME.map() G().scan(GAME.tick()) end
function GAME.say(text) pcall(function() dfhack.gui.showAnnouncement('AI Overseer: ' .. text, COLOR_LIGHTRED, true) end) end
function GAME.wall(p, strong)
    return (reqscript('ai-builder').qf_try('build', {{x = 0, y = 0, text = strong and 'CW' or 'Cw'}}, p.z, p.x, p.y, false, 1, false))
end
function GAME.standing(p)        -- 'built', 'planned' or nil
    local t = try(function() return reqscript('ai-builder').tile_info(p.x, p.y, p.z) end)
    if t and t.shape == 'WALL' then return 'built' end
    local b = try(dfhack.buildings.findAtTile, xyz2pos(p.x, p.y, p.z))
    if b and try(function() return df.building_type[b:getType()] end) == 'Construction' then return 'planned' end
end
function GAME.bars()
    local n = 0
    pcall(function() for _, it in ipairs(df.global.world.items.other.BAR) do if U().item_free(it) and it.mat_type == 0 then n = n + 1 end end end)
    return n
end
BARS_KEEP = 30

local function near(a, list)
    for _, k in ipairs(list or {}) do
        if math.abs(k.z - a.z) <= 1 and math.max(math.abs(k.x - a.x), math.abs(k.y - a.y)) < APART then return true end
    end
    return false
end

LAST = nil
-- true while invaders are about (the watcher looks often)
function look()
    if not GAME.on() then return false end
    local inv = GAME.invaders()
    if not inv then return true end
    local ways = GAME.ways()
    if not ways then return #inv > 0 end
    local d, t = GAME.load(), GAME.tick()
    if #inv == 0 then
        if d.siege then d.siege, d.cut, d.at, d.due = nil, nil, nil, nil; GAME.save(d) end
        if d.open or #ways.spots == 0 then return false end
        -- quiet: these are the fort's ways in
        local now_, was = {}, {}
        for _, w in ipairs(ways.spots) do table.insert(now_, ('%d,%d,%d'):format(w.x, w.y, w.z)) end
        for _, w in ipairs(d.known or {}) do table.insert(was, ('%d,%d,%d'):format(w.x, w.y, w.z)) end
        table.sort(now_); table.sort(was)
        if table.concat(now_, ' ') ~= table.concat(was, ' ') then
            d.known = {}
            for _, w in ipairs(ways.spots) do table.insert(d.known, {x = w.x, y = w.y, z = w.z}) end
            GAME.save(d)
        end
        return false
    end
    if d.open then return true end
    if not d.siege or t < d.siege then                -- the first look with invaders: the ways in as they are now
        GAME.map()
        ways = GAME.ways()
        d.siege, d.known, d.mapped, d.cut, d.at, d.due = t, {}, nil, {}, {}, nil
        for _, w in ipairs(ways and ways.spots or {}) do table.insert(d.known, {x = w.x, y = w.y, z = w.z}) end
        GAME.save(d)
        return true
    end
    if #(d.known or {}) == 0 then return true end
    d.cut, d.at = d.cut or {}, d.at or {}
    for _, p in ipairs(GAME.cuts()) do
        if #d.cut < CUTS_MAX and not near(p, d.cut) then table.insert(d.cut, {x = p.x, y = p.y, z = p.z}); GAME.save(d) end
        local had = false
        for _, q in ipairs(d.at) do had = had or q.x == p.x and q.y == p.y and q.z == p.z end
        if not had then
            if #d.at >= CUTS_MAX then table.remove(d.at, 1) end
            table.insert(d.at, {x = p.x, y = p.y, z = p.z}); GAME.save(d)
        end
    end
    -- (0.112 review) the tunnel's mouth was through first, was mapped, and AGAIN hid the last tile for a day
    for i = #d.at, 1, -1 do if GAME.solid(d.at[i]) == false then table.remove(d.at, i); d.due = true; GAME.save(d) end end
    local through = false                            -- one of those they cut is a wall no more
    for _, p in ipairs(d.cut) do through = through or GAME.solid(p) == false end
    local new, gates_shut
    local function fresh()
        for _, w in ipairs(GAME.ways().spots) do
            if not w.sealed and not w.deep_road and not near(w, d.known) and (gates_shut or near(w, d.cut)) then new = new or w end
        end
    end
    local home, hole = GAME.home(), false
    for _, v in ipairs(inv) do if home and v.group == home and not v.inside then hole = true end end
    for _, w in ipairs(ways.spots) do if near(w, d.known) and not w.shut then hole = false end end
    gates_shut = hole
    if hole or through or d.due then
        fresh()                                      -- (mapped by somebody else meanwhile)
        if not new and not (d.mapped and t >= d.mapped and t - d.mapped < (d.due and SOON or AGAIN)) then
            GAME.map()
            d.mapped, d.due = t, nil
            fresh()
            LAST = {tick = t, found = new ~= nil}
            GAME.save(d)
        end
    end
    if new then
        d.open = {x = new.x, y = new.y, z = new.z, tick = t, tiles = new.tiles}
        GAME.save(d)
        GAME.say(('a new way into the fort at x%d y%d z%d: dug or broken by those outside'):format(new.x, new.y, new.z))
    end
    return true
end

function mend(dry)
    local d = GAME.load()
    local o = d.open
    if not o then return {ok = false, rejected = true, error = 'no wall was opened'} end
    local inv = GAME.invaders()
    if not inv or #inv > 0 then return {ok = false, rejected = true, waiting = true, error = 'invaders are about: nobody walls it up now'} end
    if #o.tiles > MEND_MAX or (o.tries or 0) >= MEND_TRIES then
        if not dry then d.open, d.known = nil, nil; GAME.save(d) end      -- (a way in like any other from now on: the gates' rules)
        return {ok = false, rejected = true, given_up = true, error = #o.tiles > MEND_MAX and 'the hole is too wide to wall up: a gate goes further in'
            or 'the game takes no wall there: a gate goes there'}
    end
    if not o.begun and not dry then
        GAME.map()                   -- (is it still a way in, and the same one?)
        local there
        for _, w in ipairs((GAME.ways() or {}).spots or {}) do     -- (widened, its first tile may lie far off)
            local same = near(w, {o})
            for _, p in ipairs(w.tiles) do same = same or p.x == o.x and p.y == o.y and p.z == o.z end
            if same then there = w end
        end
        if not there or there.sealed then
            d.open, d.known = nil, nil
            GAME.save(d)
            return {ok = false, rejected = true, given_up = true, error = there and 'it has a gate now' or 'the hole is a way in no more'}
        end
        o.tiles = #there.tiles > 0 and there.tiles or o.tiles
        GAME.save(d)                 -- (mend reads it from the save again)
        if #o.tiles > MEND_MAX then return mend(dry) end
    end
    local out = GAME.way_out(o.tiles)
    if out == nil then
        if not dry then d.open, d.known = nil, nil; GAME.save(d) end      -- (the gates' rules may have it)
        return {ok = false, rejected = true, given_up = true, error = 'it is the fort\'s only way out: it stays, a gate goes there'}
    elseif out == 'shut' then
        return {ok = false, rejected = true, waiting = true, error = 'the fort\'s other gates are still shut: they open first'}
    end
    local want, planned = {}, 0
    for _, p in ipairs(o.tiles) do
        local s = GAME.standing(p)
        if not s then table.insert(want, p) elseif s == 'planned' then planned = planned + 1 end
    end
    if #want == 0 and planned > 0 then return {ok = false, rejected = true, waiting = true, error = planned .. ' wall(s) being built'} end
    if #want == 0 then
        if not dry then d.open, d.known, d.mended = nil, nil, GAME.tick(); GAME.save(d); GAME.map() end
        return {ok = true, dry_run = dry or nil, stage = 'mended'}
    end
    if dry then return {ok = true, dry_run = true, walls = #want} end
    local strong, n = GAME.bars() >= BARS_KEEP + #want, 0
    for _, p in ipairs(want) do if GAME.wall(p, strong) or strong and GAME.wall(p, false) then n = n + 1 end end
    o.begun = true
    if n < #want then o.tries = (o.tries or 0) + 1 end
    GAME.save(d)
    return {ok = n > 0, walls = n, reinforced = strong and n > 0 or nil, error = n == 0 and 'the game would not place the walls' or nil}
end

function report()
    local d = GAME.load()
    local o = d.open
    return {open = o and {x = o.x, y = o.y, z = o.z, tick = o.tick, tiles = #o.tiles} or nil, known = d.known and #d.known or 0,
            mended = d.mended, last = LAST}
end

WATCH, TIMER = WATCH or 0, TIMER or nil
function ensure()
    if TIMER ~= nil and try(dfhack.timeout_active, TIMER) ~= nil then return end
    WATCH = WATCH + 1
    local mine = WATCH
    local function beat()
        if mine ~= WATCH then return end
        local ok, busy = pcall(look)
        TIMER = dfhack.timeout(ok and busy and LOOK or CALM, 'ticks', beat)
    end
    TIMER = dfhack.timeout(LOOK, 'ticks', beat)
end
function unload() WATCH, TIMER, LAST = WATCH + 1, nil, nil end
