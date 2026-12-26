--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-dig_crew (0.110 1.9, brain/features/f_dig_crew.py): 2 to 6 miners with no other work.
--
-- 0.109's kept miners (ai-werecells miners_on) had their other labours switched off one by one, and DF gives
-- them back at every new reckoning from the work details, which seven of our own rules ask for the whole
-- fort: run200, both of the kept at HarvestPlants on the 22nd and the 31st day of a store of 24 tiles in reach.
-- Now the details themselves say it: one of the crew stands on no list but the miners', and is marked "only
-- assigned work". The lists he was on are kept in the save and given back.
--
--   the record     ai-werecells' MINERS_KEY (ids: ai-labor keeps those off other work already), with
--                  crew = {size, since, lists = {[id] = {list keys}}}; miners_on, miners_back and miners_free come here;
--                  back = {[id] = {lists, own, tries}}: let go on record, and still to be given his work back
--   section dig_crew   {size, n (who may mine), members = {{id, name, job, pick}}, waiting, reach, given, leaked, smooth, looks = {all, dig, idle, need, other}}
--                  waiting: dig jobs nobody holds; reach: of them in reach of the crew; given: jobs handed over;
--                  leaked: times a member had other work again; smooth: open smoothing and engraving jobs;
--                  barred: true while nobody can be made a miner (no miners' work detail in use);
--                  others: (0.117) {{job, n}} the five commonest jobs of a member that were no digging and no need
--                  looks: what the crew did at the looks of the last LOOKS_KEEP while there was digging to do
--                  (0.118) mend = unit id: one of the very unhappy takes the place of the last who is not (brain/planner_minds_pick.py says
--                  why digging mends); mend_end = unit id: he goes back to his own work. Record: crew.mend = {[id] = {at, was}}; section
--                  mend = {{id, name, days, was, stress, cat}}, mended = the last MENDED_KEEP that ended, each with why
--                  harvest: (0.118) {on, set, seen, his}: see "the harvest" below
--   action dig_crew    {size, harvest, dry_run}: 0 lets them all go; harvest: true or false, kept with the crew
-- `ensure` looks after them every DOG_FRAMES: who is hurt, drafted or the last brewer is replaced; one who
-- stands idle beside waiting digging is given the nearest job of the highest priority. DF's own board of
-- applications holds 2,000 (df-structures, job_application_binary_heapst): with 2,650 to 4,300 smoothing
-- jobs open a dig may never be offered. That this was the cause is inferred, not seen.

local U = reqscript('ai-util')
KEY = 'ai-overseer/vault-miners'
SIZE_MAX = 6
MENDED_KEEP = 8
MEND_REST = 84 * 1200
MEND_FROM, MEND_TILL = 1, 3          -- taken when very unhappy or worse; mended when no longer unhappy
LOOKS_KEEP = 40
GIVE_MAX = 3                       -- jobs handed over at one look
TRY_MAX = 8                        -- ...and tried
REST_TICKS = 600                   -- a job handed over, or refused, is not tried again sooner (longer each time)
BACK_TRIES = 20
BARRED_TICKS = 1200                -- no miner could be made of the one taken: nobody sought for so long, twice as long each time
BARRED_MOST = 28 * 1200
NEEDS = {Sleep = true, Rest = true, Eat = true, DrinkItem = true, Drink = true, FillWaterskin = true, SeekInfant = true}
READY = {PickupEquipment = true}   -- fetching the pick: on the way to the digging
DIGS = {Dig = true, DigChannel = true, CarveUpwardStaircase = true, CarveDownwardStaircase = true,
        CarveUpDownStaircase = true, CarveRamp = true, RemoveStairs = true}
-- (0.110 r3: and the forge's trades, as the halls' crew: the last smith makes the picks)
VITAL = {'PLANT', 'BREWER', 'COOK', 'SMELT', 'FORGE_WEAPON', 'FORGE_ARMOR', 'FORGE_FURNITURE', 'METAL_CRAFT'}

S = S or {looks = {}, given = 0, leaked = 0}
S.tried = S.tried or {}            -- job id -> {n, till}

local function reject(why) return {ok = false, rejected = true, error = why} end
local function W() return reqscript('ai-werecells') end

-- --- what is asked of the game (tests replace these) ---------------------------------
GAME = GAME or {}
GAME.tick = function() return U.abs_tick() end
GAME.halted = function()                      -- (0.114) the overseer away for days too: nobody would ever call them back
    local S = reqscript('ai-status')
    return S.is_halted() == true or S.gone ~= nil and S.gone() == true
end
GAME.alarm = function() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end
GAME.citizens = function() return U.citizens(false, true) end
GAME.unit = function(id) return df.unit.find(id) end
GAME.details = function() return df.global.plotinfo.labor_info.work_details end
GAME.recompute = function(u) dfhack.units.setAutomaticProfessions(u) end
GAME.group = function(x, y, z) return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) or 0 end
GAME.stair = function(x, y, z)       -- the stair there: its shape, false for none, nil: not known
    local tt = dfhack.maps.getTileType(xyz2pos(x, y, z))
    local shape = tt and df.tiletype_shape[df.tiletype.attrs[tt].shape]
    if not shape then return nil end
    return shape:find('^STAIR') and shape or false      -- (0.118: a plain floor came back as `not known`, and let the crew through)
