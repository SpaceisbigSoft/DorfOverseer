--@ module = true
-- Tests and watches inner bridges. Call look, watch_start, watch_ensure, or unload.
VERSION_MARK = '0.110.0'

local function GM() return reqscript('ai-inner-game') end
local function IB() return reqscript('ai-inner-bridge') end
local function P() return reqscript('ai-inner-plan') end

local DAY, BEAT, CALM_BEAT = 1200, 25, 50
local DOWNS_MAX, DIST_KEEP, SIDES_KEEP, ROUND_LOOK = 2, 200, 300, 14 * DAY      -- (guesses)
local memory = {}
LAST, LOOK_ERROR = nil, nil

local function record_error(err)
    LOOK_ERROR = tostring(err):sub(1, 160)
end

local function try(fn, ...)
    local ok, result = pcall(fn, ...)
    if ok then return result end
    record_error(result)
end

local function tick(c)
    if c.now == nil then c.now = c.game.tick() end
    return c.now
end

local function save(c) c.gm.save(c.d) end

local function read_list(c, name)
    if c.read[name] == nil then
        local result = try(c.game[name])
        c.read[name] = type(result) == 'table' and result or false
    end
    return c.read[name] or nil
end

local function key(p) return p.x .. ',' .. p.y .. ',' .. p.z end
local function has(side, p) return side.has(p.x, p.y, p.z) end
local function middle(row) return row[math.floor((#row + 1) / 2)] end

local function rows(r)
    if r.w.site.home == 'far' then return r.span.far, r.span.near end
    return r.span.near, r.span.far
end

-- the fewest steps it can be, stairs and all
local function least(p, row)
    local q = middle(row)
    return math.max(math.abs(p.x - q.x), math.abs(p.y - q.y), math.abs(p.z - q.z))
end

local function fresh(c, at, limit)
    local age = tick(c) - at
    return age >= 0 and age < limit
end

-- (the walk map costs: kept a little while, the bridge shuts it out whether up or down)
local function paths(c, r, far, limit)
    local k = r.mem.dist
    if k and k.limit == limit and fresh(c, k.at, DIST_KEEP) then return k.steps end
    local steps = c.game.dist(far, limit, c.gm.set_tiles(c.d, r.w))
    if not steps then r.no_map = true return {} end       -- (then the straight way counts)
    r.mem.dist = {limit = limit, at = tick(c), steps = steps}
    return steps
end

local function straight(p, row)
    local best = math.huge
    for _, q in ipairs(row) do
        local n = math.max(math.abs(p.x - q.x), math.abs(p.y - q.y)) + 3 * math.abs(p.z - q.z)
        best = math.min(best, n)
    end
    return best
end

local function danger_rows(c, r, sides, home, far)
    local out, checked_groups, home_group, far_group = {}
    for _, p in ipairs(c.dangers) do
        local h, f = has(sides.home, p), has(sides.far, p)
        if r.up and not h and not f then
            if not checked_groups then
                home_group = try(c.game.group, middle(home))
                far_group = try(c.game.group, middle(far))
                checked_groups = true
            end
            local group = try(c.game.group, p)
            h, f = group ~= nil and group == home_group, group ~= nil and group == far_group
        end
        local side = h and not f and 'home' or f and not h and 'far' or nil
        -- (one that is neither in the fort nor on a side of it stands outside, or over rock: not this bridge's)
        if side or p.inside then
        local n = side ~= 'home' and paths(c, r, far, 80)[key(p)]
        if not n then
            n = straight(p, far)
            if side == 'far' and n > 40 then n = math.max(n, 81) end
        end
        if not side and n <= 40 then r.unknown = true end
        if side == 'far' then
            r.far_danger = true
            if n <= c.plan.CLOSE then r.close_danger = true end
        end
        out[#out + 1] = {side = side, dist = n}
        end
    end
    return out
end

local function breach_on_far_side(c, w, sides, breaches)
    local found, changed
    for _, p in ipairs(breaches) do
        if has(sides.far, p) then
            w.seen_breach = w.seen_breach or {}
            local spot = key(p)
            if w.seen_breach[spot] == nil then
                w.seen_breach[spot], changed = tick(c), true
            end
            if fresh(c, w.seen_breach[spot], 3 * DAY) then found = found or p end
        end
    end
    if changed then save(c) end
    return found
end

local function round_now(c, r, sides)
    if not sides then return false end
    local home, w = rows(r), r.w
    local round = has(sides.far, middle(home)) or nil
    if round ~= w.round then w.round = round; save(c) end
    return round == true
end

local function normal_want(c, r)
    local w, mem = r.w, r.mem
    if w.order and (tick(c) - w.order.tick > DAY or w.order.up == false and not r.up) then      -- (let down as told: done)
        w.order = nil
        save(c)
    end
    if not c.dangers then
        if not r.up then return end
        local now = tick(c)
        if not mem.blind or mem.blind > now then mem.blind = now end
        if now - mem.blind >= DAY then return false, 'the dangers cannot be read for a day' end
        return
    end
    if r.up and w.order and w.order.up == false then return false, w.order.why end

    local breaches = read_list(c, 'breaches') or {}
    if not r.up and not r.full and #c.dangers == 0 and not w.order then
        local possible
        for _, p in ipairs(breaches) do
            local at = w.seen_breach and w.seen_breach[key(p)]
            if at == nil or fresh(c, at, 3 * DAY) then possible = true break end
        end
        if not possible then
            -- (a hall dug since may lead round it: looked at now and then, and told)
            if not mem.round_at or not fresh(c, mem.round_at, ROUND_LOOK) then
                mem.round_at = tick(c)
                round_now(c, r, c.gm.sides(c.d, w))
            end
            return
        end
    end

    local sides = c.gm.sides(c.d, w)
    if not sides then                                    -- (nobody can say what it is up for)
        mem.no_sides = r.up and (mem.no_sides or tick(c)) or nil
        if r.up and not fresh(c, mem.no_sides, DAY) then return false, 'its sides cannot be read for a day' end
        return
    end
    mem.no_sides = nil
    if round_now(c, r, sides) then return false, 'there is another way round' end
    local breach = breach_on_far_side(c, w, sides, breaches)
    if not r.up and not r.full and #c.dangers == 0 and not w.order and not breach then return end

    local home, far = rows(r)
    if not r.up and not r.full and not w.order and not breach then       -- (a danger far off, for weeks: nobody is looked at)
        local close_by
        for _, p in ipairs(c.dangers) do close_by = close_by or least(p, far) <= c.plan.RAISE_NEAR end
        if not close_by then return end
    end
    c.near = true
    local dangers = danger_rows(c, r, sides, home, far)
    if r.unknown and not fresh(c, sides.at, SIDES_KEEP) then      -- (dug since the sides were read)
        sides = c.gm.sides(c.d, w, true) or sides
        dangers = danger_rows(c, r, sides, home, far)
    end
    if not r.up and not r.full and #dangers == 0 and not w.order and not breach then return end
    local dist = paths(c, r, far, 80)
    local court
    if w.who == 'court' then
        local ok, state = pcall(function() return reqscript('ai-receiving').court_watch(w.id) end)
        if ok and state then
            court = state
            court.folk = {}
        end
    end
    local folk, home_folk, starving = {}, 0, false
    for _, p in ipairs(read_list(c, 'folk') or {}) do
        if has(sides.far, p) then
            local person = {dist = dist[key(p)] or r.no_map and straight(p, far) or nil, stays = p.stays}
            folk[#folk + 1] = person
            if court and court.has(p) then court.folk[#court.folk + 1] = person end
        end
        if has(sides.home, p) then
            home_folk = home_folk + 1
            starving = starving or (p.thirst or 0) >= 40000 or (p.hunger or 0) >= 65000
        end
    end

    local age = w.moved and tick(c) - w.moved
    if age and age < 0 then age = nil end
    local moves = 0
    for _, at in ipairs(w.recent or {}) do
        if fresh(c, at, DAY) then moves = moves + 1 end
    end
    r.reach = c.plan.reachable({dangers = dangers, folk = folk, court = court})
    return c.plan.wants({
        up = r.up, dangers = dangers, folk = folk, court = court, starving = starving, home_folk = home_folk,
        age = age, moves = moves, order = w.order, breach = breach ~= nil,
    })
end

local function finish_test(c, r)
    local breaches = read_list(c, 'breaches')
    if not breaches then return end
    local w, now = r.w, tick(c)
    w.seen_breach = w.seen_breach or {}
    for _, p in ipairs(breaches) do w.seen_breach[key(p)] = now - 4 * DAY end
    if w.round then w.given_up = 'there is another way round' else w.tested = now end
    w.test, w.round = nil, nil
    save(c)
end

local function test_want(c, r)
    local w, g = r.w, c.game
    if g.moving(r.br) then c.busy = true return end
    if w.test and w.test.p == 'lower' then
        if r.up then return false, 'its test is over' end
        finish_test(c, r)
        return
    end
    if r.up then
        if not w.test then return false, 'it has yet to be tested' end
        local home, far = rows(r)
        local h, f = try(g.group, middle(home)), try(g.group, middle(far))
        if h == nil or f == nil then return false, 'its sides could not be checked' end
        -- (one of a set alone parts nothing: the set's ways were judged together)
        w.round = h == f and #c.gm.members(c.d, w) == 1 or nil
        w.test.p, w.test.at = 'lower', tick(c)
        save(c)
        return false, 'its test is over'
    end
    if w.test then
        if tick(c) - w.test.at < 400 then return end
        if w.test.tries >= 3 then
            w.given_up, w.test, w.round = 'its lever does not move it', nil, nil
            save(c)
            return
        end
    end
    if not c.dangers or #c.dangers > 0 or g.halted() then return end
    return true, 'trying its lever'
end

local function far_folk_can_come(c, r)
    if r.w.who == 'mine' then
        local sides, folk = c.gm.sides(c.d, r.w, true), read_list(c, 'mine_folk')
        if not (sides and folk) then return true end
        for _, p in ipairs(folk) do
            if has(sides.far, p) then return true end
            for _, q in ipairs(r.span.tiles) do if key(p) == key(q) then return true end end
        end
        return false
    end
    local _, far = rows(r)
    local sides = c.gm.sides(c.d, r.w)
    local dist
    if not sides then return true end
    for _, p in ipairs(read_list(c, 'folk') or {}) do
        if not p.stays and has(sides.far, p) then
            dist = dist or paths(c, r, far, 12)
            if (dist[key(p)] or math.huge) <= 12 then return true end
        end
    end
    return false
end

local function inspect(c, r)
    local w = r.w
    local p = c.gm.pieces(w)
    if not (p.br and p.lv) and (w.linked_seen or w.tested or w.test or w.round) then
        w.linked_seen, w.tested, w.test, w.round = nil, nil, nil, nil
        save(c)
    end
    if not (p.br and p.br.built) then memory[w.id] = nil return end
    r.br, r.lv, r.span, r.works = p.br, p.lv, p.span, p.works
    r.up = c.game.up(r.br) == true
    r.watched = c.d.switches.on or r.up or c.game.moving(r.br) == true
    if r.watched then c.watching = true end
    local mem = memory[w.id]
    if not mem or mem.bridge ~= r.br.id then
        mem = {bridge = r.br.id}
        memory[w.id] = mem
    end
    r.mem = mem
end

local function decide(c, r)
    if not c.d.switches.on then return false, 'switched off' end
    if not r.works then
        if r.up then return false, 'its lever works it no more' end
        return
    end
    if r.w.given_up then
        if r.up then return false, r.w.given_up end
        return
    end
    local mine = c.mine and c.mine[r.w.id]
    if not r.w.tested then
        if mine and mine.active and not r.up then return end
        r.testing = true
        return test_want(c, r)
    end
    if not c.d.switches.raise then
        if r.up then return false, 'raising is switched off' end
        return
    end
    if not r.group.tested then
        if r.up then return false, 'its set is not ready' end
        return
    end
    if r.w.who == 'mine' then
        if mine and mine.active then
            r.far_danger = mine.want == true
            r.close_danger = mine.close_danger
            return mine.want, mine.why
        end
        if r.up then return false, 'the mine test is over' end
        return
    end
    return normal_want(c, r)
end

local function take_down(c, r)
    local mem, w, now = r.mem, r.w, tick(c)
    if mem.razed_at and fresh(c, mem.razed_at, DAY) then return end
    mem.razed_at = now
    if c.game.unbuild(r.br) then
        w.downs = (w.downs or 0) + 1
        if w.downs >= DOWNS_MAX then w.given_up = 'it would not come down, twice' end
        LAST = {id = w.id, up = false, taken_down = true, why = r.reason, tick = now}
        save(c)
    end
end

local function prepare(c, r)
    local group, g, mem = r.group, c.game, r.mem
    local want, why = r.want, r.why
    if not r.testing or (group.want == false and want ~= false) then
        want, why = group.want, group.why
    end
    r.target, r.reason = want, why or 'its watcher asked'
    if want == nil or want == r.up then
        mem.stuck, mem.held_at = nil, nil
        return want == true
    end
    c.busy = true
    if want then mem.stuck, mem.held_at = nil, nil end
    if g.moving(r.br) then mem.held_at = nil return false end
    if g.hold(r.br, want) then
        if not want then
            local now = tick(c)
            if not mem.held_at or mem.held_at > now then mem.held_at = now end
            if now - mem.held_at >= DAY then take_down(c, r) end
        end
        return false
    end
    mem.held_at = nil
    if not want and (not r.works or (mem.stuck or 0) >= 20) then
        take_down(c, r)
        return false
    end
    if want then
        if not r.close_danger and g.items_on(r.span.tiles) > 0 then return false end
        if r.testing and far_folk_can_come(c, r) then return false end
    end
    r.pull = r.works
    return r.pull
end

local function pull(c, r)
    local w, want, now = r.w, r.target, tick(c)
    if want and r.testing then
        w.test = {p = 'raise', at = now, tries = w.test and w.test.tries + 1 or 1}
        save(c)
    end
    if not want then r.mem.stuck = (r.mem.stuck or 0) + 1 end
    if not c.game.pull(r.lv.id) then                       -- (held by the one look of every pull: no go of the lever)
        if want and r.testing then
            w.test.tries, w.test.at = w.test.tries - 1, now - 400
            if w.test.tries < 1 then w.test = nil end
            save(c)
        end
        return
    end
    local recent = {}
    for _, at in ipairs(w.recent or {}) do
        if fresh(c, at, DAY) then recent[#recent + 1] = at end
    end
    recent[#recent + 1] = now
    w.moved, w.recent, w.moves = now, recent, (w.moves or 0) + 1
    LAST = {id = w.id, up = want, why = r.reason, tick = now}
    save(c)
    if not r.testing and (not want or r.group.danger) then
        local verb = want and 'raised' or 'lowered'
        c.game.say('a bridge inside the fort is ' .. verb .. ': ' .. r.reason)
    end
end

local function protect(fn, c, r)
    local ok, result = pcall(fn, c, r)
    if not ok then
        record_error(result)
        r.group.blocked = true
    end
    return ok, result
end

local function look_once()
    local gm = GM()
    local d, err = gm.load()
    if not d then
        record_error(err)
        if err ~= 'a newer record' then return false, true end
        gm.GAME.strays(nil)
        return false, false
    end
    local c = {gm = gm, game = gm.GAME, plan = P(), d = d, read = {}, busy = false, watching = false}
    local bridges, groups = {}, {}
    for _, w in ipairs(d.list) do
        local set = not w.given_up and w.set or w
        local group = groups[set] or {tested = true}
        groups[set] = group
        local r = {w = w, group = group}
        local ok = protect(inspect, c, r)
        if not ok then c.watching = true end
        if not (ok and w.tested and r.works) then group.tested = false end
        bridges[#bridges + 1] = r
    end
    if c.watching then c.dangers = read_list(c, 'dangers') end
    local ok, mine = pcall(reqscript, 'ai-mine-breach-game')
    if ok and mine and mine.look then try(mine.look, c, bridges) end

    for _, r in ipairs(bridges) do
        if r.watched then
            if c.dangers or not r.up then r.mem.blind = nil end
            protect(function()
                r.want, r.why = decide(c, r)
                local group = r.group
                if not r.testing and r.want ~= nil then
                    if r.want == false or group.want == nil then
                        group.want, group.why = r.want, r.why
                    end
                    if r.want and r.far_danger then group.danger = true end
                end
                if r.reach and not r.up then group.blocked = true end          -- (one of a set waits: all wait)
            end, c, r)
        end
    end
    -- (one of a set rises for a danger the others are far from: is somebody still on his way to THEM?)
    for _, r in ipairs(bridges) do
        if r.watched and r.group.want == true and not r.testing and not r.up and r.reach == nil then
            r.full = true
            protect(normal_want, c, r)
            if r.reach ~= false then r.group.blocked = true end
        end
    end
    for _, r in ipairs(bridges) do
        if r.watched then
            local ok, ready = protect(prepare, c, r)
            if not r.testing and r.group.want == true and not (ok and ready) then
                r.group.blocked = true
            end
        end
    end
    local pulls = {}
    for _, r in ipairs(bridges) do
        if r.pull and (r.target == false or r.testing or not r.group.blocked) then
            pulls[#pulls + 1] = r
        end
    end
    local outlet = not (ok and mine and mine.pulls_keep_outlet) or try(mine.pulls_keep_outlet, c, pulls) == true
    for _, r in ipairs(pulls) do
        if r.target == false or outlet then protect(pull, c, r) end
    end
    return c.busy or c.near == true, c.watching
end

function look()
    local ok, busy, watching = pcall(look_once)
    if ok then return busy, watching end
    record_error(busy)
    return true, true
end

WATCH, TIMER = WATCH or 0, TIMER or nil

function watch_start()
    WATCH = WATCH + 1
    local mine = WATCH
    try(function()
        local d = GM().load()
        if d then GM().GAME.strays(d) end
    end)
    local function beat()
        if mine ~= WATCH then return end
        local ok, busy, watching = (dfhack.ai_watched or pcall)(function() return look() end, 'inner_bridges')
        if mine ~= WATCH then return end
        if ok and not watching then TIMER = nil return end
        if not ok then record_error(busy) end
        TIMER = dfhack.timeout((not ok or busy) and BEAT or CALM_BEAT, 'ticks', beat)
    end
    beat()
end

function watch_ensure()
    try(function() IB().keep_ground() end)
    if TIMER ~= nil and try(dfhack.timeout_active, TIMER) then return end
    watch_start()
end

function unload()
    WATCH, TIMER, LAST, LOOK_ERROR = WATCH + 1, nil, nil, nil
    memory = {}
    local ok, mine = pcall(reqscript, 'ai-mine-breach-game')
    if ok and mine and mine.unload then try(mine.unload) end
end
