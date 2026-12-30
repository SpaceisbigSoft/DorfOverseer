-- ai-builder-floors-keep: what a classic level keeps out of while the floors are on (floor_keep_boxes).
--
-- (0.113) A part of ai-builder, not a script of its own: ai-builder.lua loads it into its own environment, so
-- every name here is reqscript('ai-builder').name and the names defined there are in reach. Split off ai-builder-floors.

if not PART_VERSIONS then qerror('ai-builder-floors-keep is a part of ai-builder; run ai-builder') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-floors-keep'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local compass, floor_stairs, floor_hint, floor_modules = FLOORS_PART_LOCALS.compass, FLOORS_PART_LOCALS.floor_stairs, FLOORS_PART_LOCALS.floor_hint, FLOORS_PART_LOCALS.floor_modules   -- the locals of ai-builder-floors

-- A project whose box keeps a floor's hall and rooms out (FLOOR_OLD_OPEN): one still being
-- made, or one that is run (or grown) from its box after it is done.
function floor_box_live(p)
    if FLOOR_OLD_OPEN == false or type(p) ~= 'table' then return true end
    if p.kind == 'well' or p.kind == 'were_cells' then return true end
    if p.phase == 'cancelled' then return false end
    if p.phase ~= 'done' then return true end
    return p.kind == 'workshops' and (math.tointeger(p.free_left) or 0) > 0
end

