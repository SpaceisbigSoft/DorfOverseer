-- ai-scenario-waited (0.118): three scenes for switches that had none and waited for luck in a `long` (brain/scenario_waited.py).
--
-- Called by ai-feat-scenario alone, which refuses every fort but a marked copy of the bench's own before it comes here.
-- T: that file's own readers and helpers; the record and its looks are ai-scenario-scenes' (begin_scene, facts).
--
--   tree_up   {}   (gates_tree_stair_on) A grown civilian set on a branch of a tall tree, UP_MIN levels or more over the ground, where
--                  the AI's own search (ai-tree-stair site) finds room for a stair beside him. Nothing else is done: that he
--                  is cut off, the stair and his way down are the AI's and DF's.
--                  {unit, x, y, z, up, asked_at, begun (steps), stairs (his own: he has a way down), given_up,
--                   marked_at (the tree is to be felled), down_at, dead_at, moved (tiles he went up there)}
--   seal_door {}   (seal_round_on) The caverns are sealed. An iron door built in one of the fort's own rooms, on a tile one walks
--                  round, locked and put on the seal's record and its list of openings, as the door of B's well gallery
--                  was (137,155,159: games 7 and 8, found open 23 and 25 times). The seal's own watcher does the rest.
--                  {door, x, y, z, on (the switch as the game has it), round_at (known to part nothing), let_at, open_ticks, relocked,
--                   passed (ticks one of ours stood in it), leak_at, others_at (another door of the seal found open after it), ended_at, gone_at}
--   lost_below {off} (caverns_lost_on) One dwarf set on the floor of a found cavern that reads shut, on ground nothing of the fort's
--                  stands on; for STAY ticks the bridge's own reading of the caverns is asked every READ ticks; then he is set back.
--                  off = true: played with the switch off (its own proof: the cavern reads open).
--                  {unit, cavern, on, reads, lost_reads, open_at, home_at, dead_at, back_at, after (the reading once he was back)}
--@ module = true

UP_MIN, UP_MAX = 3, 8          -- levels over the ground (gates_tree_stair_fall is 3)
TREES, TILES, SECONDS = 2000, 60000, 3
ROOMS = 6000                   -- tiles looked at for a door's place
STAY, READ = 2 * 1200, 400
OTHERS = 600
ALONE = 20                     -- no danger so near the spot below

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end
local function reject(why) return {ok = false, rejected = true, error = why} end
local function key(p) return ('%d,%d,%d'):format(p.x, p.y, p.z) end
local function dist(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) end

-- == The game (tests replace GAME's functions) ==

GAME = {}
function GAME.now() return df.global.cur_year * 403200 + df.global.cur_year_tick end
function GAME.unit(id)
    local u = df.unit.find(id)
    return u and dfhack.units.isActive(u) and not dfhack.units.isDead(u) and u or nil
end
function GAME.folk() return dfhack.units.getCitizens(true) end
function GAME.put(u, p) return dfhack.units.teleport(u, xyz2pos(p.x, p.y, p.z)) end
function GAME.stand(p, sky) return reqscript('ai-spawn').standable(p.x, p.y, p.z, sky) end
-- the grown trees, {pos = the foot, dx, dy = half their crown, high = levels}
function GAME.trees()
    local out = {}
    for _, p in ipairs(df.global.world.plants.all) do
        local t = p.tree_info
        -- (0.118: by `subterranean`, a trunk stands under its own crown. The caverns' trees lie under the fort, so they came first
        -- and used up every look: fort B has 292 of them, none of any use)
        if t and t.body_height > UP_MIN and not dfhack.maps.getTileFlags(p.pos.x, p.pos.y, p.pos.z).subterranean then
            out[#out + 1] = {pos = {x = p.pos.x, y = p.pos.y, z = p.pos.z}, dx = t.dim_x // 2, dy = t.dim_y // 2, high = t.body_height}
        end
    end
    return out
end
function GAME.tile(x, y, z) return reqscript('ai-gates').tile(x, y, z) end
function GAME.is_branch(x, y, z)
    local s = try(GAME.shape, {x = x, y = y, z = z})
    return s == 'BRANCH' or s == 'TRUNK_BRANCH'
end
-- a tuft of leaves made air
function GAME.cut(x, y, z)
    local b = dfhack.maps.getTileBlock(x, y, z)
    b.tiletype[x % 16][y % 16] = df.tiletype.OpenSpace
    dfhack.maps.enableBlockUpdates(b, true, true)
end
function GAME.stair() return reqscript('ai-tree-stair') end
function GAME.perch(p, g) return reqscript('ai-feat-gates').perch(reqscript('ai-gates'), p, g) end
function GAME.marked(p)
    local plant = dfhack.maps.getPlantAtTile(p.x, p.y, p.z)
    return plant ~= nil and dfhack.designations.isPlantMarked(plant)
end
function GAME.seal() return reqscript('ai-feat-seal') end
function GAME.threats() return reqscript('ai-threats') end
function GAME.util() return reqscript('ai-util') end
function GAME.build(p) return reqscript('ai-scenario-hatch').GAME.build(p, 'door', {'Door', 'DOOR'}) end
function GAME.building(id) return df.building.find(tonumber(id) or -1) end
function GAME.stands(b) return b:getBuildStage() >= b:getMaxBuildStage() end
function GAME.free(p) return dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z)) == nil end
function GAME.shape(p) return df.tiletype_shape[df.tiletype.attrs[dfhack.maps.getTileType(p.x, p.y, p.z)].shape] end
function GAME.deep() return reqscript('ai-bridge').get_deep() end
function GAME.seen(name) return reqscript('ai-cavern-scan').CAVERN_SCAN.caverns[name].seen end
function GAME.lost_on() return reqscript('ai-cavern-ways').switch('lost') == true end
-- the walk groups something of the fort's stands on, and where the dangers are
function GAME.built_on(group)
    local out = {}
    for _, b in ipairs(df.global.world.buildings.all) do
        -- (a locked hatch over a well's old stair stands on the cavern's own walk: it is the barrier)
        if try(function() return b.door_flags.forbidden end) ~= true then out[group({x = b.centerx, y = b.centery, z = b.z}) or 0] = true end
    end
    return out
