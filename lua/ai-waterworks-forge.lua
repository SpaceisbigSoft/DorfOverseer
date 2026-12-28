-- ai-waterworks-forge: the magma forge hall (0.109, off by default): its plan, its flow walked beforehand, its proofs.
--
-- (r8) A part of ai-waterworks, not a script of its own: ai-waterworks.lua loads it into its own environment.
--
-- The old magma workshop (plan_magma) digs one pit under one shop, only to magma BELOW the fort, and never to a
-- volcano or a pipe: their rim carries the pipe's own feature flag, which it takes for a danger. This plan leads
-- magma to a hall on the fort's side (docs/study-magma.md):
--   level L      a channel of rock from the magma (a pipe at any height, a pool, the sea) to a basin; one gate, on
--                the tile beside the breach, so nothing but the breach is ever behind it
--   level L + 1  the hall; each shop stands with one OUTER tile over a hole into the basin
-- The place, the form (row, facing, court, cell), the shops and the side it is turned to come from the site, from
-- what the brain asks (opts.shops, opts.forms, opts.place) and from what fits: no fixed tile plan.
-- The order: hall, holes, channel from the holes outward, gate, lever, link; the gate seen OPEN and then seen SHUT by
-- its lever; only then the breach (DFHack dig-now, with the gate shut and nobody in the channel: no dwarf stands on
-- the magma's side); the gate watched to hold; opened; 4/7 under every hole; the shops; the gate shut again (a magma
-- shop uses none up, so a full basin needs no open gate).

if not WATERWORKS_PART_LOCALS then qerror('ai-waterworks-forge is a part of ai-waterworks; run ai-waterworks') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-waterworks-forge'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local OPEN, key, N4, N8, wet_beside, item_magma_safe, depth_at = WATERWORKS_PART_LOCALS.OPEN, WATERWORKS_PART_LOCALS.key, WATERWORKS_PART_LOCALS.N4, WATERWORKS_PART_LOCALS.N8, WATERWORKS_PART_LOCALS.wet_beside, WATERWORKS_PART_LOCALS.item_magma_safe, WATERWORKS_PART_LOCALS.depth_at
local ROCK = {STONE = true, MINERAL = true, SOIL = true, LAVA_STONE = true}

-- over a dug tile these leave no roof
local ROOFLESS = {EMPTY = true, RAMP_TOP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}

FORGE_SHOPS = {MagmaForge = true, MagmaSmelter = true, MagmaGlassFurnace = true, MagmaKiln = true}
FORGE_FEED_MAX = 80        -- tiles of channel from the basin to the gate at most
FORGE_ACCESS_MAX = 80      -- tiles of tunnel from the hall to the fort at most
FORGE_LEVELS = 6           -- a pipe is tapped this many levels over or under where the fort lies nearest to it
FORGE_SECONDS = 3          -- the search's time where it is not spread over calls (ai-slices hunt)
FORGE_WANT = 4             -- magma this deep (of 7) under every hole before a shop is placed
FORGE_PROOF_DAYS = 28      -- the gate not proven, or the breach dry, this long: held
MAGMA_VOLUME_ON = true     -- (0.111) magma is weighed before a work is dug to it (false: any one tile will do, as before)
MAGMA_SPOT = 100           -- less than this (7 = a full tile): no work is led from it (brain/planner_magma_forge.py SPOT)
MAGMA_SHARE = 2            -- a body holds this many times what the work takes, so it still stands at the breach after

---------------------------------------------------------------------------
-- (0.111) How much magma there is. Fort B, 25 Dec: every magma body over the sea was ONE tile in a cavern (volume 7):
-- a gate, a pit and a cavern opened for a pit that could never fill to 4/7.
---------------------------------------------------------------------------

-- a body too small for any work; one with no volume read is never called so (an old survey)
function magma_spot(b)
    local v = type(b) == 'table' and tonumber(b.volume)
    return MAGMA_VOLUME_ON and v ~= nil and v < MAGMA_SPOT
end

-- the near box's highest magma (a tile, not a body): is the body it belongs to a spot? Any other body on its own
-- tile or none known: no
function magma_spot_at(w, m)
    for _, b in ipairs(type(w) == 'table' and type(w.waters) == 'table' and w.waters or {}) do
        for _, t in ipairs({type(b) == 'table' and b.kind == 'magma' and b.top or false, type(b) == 'table' and b.kind == 'magma' and b.nearest or false}) do
            if t and m and t.x == m.x and t.y == m.y and t.z == m.z then return magma_spot(b) end
        end
    end
    return false
end

-- why a body can't fill a plan's channel, or nil
local function too_little(b, p)
    local v = tonumber(b.volume)
    local takes = 7 * #p.wet
    if not MAGMA_VOLUME_ON or not v or v >= MAGMA_SHARE * takes then return nil end
    return ('it holds %d of magma (7 to a tile), the channel and basin take %d: it would run dry'):format(v, takes)
end

-- the magma-safe stone lying free for a mason: {{token, n}}, the most of it first (not ore, flux or other stone the
-- masons may not use; not forbidden, not in a job or building). The brain orders the gate and mechanisms of it by name:
-- "any stone" gives siltstone as often as not, and the work waits on a part that can never be used.
function magma_safe_stones()
    local ok, out = pcall(function()
        local B = reqscript('ai-builder')
        local economic, n, safe = df.global.plotinfo.economic_stone, {}, {}
        for _, it in ipairs(df.global.world.items.other.BOULDER) do
            if it.mat_type == 0 and not it.flags.forbid and not it.flags.in_job and not B.item_held(it) then
                local i = it.mat_index
                if safe[i] == nil then
                    local e = i < #economic and economic[i] or 0
                    local mi = dfhack.matinfo.decode(0, i)
                    safe[i] = (e == 0 or e == false) and mi ~= nil and mi.material.flags.IS_STONE == true and item_magma_safe(it)
                end
                if safe[i] then n[i] = (n[i] or 0) + 1 end
            end
        end
        local list = {}
        for i, c in pairs(n) do table.insert(list, {token = dfhack.matinfo.decode(0, i):getToken(), n = c}) end
        table.sort(list, function(a, b) return a.n > b.n or (a.n == b.n and a.token < b.token) end)
        while #list > 4 do table.remove(list) end
        return list
    end)
    return ok and out or nil
