-- ai-scenario-prey (0.118): where the bench sets a beast down so that it has the prey in its sight.
--
-- The ninth game's beasts were set down 15-25 tiles from a bait they could not see, and wandered: the scenes said nothing of
-- whether a beast comes for an animal it does see. (ai-feat-scenario near_spot, ai-beast-invite spot; the look: ai-beast-stay sees)
--
--   spot(b, g)      for the bait room (b its facts, g the mouth's walk area): PREY_NEAR..PREY_FAR tiles from the animal, in
--                   its sight, away from the gates if it can be; nil: none (the old ring is taken then)
--   in_sight(near)  near = 'drop': a test of a cavern tile, does it see the Drop's bait (its door as if open); nil: not known
--   lead(id)        (0.119) for the gallery (ai-choke): the beast set before its openings once shooters stand behind them
--   alone(T, place)  every surface gate shut and everybody of ours outside fetched in, then place() in the very tick they all stand shut
--   wait_armed(id, pos)  (0.119) the Drop's beast is kept on its tile till the Drop is armed; saw(id): the animal was in its sight then
--@ module = true

PREY_NEAR, PREY_FAR = 9, 14
GATE_FAR = 15              -- tiles from every way in: not at the gate before it is shut
EDGE_MIN = 20
local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end

-- (0.118d) what else of ours lives out there: {x, y, z}, the prey itself left out. The game of 27 Dec set both Cyclopes down 14
-- tiles from the animal and 4 and 1 from a dwarf: they went for the dwarves, and off-duty axe lords killed them in 150 ticks
local function living(prey)
    local out = {}
    for _, u in ipairs(try(function() return df.global.world.units.active end) or {}) do
        local p = u.pos
        local f = try(dfhack.maps.getTileFlags, p.x, p.y, p.z)      -- (0.118q) nil off the map: he is left out, not all of them
        if f and f.outside and (p.x ~= prey.x or p.y ~= prey.y or p.z ~= prey.z) and try(dfhack.units.isAlive, u) and not u.flags1.chained and not u.flags1.caged
                and (try(dfhack.units.isCitizen, u, true) or try(dfhack.units.isTame, u)) then
            table.insert(out, {x = p.x, y = p.y, z = p.z})
        end
    end
    return out
end

local function flat(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) end

-- the best of them all, not the first: the animal the nearest living thing to it, then the farther from the gates, then from the animal
function spot(b, g)
    local a = b.prey_at
    if type(a) ~= 'table' or not g or g <= 0 then return nil end
    local SP, L, BS = reqscript('ai-spawn'), reqscript('ai-last-seen'), reqscript('ai-beast-stay')
    local gates = try(function() return reqscript('ai-bait').GAME.anchors() end) or {}
    local others, best, most = try(living, a) or {}, nil, nil
    for r = PREY_FAR, PREY_NEAR, -1 do
        for dx = -r, r do
            for dy = -r, r, (math.abs(dx) == r) and 1 or 2 * r do
                local p = {x = a.x + dx, y = a.y + dy, z = a.z}
                if (L.edge_distance(p.x, p.y) or 0) >= EDGE_MIN and SP.standable(p.x, p.y, p.z, true)
                        and try(dfhack.maps.getWalkableGroup, xyz2pos(p.x, p.y, p.z)) == g and try(BS.sees, p, a) then
                    local far, n = GATE_FAR, 1000
                    for _, e in ipairs(gates) do far = math.min(far, flat(e, p)) end
                    for _, o in ipairs(others) do if math.max(flat(o, p), math.abs(o.z - p.z)) <= r then n = 0 end end
                    n = n + far * 20 + r
                    if not most or n > most then best, most = p, n end
                end
            end
        end
    end
    return best
end

-- (0.120) Fetch citizens indoors, including those cut off from home when apart is true.
-- The lane supplies its own source check for both selection and the move.
function fetch_in(T, apart, source)
    apart = apart == true
    local ig, folk = T.interior_group(), dfhack.units.getCitizens(true)
    if not ig or ig <= 0 then return nil, 'the fort\'s own walk area could not be read' end
    local kept = apart and T.kept_now and try(T.kept_now) or {}
    local out, tiles = {}, {}
    local function needs_fetch(u)
        if source then return source(u) == true end
        return T.outside(u.pos) ~= false or (apart and T.group(u.pos) ~= ig)
    end
    for _, u in ipairs(folk) do
        if not kept[u.id] and needs_fetch(u) then
            table.insert(out, u)
        end
    end
    for _, u in ipairs(folk) do
        if #tiles < #out and T.outside(u.pos) == false and T.group(u.pos) == ig then
            local seen = {}
            for _, t in ipairs(tiles) do seen[t.x .. ',' .. t.y .. ',' .. t.z] = true end
            for _, t in ipairs(reqscript('ai-spawn').spawn_tiles({x = u.pos.x, y = u.pos.y, z = u.pos.z}, 3)) do
                local k = t.x .. ',' .. t.y .. ',' .. t.z
                if not seen[k] and T.outside(t) == false and (not apart or T.group(t) == ig) then
                    table.insert(tiles, t)
                end
            end
        end
    end
    if #tiles < #out then
        local where = apart and 'outside or cut off' or 'outside'
        return nil, ('%d of ours are %s, %d free tiles inside'):format(#out, where, #tiles)
    end
    for i, u in ipairs(out) do
        if source and not needs_fetch(u) then return nil, T.plain_name(u) .. '\'s source could not be confirmed' end
        T.drop_job(u)
        local t = tiles[i]
        if not try(dfhack.units.teleport, u, xyz2pos(t.x, t.y, t.z))
                or T.outside(u.pos) ~= false or (apart and T.group(u.pos) ~= ig) then
            return nil, T.plain_name(u) .. ' could not be fetched in'
        end
    end
    return #out
end

-- (0.118d) The field cleared for a scene that asks what a beast does at a trap: with dwarves about it goes for them, and soldiers off
-- duty fight what they meet whatever the Rules say (27 Dec: no squad was sent, two axe lords killed both). A marked copy only.
-- -> place()'s answer, or a reject: asked again (the gates take some ticks; hold_shut and hold_result as for `strand`)
function alone(T, place)
    local function reject(why) return {ok = false, rejected = true, error = why} end
    local G, list = T.gates(), {}
    if not G or not G.GATES.scanned then return reject('the entrances are not mapped yet') end
    for _, e in ipairs(G.GATES.entrances or {}) do
        if e.kind ~= 'cavern' then
            if #(e.equipment or {}) == 0 or e.sealed == false then
                return reject(('entrance %s can\'t be shut: our own soldiers would be out at the beast'):format(tostring(e.id)))
            end
            table.insert(list, e)
        end
    end
    if #list == 0 then return reject('no gate to shut') end
    local r, no = T.hold_shut(G, list, function()
        local n, why = fetch_in(T)
        if not n then return reject(why) end
        local got = place()
        got.fetched_in = n
        return got
    end, true)                 -- (0.119) no gate is judged here: one that only waits to be opened is taken as shut
    return r or reject((tostring(no):gsub(': nobody was put out$', '')))
end

function in_sight(near)
    if near ~= 'drop' then return nil end
    return try(function()
        local D, BS = reqscript('ai-drop'), reqscript('ai-beast-stay')
        local s = D.GAME.load().site
        local bait = D.parts(s).bait
        return function(p)
            -- (past the tunnel's far end only: the tunnel itself and the stair see the animal too, on the wrong side of the slab)
            local along = (p.x - s.x) * s.dx + (p.y - s.y) * s.dy
            return along > s.length and try(BS.sees, p, bait, true) == true
        end
    end)
end

-- (0.119) The gallery's beast. 28 Dec, both runs: 7 and 8 shooters stood there for 14 days and the beast was never in the tunnel. It
-- wanders with nothing in its sight, and no tile of a cavern sees into the gallery, the way's door open or not: whether bolts kill it
-- was never asked. So the scene sets it on the tunnel's tile before the middle opening, once shooters have stood there LEAD_LOOKS looks
-- in a row, the drawbridge up; again after LEAD_REST looks if it is out of the tunnel, LEAD_MAX times. A marked copy only.
LEAD_BEAT, LEAD_LOOKS, LEAD_REST, LEAD_MAX = 100, 3, 24, 4
LED = LED or {}            -- {id, n = times set there, men = looks in a row with shooters, rest}
LG = {}                    -- (tests replace these)
function LG.halted() return reqscript('ai-status').is_halted() end
function LG.beast(id)
    local u = df.unit.find(id)
    if u and dfhack.units.isActive(u) and not dfhack.units.isDead(u) and not u.flags1.caged then return u end
end
function LG.group(p) return dfhack.maps.getWalkableGroup(xyz2pos(p.x, p.y, p.z)) end
function LG.inside() return reqscript('ai-feat-scenario').TOOLS.interior_group() end
function LG.move(u, p) return reqscript('ai-beast-stay').lead(u, p) end
function LG.later(f) dfhack.timeout(LEAD_BEAT, 'ticks', f) end

-- one look: true while it goes on
function lead_look()
    local C, u = reqscript('ai-choke'), LG.beast(LED.id)
    if not u or LED.n >= LEAD_MAX then return false end
    LED.rest = LED.rest - 1
    if LG.halted() ~= false or not C.holds() then LED.men = 0 return true end
    local s, way = C.GAME.load().site, C.GAME.way()
    local gallery, tunnel = {}, {}
    local function add(t, c) t[('%d,%d,%d'):format(c.x, c.y, c.z)] = true end
    for _, c in ipairs(C.parts(s).gallery) do add(gallery, c) end
    for i = 1, #way.plan.tunnel do add(tunnel, C.cell(s, i, 0)) end
    LED.men = C.GAME.gunners(gallery) > 0 and LED.men + 1 or 0
    if LED.men < LEAD_LOOKS or LED.rest > 0 or tunnel[('%d,%d,%d'):format(u.pos.x, u.pos.y, u.pos.z)] then return true end
    local at, ig = C.cell(s, 3, 0), LG.inside()
    local g = LG.group(at)
    -- (never on the fort's own walk ground, nor beside one of ours in the tunnel)
    if not ig or ig <= 0 or not g or g == 0 or g == ig or C.GAME.folk(tunnel) ~= 0 then return true end
    if LG.move(u, at) then LED.n, LED.rest = LED.n + 1, LEAD_REST end
    return true
end

function lead(id)
    local mine = {id = id, n = 0, men = 0, rest = 0}
    LED = mine
    local function beat()
        if LED ~= mine then return end
        local ok, more = pcall(lead_look)
        if not ok then LED.error = tostring(more):sub(1, 200) end
        if not ok or more then LG.later(beat) end
    end
    LG.later(beat)
end
-- (0.119) The Drop is armed, its animal set and its door opened only once a beast is below: some 30 ticks after this one is set down
-- (28 Dec). By then it had gone one and two tiles, and the line of sight through the tunnel is one to three wide. So it stands on its tile until
-- the Drop is armed, WAIT_MAX ticks at most; from then on it does as it likes. An asking runs no part anew: WAITS is kept
WAIT_BEAT, WAIT_MAX = 5, 2400
WAITS = WAITS or {}
function wait_armed(id, pos)
    local r = {left = WAIT_MAX}
    WAITS[id] = r
    local function beat()
        if WAITS[id] ~= r or dfhack.isMapLoaded() ~= true then return end
        local u = df.unit.find(id)
        if not u or dfhack.units.isDead(u) or u.flags1.caged then return end
        local D, BS = reqscript('ai-drop'), reqscript('ai-beast-stay')
        local d = D.GAME.load()
        if u.pos.x ~= pos.x or u.pos.y ~= pos.y or u.pos.z ~= pos.z then BS.move(u, pos) end
        if d.armed then
            r.saw = try(BS.sees, u.pos, D.parts(d.site).bait)
            return
        end
        r.left = r.left - WAIT_BEAT
        if r.left > 0 then dfhack.timeout(WAIT_BEAT, 'ticks', beat) end
    end
    beat()
end
function saw(id) return WAITS[id] and WAITS[id].saw end
