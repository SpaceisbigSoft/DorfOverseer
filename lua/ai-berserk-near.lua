-- ai-berserk-near (0.109.2): the people round a berserk dwarf, while ai-berserk's soldiers gather for him.
--
-- Why (the bench, 24 Dec 16:41 and 16:43, a miner with his pick, a fort of eleven): he was dead within half a
-- day, but two others died each time while the squad gathered. Cause: "is he at somebody" counted civilians only.
-- A drafted soldier he had caught on the way to the spot was hacked for 150 to 300 ticks as "not together yet",
-- the others standing by. So here, run by ai-berserk's look (every 25 ticks):
--   at_ours()   he is at one of ours, soldiers too, and on a stair or ramp a level off as well;
--   rush()      who goes at once although not together: all the armed when he is at somebody and they are as strong
--               as he, or when it is an armed soldier he is at; three or more RUSH_SPAN apart at most; two PAIR times
--               his strength with people round him, where no door can shut him in;
--   turn_back() a civilian whose own path leads past him: off that job and path, and the shelter's burrow drawn
--               round where he stands, so that the alarm does not walk him by. TURNS times each; tiles taken back
--               after. Never under the sky, never for an alarm that was up before (another danger's);
--   count()     how long he was loose among people, for the report and the bench.
--   doing(), absent()   each soldier's job, and those of the squads who don't count and why, for the log.
-- Not seen in a game yet: that DF leaves one standing whose tile has become shelter.
-- Off (safety_berserk_near_on; berserk_kill{near = false}): as in 0.109.1, but still counted.
--@ module = true

local U = reqscript('ai-util')

AT = 2                         -- tiles: he is at somebody (one level off: 1, on a stair or ramp)
RUSH_SPAN = 12                 -- tiles between the first and the last of three to reach him: some 130 ticks' walk
PAIR, PAIR_SPAN = 1.25, 5      -- two against him while people are near him
AMONG = 10                     -- tiles: people near him (a level counts 3)
PAST, PAST_NOW = 4, 6          -- a path this near him leads past him, for one who is farther off than PAST_NOW now
STEPS = 80                     -- steps of a path read
PEOPLE = 40                    -- civilians looked at in one look, the nearest
TURNS, PATCH = 3, 2            -- a civilian turned back so often; tiles round him made shelter
TURN_TICKS = 20                -- turned again sooner than this: the same time (the looks can be 3 ticks apart)
FETCH_FAR = 12                 -- a soldier this near him is not freed from his work to fetch a weapon
SAY_EVERY, SAY_MAX, SAY_N = 100, 10, 8     -- who stands near him, in the log
PATCH_KEY = 'ai-overseer/berserk-patch'    -- {rows = {{x, y, z}}}: shelter tiles of ours, for a save loaded again

local function B() return reqscript('ai-berserk') end
local function flat(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) end
local function apart(a, b) return flat(a, b) + 3 * math.abs(a.z - b.z) end
local function key(x, y, z) return x .. ',' .. y .. ',' .. z end
local function group(p) return dfhack.maps.getWalkableGroup(xyz2pos(p.x, p.y, p.z)) end

-- (0.109.4) ai-berserk-wake, the soldiers asleep; not there or failing: nobody is woken, as before it
function wake(what, ...)
    local ok, v = pcall(function(...) return reqscript('ai-berserk-wake')[what](...) end, ...)
    if ok then return v end
    B().state().wake_error = tostring(v):sub(1, 160)
end

-- (0.109.4) ai-berserk-coming, who is really on his way; not there or failing: as before it
function coming(what, ...)
    local ok, v = pcall(function(...) return reqscript('ai-berserk-coming')[what](...) end, ...)
    if ok then return v end
    B().state().coming_error = tostring(v):sub(1, 160)
end

function on() return B().state().near_off ~= true end
function set(v) B().state().near_off = v == false or nil end

local function steps_down(p)
    local ok, yes = pcall(function()
        local a = df.tiletype.attrs[dfhack.maps.getTileType(p.x, p.y, p.z)]
        return df.tiletype_shape.attrs[a.shape].basic_shape ~= df.tiletype_shape_basic.Floor
    end)
    return ok and yes == true
end

local function beside(u, c)
    if c.pos.z == u.pos.z then return flat(c.pos, u.pos) <= AT end
    return math.abs(c.pos.z - u.pos.z) == 1 and flat(c.pos, u.pos) <= 1 and (steps_down(c.pos) or steps_down(u.pos))
end

function at_ours(u, list)
    if not on() then return false end
    for _, c in ipairs(list) do if beside(u, c) then return true end end
    return false
end

-- how many of ours he can walk to are near him
local function among(u, list)
    local n, g = 0, group(u.pos)
    for _, c in ipairs(list) do if apart(c.pos, u.pos) <= AMONG and group(c.pos) == g then n = n + 1 end end
    return n
end

-- of them the civilians, and those named in `also` {[id] = true}
function folk_near(u, list, also)
    local folk = {}
    for _, c in ipairs(list) do if c.military.squad_id == -1 or also and also[c.id] then table.insert(folk, c) end end
    return among(u, folk)
end

local function strength(men)
    local p = 0
    for _, m in ipairs(men) do p = p + m.p end
    return p
end

-- the strongest n or more of these within `span` of each other on the way to him, with strength `least`
local function window(men, span, n, least)
    local best, bp
    for _, first in ipairs(men) do
        local set = {}
        for _, m in ipairs(men) do if m.d >= first.d and m.d - first.d <= span then table.insert(set, m) end end
        local p = strength(set)
        if #set >= n and p >= least and (not bp or p > bp) then best, bp = set, p end
    end
    return best
end

-- Who goes at once, though ai-berserk's `enough` has none; nil: nobody. men: {u, w = weapon, p = power, d, bow}
function rush(S, b, u, men, his, at, crowd, list)
    if not on() then return nil end
    local armed, melee = {}, {}
    for _, m in ipairs(men) do
        if m.w then table.insert(armed, m); if not m.bow then table.insert(melee, m) end end
    end
    if crowd and #melee > 0 then armed = melee end
    local got, why
    if at then
        local caught = false
        for _, m in ipairs(armed) do caught = caught or beside(u, m.u) end
        if caught then got, why = armed, 'he is at one of them'
        elseif #armed >= 2 and strength(armed) >= B().WIN * his then got, why = armed, 'he is at somebody' end
    elseif not S.shut then
        got, why = window(armed, RUSH_SPAN, 3, B().WIN * his), 'three or more near enough together'
        local careful = coming('on') == true
        local people = careful and coming('folk', S, u, list) or among(u, list)
        -- (0.109.4) nobody near him: no hurry, and on a long way they string out
        if got and careful and people == 0 then
            local d
            for _, m in ipairs(got) do if not d or m.d < d then d = m.d end end
            if d > reqscript('ai-berserk-coming').FAR then got = nil end
        end
        if not got and people > 0 then
            got, why = window(armed, PAIR_SPAN, 2, PAIR * his), 'people near him'
            if got and B().room_doors(u, list) then got = nil end          -- (the doors first)
        end
    end
    if got and not b.rushed then
        b.rushed = true
        B().TOOLS.say('at once', ('%s: %d go, strength %.1f against his %.1f'):format(why, #got, strength(got), his))
    end
    return got
end

-- May ai-berserk free this soldier from his work to fetch a weapon? Not from beside him.
function may_fetch(v, found)
    if not on() then return true end
    for _, u in ipairs(found or {}) do if apart(v.pos, u.pos) < FETCH_FAR then return false end end
    return true
end

-- --- the civilians on their way past him -------------------------------------------------------
-- Pure: does this path (a list of places) lead one standing at p past any of these?
function leads_past(p, path, found)
    for _, u in ipairs(found) do
        if not (p.z == u.pos.z and flat(p, u.pos) <= PAST_NOW) then
            for _, q in ipairs(path) do
                local dz = math.abs(q.z - u.pos.z)
                if dz == 0 and flat(q, u.pos) <= PAST or dz == 1 and flat(q, u.pos) <= 1 then return true end
            end
        end
    end
    return false
end

local function path_of(c)
    local out = {}
    pcall(function()
        local x, y, z = c.path.path.x, c.path.path.y, c.path.path.z
        for i = 0, math.min(#x, STEPS) - 1 do table.insert(out, {x = x[i], y = y[i], z = z[i]}) end
    end)
    return out
end

local function patches(S)
    if not S.patch then
        S.patch = {}
        local d = U.site_get(PATCH_KEY, {})
        for _, r in ipairs(type(d) == 'table' and type(d.rows) == 'table' and d.rows or {}) do S.patch[key(r.x, r.y, r.z)] = {x = r.x, y = r.y, z = r.z, t = r.t} end
    end
    return S.patch
end

local function keep(S)
    local rows = {}
    for _, p in pairs(S.patch) do table.insert(rows, p) end
    return U.site_put(PATCH_KEY, {rows = rows}) == true
end

-- The shelter drawn round where he stands, but for the tiles near the berserk; how many tiles
local function draw(S, b, c, found)
    local g, new = group(c.pos), {}
    if g == 0 then return 0 end
    local have, z, at = patches(S), c.pos.z, U.abs_tick()
    for y = c.pos.y - PATCH, c.pos.y + PATCH do
        for x = c.pos.x - PATCH, c.pos.x + PATCH do
            local p, k = {x = x, y = y, z = z, t = at}, key(x, y, z)
            local ok = dfhack.maps.isValidTilePos(x, y, z) and group(p) == g and not S.cut[k]
                and not dfhack.burrows.isAssignedTile(b, xyz2pos(x, y, z))
            for _, u in ipairs(found) do ok = ok and not (math.abs(u.pos.z - z) <= 1 and flat(p, u.pos) <= B().CUT_TILES) end
            local f = ok and dfhack.maps.getTileFlags(x, y, z)
            if f and not f.outside and not f.hidden then table.insert(new, p) end
        end
    end
    if #new == 0 then return 0 end
    for _, p in ipairs(new) do have[key(p.x, p.y, p.z)] = p end
    if not keep(S) then                                       -- (on record first: a tile nobody knows of would stay)
        for _, p in ipairs(new) do have[key(p.x, p.y, p.z)] = nil end
        return 0
    end
    for _, p in ipairs(new) do pcall(dfhack.burrows.setAssignedTile, b, xyz2pos(p.x, p.y, p.z), true) end
    return #new
end

function turn_back(S, found, t)
    if not (S.alarm and S.seen[S.alarm.id]) then return 0 end
    local b = B().TOOLS.shelter()
    if not b then return 0 end
    local list = {}
    for _, c in ipairs(B().TOOLS.others(found[1])) do
        if c.military.squad_id == -1 then table.insert(list, {c = c, d = apart(c.pos, found[1].pos)}) end
    end
    table.sort(list, function(p, q) return p.d < q.d or p.d == q.d and p.c.id < q.c.id end)
    S.turned, S.turned_at = S.turned or {}, S.turned_at or {}
    local n = 0
    for i = 1, math.min(#list, PEOPLE) do
        local c = list[i].c
        local k = tostring(c.id)
        local again = S.turned_at[k] ~= nil and t - S.turned_at[k] < TURN_TICKS
        if (again or (S.turned[k] or 0) < TURNS) and B().TOOLS.fit(c) and leads_past(c.pos, path_of(c), found) then
            local tiles = draw(S, b, c, found)
            -- in the shelter where he stands? else he would only set out again
            if tiles > 0 or dfhack.burrows.isAssignedTile(b, xyz2pos(c.pos.x, c.pos.y, c.pos.z)) then
                if not again then S.turned[k], S.turned_at[k] = (S.turned[k] or 0) + 1, t end
                pcall(U.drop_job, c, true)
                pcall(function() reqscript('ai-threats').drop_path(c) end)
                n = n + 1
                if S.turned[k] == 1 and not again then
                    B().TOOLS.say('turned back', ('%s at x%d y%d z%d: the way led past him'):format(U.name_of(c, dfhack.df2utf), c.pos.x, c.pos.y, c.pos.z))
                end
            end
        end
    end
    return n
end

-- Nobody berserk any more, halted or switched off: the shelter's tiles of ours out again. (After ai-berserk's
-- put_back: a tile cut out while it was ours went back in there.)
function over(S)
    wake('over', S)
    coming('over', S)
    S.turned_at, S.turned, S.people_at, S.people_n = nil, nil, nil, nil
    if next(patches(S)) == nil then return end
    local ok, b = pcall(function()
        local So = reqscript('ai-society')
        return So.find_burrow(So.SHELTER_NAME)
    end)
    if not ok then return end                                 -- (tried again)
    -- a shelter drawn afresh since (cleared first) has none of ours: what stands there now is its own
    local okd, drawn = pcall(function() return tonumber(U.site_get(reqscript('ai-society').SHELTER_DRAWN_KEY, {}).tick) end)
    drawn = okd and drawn or nil
    for _, p in pairs(S.patch) do
        if b and not (drawn and p.t and drawn > p.t) then pcall(dfhack.burrows.setAssignedTile, b, xyz2pos(p.x, p.y, p.z), false) end
    end
    S.patch = {}
    keep(S)
end

function held(S) return next(patches(S)) ~= nil end

-- --- how long he was loose ----------------------------------------------------------------------
-- S.loose {id, first, last, ticks = loose, among = with any of ours near him, civ = with civilians near him (the
-- rest of `among`: only the soldiers sent at him), at = at somebody, shut = behind his locked doors (in none of the
-- others), went = first sent at him}
local function count(S, u, list, t)
    local L = S.loose
    if not L or L.id ~= u.id then
        if L and S.seen[L.id] then return end                 -- (two at a time: the first)
        L = {id = u.id, first = S.seen[u.id].first, last = t, ticks = 0, among = 0, civ = 0, at = 0, shut = 0}
        S.loose = L
    end
    local gone = math.max(0, math.min(t - L.last, B().LOOK_GAP))
    L.last = t
    if S.shut then L.shut = L.shut + gone return end
    L.ticks = L.ticks + gone
    if among(u, list) > 0 then L.among = L.among + gone end
    if folk_near(u, list) > 0 then L.civ = L.civ + gone end
    for _, c in ipairs(list) do if beside(u, c) then L.at = L.at + gone break end end
end

function went(S, u, t)
    local L = S.loose
    if L and L.id == u.id and not L.went then L.went = t - L.first end
end

-- who stands near him: the runs of 24 Dec had the soldiers' places only
local function people(S, u, list, t)
    if S.people_at and t >= S.people_at and t - S.people_at < SAY_EVERY or (S.people_n or 0) >= SAY_MAX then return end
    local near = {}
    for _, c in ipairs(list) do if c.military.squad_id == -1 then table.insert(near, c) end end
    table.sort(near, function(p, q) local a, b = apart(p.pos, u.pos), apart(q.pos, u.pos) return a < b or a == b and p.id < q.id end)
    local out = {}
    for i = 1, math.min(#near, SAY_N) do
        local c = near[i]
        table.insert(out, ('%d x%d y%d z%d'):format(c.id, c.pos.x, c.pos.y, c.pos.z))
    end
    S.people_at, S.people_n = t, (S.people_n or 0) + 1
    if #out > 0 then B().TOOLS.say('people', table.concat(out, '; ')) end
end

-- what a soldier does, for the log's `men` (the bench, 24 Dec 18:41: sent, two went to the drink store and one stood
-- in the temple for 170 ticks, the way open; the places alone don't tell why)
function doing(v, u)
    local ok, job = pcall(function() return df.job_type[v.job.current_job.job_type] end)
    return (ok and job and ' ' .. tostring(job) or '') .. (not B().state().shut and group(v.pos) ~= group(u.pos) and ' no way' or '')
        .. (wake('word', v) or '') .. ((B().state().idle or {})[v.id] and ' not coming' or '')
end

-- the living soldiers who are not counted among `men`, each with the reason. DF keeps `unconscious` up in sleep too.
function absent(u, men)
    local out, have = {}, {[u.id] = true}
    for _, m in ipairs(men) do have[m.u.id] = true end
    for _, sid in ipairs(U.fort_entity().squads) do
        local sq = reqscript('ai-military').fort_squad(sid)
        for _, pos in ipairs(sq and sq.positions or {}) do
            local v = B().TOOLS.occupant(pos)
            if v and not have[v.id] and not dfhack.units.isDead(v) then
                table.insert(out, ('%d not counted%s x%d y%d z%d%s'):format(v.id, B().TOOLS.fit(v) and '' or ' (unfit or asleep)',
                    v.pos.x, v.pos.y, v.pos.z, doing(v, u)))
            end
        end
    end
    return out
end

local function one_true(f)
    local ok, v = pcall(f)
    return ok and v == true
end

-- who is where, with what, under which order: the only way to tell from a run what each did
function trace(S, u, men, b, t)
    if S.trace_at and t - S.trace_at < B().TRACE_EVERY and t >= S.trace_at or (S.trace_n or 0) >= B().TRACE_MAX then return end
    S.trace_at = t
    local out = {}
    for _, m in ipairs(men) do
        local own = one_true(function()
            for _, pos in ipairs(reqscript('ai-military').fort_squad(m.u.military.squad_id).positions) do
                if B().TOOLS.occupant(pos) == m.u then return #pos.orders > 0 end
            end
            return false
        end)
        table.insert(out, ('%d %s x%d y%d z%d%s%s'):format(m.u.id, m.w or 'bare', m.u.pos.x, m.u.pos.y, m.u.pos.z,
            b.go and b.go[m.u.id] and ' sent' or '', own and ' own order' or '') .. doing(m.u, u))
    end
    for _, s in ipairs(absent(u, men)) do table.insert(out, s) end
    local text = ('he x%d y%d z%d; '):format(u.pos.x, u.pos.y, u.pos.z) .. table.concat(out, '; ')
    if text ~= S.trace_was then S.trace_was, S.trace_n = text, (S.trace_n or 0) + 1; B().TOOLS.say('men', text) end
end

-- one look, before the soldiers' orders
function look(S, found, t)
    local u = found[1]
    local list = B().TOOLS.others(u)
    count(S, u, list, t)
    people(S, u, list, t)
    coming('contact', S, u, list, t)
    if on() then turn_back(S, found, t) elseif held(S) then over(S) end
end