end
GAME.pos = function(u) return dfhack.units.getPosition(u) end
GAME.give = function(j, u) return dfhack.job.addWorker(j, u) end
GAME.worker = function(j) return dfhack.job.getWorker(j) end
-- the dig jobs nobody holds {{job, x, y, z, kind, pri}}, and how many smoothing jobs stand open
local KIND = {}                    -- a job type's number -> 'smooth', the name of a dig, or false (thousands of jobs, few types)
local function class_of(jt)
    local k = KIND[jt]
    if k == nil then
        local name = df.job_type[jt]
        k = name and (DIGS[name] and name or (name:find('^Smooth') or name:find('^Detail')) and 'smooth' or name == 'HarvestPlants' and 'harvest') or false
        KIND[jt] = k
    end
    return k
end
GAME.jobs = function()
    local out, smooth, link, ripe = {}, 0, df.global.world.jobs.list.next, 0
    while link do
        local j = link.item
        link = link.next
        local kind = j and class_of(j.job_type)
        if kind == 'smooth' then smooth = smooth + 1
        elseif kind == 'harvest' then
            local ok, w = pcall(GAME.worker, j)
            if ok and not w then ripe = ripe + 1 end
        elseif kind and not j.flags.suspend then
            local ok, w = pcall(GAME.worker, j)
            if ok and not w then table.insert(out, {job = j, x = j.pos.x, y = j.pos.y, z = j.pos.z, kind = kind}) end
        end
    end
    return out, smooth, ripe
end
GAME.priority = function(x, y, z)
    local n = 4
    pcall(function()
        for _, ev in ipairs(dfhack.maps.getTileBlock(x, y, z).block_events) do
            if df.block_square_event_designation_priorityst:is_instance(ev) then
                local p = ev.priority[x % 16][y % 16]
                if p and p > 0 then n = p // 1000 end
            end
        end
    end)
    return n
end
GAME.pick = function(u)
    for _, it in ipairs(u.inventory) do
        local ok, s = pcall(function() return it.item.subtype.skill_melee end)
        if ok and s ~= nil and s == df.job_skill.MINING then return true end
    end
    return false
end

-- --- the record ------------------------------------------------------------------------
function record()
    local r = U.site_get(KEY, {})
    r = type(r) == 'table' and r or {}
    r.ids = r.ids or {}
    return r
end

function is_on(r) r = r or record(); return type(r.crew) == 'table' and (tonumber(r.crew.size) or 0) > 0 end

-- of the crew now? (the draft: never one of them)
function is_member(id)
    local ok, yes = pcall(function()
        local r = record()
        if not is_on(r) then return false end
        for _, x in ipairs(r.ids) do if x == id then return true end end
        return false
    end)
    return ok and yes == true
end

local function holds(u, name)
    local l = df.unit_labor[name]
    local ok, on = pcall(function() return l ~= nil and u.status.labors[l] == true end)
    return ok and on == true
end

