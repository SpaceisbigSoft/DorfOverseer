-- ai-berserk-party: the party that goes to a berserk one as one, the look that starts and ends it, the report.
--
-- (0.112) A part of ai-berserk, not a script of its own: ai-berserk.lua loads it into its own environment, so
-- every name here is reqscript('ai-berserk').name and the names defined there are in reach.

if not BERSERK_PART_LOCALS then qerror('ai-berserk-party is a part of ai-berserk; run ai-berserk') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-berserk-party'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local M, near, now, is, name_of, say, far, group, others, civilians_near, sound, clear_round, door_at, doors_held, shut_in, our_doors, groups_of, weapon_of, send, drafted_read, draft, arm_up, hold_kept, posts_keep, posts_read, posts_off, send_home, guard, finish = BERSERK_PART_LOCALS.M, BERSERK_PART_LOCALS.near, BERSERK_PART_LOCALS.now, BERSERK_PART_LOCALS.is, BERSERK_PART_LOCALS.name_of, BERSERK_PART_LOCALS.say, BERSERK_PART_LOCALS.far, BERSERK_PART_LOCALS.group, BERSERK_PART_LOCALS.others, BERSERK_PART_LOCALS.civilians_near, BERSERK_PART_LOCALS.sound, BERSERK_PART_LOCALS.clear_round, BERSERK_PART_LOCALS.door_at, BERSERK_PART_LOCALS.doors_held, BERSERK_PART_LOCALS.shut_in, BERSERK_PART_LOCALS.our_doors, BERSERK_PART_LOCALS.groups_of, BERSERK_PART_LOCALS.weapon_of, BERSERK_PART_LOCALS.send, BERSERK_PART_LOCALS.drafted_read, BERSERK_PART_LOCALS.draft, BERSERK_PART_LOCALS.arm_up, BERSERK_PART_LOCALS.hold_kept, BERSERK_PART_LOCALS.posts_keep, BERSERK_PART_LOCALS.posts_read, BERSERK_PART_LOCALS.posts_off, BERSERK_PART_LOCALS.send_home, BERSERK_PART_LOCALS.guard, BERSERK_PART_LOCALS.finish   -- the hub's locals

-- --- together (0.109.1) ---------------------------------------------------------------------------
local function apart(a, b) return far(a, b) + 3 * math.abs(a.z - b.z) end

-- The strongest of those who would meet him at one time and are enough: at the spot, or within
-- `span` tiles of each other on the way to him.
local function party(men, spot, span, ok)
    local best, bp
    local function try(set)
        local yes, p = ok(set)
        if yes and (not bp or p > bp) then best, bp = set, p end
    end
    local set = {}
    for _, m in ipairs(men) do if spot and apart(m.u.pos, spot) <= READY then table.insert(set, m) end end
    try(set)
    for _, first in ipairs(men) do
        set = {}
        for _, m in ipairs(men) do if m.d >= first.d and m.d - first.d <= span then table.insert(set, m) end end
        try(set)
    end
    return best
end

local function with_weapon(men)
    local out = {}
    for _, m in ipairs(men) do if m.w then table.insert(out, m) end end
    return out
end

