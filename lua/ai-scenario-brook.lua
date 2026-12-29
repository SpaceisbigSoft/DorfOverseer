-- ai-scenario-brook (0.118): the cistern fed by a brook one tile wide (water_brook_on), on a fort with no brook in reach (fort B's
-- runs 104 tiles off). brain/scenario_brook.py judges it.
--
-- Called by ai-feat-scenario alone, which refuses every fort but a marked copy of the bench's own.
--
--   brook {quick = true}
--     A brook's bed, one tile wide and LONG tiles long, laid into whole rock at a fort level or up to four over it, NEAR to FAR
--     tiles from the fort's middle, full of water and kept full (it runs). Then the bridge's own actions as the brain asks them: the
--     water survey, which finds it or does not, its cistern plan, the cistern's first step. From there on the overseer
--     builds, links, opens and fills it. quick: what is marked for it is dug by DFHack, as in the works' scenes.
--     What it can't show: the push of a river that falls from higher up (nothing runs into this bed but the bench's own water).
--   brook {edge = true, x, y, z, dir = 'y'}
--     (0.119) The bed on the last tiles of a map block (16 x 16), the fort across the edge, so that the plug lies in the next block: DF
--     moves still water only in a block that is awake, and digging the plug wakes the plug's block alone (28 Dec: 0/7 for 68 days with the
--     water on x63, the plug on x64). x, y, z: that very bed first, if it is whole rock; else, and with edge alone, the nearest such one.
--     (0.119 n5) Which of the bed's sides the plan takes is the search's choice (29 Dec: its south end, x63 y156 and the plug y157, both
--     in one block). So where the plan's plug lies in the water's block, the brook is led on along the planned tunnel up to the next
--     block's edge and the survey begun again, GROWS times at most; no edge on its way: void at once, not after 80 days.
-- The record: {x, y, z, dir, edge (asked for), grown (tiles it was led on), box = {x1, y1, z1, x2, y2, z2} (all of the work), plug, water = {x, y, z} (the plan's), across (these two lie in two blocks), phase = 'survey' | 'step' | 'build', source, why, none, rise, tunnel, stage, stages = {stage = tick},
--   depth, most, gate, leak, high_at (water on the well's level), hurt, begun_at, done_at, gone_at (the AI gave it up), topped}
--@ module = true

LONG, NEAR, FAR, UP = 30, 12, 40, 4
SECONDS, BEAT = 4, 50
LEVELS = 6                      -- the busiest fort levels tried: the AI's own search for a cistern takes so many (CISTERN_LEVELS)
TURN = TURN or 0               -- (0.118) the level the next asking begins with, when this one's time ran out
FROM = FROM or nil             -- (0.118o) {z, r}: and how far out it had come there, or a level that takes longer than one asking is begun anew for ever
TUNNEL, REACH = 40, 60          -- the search's: nothing further off is looked at (the caverns' lake, the real brook)
ASKS_MAX = 600                  -- askings of the survey and its plan at most
FULL = 7
GROWS, WAY_MIN = 3, 6           -- (0.119 n5) the brook led on so often; so many tiles of tunnel are left to it (gate, plug)
EARLY = {dig = true, digging = true}      -- a cistern at these has moved no water yet: its plug is still rock

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end
local function reject(why) return {ok = false, rejected = true, error = why} end

-- == The game (tests replace GAME's functions) ==

GAME = {}
function GAME.now() return df.global.cur_year * 403200 + df.global.cur_year_tick end
function GAME.tile(x, y, z) return reqscript('ai-builder').tile_info(x, y, z) end
function GAME.folk() return reqscript('ai-waterworks').citizens() or {} end
function GAME.data() return reqscript('ai-builder').cistern_data() end
function GAME.unmark(list)
    local W = reqscript('ai-waterworks')
    W.undesignate(list)
    W.cancel_dig_jobs(list)
end
function GAME.retire(why) return reqscript('ai-builder').cistern_retire(false, why) end
function GAME.status() return reqscript('ai-builder').cistern_status() end
function GAME.survey(a) return reqscript('ai-bridge').act_survey_water(a) end
function GAME.step(a) return reqscript('ai-bridge').act_cistern_step(a) end
function GAME.dig(c) return reqscript('ai-scenario-works').dig_quick(reqscript('ai-waterworks'), c) end
-- (0.118y) the floodgate and mechanisms, as the works' scenes have them: on 27 Dec it stood 55 of its 80 days at 'building'
function GAME.parts()
    local X = reqscript('ai-scenario-works')
    return X.lay_parts(reqscript('ai-waterworks'))
end
-- a tile of rock made the brook's bed, seen
function GAME.bed(c)
    local b = dfhack.maps.getTileBlock(c.x, c.y, c.z)
    b.tiletype[c.x % 16][c.y % 16] = df.tiletype.BrookN
    b.designation[c.x % 16][c.y % 16].hidden = false
    dfhack.maps.enableBlockUpdates(b, true, true)
end
function GAME.water(c)
    reqscript('modtools/spawn-liquid').spawnLiquid(xyz2pos(c.x, c.y, c.z), FULL, df.tile_liquid.Water)
end
function GAME.begin(scene, fn, T) return reqscript('ai-scenario-scenes').begin_scene('brook', scene, BEAT, fn, T) end

-- == Where ==

local function whole(t)
    return t ~= nil and t.shape == 'WALL' and not (t.liquid or t.aquifer or t.warm or t.feature or t.building or t.designated)
        and t.material ~= 'CONSTRUCTION' and t.material ~= 'TREE'
end

-- the bed's tiles {{x, y, z}}, whole rock all round it; or nil and why
function bed(a)
    a = a or {}
    local folk, sx, sy, on = GAME.folk(), 0, 0, {}
    if #folk == 0 then return nil, 'no citizens' end
    for _, c in ipairs(folk) do sx, sy, on[c.z] = sx + c.x, sy + c.y, (on[c.z] or 0) + 1 end
    local mx, my, levels, seen = sx // #folk, sy // #folk, {}, {}
    for z in pairs(on) do levels[#levels + 1] = z end
    table.sort(levels, function(a, b) return on[a] > on[b] or on[a] == on[b] and a > b end)
    while #levels > LEVELS do table.remove(levels) end
    local till, looks = os.clock() + SECONDS, 0
    -- (each tile is read once: the beds overlap)
    local function rock(x, y, z)
        local n = (z * 1000 + y) * 1000 + x
        if seen[n] == nil then seen[n] = whole(GAME.tile(x, y, z)) == true end
        return seen[n]
    end
    local function fits(x, y, z, dx, dy)
        for i = -1, LONG do
            for side = -1, 1 do
                for dz = -1, 1 do
                    if not rock(x + i * dx + side * dy, y + i * dy + side * dx, z + dz) then return false end
                end
            end
        end
        return true
    end
    local function laid(x, y, z, dx, dy)
        local out = {}
        for i = 0, LONG - 1 do out[#out + 1] = {x = x + i * dx, y = y + i * dy, z = z} end
        return out
    end
    local ax, ay, az = math.tointeger(a.x), math.tointeger(a.y), math.tointeger(a.z)
    if ax and ay and az then
        local dx = a.dir == 'x' and 1 or 0
        if fits(ax, ay, az, dx, 1 - dx) then return laid(ax, ay, az, dx, 1 - dx) end
        if a.edge ~= true then return nil, ('no whole rock for a brook\'s bed at x%d y%d z%d'):format(ax, ay, az) end
    end
    -- the bed's own row (its x, or its y where it runs along x), and which side of the fort it lies on: the last tile before a block's edge?
    local function edged(v, off) return a.edge ~= true or v % 16 == (off > 0 and 0 or 15) end
    -- (0.118) every level the AI looks for a cistern on, not the busiest alone: over fort B's the halls and the open sky leave no
    -- such run of rock, ten levels further down there is more of it
    for n = 1, #levels do
        local zw = levels[(TURN + n - 1) % #levels + 1]
        for r = FROM and FROM.z == zw and FROM.r or NEAR, FAR, a.edge == true and 1 or 2 do
            for up = 0, UP do
                for off = -LONG, 0, 5 do
                    for _, d in ipairs({{r, off, 0, 1}, {-r, off, 0, 1}, {off, r, 1, 0}, {off, -r, 1, 0}}) do
                        looks = looks + 1
                        if os.clock() > till then
                            TURN, FROM = (TURN + n - 1) % #levels, {z = zw, r = r}
                            return nil, ('no whole rock for a brook\'s bed among %d places looked at, down to level %d of %d: the time ran out'):format(looks, n, #levels)
                        end
                        local x, y, z = mx + d[1], my + d[2], zw + up
                        if x > 1 and y > 1 and edged(d[3] == 0 and x or y, d[3] == 0 and d[1] or d[2]) and fits(x, y, z, d[3], d[4]) then
                            return laid(x, y, z, d[3], d[4])
                        end
                    end
                end
            end
        end
    end
    FROM = nil
    return nil, ('no whole rock for a brook\'s bed %d-%d tiles from the fort\'s middle, by none of its %d busiest levels (%s)'):format(NEAR, FAR, #levels, table.concat(levels, ', '))
end

-- == What is seen ==

-- every tile the AI digs for it: the well's hole, the room, the shaft, the tunnel but for its plug
function digs(p)
    local out, c = {}, p.cistern
    local zi = p.intake_z or c.z
    out[1] = {x = p.well.x, y = p.well.y, z = p.well.z, text = 'h'}         -- (never under somebody)
    for x = c.x1, c.x2 do for y = c.y1, c.y2 do out[#out + 1] = {x = x, y = y, z = c.z, text = 'd'} end end
    if p.shaft then for z = c.z, zi do out[#out + 1] = {x = p.shaft.x, y = p.shaft.y, z = z, text = z > c.z and 'h' or 'd'} end end
    for i = 1, #p.tunnel_path - 1 do out[#out + 1] = {x = p.tunnel_path[i].x, y = p.tunnel_path[i].y, z = zi, text = 'd'} end
    return out
end

-- which plan it is: another one in its place is not the brook's
local function same(p) return ('%s %d,%d,%d'):format(tostring(p.source), p.well.x, p.well.y, p.well.z) end

-- (0.119 n5) true: the plan's plug lies over a block's edge from its water. Else the brook is led on to the edge and the survey begins
-- anew, or s.none says why not
function lead_on(run, s, p)
    local way, z = p.tunnel_path or {}, p.intake_z or p.cistern and p.cistern.z
    local function block(c) return c.x // 16, c.y // 16 end
    local function apart(a, b)
        local ax, ay = block(a)
        local bx, by = block(b)
        return ax ~= bx or ay ~= by
    end
    if not p.water or not way[1] or not z then s.none = 'the plan does not say where its plug lies: the edge asked for is not tried' return false end
    if apart(p.water, way[#way]) then return true end
    local cells = {}
    for i = #way, WAY_MIN + 1, -1 do
        cells[#cells + 1] = {x = way[i].x, y = way[i].y, z = z}
        if apart(way[i], way[i - 1]) then
            if (run.grown or 0) >= GROWS then break end
            run.grown, run.anew = (run.grown or 0) + 1, nil
            for _, c in ipairs(cells) do GAME.bed(c) end
            for _, c in ipairs(cells) do GAME.water(c); run.bed[#run.bed + 1] = c end
            s.grown = (s.grown or 0) + #cells
            return false
        end
    end
    s.none = 'no map block\'s edge on the way from this brook to its cistern: the edge asked for is not tried'
    return false
end

local function ask(run, s, t)
    run.asks = (run.asks or 0) + 1
    if run.asks > ASKS_MAX then s.none = s.none or ('no answer in %d askings: %s'):format(ASKS_MAX, tostring(s.why)) return end
    if s.phase == 'survey' then
        -- (0.119) the first asking begins the survey anew. The overseer's own had read these levels before the bed was laid, twice on
        -- 28 Dec (06:07:08 and 16:16:24, "left 294" and 292, the bed 31 and 14 s later): no brook in it, void. The two goes that began one after it planned
        local r = GAME.survey({brook = true, tunnel = TUNNEL, far_reach = REACH, seconds = 0.3, anew = not run.anew or nil})
        run.anew = true
        if not r.ok then s.why = tostring(r.error):sub(1, 200) return end
        if not r.done then return end
        local c = r.cistern or {}
        s.source, s.considered = c.source, c.considered
        if c.none or not c.source then s.none = 'the survey plans no cistern from it: ' .. tostring(c.why):sub(1, 200)
        elseif c.source ~= 'brook' then s.none = 'the survey plans its cistern from another water: ' .. tostring(c.source)
        elseif s.edge and not lead_on(run, s, c) then return
        else s.phase = 'step' end
        return
    end
    local r = GAME.step({brook = true, tunnel = TUNNEL, far_reach = REACH, prefs = {}})
    local d = GAME.data()
    if d and d.plan then
        s.source, s.rise, s.tunnel = d.plan.source, d.plan.rise, d.plan.tunnel
        if s.source ~= 'brook' then s.none = 'the cistern was begun from another water: ' .. tostring(s.source) return end
        s.phase, s.begun_at, run.plan = 'build', t, same(d.plan)
        note_plug(run, s, d.plan)
        if s.edge and s.across == false then s.none = 'the cistern begun has its plug in the water\'s own map block: the edge asked for is not tried' end
    elseif not r.ok then
        s.why = tostring(r.error):sub(1, 200)
        if not (r.waiting or r.searching) then s.none = 'its first step was refused: ' .. s.why end
    end
end

-- (0.119) the plan's plug and the brook's tile it takes, and whether a block's edge lies between
function note_plug(run, s, p)
    local z = p.intake_z or p.cistern.z
    local b = {x1 = p.well.x, y1 = p.well.y, z1 = p.cistern.z, x2 = p.well.x, y2 = p.well.y, z2 = math.max(p.well.z, z)}
    local function take(x, y) b.x1, b.y1, b.x2, b.y2 = math.min(b.x1, x), math.min(b.y1, y), math.max(b.x2, x), math.max(b.y2, y) end
    for _, c in ipairs(run.bed) do take(c.x, c.y) end
    for _, c in ipairs(p.tunnel_path or {}) do take(c.x, c.y) end
    take(p.cistern.x1, p.cistern.y1)
    take(p.cistern.x2, p.cistern.y2)
    s.box = b
    if not p.plug then return end
    s.plug = {x = p.plug.x, y = p.plug.y, z = z}
    for _, c in ipairs(run.bed) do
        if c.z == z and math.abs(c.x - p.plug.x) + math.abs(c.y - p.plug.y) == 1 then
            s.water = {x = c.x, y = c.y, z = c.z}
            s.across = c.x // 16 ~= p.plug.x // 16 or c.y // 16 ~= p.plug.y // 16
        end
    end
end

function look(run, s)
    local t = GAME.now()
    for _, c in ipairs(run.bed) do
        local w = GAME.tile(c.x, c.y, c.z)
        if not w or not w.liquid or (w.depth or 0) < FULL then GAME.water(c); s.topped = s.topped + 1 end
    end
    if s.none or s.gone_at then return end
    if s.phase ~= 'build' then return ask(run, s, t) end
    local d = GAME.data()
    if not d or not d.plan or same(d.plan) ~= run.plan then s.gone_at = t return end
    local st = GAME.status()
    if s.stage ~= st.stage then s.stage = st.stage; s.stages[st.stage] = s.stages[st.stage] or t end
    s.depth, s.gate, s.most = st.depth, st.gate, math.max(s.most or 0, st.depth or 0)
    s.leak = s.leak or st.leak or st.leak_now
    s.held = st.unsealed_why or st.link_why
    if run.quick and (st.stage == 'dig' or st.stage == 'digging') then for _, c in ipairs(digs(d.plan)) do GAME.dig(c) end end
    if run.quick and st.stage == 'hole' then GAME.dig(digs(d.plan)[1]) end
    -- water on the well's own level, or somebody in the water of its room or way
    local p, wet, own = d.plan, {}, {}
    local way = {table.unpack(digs(p), 2)}                      -- all but the well's hole
    if p.plug then way[#way + 1] = {x = p.plug.x, y = p.plug.y, z = p.intake_z or p.cistern.z} end
    for _, c in ipairs(run.bed) do own[c.x .. ',' .. c.y .. ',' .. c.z] = true end
    -- (0.118d) its way in is water by design: with the brook one level over the room, tunnel and shaft's head lie on the well's own
    -- level, in rock all round (cistern_leak_at leaves them out too; 27 Dec: called a flood at x73 y153, the shaft)
    for _, c in ipairs(way) do own[c.x .. ',' .. c.y .. ',' .. c.z] = true end
    for dx = -3, 3 do for dy = -3, 3 do
        local w = GAME.tile(p.well.x + dx, p.well.y + dy, p.well.z)
        if w and w.liquid and not s.high_at and not own[(p.well.x + dx) .. ',' .. (p.well.y + dy) .. ',' .. p.well.z] then s.high_at, s.high = t, ('x%d y%d z%d'):format(p.well.x + dx, p.well.y + dy, p.well.z) end
    end end
    for _, c in ipairs(way) do wet[c.x .. ',' .. c.y .. ',' .. c.z] = true end
    for _, c in ipairs(GAME.folk()) do
        if wet[c.x .. ',' .. c.y .. ',' .. c.z] then
            local w = GAME.tile(c.x, c.y, c.z)
            if w and w.liquid and (w.depth or 0) >= 4 then s.hurt = s.hurt + 1 end
        end
    end
    if st.stage == 'done' and not s.done_at then s.done_at = t end
end

-- == The op ==

function stage(a, dry, T)
    local g = T.danger_about(false)
    if g then return reject('there is already a threat on the map (' .. T.plain_name(g) .. ')') end
    -- (0.118) one the fort began itself, still being dug, is set aside on the bench's copy: with this scene's own switch on, fort B
    -- began one from the caverns' lake while the scenes before this one waited, and the second go found it there
    local own = GAME.data()
    if own and not EARLY[own.stage] then return reject(('this fort has a cistern under way already (%s)'):format(tostring(own.stage))) end
    local tiles, why = bed(a)
    if not tiles then return reject(why) end
    if dry then return {ok = true, dry_run = true, spot = tiles[1]} end
    if own then
        local marked = digs(own.plan)
        local r = GAME.retire('set aside by the bench')
        if not r.ok then return reject('this fort has a cistern under way already, and it can\'t be set aside: ' .. tostring(r.error)) end
        GAME.unmark(marked)
    end
    for _, c in ipairs(tiles) do GAME.bed(c) end
    for _, c in ipairs(tiles) do GAME.water(c) end
    local mid = tiles[#tiles // 2]
    local w = GAME.tile(mid.x, mid.y, mid.z)
    if not w or w.material ~= 'BROOK' or not w.liquid then return {ok = false, error = 'the brook does not read back as one'} end
    local run = GAME.begin({x = tiles[1].x, y = tiles[1].y, z = tiles[1].z, dir = tiles[1].x == tiles[2].x and 'y' or 'x', edge = a.edge == true or nil, phase = 'survey', stages = {}, hurt = 0, topped = 0}, look, T)
    run.bed, run.quick = tiles, a.quick ~= false
    local n = try(GAME.parts)
    return {ok = true, what = 'brook', units = {}, parts = n, spot = tiles[1], name = ('a brook %d tiles long in the rock'):format(#tiles)}
end