-- (0.115) {id = true}: those the digging hangs on, the crew and a fort's only miner. No office and no squad for them
-- while others can (ai-nobles, ai-military-draft): the first new fort's one miner was its bookkeeper from the second
-- day, its militia commander from the eighth, and led its squad from day 115 (25 Dec, `found`)
-- u: only whether he is one (no miner outside the squads is a fort's only one: nobody else is looked at for him)
function diggers(u)
    local out, one, n = {}, nil, 0
    pcall(function()
        local r = record()
        if is_on(r) then for _, id in ipairs(r.ids) do out[id] = true end end
        if u and (out[u.id] or u.military.squad_id ~= -1 or not holds(u, 'MINE')) then return end
        for _, u in ipairs(GAME.citizens()) do
            if u.military.squad_id == -1 and holds(u, 'MINE') then one, n = u.id, n + 1 end
            if n > 1 then break end
        end
        if n == 1 then out[one] = true end
    end)
    return out
end

-- fit to dig: ai-werecells' own test of a miner, the labour aside
local function fit(u)
    local ok, yes = pcall(function()
        return u.mood == -1 and u.military.squad_id == -1 and dfhack.units.isAdult(u) and not dfhack.units.isDead(u)
            and not u.flags1.caged and not u.flags1.chained and not reqscript('ai-threats').were_cursed(u)
            and not (u.health and u.health.flags.needs_healthcare)
    end)
    return ok and yes == true
end

-- (0.118) his stress and its class (0 miserable .. 6)
local function mind(u)
    local okc, cat = pcall(dfhack.units.getStressCategory, u)
    local oks, s = pcall(function() return u.status.current_soul.personality.stress end)
    return okc and type(cat) == 'number' and cat or nil, oks and type(s) == 'number' and s or nil
end

function mending(r, id) return type(r.crew) == 'table' and type(r.crew.mend) == 'table' and r.crew.mend[tostring(id)] or nil end

-- does he mend in the crew now? (ai-society-burrows: never into the recreation burrow)
function is_mender(id)
    local ok, yes = pcall(function() return mending(record(), id) ~= nil end)
    return ok and yes == true
end

local function mend_over(r, id, why)
    local e = mending(r, id)
    if not e then return end
    r.crew.mend[tostring(id)] = nil
    if next(r.crew.mend) == nil then r.crew.mend = nil end
    local u, cat, s = GAME.unit(id), nil, nil
    if u then cat, s = mind(u) end
    r.crew.mended = r.crew.mended or {}
    table.insert(r.crew.mended, {id = id, name = u and U.name_of_raw(u, dfhack.df2utf) or nil, why = why, at = GAME.tick(),
                                 days = (GAME.tick() - (tonumber(e.at) or 0)) // 1200, was = e.was, stress = s, cat = cat})
    while #r.crew.mended > MENDED_KEEP do table.remove(r.crew.mended, 1) end
end

local function key_of(d) return tostring(d.icon) .. '|' .. tostring(d.name) end
local function on_list(d, id)
    for i = 0, #d.assigned_units - 1 do if d.assigned_units[i] == id then return i end end
    return nil
end
local function list_add(d, id)
    if on_list(d, id) then return end
    local at = #d.assigned_units
    for i = 0, #d.assigned_units - 1 do if d.assigned_units[i] > id then at = i break end end   -- (DF finds them by binary search)
    d.assigned_units:insert(at, id)
end

-- is he the last who can do one of `names` (those he did before)?
local function last_hand(u, names, all)
    for _, name in ipairs(names) do
        local other = false
        for _, o in ipairs(all) do if o.id ~= u.id and fit(o) and holds(o, name) then other = true break end end
        if not other then return true end
    end
    return false
end

-- his labours but the digging and the sick off; how many were on
local function only_mine(u)
    local off = {}
    for l, has in ipairs(u.status.labors) do
        local name = type(l) == 'string' and l or df.unit_labor[l]
        if has and name and not W().MINER_KEEPS[name] then table.insert(off, l) end
    end
    for _, l in ipairs(off) do u.status.labors[l] = false end
    return #off
end

local function selected(d)
    local mode = df.work_detail_mode[d.flags.mode]
    return mode ~= 'EverybodyDoesThis' and mode ~= 'NobodyDoesThis'
end

-- is any miners' work detail in use? (the player may have switched it off: his word)
function some_mine()
    for _, d in ipairs(GAME.details()) do
        if d.allowed_labors[df.unit_labor.MINE] and df.work_detail_mode[d.flags.mode] ~= 'NobodyDoesThis' then return true end
    end
    return false
end

local function mine_key(lists, d)
    lists.mine = lists.mine or {}
    local k = key_of(d)
    for _, x in ipairs(lists.mine) do if x == k then return end end
    table.insert(lists.mine, k)
end

-- He stands on the miners' list alone, marked, with no other labour. lists: where he stood before (added to).
-- true when something had to be put right; and whether he may mine now
local function hold(u, lists)
    local changed = false
    for _, d in ipairs(GAME.details()) do
        if d.allowed_labors[df.unit_labor.MINE] then
            if selected(d) and not on_list(d, u.id) then
                list_add(d, u.id)
                mine_key(lists, d)                  -- (off this one again when he is let go; one he was on before stays his)
                changed = true
            end
        elseif on_list(d, u.id) then
            d.assigned_units:erase(on_list(d, u.id))
            local k = key_of(d)
            local seen = false
            for _, x in ipairs(lists) do if x == k then seen = true end end
            if not seen then table.insert(lists, k) end
            changed = true
        end
    end
    if not u.flags4.only_do_assigned_jobs then u.flags4.only_do_assigned_jobs, changed = true, true end
    if changed or not holds(u, 'MINE') then pcall(GAME.recompute, u) end
    -- everybody mines, but one marked "only assigned work" is not everybody: given to him alone
    if not holds(u, 'MINE') and some_mine() then
        pcall(function() u.status.labors[df.unit_labor.MINE] = true end)
    end
    return only_mine(u) > 0 or changed, holds(u, 'MINE')
end

local function release(u, lists, own)
    lists = lists or {}
    for _, d in ipairs(GAME.details()) do
        local k = key_of(d)
        for _, x in ipairs(lists) do if x == k then list_add(d, u.id) end end
        for _, x in ipairs(lists.mine or {}) do
            if x == k and on_list(d, u.id) then d.assigned_units:erase(on_list(d, u.id)) end
        end
    end
    u.flags4.only_do_assigned_jobs = false
    pcall(GAME.recompute, u)
    for _, name in ipairs(own or {}) do pcall(function() u.status.labors[df.unit_labor[name]] = true end) end
end

-- JSON keeps no table that is both a list and a map: {list keys} and `mine` (the miners' lists he was put on) apart
local function lists_out(l) return {keys = {table.unpack(l)}, mine = l.mine} end
local function lists_in(l)
    local out = {}
    for _, k in ipairs(type(l) == 'table' and l.keys or {}) do table.insert(out, k) end
    if type(l) == 'table' and type(l.mine) == 'table' then
        out.mine = {}
        for _, k in ipairs(l.mine) do table.insert(out.mine, k) end
    end
    return out
end

-- Off the crew on record, his work still owed to him (pay_back gives it)
local function let_go(r, id)
    local k = tostring(id)
    mend_over(r, id, 'out of the crew')
    r.back = r.back or {}
    r.back[k] = {lists = r.crew.lists[k], own = (r.own or {})[k], tries = 0}
    r.crew.lists[k] = nil
    for _, t in ipairs({'at', 'had', 'own'}) do if r[t] then r[t][k] = nil end end
end

-- What is owed given back: the record is saved before (a crash or a save that fails leaves nobody marked for
-- good, nor taken again) and after. How many had it.
local function pay_back(r)
    if type(r.back) ~= 'table' or next(r.back) == nil then return 0 end
    local n = 0
    for k, b in pairs(r.back) do
        local u = GAME.unit(math.tointeger(tonumber(k)))
        local ok = u == nil or pcall(release, u, lists_in(b.lists), b.own)
        b.tries = (tonumber(b.tries) or 0) + 1
        if ok then n = n + 1 end
        if ok or b.tries >= BACK_TRIES then r.back[k] = nil end
    end
    if next(r.back) == nil then r.back = nil end
    U.site_put(KEY, r)
    return n
end

local function level_of(u, sk)
    local ok, n = pcall(dfhack.units.getNominalSkill, u, sk, true)
    return ok and tonumber(n) or 0
end

local function worth(u)
    local n = (holds(u, 'MINE') and 100 or 0) + 4 * level_of(u, df.job_skill.MINING)
    local okp, p = pcall(GAME.pick, u)
    if okp and p then n = n + 30 end
    local okn, posts = pcall(function() return #dfhack.units.getNoblePositions(u) end)
    if okn and posts > 0 then n = n - 60 end
    for _, l in ipairs({'DIAGNOSE', 'SURGERY'}) do
        if level_of(u, df.job_skill[l]) > 0 then n = n - 40 end        -- (the hospital's hands)
    end
    return n
end

-- the crew brought to its size and to its work: how many stand in it.
-- (0.118) first: this one before all others, in the place of the last who does not mend here
function refresh(first)
    local r = record()
    if not is_on(r) then return 0 end
    local now, all = GAME.tick(), GAME.citizens()
    pay_back(r)
    if r.hold and now < r.hold then return 0 end
    r.hold = nil
    r.at, r.had, r.own, r.rest = r.at or {}, r.had or {}, r.own or {}, r.rest or {}
    r.crew.lists = r.crew.lists or {}
    local okm, mining = pcall(some_mine)
    mining = not okm or mining                            -- (unread: as it was)
    if not mining then S.barred, S.bars = now, 0          -- (switched off by the player: nobody is tried, till it is on again)
    elseif S.barred and (S.bars == 0 or now < S.barred or now - S.barred >= math.min(BARRED_MOST, BARRED_TICKS * 2 ^ ((S.bars or 1) - 1))) then
        S.barred = nil
    end
    local keep, gone, inn, most, well = {}, {}, {}, r.crew.size, {}
    for _, id in ipairs(r.ids) do
        local u = mending(r, id) and GAME.unit(id)
        if u and (mind(u) or 0) >= MEND_TILL then mend_over(r, id, 'better'); well[id] = true end      -- (home; a miner by trade is taken again)
        if id == first then first = nil end
    end
    if first and mining and not S.barred then most = most - 1 end
    local order = {}                                      -- (who mends here stays when the crew grows smaller)
    for _, id in ipairs(r.ids) do if mending(r, id) then table.insert(order, id) end end
    for _, id in ipairs(r.ids) do if not mending(r, id) then table.insert(order, id) end end
    for _, id in ipairs(order) do
        local u = GAME.unit(id)
        if u and mining and not well[id] and fit(u) and #keep < most and not last_hand(u, r.had[tostring(id)] or {}, all) then
            table.insert(keep, id)
            inn[id] = u
        else table.insert(gone, id) end
    end
    local fresh = {}
    if #keep < r.crew.size and not S.barred then
        local rec = {}
        pcall(function() rec = reqscript('ai-labor').rec_member_ids() end)
        for _, e in ipairs(r.crew.mended or {}) do        -- (0.118) digging did not help him: not at once again
            if e.why == 'no help' and now >= e.at and now - e.at < MEND_REST then rec[e.id] = true end
        end
        for _, u in ipairs(all) do
            -- (somebody's own mark, a dwarf on lighter days or a specialist, is not ours to take)
            if not inn[u.id] and not (r.back or {})[tostring(u.id)] and fit(u) and not rec[u.id] and not u.flags4.only_do_assigned_jobs then
                local had = {}
                for _, name in ipairs(VITAL) do if holds(u, name) then table.insert(had, name) end end
                if u.id == first or not last_hand(u, had, all) then table.insert(fresh, {u = u, had = had, w = u.id == first and math.huge or worth(u)}) end
            end
        end
        table.sort(fresh, function(a, b) if a.w ~= b.w then return a.w > b.w end return a.u.id < b.u.id end)
    end
    for _, id in ipairs(gone) do let_go(r, id) end
    r.ids = keep
    if #gone > 0 then
        if U.site_put(KEY, r) ~= true then return able(record()) end     -- (as it was: tried again at the next look)
        pay_back(r)
    end
    -- (on record first, then marked: a crash between leaves nobody marked for good)
    for _, f in ipairs(fresh) do
        local k = tostring(f.u.id)
        if #r.ids >= r.crew.size then break end
        if not last_hand(f.u, f.had, all) then            -- (one taken a moment ago may have been the other)
            r.at[k], r.had[k], r.own[k] = now, f.had, U.own_labors(f.u, GAME.details())
            local lists = {}
            for _, d in ipairs(GAME.details()) do
                local on = on_list(d, f.u.id)
                if d.allowed_labors[df.unit_labor.MINE] then
                    if not on and selected(d) then mine_key(lists, d) end       -- (on record before `hold` puts him there)
                elseif on then table.insert(lists, key_of(d)) end
            end
            r.crew.lists[k] = lists_out(lists)
            table.insert(r.ids, f.u.id)
            if U.site_put(KEY, r) ~= true then
                table.remove(r.ids)
                r.crew.lists[k] = nil
                return able(r)
            end
            local okh, _, mines = pcall(hold, f.u, lists)
            if not okh or not mines then                 -- he cannot be made a miner: his own work back at once
                table.remove(r.ids)
                let_go(r, f.u.id)
                U.site_put(KEY, r)
                pay_back(r)
                S.barred, S.bars = now, (S.bars or 0) + 1
                break
            end
            S.bars = 0
        end
    end
    local dirty = false
    for _, id in ipairs(keep) do
        local k = tostring(id)
        local lists = lists_in(r.crew.lists[k])
        local n, m = #lists, #(lists.mine or {})
        local ok, off = pcall(hold, inn[id], lists)
        if ok and off then S.leaked, S.leak_at = S.leaked + 1, now end
        if #lists ~= n or #(lists.mine or {}) ~= m then r.crew.lists[k], dirty = lists_out(lists), true end
    end
    if dirty then U.site_put(KEY, r) end
    return able(r)
end

-- how many of the crew may mine
function able(r)
    local n = 0
    for _, id in ipairs(r.ids or {}) do
        local u = GAME.unit(id)
        if u and holds(u, 'MINE') then n = n + 1 end
    end
    return n
end

-- everybody back to his own work; hold: nobody taken again before that tick; over: the crew itself is ended.
-- How many, and false when it could not be saved: then nothing has changed
function let_all_go(hold_till, over)
    local r = record()
    if type(r.crew) ~= 'table' then return 0, true end
    r.crew.lists = r.crew.lists or {}
    local n = #r.ids
    for _, id in ipairs(r.ids) do let_go(r, id) end
    r.ids = {}
    r.hold = hold_till
    if over then r.crew = nil end
    if U.site_put(KEY, r) ~= true then return 0, false end
    pay_back(r)
    return n, true
end

-- --- at work ------------------------------------------------------------------------------

-- can somebody of walk group g get at this dig?
function in_reach(j, g)
    if g == 0 then return false end
    for dy = -1, 1 do
        for dx = -1, 1 do
            if GAME.group(j.x + dx, j.y + dy, j.z) == g then return true end
        end
    end
    -- a stair is cut from the one right over or under it too, never through a floor (0.111: B's Deep Tombs, an up stair
    -- under a plain floor, looked in reach for ever)
    if j.kind:find('Stair', 1, true) == nil then return false end
    local function through(z, a)
        if GAME.group(j.x, j.y, z) ~= g then return false end
        local ok, shape = pcall(GAME.stair, j.x, j.y, z)
        return not ok or shape == nil or shape == a or shape == 'STAIR_UPDOWN'
    end
    return through(j.z + 1, 'STAIR_DOWN') or through(j.z - 1, 'STAIR_UP')
end

-- (0.110 3.5) a big work's tiles before a level's, those of one that stands still before all
local WORKS
local function rank(j)
    local n = GAME.priority(j.x, j.y, j.z)
    local ok, w = pcall(function() WORKS = WORKS or reqscript('ai-feat-works_finish') return WORKS.rank(j.x, j.y, j.z) end)
    return ok and w and math.min(n, w) or n
end

-- --- the harvest (0.118) --------------------------------------------------------------------
--
-- DF's standing order "everybody harvests" sends every dwarf to the ripe fields, labour or no labour (the wiki's Grower;
-- standing_orders_farmer_harvest, DF's own name standingorder_allharvest). Fort B's diggers, 26 Dec: at other work in a
-- third of the looks, 8 of the 14 seen by name at HarvestPlants or putting the plant into its barrel, no labour leaked.
-- So: a member seen at it with the farming off and the order on (which also proves what the number means) and nearly
-- everybody else a farmer: the order goes to "only farmers", kept on record. Back when the crew goes home, when the farmers
-- are few, when HARVEST_MANY plants wait (then for HARVEST_REST at least), at a halt. Set back by you: yours, not touched again.
HARVEST_MANY = 30
HARVEST_REST = 28 * 1200
GAME.harvest = function() return df.global.standing_orders_farmer_harvest end
GAME.harvest_set = function(n) df.global.standing_orders_farmer_harvest = n end

local function farmers()
    local n, all = 0, 0
    for _, u in ipairs(GAME.citizens()) do
        if u.military.squad_id == -1 and dfhack.units.isAdult(u) then
            all = all + 1
            if holds(u, 'PLANT') then n = n + 1 end
        end
    end
    return n, all
end

local function harvest_back(r)               -- true: the record changed
    local h = r.harvest
    if type(h) ~= 'table' or not h.set then return false end
    pcall(function() if GAME.harvest() == 0 then GAME.harvest_set(1) end end)
    h.set = nil
    return true
end

function harvest_look(r, seen)               -- seen: a member with the farming off is at a harvest now
    local h = type(r.harvest) == 'table' and r.harvest or {}
    r.harvest = h
    local now, v = GAME.tick(), GAME.harvest()
    if h.set and v ~= 0 then h.set, h.his = nil, true U.site_put(KEY, r) return end      -- (you set it back)
    if h.his or not (h.set or seen) then return end
    local n, all = farmers()
    local want = r.crew.harvest == true and (S.ripe or 0) < HARVEST_MANY and n >= 3 and 3 * n >= (h.set and 1 or 2) * all
    if h.set and not want then
        harvest_back(r)
        h.rest = now + HARVEST_REST
        U.site_put(KEY, r)
    elseif not h.set and want and v == 1 and not (h.rest and now < h.rest and h.rest - now <= HARVEST_REST) then
        h.set, h.rest = true, nil
        if U.site_put(KEY, r) == true then GAME.harvest_set(0) else h.set = nil end      -- (on record first)
    end
end

local function what_now(u)
    local j = u.job.current_job
    if not j then return 'none' end
    return tostring(df.job_type[j.job_type])
end

JOBS_EVERY = 1200                 -- the whole job list walked this often while nobody of the crew stands idle

-- One look: what each does, and the idle given the digging that waits
function look()
    local r = record()
    if not is_on(r) or #r.ids == 0 then return end
    -- (2.7) the list only when somebody could be given a job, else once a game day for the counts
    local t, idle, halted = GAME.tick(), false, GAME.halted()
    local oka, alarm = pcall(GAME.alarm)
    alarm = not oka or alarm
    for _, id in ipairs(r.ids) do
        local u = GAME.unit(id)
        if u and not idle and not halted and not alarm and not u.job.current_job then
            local okp, pick = pcall(GAME.pick, u)      -- (none to dig with: nothing could be given to him)
            idle = okp and pick == true
        end
    end
    local walk = idle or S.waiting == nil or not S.walked or t < S.walked or t - S.walked >= JOBS_EVERY
    local jobs, smooth = {}, S.smooth
    if walk then jobs, smooth, S.ripe = GAME.jobs(); S.walked = t end
    local by_group = {}                          -- (one test a walk group, not a member)
    local function reached(i, j, g)
        local m = by_group[g] or {}
        by_group[g] = m
        if m[i] == nil then m[i] = in_reach(j, g) end
        return m[i]
    end
    local seen, given, reach = {all = 0, dig = 0, idle = 0, need = 0, other = 0}, 0, {}
    local jobs_seen, fields = {}, false
    local digging, tries, now = #jobs > 0 or (not walk and S.waiting > 0), 0, GAME.tick()
    for k, t in pairs(S.tried) do if now >= t.till + 7 * 1200 or now < t.till - 7 * 1200 then S.tried[k] = nil end end
    local function rests(j)
        local t = S.tried[tostring(j.job.id)]
        return t ~= nil and now < t.till
    end
    local function tried(j)          -- (handed over and waiting again, or refused: the next one's turn)
        local k = tostring(j.job.id)
        local t = S.tried[k] or {n = 0}
        S.tried[k], t.n = t, t.n + 1
        t.till = now + REST_TICKS * math.min(t.n, 6)
    end
    for _, id in ipairs(r.ids) do
        local u = GAME.unit(id)
        if u then
            local what = what_now(u)
            local class = (DIGS[what] or READY[what]) and 'dig' or NEEDS[what] and 'need' or what == 'none' and 'idle' or 'other'
            if class == 'dig' then digging = true end
            if class == 'idle' then
                local okb, busy = pcall(function() return #u.social_activities > 0 end)
                if okb and busy then class = 'need' end                       -- (praying, at the tavern: his own time)
            end
            seen.all, seen[class] = seen.all + 1, seen[class] + 1
            if class == 'other' then table.insert(jobs_seen, what) end
            -- (not a job from before he joined, nor one of an hour with his old labours back)
            if what == 'HarvestPlants' and not holds(u, 'PLANT') and now - (tonumber((r.at or {})[tostring(id)]) or now) >= 1200
                    and not (S.leak_at and now - S.leak_at < 1200) then fields = true end
            local okg, g = pcall(function() local x, y, z = GAME.pos(u) return GAME.group(x, y, z) end)
            local can = {}
            for i, j in ipairs(okg and jobs or {}) do
                if not j.taken and reached(i, j, g) then
                    reach[i] = true
                    if class == 'idle' and not rests(j) then
                        local x, y, z = GAME.pos(u)
                        table.insert(can, {j = j, i = i, s = rank(j) * 10000 + math.abs(j.x - x) + math.abs(j.y - y) + 10 * math.abs(j.z - z)})
                    end
                end
            end
            local okp, pick = pcall(GAME.pick, u)
            if #can > 0 and okp and pick and not halted and not alarm then
                table.sort(can, function(a, b) if a.s ~= b.s then return a.s < b.s end return a.i < b.i end)
                for _, c in ipairs(can) do
                    if given >= GIVE_MAX or tries >= TRY_MAX then break end
                    tries = tries + 1
                    local ok, done = pcall(GAME.give, c.j.job, u)
                    tried(c.j)
                    if ok and done and u.job.current_job then              -- (he holds it: the game's word, not the call's)
                        c.j.taken, given = true, given + 1
                        break
                    end
                end
            end
        end
    end
    if walk then
        S.waiting, S.smooth, S.reach = #jobs, smooth, 0
        for _ in pairs(reach) do S.reach = S.reach + 1 end
    end
    S.given = S.given + given
    pcall(harvest_look, r, fields and not halted)
    if digging and not alarm then
        table.insert(S.looks, seen)
        while #S.looks > LOOKS_KEEP do table.remove(S.looks, 1) end
        -- (0.117) by name, since the scripts were loaded: fort B's crew was at other work in a third of the looks of 26 Dec
        S.others = S.others or {}
        for _, what in ipairs(jobs_seen) do S.others[what] = (S.others[what] or 0) + 1 end
    end
end

function ensure()
    local r = record()
    if (not is_on(r) or GAME.halted()) and harvest_back(r) then U.site_put(KEY, r) end
    if not is_on(r) then pay_back(r) return end
    if GAME.halted() then if #r.ids > 0 then let_all_go() else pay_back(r) end return end
    refresh()
    -- (0.118b) nobody left in it (sent back because food is short, all drafted): `look` reads nothing then, and the farmers
    -- would harvest alone till somebody digs again
    r = record()
    if #r.ids == 0 and harvest_back(r) then
        r.harvest.rest = GAME.tick() + HARVEST_REST
        U.site_put(KEY, r)
    end
    look()
end

function section()
    local r = record()
    local out = {size = is_on(r) and r.crew.size or 0, n = 0, members = {}, waiting = S.waiting, reach = S.reach, smooth = S.smooth,
                 given = S.given, leaked = S.leaked, hold = r.hold, looks = {all = 0, dig = 0, idle = 0, need = 0, other = 0}}
    if type(r.crew) ~= 'table' then return out end
    for _, id in ipairs(r.ids) do                         -- (0.118)
        local e, u = mending(r, id), GAME.unit(id)
        if e and u then
            local cat, s = mind(u)
            out.mend = out.mend or {}
            table.insert(out.mend, {id = id, name = U.name_of_raw(u, dfhack.df2utf), days = (GAME.tick() - (tonumber(e.at) or 0)) // 1200, was = e.was, stress = s, cat = cat})
        end
    end
    out.mended, out.mends = r.crew.mended, true
    local h = type(r.harvest) == 'table' and r.harvest or {}
    out.harvest = {on = r.crew.harvest == true, set = h.set == true, his = h.his, ripe = S.ripe}
    for _, id in ipairs(r.ids) do
        local u = GAME.unit(id)
        if u then
            local okp, pick = pcall(GAME.pick, u)
            table.insert(out.members, {id = id, name = U.name_of_raw(u, dfhack.df2utf), job = what_now(u), pick = okp and pick or nil})
        end
    end
    out.n, out.barred = able(r), S.barred and true or nil
    for _, l in ipairs(S.looks) do for k, n in pairs(l) do out.looks[k] = out.looks[k] + n end end
    local rows = {}
    for what, n in pairs(S.others or {}) do table.insert(rows, {job = what, n = n}) end
    table.sort(rows, function(a, b) if a.n ~= b.n then return a.n > b.n end return a.job < b.job end)
    if #rows > 0 then out.others = {table.unpack(rows, 1, math.min(#rows, 5))} end
    return out
end

-- (0.118) one of the very unhappy into the crew; what the brain could not know is asked here again
local function take_mender(r, id, dry)
    local u = GAME.unit(id)
    if not u or not fit(u) then return reject('not fit to dig, or a soldier') end
    if mending(r, id) then return reject('digs with the crew already') end
    local cat, s = mind(u)
    if not cat or not s then return reject('their stress could not be read') end
    if cat > MEND_FROM then return reject('not very unhappy') end
    if S.barred then return reject('nobody can be made a miner now') end
    local okw, bad = pcall(function()
        return reqscript('ai-lurkers').walled_ids()[id] or reqscript('ai-killers').held_ids()[id] or reqscript('ai-labor').rec_member_ids()[id]
    end)
    if not okw or bad then return reject('kept somewhere, in the recreation burrow or at study') end
    local seats, there = 0, false
    for _, x in ipairs(r.ids) do
        if x == id then there = true end
        if not mending(r, x) then seats = seats + 1 end
    end
    if not there and #r.ids >= r.crew.size and seats == 0 then return reject('all of the crew are mending') end
    local H = reqscript('ai-feat-homes')
    if not there and u.flags4.only_do_assigned_jobs and not H.is_quiet(id) then return reject('somebody else keeps them to their work') end
    -- (0.118b) what `refresh` would refuse him for is asked first: his lighter days were ended and a miner sent home for nothing
    if not there then
        local now, had = GAME.tick(), {}
        if r.hold and now < r.hold then return reject('the crew rests now') end
        if (r.back or {})[tostring(id)] then return reject('just out of the crew: their own work is still being given back') end
        for _, e in ipairs(r.crew.mended or {}) do
            if e.id == id and e.why == 'no help' and now >= e.at and now - e.at < MEND_REST then return reject('digging did not help them lately') end
        end
        local home = {}                                  -- (what the one who makes room for him takes up again)
        if #r.ids >= r.crew.size then
            for _, x in ipairs(r.ids) do if not mending(r, x) then home = (r.had or {})[tostring(x)] or {} end end
        end
        for _, name in ipairs(VITAL) do
            local again = false
            for _, n in ipairs(home) do again = again or n == name end
            if not again and holds(u, name) then table.insert(had, name) end
        end
        if last_hand(u, had, GAME.citizens()) then return reject('the last who can do a trade the fort lives by') end
    end
    if dry then return {ok = true, dry_run = true, mend = id} end
    H.quiet_free(id)                                      -- (the crew's own mark is as light: no hauling at all)
    if not there then refresh(id) end
    r = record()
    there = false
    for _, x in ipairs(r.ids) do if x == id then there = true end end
    if not there then return reject('the crew could not take them') end
    r.crew.mend = r.crew.mend or {}
    r.crew.mend[tostring(id)] = {at = GAME.tick(), was = s}
    if U.site_put(KEY, r) ~= true then return {ok = false, error = 'could not save who mends in the crew'} end
    return {ok = true, mend = id, name = U.name_of_raw(u, dfhack.df2utf), stress = s, n = able(r)}
end

function act(a)
    if a.mend ~= nil or a.mend_end ~= nil then
        local r, id = record(), math.tointeger(a.mend or a.mend_end)
        if not id then return reject('mend needs a unit id') end
        if not is_on(r) then return reject('there is no digging crew') end
        if a.mend ~= nil then return take_mender(r, id, a.dry_run) end
        if not mending(r, id) then return reject('does not mend in the crew') end
        if a.dry_run then return {ok = true, dry_run = true, mend_end = id} end
        for i = #r.ids, 1, -1 do if r.ids[i] == id then table.remove(r.ids, i) end end
        mend_over(r, id, 'no help')
        let_go(r, id)
        if U.site_put(KEY, r) ~= true then return {ok = false, error = 'could not save it: he digs on'} end
        pay_back(r)
        return {ok = true, mend_end = id, n = refresh()}
    end
    local size = math.tointeger(a.size)
    if not size or size < 0 or size > SIZE_MAX then return reject('dig_crew needs size, 0-' .. SIZE_MAX) end
    local r = record()
    if a.dry_run then return {ok = true, dry_run = true, size = size, n = #r.ids} end
    if not dfhack.units.setAutomaticProfessions then return reject('this DFHack cannot work labours out anew') end
    if size == 0 then
        pcall(harvest_back, r)
        U.site_put(KEY, r)
        local n, saved = let_all_go(nil, true)
        if not saved then return {ok = false, error = 'could not save that the crew goes home: it stands as it was'} end
        return {ok = true, size = 0, n = 0, freed = n}
    end
    if type(r.crew) ~= 'table' then
        if #r.ids > 0 then W().miners_free(false) end          -- those of the old rule go first
        r = record()
        r.crew, r.hold = {lists = {}}, nil
        S.looks = {}
    end
    r.crew.size = size
    if type(a.harvest) == 'boolean' then r.crew.harvest = a.harvest end
    if U.site_put(KEY, r) ~= true then return {ok = false, error = 'could not save the crew with the fort'} end
    local n = refresh()
    return {ok = true, size = size, n = n}
end

FEATURE = {
    name = 'dig_crew',
    actions = {dig_crew = act},
    dry_ok = {'dig_crew'},
    sections = {dig_crew = section},
    ensure = ensure,
}