-- (r3 g2) What a classic level (choose_site) keeps out of while the floors are on: map boxes
-- {x1, y1, x2, y2, z, why} for check_site's reserved list. For every floor with a hall (or its
-- hub dug): its hub's 3x3, each run's hall and room rows out to the length it may still grow to
-- (run_max, from this level's grammar; a run with a turn or closed: its own), and FLOOR_KEEP_ARM
-- columns out each way no arm has taken yet; and the hub of each elevation this level's hint
-- offers, on the stair its floors hang on (unless no hall can start there). The floor's own
-- search never reads these. Never raises: {} on any error.
FLOOR_KEEP_SIDE = 4          -- rows each side of a planned hall kept (the wall row and the rooms)
local KEEP_DIRS = {east = {1, 0}, south = {0, 1}, west = {-1, 0}, north = {0, -1}}

function floor_keep_boxes(params, stairs)
    local out = {}
    if FLOOR_KEEP_CLEAR == false or type(params) ~= 'table' then return out end
    local ok = pcall(function()
        local M = floor_modules()
        if not M then return end
        local okl, store = pcall(load_floors)
        if not okl or type(store) ~= 'table' or type(store.floors) ~= 'table' then store = {floors = {}} end
        local hint = floor_hint(params)
        local G = M.plan.grammar(hint)
        local run_max = type(G) == 'table' and math.tointeger(G.run_max) or 30
        local side = math.tointeger(FLOOR_KEEP_SIDE) or 4
        local arm = math.tointeger(FLOOR_KEEP_ARM) or 12
        local function put(sx, sy, z, ax, ay, bx, by, why)
            table.insert(out, {x1 = sx + math.min(ax, bx), y1 = sy + math.min(ay, by),
                               x2 = sx + math.max(ax, bx), y2 = sy + math.max(ay, by), z = z, why = why})
        end
        -- run-frame box u1..u2, v1..v2 of a run at (ox, oy) going (dx, dy)
        local function run_box(sx, sy, z, ox, oy, dx, dy, u1, u2, v1, v2, why)
            local px, py = -dy, dx
            put(sx, sy, z, ox + u1 * dx + v1 * px, oy + u1 * dy + v1 * py,
                ox + u2 * dx + v2 * px, oy + u2 * dy + v2 * py, why)
        end
        local done = {}
        for _, f in ipairs(store.floors) do
            local st = type(f) == 'table' and type(f.stair) == 'table' and f.stair or nil
            local sx, sy, z = st and math.tointeger(st.x), st and math.tointeger(st.y), math.tointeger(f.z)
            if sx and sy and z then
                local runs = type(f.runs) == 'table' and f.runs or {}
                local live = f.hub == 'dug'
                for _, r in ipairs(runs) do
                    if type(r) == 'table' and (math.tointeger(r.len) or 0) > 0 then live = true end
                end
                -- (r3 V3) a dead floor (every level gone, its runs released) or one marked
                -- "no hall can start here" ('*') keeps nothing: it will never use that ground
                local dead = (type(f.full) == 'table' and f.full['*'] ~= nil)
                if not dead and M.plan and type(M.plan.dead_floor) == 'function' then
                    local okf, isd = pcall(M.plan.dead_floor, f)
                    dead = okf and isd == true
                end
                if dead then live = false end
                -- (0.120 p3) a floor begun with a habit grows by that one's runs, not by this level's
                local habit = type(f.habit) == 'table' and math.tointeger(f.habit.run_max) or nil
                local run_max = habit and math.max(12, math.min(80, habit)) or run_max
                if live then
                    local why = ('kept for the main hall of floor %s (elevation %d)'):format(tostring(f.id), ez(z))
                    done[sx .. ',' .. sy .. ',' .. z] = true
                    local h = M.plan and type(M.plan.hub_half) == 'function' and M.plan.hub_half(f) or 1
                    put(sx, sy, z, -h, -h, h, h, why)
                    local kids, used = {}, {}
                    for _, r in ipairs(runs) do
                        if type(r) == 'table' and r.parent ~= nil and r.parent ~= 0 then kids[r.parent] = true end
                    end
                    for _, r in ipairs(runs) do
                        local dx, dy = type(r) == 'table' and math.tointeger(r.dx), type(r) == 'table' and math.tointeger(r.dy)
                        if dx and dy and (dx ~= 0 or dy ~= 0) then
                            local hub_run = r.parent == nil or r.parent == 0
                            if hub_run then used[compass(dx, dy)] = true end
                            local u0 = (math.tointeger(r.node) == 5 and (not hub_run or h == 2)) and 3 or 2
                            local len = math.tointeger(r.len) or 0
                            if not kids[r.id] and r.closed ~= 'terminus' then len = math.max(len, run_max) end
                            if len > 0 then
                                run_box(sx, sy, z, math.tointeger(r.ox) or 0, math.tointeger(r.oy) or 0, dx, dy,
                                        u0, u0 + len, -(r.half == 2 and 2 or 1) - side, (r.half == 2 and 2 or 1) + side, why)
                            end
                        end
                    end
                    for name, d in pairs(KEEP_DIRS) do
                        if not used[name] and arm > 0 then
                            run_box(sx, sy, z, 0, 0, d[1], d[2], h + 1, h + arm, -1, 1, why)
                        end
                    end
                end
            end
        end
        -- the hubs of the elevations this level's hint offers, on its floors' stair
        local elevs = type(params.floor) == 'table' and type(hint.elevs) == 'table' and hint.elevs or {}
        local st = (#elevs > 0 and type(stairs) == 'table' and #stairs > 0)
            and floor_stairs(stairs, hint, type(params.plan) == 'table' and params.plan or nil)[1] or nil
        if st then
            for _, e in ipairs(elevs) do
                local z = math.tointeger(e) and (math.tointeger(e) - OFFSET) or nil
                if z and not done[st.x .. ',' .. st.y .. ',' .. z] and z >= (st.z_bottom or z) and z <= (st.z_top or z) then
                    local f = M.plan.find_floor(store, z, st.x, st.y)
                    local no_hall = f and type(f.full) == 'table' and f.full['*'] ~= nil
                    if not no_hall then
                        local h = steps_on(st, z) and 2 or 1      -- (p2b) a wide stair's hub
                        put(st.x, st.y, z, -h, -h, h, h, ('kept for a floor\'s hub (elevation %d)'):format(ez(z)))
                    end
                end
            end
        end
    end)
    if not ok then return {} end
    return out
end

-- Half the width of a floor's run at its column u (n: its node's half): a neck's first column is its middle tile alone.
-- (0.120 p6) Of a 5 wide hall the 3 that are dug first; its shoulders are a work of their own (widen_hall).
local function hall_half(r, u, n)
    return u <= n and n or (r.neck and u == n + 1 or r.half == 0) and 0 or 1
end

-- (0.117) The rock of a floor level's hall that is neither open nor marked any more, between the stair and the halls that
-- hold a live room: {{x, y}} on the map, from the stair outward. A level cut short leaves its hall's marks to the levels
-- behind it and follows them no more, and no level has another's hall in its own drawing: marks lost there (smoothed over,
-- called off by the game) were nobody's to put back, and every level behind them stood in nobody's reach. Only natural,
-- dry and cold rock. nil: the floor's record can't be read.
-- The ground is looked at as when the hall was sited (check_site), for it may have changed since: DF takes the mark off damp
-- or warm rock as it finds it, and given again it lets the water, the magma or the cavern in; and a big work (a cistern, a
-- farm room, the cavern way) may have its water behind that rock by now.
HALL_LOST_MAX = 60
local function hall_sound(x, y, z)
    local up = tile_info(x, y, z + 1)
    if not up or up.liquid or up.aquifer then return false end
    for dx = -1, 1 do
        for dy = -1, 1 do
            local n = tile_info(x + dx, y + dy, z)
            if not n or n.liquid or n.aquifer or n.warm or n.feature then return false end
            if not n.building and work_at(x + dx, y + dy, z) then return false end      -- (its lever or its well beside the hall is no harm)
        end
    end
    return work_at(x, y, z + 1) == nil
