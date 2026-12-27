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
-- The record: {x, y, z, dir, phase = 'survey' | 'step' | 'build', source, why, none, rise, tunnel, stage, stages = {stage = tick},
--   depth, most, gate, leak, high_at (water on the well's level), hurt, begun_at, done_at, gone_at (the AI gave it up), topped}
--@ module = true

LONG, NEAR, FAR, UP = 30, 12, 40, 4
SECONDS, BEAT = 2, 50
TUNNEL, REACH = 40, 60          -- the search's: nothing further off is looked at (the caverns' lake, the real brook)
ASKS_MAX = 600                  -- askings of the survey and its plan at most
FULL = 7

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
function GAME.status() return reqscript('ai-builder').cistern_status() end
function GAME.survey(a) return reqscript('ai-bridge').act_survey_water(a) end
function GAME.step(a) return reqscript('ai-bridge').act_cistern_step(a) end
function GAME.dig(c) return reqscript('ai-scenario-works').dig_quick(reqscript('ai-waterworks'), c) end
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
function bed()
    local folk, sx, sy, on = GAME.folk(), 0, 0, {}
    if #folk == 0 then return nil, 'no citizens' end
    for _, c in ipairs(folk) do sx, sy, on[c.z] = sx + c.x, sy + c.y, (on[c.z] or 0) + 1 end
    local mx, my, zw = sx // #folk, sy // #folk, nil
    for z, n in pairs(on) do if not zw or n > on[zw] or n == on[zw] and z > zw then zw = z end end
    local till, looks = os.clock() + SECONDS, 0
    local function fits(x, y, z, dx, dy)
        for i = -1, LONG do
            for side = -1, 1 do
                for dz = -1, 1 do
                    if not whole(GAME.tile(x + i * dx + side * dy, y + i * dy + side * dx, z + dz)) then return false end
                end
            end
        end
        return true
    end
    for r = NEAR, FAR, 2 do
        for up = 0, UP do
            for off = -LONG, 0, 5 do
                for _, d in ipairs({{r, off, 0, 1}, {-r, off, 0, 1}, {off, r, 1, 0}, {off, -r, 1, 0}}) do
                    looks = looks + 1
                    if os.clock() > till then return nil, ('no whole rock for a brook\'s bed among %d places looked at'):format(looks) end
                    local x, y, z = mx + d[1], my + d[2], zw + up
                    if x > 1 and y > 1 and fits(x, y, z, d[3], d[4]) then
                        local out = {}
                        for i = 0, LONG - 1 do out[#out + 1] = {x = x + i * d[3], y = y + i * d[4], z = z} end
                        return out
                    end
                end
            end
        end
    end
    return nil, ('no whole rock for a brook\'s bed %d-%d tiles from the fort\'s middle'):format(NEAR, FAR)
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

local function ask(run, s, t)
    run.asks = (run.asks or 0) + 1
    if run.asks > ASKS_MAX then s.none = s.none or ('no answer in %d askings: %s'):format(ASKS_MAX, tostring(s.why)) return end
    if s.phase == 'survey' then
        local r = GAME.survey({brook = true, tunnel = TUNNEL, far_reach = REACH, seconds = 0.3})
        if not r.ok then s.why = tostring(r.error):sub(1, 200) return end
        if not r.done then return end
        local c = r.cistern or {}
        s.source, s.considered = c.source, c.considered
        if c.none or not c.source then s.none = 'the survey plans no cistern from it: ' .. tostring(c.why):sub(1, 200)
        elseif c.source ~= 'brook' then s.none = 'the survey plans its cistern from another water: ' .. tostring(c.source)
        else s.phase = 'step' end
        return
    end
    local r = GAME.step({brook = true, tunnel = TUNNEL, far_reach = REACH, prefs = {}})
    local d = GAME.data()
    if d and d.plan then
        s.source, s.rise, s.tunnel = d.plan.source, d.plan.rise, d.plan.tunnel
        if s.source ~= 'brook' then s.none = 'the cistern was begun from another water: ' .. tostring(s.source) return end
        s.phase, s.begun_at, run.plan = 'build', t, same(d.plan)
    elseif not r.ok then
        s.why = tostring(r.error):sub(1, 200)
        if not (r.waiting or r.searching) then s.none = 'its first step was refused: ' .. s.why end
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
    for _, c in ipairs(run.bed) do own[c.x .. ',' .. c.y .. ',' .. c.z] = true end
    for dx = -3, 3 do for dy = -3, 3 do
        local w = GAME.tile(p.well.x + dx, p.well.y + dy, p.well.z)
        if w and w.liquid and not s.high_at and not own[(p.well.x + dx) .. ',' .. (p.well.y + dy) .. ',' .. p.well.z] then s.high_at, s.high = t, ('x%d y%d z%d'):format(p.well.x + dx, p.well.y + dy, p.well.z) end
    end end
    for _, c in ipairs(digs(p)) do if c.z ~= p.well.z then wet[c.x .. ',' .. c.y .. ',' .. c.z] = true end end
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
    if GAME.data() then return reject('this fort has a cistern under way already') end
    local tiles, why = bed()
    if not tiles then return reject(why) end
    if dry then return {ok = true, dry_run = true, spot = tiles[1]} end
    for _, c in ipairs(tiles) do GAME.bed(c) end
    for _, c in ipairs(tiles) do GAME.water(c) end
    local mid = tiles[#tiles // 2]
    local w = GAME.tile(mid.x, mid.y, mid.z)
    if not w or w.material ~= 'BROOK' or not w.liquid then return {ok = false, error = 'the brook does not read back as one'} end
    local run = GAME.begin({x = tiles[1].x, y = tiles[1].y, z = tiles[1].z, dir = tiles[1].x == tiles[2].x and 'y' or 'x', phase = 'survey', stages = {}, hurt = 0, topped = 0}, look, T)
    run.bed, run.quick = tiles, a.quick ~= false
    return {ok = true, what = 'brook', units = {}, spot = tiles[1], name = ('a brook %d tiles long in the rock'):format(#tiles)}
end
