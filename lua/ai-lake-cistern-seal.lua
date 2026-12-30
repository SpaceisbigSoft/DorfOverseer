-- (0.111) The reserve's last steps: once it is full, the way to the lake walled up from the inside.
--
-- Why: a shut floodgate is no proof. A swimming destroyer of buildings may break it (the wiki spares buildings under
-- 4/7 of water and more; a shut gate's own tile holds none), and then the room, its shaft and the well lay open.
-- No creature breaks a constructed wall. To build one the masons need a dry tile inside the gate, so in this shape
-- (`seal` in the plan) the room lies ONE LEVEL UNDER the lake's top level, and the lake's water comes in over it:
--
--     zr   lake ~~ plug - tunnel - gate - [seal] - landing - S (stair) - W (open: the shaft goes on down)
--     zb   = zr - 1                                  [ room 5x5, W and S over it ]
--
-- The gate shut at FULL_LOW of 7: what stands on the seal and the landing runs down into the room and they fall dry.
-- Then (stage: what is done)
--   drain    the gate is shut, the seal's tile and the landing dry
--   down     the floor over the stair taken up, a stair built there
--   wall     the masons wall the seal's tile up, standing on the landing
--   (floor   everybody up, the stair taken away and floored over again: the reserve's own stage)
--   done     sealed: neither the gate nor the lake's beasts matter to this well any more
--   unwall   the room low again, years on: the wall taken down behind the shut gate, floor, filling, and all of it again
-- A danger near the lake: nobody is sent down; who is there comes up and the stair is closed first.
-- Besides, one who falls into the full room can climb out by the stair to the dry landing.
--@ module = true

FULL_LOW = 5              -- of 7: the gate shut at; what is on the landing then (7 tiles at most) finds room below
DRAIN_DAYS = 14           -- still wet after this long: built all the same if the masons can wade (3/7)
DAMP_DAYS = 3             -- (0.119) no more than 1/7 left: it may lie there for weeks (28 Dec: over 14 days, twice), and is no reason to wait
HELD_DAYS = 14            -- a danger holds the gate shut this long while it fills: walled up as it is, filled on later
LOW_DAYS = 56             -- between two openings of a sealed room
WADE = 3

local DIR8 = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}}
STAGES = {drain = true, down = true, wall = true, unwall = true}

-- The shape round the middle (cx, cy) with its gate at (gx, gy), three tiles off: seal's tile, landing. The stair
-- stands at (cx+1, cy), the shaft in the middle: the landing leads round it, side by side all the way.
function shape(cx, cy, gx, gy)
    local dx, dy = (gx - cx) // 3, (gy - cy) // 3
    local land = {{x = cx + 1, y = cy}}
    local function add(x, y) table.insert(land, {x = cx + x, y = cy + y}) end
    if dy ~= 0 then add(1, dy); add(0, dy)
    elseif dx < 0 then add(1, 1); add(0, 1); add(-1, 1); add(-1, 0) end
    return {x = cx + 2 * dx, y = cy + 2 * dy}, land
end

-- Rock all round the seal's tile and the landing on the lake's level, and a lid over them.
function shape_ok(L, cx, cy, gx, gy, z)
    local seal, land = shape(cx, cy, gx, gy)
    local own = {[(cx) .. ',' .. (cy)] = true, [gx .. ',' .. gy] = true, [seal.x .. ',' .. seal.y] = true}
    for _, c in ipairs(land) do own[c.x .. ',' .. c.y] = true end
    local cells = {seal, {x = cx, y = cy}}
    for _, c in ipairs(land) do table.insert(cells, c) end
    for _, c in ipairs(cells) do
        if not L.rock(L.tile(c.x, c.y, z)) or not L.rock(L.tile(c.x, c.y, z + 1)) then return nil end
        for _, d in ipairs(DIR8) do
            if not own[(c.x + d[1]) .. ',' .. (c.y + d[2])] and not L.rock(L.tile(c.x + d[1], c.y + d[2], z)) then return nil end
        end
    end
    return seal, land
end

-- The tiles inside the gate on the lake's level (none for the older shape)
function inner(p)
    local out = {}
    if p.seal then
        table.insert(out, p.seal)
        for _, c in ipairs(p.land) do table.insert(out, c) end
    end
    return out
end

function walled(L, p)
    local t = p.seal and L.tile(p.seal.x, p.seal.y, p.zr)
    return t ~= nil and t ~= false and t.shape == 'WALL'