end
function hall_lost(p, jobs)
    local st = type(p.stair) == 'table' and p.stair or anchor_of(p)
    local FP = FLOORS_PART_LOCALS.floor_modules().plan
    local rec = FP.find_floor(load_floors(), p.z, st.x, st.y)
    if type(rec) ~= 'table' then return nil end
    local live, runs, out, seen = {}, rec.runs or {}, {}, {}
    for _, s in ipairs(rec.slots or {}) do if not s.dead and s.run ~= nil then live[s.run] = true end end
    for i = #runs, 1, -1 do          -- (children come after their parents)
        local r = runs[i]
        if live[r.id] and r.parent ~= nil and r.parent ~= 0 then live[r.parent] = true end
    end
    local function look(r, u, v)
        local x, y = st.x + r.ox + u * r.dx - v * r.dy, st.y + r.oy + u * r.dy + v * r.dx
        local k = x .. ',' .. y
        if seen[k] or #out >= HALL_LOST_MAX then return end
        seen[k] = true
        if rec.landing == 'pillars' and FP.hub_half(rec) == 2 and math.abs(x - st.x) == 2 and math.abs(y - st.y) == 2 then return end      -- (p6) the landing's pillars
        if FP.is_step(rec, x - st.x, y - st.y) then return end      -- (p2b) rock kept for a side step of the stair
        if type(p.redug) == 'table' and (tonumber(p.redug[k .. ',' .. p.z]) or 0) >= REDIG_MAX then return end      -- (put back often enough: no place among the 60)
        if not dig_job(jobs[k .. ',' .. p.z]) and natural_wall(tile_info(x, y, p.z)) and hall_sound(x, y, p.z) then
            table.insert(out, {x = math.tointeger(x), y = math.tointeger(y)})
        end
    end
    for _, r in ipairs(runs) do
        if live[r.id] then
            local n = r.node == 5 and 2 or 1
            for u = -n, n + (r.len or 0) do
                local w = hall_half(r, u, n)
                for v = -w, w do look(r, u, v) end
            end
            for _, s in ipairs(r.half == 2 and rec.slots or {}) do      -- (the doors' notches through its shoulders)
                if s.run == r.id and not s.dead and type(s.gate) == 'table' then
                    for u = s.gate[1], s.gate[2] do look(r, u, 2 * s.side) end
                end
            end
        end
    end
    return out
end

-- (0.118c) The rock on the way to a floor level's own rooms that is marked and that another level began (its own hall left
-- out): {{x, y, key}} on the map, from the stair outward. The Merchant city of 26 Dec: a dining hall with 6 tiles of hall of
-- its own hung on a bedrooms level's 132. Raised to the front of the digging, it was raised where nobody could stand; the
-- hall stayed at the ordinary level, and the dining hall was given up after 58 days. Three
-- levels of that year went so.
-- {} when nothing is in the way or it can't be told.
function hall_way(p, jobs)
    local ok, out = pcall(function()
        local st = type(p.stair) == 'table' and p.stair or anchor_of(p)
        local rec = FLOORS_PART_LOCALS.floor_modules().plan.find_floor(load_floors(), p.z, st.x, st.y)
        if type(p.floor) ~= 'table' or type(rec) ~= 'table' then return {} end
        local runs, need, out, seen = rec.runs or {}, {}, {}, {}
        for _, s in ipairs(rec.slots or {}) do         -- (as far as its last room's columns)
            if not s.dead and tostring(s.pid) == tostring(p.id) then
                need[s.run] = math.max(need[s.run] or 0, s.axial and s.u - 1 or s.u + s.w - 1)
            end
        end
        for i = #runs, 1, -1 do                        -- (children come after their parents)
            local r = runs[i]
            if need[r.id] and r.parent ~= nil and r.parent ~= 0 then
                for _, q in ipairs(runs) do
                    if q.id == r.parent then
                        local u = (r.ox - q.ox) * q.dx + (r.oy - q.oy) * q.dy + (r.node == 5 and 2 or 1)
                        need[q.id] = math.max(need[q.id] or 0, u)
                    end
                end
            end
        end
        local a = anchor_of(p)
        for _, l in ipairs(type(p.links) == 'table' and p.links or {}) do
            if type(l) == 'table' and l.x then seen[(a.x + l.x) .. ',' .. (a.y + l.y)] = true end
        end
        for _, r in ipairs(runs) do
            local n = r.node == 5 and 2 or 1
            for u = -n, need[r.id] and math.min(n + (r.len or 0), need[r.id]) or -n - 1 do
                local w = hall_half(r, u, n)
                for v = -w, w do
                    local x, y = st.x + r.ox + u * r.dx - v * r.dy, st.y + r.oy + u * r.dy + v * r.dx
                    local k = x .. ',' .. y
                    if not seen[k] then
                        seen[k] = true
                        local t, j = tile_info(x, y, p.z), jobs[k .. ',' .. p.z]
                        -- (a stair to be dug there is no hall: raised as one it would be dug as a floor)
                        local plain = t and t.designated and (t.dig == nil or t.dig == 'Default')
                            or t and not t.designated and dig_job(j) and df.job_type[j.job_type] == 'Dig'
                        if plain and t.shape == 'WALL' and not t.marked then
                            table.insert(out, {x = math.tointeger(x), y = math.tointeger(y), job = dig_job(j) and j or nil})
                        end
                    end
                end
            end
        end
        return out
    end)
    return ok and out or {}
end

-- ...raised with the level that waits behind it: how many were. One a dwarf is at, or that is as soon already, is left alone.
-- back: put back to `pri` with that level instead (yield_dig), only what is sooner.
function hall_way_first(p, pri, back)
    local at, cells = {}, {}
    for _, c in ipairs(hall_way(p, job_tiles(true))) do
        local okp, now = pcall(function() return reqscript('ai-feat-dig_crew').GAME.priority(c.x, c.y, p.z) end)
        now = okp and tonumber(now) or nil
        local due
        if back then due = now ~= nil and now < pri else due = not (now and now <= pri) end
        if due and not (c.job and not job_unheld(c.job)) then
            at[c.x .. ',' .. c.y .. ',' .. p.z] = 'd'
            table.insert(cells, {x = c.x, y = c.y, text = 'd' .. pri})
        end
    end
    if #cells == 0 then return 0 end
    pcall(renew_dig_at, at, pri)
    local okq, st = pcall(quickfort_apply, 'dig', cells, p.z, 0, 0)
    return okq and stat(st, 'dig_designated') or 0
end

-- FLOOR_HUB_MARK (ai-builder-floors):
-- "refused: the stair's hub" marks the level '*' (no hall can start here,
-- full_retry_days) like "no hall", at the cost of its survey only: a floor
-- whose levels were all cancelled and whose hub the fort then used (D's
-- floor 3, refused x39) is skipped, reported no_hall/dead, and looked at
-- again only after full_retry_days
-- FLOOR_OLD_OPEN (the same):
-- (0.105.119 item38) a finished or cancelled level's box (and a dropped level's outline) no longer
-- keeps a floor out whole: its tiles say it (env.open: its rooms, doors and zones are 'bad', its
-- corridors the fort's open floor, its rock rock; check_site keeps a new hall or room off its rooms'
-- walls). Live levels, wells, werebeast cells and a workshops level with free rooms still do. C's,
-- D's, F's and A's main stair had every level of the floors' band under such boxes ("no hall:
-- north 0, east 0, south 0, west 0"). False: as before.

-- (0.120, package 4) The place found weighed by the beds its digging wakes (ai-quiet). A quiet one is taken at once, as every
-- one is while the order says nothing of beds. A noisy one: the same floor once more without the noisy ground (another
-- arm, a side wing), then QUIET_MORE further floors; quiet_best then takes the least dear, noisy or not. Never a ban.
QUIET_MORE = 2
function quiet_floor(search, c, stair, z, extend, floor, is_new, site, L2)
    local Q = reqscript('ai-quiet')
    c.quiet_z = c.quiet_z or z
    local function weigh(s, L)
        local cand, t0 = Q.weigh(c.quiet, s, c.quiet_z), os.clock()
        cand.extra = L
        if c.quiet.work then work_weigh(c.quiet, cand, s, L); c.deadline = c.deadline + os.clock() - t0 end      -- (0.120 p5) in a time of its own
    end
    weigh(site, L2)
    if c.quiet.work then
        if work_done(c.quiet) then return true end
    elseif c.quiet.cands[#c.quiet.cands].points <= Q.TOLERATE then return true end
    local tried, looked, big = c.tried, c.looked, c.big
    if os.clock() < c.deadline then
        c.strict = c.quiet.work and work_other or Q.strict
        local ok, s2, L3 = pcall(search, c, stair, z, extend, floor, is_new)
        c.strict = nil
        if ok and s2 then weigh(s2, L3) end
    end
    c.tried, c.looked, c.big = tried, looked, big
    c.quiet.tries = c.quiet.tries + 1
    return c.quiet.tries > QUIET_MORE
end
function quiet_best(c)
    local Q = reqscript('ai-quiet')
    if c.quiet and c.quiet.work then work_settle(c.quiet) end
    local i = c.quiet and Q.best(c.quiet.cands)
    if not i then return nil end
    local got = c.quiet.cands[i]
    if c.quiet.role ~= 'none' then got.site.quiet = {points = got.points, why = got.why, looked = #c.quiet.cands} end
    got.site.work = c.quiet.work and work_note(got, c.quiet.work.ask.limit) or nil
    if type(got.site._commit) == 'table' then got.site._commit.marks = c.marks end      -- (floors found full after it was looked at)
    return got.site, got.extra
end
-- the context of a level that is weighed, or nil (no word of beds in the order, an urgent level, no beds yet)
function quiet_context(params, data)
    local ok, ctx = pcall(function()
        return reqscript('ai-quiet').context(params, nil, data, {
            kept = function() return shafts().kept_boxes(shafts().load()) end,
            floors = function() return load_floors().floors end,
            ore = function() return reqscript('ai-industry').ore_rows() end})
    end)
    return work_context(params, data, ok and ctx or nil)      -- (0.120 p5) and the walks between shops and stores
end

-- (0.120 p3) The grammar of this level on this floor: grammar, hint, habit, how (lua/ai-floorhabit.lua). A floor begun
-- with a habit keeps that one whatever the sliders say now; a new floor takes the hint's; any other the plain hint, as before.
function floor_habit(c, floor, room_of)
    local okm, H = pcall(reqscript, 'ai-floorhabit')
    if not okm or type(H) ~= 'table' or type(H.of) ~= 'function' then return c.G, c.hint end
    local habit, how = H.of(floor, c.hint)
    if not habit then return c.G, c.hint end
    local hint = H.merge(c.hint, habit)
    local G = c.M.plan.grammar(hint)
    while c.wide and room_of(G) < c.wide and (G.lead > 0 or G.ahead > 0) do      -- (as floor_search does)
        if G.lead > 0 then G.lead = G.lead - 1 else G.ahead = G.ahead - 1 end
    end
    G.spill = c.G.spill
    -- (0.120 p6) the hall's form made real: widths, spurs, courts, landings (ai-hallforms), where the brain says so
    if c.hint.forms == true and habit.form and (how == 'new' or type(floor) == 'table' and floor.forms == true) then
        local HF = reqscript('ai-hallforms')
        G.forms = HF.rules(habit.form, G.run_max)
        if G.forms then G.forms.strips = HF.strips end
    end
    return G, hint, habit, how
end

-- (0.120 p6) The ground kept for another staircase, for env.blocked: found by the probes alone it cost a level of twelve
-- rooms all its tries (a War-hold, 30 Dec: its beds went the classic way, beside the farms).
function forms_env(env, sx, sy, z)
    local boxes, real = {}, env.blocked
    for _, r in ipairs(env.others or {}) do
        if r.shaft_kept and (r.z == nil or r.z == z) and r.x1 and r.y1 and r.x2 and r.y2 then
            -- (one tile in: a room is asked for with the ring round it, and only what is dug may not lie there. The probe has the last word)
            boxes[#boxes + 1] = {x1 = r.x1 - sx + 1, y1 = r.y1 - sy + 1, x2 = r.x2 - sx - 1, y2 = r.y2 - sy - 1}
        end
    end
    if #boxes == 0 then return end
    function env.blocked(x1, y1, x2, y2)
        if type(x1) == 'number' and y1 and x2 and y2 then
            for _, b in ipairs(boxes) do
                if math.min(x1, x2) <= b.x2 and math.max(x1, x2) >= b.x1 and math.min(y1, y2) <= b.y2 and math.max(y1, y2) >= b.y1 then return true end
            end
        end
        return real(x1, y1, x2, y2)
    end
end

-- A level that found no place by its form's widths: the size gave way inside the search already, now the form does. The
-- plain 3 wide hall once, told as given way; never where no hall can start or the map refuses the hub.
function forms_plainer(M, floor, req, G, env, why)
    local w = tostring(why)
    if env.late() or not (w:find('^no room') or w:find('^refused') or w:find('^out of time')) or w:find("the stair's hub", 1, true) then
        return nil, why
    end
    local plain = {}
    for k, v in pairs(G) do plain[k] = v end
    plain.forms = nil
    local placement, why2 = M.place.place(floor, req, plain, env)
    if type(placement) ~= 'table' then return nil, why2 end
    placement.gave, placement.forms = {form = 'a plain hall 3 wide (' .. w:sub(1, 60) .. ')'}, true
    return placement
end