end

---------------------------------------------------------------------------
-- The forms: tiles from (0, 0), the holes under an outer tile of each shop. `cut`: the hall's bare corners left rock.
---------------------------------------------------------------------------

local function put_box(out, x1, y1, x2, y2)
    for y = y1, y2 do for x = x1, x2 do table.insert(out, {x = x, y = y}) end end
end

FORMS = {}
-- shops along one wall, the channel straight under their far edge; `cell` is a row of one
function FORMS.row(n)
    local f = {floor = {}, basin = {}, shops = {}, lever = {x = 0, y = 0}}
    put_box(f.floor, 0, 0, 4 * n, 4)
    put_box(f.basin, 2, 4, 4 * n - 2, 4)
    for i = 0, n - 1 do table.insert(f.shops, {x = 2 + 4 * i, y = 3, hole = {x = 2 + 4 * i, y = 4}}) end
    return f
end
function FORMS.cell() return FORMS.row(1) end
-- two rows face each other over an aisle; a spine under the aisle, an arm out to each shop
function FORMS.facing(n)
    if n < 2 then return nil end
    local pairs_ = (n + 1) // 2
    local f = {floor = {}, basin = {}, shops = {}, lever = {x = 0, y = 4}}
    put_box(f.floor, 0, 0, 4 * pairs_, 8)
    put_box(f.basin, 2, 4, 4 * pairs_ - 2, 4)
    for i = 0, n - 1 do
        local x, up = 2 + 4 * (i // 2), i % 2 == 0
        table.insert(f.basin, {x = x, y = up and 3 or 5})
        table.insert(f.basin, {x = x, y = up and 2 or 6})
        table.insert(f.shops, {x = x, y = up and 1 or 7, hole = {x = x, y = up and 2 or 6}})
    end
    return f
end
-- shops round a court, the channel a ring under their inner edges (dug only as far round as the shops need)
function FORMS.court(n)
    if n < 3 then return nil end
    local f = {floor = {}, basin = {}, shops = {}, lever = {x = 5, y = 5}}
    put_box(f.floor, 0, 0, 10, 10)
    local ring = {}
    for x = 2, 8 do table.insert(ring, {x = x, y = 2}) end
    for y = 3, 8 do table.insert(ring, {x = 8, y = y}) end
    for x = 7, 2, -1 do table.insert(ring, {x = x, y = 8}) end
    for y = 7, 3, -1 do table.insert(ring, {x = 2, y = y}) end
    local at = {{5, 1, 5, 2}, {9, 5, 8, 5}, {5, 9, 5, 8}, {1, 5, 2, 5}, {9, 1, 8, 2}, {9, 9, 8, 8}, {1, 9, 2, 8}, {1, 1, 2, 2}}
    local last = 1
    for i = 1, math.min(n, #at) do
        local a = at[i]
        table.insert(f.shops, {x = a[1], y = a[2], hole = {x = a[3], y = a[4]}})
        for k, c in ipairs(ring) do if c.x == a[3] and c.y == a[4] then last = math.max(last, k) end end
    end
    for k = 4, last do table.insert(f.basin, ring[k]) end
    if n >= 8 then for k = 1, 3 do table.insert(f.basin, ring[k]) end end
    return f
end

-- a form turned (r quarter turns) and set down with its middle at (cx, cy)
local function hall_at(form, r, cx, cy, cut)
    local w, h = 0, 0
    for _, c in ipairs(form.floor) do w, h = math.max(w, c.x), math.max(h, c.y) end
    local function at(c)
        local x, y = c.x - w // 2, c.y - h // 2
        for _ = 1, r do x, y = -y, x end
        return {x = cx + x, y = cy + y}
    end
    local out = {floor = {}, basin = {}, shops = {}, on = {}, under = {}}
    local shop_tiles, corner = {}, {}
    for _, s in ipairs(form.shops) do
        local c, hole = at(s), at(s.hole)
        table.insert(out.shops, {x = c.x, y = c.y, hole = hole})
        for dx = -1, 1 do for dy = -1, 1 do shop_tiles[(c.x + dx) .. ',' .. (c.y + dy)] = true end end
    end
    if cut then
        for _, k in ipairs({{0, 0}, {w, 0}, {0, h}, {w, h}}) do
            local c = at({x = k[1], y = k[2]})
            corner[c.x .. ',' .. c.y] = true
        end
    end
    for _, c in ipairs(form.floor) do
        local t = at(c)
        local k = t.x .. ',' .. t.y
        if not corner[k] or shop_tiles[k] then table.insert(out.floor, t); out.on[k] = true end
    end
    for _, c in ipairs(form.basin) do
        local t = at(c)
        local k = t.x .. ',' .. t.y
        if not out.under[k] then table.insert(out.basin, t); out.under[k] = true end
    end
    -- the lever: a floor tile no shop covers, nor touches a hole; the form's own spot first
    local best, bd
    local want = at(form.lever)
    for _, c in ipairs(out.floor) do
        if not shop_tiles[c.x .. ',' .. c.y] then
            local d = math.max(math.abs(c.x - want.x), math.abs(c.y - want.y))
            if not bd or d < bd then best, bd = c, d end
        end
    end
    out.lever = best
    return out
end

---------------------------------------------------------------------------
-- The way through the rock
---------------------------------------------------------------------------

-- The shortest way from any of `starts` over tiles pass(x, y) takes, to the first where goal(x, y) answers;
-- {path (from a start's next tile on), found = goal's answer}, or nil. `toward`: where to look first; late(): out of time?
local function route(starts, pass, goal, toward, max, late)
    local best, came, heap = {}, {}, {}
    local function push(n)
        table.insert(heap, n)
        local i = #heap
        while i > 1 and heap[i // 2].f > heap[i].f do heap[i], heap[i // 2] = heap[i // 2], heap[i]; i = i // 2 end
    end
    local function pop()
        local top = heap[1]
        heap[1] = heap[#heap]; heap[#heap] = nil
        local i = 1
        while true do
            local l, s = 2 * i, i
            if heap[l] and heap[l].f < heap[s].f then s = l end
            if heap[l + 1] and heap[l + 1].f < heap[s].f then s = l + 1 end
            if s == i then return top end
            heap[i], heap[s] = heap[s], heap[i]; i = s
        end
    end
    local function guess(x, y) return math.abs(x - toward.x) + math.abs(y - toward.y) end
    for _, c in ipairs(starts) do
        best[c.x .. ',' .. c.y] = 0
        push({x = c.x, y = c.y, g = 0, f = guess(c.x, c.y)})
    end
    local n = 0
    while #heap > 0 do
        local c = pop()
        local ck = c.x .. ',' .. c.y
        n = n + 1
        if n % 4 == 0 and late() then return nil, true end
        if best[ck] == c.g then
            local found = goal(c.x, c.y, c.g)
            if found then
                local path, k, x, y = {}, ck, c.x, c.y
                while came[k] do
                    table.insert(path, 1, {x = x, y = y})
                    x, y = came[k].x, came[k].y
                    k = x .. ',' .. y
                end
                return {path = path, found = found}
            end
            if c.g < max then
                for _, d in ipairs(N4) do
                    local x, y = c.x + d[1], c.y + d[2]
                    local k = x .. ',' .. y
                    if (not best[k] or c.g + 1 < best[k]) and pass(x, y) then
                        best[k] = c.g + 1
                        came[k] = {x = c.x, y = c.y}
                        push({x = x, y = y, g = c.g + 1, f = c.g + 1 + guess(x, y)})
                    end
                end
            end
        end
    end
    return nil
end

local function forge_middle()
    local cs = citizens() or {}
    if #cs == 0 then return nil end
    local xs, ys, per, zs = 0, 0, {}, {}
    for _, c in ipairs(cs) do
        xs, ys = xs + c.x, ys + c.y
        if not per[c.z] then table.insert(zs, c.z) end
        per[c.z] = (per[c.z] or 0) + 1
    end
    table.sort(zs, function(a, b) return per[a] > per[b] or (per[a] == per[b] and a < b) end)
    return {x = xs // #cs, y = ys // #cs, zs = zs}
end

-- The hall over magma at (m.x, m.y) on level m.z: the first form and place that fit, or nil, why, later.
-- look: {late(), memo = the tiles read so far, groups() = the citizens' walking areas now}
local function forge_at(m, src_kind, opts, mid, look)
    local L, H = m.z, m.z + 1
    local deep = (src_kind == 'sea' or src_kind == 'underworld') and H or nil
    local memo, late_now = look.memo, look.late
    local function M(x, y, z)
        local k = x + y * 4096 + z * 16777216
        local t = memo[k]
        if t == nil then t = T(x, y, z) or false; memo[k] = t end
        return t or nil
    end
    local function stone(x, y, z)
        local t = M(x, y, z)
        return t ~= nil and t.shape == 'WALL' and ROCK[t.material] == true and not t.liquid and not t.aquifer
            and not t.outside and not t.building and (not t.feature or (deep ~= nil and z <= deep and not t.feature_local))
    end
    local function wall(x, y, z)
        local t = M(x, y, z)
        return t ~= nil and t.shape == 'WALL' and not t.liquid and not t.aquifer
    end
    -- a channel's tile: rock, walled all round and under it (magma goes diagonally and down), nothing open over it
    local chan_memo = {}
    local function chan(x, y, hall)
        local k = x .. ',' .. y
        if chan_memo[k] == nil then
            local ok = stone(x, y, L) and wall(x, y, L - 1)
            for _, d in ipairs(N8) do ok = ok and wall(x + d[1], y + d[2], L) end
            chan_memo[k] = ok or false
        end
        return chan_memo[k] and (hall.on[k] or wall(x, y, H))
    end
    local function fits(h)
        for _, c in ipairs(h.floor) do
            if not stone(c.x, c.y, H) or not wall(c.x, c.y, L) then return false end
            local up = M(c.x, c.y, H + 1)
            if not up or up.liquid or up.aquifer or ROOFLESS[up.shape] then return false end
        end
        for _, c in ipairs(h.floor) do
            for _, d in ipairs(N8) do
                local x, y = c.x + d[1], c.y + d[2]
                if not h.on[x .. ',' .. y] and not wall(x, y, H) then return false end
            end
        end
        for _, c in ipairs(h.basin) do if not chan(c.x, c.y, h) then return false end end
        return true
    end
    local function own(x, y, z)
        local t = M(x, y, z)
        return t ~= nil and t.liquid and t.magma == true and (t.depth or 0) >= FORGE_WANT
    end
    -- the breach b with its gate g, straight on from the channel's tile (x, y): b alone touches the magma
    local function breach(x, y, hall)
        for _, d in ipairs(N4) do
            local g, b = {x = x + d[1], y = y + d[2]}, {x = x + 2 * d[1], y = y + 2 * d[2]}
            local t = M(b.x, b.y, L)
            if t and t.shape == 'WALL' and ROCK[t.material] and not t.liquid and not t.aquifer and not t.building
                    and chan(g.x, g.y, hall) and wall(b.x, b.y, L - 1) and wall(b.x, b.y, H)
                    and not hall.on[g.x .. ',' .. g.y] and not hall.on[b.x .. ',' .. b.y] then
                local wet, bad = 0, false
                for _, e in ipairs(N8) do
                    local bx, by = b.x + e[1], b.y + e[2]
                    if own(bx, by, L) then wet = wet + 1
                    elseif not wall(bx, by, L) then bad = true end
                end
                if wet > 0 and not bad then return {gate = g, breach = b} end
            end
        end
        return nil
    end
    local function fort_floor(x, y, z)
        local t = M(x, y, z)
        return t ~= nil and OPEN[t.shape] == true and t.shape ~= 'EMPTY' and t.shape ~= 'RAMP_TOP' and not t.outside
            and not t.liquid and not t.hidden and not t.feature and look.groups()[walk_group(x, y, z)] == true
    end
    -- the way in's tile: rock with a roof, no water beside it, opening on nothing but the fort's own floor (never a
    -- cavern or the open: that way in would have no gate), and on the channel's level and the one under it clear of
    -- the channel (`hot`: its tiles and the 8 round each)
    local hot, dry_memo = {}, {}
    local function dry_look(x, y, z)
        if not stone(x, y, z) or wet_beside(x, y, z) ~= nil then return false end
        local up = M(x, y, z + 1)
        if not up or ROOFLESS[up.shape] then return false end
        for _, d in ipairs(N8) do
            local n = M(x + d[1], y + d[2], z)
            if not n or OPEN[n.shape] and not fort_floor(x + d[1], y + d[2], z) then return false end
        end
        return true
    end
    local function dry_rock(x, y, z)
        if (z == L or z == L - 1) and hot[x .. ',' .. y] then return false end
        local k = key(x, y, z)
        if dry_memo[k] == nil then dry_memo[k] = dry_look(x, y, z) end
        return dry_memo[k]
    end
    -- the tunnel from the hall's side (or a stair's end) to the fort's floor on level z, listed from the fort inward
    local function tunnel(starts, z, on)
        local r, late = route(starts, function(x, y) return not (on and on[x .. ',' .. y]) and dry_rock(x, y, z) end,
            function(x, y)
                for _, d in ipairs(N4) do
                    if fort_floor(x + d[1], y + d[2], z) then return {x = x + d[1], y = y + d[2]} end
                end
            end, mid, FORGE_ACCESS_MAX, late_now)
        if not r then return nil, late end
        local out = {}
        for i = #r.path, 1, -1 do table.insert(out, {x = r.path[i].x, y = r.path[i].y, z = z, text = 'd'}) end
        return out
    end
    local function access(h, feed)
        local shaft = {}        -- a stair's column already walked: dry rock all the way, or not
        hot = {}
        for _, list in ipairs({h.basin, feed.path, {feed.found.gate, feed.found.breach}}) do
            for _, c in ipairs(list) do
                hot[c.x .. ',' .. c.y] = true
                for _, d in ipairs(N8) do hot[(c.x + d[1]) .. ',' .. (c.y + d[2])] = true end
            end
        end
        local out, late = tunnel(h.floor, H, h.on)
        if out or late then return out, late end
        -- no fort floor on this level: a stair beside the hall, up or down to a level the citizens stand on
        for _, zf in ipairs(mid.zs) do
            if zf ~= H and math.abs(zf - H) <= MAGMA_STAIR_MAX then
                local step, tried = zf > H and 1 or -1, 0
                for _, c in ipairs(h.floor) do
                    if late_now() then return nil, true end
                    for _, d in ipairs(N4) do
                        local x, y = c.x + d[1], c.y + d[2]
                        if tried < 6 and not h.on[x .. ',' .. y] and not h.under[x .. ',' .. y] then
                            local sk = key(x, y, zf)
                            local ok = shaft[sk]
                            if ok == nil then
                                ok = true
                                for z = H, zf, step do if not dry_rock(x, y, z) then ok = false break end end
                                shaft[sk] = ok
                            end
                            if ok then
                                tried = tried + 1
                                local tun, l2 = tunnel({{x = x, y = y}}, zf)
                                if l2 then return nil, true end
                                if tun then
                                    for z = zf, H, -step do
                                        local top, foot = math.max(zf, H), math.min(zf, H)
                                        table.insert(tun, {x = x, y = y, z = z, text = z == top and 'j' or z == foot and 'u' or 'i'})
                                    end
                                    return tun
                                end
                            end
                        end
                    end
                end
            end
        end
        return nil
    end

    -- where the hall may lie: along the line from the fort to the magma, the fort's end first (short ways for the
    -- haulers) or, asked for, the magma's end first; a little to each side of it
    local spots, n_steps = {}, 8
    for i = 0, n_steps do
        local t = opts.place == 'source' and n_steps - i or i
        local x, y = mid.x + (m.x - mid.x) * t // n_steps, mid.y + (m.y - mid.y) * t // n_steps
        for _, r in ipairs({0, 7, 14, 21}) do
            for _, d in ipairs(r == 0 and {{0, 0}} or N8) do table.insert(spots, {x = x + d[1] * r, y = y + d[2] * r}) end
        end
    end
    local shops = opts.shops
    local why = 'no rock for a hall between the fort and the magma'
    for take = #shops, 1, -1 do
        for _, name in ipairs(take == 1 and {'cell'} or opts.forms) do
            local form = FORMS[name] and FORMS[name](take)
            if form then
                local at0 = {}              -- the hall turned each way about (0, 0): most spots fail by one look at its floor
                for turn = 0, 3 do at0[turn] = hall_at(form, turn, 0, 0, opts.cut).floor end
                for _, s in ipairs(spots) do
                    if late_now(true) then return nil, 'the search for a magma hall ran out of time: tried again later', true end
                    for turn = 0, 3 do
                        local may = true
                        for _, c in ipairs(at0[turn]) do if not stone(s.x + c.x, s.y + c.y, H) then may = false break end end
                        local h = may and hall_at(form, turn, s.x, s.y, opts.cut)
                        if h and fits(h) then
                            local feed, late = route(h.basin, function(x, y) return not h.under[x .. ',' .. y] and chan(x, y, h) end,
                                                     function(x, y) return breach(x, y, h) end, m, FORGE_FEED_MAX, late_now)
                            local way
                            if feed then way, late = access(h, feed) end
                            if late then return nil, 'the search for a magma hall ran out of time: tried again later', true end
                            if not feed then why = 'no way for a channel through dry rock to the magma'
                            elseif not way then why = 'no dry way through rock from the hall to the fort'
                            else return {hall = h, feed = feed.path, gate = feed.found.gate, breach = feed.found.breach,
                                         access = way, form = name, take = take, L = L, deep = deep} end
                            break       -- (a channel may run on under the hall: from any turn it reaches the same rock)
                        end
                    end
                end
            end
        end
    end
    return nil, why
end

-- The work's plan from what forge_at found: the digging in the order the dwarves can reach it.
local function forge_plan(r, shops, m)
    local L, H, h = r.L, r.L + 1, r.hall
    local p = {kind = 'magma', style = 'hall', form = r.form, shop = shops[1], dig = {}, stages = {}, builds = {}, finish = {},
               holes = {}, tiles = {}, wet = {}, upstream = {}, deep_z = r.deep, access = #r.access, feed = #r.feed + 1,
               gate = {x = r.gate.x, y = r.gate.y, z = L}, plug = {x = r.breach.x, y = r.breach.y, z = L, text = 'd'},
               lever = {x = h.lever.x, y = h.lever.y, z = H, name = 'AI magma'},
               src = {x = m.x, y = m.y, z = L, magma = true}, hall = {x = h.floor[1].x, y = h.floor[1].y, z = H, tiles = #h.floor}}
    local seg = dig_segment()
    -- a run of digging in segments, each designated once the one before is dug
    local function run(cells)
        for i = 1, #cells do
            table.insert(p.dig, cells[i])
            if i % seg == 1 or seg == 1 or i == 1 then table.insert(p.stages, {#p.dig, #p.dig}) else p.stages[#p.stages][2] = #p.dig end
        end
    end
    run(r.access)
    -- the hall from the tile next the way in outward, the holes after it, the channel from the holes outward
    local first = r.access[#r.access] or h.floor[1]
    local floor = {}
    for i, c in ipairs(h.floor) do
        floor[i] = {x = c.x, y = c.y, z = H, text = 'd', d = math.abs(c.x - first.x) + math.abs(c.y - first.y), i = i}
    end
    table.sort(floor, function(a, b) return a.d < b.d or (a.d == b.d and a.i < b.i) end)
    for _, c in ipairs(floor) do c.d, c.i = nil, nil end
    run(floor)
    local holes, hole_at = {}, {}
    for i, s in ipairs(h.shops) do
        table.insert(holes, {x = s.hole.x, y = s.hole.y, z = H, text = 'h'})
        table.insert(p.holes, {x = s.hole.x, y = s.hole.y, z = L})
        hole_at[s.hole.x .. ',' .. s.hole.y] = true
        table.insert(p.finish, {x = s.x, y = s.y, z = H, shop = shops[i], kind = shops[i] == 'MagmaForge' and 'Workshop' or 'Furnace'})
    end
    run(holes)
    local chan = {}
    -- (0.111) outward from the holes, the only ways down: a facing hall's spine came before the arms that lead to it,
    -- and a first segment of spine alone could be reached by nobody
    local basin, order, seen = {}, {}, {}
    for _, c in ipairs(h.basin) do basin[c.x .. ',' .. c.y] = c end
    for _, c in ipairs(h.basin) do
        local k = c.x .. ',' .. c.y
        if hole_at[k] then table.insert(order, c); seen[k] = true end
    end
    local i = 0
    while i < #order do
        i = i + 1
        for _, d in ipairs(N4) do
            local k = (order[i].x + d[1]) .. ',' .. (order[i].y + d[2])
            if basin[k] and not seen[k] then seen[k] = true; table.insert(order, basin[k]) end
        end
    end
    for _, c in ipairs(h.basin) do if not seen[c.x .. ',' .. c.y] then table.insert(order, c) end end
    for _, c in ipairs(order) do
        if not hole_at[c.x .. ',' .. c.y] then table.insert(chan, {x = c.x, y = c.y, z = L, text = 'd'}) end
        table.insert(p.wet, {x = c.x, y = c.y, z = L})
    end
    for _, c in ipairs(r.feed) do
        table.insert(chan, {x = c.x, y = c.y, z = L, text = 'd'})
        table.insert(p.wet, {x = c.x, y = c.y, z = L})
    end
    table.insert(chan, {x = p.gate.x, y = p.gate.y, z = L, text = 'd'})
    table.insert(p.wet, {x = p.gate.x, y = p.gate.y, z = L})
    run(chan)
    table.insert(p.wet, {x = p.plug.x, y = p.plug.y, z = L})
    for _, c in ipairs(p.wet) do table.insert(p.tiles, {x = c.x, y = c.y, z = c.z}) end
    p.test = {mode = 'deep', x = p.holes[1].x, y = p.holes[1].y, z = L, want = FORGE_WANT, all = p.holes}
    return p
end

---------------------------------------------------------------------------
-- The flow, walked beforehand. DF's liquids in small: a tile's liquid falls first; else it evens out with the lower
-- ones of its 8 neighbours; a difference of one drifts either way (so a channel fills to a slope of 7, 6, 5). Magma
-- has no pressure: it never climbs. Steps are not game ticks. Checked on the player's filled basins (docs/study-magma.md).
---------------------------------------------------------------------------

-- opts: {wet (the plan's tiles, taken as dug), gate, plug, gate_open, depths ({key = 0-7} from a run before), steps,
-- stop (ends once `at`'s tiles all stand this deep), at}. The plug is taken as dug.
-- {depths, tiles, volume, least, steps, leak = first tile outside `wet` that magma got to}
function flow_sim(o)
    local dug_, gk = {}, o.gate and key(o.gate.x, o.gate.y, o.gate.z)
    for _, c in ipairs(o.wet or {}) do dug_[key(c.x, c.y, c.z)] = true end
    local cells, list, out = {}, {}, {}
    -- a tile: {d = depth, src = the source, falls = it has no floor}, or false (rock, the shut gate)
    local function cell(x, y, z)
        local k = key(x, y, z)
        local c = cells[k]
        if c == nil then
            local t = T(x, y, z)
            if k == gk and not o.gate_open then c = false
            elseif dug_[k] then c = {}
            elseif t and t.liquid and t.magma then c = {src = true}
            elseif t and (OPEN[t.shape] or t.shape == 'FORTIFICATION') then
                c = {out = true, falls = t.shape == 'EMPTY' or t.shape == 'RAMP_TOP' or t.shape == 'STAIR_DOWN' or t.shape == 'STAIR_UPDOWN'}
            else c = false end
            if c then c.k, c.x, c.y, c.z, c.d = k, x, y, z, c.src and 7 or 0 end
            cells[k] = c
        end
        return c
    end
    local function wake(c)
        if c.on then return end
        c.on = true
        c.nb = {}
        for _, d in ipairs(N8) do
            local n = cell(c.x + d[1], c.y + d[2], c.z)
            if n then table.insert(c.nb, n); if n.src then c.fed = true end end
        end
        c.below = c.falls and cell(c.x, c.y, c.z - 1) or nil
        table.insert(list, c)
        if c.out and not out.leak then out.leak = {x = c.x, y = c.y, z = c.z} end
    end
    local seed = 12345
    local function rnd(n)           -- (xorshift: a plain generator's short low bits froze a long 1-wide channel)
        seed = (seed ~ (seed << 13)) & 0xFFFFFFFF
        seed = seed ~ (seed >> 17)
        seed = (seed ~ (seed << 5)) & 0xFFFFFFFF
        return (seed >> 4) % n + 1
    end
    local ks = {}
    for k, v in pairs(o.depths or {}) do if v > 0 then table.insert(ks, k) end end
    table.sort(ks)
    for _, k in ipairs(ks) do
        local x, y, z = k:match('(-?%d+),(-?%d+),(-?%d+)')
        local c = cell(math.tointeger(tonumber(x)), math.tointeger(tonumber(y)), math.tointeger(tonumber(z)))
        if c and not c.src then c.d = o.depths[k]; wake(c) end
    end
    if o.plug then local c = cell(o.plug.x, o.plug.y, o.plug.z); if c then wake(c) end end
    local steps = 0
    while steps < (o.steps or 2000) do
        steps = steps + 1
        if o.breath then o.breath(true) end
        for i = 1, #list do
            local c = list[i]
            if c.fed then c.d = 7 end
            local b = c.below
            if b and not b.src and c.d > 0 and b.d < 7 then
                local n = math.min(c.d, 7 - b.d)
                c.d, b.d = c.d - n, b.d + n
                wake(b)
            elseif b and b.src then c.d = 0 end
            local n = #c.nb
            if c.d > 1 and n > 0 then
                local from = rnd(n)
                for j = 0, n - 1 do
                    local e = c.nb[(from + j - 1) % n + 1]
                    local diff = c.d - e.d
                    if not e.src and (diff > 1 or (diff == 1 and j == 0)) then
                        local m = math.max(1, diff // 2)
                        c.d, e.d = c.d - m, e.d + m
                        wake(e)
                    end
                end
            end
        end
        if out.leak and #list > 400 then break end
        if o.stop and steps % 5 == 0 then
            local all = true
            for _, a in ipairs(o.at or {}) do
                local c = cell(a.x, a.y, a.z)
                if not c or c.d < o.stop then all = false break end
            end
            if all then break end
        end
    end
    local n, sum, least = 0, 0, 7
    out.depths = {}
    for _, c in ipairs(list) do
        if c.d > 0 then n = n + 1; sum = sum + c.d; least = math.min(least, c.d); out.depths[c.k] = c.d end
    end
    out.tiles, out.volume, out.least, out.steps = n, sum, n > 0 and least or 0, steps
    return out
end

-- The plan's flow in its three states: the breach dug with the gate shut (nothing past the breach), the gate open
-- (4/7 under every hole, no tile outside the plan wet), the gate shut on a full basin (nothing more moves out).
-- {ok, why, tiles, steps}
function forge_flow(p, breath)
    local function run(o)
        o.breath = breath
        o.wet, o.gate, o.plug, o.at = p.wet, p.gate, p.plug, p.holes
        return flow_sim(o)
    end
    local a = run({gate_open = false, steps = 60})
    if a.tiles ~= 1 or a.leak then return {ok = false, why = 'with the gate shut the magma would get past the breach', at = a.leak} end
    local b = run({gate_open = true, steps = 40000, stop = FORGE_WANT, depths = a.depths})
    if b.leak then return {ok = false, why = 'the magma would leave the channel', at = b.leak} end
    local low = 7
    for _, c in ipairs(p.holes) do low = math.min(low, b.depths[key(c.x, c.y, c.z)] or 0) end
    if low < FORGE_WANT then return {ok = false, why = ('the magma would stand only %d/7 under a shop'):format(low)} end
    local steps, tiles = b.steps, b.tiles
    local gk, pk, before = key(p.gate.x, p.gate.y, p.gate.z), key(p.plug.x, p.plug.y, p.plug.z), 0
    b.depths[gk] = nil                          -- (what stands in the gateway is destroyed or pushed out as it shuts)
    for k, v in pairs(b.depths) do if k ~= pk then before = before + v end end
    local c = run({gate_open = false, steps = 200, depths = b.depths})
    local after = 0
    for k, v in pairs(c.depths) do if k ~= pk then after = after + v end end
    if c.leak or after ~= before then return {ok = false, why = 'the shut gate would not hold the basin', at = c.leak} end
    return {ok = true, tiles = tiles, steps = steps}
end

---------------------------------------------------------------------------
-- The plan
---------------------------------------------------------------------------

-- the body's magma tile nearest the fort on level z, looked for round a tile known to be its own
local function magma_on(b, z)
    local n = b.nearest
    for r = 0, 8 do
        for dx = -r, r do for dy = -r, r do
            if math.max(math.abs(dx), math.abs(dy)) == r then
                local t = T(n.x + dx, n.y + dy, z)
                if t and t.liquid and t.magma and (t.depth or 0) >= FORGE_WANT then return {x = n.x + dx, y = n.y + dy, z = z} end
            end
        end end
    end
    return nil
end

-- opts.forge: {shops = {names, the first the work's own}, forms = {...}, place = 'fort' / 'source', cut = bool}.
-- plan, or nil, why, later, (never permanent), looking: the search goes on, between the calls too.
function plan_forge(shop, opts)
    local f = type(opts.forge) == 'table' and opts.forge or {}
    local o = {shops = {MAGMA_SHOPS[shop] and shop or 'MagmaForge'}, forms = {}, place = f.place == 'source' and 'source' or 'fort',
               cut = f.cut == true}
    for i, s in ipairs(type(f.shops) == 'table' and f.shops or {}) do
        if FORGE_SHOPS[s] and (i > 1 or s ~= o.shops[1]) and #o.shops < 8 then table.insert(o.shops, s) end
    end
    for _, n in ipairs(type(f.forms) == 'table' and f.forms or {}) do if FORMS[n] then table.insert(o.forms, n) end end
    for _, n in ipairs({'row', 'facing', 'court'}) do table.insert(o.forms, n) end      -- (what fits, when the asked one does not)
    local far, memo, own = FAR, {}, nil         -- (this call's settings hold for the whole search)
    local function find(breath) return memo, find_forge(o, breath, memo) end
    local okS, S = pcall(reqscript, 'ai-slices')
    if not okS or type(S) ~= 'table' or type(S.hunt) ~= 'function' then return select(2, find()) end
    local r = table.pack(S.hunt('forge', {key = table.concat(o.shops, ' ') .. '|' .. table.concat(o.forms, ' ') .. '|' .. o.place .. tostring(o.cut),
        now = now(), fn = find, enter = function() own, FAR = FAR, far end, leave = function() FAR = own end,
        check = function(seen, p)
            if p == nil then return true end
            local cells = {p.lever}
            for _, l in ipairs({p.dig, p.wet, p.holes}) do for _, c in ipairs(l) do table.insert(cells, c) end end
            return S.same_ground(cells, function(x, y, z) return seen[x + y * 4096 + z * 16777216] end, T) and path_check(p).ok
        end}))
    if r[1] == 'looking' then return nil, 'a place for the magma hall is being looked for', true, nil, true end
    if r[1] == 'changed' then return nil, 'the ground changed while the magma hall\'s place was looked for', true end
    if r[1] == 'late' then return nil, 'the search for a magma hall took too long' end
    return table.unpack(r, 3, r.n)
end

-- o: plan_forge's wishes, cleaned
function find_forge(o, breath, memo)
    local mid = forge_middle()
    if not mid then return nil, 'no citizens' end
    local w = water_survey()
    local bodies, spots = {}, 0
    -- the survey's "blocked" is not asked: it calls every pipe blocked, by the pipe's own rim (lua/ai-water.lua reach_of)
    for _, b in ipairs(type(w) == 'table' and type(w.waters) == 'table' and w.waters or {}) do
        if type(b) == 'table' and b.kind == 'magma' and type(b.nearest) == 'table' and b.magma ~= 'underworld'
                and b.magma ~= 'cavern' then       -- (the way is never led through a cavern)
            if magma_spot(b) then spots = spots + 1 else table.insert(bodies, b) end
        end
    end
    if #bodies == 0 and spots > 0 then return nil, 'only a few tiles of magma lie outside the caverns: too little to fill a basin' end
    if #bodies == 0 then return nil, 'no magma found outside the caverns (or an old survey)' end
    table.sort(bodies, function(a, b)
        local ra, rb = MAGMA_RANK[a.magma] or 2, MAGMA_RANK[b.magma] or 2
        return ra < rb or (ra == rb and (a.nearest.d or 1e6) < (b.nearest.d or 1e6))
    end)
    local groups, stop, why = citizen_groups(), os.clock() + FORGE_SECONDS, nil
    local look = {memo = memo, groups = function() return groups end, late = function(long)
        if not breath then return os.clock() > stop end
        if breath(long) then groups = citizen_groups() end     -- (a dig meanwhile numbers them anew)
        return false
    end}
    for i = 1, math.min(#bodies, 4) do
        local b = bodies[i]
        local lone = b.magma == 'sea' or b.magma == 'cavern' or b.magma == 'surface'
        for dz = 0, 2 * FORGE_LEVELS do
            local z = b.nearest.z + (dz % 2 == 1 and (dz + 1) // 2 or -(dz // 2))
            if lone and dz > 0 then break end
            local m = magma_on(b, z)
            if m then
                local r, w1, late = forge_at(m, b.magma, o, mid, look)
                if r then
                    local p = forge_plan(r, o.shops, m)
                    p.source = {magma = b.magma, d = b.nearest.d, level = z}
                    local bad = too_little(b, p) or job_too_big(p)
                    if not bad then
                        local chk = path_check(p)
                        if not chk.ok then bad = ('dry run: %s at x%d y%d, elevation %d'):format(chk.why, chk.at.x, chk.at.y, chk.at.e) end
                    end
                    if not bad then
                        local fl = forge_flow(p, breath)
                        if fl.ok then p.flow = {tiles = fl.tiles, steps = fl.steps} return p end
                        bad = 'dry run: ' .. fl.why
                    end
                    w1 = bad
                -- (no `later`: the same search would run out again in three days; a season on the fort is another)
                elseif late then return nil, ('the %s magma: %s'):format(tostring(b.magma), w1) end
                why = why or ('the %s magma: %s'):format(tostring(b.magma), tostring(w1))
            end
        end
    end
    return nil, why or 'no magma stands on a level the fort could lead it from'
end

---------------------------------------------------------------------------
-- The steps' own parts (lua/ai-waterworks-steps.lua asks them for a plan of style 'hall')
---------------------------------------------------------------------------

-- the mechanism built into the gate is of a magma-safe stuff: true, false, or nil (not known: never taken for yes)
function mechanism_safe(it) return item_magma_safe(it) end
function gate_mechanisms_safe(id)
    local ok, yes = pcall(function()
        local seen
        for _, ci in ipairs(df.building.find(id).contained_items) do
            if df.item_type[ci.item:getType()] == 'TRAPPARTS' then
                if not item_magma_safe(ci.item) then return false end
                seen = true
            end
        end
        return seen
    end)
    if ok then return yes end
    return nil
end

-- the game told that a liquid may move here again (a tile dug by DFHack beside magma that lies still)
function wake_flow(x, y, z)
    for dx = -1, 1 do for dy = -1, 1 do         -- (the magma beside it may lie in the next block)
        pcall(function() dfhack.maps.enableBlockUpdates(dfhack.maps.getTileBlock(x + dx, y + dy, z), true, true) end)
    end end
end

-- the tiles to dig that are neither dug nor designated: the game takes a designation off warm stone as it is found
function forge_undesignated(cells)
    local out = {}
    for _, c in ipairs(cells) do
        local t = T(c.x, c.y, c.z)
        if t and not t.designated and (t.shape == 'WALL' or c.text == 'h' and t.shape == 'FLOOR')
                and not job_on(c.x, c.y, c.z) then table.insert(out, c) end      -- (one being dug is left to its miner)
    end
    return out
end

-- why the breach waits, or nil: the gate's proof and nobody in the channel
function forge_breach_wait(p, wk)
    if not wk.gate_proven then return 'the gate is not proven yet (seen open, then shut by its lever)' end
    local safe = gate_mechanisms_safe(wk.gate_id)
    if safe == false then return 'the gate\'s mechanism is not magma-safe' end
    if safe == nil then return 'the gate\'s mechanism could not be read' end
    return forge_someone(p)
end

-- everyone alive on the map, not the citizens alone: {{x, y, z}}, or nil (not known)
function everyone()
    local ok, out = pcall(function()
        local l = {}
        for _, u in ipairs(df.global.world.units.active) do
            if not dfhack.units.isDead(u) then
                local x, y, z = dfhack.units.getPosition(u)
                if x then table.insert(l, {x = x, y = y, z = z}) end
            end
        end
        return l
    end)
    return ok and out or nil
end

function forge_someone(p)
    local wet = {}
    for _, c in ipairs(p.wet) do wet[key(c.x, c.y, c.z)] = true end
    for _, h in ipairs(p.holes) do wet[key(h.x, h.y, h.z + 1)] = true end
    local cs = everyone()
    if type(cs) ~= 'table' then return 'who stands where could not be read' end
    for _, c in ipairs(cs) do
        if wet[key(c.x, c.y, c.z)] then return ('someone is in the channel at x%d y%d'):format(c.x, c.y) end
    end
    return nil
end

-- magma where it must never be: on the hall's floor (through a hole), or past the shut gate before it was ever opened
function forge_leak(p, wk)
    for _, h in ipairs(p.holes) do
        for dx = -1, 1 do for dy = -1, 1 do
            local t = T(h.x + dx, h.y + dy, h.z + 1)
            if t and t.liquid and t.magma then return {x = h.x + dx, y = h.y + dy, z = h.z + 1} end
        end end
    end
    if wk.breached_at and not wk.opened_once and not wk.opened_at then
        for _, c in ipairs(p.wet) do
            if not (c.x == p.plug.x and c.y == p.plug.y) then
                local t = T(c.x, c.y, c.z)
                if t and t.liquid then return {x = c.x, y = c.y, z = c.z} end
            end
        end
    end
    return nil
end

-- (0.109 u3) The gate is opened only when the magma has stood at it, shut, for a day, nothing past it. nil, or why it
-- waits, and true to hold. (0.118p) The day counts from the magma's coming, not from the breach: it may be days on its
-- way. Begun at FORGE_WANT, begun anew only when it falls two under it (it sways by one)
function forge_stands(p, wk, dry)
    local d, t = depth_at(p.plug), now()
    local from = d >= FORGE_WANT and (wk.magma_from or t) or d > FORGE_WANT - 2 and wk.magma_from or nil
    if not dry and from ~= wk.magma_from then wk.magma_from = from end
    if d >= FORGE_WANT and t - from >= DAY then return nil end
    if not dry and d < FORGE_WANT and t - (wk.breached_at or t) > FORGE_PROOF_DAYS * DAY then
        return ('no magma came to the gate in %d days of the breach'):format(FORGE_PROOF_DAYS), true
    end
    return ('the shut gate is watched: %d/7 at the breach, nothing past it'):format(d)
end

-- The gate opened on magma: at once (no dwarf's walk to the lever between the look and the opening), with nobody in
-- the channel or on its holes. nil, or why it waits.
function forge_open(p, wk)
    local who = forge_someone(p)
    if who then return who end
    cancel_pulls(wk.lever_id)
    if not pull(wk.lever_id, true) then return 'its lever could not be pulled' end
    return nil
end