end

-- The deepest water on the seal's tile and the landing.
function wet(L, p)
    local n = 0
    for _, c in ipairs(inner(p)) do
        local t = L.tile(c.x, c.y, p.zr)
        if t and t.liquid then n = math.max(n, t.depth or 0) end
    end
    return n
end

-- The well's parts, looked for before its shaft's top is opened; the first the fort has none of, or nil.
function parts_short(L)
    for _, w in ipairs({{'BLOCKS', 'block'}, {'BUCKET', 'bucket'}, {'CHAIN', 'rope or chain'}, {'TRAPPARTS', 'mechanism'}}) do
        if L.B().count_items(w[1]) == 0 then return w[2] end
    end
end

-- The shaft's last tile, under the well: opened when the well can be built and not before (it stood open while the
-- stair was taken away and floored over, for days). Why not yet, and whether the game refused; nil: open.
function open_shaft(L, p, dry)
    local t = L.tile(p.x, p.y, p.zw)
    if not (t and t.shape == 'FLOOR') or L.bld(p.x, p.y, p.zw) then return nil end
    local lacks = parts_short(L)
    if lacks then return 'its shaft stays closed until its well can be built: no ' .. lacks end
    if L.B().units_on_tiles({{x = p.x, y = p.y}}, p.zw) > 0 then return 'somebody stands over its shaft' end
    if not dry and not L.dig_now(p.x, p.y, p.zw, 'h1') then return 'dig-now did not open its shaft', true end
    return nil
end

-- Once it was filled: walled up, sealed, or opened again. K as for step, with up (the wall stands), depth, leave.
function after(K)
    local L, d, p, dry = K.L, K.d, K.p, K.dry
    if STAGES[d.stage] then return step(K) end
    if not K.up then
        return K.go('drain')
    end
    if d.stage ~= 'done' then return K.go('done') end
    -- sealed: its gate and the lake don't matter; low again: the wall down behind the gate, then filled as ever
    local r = K.well_up()
    if r then return r end
    if K.depth >= K.LOW then
        return {ok = false, rejected = true, done = true, sealed = true, stage = 'done',
                error = 'the reserve stands full enough, walled off from the lake'}
    end
    if not (K.gate and K.gate.type == 'Floodgate') then
        if K.depth < 3 then return K.go('capping', {why = 'empty, and its gate is gone'}) end
        return K.wait('its gate is gone: it is not filled again')
    end
    local last, now = tonumber(d.low_at), K.now()
    if last and now >= last and now - last < LOW_DAYS * 1200 then return K.wait(('%d/7: filled again in time'):format(K.depth)) end
    if not K.leave then return K.wait('its water waits for leave to open the cavern', {asks_cavern = true}) end
    r = K.mend()
    if r then return r end
    if not K.gate.closed or K.gate.opening or K.second_open then
        if not dry then K.shut() end
        return K.wait('its gate is shut first')
    end
    local why = K.danger()
    if why then return K.wait('its wall stays: ' .. why, {danger = why}) end
    if not dry then d.low_at, d.work = now, 'open' end
    return K.go('down')
end

function leave_up(x, y, z)
    local block = dfhack.maps.getTileBlock(xyz2pos(x, y, z))
    if block then block.designation[x % 16][y % 16].dig = df.tile_dig_designation.No end
    local gone = {}
    for _, j in require('utils').listpairs(df.global.world.jobs.list) do
        if j.job_type == df.job_type.RemoveConstruction and j.pos.x == x and j.pos.y == y and j.pos.z == z then table.insert(gone, j) end
    end
    for _, j in ipairs(gone) do dfhack.job.removeJob(j) end
end

-- An order to take a built floor or wall up again, called back: its mark and its job.
function keep(L, c, z)
    pcall(function()
        local t = L.tile(c.x, c.y, z)
        if t and (t.shape == 'FLOOR' or t.shape == 'WALL') then leave_up(c.x, c.y, z) end
    end)
end

-- Switched off now: is it to be gone on with until its way down is closed (the stair, or the shaft of a well given up)?
function ends(d)
    local s = d.stage
    return s == 'down' or s == 'wall' or s == 'unwall' or s == 'capping' or s == 'floor' and d.after ~= nil
end

