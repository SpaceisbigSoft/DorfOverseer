-- (0.111 5.8, 5.9) The bench's hurry: the cavern scenes staged in minutes instead of a season.
--
-- cavern_open, beast_choke and beast_drop ask what a beast does at the AI's way, its gallery and its Drop, and waited
-- up to 168 game days (half an hour and more) for the dwarves to dig them. Here, on a MARKED COPY only
-- (ai-feat-scenario asks for the mark before it lets any op through), what the AI has ordered at those works is
-- finished at once: DFHack's dig-now for a marked or waiting tile, build-now for a building with its job. The AI
-- itself still takes each step in its own order, by its own rules; nothing it did not order is made but the parts it waits for (SUPPLY).
-- Lever links are left to the mechanics (a day or two): no DFHack tool makes one.
--
--   {op = "hurry", args = {what = "way" | "choke" | "drop" | "bait" | "ambush", clear = true}}
--     clear: a great beast already about (but the Underworld's) is taken off the copy first, as `tidy` does: fort
--     B's own beast kept its caverns sealed, and no second one is staged beside it.
--   (0.112) what = "refuge_stores": the refuge's piles filled out of the fort's own; answers {carried, left} too
--   (0.113) what = "refuge" | "line": what the AI ordered at its refuge or its second line; "refuge_stores" does this too,
--   then the piles. The fourth game waited 21 real minutes for a refuge to be dug.
--   answers {ok, dug, built, removed, left, laid}; asked again and again until the scene is ready.
--
--   (0.117) what = "reserve": what is marked for the water reserve dug (fort B's five miners left a farm room of 36 tiles 99
--   days undug); its gate, lever, well, floor and wall are the dwarves' work, and the plug the AI's own
--
-- A tile one of the fort's stands on, or a hole under him, is left for the next look.
--@ module = true

local DIGS = {Dig = 'Default', DigChannel = 'Channel', CarveUpwardStaircase = 'UpStair', CarveDownwardStaircase = 'DownStair',
              CarveUpDownStaircase = 'UpDownStair', CarveRamp = 'Ramp'}
local SMOOTHS = {SmoothWall = true, SmoothFloor = true, CarveFortification = true}
local FORTS = {STONE = 'StoneFortification', MINERAL = 'MineralFortification', LAVA_STONE = 'LavaFortification'}

local function U() return reqscript('ai-util') end
local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end
local function key(p) return ('%d,%d,%d'):format(p.x, p.y, p.z) end

-- == What belongs to the scene ==

-- {["x,y,z"] = {x, y, z}}: the way's tiles and pieces, and the gallery's or the Drop's
BUDGET = 1.5                   -- (0.113) real seconds of each half: a hall is 147 tiles, and the bench waits ten for an answer; `more`: ask again soon
WORKS = {refuge = 'refuge', refuge_stores = 'refuge', line = 'line', reserve = 'reserve'}
-- (0.117) outside the gates: the bait room (its traps' cages are the haulers', its animal is led there by a dwarf), and the ambush with its lever (its link the mechanics')
OUTSIDE = {}
function OUTSIDE.bait(out, add)
    local A = reqscript('ai-bait')
    local s = A.GAME.load().site
    if s then
        local p = A.parts(s)
        for _, l in ipairs({p.room, p.walls}) do for _, c in ipairs(l) do add(c) end end
    end
    return out
end
function OUTSIDE.ambush(out, add)
    local A, D = reqscript('ai-ambush'), reqscript('ai-drop')
    local g = A.GAME.load()
    if g.site then
        local p = D.parts(g.site)
        for dz = 0, A.LEVELS do add(D.cell(g.site, 0, 0, dz)) end
        for _, l in ipairs({p.tunnel, p.deck, p.upper}) do for _, c in ipairs(l) do add(c) end end
        add(g.lever)
    end
    return out
end
-- (0.117) every tile the reserve digs but its plug, while it digs: {} at any other stage
RESERVE_DIGS = {dig = true, tunnel = true, shaft = true}
function reserve_tiles(add)
    local L = reqscript('ai-lake-cistern')
    local d = L.load_state()
    local p = d.plan
    if not p or not RESERVE_DIGS[d.stage] then return end
    local zb, h = p.zb or p.zr, L.HALF or 2
    local function at(c, z) add({x = c.x, y = c.y, z = z}) end
    for _, c in ipairs(p.gallery or {}) do at(c, p.zw) end
    for x = p.x - 1, p.x + 2 do for y = p.y - 1, p.y + 1 do at({x = x, y = y}, p.zw) end end
    for z = zb, p.zw do at(p, z) at(p.stair, z) end
    for x = p.x - h, p.x + h do for y = p.y - h, p.y + h do at({x = x, y = y}, zb) end end
    for _, c in ipairs(L.S_inner(p)) do at(c, p.zr) end
    for i = 1, #p.tunnel - 1 do at(p.tunnel[i], p.zr) end
end
function tiles(what)
    local out = {}
    local function add(p) if type(p) == 'table' and tonumber(p.x) and tonumber(p.y) and tonumber(p.z) then out[key(p)] = {x = p.x, y = p.y, z = p.z} end end
    if what == 'reserve' then reserve_tiles(add) return out end
    if WORKS[what] then
        for _, w in pairs(reqscript('ai-defence-works').GAME.load().works or {}) do
            if w.kind == WORKS[what] and w.site and not w.given_up then
                local L = reqscript('ai-defence-plans').LAYOUTS[w.kind](w.site)
                for _, c in ipairs(L.digs) do add(c) end
                for _, c in ipairs(L.pieces) do if c.mode == 'build' then add(c.spot and w.lever or c) end end
            end
        end
        return out
    end
    if OUTSIDE[what] then return OUTSIDE[what](out, add) end
    local CW = reqscript('ai-cavern-way')
    local d = U().site_get(CW.SITE_KEY, {})
    if type(d) ~= 'table' or type(d.plan) ~= 'table' then return out end
    for _, c in ipairs(CW.plan_cells(d.plan)) do add(c) end
    add(d.lever); add(d.bridge_lever)
    local function all(list) for _, c in ipairs(list or {}) do add(c) end end
    if what == 'choke' then
        local C = reqscript('ai-choke')
        local s = C.GAME.load().site
        if s then local p = C.parts(s); all(p.passage); all(p.gallery); all(p.slits) end
    elseif what == 'drop' then
        local D = reqscript('ai-drop')
        local g = D.GAME.load()
        if g.site then
            local p = D.parts(g.site)
            all(p.deck); all(p.upper)
            add(p.bait)
        end
        add(g.lever)
    end
    return out
end

-- == The game (tests replace GAME's functions) ==

GAME = {}
function GAME.run(name, p) return try(dfhack.run_command_silent, name, key(p), key(p)) end
function GAME.info(p) return reqscript('ai-builder').tile_info(p.x, p.y, p.z) end
function GAME.folk()
    local at = {}
    for _, u in ipairs(U().citizens(true)) do
        at[key(u.pos)] = true
        at[key({x = u.pos.x, y = u.pos.y, z = u.pos.z - 1})] = true      -- (the floor he would land on, and what is under him)
    end
    return at
end
-- the jobs at these tiles: {{job, kind, at}}
function GAME.jobs(want)
    local out = {}
    for _, j in require('utils').listpairs(df.global.world.jobs.list) do
        local k = key(j.pos)
        if want[k] then out[#out + 1] = {job = j, kind = df.job_type[j.job_type], at = want[k]} end
    end
    return out
end
-- a waiting dig job turned back into the mark it was made of (dig-now goes by the marks)
function GAME.mark(row)
    local des = dfhack.maps.getTileFlags(row.at.x, row.at.y, row.at.z)
    local dig, smooth = DIGS[row.kind], SMOOTHS[row.kind]
    if not (dig or smooth) or not dfhack.job.removeJob(row.job) then return false end
    if dig then des.dig = df.tile_dig_designation[dig] else des.smooth = 1 end
    dfhack.maps.getTileBlock(row.at.x, row.at.y, row.at.z).flags.designated = true
    return true
end
function GAME.marked(p)
    local des = dfhack.maps.getTileFlags(p.x, p.y, p.z)
    return des ~= nil and (des.dig ~= df.tile_dig_designation.No or des.smooth ~= 0)
end
function GAME.unmark(p)
    local des = dfhack.maps.getTileFlags(p.x, p.y, p.z)
    des.dig, des.smooth = df.tile_dig_designation.No, 0
end
-- a smoothed wall made a fortification by its tile type (should dig-now not carve one)
function GAME.carve(p, material)
    local tt = df.tiletype[FORTS[material] or '']
    if not tt then return false end
    dfhack.maps.getTileBlock(p.x, p.y, p.z).tiletype[p.x % 16][p.y % 16] = tt
    return true
end
function GAME.unsuspend(j) j.flags.suspend = false end
-- (0.118d) buildingplan's own, its parts not found yet: suspended till they are. Let go without them a builder comes, finds none and DF
-- takes the building away: the cavern way's door went so eleven times on 27 Dec, back to the end of the queue for a door each time
function GAME.planned(j) return reqscript('ai-builder').is_planned(dfhack.job.getHolder(j)) == true end
function GAME.built(p)
    local b = dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z))
    return b == nil or b:getBuildStage() >= b:getMaxBuildStage()
end
function GAME.greats(T)
    local out, d = {}, dfhack.units
    for _, u in ipairs(df.global.world.units.active) do
        if d.isActive(u) and not d.isDead(u) and d.isGreatDanger(u) and not u.flags1.caged and not u.flags1.chained
                and not T.shut_below(u) and not d.isCitizen(u, true) then out[#out + 1] = u end
    end
    return out
end
function GAME.vanish(u)
    local E = reqscript('exterminate')
    E.killUnit(u, E.killMethod.DISINTEGRATE)
end

-- A forgotten beast's race ({index}) with no breath, spit or web and that burns nobody: what the gallery is for (ai-choke
-- GAME.breathes); one that has any is never fought there, and the scene would be void.
function quiet(race)
    return try(function()
        for _, c in ipairs(df.global.world.raws.creatures.all[race.index].caste) do
            if #c.body_info.interactions > 0 or c.flags.IMMOLATE then return false end
        end
        return true
    end) == true
end

-- == The op ==

-- (0.112) the refuge's piles filled by hand, out of the fort's own (nothing is made): the scene `refuge_stocked`, so
-- that its bridge can be tried whatever the haulers do. Asked again and again; before the piles stand it waits.
STORES = {{name = 'AI refuge drink', kind = 'DRINK', want = 'want_drink', have = 'drink'}, {name = 'AI refuge meals', kind = 'FOOD', want = 'want_meals', have = 'meals'}}
function GAME.refuge()             -- (0.113) its piles stand: beds may still be missing
    for _, w in ipairs(reqscript('ai-defence-works').report().works) do
        if w.kind == 'refuge' and (w.state == 'ready' or w.linked and w.stage == 'build' and (w.phase or 0) > 3) then return w end
    end
end
function GAME.pile(name)
    for _, b in ipairs(df.global.world.buildings.other.STOCKPILE) do if tostring(b.name) == name then return b end end
end
function GAME.carry(it, at)
    try(function() reqscript('ai-store-watch').hand(it) end)              -- (0.114: told apart from what the haulers bring)
    return dfhack.items.moveToGround(it, xyz2pos(at.x, at.y, at.z))
end
function stores(dry)
    local out, w = {ok = true, what = 'hurry', dug = 0, built = 0, carried = 0, left = 0, removed = {}, dry_run = dry or nil}, GAME.refuge()
    if not w then out.wait = 'the refuge does not stand yet' return out end
    local F = reqscript('ai-defence-audit').FILL
    for _, s in ipairs(STORES) do
        local b, lack = GAME.pile(s.name), (w[s.want] or 0) - (w[s.have] or 0)
        if b and lack > 0 then
            -- (0.113) by hand any tile will do, one with a stone or an empty barrel on it too: the fourth game's piles had six
            -- of eleven free and were left at 136 of 208
            local free = F.free(b, {})
            for y = b.y1, b.y2 do for x = b.x1, b.x2 do free[#free + 1] = {x = x, y = y, z = b.z} end end
            for _, row in ipairs((F.sources(s.kind, nil))) do
                if lack <= 0 or #free == 0 then break end
                if dry or try(GAME.carry, row.it, free[1]) then
                    table.remove(free, 1)
                    out.carried, lack = out.carried + 1, lack - row.units
                end
            end
            out.left = out.left + math.max(0, lack)
        end
    end
    return out
end

-- (0.118) The mechanisms (and the bait room's cages) a work waits for, laid down when it is at the step that wants them. In the eighth
-- game fort B never had one to spare: its siege lane took five as they were made, one by one, and the refuge's lever waited 27 days for its
-- link. The Drop has 35 days, a leak's scene 40. Topped up while fewer lie free, LAID_MAX of a kind in one game.
SUPPLY = {drop = {TRAPPARTS = 4, at = {support = true, lever = true, link = true}}, ambush = {TRAPPARTS = 4, at = {support = true, lever = true, link = true}},
          bait = {TRAPPARTS = 3, CAGE = 3, CHAIN = 1, at = {walls = true, traps = true, cages = true, chain = true}},
          reserve = {TRAPPARTS = 4, at = {gate = true, link = true, top = true, floor = true, well = true}}}
-- (0.118) and the door of the cavern way, which the three scenes at it wait for: the ninth game's stone door (order 1632) lay 25 days
-- with nobody at it and was called off; the way was through on day 22 of the Drop's 35, and the Drop not done in the rest
WAY_DOOR = {way = true, choke = true, drop = true}
LAID_MAX = 40
LAID = LAID or {}
-- (0.118d) and once the way is through too: on 27 Dec a well's gallery took the free one, the laid one opened the way, and none was left for
-- the way's own doorway. One that is placed and waits: laid whatever lies free (buildingplan can't find that one, or others are before it)
function GAME.lacks_door()
    local r = reqscript('ai-cavern-way').report()
    if r.state == 'door_building' then return reqscript('ai-builder').is_planned(df.building.find(r.door_id)) == true end
    return (r.state == 'breach' or r.state == 'breaching' or r.state == 'door') and r.doors_free == 0
end
-- buildingplan gives out what was just laid now, not at its next turn (599 ticks)
function GAME.give_out() require('plugins.buildingplan').doCycle() end
function GAME.stage_of(what)
    if what == 'reserve' then return reqscript('ai-lake-cistern').load_state().stage end
    return reqscript('ai-' .. what).report().stage
end
function GAME.free_of(kind)
    if kind == 'TRAPPARTS' then return reqscript('ai-gates').free_mechanism_count(30) end
    local n = 0
    for _, it in ipairs(df.global.world.items.other[kind]) do if U().item_free(it) then n = n + 1 end end
    return n
end
function GAME.lay(kind, T)
    local mi = dfhack.matinfo.find('INORGANIC:IRON')
    local ig = T and T.interior_group()      -- (0.118) at the feet of one inside: nobody fetches what lies beyond a shut gate
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if dfhack.units.isAdult(u) and (not ig or ig <= 0 or T.group(u.pos) == ig) then
            local items = dfhack.items.createItem(u, df.item_type[kind], -1, mi.type, mi.index, false)
            for _, it in ipairs(items) do it.flags.forbid = false end
            return #items
        end
    end
    return 0
end
function supply(what, T)
    local want, laid = SUPPLY[what], 0
    if WAY_DOOR[what] and try(GAME.lacks_door) == true and (LAID.DOOR or 0) < LAID_MAX then
        laid = try(GAME.lay, 'DOOR', T) or 0
        LAID.DOOR = (LAID.DOOR or 0) + laid
        if laid > 0 then try(GAME.give_out) end
        return laid > 0 and laid or nil              -- (no Drop and no gallery before the way is through)
    end
    if not want or not want.at[try(GAME.stage_of, what) or ''] then return nil end
    for _, kind in ipairs({'TRAPPARTS', 'CAGE', 'CHAIN'}) do
        local free = want[kind] and try(GAME.free_of, kind)
        for _ = 1, free and want[kind] - free or 0 do
            local n = (LAID[kind] or 0) < LAID_MAX and try(GAME.lay, kind, T) or 0
            LAID[kind], laid = (LAID[kind] or 0) + n, laid + n
        end
    end
    return laid > 0 and laid or nil
end

function stage(a, dry, T)
    local laid = not dry and supply(a.what, T) or nil
    local r = hurry(a, dry, T)
    if laid then r.laid = laid end
    return r
end

function hurry(a, dry, T)
    if a.what == 'refuge_stores' then
        local r = stores(dry)
        if r.wait == nil and r.left == 0 then return r end
        local w = works(a, dry, T)
        w.carried, w.left, w.wait = r.carried, w.left + r.left, r.wait
        return w
    end
    if a.what == 'reserve' then            -- (its rock is kept from every dig but its own)
        return reqscript('ai-lake-cistern').LAKE_PART_LOCALS.mine(works, a, dry, T)
    end
    return works(a, dry, T)
end

function works(a, dry, T)
    local out = {ok = true, what = 'hurry', dug = 0, built = 0, left = 0, removed = {}, dry_run = dry or nil}
    if a.clear and not WORKS[a.what] then
        for _, u in ipairs(GAME.greats(T)) do
            out.removed[#out.removed + 1] = T.plain_name(u)
            if not dry then GAME.vanish(u) end
        end
    end
    if a.what == 'line' and type(a.at) == 'string' and not dry then
        -- (0.115) a line behind another way in than the AI would choose, ordered here step by step: none fits behind its own choice
        local ok, r = pcall(function() return reqscript('ai-defence-works').step('line', a.at, {}, false) end)
        out.ordered = ok and (r.stage or r.error) or tostring(r):sub(1, 160)
        -- (0.115 review) its place still looked for: asked again soon, and not given up for the AI's own refusal meanwhile
        if ok and (r.searching or r.waiting and not r.stage) then out.more, out.seeking = true, true end
    end
    local want = tiles(a.what)
    if next(want) == nil then out.wait = (WORKS[a.what] or OUTSIDE[a.what]) and 'no place for it is chosen yet' or 'no way is planned yet' return out end
    local jobs = GAME.jobs(want)
    if dry then out.left = #jobs return out end
    local folk, carving = GAME.folk(), {}
    local till = os.clock() + BUDGET
    for _, r in ipairs(jobs) do
        if os.clock() > till then out.more = true break end
        local k = key(r.at)
        if r.kind == 'ConstructBuilding' and try(GAME.planned, r.job) then out.left = out.left + 1
        elseif r.kind == 'ConstructBuilding' then
            GAME.unsuspend(r.job)
            GAME.run('build-now', r.at)
            if try(GAME.built, r.at) then out.built = out.built + 1 else out.left = out.left + 1 end
        elseif (DIGS[r.kind] or SMOOTHS[r.kind]) and not folk[k] then
            if try(GAME.mark, r) then carving[k] = r.kind == 'CarveFortification' else out.left = out.left + 1 end
        elseif DIGS[r.kind] or SMOOTHS[r.kind] then out.left = out.left + 1 end
    end
    for k, p in pairs(want) do
        if os.clock() > till + BUDGET then out.more = true break end
        if GAME.marked(p) then
            if folk[k] or try(function() return U().dig_forbidden(p.x, p.y, p.z) end) then out.left = out.left + 1      -- (never by adamantine's edge)
            else
                local was = GAME.info(p) or {}
                GAME.run('dig-now', p)
                local now = GAME.info(p) or {}
                -- (smooth and marked to be smoothed is DF's mark for a fortification)
                if now.shape == 'WALL' and (carving[k] or was.smoothed) and was.shape == 'WALL' then
                    if GAME.carve(p, now.material) then GAME.unmark(p); now = GAME.info(p) or {} end
                end
                if GAME.marked(p) then out.left = out.left + 1
                elseif now.shape ~= was.shape or now.smoothed ~= was.smoothed then out.dug = out.dug + 1
                else out.left = out.left + 1 end
            end
        end
    end
    return out
end