end
function GAME.dangers()
    local out = {}
    for _, u in ipairs(df.global.world.units.active) do
        if dfhack.units.isActive(u) and not dfhack.units.isDead(u) and dfhack.units.isDanger(u) then out[#out + 1] = u.pos end
    end
    return out
end
function GAME.begin(op, scene, beat, fn, T) return reqscript('ai-scenario-scenes').begin_scene(op, scene, beat, fn, T) end

-- a grown civilian inside who may go out (ai-scenario-people may_go_out), or nil and why
local function one(T)
    local may, why = T.may_go_out()
    if not may then return nil, why end
    for _, u in ipairs(GAME.folk()) do
        if u.military.squad_id == -1 and may(u) then return u end
    end
    return nil, 'no grown civilian inside who is free to go'
end

-- the scene over (tidy) and he still where it put him: back to where he was, or the next scene has one cut off
function bring_home(id, home)
    local u = GAME.unit(id)
    if u then try(GAME.put, u, home) end
end

-- == A dwarf in a crown ==

SETTLED = 400
UP_THERE = {BRANCH = true, TRUNK_BRANCH = true, TWIG = true, EMPTY = true, RAMP_TOP = true, STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}

-- (0.118) the trees looked at by the asks before this one: a search cut short goes on where it stopped
LOOKED = LOOKED or {}

-- {x, y, z, up, foot, cut}: a branch the AI's own stair could be built beside, the nearest tree to the fort first; or nil and why.
-- cut: where no branch has open air beside it, one that has only leaves there: the bench cuts them (the tufts, {x, y, z})
function branch(T, ig)
    local folk, sx, sy = GAME.folk(), 0, 0
    for _, u in ipairs(folk) do sx, sy = sx + u.pos.x, sy + u.pos.y end
    if #folk == 0 then return nil, 'no citizens' end
    local mid = {x = sx // #folk, y = sy // #folk}
    local trees, TS = GAME.trees(), GAME.stair()
    table.sort(trees, function(a, b) return dist(a.pos, mid) < dist(b.pos, mid) end)
    local looks, seen, limbs, till = 0, 0, 0, os.clock() + SECONDS
    local open, leafy = {tile = GAME.tile}, {}
    function leafy.tile(x, y, z)
        local t = GAME.tile(x, y, z)
        return t and t.shape == 'TWIG' and {shape = 'EMPTY', material = 'AIR', depth = t.depth, occupied = t.occupied} or t
    end
    local spare
    local function fits(G, p, g, t)
        local s = TS.site(G, p, ig)
        if not s or p.z - s.g < UP_MIN then return nil end
        local perch = GAME.perch(p, g)
        if not perch or perch.kind ~= 'tree' or (perch.up or 0) < UP_MIN then return nil end
        p.up, p.foot = perch.up, t.pos
        return s
    end
    local function tree(t)
        for z = t.pos.z + UP_MIN, t.pos.z + math.min(UP_MAX, t.high - 1) do
            for x = t.pos.x - t.dx, t.pos.x + t.dx do
                for y = t.pos.y - t.dy, t.pos.y + t.dy do
                    looks = looks + 1
                    if looks > TILES or os.clock() > till then return nil, true end
                    if GAME.is_branch(x, y, z) then
                        local p = {x = x, y = y, z = z}
                        local h, g = GAME.tile(x, y, z), T.group(p)
                        if h and h.material == 'TREE' and g and g ~= ig and GAME.stand(p) then
                            limbs = limbs + 1
                            if fits(open, p, g, t) then return p end
                            local s = not spare and fits(leafy, p, g, t)
                            if s then
                                spare, p.cut = p, {}
                                for zz = s.g + 1, z do
                                    if GAME.tile(s.x, s.y, zz).shape == 'TWIG' then p.cut[#p.cut + 1] = {x = s.x, y = s.y, z = zz} end
                                end
                            end
                        end
                    end
                end
            end
        end
    end
    local over
    for i = 1, math.min(TREES, #trees) do
        local t = trees[i]
        if not LOOKED[key(t.pos)] then
            local p
            p, over = tree(t)
            if p then return p end
            if over then break end
            seen, LOOKED[key(t.pos)] = seen + 1, true
        end
    end
    if spare then LOOKED[key(spare.foot)] = nil return spare end      -- (found again when it is staged after a dry run)
    if not over then LOOKED = {} end            -- (each was looked at: from the first again, a gate may stand open by then)
    return nil, ('no branch %d levels up with open air or leaves alone beside it down to the fort\'s own ground: %d of %d trees looked at this time, %d branches one can stand on%s')
        :format(UP_MIN, seen, #trees, limbs, over and ', the rest at the next ask' or '')
end

local function tree_up(_, dry, T)
    local d = T.danger_about(false)
    if d then return reject('there is already a threat on the map (' .. T.plain_name(d) .. ')') end
    local ig = T.interior_group()
    if not ig or ig <= 0 then return reject('the fort\'s own walk area could not be read') end
    local p, why = branch(T, ig)
    if not p then return reject(why) end
    local u, no = one(T)
    if not u then return reject(no) end
    if dry then return {ok = true, dry_run = true, spot = p, up = p.up} end
    local home = {x = u.pos.x, y = u.pos.y, z = u.pos.z}
    for _, c in ipairs(p.cut or {}) do GAME.cut(c.x, c.y, c.z) end
    T.drop_job(u)
    if not try(GAME.put, u, p) or key(u.pos) ~= key(p) then return {ok = false, error = T.plain_name(u) .. ' could not be set on the branch'} end
    local TS = GAME.stair()
    local run = GAME.begin('tree_up', {unit = u.id, x = p.x, y = p.y, z = p.z, up = p.up, cut = p.cut and #p.cut or nil, stairs = 0, given_up = 0, moved = 0}, 25, function(run, s)
        local t = GAME.now()
        if s.dead_at or s.down_at and t - s.down_at > SETTLED then return end      -- (the AI's own look comes every 100 ticks)
        local r = TS.report()
        local mine = false
        for _, x in ipairs(r.list or {}) do
            if x.unit_id == s.unit then mine = true; s.asked_at, s.begun, s.held = s.asked_at or t, math.max(s.begun or 0, x.begun or 0), x.held end
        end
        -- (the AI counts for the whole fort: his is what was added as his own stair left its list)
        if run.mine and not mine then
            local done, up = (r.done or 0) - run.done, (r.given_up or 0) - run.given_up
            -- (one done and one given up at one look: which was his is not known)
            if done > 0 and up > 0 then s.unsure = true else s.stairs, s.given_up = s.stairs + done, s.given_up + up end
        end
        run.mine, run.done, run.given_up = mine, r.done or 0, r.given_up or 0
        local w = GAME.unit(s.unit)
        if not w then s.dead_at = t return end
        s.moved = math.max(s.moved, dist(w.pos, p))
        if not s.marked_at and try(GAME.marked, p.foot) then s.marked_at = t end
        -- (on ground of the fort's own walk at two looks together: not on the stair, nor on a branch the stair has joined to it)
        local h = GAME.tile(w.pos.x, w.pos.y, w.pos.z)
        local home = h and not UP_THERE[h.shape] and run.T.group(w.pos) == run.T.interior_group()
        run.low = home and (run.low or 0) + 1 or 0
        if run.low >= 2 and not s.down_at then s.down_at = t end
    end, T)
    run.unmake = function() if not run.scene.down_at then bring_home(u.id, home) end end
    return {ok = true, what = 'tree_up', units = {}, men = {u.id}, spot = p, name = ('%s, %d levels up a tree'):format(T.plain_name(u), p.up)}
end

-- == A door of the seal that parts nothing ==

-- only: this layer's (two sealed caverns: pairs gives either first)
local function sealed(td, only)
    for layer, rec in pairs(td.sealed or {}) do
        if (only == nil or layer == only) and type(rec) == 'table' and not rec.opening then return rec, layer end
    end
end

-- a floor along a room's wall, the fort's own floor on its other five sides: a door fits (DF wants the wall), one walks round it
function door_spot(T, ig)
    local function own(x, y, z)
        local p = {x = x, y = y, z = z}
        return GAME.shape(p) == 'FLOOR' and T.group(p) == ig and GAME.free(p)
    end
    local seen, looks = {}, 0
    for r = 0, 12 do
        for _, u in ipairs(GAME.folk()) do
            for dx = -r, r do
                for dy = -r, r, math.abs(dx) == r and 1 or math.max(1, 2 * r) do
                    local p = {x = u.pos.x + dx, y = u.pos.y + dy, z = u.pos.z}
                    if not seen[key(p)] then
                        seen[key(p)], looks = true, looks + 1
                        if looks > ROOMS then return nil end
                        if own(p.x, p.y, p.z) and T.outside(p) == false then
                            for _, d in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
                                local a, ok = {-d[2], d[1]}, GAME.shape({x = p.x + d[1], y = p.y + d[2], z = p.z}) == 'WALL'
                                for i = -1, 1 do
                                    ok = ok and own(p.x + i * a[1] - d[1], p.y + i * a[2] - d[2], p.z) and (i == 0 or own(p.x + i * a[1], p.y + i * a[2], p.z))
                                end
                                for _, w in ipairs(ok and GAME.folk() or {}) do ok = ok and key(w.pos) ~= key(p) end      -- (nobody stands where it goes)
                                if ok then return p end
                            end
                        end
                    end
                end
            end
        end
    end
end

local function seal_door(_, dry, T)
    local TH, S, U = GAME.threats(), GAME.seal(), GAME.util()
    if not sealed(TH.load_state()) then return reject('the caverns are not sealed: no door is on the seal\'s record') end
    local ig = T.interior_group()
    if not ig or ig <= 0 then return reject('the fort\'s own walk area could not be read') end
    local p = door_spot(T, ig)
    if not p then return reject('no floor along a wall of the fort\'s own rooms that one walks round') end
    if dry then return {ok = true, dry_run = true, spot = p} end
    local id, why = GAME.build(p)
    if not id then return {ok = false, error = 'the door: ' .. tostring(why)} end
    local b = GAME.building(id)
    U.shut_door(b, true)
    U.lock_door(b, true, 'seal')
    local td = TH.load_state()
    local rec, layer = sealed(td)
    if not rec or b.door_flags.forbidden ~= true then return {ok = false, error = 'the door is there, but it would not lock or the seal is gone'} end
    rec.ids = rec.ids or {}
    table.insert(rec.ids, id)
    TH.note_opening(td, p.x, p.y, p.z, 'gate', 'the bench\'s door', GAME.now())      -- (as a gallery's door: what the seal locks again if it may)
    U.site_put(TH.STATE_KEY, td)
    TH.hold_seal_doors(td)
    GAME.begin('seal_door', {door = id, x = p.x, y = p.y, z = p.z, layer = tostring(layer), open_ticks = 0, relocked = 0, passed = 0}, 25, function(run, s)
        local t, d, state = GAME.now(), S.load_state(), TH.load_state()
        local dt = t - (run.looked or run.start)
        local mine, now_rec = GAME.building(s.door), sealed(state, layer)
        if not mine then s.gone_at = s.gone_at or t return end
        if not now_rec and not s.ended_at then s.ended_at = t end
        if s.ended_at then return end
        s.on = d.round_on == true
        s.found = tonumber(d.found[tostring(s.door)]) or s.found
        if d.round[tostring(s.door)] and not s.round_at then s.round_at = t end
        if d.free[key(p)] and not s.let_at then s.let_at = t end
        for _, r in ipairs(S.SEEN and S.SEEN.rows or {}) do if tonumber(r.door) == s.door then s.state, s.why = r.state, r.why end end
        if #(S.SEEN and S.SEEN.leak or {}) > 0 then s.leak_at, s.leak = s.leak_at or t, tostring(S.SEEN.leak[1]) end
        if not s.let_at then return end
        if mine.door_flags.forbidden then
            if run.was_open then s.relocked = s.relocked + 1 end
            run.was_open = false
        else
            s.open_ticks, run.was_open = s.open_ticks + dt, true
        end
        for _, u in ipairs(GAME.folk()) do if key(u.pos) == key(p) then s.passed = s.passed + dt break end end
        local loose
        for _, other in ipairs(now_rec.ids or {}) do
            local o = tonumber(other) ~= s.door and GAME.building(other)
            if o and o.door_flags.forbidden == false and GAME.stands(o) then loose = tonumber(other) end
        end
        -- (found open for a moment and locked again is the seal's everyday: OTHERS ticks together)
        run.loose = loose and (run.loose or t) or nil
        if loose and t - run.loose >= OTHERS and not s.others_at then s.others_at, s.other = t, loose end
    end, T)
    return {ok = true, what = 'seal_door', units = {}, spot = p, name = 'a door of the seal that parts nothing'}
end

-- == One lost on a sealed cavern's floor ==

-- {p, name}: a seen floor of a found cavern that reads shut, on ground with nothing of the fort's; or nil and why
function below(T, ig)
    local why, built, foes = 'no cavern is found yet', nil, nil
    for _, c in ipairs(GAME.deep().caverns or {}) do
        if c.discovered and c.open then why = tostring(c.name) .. ' reads open to the fort already'
        elseif c.discovered and c.lost then why = 'somebody is lost in ' .. tostring(c.name) .. ' already'
        elseif c.discovered then
            built, foes = built or GAME.built_on(T.group), foes or GAME.dangers()
            why = 'no floor of ' .. tostring(c.name) .. ' that is seen, dry and out of a danger\'s way'
            local list = GAME.seen(c.name) or {}
            for i = #list, 1, -1 do
                local p = list[i]
                local g = T.group(p)
                if g and g > 0 and g ~= ig and not built[g] and GAME.stand(p) then
                    local near = false
                    for _, f in ipairs(foes) do near = near or T.group(f) == g or dist(f, p) <= ALONE and math.abs(f.z - p.z) <= ALONE end
                    if not near then return {x = p.x, y = p.y, z = p.z}, c.name end
                end
            end
        end
    end
    return nil, why
end

local function lost_below(a, dry, T)
    local ig = T.interior_group()
    if not ig or ig <= 0 then return reject('the fort\'s own walk area could not be read') end
    if not GAME.lost_on() and a.off ~= true then return reject('caverns_lost_on has not reached the game yet') end
    local p, name = below(T, ig)
    if not p then return reject(name) end
    local u, no = one(T)
    if not u then return reject(no) end
    if dry then return {ok = true, dry_run = true, spot = p, cavern = name} end
    local home = {x = u.pos.x, y = u.pos.y, z = u.pos.z}
    T.drop_job(u)
    if not try(GAME.put, u, p) or key(u.pos) ~= key(p) then return {ok = false, error = T.plain_name(u) .. ' could not be set down there'} end
    local function row()
        for _, c in ipairs(GAME.deep().caverns or {}) do if c.name == name then return c end end
        error(tostring(name) .. ' is not in the reading')
    end
    local run = GAME.begin('lost_below', {unit = u.id, cavern = name, x = p.x, y = p.y, z = p.z, reads = 0, lost_reads = 0}, 25, function(run, s)
        local t = GAME.now()
        if s.dead_at or s.after then return end
        local w = GAME.unit(s.unit)
        if not w then s.dead_at = t return end
        if not s.back_at then
            local g = run.T.group(w.pos)
            if g and g == run.T.interior_group() then s.home_at = s.home_at or t end      -- (a way up is open: he walked it)
            if t - run.start >= STAY or s.home_at then
                if not s.home_at and not try(GAME.put, w, home) then error('he could not be set back') end
                s.back_at, run.read_at = t, t             -- (the walk map gets its time)
                return
            end
        end
        -- (the walk map is DF's own, some ticks behind; the reading takes a quarter of a second)
        if t - (run.read_at or s.back_at or run.start) < READ then return end
        run.read_at = t
        local c = row()
        s.on = GAME.lost_on()
        if s.back_at then s.after = {open = c.open == true, lost = c.lost} return end
        s.reads = s.reads + 1
        if (c.lost or 0) > 0 then s.lost_reads = s.lost_reads + 1 end
        if c.open then s.open_at = s.open_at or t end
    end, T)
    run.unmake = function() if not run.scene.back_at then bring_home(u.id, home) end end
    return {ok = true, what = 'lost_below', units = {}, men = {u.id}, spot = p, cavern = name, name = T.plain_name(u) .. ' lost in ' .. tostring(name)}
end

OPS = {tree_up = tree_up, seal_door = seal_door, lost_below = lost_below}
function stage(op, a, dry, T) return OPS[op](a, dry, T) end
