-- Who does what: the AI keeps enough dwarves on the jobs a young fort lives
-- on: mining, woodcutting, plant gathering, fishing and farming.
--
-- In DF 50+ labours come from work details: the game works out each dwarf's
-- labours from the details he is a member of. So the AI never sets a labour
-- itself: it adds the dwarf to the game's own detail (Miners, Woodcutters,
-- Plant gatherers, Fisherdwarves, Planters), keeping the member list sorted
-- as the game needs it, and asks the game to recompute that dwarf's labours
-- (dfhack.units.setAutomaticProfessions), as DFHack's own autolabor does. A
-- detail set to "everybody" or "nobody" is left alone. Soldiers never; the
-- most skilled first, then dwarves the fort misses least. It never takes a
-- dwarf off a job.
--
-- Also here: the plants to gather (shrubs near the fort marked for gathering:
-- food and drink for a fort with no farm yet), and whether there's water to
-- fish in near the fort.
--@module = true

local U = reqscript('ai-util')      -- (13c) helpers shared by the modules

-- (0.105.40 E3) inside a report, the report's one walk of the units
-- (ai-util REPORT_CTX: the same units, same order); outside one, afresh
local function report_citizens(...) return U.report_citizens(...) end   -- (r6) ai-util's, looked up each call (a reload of ai-util is picked up)
local function report_units(...) return U.report_units(...) end   -- (r6) ai-util's, looked up each call (a reload of ai-util is picked up)

MAX_MINERS = 20           -- (0.104.134: was 10) more than this get in each other's way; Teacheroar had
                          -- 15 picks, 10 miners and 260 tiles waiting on many levels
TILES_PER_MINER = 15      -- digging waiting per miner wanted (0.104.137: was 25; levels stalled for years at 10)
GATHER_RADIUS = 40        -- shrubs this far from the fort's centre are gathered
SCAN_EVERY_TICKS = 7 * 1200   -- (0.100) the shrub and water scans: once a game week
SCAN_CACHE = SCAN_CACHE      -- kept across reloads of this module within a session
SCAN_GRID = 20
SCAN_KEEP = 8                 -- (R29 W7) centres whose scans are kept at once
GATHER_MAX = 150          -- at most this many marked at a time
FISH_RADIUS = 40          -- water this close counts for fishing

-- job -> the game's detail (by its icon), the labour, the skill, the tool
-- (a weapon skill: picks are MINING weapons, axes AXE weapons)
JOBS = {
    mining = {icon = 'MINERS', labor = 'MINE', skill = 'MINING', tool = 'MINING', name = 'mine'},
    woodcutting = {icon = 'WOODCUTTERS', labor = 'CUTWOOD', skill = 'WOODCUTTING', tool = 'AXE', name = 'cut wood'},
    gathering = {icon = 'PLANT_GATHERERS', labor = 'HERBALIST', skill = 'HERBALISM', name = 'gather plants'},
    fishing = {icon = 'FISHERMEN', labor = 'FISH', skill = 'FISH', name = 'fish'},
    farming = {icon = 'PLANTERS', labor = 'PLANT', skill = 'PLANT', name = 'farm'},
}
JOB_ORDER = {'mining', 'woodcutting', 'gathering', 'fishing', 'farming'}

