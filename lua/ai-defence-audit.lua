-- ai-defence-audit (0.110 3.8): what of the defence can really be got to.
--
-- Fort A's cavern drawbridge stood ordered for 1,810 days (y252-258, `reach: false`). The way's hatch is opened
-- for its builders only where no fort level joins the stair under it; ai-cavern-way's column_joins counted any
-- floor beside the stair (z159, x100 y160), walkable or not, so nobody ever opened it. Here a join counts only
-- when a dwarf can walk there: the tile beside the stair and the stair's own tile on that level both in the
-- walk area where most citizens stand.
--
--   walked(joins, top)   the joins that count. Not known (no citizens, no walk data): all of them, as before.
--   switch(name)         a package's switch, as the brain last set it (never set: DEFAULT; only the audit is on)
--   set_switches(t)
-- What waits and why is told by the brain (planner_defence_audit) from the report's own sections.
--@ module = true

local U = reqscript('ai-util')

SWITCH_KEY = 'ai-overseer/defence-switches'

function switches()
    local ok, d = pcall(U.site_get, SWITCH_KEY, {})
    return ok and type(d) == 'table' and d or {}
end
DEFAULT = {audit = true}
NAMES = {'audit', 'refuge', 'line', 'archers', 'breach', 'sneaks', 'siegeway', 'loaded', 'fire', 'feed', 'ready_bolts'}
function switch(name)
    local v = switches()[name]
    if v == nil then return DEFAULT[name] == true end
    return v == true
end
function all()                -- what holds now, by name
    local out = {}
    for _, k in ipairs(NAMES) do out[k] = switch(k) end
    return out
end
function set_switches(t, dry)
    local d, changed = switches(), {}
    for k, v in pairs(type(t) == 'table' and t or {}) do
        if type(k) == 'string' and #k <= 20 and type(v) == 'boolean' and (d[k] == nil and DEFAULT[k] == true or d[k] == true) ~= v then
            d[k] = v
            table.insert(changed, k)
        end
    end
    if #changed > 0 and not dry then U.site_put(SWITCH_KEY, d) end
    table.sort(changed)
    return {ok = true, dry_run = dry or nil, changed = changed}
end

function group_of(x, y, z)
    local ok, g = pcall(dfhack.maps.getWalkableGroup, xyz2pos(x, y, z))
    return ok and tonumber(g) or nil
end

-- the walk area most citizens stand in, or nil
function home_group()
    local n, best = {}, nil
    pcall(function()
        for _, u in ipairs(U.citizens(true)) do
            local g = group_of(u.pos.x, u.pos.y, u.pos.z)
            if g and g ~= 0 then
                n[g] = (n[g] or 0) + 1
                if not best or n[g] > n[best] then best = g end
            end
        end
    end)
    return best
end

function walked(joins, top)
    if #joins == 0 or not switch('audit') then return joins end
    local home = home_group()
    if not home then return joins end
    local out = {}
    for _, j in ipairs(joins) do
        local side, stair = group_of(j.x, j.y, j.z), group_of(top.x, top.y, j.z)
        if side == nil or stair == nil or side == home and stair == home then table.insert(out, j) end
    end
    return out
end