-- One step of drain, down, wall, unwall. K: the reserve's own tools (L module, d state, p plan, dry, wait, go, refused,
-- gate, mend, shut, danger, below(), now).
function step(K)
    local L, d, p, dry = K.L, K.d, K.p, K.dry
    local stage, gate = d.stage, K.gate
    local seal, top = p.seal, L.tile(p.stair.x, p.stair.y, p.zw)
    local at_top = L.bld(p.stair.x, p.stair.y, p.zw)
    local work = L.bld(seal.x, seal.y, p.zr)
    local up = walled(L, p)
    -- to the reserve's `floor`: everybody up, the stair away, a floor over it; then `after`
    local function close_up(after, why)
        if not dry then
            d.after = after
            if after == 'done' and stage ~= 'wall' then d.low_at = nil end      -- (its filling put off, not done)
            for _, b in ipairs({work or false, at_top or false}) do
                if b and not b.built then L.drop_building(b) end
            end
            -- (what was to be taken up stays: a mason's order for the floor would open the stair behind our back)
            keep(L, p.stair, p.zw)
            keep(L, seal, p.zr)
        end
        return K.go('floor', {why = why})
    end
    if stage ~= 'drain' then
        if stage == 'wall' and up then
            if not dry then d.sealed = K.now() end
            return close_up('done', 'walled up')
        end
        if stage == 'unwall' and not up then return close_up('filling', 'its wall is down') end
        -- its gate gone while no wall stands: the stair is closed over the lake at once, then the well
        -- (with the wall still up, about to be taken down: it stays up)
        if not (gate and gate.type == 'Floodgate') then return close_up(up and 'done' or 'capping', 'its gate is gone') end
    elseif up then return K.go('done')
    elseif not (gate and gate.type == 'Floodgate') then return K.go('capping', {why = 'its gate is gone'}) end
    if not gate.closed or gate.opening or K.second_open then
        if not dry then K.shut() end
        if stage ~= 'drain' then return close_up(up and 'done' or 'drain', 'its gate is open') end
        local since = d.shut_since or K.now()
        if K.now() - since > 3 * 1200 then return K.go('capping', {why = 'its gate does not shut'}) end
        if not dry then d.shut_since = since; L.save_state(d) end
        return K.mend() or K.wait('its gate is shut first')
    end
    if d.shut_since and not dry then d.shut_since = nil; L.save_state(d) end
    local danger = K.danger()
    if danger then
        if stage == 'drain' then return K.wait('nobody is sent below: ' .. danger, {danger = danger}) end
        return close_up(stage == 'unwall' and up and 'done' or d.work == 'open' and up and 'done' or 'drain', danger)
    end
    if stage == 'drain' then
        local deep = wet(L, p)
        local t = L.tile(seal.x, seal.y, p.zr)
        local at = t and t.liquid and t.depth or 0              -- (the game takes no wall on a tile with 2/7 or more)
        if deep > 0 and (deep > WADE or at > 1 or K.now() - (d.since or K.now()) < (deep > 1 and DRAIN_DAYS or DAMP_DAYS) * 1200) then
            return K.wait(('the landing under its stair falls dry: %d/7'):format(deep), {wet = deep})
        end
        if not dry then d.work = 'wall' end
        return K.go('down')
    end
    if stage == 'down' then
        if top and (top.shape == 'STAIR_DOWN' or top.shape == 'STAIR_UPDOWN') then
            return K.go(d.work == 'open' and 'unwall' or 'wall')
        elseif top and top.shape == 'FLOOR' and not at_top then
            if not dry then L.take_up(p.stair, p.zw) end
            return K.wait('the floor over its stair is taken up')
        elseif at_top then
            if not dry then L.work_first(at_top) end
            return K.wait('a stair is built down to its landing')
        end
        if not dry and not L.mark({{x = p.stair.x, y = p.stair.y, text = 'Cd'}}, p.zw, 'build') then
            return K.refused('the game would not build a stair down to its landing')
        end
        return {ok = true, stage = stage, stair = true, dry_run = dry or nil}
    end
    if stage == 'wall' then
        if work then
            if not dry then L.work_first(work) end
            return K.wait('the way to the lake is being walled up')
        end
        if not dry and not L.mark({{x = seal.x, y = seal.y, text = 'Cw'}}, p.zr, 'build') then
            return K.refused('the game would not place the wall towards the lake')
        end
        return {ok = true, stage = stage, wall = true, dry_run = dry or nil}
    end
    if not dry then L.take_up(seal, p.zr) end
    return K.wait('the wall towards the lake is taken down behind its shut gate')
end
