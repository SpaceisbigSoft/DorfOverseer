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
--   (0.113) mend(dry, true) (the brain's defence_mend_fast_on). The bench's first hole (25 Dec 2026) stood open 10 days
--             after the last goblin: 3 days "the other gates are still shut", then a reinforced wall (two stones and a
--             bar, of a kind no fort had built) nobody hurried for 14 days or more. Fast: the gates the watcher itself holds
--             shut are a way out (it opens them again), one plain wall a tile, no smoothing mark left under it, its job
--             before other work; looked at every LOOK ticks (hurry) until it stands, placed anew each LATE ticks.
--   report()  {open = {x, y, z, tick, tiles, begun, planned, late, why}, known, mended, last}
--@ module = true

KEY = 'ai-overseer/defence-breach'
LOOK, CALM = 100, 600
AGAIN = 1200                  -- between two mappings of a siege in which nothing new was found
APART = 5                     -- tiles from every known way in: another one
MEND_MAX = 8                  -- tiles walled; a wider hole is the gates' rules' (a line further in)
MEND_TRIES = 4
CUTS_MAX = 40
LATE_MAX = 7                  -- so often placed anew and nobody built it: the gates' rules have the hole
LATE = 1200                   -- a wall placed so long ago and not built: taken off and placed again, a fresh job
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
-- how a way in stands: 'open', 'shut' (by us, and ours to open again), 'held' (a piece of it is shut and not ours to
-- open: the player's, the cavern seal's, or a bridge no lever works). Its own pieces: one open lets a dwarf through;
-- the gatehouse's outer ones each stand in the way
function GAME.gate_of(e)
    local g = G()
    local booked, mine = g.GATES.closed ~= nil and g.GATES.closed[e.id] == true, type(g.GATES.mine) == 'table' and g.GATES.mine or {}
    local function piece(p)
        local b = not p.well_shaft and df.building.find(p.id)
        local shut = b and g.piece_shut(p, b)
        if not b or shut == false then return 'open' end
        if shut == nil then return 'held' end                                -- (not read: never taken as a way out)
        local ours = mine[p.id] or booked and g.ai_piece(e, p)
        return ours and (p.kind ~= 'bridge' or p.lever_id) and 'shut' or 'held'
    end
    local best
    for _, p in ipairs(e.equipment or {}) do
        local s = piece(p)
        if s == 'open' or not best or best == 'held' then best = s end
    end
    for _, p in ipairs(e.outer or {}) do
        local s = piece(p)
        if s == 'held' or s == 'shut' and best ~= 'held' then best = s end
    end
    if booked and best ~= 'held' then best = 'shut' end                    -- (booked as shut: open only when the watcher says so)
    if best == 'shut' and g.sealed_entrance(e) then best = 'held' end
    return best or 'open'
end
-- with these tiles walled, can the citizens still get out to open ground? 'open', 'shut' (by a gate that is shut
-- now and ours to open), 'held' (only by one that is not ours to open), or nil: no other way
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
            local s = 'open'
            for _, e in ipairs(g.GATES.entrances or {}) do
                if e.kind ~= 'cavern' and math.abs(e.z - z) <= 1 and math.max(math.abs(e.x - x), math.abs(e.y - y)) <= 3 then
                    local now_ = GAME.gate_of(e)
                    if now_ == 'held' or now_ == 'shut' and s == 'open' then s = now_ end
                end
            end
            if s == 'open' then return 'open' end
            best = best == 'shut' and 'shut' or s
        end
    end
    return best
end
function GAME.map() G().scan(GAME.tick()) end
function GAME.say(text) pcall(function() dfhack.gui.showAnnouncement('AI Overseer: ' .. text, COLOR_LIGHTRED, true) end) end
local function construction_at(p)
    local b = try(dfhack.buildings.findAtTile, xyz2pos(p.x, p.y, p.z))
    if b and try(function() return df.building_type[b:getType()] end) == 'Construction' then return b end
end
function GAME.wall(p, strong)    -- (p.b: the building placed here by us; only such a one is ever hurried or taken off)
    local ok = reqscript('ai-builder').qf_try('build', {{x = 0, y = 0, text = strong and 'CW' or 'Cw'}}, p.z, p.x, p.y, false, 1, false)
    local b = ok and construction_at(p)
    p.b = b and b.id or nil
    return ok
end
function GAME.standing(p)        -- 'built', 'planned' (a wall, ours or not) or nil (a floor or stair planned there is no wall)
    local t = try(function() return reqscript('ai-builder').tile_info(p.x, p.y, p.z) end)
    if t and t.shape == 'WALL' then return 'built' end
    local b = construction_at(p)
    local kind = b and try(function() return df.construction_type[b:getSubtype()] end)
    if b and (p.b and b.id == p.b or kind == 'Wall' or kind == 'ReinforcedWall') then return 'planned' end
end
local function planned_at(p)     -- our unbuilt wall there and its job
    local b = construction_at(p)
    if not b or not p.b or b.id ~= p.b then return nil end
    for _, j in ipairs(b.jobs) do
        if df.job_type[j.job_type] == 'ConstructBuilding' then return b, j end
    end
    return b
end
-- the smoothing marks off this tile (DFHack's suspendmanager holds a wall for them, and ai-feat-marks leaves walls out)
function GAME.unmark(p)
    local b = planned_at(p)
    if b then try(function() reqscript('ai-feat-marks').clear_under(b) end) end
    try(function() reqscript('ai-builder-rooms-walls').clear_smooth(p.x, p.y, p.z) end)
end
-- the jobs of these walls let go and before other work; what holds them: 'building', 'taken', 'suspended' or 'no job'
function GAME.first(tiles)
    local jobs, why = {}, nil
    for _, p in ipairs(tiles) do
        local b, j = planned_at(p)
        if not b and construction_at(p) then why = 'somebody else plans something there'
        elseif b and not j then why = 'no job'
        elseif j then
            local by = try(dfhack.job.getWorker, j)
            -- (0.118v) held till buildingplan finds its stone: let go without, DF takes the wall's plan away
            if j.flags.suspend and not by and try(function() return reqscript('ai-builder').is_planned(b) end) == true then
                why = why or 'no stone yet'
            elseif j.flags.suspend and not by then j.flags.suspend = false; why = why or 'suspended' end
            why = why or by and 'building' or 'nobody has come'
            table.insert(jobs, j)
        end
    end
    if #jobs > 0 then try(function() reqscript('ai-feat-donow').want('holes', jobs, {whole = true}) end) end
    return why
end
function GAME.building(p) local _, j = planned_at(p); return j ~= nil and try(dfhack.job.getWorker, j) ~= nil end      -- somebody has this very wall in hand
function GAME.take_off(p) local b = planned_at(p); return b ~= nil and try(dfhack.buildings.deconstruct, b) == true end     -- (false: it stands still)
function GAME.halted() return try(function() return reqscript('ai-status').is_halted() end) == true end
function GAME.bars()
    local n = 0
    pcall(function() for _, it in ipairs(df.global.world.items.other.BAR) do if U().item_free(it) and it.mat_type == 0 then n = n + 1 end end end)
    return n
end
BARS_KEEP = 30

-- Planned reinforced walls can still be waiting for a bar from buildingplan.
function reinforcement_spare()
    local pending = 0
    for _, b in ipairs(df.global.world.buildings.all) do
        if df.building_type[b:getType()] == 'Construction'
            and df.construction_type[b:getSubtype()] == 'ReinforcedWall'
            and b:getBuildStage() < b:getMaxBuildStage() then
            pending = pending + 1
        end
    end
    return math.max(0, GAME.bars() - BARS_KEEP - pending)
end

WAY_AGAIN, MORE_MAX = 600, 3
HELD = 'the fort\'s other gate is shut and not the AI\'s to open'

local function near(a, list)
    for _, k in ipairs(list or {}) do
        if math.abs(k.z - a.z) <= 1 and math.max(math.abs(k.x - a.x), math.abs(k.y - a.y)) < APART then return true end
    end
    return false
end

-- (0.118) this hole is done with: the next one cut in the same siege has its turn, the ways in as they were before it
-- kept till then. Only the first was ever written down, and the second became an ordinary way in the day after
local function next_hole(d)
    d.open = table.remove(d.more or {}, 1)
    if not d.open then d.known, d.more = nil, nil end
end

local function closed(d)
    next_hole(d)
    d.mended = GAME.tick()
    GAME.save(d)
    GAME.map()
end

local function unwalled(tiles)   -- is there one with no wall on it, planned or built?
    for _, p in ipairs(tiles) do if not GAME.standing(p) then return true end end
    return false
end

-- the hole left to the gates' rules, a way in like any other: what we planned there comes off, but one in a dwarf's hands
-- (0.118; all: that one too, it would shut the fort's last way out)
local function strip(tiles, all)
    for _, p in ipairs(tiles) do
        if GAME.standing(p) == 'planned' and (all or not GAME.building(p)) then GAME.take_off(p) end
    end
end
local function hand_over(d, all)
    strip(d.open.tiles, all)
    next_hole(d)
    GAME.save(d)
end

-- (0.113) the walls of a hole being closed, seen to in the game itself: the brain's looks stood 1,300 ticks apart, and
-- three answers of "being built" put its next one off by days
function hurry(d)
    local o, t, left = d.open, GAME.tick(), {}
    if not o.placed or t < o.placed then o.placed = t; GAME.save(d) end
    for _, p in ipairs(o.tiles) do if GAME.standing(p) ~= 'built' then table.insert(left, p) end end
    if #left == 0 then closed(d) return end
    if GAME.halted() then return end
    if t - o.placed >= LATE then
        local gone, busy = 0, false
        for _, p in ipairs(left) do busy = busy or GAME.building(p) end
        if not busy then o.late = (o.late or 0) + 1 end
        if (o.late or 0) >= LATE_MAX then hand_over(d) return end
        for _, p in ipairs(left) do
            if GAME.standing(p) == 'planned' and not GAME.building(p) and GAME.take_off(p) then gone = gone + 1 end
        end
        o.placed = t
        GAME.save(d)
        if gone > 0 then return end                                  -- (the tile is free at the next look)
    end
    local n, no = 0, 0
    -- (is there another way out yet? it was asked days ago. 0.118: with every wall ordered too, twice a day: the other way
    -- may go while they are built, and they were hurried on all the same)
    local bare = unwalled(left)
    if bare or not (o.way_at and t >= o.way_at and t - o.way_at < WAY_AGAIN) then
        if not bare then o.way_at = t; GAME.save(d) end
        local out = GAME.way_out(o.tiles)
        if out == nil then hand_over(d, true) return end
        if out == 'held' then
            -- (0.118) every wall ordered already: they come off again, or the last of them shuts the fort's only way out
            -- (one in a dwarf's hands too, and with another tile bare; asked again at the next look: one may stand still)
            strip(left, true)
            if o.why ~= HELD or o.way_at then o.why, o.way_at = HELD, nil; GAME.save(d) end
            return
        end
    end
    for _, p in ipairs(left) do
        GAME.unmark(p)
        if not GAME.standing(p) then if GAME.wall(p, false) then n = n + 1 else no = no + 1 end end
    end
    if no > 0 and not (o.no_at and t >= o.no_at and t - o.no_at < SOON) then      -- (a tile that takes no wall: not asked for ever)
        o.tries, o.no_at = (o.tries or 0) + 1, t
        if o.tries >= MEND_TRIES then hand_over(d) return end                      -- (as mend: the gates' rules have it)
        GAME.save(d)
    elseif no == 0 and o.tries then o.tries = nil; GAME.save(d) end                -- (it was for a moment only)
    if n > 0 then GAME.save(d) end                                   -- (o.placed stays: a wall the game drops again and again is late too)
    local why = GAME.first(left)
    if o.why ~= why then o.why = why; GAME.save(d) end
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
        if d.open and d.open.fast then hurry(d) return d.open ~= nil end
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
    if d.open and #(d.more or {}) >= MORE_MAX then return true end
    if not d.siege or t < d.siege then                -- the first look with invaders: the ways in as they are now
        GAME.map()
        ways = GAME.ways()
        d.siege, d.known, d.mapped, d.cut, d.at, d.due = t, {}, nil, {}, {}, nil
        d.based = ways ~= nil and #ways.spots > 0 or nil       -- (0.118) mapped: all of them the old hole's own is an answer too
        for _, w in ipairs(ways and ways.spots or {}) do
            -- (0.118) a hole of the last siege, not walled yet, is no way in of the fort's own; what is cut in this one is seen too
            if not (d.open and (near(w, {d.open}) or near(w, d.open.tiles) or near(w, d.more))) then
                table.insert(d.known, {x = w.x, y = w.y, z = w.z})
            end
        end
        GAME.save(d)
        return true
    end
    if #(d.known or {}) == 0 and not d.based then return true end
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
            if not w.sealed and not w.deep_road and not near(w, d.known) and not (d.open and (near(w, {d.open}) or near(w, d.open.tiles) or near(w, d.more)))
                    and (gates_shut or near(w, d.cut)) then new = new or w end
        end
    end
    local home, hole = GAME.home(), false
    for _, v in ipairs(inv) do if home and v.group == home and not v.inside then hole = true end end
    for _, w in ipairs(ways.spots) do if near(w, d.known) and not w.shut then hole = false end end
    if d.open then hole = false end                  -- (he may be in by the first one: only what is cut tells of a second)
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
        local o = {x = new.x, y = new.y, z = new.z, tick = t, tiles = new.tiles}
        if d.open then d.more = d.more or {}; table.insert(d.more, o) else d.open = o end
        GAME.save(d)
        GAME.say(('a new way into the fort at x%d y%d z%d: dug or broken by those outside'):format(new.x, new.y, new.z))
    end
    return true
end

function mend(dry, fast)
    local d = GAME.load()
    local o = d.open
    if not o then return {ok = false, rejected = true, error = 'no wall was opened'} end
    local inv = GAME.invaders()
    if not inv or #inv > 0 then return {ok = false, rejected = true, waiting = true, error = 'invaders are about: nobody walls it up now'} end
    if #o.tiles > MEND_MAX or (o.tries or 0) >= MEND_TRIES then
        if not dry then next_hole(d); GAME.save(d) end      -- (a way in like any other from now on: the gates' rules)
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
            next_hole(d)
            GAME.save(d)
            return {ok = false, rejected = true, given_up = true, error = there and 'it has a gate now' or 'the hole is a way in no more'}
        end
        o.tiles = #there.tiles > 0 and there.tiles or o.tiles
        GAME.save(d)                 -- (mend reads it from the save again)
        if #o.tiles > MEND_MAX then return mend(dry, fast) end
    end
    local out = GAME.way_out(o.tiles)
    if out == nil then
        if not dry then hand_over(d, true) end      -- (the gates' rules may have it; 0.118: what we planned there comes off)
        return {ok = false, rejected = true, given_up = true, error = 'it is the fort\'s only way out: it stays, a gate goes there'}
    elseif out == 'held' and unwalled(o.tiles) then
        return {ok = false, rejected = true, waiting = true, error = HELD .. ': the hole stays till it is open'}
    elseif out == 'shut' and not fast then
        return {ok = false, rejected = true, waiting = true, error = 'the fort\'s other gates are still shut: they open first'}
    end
    local want, planned = {}, 0
    for _, p in ipairs(o.tiles) do
        local s = GAME.standing(p)
        if not s then table.insert(want, p) elseif s == 'planned' then planned = planned + 1 end
    end
    if #want == 0 and planned > 0 then return {ok = false, rejected = true, waiting = true, error = planned .. ' wall(s) being built'} end
    if #want == 0 then
        if not dry then closed(d) end
        return {ok = true, dry_run = dry or nil, stage = 'mended'}
    end
    if dry then return {ok = true, dry_run = true, walls = #want} end
    local strong, n = not fast and GAME.bars() >= BARS_KEEP + #want, 0
    if fast then for _, p in ipairs(want) do GAME.unmark(p) end end
    for _, p in ipairs(want) do if GAME.wall(p, strong) or strong and GAME.wall(p, false) then n = n + 1 end end
    o.begun = true
    if n < #want then o.tries = (o.tries or 0) + 1 end
    if fast and n > 0 then o.fast, o.placed = true, GAME.tick() end
    GAME.save(d)
    if o.fast then GAME.first(o.tiles); ensure(true) end
    return {ok = n > 0, walls = n, reinforced = strong and n > 0 or nil, error = n == 0 and 'the game would not place the walls' or nil}
end

function report()
    local d = GAME.load()
    local o = d.open
    return {open = o and {x = o.x, y = o.y, z = o.z, tick = o.tick, tiles = #o.tiles, begun = o.begun, placed = o.placed,
            fast = o.fast, late = o.late, why = o.why, more = d.more and #d.more or nil} or nil, known = d.known and #d.known or 0,
            mended = d.mended, last = LAST}
end

WATCH, TIMER = WATCH or 0, TIMER or nil
function ensure(now_)              -- now_: the next look in LOOK ticks, not in what is left of CALM
    if not now_ and TIMER ~= nil and try(dfhack.timeout_active, TIMER) ~= nil then return end
    WATCH = WATCH + 1
    local mine = WATCH
    local function beat()
        if mine ~= WATCH then return end
        local ok, busy = (dfhack.ai_watched or pcall)(function() return look() end, 'breach')
        TIMER = dfhack.timeout(ok and busy and LOOK or CALM, 'ticks', beat)
    end
    TIMER = dfhack.timeout(LOOK, 'ticks', beat)
end
function unload() WATCH, TIMER, LAST = WATCH + 1, nil, nil end