-- == The traps' upkeep (0.112, package 5.6) ==
-- A stone-fall trap that fell, a weapon trap a body is stuck
-- in and a sprung cage trap strike nobody until a mechanic has been there. DF makes those jobs by itself
-- (LoadStoneTrap, CleanTrap, LoadCageTrap), and nobody saw whether they were ever done.
--
--   traps_report()   {n, out, kinds = {kind = {n, out}}, waits = {{id, kind, x, y, z, days, job, taken}}, forbidden}
--              out: built, but `state` is not 0 (DF: tripped, needs reloading), a body stuck in it, or a cage trap with no cage
--   traps_mend(a)    the jobs of traps out `days` or longer go first (ai-feat-donow, class traps)
-- Days are counted from the first look that found it out (a reload of the bridge begins them anew: never too many).
TRAP_DAY = 1200
TRAP_WAITS_MAX = 8
TRAPS_SEEN = TRAPS_SEEN or {}                  -- [trap's id] = the tick it was first found out
TRAP_KINDS = {StoneFallTrap = 'stone', WeaponTrap = 'weapon', CageTrap = 'cage'}
TRAP_JOBS = {LoadStoneTrap = true, CleanTrap = true, LoadCageTrap = true, LoadWeaponTrap = true}

local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end

local BODY = {CORPSE = true, CORPSEPIECE = true, REMAINS = true}
local function holds(b, want)
    for _, ci in ipairs(b.contained_items) do if want[df.item_type[ci.item:getType()]] then return true end end
    return false
end
-- its own upkeep job, or nil
function trap_job(b)
    for _, j in ipairs(b.jobs) do if TRAP_JOBS[df.job_type[j.job_type]] then return j end end
end

-- {b, kind, since} of each built trap that strikes nobody now; and the counts
local function walk()
    local now, out, r, here = U.abs_tick(), {}, {n = 0, out = 0, kinds = {}}, {}
    for _, b in ipairs(df.global.world.buildings.other.TRAP) do
        local kind = TRAP_KINDS[df.trap_type[b.trap_type]]
        if kind and b:getBuildStage() >= b:getMaxBuildStage() then
            local k = r.kinds[kind] or {n = 0, out = 0}
            r.kinds[kind] = k
            r.n, k.n = r.n + 1, k.n + 1
            if kind == 'cage' and not holds(b, {CAGE = true}) or kind ~= 'cage' and b.state ~= 0 or kind == 'weapon' and holds(b, BODY) then
                r.out, k.out = r.out + 1, k.out + 1
                local t = TRAPS_SEEN[b.id]
                if not t or t > now then t = now end               -- (an older save: from now)
                here[b.id] = t
                table.insert(out, {b = b, kind = kind, since = t})
            end
        end
    end
    TRAPS_SEEN = here
    table.sort(out, function(p, q) if p.since ~= q.since then return p.since < q.since end return p.b.id < q.b.id end)
    return out, r, now
end

function traps_report()
    local out, r, now = walk()
    r.waits = {}
    -- (0.112 review) the jobs nobody took first, the oldest of each first: eight cage traps with no cage hid every one of them
    local rows, rest = {}, {}
    for _, o in ipairs(out) do
        o.job = trap_job(o.b)
        table.insert(o.job and not try(dfhack.job.getWorker, o.job) and rows or rest, o)
    end
    for _, o in ipairs(rest) do table.insert(rows, o) end
    for _, o in ipairs(rows) do
        local j = o.job
        local shut = false
        for _, ci in ipairs(o.b.contained_items) do shut = shut or try(function() return ci.item.flags.forbid end) == true end
        if shut then r.forbidden = (r.forbidden or 0) + 1 end
        if #r.waits < TRAP_WAITS_MAX then
            table.insert(r.waits, {id = o.b.id, kind = o.kind, x = o.b.centerx, y = o.b.centery, z = o.b.z, days = (now - o.since) // TRAP_DAY,
                                   job = j ~= nil, taken = j ~= nil and try(dfhack.job.getWorker, j) ~= nil or nil, forbidden = shut or nil})
        end
    end
    return r
end

function traps_mend(a)
    local least, dry, jobs = (tonumber(a.days) or 7) * TRAP_DAY, a.dry_run == true, {}
    local out, _, now = walk()
    for _, o in ipairs(out) do
        local j = now - o.since >= least and trap_job(o.b) or nil
        if j and not try(dfhack.job.getWorker, j) then table.insert(jobs, j) end
    end
    if #jobs == 0 then return {ok = false, rejected = true, error = 'no job for a trap waits so long'} end
    local r = reqscript('ai-feat-donow').want('traps', jobs, {dry = dry})
    return {ok = true, dry_run = dry or nil, jobs = #jobs, first = r.first, waiting = r.waiting}
end

-- == The refuge's stores (0.112 5.2) ==
-- The first refuge a game built (25 Dec, a copy of fort B) stood 27 days with its drink and its meals pile at 0. Each was
-- linked to four of the fort's own piles that held plenty (1,164 drink, 981 meals), and the game had made not one food
-- haul: everything the fort eats stands in barrels in a pile already, and nothing loose was about. A link is a wish; a
-- job is an order. So the loads are ordered here, as the game's own jobs (StoreItemInStockpile: the tile, the labour,
-- the item), a few at a time, first in line (ai-feat-donow, class `refuge`), until the pile holds what it should.
--   fill(w, rows, dry, class)  rows {{n = 'drink' | 'meals', kind = 'DRINK' | 'FOOD', b = pile, want, keep (a citizen,
--                       else FILL_KEEP), bare (no empty barrels let in: a cell's one tile)}}; w the work's record, its
--                       `fill` kept there. {made, heading, taken, lacks, why (what keeps them empty, in words)}
FILL_LOADS = 6                 -- loads on their way to one pile at most
FILL_KEEP = 2                  -- the fort's other piles keep so many units a citizen
FILL_TRUST = 12                -- so many loads ordered and nothing come: the game drops them
FILL_REST = 14 * 1200          -- ...ordered again after this
FILL_AGAIN = 1200              -- (0.116) ...or after this, where no link does it instead (the fort would not keep its share, no pile to link, a cell's)
FILL_FEEDS = 4                 -- (0.115) until then the pile is linked to so many of the fort's own that hold most of it

FILL = {}                      -- (what the tests replace)
function FILL.citizens() return #U.citizens(true) end
-- the free tiles of a pile no load is on its way to
function FILL.free(b, taken)
    local out = {}
    for y = b.y1, b.y2 do for x = b.x1, b.x2 do
        local des, occ = dfhack.maps.getTileFlags(x, y, b.z)
        if des and des.pile and occ and not occ.item and not taken[x .. ',' .. y] then table.insert(out, {x = x, y = y, z = b.z}) end
    end end
    return out
end
-- the units of a kind in an item (or what it holds), and whether nothing else is in it
local function units_of(it, kind)
    if df.item_type[it:getType()] == kind then return it:getStackSize(), true end
    local n, pure = 0, true
    for _, c in ipairs(dfhack.items.getContainedItems(it)) do
        if df.item_type[c:getType()] == kind then n = n + c:getStackSize() else pure = false end
    end
    return n, pure
end
-- the loads on their way: {n, taken, units, lie = the units of them nobody has picked up yet, tiles}; the tile, not the pile, is what the job names
function FILL.heading(b, kind)
    local out, link = {n = 0, taken = 0, units = 0, lie = 0, tiles = {}, jobs = {}}, df.global.world.jobs.list.next
    while link do
        local j = link.item
        link = link.next
        if j and df.job_type[j.job_type] == 'StoreItemInStockpile' and j.pos.z == b.z and j.pos.x >= b.x1 and j.pos.x <= b.x2
                and j.pos.y >= b.y1 and j.pos.y <= b.y2 then
            out.n = out.n + 1
            pcall(function()
                for _, r in ipairs(j.items) do
                    local n = units_of(r.item, kind)
                    out.units = out.units + n
                    if not try(dfhack.items.getHolderUnit, r.item) then out.lie = out.lie + n end
                end
            end)
            out.tiles[j.pos.x .. ',' .. j.pos.y] = true
            if try(dfhack.job.getWorker, j) then out.taken = out.taken + 1 else table.insert(out.jobs, j) end
        end
    end
    return out
end
-- what of this kind stands in the fort's own food piles: {{it, units}}, the biggest first; all their units; why some are left;
-- (0.115) the units of each barrel (or thing that lies by itself), the most first
function FILL.sources(kind, home)
    local PL, rows, all, no, tops = reqscript('ai-pile-links'), {}, 0, {}, {}
    local own = PL.own_set()
    local function take(it, n)
        local why
        if not U.item_free(it) then why = 'taken' else
            local x, y, z = dfhack.items.getPosition(it)
            if not x or home and group_of(x, y, z) ~= home then why = 'away' end
        end
        if why then no[why] = (no[why] or 0) + n else table.insert(rows, {it = it, units = n}) end
    end
    for _, o in ipairs(df.global.world.buildings.other.STOCKPILE) do
        if o.settings.flags.food and not tostring(o.name or ''):find('^AI refuge') and not tostring(o.name or ''):find('^AI cell ')
                and PL.is_own(o, own) then
            for _, it in ipairs(dfhack.buildings.getStockpileContents(o)) do
                pcall(function()
                    local n, pure = units_of(it, kind)
                    all = all + n
                    if n > 0 and U.item_free(it) then table.insert(tops, n) end        -- (a booked one is counted with the loads)
                    if n > 0 and pure then take(it, n)                          -- (a barrel of drink, a stack of meals)
                    elseif n > 0 and kind == 'FOOD' and U.item_free(it) then                        -- meals among other food: each by itself
                        for _, c in ipairs(dfhack.items.getContainedItems(it)) do
                            if df.item_type[c:getType()] == kind then take(c, c:getStackSize()) end
                        end
                    end
                end)
            end
        end
    end
    table.sort(rows, function(p, q) if p.units ~= q.units then return p.units > q.units end return p.it.id < q.it.id end)
    table.sort(tops, function(p, q) return p > q end)
    return rows, all, no, tops
end
-- one load, as the game orders it; the job, or nil and why
function FILL.order(it, at)
    local role = try(function() return df.job_role_type.Hauled end)
    if role == nil or not df.job_type.StoreItemInStockpile then return nil, 'this version has no such job' end
    local j = df.job:new()
    j.job_type = df.job_type.StoreItemInStockpile
    j.pos = xyz2pos(at.x, at.y, at.z)
    j.item_subtype = df.unit_labor.HAUL_FOOD                  -- (df-structures: for this job, its labour)
    local ok = try(dfhack.job.attachJobItem, j, it, role, -1, -1)
    dfhack.job.linkIntoWorld(j, true)
    if not ok then try(dfhack.job.removeJob, j) return nil, 'the game would not give the load to a job' end
    return j
end
-- == Who carries them (0.115) ==
-- The game of 25 Dec (0.114): 24 of 24 loads booked stood their 1,000 ticks and nobody took one, with 25 haulers of food in the fort
-- and DF's own food hauls taken the same day. The job itself is as DF makes it (df.job.xml: type, pos, labour, one item as
-- Hauled, in_job, the item's ref to the job). What is missing is its place on the job board (job.posting_index,
-- world.jobs.postings): linkIntoWorld gives it a number and puts it in the list, no more. Jobs in a building's own list get done all
-- the same, so DF puts those up itself (inferred); a haul to a pile has no building. In all of DFHack 53.17-r1 no job is made with neither a building nor a dwarf:
-- store-owned.lua, the one that orders a haul as this one is, gives it to the dwarf itself (addWorker). So do we.
-- A free, unhurt civilian who hauls food and can walk to both ends is given a load, by lua/ai-store-watch.lua, every 50 ticks.
-- (0.116) The seventh game (26 Dec): 32 loads given so, two came. The 11 lost ones the log tells of: 137 to 646 ticks his, the thing never
-- picked up, DF silent, and the job's flags `do_now` alone the tick before. Inferred: nothing had told him to fetch. addWorker writes
-- the two ends of the bond, no more. autocheese.lua, DFHack's one script that sends a dwarf for a thing already on the job, adds what
-- it leaves out: his way to the thing (setPathGoal, GrabJobResources), job.flags.fetching, the item's is_fetching. Which of DF's goals a
-- haul to a pile wants nobody has seen, so two ways are tried in turn and the one that brings loads is kept (the watch counts).
--   hand_out(rows, ways)   rows {{id = the job's, it = the item's}}, ways {[way] = {n = given, came}} (read, not written);
--                          {[the job's id] = {id, name, way}}: who was given which, and how
HANDS_CALL = 2                 -- given at one look (under way at once: ai-store-watch HANDS_ALL)
HANDS_REST = 1200              -- one whose load came to nothing is not asked again for a day
TIRED = TIRED or {}
HANDS = {}
HANDS.WAYS = {'fetch', 'store'}
-- the way with the best record so far, `ways` and those of this look counted; at a draw the first
function HANDS.way(ways, now)
    local best, rate
    for _, k in ipairs(HANDS.WAYS) do
        local w = ways and ways[k] or {}
        local r = ((tonumber(w.came) or 0) + 1) / ((tonumber(w.n) or 0) + (now[k] or 0) + 2)
        if not rate or r > rate then best, rate = k, r end
    end
    return best
end
-- sent to the thing itself, as DF does it: `fetch` as for a workshop's material, `store` by the goal named for stores
function HANDS.send(j, u, it, way)
    local x, y, z = dfhack.items.getPosition(it)
    dfhack.units.setPathGoal(u, xyz2pos(x, y, z), way == 'store' and df.unit_path_goal.SeekItemForStorage or df.unit_path_goal.GrabJobResources)
    if way == 'fetch' then j.items[0].flags.is_fetching = true; j.flags.fetching = true end
end
-- fighting, fleeing or down, or shut in a cell (DF's walk areas go through a locked door): each read by itself, one that
-- can't be read keeps nobody back. isJobAvailable has the caged, the chained and those with a job
FLEES = {'FleeTerrain', 'FleeFromOpponent', 'FleeFromOpponentClimb', 'ConflictDefense'}
FOE_NEAR = 15
function HANDS.no(u, cells)
    if cells[u.id] or try(dfhack.units.isDanger, u) == true then return true end
    if try(function() return u.flags1.on_ground end) == true or (try(function() return u.counters.webbed end) or 0) > 0
        or (try(function() return u.counters.stunned end) or 0) > 0 then return true end
    local goal = try(function() return df.unit_path_goal[u.path.goal] end)
    for _, k in ipairs(FLEES) do if goal == k then return true end end
    return try(function()              -- (`opponent` is the last one, for good: only one alive, a danger and near is a fight)
        local o = df.unit.find(u.opponent.unit_id)
        return o ~= nil and not dfhack.units.isDead(o) and (dfhack.units.isDanger(o) or dfhack.units.isInvader(o))
            and math.abs(o.pos.z - u.pos.z) <= 3 and math.max(math.abs(o.pos.x - u.pos.x), math.abs(o.pos.y - u.pos.y)) <= FOE_NEAR
    end) == true
end
function HANDS.cells()
    local out = {}
    for _, f in ipairs({function() return reqscript('ai-feat-weres').kept_ids() end, function() return reqscript('ai-killers').held_ids() end}) do
        for id in pairs(try(f) or {}) do out[id] = true end
    end
    return out
end
-- (0.115) While a patient waits for care, whoever has a hospital's post or a hospital labour few others have carries nothing:
-- {[id] = true}. Not the draft's own test (hospital_hand): every citizen is an orderly and has SUTURING and DRESSING_WOUNDS
-- (probed in three forts, 25 Nov), so nobody would be left to carry. At a labour more have, HANDS_FEW less the four loads in hand stay.
HANDS_FEW = 7
function HANDS.healers()
    local out, M = {}, try(reqscript, 'ai-military')
    local care = M and try(M.care_need)
    if care and (tonumber(care.waiting) or 0) == 0 then return out end
    local has = {}
    for _, u in ipairs(U.citizens(true)) do
        try(function()
            if not dfhack.units.isAdult(u) or u.military.squad_id ~= -1 then return end
            for _, l in ipairs(M and M.HOSPITAL_LABORS or {'DIAGNOSE', 'SURGERY', 'BONE_SETTING'}) do
                local id = df.unit_labor[l]
                if id and u.status.labors[id] then has[l] = has[l] or {}; table.insert(has[l], u.id) end
            end
        end)
        try(function()
            for _, o in ipairs(u.occupations) do
                local t = df.occupation_type[o.type]
                if t == 'DOCTOR' or t == 'DIAGNOSTICIAN' or t == 'SURGEON' or t == 'BONE_DOCTOR' then out[u.id] = true end
            end
        end)
    end
    for _, ids in pairs(has) do if #ids <= HANDS_FEW then for _, id in ipairs(ids) do out[id] = true end end end
    return out
end
function HANDS.free()
    local out, cells, heal = {}, HANDS.cells(), HANDS.healers()
    for _, u in ipairs(U.citizens(true)) do
        if try(function()
            return dfhack.units.isAdult(u) and u.mood == -1 and u.military.squad_id == -1 and u.status.labors[df.unit_labor.HAUL_FOOD]
                and dfhack.units.isJobAvailable(u) and u.counters.unconscious == 0 and not (u.health and u.health.flags.needs_healthcare)
                and u.counters2.thirst_timer < 20000 and u.counters2.hunger_timer < 40000 and u.counters2.sleepiness_timer < 50000
        end) == true and not heal[u.id] and not HANDS.no(u, cells) then table.insert(out, u) end
    end
    return out
end
-- kept to burrows: one of them must hold both ends
function HANDS.may(u, a, b)
    if #u.burrows == 0 then return true end
    for _, id in ipairs(u.burrows) do
        local w = df.burrow.find(id)
        if w and dfhack.burrows.isAssignedTile(w, xyz2pos(a.x, a.y, a.z)) and dfhack.burrows.isAssignedTile(w, xyz2pos(b.x, b.y, b.z)) then return true end
    end
    return false
end
function hand_out(rows, ways)
    local out, now, folk, n, tried = {}, U.abs_tick(), nil, 0, {}
    for _, r in ipairs(rows) do
        if n >= HANDS_CALL then break end
        local it = df.item.find(r.it)
        local ref = it and it.flags.in_job and dfhack.items.getSpecificRef(it, df.specific_ref_type.JOB)
        local j = ref and ref.data.job
        if j and j.id == r.id and not j.flags.suspend and not dfhack.job.getWorker(j) then
            folk = folk or HANDS.free()
            if #folk == 0 then break end
            local x, y, z = dfhack.items.getPosition(it)
            local g, best, far = x and group_of(x, y, z), nil, nil
            if g and g ~= 0 and g == group_of(j.pos.x, j.pos.y, j.pos.z) then
                for i, u in ipairs(folk) do
                    local t = TIRED[u.id]
                    if not (t and now >= t and now - t < HANDS_REST) and group_of(u.pos.x, u.pos.y, u.pos.z) == g
                            and try(HANDS.may, u, {x = x, y = y, z = z}, j.pos) == true then
                        local d = math.max(math.abs(u.pos.x - x), math.abs(u.pos.y - y)) + 5 * math.abs(u.pos.z - z)
                        if not far or d < far then best, far = i, d end
                    end
                end
            end
            local u = best and table.remove(folk, best)
            if u and dfhack.job.addWorker(j, u) then
                local way = HANDS.way(ways, tried)
                tried[way] = (tried[way] or 0) + 1
                local ok = pcall(HANDS.send, j, u, it, way)
                for _, k in ipairs(HANDS.WAYS) do                       -- (that way can't be set: the other. None: given as in 0.115, and told apart)
                    if not ok and k ~= way and pcall(HANDS.send, j, u, it, k) then way, ok = k, true end
                end
                out[r.id], n = {id = u.id, name = U.name_of(u, dfhack.df2utf), way = ok and way or 'bare'}, n + 1
            end
        end
    end
    return out
end
function tired(id) TIRED[id] = U.abs_tick() end

-- the units in a barrel (or thing by itself) of a pile, on the whole; a pile with one or two of them feeds nobody: 0
function FILL.each(o, kind, has)
    local n = 0
    for _, it in ipairs(dfhack.buildings.getStockpileContents(o)) do if units_of(it, kind) > 0 then n = n + 1 end end
    return n > 2 and has // n or 0
end

-- == When no ordered load comes: the players' way (0.115) ==
-- The pile takes from the fort's own that hold most of it, and lets barrels in: DF's haulers do the rest. The links of 0.110 to
-- 0.112 brought nothing in 27 days; the drink pile then allowed no barrel, and a pile with "max barrels" 0 is brought none, full
-- ones neither (dwarffortressbugtracker.com 0012750, note 42135); barrels go to the oldest pile that takes them unless it
-- gives to another, then to that one (0011862). Not both ways at once: empty barrels come with it, and links take every new brew.
function FILL.open(b, kind)
    local PL, rows = reqscript('ai-pile-links'), {}
    local own = PL.own_set()
    for _, o in ipairs(df.global.world.buildings.other.STOCKPILE) do
        local name = tostring(o.name or '')
        if o.id ~= b.id and o.settings.flags.food and not name:find('^AI refuge') and not name:find('^AI cell ') and PL.is_own(o, own) then
            local has = FILL.stock(o, kind)
            if has > 0 then table.insert(rows, {b = o, has = has, each = FILL.each(o, kind, has)}) end
        end
    end
    -- (0.116) by how full their barrels are, not by all they hold: DF takes any barrel of a linked pile, and in the seventh game the
    -- four that held most sent 4 to 17 drink at a time (22 tiles of such hold some 180 of the 208 wanted)
    table.sort(rows, function(p, q)
        if p.each ~= q.each then return p.each > q.each end
        if p.has ~= q.has then return p.has > q.has end
        return p.b.id < q.b.id
    end)
    local n = 0
    for i = 1, math.min(#rows, FILL_FEEDS) do if PL.link_piles(rows[i].b, b) then n = n + 1 end end
    -- (weak evidence: in the fourth game five barrels were let in for a while, and it was empty ones that came)
    if n > 0 then b.storage.max_barrels = (b.x2 - b.x1 + 1) * (b.y2 - b.y1 + 1) end
    return n
end
-- (0.115) May DF's haulers be let at it? Only while the fort keeps its share though every free tile here took one of its fullest
-- barrels: a link asks nobody how much is left, and DF books all the free tiles at once.
-- (0.116) Drink comes in barrels alone, and a pile takes no more of them than its max_barrels (FILL.cap): so many of its free tiles as
-- the fort can spare a barrel for, or false. (The hall of 33 tiles, not 22, lost its link in a fort with drink for 22.)
function FILL.leaves(all, tops, free, keep, heading, kind)
    local left, n = all - heading - keep * FILL.citizens(), 0
    if left < 0 then return false end
    while n < free and (tops[n + 1] or 0) <= left do n = n + 1; left = left - (tops[n] or 0) end
    return (n == free or n > 0 and kind == 'DRINK') and n or false
end
-- the drink's pile takes `n` barrels more than stand on it and are on their way by hand
function FILL.cap(b, kind, n, heading)
    if kind ~= 'DRINK' then return end
    local has = heading
    for _, it in ipairs(dfhack.buildings.getStockpileContents(b)) do
        if units_of(it, kind) > 0 or df.item_type[it:getType()] == 'BARREL' then has = has + 1 end
    end
    local want = math.min(has + n, (b.x2 - b.x1 + 1) * (b.y2 - b.y1 + 1))
    if b.storage.max_barrels ~= want then b.storage.max_barrels = want end
end
function FILL.shut(b, kind)
    reqscript('ai-pile-links').unlink_pile(b)
    try(function() reqscript('ai-refuge-alarm').forget(b) end)         -- (0.116: put away for an alarm: not to come back)
    FILL.barrels(b, kind)
end
-- (0.116) booked as linked, and no link is left (its feeders gone, or not put back after an alarm): by hand again, not in two weeks
function FILL.unfed(b, RA)
    return RA ~= nil and RA.may_link() == true and try(function() return #b.links.take_from_pile end) == 0
end
function FILL.first(jobs, class) return reqscript('ai-feat-donow').want(class or 'refuge', jobs) end
-- half the tiles of the meals' pile may hold an empty barrel the game sends for: the meals go into it. (0.113) None in the
-- drink's: drink comes in its own barrel, and in the fourth game (0.112, 25 Dec) five of its eleven tiles were taken by what
-- was no drink: six barrels, 141 of the 208 wanted, was all it ever held
function FILL.barrels(b, kind)
    local want = kind == 'DRINK' and 0 or ((b.x2 - b.x1 + 1) * (b.y2 - b.y1 + 1)) // 2
    if b.storage.max_barrels ~= want then b.storage.max_barrels = want end
end
function FILL.stock(b, kind) return reqscript('ai-defence-works').GAME.stock(b, kind) end

-- (0.116) what stands on a pile with no free tile: barrels of the kind (and what the emptiest holds), empty ones, other things
function FILL.on_it(b, kind)
    local n, least, empty, other = 0, nil, 0, 0
    for _, it in ipairs(dfhack.buildings.getStockpileContents(b)) do
        local u = units_of(it, kind)
        if u > 0 then n, least = n + 1, math.min(least or u, u)
        elseif df.item_type[it:getType()] == 'BARREL' and #dfhack.items.getContainedItems(it) == 0 then empty = empty + 1
        else other = other + 1 end
    end
    return ('%d with %s (the least %d), %d empty barrel(s), %d other'):format(n, kind == 'DRINK' and 'drink' or 'meals', least or 0, empty, other)
end

local WORD = {drink = 'drink', meals = 'meals'}
--   (0.115) each pile's record: linked = the tick it was linked (until it is full, or FILL_REST later), feeds = to how many
function fill(w, rows, dry, class)
    local out, now, home = {made = 0, heading = 0, taken = 0, lacks = false}, U.abs_tick(), home_group()
    local said, first = {}, {}
    local RA = try(reqscript, 'ai-refuge-alarm')                        -- (0.116) under the alarm nothing is ordered nor linked
    local up = RA ~= nil and RA.alarm() == true
    w.fill = type(w.fill) == 'table' and w.fill or {}
    for _, r in ipairs(rows) do
        local b, have = r.b, FILL.stock(r.b, r.kind)
        local rec = type(w.fill[r.n]) == 'table' and w.fill[r.n] or {ordered = 0, had = have}
        w.fill[r.n] = rec
        if have ~= rec.had then rec.ordered, rec.had, rec.gave = 0, have, rec.linked and rec.gave or nil end        -- (it moves: counted anew)
        if RA and not dry and not r.bare then rec.ordered = math.max(0, rec.ordered - RA.called_off(b)) end
        if rec.linked and not dry and (have >= r.want or now < rec.linked or now - rec.linked >= FILL_REST or FILL.unfed(b, RA)) then
            if pcall(FILL.shut, b, r.kind) then rec.linked, rec.gave, rec.ordered = nil, nil, 0 end
        end
        if have < r.want then
            out.lacks = true
            local function no(why) table.insert(said, ('%s %d of %d: %s'):format(WORD[r.n] or r.n, have, r.want, why)) end
            if not dry and not r.bare and not rec.linked then pcall(FILL.barrels, b, r.kind) end
            local g = group_of(b.x1, b.y1, b.z)
            local h = FILL.heading(b, r.kind)
            out.heading, out.taken = out.heading + h.n, out.taken + h.taken
            for _, j in ipairs(h.jobs) do table.insert(first, j) end
            local free = FILL.free(b, h.tiles)
            if not rec.hands then rec.gave, rec.ordered = nil, 0 end        -- (given up by 0.114, when nobody was given a load)
            -- (0.116: the meals of the seventh game: twelve in vain, no link either, one barrel holds 59: nine days without any way at all)
            if rec.gave and not rec.linked and (now < rec.gave or now - rec.gave >= FILL_AGAIN) then rec.gave, rec.ordered = nil, 0 end
            local keep = r.keep or FILL_KEEP
            if rec.linked and not dry then                              -- (0.115: the fort drank its own meanwhile: loads by hand again)
                local _, all, _, tops = FILL.sources(r.kind, home)
                local n = FILL.leaves(all, tops, #free, keep, h.lie, r.kind)
                if not n then
                    if pcall(FILL.shut, b, r.kind) then rec.linked, rec.gave, rec.ordered = nil, nil, 0 end
                elseif not up and (not RA or RA.may_link()) then pcall(FILL.cap, b, r.kind, n, h.n) end      -- (an alarm keeps it at 0)
            end
            if not dry and not rec.gave and not (up and not r.bare) and h.n == 0 and rec.ordered >= FILL_TRUST then rec.gave, rec.vain = now, rec.ordered end    -- (none on its way any more)
            if home and g and g ~= home then no('nobody can walk to its pile (a bridge, a door or the rock between)')
            elseif up and not r.bare then no('the alarm is up: nobody is sent for it')
            elseif rec.gave then
                if not rec.linked and not dry and not r.bare and (not RA or RA.may_link()) then       -- (looked at again each time: enough may lie there later)
                    local _, all, _, tops = FILL.sources(r.kind, home)
                    local ok, n, room = true, 0, FILL.leaves(all, tops, #free, keep, h.lie, r.kind)
                    if room and room >= math.min(#free, FILL_LOADS) then ok, n = pcall(FILL.open, b, r.kind) end
                    if ok and n > 0 then
                        rec.linked, rec.feeds = now, n
                        if not pcall(FILL.cap, b, r.kind, room, h.n) then pcall(FILL.shut, b, r.kind); rec.linked = nil end
                    end
                end
                no(('%d loads were ordered and none came: the game dropped them%s'):format(rec.vain or rec.ordered,
                    rec.linked and ('; linked to %d of the fort\'s piles instead, for the game\'s own haulers: %d on their way, %d in hand'):format(rec.feeds or 0, h.n, h.taken) or ''))
            elseif #free == 0 and h.n == 0 then no('its pile is full of other things or empty barrels: ' .. tostring(try(FILL.on_it, b, r.kind)))
            else
                local src, all, left = FILL.sources(r.kind, home)
                local spare = all - h.lie - keep * FILL.citizens()       -- (0.115: what is booked lies there until it is picked up, and is counted in `all`)
                local lack, made, bad = r.want - have - h.units, 0, nil
                if #src == 0 and h.n == 0 then
                    no(all == 0 and 'the fort\'s own piles hold none'
                        or (left.away or 0) > (left.taken or 0) and 'what the fort has stands where nobody can walk' or 'all the fort has is taken by other work or forbidden')
                elseif spare <= 0 and h.n == 0 then no(('the fort has only %d, %d a head stay with it'):format(all, keep))
                else
                    for _, s in ipairs(src) do
                        if made + h.n >= FILL_LOADS or made >= #free or lack <= 0 then break end
                        if s.units <= spare then
                            local j, why = true, nil
                            if not dry then j, why = FILL.order(s.it, free[made + 1]) end
                            if not j then bad = why break end
                            if not dry then
                                table.insert(first, j)
                                try(function() reqscript('ai-store-watch').ordered(b, s.it, j, r.kind, s.units) end)   -- (0.114) followed till it comes
                            end
                            made, lack, spare = made + 1, lack - s.units, spare - s.units
                        end
                    end
                    out.made, rec.ordered = out.made + made, rec.ordered + (dry and 0 or made)
                    if made > 0 and not dry then rec.hands = true end
                    if made + h.n > 0 then no(('%d load(s) on their way, %d in hand'):format(made + h.n, h.taken))
                    else no(bad or 'every load there is would leave the fort short') end
                end
            end
        end
    end
    if #first > 0 and not dry then local r = try(FILL.first, first, class); out.first = r and r.first or nil end
    out.why = #said > 0 and table.concat(said, '; ') or nil
    w.fill.why = out.why
    return out
end