-- who goes at him now; nil: nobody yet
local function goers(S, b, u, men, his, at, crowd, t)
    local his_w = weapon_of(u) ~= nil
    -- (0.109.1) one whose weapon left his hands just now fetches it first, REARM ticks at most
    if not at then
        local ready = {}
        for _, m in ipairs(men) do if not m.wait then table.insert(ready, m) end end
        men = ready
    end
    if b.go then
        local still, p, touch = {}, 0, false
        for _, m in ipairs(men) do
            if b.go[m.u.id] then
                table.insert(still, m)
                p = p + m.p
                touch = touch or apart(m.u.pos, u.pos) <= CONTACT
            end
        end
        local stay = #still > 0 and near('coming', 'hold', S, b, u, still, his, at, t, others(u)) or nil      -- (0.109.4)
        if stay == true or not stay and #still > 0 and (touch or b.late and #still + (b.waits or 0) >= LATE_N or p >= HOLD * his and (#still > 1 or p >= CLEAR * his)) then
            for _, m in ipairs(men) do if (m.w or b.held and b.held[m.u.id]) and not b.go[m.u.id] then table.insert(still, m) end end   -- armed since: after them
            local melee = {}
            for _, m in ipairs(still) do if not m.bow then table.insert(melee, m) end end
            return crowd and enough(melee, his, his_w, at) and melee or still
        end
        b.go, b.back, b.since, b.late, b.called, b.held = nil, t, stay and math.max(b.since, t - LATE / 2) or t, nil, nil, nil
        if stay then S.spot = nil end                         -- (a new one, near where he is now)
        say('back', (stay or ('%d left of those sent, strength %.1f against %.1f'):format(#still, p, his)) .. ': called back to go together')
    end
    if b.back and t - b.back < BACK_TICKS and not at and near('coming', 'wait', S, b, u, others(u)) ~= false then return nil end
    if not at and t - b.since < LATE then                     -- (half a day waited: as they are)
        local free = {}
        for _, m in ipairs(men) do if not m.off then table.insert(free, m) end end
        men = free
    end
    local span = at and SPAN_HELP or SPAN
    local function ok(set) return enough(set, his, his_w, at) end
    -- (0.109.4) nobody near him: no hurry, they go in from close by as one
    if not at and t - b.since < LATE and near('coming', 'free', S, u, others(u)) == false then return near('coming', 'knot', S, b, u, men, his_w, ok, t) end
    local armed = with_weapon(men)
    if crowd then
        local melee = {}
        for _, m in ipairs(men) do if not m.bow then table.insert(melee, m) end end
        if party(with_weapon(melee), S.spot, span, ok) then men, armed = melee, with_weapon(melee) end
    end
    local got = party(armed, S.spot, span, ok)
    if got and (#got > 1 or his_w) then
        if not at and t - b.since >= LATE then b.late = true end   -- (0.109.4) waited long enough: not called back again
        return got
    end
    local now_ = near('rush', S, b, u, men, his, at, crowd, others(u))
    if now_ then return now_ end
    -- one alone, or none: his hands empty, or nobody armed: the empty-handed go along
    if not (his_w and #armed > 0) then got = party(men, S.spot, span, ok) or got end
    -- (0.109.1) bounded, shut in or not: together if they can, then from wherever they are
    if not got and t - b.since >= LATE then
        got = party(men, S.spot, span, function(set) local _, p = enough(set, his, his_w, at) return #set >= LATE_N, p end)
        if not got and t - b.since >= LATE + LATE_MORE and #men >= LATE_N then got = men end
        if got then
            if not b.late then say('late', ('half a day waited: %d go as they are'):format(#got)) end
            b.late = true
        end
    end
    return got
end

-- The floors SPOT_MIN to RING steps' walk from him (through the doors we locked), RING_TILES looked over at most
local function ring(S, u, least)
    local out, seen, queue, head, Basic = {}, {}, {}, 1, df.tiletype_shape_basic
    local function shape(x, y, z)
        return df.tiletype_shape.attrs[df.tiletype.attrs[dfhack.maps.getTileType(x, y, z)].shape].basic_shape
    end
    local function add(x, y, z, d)
        local k = x .. ',' .. y .. ',' .. z
        if not seen[k] then seen[k] = true; table.insert(queue, {x = x, y = y, z = z, d = d}) end
    end
    add(u.pos.x, u.pos.y, u.pos.z, 0)
    local ours = {}
    for _, p in ipairs(our_doors()) do ours[p.x .. ',' .. p.y .. ',' .. p.z] = true end
    while queue[head] and head <= RING_TILES do
        local p = queue[head]
        head = head + 1
        local kind, g, door = shape(p.x, p.y, p.z), group(p), ours[p.x .. ',' .. p.y .. ',' .. p.z]
        if p.d >= (least or SPOT_MIN) and kind == Basic.Floor then table.insert(out, p) end
        if p.d < RING then
            for dy = -1, 1 do for dx = -1, 1 do
                local q = group({x = p.x + dx, y = p.y + dy, z = p.z})
                if q == g or door and q ~= 0 or ours[(p.x + dx) .. ',' .. (p.y + dy) .. ',' .. p.z] then add(p.x + dx, p.y + dy, p.z, p.d + 1) end
            end end
            -- (DFHack's canStepBetween is not there for Lua) a stair under a stair, of one walk group
            for dz = -1, 1, 2 do
                if kind ~= Basic.Floor and kind ~= Basic.Ramp and group({x = p.x, y = p.y, z = p.z + dz}) == g
                        and shape(p.x, p.y, p.z + dz) == kind then add(p.x, p.y, p.z + dz, p.d + 1) end
            end
        end
    end
    return out
end

-- Where they gather, out of his reach: of the floors a short walk from him the nearest to them all;
-- else where one of them, or another of the fort's, stands.
local function find_spot(S, u, men, list)
    -- (where they can walk now: behind our doors with him is no place to gather)
    local groups = {}
    for _, m in ipairs(men) do groups[group(m.u.pos)] = true end
    if #men == 0 then groups = groups_of(S, u) end
    local by = near('coming', 'spot', S, u, groups, ring, men)      -- (0.109.4) nobody near him: close by, or at his shut door
    if by then return by end
    local function away(p)
        local d
        for _, x in ipairs(S.found or {u}) do local a = apart(p, x.pos); if not d or a < d then d = a end end
        return d
    end
    if S.spot and away(S.spot) >= SPOT_LEAVE and groups[group(S.spot)] then return S.spot end
    local best, bd
    local function try(p)
        if away(p) < SPOT_MIN or not groups[group(p)] or door_at(p.x, p.y, p.z) then return end
        local d = 0
        for _, m in ipairs(men) do d = math.max(d, apart(p, m.u.pos)) end
        if not bd or d < bd then best, bd = {x = p.x, y = p.y, z = p.z}, d end
    end
    -- near him rather than near them: on a long way the quick leave the slow behind
    pcall(function() for _, p in ipairs(ring(S, u)) do try(p) end end)
    if not best then for _, m in ipairs(men) do try(m.u.pos) end end
    if not best then for _, c in ipairs(list) do try(c.pos) end end
    return best
end

-- every squad with somebody to send ordered to the spot, but one at another enemy. Returns their ids
local function gather(S, u, rows, men, list)
    local was = S.spot
    S.gather_why = nil
    S.spot = find_spot(S, u, men, list)
    local p, out, Mi, new = S.spot, {}, M(), false
    if not p then S.gather_why = 'no place out of his reach' return out end
    for _, r in ipairs(rows) do
        local busy = false
        for _, id in ipairs(r.kill) do busy = busy or id ~= u.id end
        -- taken off our spot while he is shut in: an enemy the brain wants them for. He can wait
        local q0, mine = S.posts[r.id], false
        if q0 and S.shut then
            for _, o in ipairs(r.sq.orders) do
                local st = is(function() return Mi.station_of(o, r.id) ~= nil end)
                mine = mine or st or r.has
            end
            if not mine and #r.sq.orders > 0 then S.lent = S.lent or {}; S.lent[r.id], S.posts[r.id] = true, nil; posts_keep(S) end
        end
        busy = busy or S.lent and S.lent[r.id]
        if not busy then
            local ok, got = pcall(Mi.station, r.id, p.x, p.y, p.z, false, near('coming', 'on') == true)
            local there = ok and type(got) == 'table' and (got.ok or tostring(got.error):find('stands there already', 1, true))
            if there then
                table.insert(out, r.id)
                local q, r_new = S.posts[r.id], nil
                if not q or q.x ~= p.x or q.y ~= p.y or q.z ~= p.z then
                    S.posts[r.id], new = {x = p.x, y = p.y, z = p.z}, true
                    local all = {}
                    for _, m in ipairs(r.men) do all[m.u.id] = true end
                    pcall(function() reqscript('ai-feat-muster').free(r.id, all) end)
                    pcall(function() reqscript('ai-feat-muster').others_let_go(r.id) end)
                    r_new = true
                end
                near('coming', 'keep_off', S, u, r, list, r_new)
            else
                S.gather_why = tostring(ok and type(got) == 'table' and got.error or got):sub(1, 120)
            end
        end
    end
    if new then
        posts_keep(S)
        if not was or was.x ~= p.x or was.y ~= p.y or was.z ~= p.z then
            say('gather', ('%d squad(s) at x%d y%d z%d, %d tiles from %s'):format(#out, p.x, p.y, p.z, apart(p, u.pos), name_of(u)))
        end
    end
    return out
end

local function trace(...) near('trace', ...) end

local function as_one(S, u, t, row, list, at)
    S.bouts = S.bouts or {}
    local b = S.bouts[u.id]
    if not b then b = {since = t}; S.bouts[u.id] = b end
    local his, rows, all, armed, men = power(u), nil, 0, 0, nil
    local function read()
        rows, all, armed = squads_for(S, u, true)
        men = {}
        if not S.shut then S.lent = nil end
        for _, r in ipairs(rows) do
            for _, m in ipairs(S.lent and S.lent[r.id] and {} or r.men) do
                m.p, m.row, m.bow = power(m.u), r, r.shooters * 2 > r.n
                table.insert(men, m)
            end
        end
        near('coming', 'mark', S, b, u, men, t)
    end
    read()
    local have = with_weapon(men)
    if b.gave then
        -- (given up: nobody is called again; the squads there are still go when they are enough)
    elseif armed == 0 or #have > 0 then
        local sure = near('coming', 'sure', have) or have
        if (armed == 0 or not enough(sure, his, weapon_of(u) ~= nil, at)) and draft(S, u, t, sure, #have > 0 and 0 or nil) then read() end
    end
    if t - b.since >= LATE and #men < LATE_N and not b.called and not b.gave then
        b.called, S.draft_next = true, nil
        if draft(S, u, t, have, LATE_N - #men) then read() end
    end
    if armed < all and not b.gave then arm_up(S, t) end
    if not b.gave then near('wake', 'look', S, u, t, men, his, at) end      -- (0.109.4) too few awake: those asleep
    hold_kept(S)
    b.had, b.lost, b.waits = b.had or {}, b.lost or {}, 0
    for _, m in ipairs(men) do
        local id = m.u.id
        if m.w then b.had[id], b.lost[id] = true, nil
        elseif b.had[id] then
            b.lost[id] = b.lost[id] or t
            if t - b.lost[id] >= REARM then b.had[id], b.lost[id] = nil, nil
            else m.wait = apart(m.u.pos, u.pos) > CONTACT; if m.wait then b.waits = b.waits + 1 end end
        end
    end
    row.soldiers, row.armed, row.his = all, armed, weapon_of(u)
    local go = goers(S, b, u, men, his, at, civilians_near(u, list, CROWD_TILES) >= CROWD, t)
    if go then
        local set, sent, bare = {}, {}, nil
        for _, m in ipairs(go) do
            set[m.u.id] = true
            bare = bare or not m.w or nil
            if not m.row.sending then
                m.row.sending, m.row.go, m.row.n, m.row.d = true, {}, 0, nil
                table.insert(sent, m.row)
            end
            m.row.go[m.u.id], m.row.n = true, m.row.n + 1
            if not m.row.d or m.d < m.row.d then m.row.d = m.d end
        end
        -- (0.109.1) one sent who has to fetch his weapon first: his squad's order anew, he staying out of it; and with him after
        b.held = b.held or {}
        for _, m in ipairs(men) do
            local id = m.u.id
            if m.wait and not set[id] and (b.go and b.go[id]) and not b.held[id] then b.held[id], m.row.anew = true, true; b.go[id] = nil
            elseif b.held[id] and set[id] then b.held[id], m.row.anew = nil, true end
        end
        -- the rest of a squad stays: at the spot, else where the first of them is
        for _, r in ipairs(sent) do
            for _, m in ipairs(r.men) do
                if not r.go[m.u.id] and not r.bare then
                    local p = near('coming', 'off_spot', S, u, r.men, list) or (m.wait or not S.spot) and m.u.pos or S.spot
                    r.bare = {x = p.x, y = p.y, z = p.z, go = r.go, rest = true}
                end
            end
        end
        if S.shut or doors_held() then open_doors('a squad can go') end
        row.squads, row.going, row.why = send(S, u, sent)
        row.bare = bare
        if #row.squads > 0 then
            if not b.go then b.go = {} end
            for id in pairs(set) do b.go[id] = true end
            for _, r in ipairs(sent) do if S.posts[r.id] then S.posts[r.id] = nil; posts_keep(S) end end
            row.state = 'hunted'
            trace(S, u, men, b, t)
            return row
        end
    end
    local squads = b.gave and {} or gather(S, u, rows, men, list)
    local why = row.why
    if #men == 0 then why = why or S.draft_why or 'no soldier can walk to him'
    elseif armed == 0 then why = why or S.draft_why or 'no soldier holds a weapon'
    elseif #have == 0 then why = why or 'no armed soldier can walk to him'
    elseif #men == 1 then why = why or 'one soldier alone, and he is at nobody or too strong for one'
    else
        local _, p = enough(have, his, true, at)
        why = why or ('%d armed, strength %.1f against his %.1f, not together or not enough yet'):format(#have, p, his)
    end
    row.why = why
    row.gather_why = #squads == 0 and S.gather_why or nil
    local ok, no = shut_in(S, u, list)
    if not ok and b.gave then b.gave, b.since, b.called = nil, t, nil end        -- (he is out: from the start)
    if ok and not b.gave and t - b.since >= LATE + LATE_MORE and #men < LATE_N and next(S.lent or {}) == nil then
        b.gave = t
        say('gave up', ('%s stays shut in: only %d can go at him after %d ticks (%s)'):format(name_of(u), #men, t - b.since, why))
        local all = true
        for _, o in ipairs(S.found or {}) do all = all and S.bouts[o.id] ~= nil and S.bouts[o.id].gave ~= nil end
        if all then
            posts_off(S)
            S.spot, squads = nil, {}
            send_home(S)
        end
    end
    row.gave = b.gave and true or nil
    if #squads > 0 then row.squads, row.going = squads, #have end
    row.state = #squads > 0 and 'gathering' or ok and 'shut' or 'loose'
    row.shut = ok or nil
    row.no_door = no
    trace(S, u, men, b, t)
    return row
end

local function one(S, u, t)
    local seen = S.seen[u.id]
    local row = {id = u.id, name = name_of(u), first = seen.first, x = u.pos.x, y = u.pos.y, z = u.pos.z, state = 'seen'}
    if seen.n < CONFIRM then return row end
    -- a cell of the killers' he was locked in under the old rule: open
    if seen.n == CONFIRM then pcall(function() reqscript('ai-killers').let_berserk_go(u) end) end
    local list = others(u)
    local by = near('coming', 'reach', S, u, list) or list      -- (0.109.4) shut in: nobody beyond the door
    local at = civilians_near(u, by, AT_TILES) > 0
    if together_on() then return as_one(S, u, t, row, list, at or near('at_ours', u, by) == true) end
    local rows, all, armed = squads_for(S, u)
    if armed == 0 and draft(S, u, t) then rows, all, armed = squads_for(S, u) end
    if armed < all then arm_up(S, t) end
    local go, n = who_goes(rows, at, civilians_near(u, list, CROWD_TILES) >= CROWD)
    row.soldiers, row.armed, row.his = all, armed, weapon_of(u)
    if n < 2 and armed < all and not (row.his and armed > 0) then
        local least = row.his and BARE_ARMED or n > 0 and 2 or BARE_LEAST
        local brows, m = squads_for(S, u, true), 0
        for _, r in ipairs(brows) do m = m + r.n end
        if m >= least then go, n, row.bare = brows, m, true end
    end
    if #go > 0 then
        if S.shut or doors_held() then open_doors('a squad can go') end
        row.squads, row.going, row.why = send(S, u, go)
        if #row.squads > 0 then row.state = 'hunted' return row end
    end
    row.why = row.why or S.draft_why or (armed == 0 and 'no soldier holds a weapon' or n == 0 and 'no armed soldier can walk to him'
        or 'one soldier alone, and he is at nobody')
    local ok, no = shut_in(S, u, list)
    row.state = ok and 'shut' or 'loose'
    row.no_door = no
    return row
end

local function calm(u) return u.mood == -1 end
function look(halted)
    local S = state()
    drafted_read(S)
    posts_read(S)
    local t = now()
    if halted or not on() then
        S.near = nil
        guard(S, false, t)
        if next(S.seen) ~= nil or next(S.drafted) ~= nil or next(S.posts) ~= nil or doors_held() or near('held', S) then S.seen = {}; finish(S) end
        return
    end
    local found, here = {}, {}
    S.near = nil
    local okk, K = pcall(reqscript, 'ai-units-kept')    -- (0.116) without the dead of the list, two in three of an old fort's
    local places = okk and type(K) == 'table' and K.living and K.living() or nil
    local walk, list, from = ipairs(df.global.world.units.active)
    if places then walk, list, from = K.each(places) end
    for _, u in walk, list, from do
        if calm(u) then                                -- (0.114) one read, not two tests, for nearly everybody at every look
        elseif berserk_own(u) then
            local r = S.seen[u.id]
            if r and t >= r.last and t - r.last <= LOOK_GAP then r.n = r.n + (t > r.last and 1 or 0)
            else r = {n = 1, first = t} end
            r.last = t
            S.seen[u.id], here[u.id] = r, true
            table.insert(found, u)
        elseif not S.near and failing(u) then
            S.near = true
        end
    end
    for id in pairs(S.seen) do
        if not here[id] then
            local u = df.unit.find(id)
            local dead = not u or dfhack.units.isDead(u)
            if S.bouts then S.bouts[id] = nil end
            say(dead and 'dead' or 'over', u and name_of(u) or 'unit ' .. id)
            S.last = {id = id, dead = dead, tick = t}
            S.seen[id] = nil
        end
    end
    if guard(S, #found == 0 and #S.rows == 0, t) then return end
    if #found == 0 then
        if #S.rows > 0 or S.shut or next(S.cut) ~= nil or next(S.drafted) ~= nil or next(S.posts) ~= nil or doors_held() or near('held', S) then finish(S) end
        return
    end
    S.found = found
    sound(S, found[1], t)
    -- each part on its own: a shelter that can't be drawn never keeps the soldiers home
    local okc, errc = pcall(clear_round, S, found, t)
    S.cut_error = not okc and tostring(errc):sub(1, 160) or nil
    near('look', S, found, t)
    local rows = {}
    for _, u in ipairs(found) do
        local ok, row = pcall(one, S, u, t)
        table.insert(rows, ok and row or {id = u.id, name = name_of(u), state = 'error', why = tostring(row):sub(1, 160)})
    end
    S.rows = rows
end

function report()
    local S = state()
    local out = {on = on(), together = together_on(), rows = S.rows, sent = S.sent, log = S.log, last = S.last, cut_error = S.cut_error, alarm_why = S.alarm_why,
                 loose = S.loose, near = near('on'), near_error = S.near_error, wake = near('wake', 'on'), wake_error = S.wake_error, coming = near('coming', 'on'), coming_error = S.coming_error}
    local ok, mine = pcall(function() return reqscript('ai-society').ai_alarm_mine() end)
    if ok and mine then out.alarm = S.alarm end
    local okg, g = pcall(function() return reqscript('ai-mood-guard').report(S) end)
    if okg then out.guard, out.guard_error = g, S.guard_error end
    return out
end