-- Pure: how many miners the digging wants. dig = tiles designated, picks =
-- picks a miner could use (not in a soldier's hands), adults = grown citizens
-- outside squads. Never more than there are picks; 3 or so for a new fort,
-- a third of the dwarves later, at most MAX_MINERS.
function miners_wanted(dig, picks, adults)
    if (dig or 0) <= 0 then return 0 end
    local by_dig = math.ceil(dig / TILES_PER_MINER)
    local by_pop = math.max(3, math.ceil((adults or 0) / 3))
    return math.max(0, math.min(picks or 0, by_dig, by_pop, MAX_MINERS))
end

-- Pure: the n best candidates. Each: {id, skill = level in this job, other =
-- best other skill level, idle = bool, noble = bool, busy = jobs already
-- held}. Skilled first, then those the fort misses least (low other skill,
-- idle, few jobs already); nobles last; ties to the lower id.
function pick_workers(cands, n)
    local list = {}
    for _, c in ipairs(cands) do table.insert(list, c) end
    local function score(c)
        return (c.skill or c.mining or 0) * 10 - (c.other or 0) + (c.idle and 3 or 0)
            - (c.noble and 20 or 0) - 4 * (c.busy or 0)
    end
    table.sort(list, function(a, b)
        local sa, sb = score(a), score(b)
        if sa ~= sb then return sa > sb end
        return a.id < b.id
    end)
    local out = {}
    for i = 1, math.min(n, #list) do out[i] = list[i] end
    return out
end

-- Pure: is a list of ids in order (the game finds members by binary search)?
function is_sorted(ids)
    for i = 2, #ids do
        if ids[i] < ids[i - 1] then return false end
    end
    return true
end

-- --- the game -----------------------------------------------------------------

local function enum(e, k) if e == nil or k == nil then return nil end return e[k] end

local function has_labor(u, labor)
    local ok, v = pcall(function() return u.status.labors[labor] end)
    return ok and v == true
end

local WALLED, WALLED_AT = {}, nil       -- (0.115) a vampire walled in for good holds no labour's place; read once a tick
local function walled(u)
    local t = df.global.cur_year_tick
    if WALLED_AT ~= t then
        local ok, ids = pcall(function() return reqscript('ai-lurkers').walled_ids() end)
        WALLED, WALLED_AT = ok and ids or {}, t
    end
    return WALLED[u.id] == true
end

local function grown(u)
    local ok, w = pcall(walled, u)
    if ok and w then return false end
    return not (dfhack.units.isChild(u) or dfhack.units.isBaby(u))
end

local function in_squad(u) return u.military.squad_id >= 0 end

-- (0.105.119 item33) the AI's recreation burrow's members (ai-society-burrows
-- RECREATION_KEY): their labours are off on purpose while they are in
-- (rec_labors_off, at every report), so no labour rule may pick them. A, 25
-- Nov: the doctor Kel, in the burrow, was put back on Planters 30 times in an
-- hour, the burrow took it off again each report, and the labour rule's
-- "skilled in plant aren't on the Planters detail" asks between were refused
-- "nobody outside the squads left for this job" 48 times in 3.5 h.
REC_KEY = 'ai-overseer/recreation'
function rec_member_ids()
    local set = {}
    pcall(function()
        local d = U.site_get(REC_KEY, {members = {}})
        for k, _ in pairs(type(d) == 'table' and type(d.members) == 'table' and d.members or {}) do
            local id = tonumber(k)
            if id then set[id] = true end
        end
    end)
    pcall(function() for id in pairs(reqscript('ai-society-study').member_ids()) do set[id] = true end end)   -- (0.111) scholars at study
    return set
end

-- (0.109.1) the miners kept to digging (ai-werecells miners_on): their other labours are off on purpose. As a
-- candidate one was put on the Planters each day, answered ok, held no labour the next look, and stayed on the detail.
MINERS_KEY = 'ai-overseer/vault-miners'
function kept_miner_ids()
    local set = {}
    pcall(function()
        for _, id in ipairs(U.site_get(MINERS_KEY, {}).ids or {}) do set[id] = true end
    end)
    for id in pairs(bench_ids()) do set[id] = true end
    return set
end
-- (0.110 3.3) likewise the smiths, masons, cooks and weavers kept to a bench (ai-feat-bench_crew)
function bench_ids()
    local set = {}
    pcall(function() for id in pairs(U.site_get('ai-overseer/bench-crew', {}).members or {}) do set[tonumber(id)] = true end end)
    -- (0.115, game 6) and the two who finish the halls (ai-feat-showhalls), all their other work off: one was made a fisher 14 times
    pcall(function()
        for _, id in ipairs(U.site_get('ai-overseer/show-halls', {}).crew.ids or {}) do if tonumber(id) then set[tonumber(id)] = true end end
    end)
    return set
end

-- (0.115, game 6: the same planter 17 days running, a woodcutter four) Work the AI gave and the dwarf does not hold when asked
-- again: some other rule keeps it off him. Another is taken for GIVEN_HOLD ticks, him only while nobody at all does it.
GIVEN_KEY, GIVEN_HOLD = 'ai-overseer/labor-given', 14 * 1200        -- {[labour] = {[unit id] = tick}}
local function given_state()
    local ok, d = pcall(function() return U.site_get(GIVEN_KEY, {}) end)
    return ok and type(d) == 'table' and d or {}
end
local function given_lately(labor, d)            -- d: a given_state() already read
    local out, ok, t = {}, pcall(function() return U.abs_tick() end)
    d = d or given_state()
    for id, at in pairs(ok and type(d[labor]) == 'table' and d[labor] or {}) do
        if tonumber(id) and tonumber(at) and t >= at and t - at < GIVEN_HOLD then out[tonumber(id)] = true end
    end
    return out
end
local function note_given(labor, ids)
    pcall(function()
        local d, t, keep = given_state(), U.abs_tick(), {}
        for id, at in pairs(type(d[labor]) == 'table' and d[labor] or {}) do
            if tonumber(at) and t >= at and t - at < GIVEN_HOLD then keep[id] = at end
        end
        for _, id in ipairs(ids) do keep[tostring(id)] = t end
        d[labor] = keep
        U.site_put(GIVEN_KEY, d)
    end)
end

-- (r33c) Why a grown citizen outside the squads with no job is not one the
-- fort could put to work (the idle count's honesty: the digest read 38% idle
-- in B while it counted the recreation burrow's members, the mad and the
-- caged among the "truly idle"): 'recreation' (the AI's recreation burrow:
-- its labours are off on purpose), 'unfit' (insane: melancholy, raving,
-- berserk, traumatized, or crazed; caged or chained), 'on_break' (DF's own
-- break), or nil (no excuse: idle). rec: rec_member_ids() (optional).
UNFIT_MOODS = {Melancholy = true, Raving = true, Berserk = true, Traumatized = true}
function idle_excuse(u, rec)
    if rec and rec[u.id] then return 'recreation' end
    local unfit = false
    pcall(function()
        local m = df.mood_type[u.mood]
        if m and UNFIT_MOODS[m] then unfit = true end
    end)
    pcall(function() if dfhack.units.isCrazed and dfhack.units.isCrazed(u) then unfit = true end end)
    pcall(function() if u.flags1.caged or u.flags1.chained then unfit = true end end)
    if unfit then return 'unfit' end
    -- (0.105.130) no on_break: DFHack 53.17 has no misc_trait_type.OnBreak
    return nil
end

-- (r33c) In a social activity (prayer, the tavern, a performance, reading):
-- no job, but not free for one either
function in_activity(u)
    local ok, busy = pcall(function() return #u.social_activities > 0 end)
    return ok and busy == true
end

-- (r33c) Free for work now: no job, no social activity, no excuse
function is_free(u, rec)
    return u.job.current_job == nil and not in_activity(u) and idle_excuse(u, rec) == nil
end

local function skill(u, id)
    local soul = u.status.current_soul
    if not soul or not id then return 0 end
    for _, s in ipairs(soul.skills) do
        if s.id == id then return s.rating end
    end
    return 0
end

-- all of them at once: {[skill] = rating}
local function skills_of(u)
    local soul, out = u.status.current_soul, {}
    for _, s in ipairs(soul and soul.skills or {}) do
        if out[s.id] == nil then out[s.id] = s.rating end
    end
    return out
end

local function best_other(u, id)
    local soul, best = u.status.current_soul, 0
    if not soul then return 0 end
    for _, s in ipairs(soul.skills) do
        if s.id ~= id and s.rating > best then best = s.rating end
    end
    return best
end

-- (a tool a job holds, or a dwarf carries, still counts: count_tools sorts
-- out the soldiers' ones; an artifact pick digs as well as any)
local TOOL_OK = {in_job = true, held = true, artifact = true}
local function usable(item) return U.item_free(item, TOOL_OK) end

-- (0.106 wood) An axe trees can be cut with: the DF wiki (Woodcutter, v53.15)
-- says a wooden training axe has no edge and a great axe is never taken up for
-- it. Unknown (a field that can't be read): counted, as before.
local DWARF_SIZE = 60000
-- The brain's wood_on as last sent (lua/ai-feat-wood.lua, wood_opts); never
-- sent, or off: the tool counts, the choice of dwarves and the grove as before.
WOOD_OPTS = 'ai-overseer/wood_opts'
function wood_on() return U.site_get(WOOD_OPTS, {}).on == true end
function cutting_axe(item)
    local d
    if not pcall(function() d = item.subtype end) or not d then return false end
    local okk, sk = pcall(function() return d.skill_melee end)
    if not okk or sk == nil or sk ~= enum(df.job_skill, 'AXE') then return false end
    local oki, id = pcall(function() return d.id end)
    if oki and type(id) == 'string' and id:find('_TRAINING', 1, true) then return false end
    local okm, size = pcall(function() return d.minimum_size end)
    return not (okm and type(size) == 'number' and size > DWARF_SIZE)
end

-- Tools of a weapon skill (picks, axes): usable ones, and those in a
-- soldier's hands (a squad with "any weapon" takes them: those can't work).
-- (0.105.119 item33) and those built into a building (a weapon trap's
-- blade: D, 25 Nov, had its three iron picks in weapon traps, 1217 tiles
-- designated and nobody able to dig for two years)
local function count_tools(weapon_skill)
    local free, soldiers, built = 0, 0, 0
    local want = enum(df.job_skill, weapon_skill)
    if not want then return 0, 0, 0 end
    local edged = weapon_skill == 'AXE' and wood_on()
    for _, item in ipairs(df.global.world.items.other.WEAPON) do
        local ok, s = pcall(function() return item.subtype.skill_melee end)
        if ok and s == want and edged and not cutting_axe(item) then
            -- (0.106 wood) no woodcutter's axe
        elseif ok and s == want and usable(item) then
            local holder = dfhack.items.getHolderUnit(item)
            if holder and in_squad(holder) then soldiers = soldiers + 1
            else free = free + 1 end
        elseif ok and s == want and item.flags.in_building and not item.flags.removed then
            built = built + 1
        end
    end
    return free, soldiers, built
end

local function shape_of(block, x, y)
    local attrs = df.tiletype.attrs[block.tiletype[x][y]]
    return attrs and attrs.shape
end

-- Tiles designated for digging, and shrubs marked for gathering (a gather
-- mark is a dig designation on a shrub).
-- (0.110, 2.7) That was ~50 of this section's 80 ms, every block of the map asked for its flag. The blocks of the
-- levels the dwarves are on (DESIG_MARGIN more up and down) and of every level that had a mark at the last whole
-- walk are known by their place in the list; the whole list is walked again after DESIG_WHOLE ticks, when a dwarf
-- stands outside these levels, when the AI marked a dig on another (ai-builder qf_try), when the list has another length.
DESIG_WHOLE, DESIG_MARGIN = 7 * 1200, 5
DESIG = nil              -- {n, tick, map, lo, hi, idx = {place in the list}}

local function citizen_levels()
    local lo, hi
    for _, u in ipairs(report_citizens(true)) do
        local z = u.pos.z
        if z >= 0 then lo, hi = math.min(lo or z, z), math.max(hi or z, z) end
    end
    return lo, hi
end

local function new_level(D)
    for z in pairs(type(U.DIG_LEVELS) == 'table' and U.DIG_LEVELS or {}) do
        if (z < D.lo or z > D.hi) and not D.also[z] then return true end
    end
    return false
end

-- fn(block) for each block that may hold a mark, until it returns true
local function designated_blocks(fn)
    local blocks = df.global.world.map.map_blocks
    local ok, lo, hi, now, map = pcall(function()
        local a, b = citizen_levels()
        return a, b, U.abs_tick(), U.fort_id()
    end)
    local D = DESIG
    if ok and lo and D and D.map == map and D.n == #blocks and now >= D.tick and now - D.tick < DESIG_WHOLE
            and lo >= D.lo and hi <= D.hi and not new_level(D) then
        for _, i in ipairs(D.idx) do
            local b = blocks[i]
            if b.flags.designated and fn(b) then return end
        end
        return
    end
    DESIG = nil
    local keep = ok and lo and {n = #blocks, tick = now, map = map, lo = lo - DESIG_MARGIN, hi = hi + DESIG_MARGIN, idx = {}, also = {}}
    local rest, marked, done = {}, {}, false
    for i, b in ipairs(blocks) do
        local on = b.flags.designated
        if keep then
            local z = b.map_pos.z
            if on then marked[z] = true end
            if z >= keep.lo and z <= keep.hi then keep.idx[#keep.idx + 1] = i
            else
                rest[z] = rest[z] or {}
                table.insert(rest[z], i)
            end
        end
        if on and not done then done = fn(b) == true end
        if done and not keep then return end
    end
    if keep then
        for z in pairs(type(U.DIG_LEVELS) == 'table' and U.DIG_LEVELS or {}) do marked[z] = true end
        pcall(function() U.DIG_LEVELS = nil end)
        for z in pairs(marked) do
            keep.also[z] = true
            for _, i in ipairs(rest[z] or {}) do keep.idx[#keep.idx + 1] = i end
        end
        DESIG = keep
    end
end

function each_designated(fn) return designated_blocks(fn) end      -- (0.114, ai-dig-stale)

local function count_designations(limit)
    local dig, gather = 0, 0
    -- (0.109 pauses) half of this section's time at each report: the enum and the column looked up once, not per tile
    local SHRUB, NO = df.tiletype_shape.SHRUB, df.tile_dig_designation.No
    designated_blocks(function(block)
        local des = block.designation
        for x = 0, 15 do
            local col = des[x]
            for y = 0, 15 do
                if col[y].dig ~= NO then
                    if shape_of(block, x, y) == SHRUB then gather = gather + 1
                    else dig = dig + 1 end
                    if dig >= limit then return true end
                end
            end
        end
    end)
    return dig, gather
end

local function details()
    local ok, v = pcall(function() return df.global.plotinfo.labor_info.work_details end)
    return ok and v or nil
end

-- The game's own detail for a job (found by its icon), else any detail
-- carrying the labour; and its mode's name.
function detail_for(job)
    local J = job_spec(job)
    local list = details()
    if not J or not list then return nil, nil end
    local icon, labor = J.icon and enum(df.work_detail_icon_type, J.icon), enum(df.unit_labor, J.labor)
    local found
    for _, d in ipairs(list) do
        if icon and d.icon == icon then found = d break end
    end
    if not found and labor then
        -- a detail carrying the labour: one the player hasn't fixed first
        for _, d in ipairs(list) do
            if d.allowed_labors[labor] then
                local okm, m = pcall(function() return df.work_detail_mode[d.flags.mode] end)
                if not found or (okm and m ~= 'EverybodyDoesThis' and m ~= 'NobodyDoesThis') then
                    found = d
                    if okm and m ~= 'EverybodyDoesThis' and m ~= 'NobodyDoesThis' then break end
                end
            end
        end
    end
    if not found then return nil, nil end
    local ok, mode = pcall(function() return df.work_detail_mode[found.flags.mode] end)
    return found, ok and mode or nil
end

local function ids_of(wd)
    local out = {}
    for _, v in ipairs(wd.assigned_units) do table.insert(out, v) end
    return out
end

local function is_member(wd, id)
    for _, v in ipairs(wd.assigned_units) do
        if v == id then return true end
    end
    return false
end

-- Members kept in order, as the game needs (it finds them by binary search).
local function insert_sorted(wd, id)
    if is_member(wd, id) then return end
    local vec, at = wd.assigned_units, #wd.assigned_units
    for i, v in ipairs(vec) do
        if v > id then at = i break end
    end
    vec:insert(at, id)
end

local function recompute(u)
    if dfhack.units.setAutomaticProfessions then
        return pcall(dfhack.units.setAutomaticProfessions, u)
    end
    return false
end

-- (r9, audit A7 #22) One dwarf given a labour, or taken off labours, the
-- way DF 50 keeps them: through the work details. A flag set directly is
-- set back by the game's next recompute of a detail that holds the dwarf
-- (step_down's surgeon was back at surgery the next day). give_labor: into
-- the detail carrying it ("only selected"); a detail set to nobody is the
-- player's choice, left; with no detail (or an old DFHack) the flag directly.
-- Returns whether the dwarf has the labour after.
function give_labor(u, token)
    local labor = enum(df.unit_labor, token)
    if not (u and labor) then return false end
    local wd, mode = detail_for(token)
    if wd and mode == 'NobodyDoesThis' then return has_labor(u, labor) end
    if wd and mode ~= 'EverybodyDoesThis' then
        insert_sorted(wd, u.id)
        recompute(u)
    end
    if not has_labor(u, labor) then pcall(function() u.status.labors[labor] = true end) end
    return has_labor(u, labor)
end

-- take_labors: out of every work detail carrying one of the labours (all
-- that detail's labours go with it), then recomputed; a labour still on
-- (no detail holds it, an old DFHack) off directly. Returns the tokens now
-- off, in the order given.
function take_labors(u, tokens)
    local labs = {}
    for _, tk in ipairs(tokens or {}) do
        local l = enum(df.unit_labor, tk)
        if l then table.insert(labs, {tk, l}) end
    end
    if not u or #labs == 0 then return {} end
    local changed = false
    for _, d in ipairs(details() or {}) do
        local carries = false
        for _, x in ipairs(labs) do
            pcall(function() if d.allowed_labors[x[2]] then carries = true end end)
        end
        if carries and is_member(d, u.id) then
            for i = #d.assigned_units - 1, 0, -1 do
                if d.assigned_units[i] == u.id then d.assigned_units:erase(i) end
            end
            changed = true
        end
    end
    if changed then recompute(u) end
    local off = {}
    for _, x in ipairs(labs) do
        if has_labor(u, x[2]) then pcall(function() u.status.labors[x[2]] = false end) end
        if not has_labor(u, x[2]) then table.insert(off, x[1]) end
    end
    return off
end

-- (0.106 wood) One dwarf out of one detail, whatever else he does kept; true
-- when he was a member and has the labour no more.
function leave_detail(wd, u, token)
    if not is_member(wd, u.id) then return false end
    for i = #wd.assigned_units - 1, 0, -1 do
        if wd.assigned_units[i] == u.id then wd.assigned_units:erase(i) end
    end
    recompute(u)
    return not has_labor(u, enum(df.unit_labor, token))
end

-- A detail whose members are out of order (bridge 0.38.0 appended them):
-- put them in order and recompute everyone's labours. Returns true if fixed.
local function repair(wd)
    local ids = ids_of(wd)
    if is_sorted(ids) then return false end
    table.sort(ids)
    local vec = wd.assigned_units
    for i, v in ipairs(ids) do vec[i - 1] = v end
    return true
end

-- A job name the AI knows (mining...), or any of the game's labours by
-- token (BREWER, SMELT, ...): its detail-finding record.
function job_spec(job)
    if JOBS[job] then return JOBS[job] end
    local okl, l = pcall(function() return df.unit_labor[job] end)
    if not okl or type(l) ~= 'number' or l < 0 then return nil end
    return {labor = job, skill = skill_token_for(l), name = tostring(job):lower()}
end

-- The skill that trains a labour (df.job_skill attrs), as a token.
function skill_token_for(labor)
    local ok, tok = pcall(function()
        for sk = df.job_skill._first_item, df.job_skill._last_item do
            local a = df.job_skill.attrs[sk]
            if a and a.labor == labor then return df.job_skill[sk] end
        end
    end)
    return ok and tok or nil
end

-- memo (optional, one survey's): the citizens and who holds an office, read
-- once for all the jobs (13c: they were read again for each of the five)
-- One citizen as a pick_workers candidate for `job` (sk: its skill id).
local function cand_of(u, job, sk, memo)
    local noble, busy = memo.noble[u.id], 0
    if noble == nil then
        noble = false
        pcall(function() noble = #dfhack.units.getNoblePositions(u) > 0 end)
        memo.noble[u.id] = noble
    end
    for _, other in ipairs(JOB_ORDER) do
        local l = enum(df.unit_labor, JOBS[other].labor)
        if other ~= job and l and has_labor(u, l) then busy = busy + 1 end
    end
    return {id = u.id, skill = skill(u, sk), other = best_other(u, sk),
            idle = u.job.current_job == nil, noble = noble, busy = busy}
end

local function citizens(job, memo)
    local J = job_spec(job)
    local labor, sk = enum(df.unit_labor, J.labor), enum(df.job_skill, J.skill)
    local doing, cands, soldiers, squads = {}, {}, 0, {}
    memo = memo or {}
    memo.units = memo.units or report_citizens(true)
    memo.noble = memo.noble or {}
    memo.rec = memo.rec or rec_member_ids()     -- (item33) never a recreation member
    -- (0.110: each its own, a survey asks for mining first and the rest took over its list)
    local which = job == 'mining' and 'bench' or 'kept'
    memo[which] = memo[which] or (job == 'mining' and bench_ids or kept_miner_ids)()
    local kept = memo[which]
    for _, u in ipairs(memo.units) do
        if grown(u) then
            if labor and has_labor(u, labor) then
                if in_squad(u) then
                    soldiers = soldiers + 1
                    squads[u.military.squad_id] = true
                else table.insert(doing, u) end
            elseif not in_squad(u) and not memo.rec[u.id] and not kept[u.id] then
                table.insert(cands, cand_of(u, job, sk, memo))
            end
        end
    end
    return doing, cands, soldiers, squads
end

-- The fort's centre (the wagon, else the citizens' median), from ai-builder.
local function centre()
    local ok, c = pcall(function() return reqscript('ai-builder').found_center() end)
    return ok and c or nil
end

-- Water to fish in near the fort: tiles of water 4/7 deep or more (a cistern's
-- or a well shaft's water counts too), within FISH_RADIUS and 6 levels of the centre; and ice there (the
-- water freezes in winter).
local function fish_water(c)
    if not c then return 0, 0 end
    local n, ice = 0, 0
    local FROZEN = df.tiletype_material and df.tiletype_material.FROZEN_LIQUID
    for z = c.z - 6, c.z + 6 do
        for x = c.x - FISH_RADIUS, c.x + FISH_RADIUS, 2 do          -- every other tile is plenty
            for y = c.y - FISH_RADIUS, c.y + FISH_RADIUS, 2 do
                local d = dfhack.maps.getTileFlags(x, y, z)
                if d and not d.hidden then
                    if d.flow_size >= 4 and not d.liquid_type then n = n + 1 end
                    local tt = FROZEN and dfhack.maps.getTileType(x, y, z)
                    local attrs = tt and df.tiletype.attrs[tt]
                    if attrs and attrs.material == FROZEN then ice = ice + 1 end
                end
            end
        end
    end
    return n, ice
end

-- Shrubs near the fort that could be gathered (outside, revealed, unmarked). (0.119) Marked nearest first: they were
-- taken as the scan met them, so the lowest level's west edge, 40 tiles out, came first; and none past the work leash.
-- Returns how many, and the places marked.
local function shrubs(c, limit, mark)
    if not c then return 0 end
    local n, found = 0, {}
    local okl, leash = pcall(gather_leash)
    leash = okl and leash or nil
    local oks, stand = pcall(gather_standing)        -- (0.118) a shrub whose job waits already isn't one more
    local at = oks and type(stand) == 'table' and stand.at or {}
    local SHRUB = df.tiletype_shape.SHRUB
    local DEAD = df.tiletype_special and df.tiletype_special.DEAD
    for z = c.z - 3, c.z + 3 do
        for x = c.x - GATHER_RADIUS, c.x + GATHER_RADIUS do
            for y = c.y - GATHER_RADIUS, c.y + GATHER_RADIUS do
                local tt = dfhack.maps.getTileType(x, y, z)
                local attrs = tt and df.tiletype.attrs[tt]
                if attrs and attrs.shape == SHRUB and (DEAD == nil or attrs.special ~= DEAD) then
                    local d, occ = dfhack.maps.getTileFlags(x, y, z)
                    if d and not d.hidden and d.outside and d.dig == df.tile_dig_designation.No and not at[x .. ',' .. y .. ',' .. z]
                            and (not leash or leash(x, y, z)) then
                        n = n + 1
                        if mark then
                            table.insert(found, {x = x, y = y, z = z, i = n,
                                                 d = math.abs(x - c.x) + math.abs(y - c.y) + 3 * math.abs(z - c.z)})
                        elseif n >= limit then return n end
                    end
                end
            end
        end
    end
    if not mark then return n end
    table.sort(found, function(a, b) if a.d ~= b.d then return a.d < b.d end return a.i < b.i end)
    local places = {}
    for i = 1, math.min(limit, #found) do
        local p = found[i]
        dfhack.maps.getTileFlags(p.x, p.y, p.z).dig = df.tile_dig_designation.Default
        local block = dfhack.maps.getTileBlock(p.x, p.y, p.z)
        if block then block.flags.designated = true end
        table.insert(places, p.x .. ',' .. p.y .. ',' .. p.z)
    end
    return #places, places
end

-- One job's row of the survey: who does it, who could, soldiers with the
-- labour, its detail and mode, and (a job with a tool) the tools free and in
-- soldiers' hands. Also returns the candidates themselves.
local function job_row(job, memo)
    local J = job_spec(job)
    local doing, cands, soldiers, squads = citizens(job, memo)
    local wd, mode = detail_for(job)
    local row = {doing = #doing, candidates = #cands, soldiers = soldiers,
                 detail = wd and tostring(wd.name) or nil, mode = mode,
                 unsorted = wd and not is_sorted(ids_of(wd)) or nil}
    if soldiers > 0 then                             -- (0.107.4) whose squads they are in
        row.soldier_squads = {}
        for id in pairs(squads) do table.insert(row.soldier_squads, id) end
        table.sort(row.soldier_squads)
    end
    if J.tool then row.tools, row.soldier_tools, row.built_tools = count_tools(J.tool) end
    return row, cands, wd
end

-- (0.109 x3) What the miners do now, so a level that stands still tells why: each with the labour,
-- his job, a pick in hand or not, kept to assigned work, in a squad.
function miners_now(limit)
    local out, mine, sk = {}, enum(df.unit_labor, 'MINE'), enum(df.job_skill, 'MINING')
    local kept = kept_miner_ids()
    for _, u in ipairs(report_citizens(true)) do
        if #out >= limit then break end
        if grown(u) and mine and has_labor(u, mine) then
            local r = {id = u.id, job = 'none', pick = false}
            local j = u.job.current_job
            if j then r.job = tostring(df.job_type[j.job_type]) end
            local ok = pcall(function()
                for _, it in ipairs(u.inventory) do
                    -- (inside the pcall: a boulder or a flask has no subtype, and reading it throws)
                    local oks, s = pcall(function() return it.item.subtype.skill_melee end)
                    if oks and s ~= nil and s == sk then r.pick = true end
                end
            end)
            if not ok then r.pick = nil end
            pcall(function() r.only = u.flags4.only_do_assigned_jobs or nil end)
            r.kept = kept[u.id]
            r.squad = in_squad(u) or nil
            table.insert(out, r)
        end
    end
    return out
end

-- The report's "labor" section: per job, the detail, its mode, who does it,
-- tools; plus digging and gathering waiting, shrubs and water near.
function survey()
    -- (0.100.1) how long each part takes, in the report (`ms`), so the
    -- slow one is known rather than guessed
    local clock, ms, t = os.clock, {}, os.clock()
    local function lap(name) local n = clock(); ms[name] = math.floor((n - t) * 1000 + 0.5); t = n end
    local dig, gather = count_designations(5000)
    lap('designations')
    local c = centre()
    local out = {dig = dig, gather_marked = gather, jobs = {}, ms = ms}
    pcall(function() local g = gather_standing() out.gather_jobs, out.gather_twice, out.gather_own = g.n, #g.twice, #gather_own(g) end)      -- (0.118, ai-labor-trim)
    pcall(function() out.explore_open, out.explore_tiles = reqscript('ai-industry-explore').still_open() end)      -- (0.119)
    pcall(function() out.mine_recall = reqscript('ai-mine-recall-game').report() end)
    local memo = {}
    for _, job in ipairs(JOB_ORDER) do out.jobs[job] = job_row(job, memo) end
    lap('jobs')
    local m = out.jobs.mining
    out.adults = m.doing + m.candidates
    -- (0.100) the two map scans (some 46k tiles for shrubs, 21k for water)
    -- ran on every report: shrubs and water change slowly, so a week of game
    -- time apart (and again when the fort's centre moves)
    local okt, now = pcall(U.abs_tick)
    -- (0.100.1) the centre on a 20-tile grid: in a young fort the dwarves'
    -- middle moves every report, and the exact tile missed the cache each time
    -- (overnight run: labor 60-76 ms a report)
    local where = c and ((c.x // SCAN_GRID) .. ',' .. (c.y // SCAN_GRID) .. ',' .. c.z) or '-'
    -- (R29 W7, 13e) one copy per centre: the centre's level is the one most
    -- citizens stand on, and in a grown fort it changes between two or three
    -- levels from report to report, so the one copy kept missed almost every
    -- time (25 Nov: `scanned` in five forts of six, ~55 ms a report). Each
    -- centre's copy keeps its own week, as the one copy did.
    local sc = type(SCAN_CACHE) == 'table' and type(SCAN_CACHE.by) == 'table' and SCAN_CACHE or {by = {}}
    SCAN_CACHE = sc
    local e = okt and sc.by[where]
    if e and now >= e.at and now - e.at < SCAN_EVERY_TICKS then
        out.shrubs, out.fish_water, out.ice = e.shrubs, e.fish_water, e.ice
    else
        out.shrubs = shrubs(c, 500, false)
        out.fish_water, out.ice = fish_water(c)
        if okt then
            -- the stale copies dropped, and never more than SCAN_KEEP kept
            local n = 0
            for k, v in pairs(sc.by) do
                if now < v.at or now - v.at >= SCAN_EVERY_TICKS then sc.by[k] = nil else n = n + 1 end
            end
            if n >= SCAN_KEEP then sc.by = {} end
            sc.by[where] = {at = now, shrubs = out.shrubs, fish_water = out.fish_water, ice = out.ice}
        end
        ms.scanned = true
    end
    lap('scans')
    -- (the fields the miners rule of bridge 0.38 read, kept)
    out.miners, out.picks, out.soldier_picks, out.candidates = m.doing, m.tools or 0, m.soldier_tools or 0, m.candidates
    out.want = miners_wanted(dig, out.picks, out.adults)
    out.need = math.max(0, out.want - out.miners)
    out.built_picks = m.built_tools or 0       -- (item33) picks built into traps: no miner's
    out.detail, out.detail_mode = m.detail, m.mode
    local okm, now_ = pcall(miners_now, 12)
    out.miners_now = okm and now_ or {error = tostring(now_):sub(1, 160)}
    local okw, w = pcall(waiting_work, 12)
    out.waiting = okw and w or {error = tostring(w):sub(1, 160)}
    lap('waiting')
    local oks, sk = pcall(skilled_off, 10)
    out.skilled_off = oks and sk or {error = tostring(sk):sub(1, 160)}
    lap('skilled')
    pcall(function() out.narrowed = narrowed() end)       -- (0.104.10) details the AI narrowed
    return out
end

-- --- work waiting for a worker ---------------------------------------------------
--
-- The game's jobs nobody has taken (not suspended), by the labour each needs
-- (the job type's labour; a reaction's by its skill): for each, how many
-- dwarves outside the squads have the labour, how many of those are idle, and
-- the detail that carries it. Also dwarves skilled (Competent or better) in a
-- detail's labour who aren't on it (migrants arrive with trades).

SKILLED = 3                -- df.skill_rating Competent
-- (0.105.48, A2-5) the labour of a workshop's skill-less jobs (53.17: stone
-- furniture is the stone carver's; MASON builds walls)
JOB_SHOP_LABOR = {Masons = 'STONE_CARVER', Carpenters = 'CARPENTER', Leatherworks = 'LEATHER', Clothiers = 'CLOTHESMAKER',
                  MetalsmithsForge = 'FORGE_FURNITURE', MagmaForge = 'FORGE_FURNITURE'}
-- (0.111) bolts and crafts: DF names one skill for each material (skill_wood, skill_stone, skill_metal) and none for the
-- job, so no report said whose work they were. B, 25 Dec: a wooden bolts job stood 28 days, asked first at 19, "for want
-- of hands", without a labour or a number of holders beside it.
local function material_labor(job, kind)
    local a, key = df.job_type.attrs[job.job_type], nil
    if kind == 'MetalsmithsForge' or kind == 'MagmaForge' then key = 'skill_metal'
    elseif kind == 'Craftsdwarfs' then
        local c = job.material_category
        if c and (c.bone or c.shell or c.horn or c.tooth) then return df.unit_labor.BONE_CARVE end
        local item
        pcall(function() item = df.item_type[job.job_items.elements[0].item_type] end)
        if c and c.wood or item == 'WOOD' then key = 'skill_wood'
        elseif job.mat_type == 0 or item == 'BOULDER' then key = 'skill_stone' end
    end
    local sk = key and a[key]
    local l = sk and sk >= 0 and df.job_skill.attrs[sk].labor
    return l and l >= 0 and l or nil
end
local REACTION_LABOR

local REACTION_SKILL

-- (0.105.48 r2) the skill a job trains (DFHack 53.17 has no job.getSkill): its
-- type's (df.job_type attrs), a custom reaction's its own; nil if none
function job_skill(job)
    local ok, sk = pcall(function() return df.job_type.attrs[job.job_type].skill end)
    if ok and sk and sk >= 0 then return sk end
    if df.job_type[job.job_type] == 'CustomReaction' then
        if not REACTION_SKILL then
            REACTION_SKILL = {}
            pcall(function()
                for _, r in ipairs(df.global.world.raws.reactions.reactions) do
                    REACTION_SKILL[r.code] = r.skill
                end
            end)
        end
        local rs = REACTION_SKILL[job.reaction_name]
        if rs and rs >= 0 then return rs end
    end
    return nil
end

local function reaction_labor(code)
    if not REACTION_LABOR then
        REACTION_LABOR = {}
        pcall(function()
            for _, r in ipairs(df.global.world.raws.reactions.reactions) do
                local l = -1
                if r.skill and r.skill >= 0 then l = df.job_skill.attrs[r.skill].labor end
                REACTION_LABOR[r.code] = l
            end
        end)
    end
    return REACTION_LABOR[code]
end

local TYPE_LABOR = {}          -- (2.7) a job type's own labour, false: it has none (thousands of jobs, few types)
function job_labor(job)
    local jt = job.job_type
    local l = TYPE_LABOR[jt]
    if l == nil then
        local ok, v = pcall(function() return df.job_type.attrs[jt].labor end)
        l = ok and v and v >= 0 and v or false
        if ok then TYPE_LABOR[jt] = l end
    end
    if l then return l end
    if df.job_type[job.job_type] == 'CustomReaction' then
        local rl = reaction_labor(job.reaction_name)
        if rl and rl >= 0 then return rl end
    end
    local oks, sk = pcall(function() return df.job_type.attrs[job.job_type].skill end)
    if oks and sk and sk >= 0 then
        local okl, l2 = pcall(function() return df.job_skill.attrs[sk].labor end)
        if okl and l2 and l2 >= 0 then return l2 end
    end
    -- (0.105.48, A2-5) jobs whose type names no skill (ConstructSlab,
    -- ConstructCoffin, ConstructTable, ConstructDoor...): the memorial
    -- slab's engraving is the engraver's, the rest by the workshop
    local name = df.job_type[job.job_type]
    if name == 'EngraveSlab' then return df.unit_labor.ENGRAVER end
    local okh, kind = pcall(function()
        local b = dfhack.job.getHolder(job)
        -- (0.118) a furnace's type is a number of another list: a glass furnace read as a mason's shop
        if b and df.building_type and b.getType and b:getType() == df.building_type.Furnace then
            local f = df.furnace_type[b.type]
            return (f == 'GlassFurnace' or f == 'MagmaGlassFurnace') and 'GlassFurnace' or nil
        end
        return b and df.workshop_type[b.type] or nil
    end)
    if okh and kind == 'GlassFurnace' then return df.unit_labor.GLASSMAKER end
    local okm, ml = pcall(material_labor, job, okh and kind or nil)
    if okm and ml then return ml end
    if okh and kind and JOB_SHOP_LABOR[kind] then return df.unit_labor[JOB_SHOP_LABOR[kind]] end
    return nil
end

local function each_job(fn)
    local link = df.global.world.jobs.list.next
    while link do
        if link.item then fn(link.item) end
        link = link.next
    end
end

function waiting_work(limit)
    local by = {}
    each_job(function(job)
        if job.flags.suspend or dfhack.job.getWorker(job) then return end
        local l = job_labor(job)
        if l then by[l] = (by[l] or 0) + 1 end
    end)
    -- (r33c) idle: no job (as before: prayer and the tavern counted); free:
    -- no job, no social activity, not in the recreation burrow, not mad or
    -- caged (is_free): the ones who could take a waiting job now. B (26 Nov)
    -- read 28 "idle" holders of every labour while 8 were free
    local holders, idle, free = {}, {}, {}
    local rec = rec_member_ids()
    for _, u in ipairs(report_citizens(true)) do
        if grown(u) and not in_squad(u) then
            local none = u.job.current_job == nil
            local f = none and is_free(u, rec)
            for l in pairs(by) do
                if u.status.labors[l] then
                    holders[l] = (holders[l] or 0) + 1
                    if none then idle[l] = (idle[l] or 0) + 1 end
                    if f then free[l] = (free[l] or 0) + 1 end
                end
            end
        end
    end
    local rows = {}
    for l, n in pairs(by) do
        local tok = df.unit_labor[l]
        if tok then
            local wd, mode = detail_for(tok)
            table.insert(rows, {labor = tok, jobs = n, holders = holders[l] or 0, idle = idle[l] or 0,
                                free = free[l] or 0,
                                detail = wd and tostring(wd.name) or nil, mode = mode})
        end
    end
    -- (0.111) work nobody at all can do first, hauling last (ai-hauling counts it): past the limit nobody was put on it
    local function place(r) return r.holders == 0 and 0 or tostring(r.labor):find('^HAUL_') and 2 or 1 end
    table.sort(rows, function(a, b)
        if place(a) ~= place(b) then return place(a) < place(b) end
        return a.jobs > b.jobs
    end)
    local out = {}
    for i = 1, math.min(limit or 12, #rows) do out[i] = rows[i] end
    return out
end

-- Labours carried by a detail the AI may add to (not everybody/nobody), with
-- the dwarves skilled in it who aren't on it.
-- (0.105.119 item33) counted as assign() would pick them: never a
-- recreation member (its labours are off on purpose), and never a dwarf who
-- is on the detail already (the labour is held off by something else: a
-- post, a burrow; putting him on again changes nothing lasting)
function skilled_off(limit)
    local list = details() or {}
    local out = {}
    local seen = {}
    local rec, kept = rec_member_ids(), kept_miner_ids()
    local given, hands = given_state(), nil            -- (0.116) those who may be picked at all: read once, not for each labour
    for _, d in ipairs(list) do
        local okm, m = pcall(function() return df.work_detail_mode[d.flags.mode] end)
        if okm and m ~= 'EverybodyDoesThis' and m ~= 'NobodyDoesThis' then
            for l = 0, df.unit_labor._last_item do
                local okl, allowed = pcall(function() return d.allowed_labors[l] end)
                if okl and allowed and not seen[l] then
                    seen[l] = true
                    local tok = df.unit_labor[l]
                    local sk = enum(df.job_skill, skill_token_for(l))
                    local n = 0
                    if sk then
                        local lost = given_lately(tok, given)                    -- (0.115) as assign() leaves them out
                        if not hands then
                            hands = {}
                            for _, u in ipairs(report_citizens(true)) do
                                if grown(u) and not in_squad(u) and not kept[u.id] and not rec[u.id] then table.insert(hands, {u = u, sk = skills_of(u)}) end
                            end
                        end
                        for _, h in ipairs(hands) do
                            local u = h.u
                            if (h.sk[sk] or 0) >= SKILLED and not lost[u.id] and not u.status.labors[l] and not is_member(d, u.id) then
                                n = n + 1
                            end
                        end
                    end
                    if n > 0 and tok then table.insert(out, {labor = tok, skilled = n, detail = tostring(d.name)}) end
                end
            end
        end
    end
    table.sort(out, function(a, b) return a.skilled > b.skilled end)
    local r = {}
    for i = 1, math.min(limit or 10, #out) do r[i] = out[i] end
    return r
end

local function name_of(u, txt) return U.name_of_raw(u, txt) end   -- (r6) ai-util's, not protected

-- Put up to `count` more dwarves on a job. Mining never past what the digging
-- and the picks want; woodcutting never past the axes. count 0 only puts the
-- details' member lists in order. skip_labors (optional, a list of labour
-- names): a dwarf holding any of them is not picked (fix3: no miner or
-- woodcutter made a hunter); nil leaves the choice as it always was.
-- extra (optional, 0.106 wood): that many of those on it now don't count
-- against the tools (they are about to be taken off).
function assign(job, count, dry_run, txt, min_skill, skip_labors, extra)
    local J = job_spec(job)
    if not J then return {ok = false, rejected = true, error = 'unknown job: ' .. tostring(job)} end
    local labor = enum(df.unit_labor, J.labor)
    if not labor then return {ok = false, error = 'no ' .. J.labor .. ' labour in this DF version'} end
    local repaired = {}
    if not dry_run then
        local list = details() or {}
        for _, d in ipairs(list) do
            if repair(d) then table.insert(repaired, tostring(d.name)) end
        end
        if #repaired > 0 then
            for _, u in ipairs(report_citizens(true)) do recompute(u) end
        end
    end
    if (count or 0) <= 0 then
        return {ok = true, repaired = repaired, assigned = {}}
    end
    -- (13c) only this job's row (and, for mining, the digging waiting): the
    -- whole survey (every job, the map scans, the waiting work) ran here once
    local row, cands, wd = job_row(job)
    local mode = row.mode
    if mode == 'EverybodyDoesThis' then
        return {ok = false, rejected = true, survey = row, repaired = repaired,
                error = ('everybody already does this (the %s work detail is set to everybody)'):format(row.detail or job)}
    end
    if mode == 'NobodyDoesThis' then
        return {ok = false, rejected = true, survey = row, repaired = repaired,
                error = ('the %s work detail is set to nobody (your choice): the AI leaves it'):format(row.detail or job)}
    end
    local n, dig = count, 0
    if job == 'mining' then
        dig = count_designations(5000)
        local want = miners_wanted(dig, row.tools or 0, row.doing + row.candidates)
        n = math.min(n, math.max(0, want - row.doing))
    elseif J.tool then n = math.min(n, math.max(0, (row.tools or 0) - row.doing + (extra or 0))) end
    if n <= 0 then
        return {ok = false, rejected = true, survey = row, repaired = repaired,
                error = job == 'mining'
                    and ('no more miners wanted (%d mining, %d picks free, %d tiles to dig)'):format(row.doing, row.tools or 0, dig)
                    or ('no free %s for another dwarf'):format(J.tool == 'AXE' and 'axe' or 'tool')}
    end
    if min_skill then
        local keep = {}
        for _, c in ipairs(cands) do if (c.skill or 0) >= min_skill then table.insert(keep, c) end end
        cands = keep
    end
    -- (0.106 wood) a pick and an axe are one tool a dwarf (DF wiki, Woodcutter):
    -- a miner made a woodcutter, or the other way round, does one of the two
    if skip_labors == nil and (job == 'mining' or job == 'woodcutting') and wood_on() then
        skip_labors = job == 'mining' and {'CUTWOOD'} or {'MINE', 'HUNT'}
    end
    if type(skip_labors) == 'table' and #skip_labors > 0 then
        local skip = {}
        for _, name in ipairs(skip_labors) do
            local l = enum(df.unit_labor, name)
            if l then table.insert(skip, l) end
        end
        local keep = {}
        for _, c in ipairs(cands) do
            local u = df.unit.find(c.id)
            local held = false
            for _, l in ipairs(skip) do if u and has_labor(u, l) then held = true end end
            if not held then table.insert(keep, c) end
        end
        cands = keep
    end
    do                                   -- (nobody does it: one of them again, but only when there is no other)
        local lost, keep = given_lately(J.labor), {}
        for _, c in ipairs(cands) do if not lost[c.id] then table.insert(keep, c) end end
        if row.doing > 0 and #cands > 0 and #keep == 0 then
            return {ok = false, rejected = true, survey = row, repaired = repaired,
                    error = 'only dwarves are left who were given this work within a fortnight and did not keep it'}
        end
        if #keep > 0 then cands = keep end
    end
    local picked = pick_workers(cands, n)
    if #picked == 0 then
        return {ok = false, rejected = true, survey = row, repaired = repaired,
                error = 'nobody outside the squads left for this job'}
    end
    local names, failed, got = {}, {}, {}
    for _, c in ipairs(picked) do
        local u = df.unit.find(c.id)
        if u and dry_run then
            table.insert(names, name_of(u, txt))
        elseif u then
            if wd then insert_sorted(wd, u.id) end
            local ok = wd and recompute(u)
            if not ok then u.status.labors[labor] = true end   -- (no detail, or an old DFHack: set it directly)
            if has_labor(u, labor) then table.insert(names, name_of(u, txt)); table.insert(got, u.id)
            else table.insert(failed, name_of(u, txt)) end
        end
    end
    if #got > 0 then note_given(J.labor, got) end
    if #names == 0 then
        return {ok = false, survey = row, repaired = repaired,
                error = ('the game didn\'t give the %s labour (to %s)'):format(J.labor, table.concat(failed, ', '))}
    end
    return {ok = true, dry_run = dry_run or nil, job = job, assigned = names, failed = failed, survey = row,
            detail = row.detail, detail_mode = mode, repaired = repaired}
end

-- (0.104.10) Free time: a work detail set to "everybody does this" (DF's
-- default for planting and plant gathering) keeps every dwarf on call, and
-- Enxah's 88 citizens had 167 jobs and 3 idle while 44 badly wanted time with
-- friends. narrow() turns such a detail to "only selected" with the `keep`
-- most skilled at it; widen() turns it back. Only a detail the AI narrowed is
-- ever widened (site data 'ai-overseer/narrowed'); one you set otherwise is
-- left alone.
NARROWED_KEY = 'ai-overseer/narrowed'

function narrowed()
    return U.site_get(NARROWED_KEY, {})
end

-- (0.113) Work details narrowed, widened and trimmed, and the gathering, are in ai-labor-trim.lua.

-- (0.113) this file's locals ai-labor-trim uses, handed on: all functions, tables and fixed values, set once
LABOR_PART_LOCALS = {U = U, report_citizens = report_citizens, enum = enum, grown = grown, in_squad = in_squad, skill = skill, best_other = best_other, ids_of = ids_of, insert_sorted = insert_sorted, recompute = recompute, cand_of = cand_of, citizens = citizens, centre = centre, shrubs = shrubs, name_of = name_of}

-- (0.113) A part beside this file (ai-labor-<part>.lua), run in this module's own environment, so its names stay
-- reqscript('ai-labor').name. A change to a part alone is picked up once ai-labor.lua is touched too, or the game restarts.
PARTS = {'trim'}
PART_VERSIONS = {['ai-labor'] = '0.110.0'}   -- bumped with BRIDGE_VERSION
local function part_path(name)
    local dir = debug.getinfo(1, 'S').source:match('^@(.*[/\\])')
    if dir then
        local f = io.open(dir .. name .. '.lua', 'r')
        if f then f:close() return dir .. name .. '.lua' end
    end
    return dfhack.findScript and dfhack.findScript(name) or nil
end
for _, part in ipairs(PARTS) do
    local name = 'ai-labor-' .. part
    local src = type(PART_SOURCES) == 'table' and PART_SOURCES[name] or nil   -- (tests: loaded from text)
    if src then
        assert(load(src, name, 't', _ENV))()
    else
        local path = part_path(name)
        if not path then error('ai-labor: ' .. name .. '.lua is missing (it goes beside ai-labor.lua)') end
        assert(loadfile(path, 't', _ENV))()
    end
end
