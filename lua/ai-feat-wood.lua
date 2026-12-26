--@ module = true
PART_VERSION = '0.110.0'
-- ai-feat-wood: logs a dwarf can walk to, all year (brain/features/f_wood.py).
--
-- Six forts, five years (5 Dec 2026): felling jobs stood open for seasons
-- with idle axes and the labour held: 0 trees felled in 34 of the 60 seasons
-- that began with 3 or more open. Half of all the trees fell in winter, when
-- few plants are left to gather: the cutters were (inferred) busy with work
-- "everybody does" (gathering 70-200 jobs, smoothing 100-900), and autochop's
-- trees stand anywhere on the map.
--
--   section `wood`     the felling jobs (open, taken, near), the trees near
--                      the ways in that could be marked, each cutter (axe in
--                      hand, what stops him), and the edged axes: in all,
--                      claimed by the squads, free where a cutter can walk.
--   fell_near          {count, wide}: the nearest reachable surface trees marked (wide: beyond NEAR_TILES too)
--                      (never the grove's, near a danger or under an alarm).
--                      No mark is ever lifted: whose it is can't be told.
--   wood_focus         {on}: the cutters do only the work details they are
--                      picked for (DF's own "only do assigned work"), so a
--                      felling job is not outbid by smoothing and gathering;
--                      off: only those the AI marked are given back. Only
--                      while the detail is "only selected"; not under an alarm.
--   wood_crew          {want}: civilian cutters up to `want` who hold neither
--                      a pick nor a hunt (DF lets a dwarf have one of these
--                      tools); a cutter who is mad, caged, or a miner or
--                      hunter as well is taken off once another is on it.
--   wood_axe_back      one axe from a soldier's place back to the woodcutters, who have none.
--   wood_opts          {on}: the brain's wood_on, for ai-labor and ai-forestry;
--                      off gives the focused cutters back too.

local U = reqscript('ai-util')

NEAR_TILES = 40          -- a tree this near a way in (or the centre) is near (arrivals_leash_radius)
WIDE_TILES = 200         -- ...and how far for a fort with no tree left near it (fell_near wide)
FAR_TILES = 75           -- a mark farther than this from all of them is far (reported)
DANGER_TILES = 25        -- no tree marked this near a danger (ai-forestry's)
MARK_MAX = 8             -- a call's cap
FOCUS_KEY = 'ai-overseer/wood_focus'    -- {[unit id] = tick}
NEAR_CACHE = NEAR_CACHE  -- {tick, site, list}: the trees near, once a census

local OPTS_KEY = 'ai-overseer/wood_opts'    -- {on}: read by ai-labor and ai-forestry too

local function F() return reqscript('ai-forestry') end
local function L() return reqscript('ai-labor') end

local function now()
    local ok, t = pcall(U.abs_tick)
    return ok and t or 0
end

-- The alarm in the game now; a read that failed counts as one.
function alarmed()
    local ok, on = pcall(function() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end)
    return not (ok and on == false)
end

local function key(p) return ('%d,%d,%d'):format(p.x, p.y, p.z) end

local function labor(u, token)
    local ok, v = pcall(function() return u.status.labors[df.unit_labor[token]] end)
    return ok and v == true
end

local function pos_of(u)
    local ok, x, y, z = pcall(dfhack.units.getPosition, u)
    if ok and x then return {x = x, y = y, z = z} end
end

local function grown(u) return not (dfhack.units.isChild(u) or dfhack.units.isBaby(u)) end
local function in_squad(u) return u.military.squad_id >= 0 end

-- --- who cuts ------------------------------------------------------------------

function cutters()
    local civil, soldiers = {}, 0
    for _, u in ipairs(U.report_citizens(true)) do
        if grown(u) and labor(u, 'CUTWOOD') then
            if in_squad(u) then soldiers = soldiers + 1 else table.insert(civil, u) end
        end
    end
    return civil, soldiers
end

-- An edged axe a dwarf can use one-handed (the DF wiki: training axes have no
-- edge and great axes are never taken up for it), read as unfit only when DF says so.
local function axe_in_hand(u)
    local ok, yes = pcall(function()
        for _, inv in ipairs(u.inventory) do
            if L().cutting_axe(inv.item) then return true end
        end
        return false
    end)
    if ok then return yes end
    return nil
end

local function focused(u)
    local ok, v = pcall(function() return u.flags4.only_do_assigned_jobs end)
    return ok and v == true
end

-- The mark on or off, and his labours worked out afresh from the details (the
-- mark changes none by itself: lua/ai-hauling.lua sync_hauling). Without that a dwarf whose labours another rule
-- had recomputed while he was marked (ai-labor narrow, widen, assign), or who
-- was in the recreation burrow then, came back without the work "everybody does".
local function set_focus(u, on)
    if not pcall(function() u.flags4.only_do_assigned_jobs = on end) then return false end
    if dfhack.units.setAutomaticProfessions then pcall(dfhack.units.setAutomaticProfessions, u) end
    return true
end

-- What keeps a cutter from ever cutting, or nil.
function unfit(u, rec)
    local why = L().idle_excuse(u, rec)
    if why then return why end
    if labor(u, 'MINE') then return 'miner' end
    if labor(u, 'HUNT') then return 'hunter' end
    return nil
end

-- --- trees and jobs --------------------------------------------------------------

-- The surface ways in and the fort's centre: what "near" is measured from.
function spots()
    local out = {}
    pcall(function()
        local B = reqscript('ai-builder')
        pcall(function() for _, a in ipairs(B.surface_anchors() or {}) do table.insert(out, a) end end)
        if #out == 0 then
            local c = B.found_center()
            if c then table.insert(out, c) end
        end
    end)
    return out
end

function dist(sp, p)
    local best
    for _, a in ipairs(sp) do
        local d = math.max(math.abs(a.x - p.x), math.abs(a.y - p.y)) + 2 * math.abs(a.z - p.z)
        if not best or d < best then best = d end
    end
    return best
end

local function own_marks()
    local ok, d = pcall(function() return reqscript('ai-feat-tree').own() end)
    return ok and type(d) == 'table' and d or {}
end

-- The open felling jobs: {{x, y, z, taken, suspended}...}; nil when unread.
function fell_jobs()
    local out = {}
    local ok = pcall(function()
        local link = df.global.world.jobs.list.next
        while link do
            local j = link.item
            if j and df.job_type[j.job_type] == 'FellTree' then
                table.insert(out, {x = j.pos.x, y = j.pos.y, z = j.pos.z, taken = dfhack.job.getWorker(j) ~= nil,
                                   suspended = j.flags.suspend == true})
            end
            link = link.next
        end
    end)
    return ok and out or nil
end

local function walker(civil)
    for _, u in ipairs(civil) do
        local p = pos_of(u)
        if p then return p end
    end
    return F().anchor()
end

local function in_grove(g, t)
    return type(g) == 'table' and g.x1 and g.z == t.z and t.x >= g.x1 and t.x <= g.x2 and t.y >= g.y1 and t.y <= g.y2
end

-- May a cutter be sent to the tree at t? Near, on the surface, not the grove's,
-- no danger about, a way there. dangers: U.danger_spots(). Also why not.
function good_tree(t, sp, from, grove, dangers, wide)
    local d = dist(sp, t)
    if not d or d > (wide and WIDE_TILES or NEAR_TILES) or in_grove(grove, t) then return false, 'far' end
    if U.near_danger(dangers, t.x, t.y, t.z, DANGER_TILES) then return false, 'danger' end
    if not F().tree_reachable(from, t.x, t.y, t.z) then return false, 'way' end
    return true
end

-- May the tree at t still be marked? DF turns a mark into a felling job and
-- clears the tile's designation, so a census (which reads the tile) calls a
-- tree with an open job unmarked; and a wide trunk is marked on another tile
-- than its own. DFHack's canMarkPlant looks at both. Can't be asked: yes.
local function markable(t)
    local ok, yes = pcall(function()
        local plant = dfhack.maps.getPlantAtTile(t.x, t.y, t.z)
        return plant ~= nil and dfhack.designations.canMarkPlant(plant)
    end)
    return not ok or yes ~= false
end

-- Up to `most` unmarked surface trees good to fell, nearest first (`c`: a
-- census), and how many nearer ones stood near a danger.
function near_trees(c, sp, from, dangers, most, wide)
    local grove, risky = F().grove_rect(), 0
    local list = {}
    for _, t in ipairs(c.trees) do
        if t.where == 'surface' and not t.marked then
            local d = dist(sp, t)
            if d and d <= (wide and WIDE_TILES or NEAR_TILES) then table.insert(list, {t = t, d = d}) end
        end
    end
    table.sort(list, function(a, b)
        if a.d ~= b.d then return a.d < b.d end
        return key(a.t) < key(b.t)
    end)
    local out = {}
    for _, e in ipairs(list) do
        if #out >= most then break end
        local ok, why = good_tree(e.t, sp, from, grove, dangers, wide)
        if ok and markable(e.t) then table.insert(out, e) elseif why == 'danger' then risky = risky + 1 end
    end
    return out, risky
end

local function near_count(sp, from, dangers)
    local c = F().census_sliced()
    if not NEAR_CACHE or NEAR_CACHE.tick ~= c.tick or NEAR_CACHE.site ~= c.site then
        NEAR_CACHE = {tick = c.tick, site = c.site, n = #near_trees(c, sp, from, dangers, MARK_MAX)}
    end
    return NEAR_CACHE.n
end

-- --- axes -------------------------------------------------------------------------

-- {all, claimed, free, held}: claimed: DF gave it to a squad's place; held: in
-- a civilian cutter's hands; free: neither, not forbidden, within a walk.
function axes(from, civil)
    local eq
    pcall(function() eq = df.global.plotinfo.equipment end)
    local claimed, work = {}, {}
    local known = pcall(function()
        for _, id in ipairs(eq.items_assigned.WEAPON) do claimed[id] = true end
        for _, id in ipairs(eq.work_weapons) do work[id] = true end
    end)
    local mine = {}
    for _, u in ipairs(civil) do mine[u.id] = true end
    local out = {all = 0, claimed = 0, free = 0, held = 0, far = 0, unread = not known or nil}
    for _, it in ipairs(df.global.world.items.other.WEAPON) do
        if L().cutting_axe(it) and U.item_free(it, {in_job = true, held = true, artifact = true}) then
            out.all = out.all + 1
            local h = dfhack.items.getHolderUnit(it)
            if h and mine[h.id] then out.held = out.held + 1
            elseif (h and in_squad(h)) or (claimed[it.id] and not work[it.id]) then out.claimed = out.claimed + 1
            elseif not h then
                local x, y, z = dfhack.items.getPosition(it)
                local ok, yes = pcall(function() return dfhack.maps.canWalkBetween(from, xyz2pos(x, y, z)) end)
                if x and from and ok and yes then out.free = out.free + 1 else out.far = out.far + 1 end
            end
        end
    end
    return out
end

-- --- the section ------------------------------------------------------------------

function report()
    local civil, soldiers = cutters()
    local from, sp = walker(civil), spots()
    local rec = L().rec_member_ids()
    local st = U.site_get(FOCUS_KEY, {})
    local out = {v = 2, cutters = {}, soldier_cutters = soldiers, focus = 0}
    for _, u in ipairs(civil) do
        local row = {id = u.id, axe = axe_in_hand(u), unfit = unfit(u, rec)}
        pcall(function() if u.job.current_job then row.job = df.job_type[u.job.current_job.job_type] end end)
        if focused(u) then row.focus = true end
        table.insert(out.cutters, row)
    end
    local mode
    pcall(function() _, mode = L().detail_for('woodcutting') end)
    out.mode, out.on = mode, U.site_get(OPTS_KEY, {}).on == true
    local fit = {}
    for _, row in ipairs(out.cutters) do if not row.unfit then fit[tostring(row.id)] = true end end
    out.focus_stale = 0                     -- marked by the AI, no fit cutter any more
    for id in pairs(st) do
        out.focus = out.focus + 1
        if not fit[id] then out.focus_stale = out.focus_stale + 1 end
    end
    local okd, dangers = pcall(U.danger_spots)
    if not okd or type(dangers) ~= 'table' then dangers = nil end
    local grove = F().grove_rect()
    local jobs = fell_jobs()
    if jobs then
        out.open, out.taken, out.suspended, out.near_open, out.far_open = #jobs, 0, 0, 0, 0
        local mine = own_marks()
        out.wide_open, out.wide_all = 0, 0                   -- (0.110) those marked beyond, for want of a near one
        local tree, people                  -- (0.113) far_lift: those of far_open that tree_far would lift
        pcall(function() tree, people = reqscript('ai-feat-tree').meant, dfhack.units.getCitizens(true) end)
        out.far_lift = tree and people and 0 or nil
        out.near_all = 0                    -- (0.107) every one within NEAR_TILES, whatever keeps it from being cut
        for _, j in ipairs(jobs) do
            if j.taken then out.taken = out.taken + 1 end
            if j.suspended then out.suspended = out.suspended + 1 end
            local d = dist(sp, j)
            local _, where = F().tile_class(j.x, j.y, j.z)
            if d and d > NEAR_TILES and (mine[key(j)] or {}).kind == 'wide' then
                out.wide_all = out.wide_all + 1
                if not j.suspended and dangers and good_tree(j, sp, from, grove, dangers, true) then out.wide_open = out.wide_open + 1 end
            end
            if not j.suspended and where == 'surface' and dangers and good_tree(j, sp, from, grove, dangers) then
                out.near_open = out.near_open + 1
            end
            if d and d <= NEAR_TILES and where == 'surface' then out.near_all = out.near_all + 1 end
            if d and d > FAR_TILES and not mine[key(j)] then
                out.far_open = out.far_open + 1
                if out.far_lift and where == 'surface' and not j.taken and not tree(mine, people, j) then out.far_lift = out.far_lift + 1 end
            end
        end
    end
    pcall(function() out.trees_removed = df.global.plotinfo.trees_removed end)
    if dangers then
        local okn, n = pcall(near_count, sp, from, dangers)
        if okn then out.near_trees = n end
    end
    local oka, a = pcall(axes, from, civil)
    if oka then out.axes = a end
    return out
end

-- --- the actions --------------------------------------------------------------------

function fell_near(a)
    local n = math.floor(tonumber(a.count) or 0)
    if n < 1 then return {ok = false, rejected = true, error = 'fell_near needs count 1+'} end
    n = math.min(n, MARK_MAX)
    if alarmed() then return {ok = false, rejected = true, error = 'the alarm is up (or can\'t be read): no tree is marked'} end
    local sp = spots()
    if #sp == 0 then return {ok = false, rejected = true, error = 'no way in and no centre to measure from'} end
    local from = walker((cutters()))
    if not from then return {ok = false, rejected = true, error = 'no dwarf on the map to walk to a tree'} end
    -- (a read that failed is no "no danger")
    local okd, dangers = pcall(U.danger_spots)
    if not okd or type(dangers) ~= 'table' then
        return {ok = false, rejected = true, error = 'the dangers could not be read'}
    end
    local c = F().census(true)
    local marked, first, last = {}, nil, nil
    local picks, skipped = near_trees(c, sp, from, dangers, n, a.wide == true)
    for _, r in ipairs(picks) do
        local t = r.t
        local ok = a.dry_run == true
        if not ok then
            pcall(function()
                local plant = dfhack.maps.getPlantAtTile(t.x, t.y, t.z)
                ok = plant ~= nil and dfhack.designations.markPlant(plant) ~= false
            end)
        end
        if ok then
            table.insert(marked, key(t))
            first, last = first or r.d, r.d
            if a.dry_run ~= true then
                t.marked = true
                if r.d > NEAR_TILES then pcall(function() reqscript('ai-feat-tree').own_add(t.x, t.y, t.z, 'wide') end) end
            end
        end
    end
    if #marked == 0 then
        return {ok = false, rejected = true, near_danger = skipped > 0 and skipped or nil,
                error = skipped > 0 and 'every tree near the fort stands near a danger'
                    or ('no unmarked tree within %d tiles of the ways in that a dwarf can walk to'):format(a.wide == true and WIDE_TILES or NEAR_TILES)}
    end
    NEAR_CACHE = nil
    return {ok = true, marked = #marked, trees = marked, nearest = first, farthest = last,
            dry_run = a.dry_run or nil}
end

function focus(a)
    if type(a.on) ~= 'boolean' then return {ok = false, rejected = true, error = 'wood_focus needs on: true or false'} end
    local st = U.site_get(FOCUS_KEY, {})
    local set, back = {}, {}
    local want = {}
    if a.on then
        if alarmed() then return {ok = false, rejected = true, error = 'the alarm is up (or can\'t be read)'} end
        local _, mode = L().detail_for('woodcutting')
        if mode ~= 'OnlySelectedDoesThis' then       -- (everybody a woodcutter: the whole fort would be marked)
            return {ok = false, rejected = true, error = 'the woodcutters\' work detail is not "only selected"'}
        end
        local rec = L().rec_member_ids()
        for _, u in ipairs((cutters())) do
            if not unfit(u, rec) then want[tostring(u.id)] = u end
        end
        if next(want) == nil then
            return {ok = false, rejected = true, error = 'no civilian woodcutter fit for it'}
        end
    end
    -- those marked before who are no cutter now, or all of them (off)
    for id in pairs(st) do
        if not want[id] then
            local u = df.unit.find(tonumber(id))
            local ok = a.dry_run == true or not u or set_focus(u, false)
            if ok then                               -- (one that failed stays on record: tried again)
                if not a.dry_run then st[id] = nil end
                table.insert(back, id)
            end
        end
    end
    for id, u in pairs(want) do
        if not st[id] and not focused(u) then      -- (one the player or the hauling rule marked stays theirs)
            local ok = a.dry_run == true or set_focus(u, true)
            if ok then
                table.insert(set, id)
                if not a.dry_run then st[id] = now() end
            end
        end
    end
    if not a.dry_run then U.site_put(FOCUS_KEY, st) end
    return {ok = true, on = a.on, set = set, given_back = back, dry_run = a.dry_run or nil}
end

function crew(a)
    local want = math.floor(tonumber(a.want) or 0)
    if want < 1 or want > 10 then return {ok = false, rejected = true, error = 'wood_crew needs want 1-10'} end
    local wd, mode = L().detail_for('woodcutting')
    if not wd or mode ~= 'OnlySelectedDoesThis' then
        return {ok = false, rejected = true, error = 'the woodcutters\' work detail is not "only selected": left as it is'}
    end
    local rec = L().rec_member_ids()
    local fit, bad = 0, {}
    for _, u in ipairs((cutters())) do
        if unfit(u, rec) then table.insert(bad, u) else fit = fit + 1 end
    end
    local added, r = {}, nil
    if fit < want then
        -- (assign never goes past the axes: the unfit ones' places count as free)
        r = L().assign('woodcutting', want - fit, a.dry_run == true, dfhack.df2utf, nil, {'MINE', 'HUNT'}, #bad)
        if r.ok then added = r.assigned or {} end
    end
    if fit + #added < 1 then
        return {ok = false, rejected = true, error = 'no other dwarf for the axes: ' .. tostring(r and r.error or 'nobody')}
    end
    local off = 0
    -- a detail the player made for more than woodcutting: nobody loses his other work
    local mixed = false
    for l = 0, df.unit_labor._last_item or -1 do
        if l ~= df.unit_labor.CUTWOOD and wd.allowed_labors[l] then mixed = true end
    end
    for _, u in ipairs(bad) do
        if a.dry_run == true and not mixed then off = off + 1
        elseif not mixed and L().leave_detail(wd, u, 'CUTWOOD') then off = off + 1 end
    end
    if #added == 0 and off == 0 then
        return {ok = false, rejected = true, error = tostring(r and r.error or ('%d fit cutters already'):format(fit))}
    end
    return {ok = true, added = added, taken_off = off, fit = fit + #added, dry_run = a.dry_run or nil}
end

-- (0.107.4) No axe left for the woodcutters and the fort can't make one (the brain's to know): one of
-- the soldiers' given back, never in an alarm, nor while the cutters have one or a free one lies in reach.
function axe_back(a)
    if alarmed() then return {ok = false, rejected = true, error = 'the alarm is up (or can\'t be read): the soldiers keep the axes'} end
    local civil = cutters()
    local from = walker(civil)
    local ax = axes(from, civil)
    if ax.unread then return {ok = false, rejected = true, error = 'the equipment lists could not be read'} end
    if ax.held + ax.free > 0 then return {ok = false, rejected = true, error = 'the woodcutters have an axe'} end
    return reqscript('ai-military-gear').release_axe(a.dry_run == true, L().cutting_axe, from)
end

function opts(a)
    if type(a.on) ~= 'boolean' then return {ok = false, rejected = true, error = 'wood_opts needs on: true or false'} end
    local back
    if not a.on then back = focus({on = false, dry_run = a.dry_run}) end
    if not a.dry_run then U.site_put(OPTS_KEY, {on = a.on}) end
    return {ok = true, on = a.on, given_back = back and back.given_back, dry_run = a.dry_run or nil}
end

FEATURE = {
    name = 'wood',
    actions = {fell_near = fell_near, wood_focus = focus, wood_crew = crew, wood_opts = opts,
               wood_axe_back = axe_back},
    dry_ok = {'fell_near', 'wood_focus', 'wood_crew', 'wood_opts', 'wood_axe_back'},
    halted_ok = {},
    sections = {wood = function() return report() end},
    pulse = {},
}
