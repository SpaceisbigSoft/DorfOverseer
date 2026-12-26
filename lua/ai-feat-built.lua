-- ai-feat-built (0.106): every building ordered is followed until it stands.
--
-- 5 Dec run: weapon traps waited in 98 of 124 season reports, in all six forts,
-- from the first autumn to the end, and the bridge had answered "ok" each time.
-- The report's `planned` (buildingplan's waiting ones, 40 at most) carries no
-- age, and nothing said which building waits for a part, for a way there or
-- for a worker.
--
--   section built_watch   every building not finished, the longest waiting
--     first: its age in days (kept in the save), and what it waits for, from
--     the game itself: parts (buildingplan's own words), no way there for any
--     citizen, no citizen with the labour, a suspended job, or a builder on it.
--     `gone`: the last ones that vanished before they were built.
--   action built_replan   {ids, as}: one not begun is taken off and placed again:
--     as = 'stonefall'  a weapon trap as a stone-fall trap (a boulder, no blade)
--     as = 'again'      the same thing on the same tile (fresh parts, a fresh job)
--     Only one the AI itself planned (ai-gates' record of its gate pieces and
--     traps, by building id); anything else, the player's too, is only reported.
--     Never one a dwarf is working on, a named one, a lever, a bridge, a
--     floodgate, a hatch or a well (their own rules keep those).
--   `more` in the section: the ids of the unfinished ones not among its rows.
--   (0.109) buildingplan gives each part to whichever building asked first (one queue a part, by age): on 5 and
--     23 Dec the wells waited up to 135 days for a mechanism behind 11 traps, the gates' lever links too.
--   `first` in the section: the wells, the levers and the AI's gate pieces that wait for a part, each with its
--     places in the queues; `spare`: the AI's planned traps that hold a mechanism but wait for another part.
--   action built_first   {ids}: these to the front of their queues, the first named first
--   spare_mechanisms(n)  (link_lever's `spare`): so many of those traps placed again, at the end of the queue:
--     their mechanisms are free at once, and the link takes them before buildingplan's next look
--   (0.109.1) `shops` in the section: the workshops and furnaces unfinished, by kind.
--@module = true

PART_VERSION = '0.110.0'

local U = reqscript('ai-util')

KEY = 'ai-overseer/built'
DAY = 1200
ROWS_MAX = 60               -- rows reported
WALLS_MAX = 15              -- ...of them constructions (walls, floors)
SEEN_MAX = 400              -- buildings kept in the save
GONE_MAX = 30
OWED_MAX, OWED_TRIES = 12, 14      -- taken off and refused by the game: asked again once a day, so often
IDS_MAX = 8                 -- replanned a call
FIRST_MAX = 12              -- put first in the queues of parts a call
SHOP_WAIT_DAYS = 84         -- (0.109.1) a workshop unbuilt so long is no longer in `shops`

-- quickfort's keys of what may be placed again as it was
AGAIN = {Door = 'd', Bed = 'b', Table = 't', Chair = 'c', Cabinet = 'f', Box = 'h', Statue = 's',
         Armorstand = 'a', Weaponrack = 'r', Coffin = 'n'}      -- (0.111) and a coffin: one not begun holds nobody
TRAPS = {StoneFallTrap = 'Ts', WeaponTrap = 'Tw', CageTrap = 'Tc'}

local function builder() return reqscript('ai-builder') end

function now_tick() return U.now_tick() end

function load_state()
    local d = U.site_get(KEY, {})
    d.seen = type(d.seen) == 'table' and d.seen or {}
    d.gone = type(d.gone) == 'table' and d.gone or {}
    d.owed = type(d.owed) == 'table' and d.owed or {}
    return d
end

function kind_of(b) return df.building_type[b:getType()] or tostring(b:getType()) end

function trap_of(b)
    local ok, t = pcall(function() return df.trap_type[b.trap_type] end)
    return ok and t or nil
end

function unfinished(b)
    local ok, yes = pcall(function()
        local k = kind_of(b)
        return k ~= 'Civzone' and k ~= 'Stockpile' and b:getBuildStage() < b:getMaxBuildStage()
    end)
    return ok and yes
end

-- its building job, and whether it is being taken down instead
local function job_of(b)
    for _, j in ipairs(b.jobs) do
        local t = df.job_type[j.job_type]
        if t == 'DestroyBuilding' then return nil, true end
        if t == 'ConstructBuilding' then return j, false end
    end
    return nil, false
end

-- how many grown citizens hold a labour (memo: once a report); nil: not known
local function holders(lab, memo)
    if memo[lab] == nil then
        local ok, n = pcall(function()
            local c = 0
            for _, u in ipairs(dfhack.units.getCitizens(true)) do
                if dfhack.units.isAdult(u) and u.status.labors[lab] then c = c + 1 end
            end
            return c
        end)
        memo[lab] = ok and n or false
    end
    return memo[lab] or nil
end

-- Can any citizen walk to it or beside it? nil: not known
local function reached(b, groups)
    if type(groups) ~= 'table' or next(groups) == nil then return nil end
    local ok, yes = pcall(function()
        for x = b.x1 - 1, b.x2 + 1 do
            for y = b.y1 - 1, b.y2 + 1 do
                if groups[dfhack.maps.getWalkableGroup(xyz2pos(x, y, b.z)) or 0] then return true end
            end
        end
        return false
    end)
    if ok then return yes end
    return nil
end

-- (0.110 3.4) out of every citizen's reach now, and that known for certain
function out_of_reach(b)
    local ok, groups = pcall(function() return builder().citizen_groups() end)
    return ok and reached(b, groups) == false
end

-- Did the AI plan it? Not known: no.
function own(b)
    local ok, yes = pcall(function() return reqscript('ai-gates').ai_planned_building(b) end)
    return ok and yes == true
end

-- (0.110 3.4) or furniture of a level the AI built, while finished_on
function level_piece(b)
    local ok, yes = pcall(function() return AGAIN[kind_of(b)] ~= nil and reqscript('ai-feat-finished').level_piece(b, true) end)
    return ok and yes == true
end

-- (0.113) The near-gates burrow (the work leash's, a danger's) keeps its members from what lies past it. In game 2 of 25 Dec a
-- snatcher's burrow of 25 tiles held 47 civilians for a month, the shore well stood 42 tiles out, and it read "nobody has come".
-- nil: nobody is kept from it; 'site', or 'parts' and how many of them lie past it (a dwarf turned back lets fall what he carried).
function hold()        -- (ai-build-hours asks it too)
    local N = reqscript('ai-near-gates')
    local d = U.site_get(N.STATE_KEY, {})
    return d.on == true and next(d.members or {}) ~= nil and reqscript('ai-society').find_burrow(N.BURROW_NAME) or nil
end

function kept_from(b, j, burrow)
    local function past(x, y, z) return x ~= nil and not dfhack.burrows.isAssignedTile(burrow, xyz2pos(x, y, z)) end
    if past(b.centerx, b.centery, b.z) then return 'site' end
    local n = 0
    for _, r in ipairs(j and j.items or {}) do if past(dfhack.items.getPosition(r.item)) then n = n + 1 end end
    if n > 0 then return 'parts', n end
end

local function describe(b, rec, now, tools)
    local r = {id = b.id, kind = kind_of(b), x = b.centerx, y = b.centery, z = b.z, e = tools.ez(b.z),
               days = math.max(0, (now - rec.t) // DAY), re = rec.re or nil, back = rec.back, back_why = rec.back and rec.why or nil, own = own(b) or level_piece(b) or nil}
    if r.kind == 'Trap' then r.trap = trap_of(b) end
    local j = job_of(b)
    local okp, planned = pcall(function() return tools.bp and tools.bp.isPlannedBuilding(b) end)
    if okp and planned then
        r.planned = true
        local okn, n = pcall(function() return #j.job_items.elements end)
        for k = 0, (okn and n or 0) - 1 do
            local okd, d = pcall(tools.bp.getDescString, b, k)
            local want = okd and tostring(d):sub(1, 60) or nil
            if want and not want:match('^%s*0 ') then
                r.wants = r.wants or {}
                table.insert(r.wants, want)
            end
        end
    end
    r.reach = reached(b, tools.groups)
    if not j then
        r.nojob = true
        return r
    end
    r.worker = dfhack.job.getWorker(j) ~= nil or nil
    if tools.hold and not r.worker and not r.planned then
        local okk, what, n = pcall(kept_from, b, j, tools.hold)
        if okk then r.kept, r.kept_parts = what, n end
    end
    if j.flags.suspend then
        r.suspended = true
        local okw, w = pcall(function()
            local fn = tools.sm.suspendmanager_suspensionDescription or tools.sm.suspensionDescription
            return fn(j)
        end)
        if okw and w and tostring(w) ~= '' then r.why = tostring(w):sub(1, 80) end
    elseif not r.worker then
        local okl, lab = pcall(function() return reqscript('ai-labor').job_labor(j) end)
        if okl and type(lab) == 'number' and lab >= 0 then
            r.labour, r.holders = df.unit_labor[lab], holders(lab, tools.memo)
        end
    end
    return r
end

-- (0.109.1) a workshop's or furnace's kind by the brain's names, else nil
function shop_kind(b)
    local ok, n = pcall(function()
        local t = b:getType()
        if t == df.building_type.Furnace then return df.furnace_type[b.type] end
        if t == df.building_type.Workshop then return reqscript('ai-paper').shop_name(b) end
    end)
    return ok and n or nil
end

-- What may not wait behind traps and furniture: a well, a lever, the AI's gate pieces. 0: nothing special.
GATE_PIECE = {Bridge = true, Floodgate = true, Hatch = true, Door = true}
function essential(b)
    local kind = kind_of(b)
    return kind == 'Well' or kind == 'Trap' and trap_of(b) == 'Lever' or GATE_PIECE[kind] == true and own(b)
end

-- buildingplan's own words for each part of a planned building: {want, n still wanted, thing}
function wants_of(b, bp)
    local out, j = {}, job_of(b)
    local okn, n = pcall(function() return #j.job_items.elements end)
    for k = 0, (okn and n or 0) - 1 do
        local okd, d = pcall(bp.getDescString, b, k)
        local left, thing = tostring(okd and d or ''):match('^%s*(%d+)%s+(.+)$')
        if left then
            local okq, q = pcall(bp.getQueuePosition, b, k)
            table.insert(out, {left = tonumber(left), thing = thing:gsub('%s*%(.*%)$', ''):lower(),
                               q = okq and tonumber(q) or nil})
        end
    end
    return out
end

local function is_planned(b, bp)
    local ok, yes = pcall(function() return bp and bp.isPlannedBuilding(b) end)
    return ok and yes == true
end

-- An AI trap not begun that holds its mechanism and waits for something else?
function spare_trap(b, bp)
    if kind_of(b) ~= 'Trap' or not TRAPS[trap_of(b) or ''] or not is_planned(b, bp) then return false end
    if replan_key(b, 'again') == nil then return false end
    local held, short = false, false
    for _, w in ipairs(wants_of(b, bp)) do
        if w.thing:find('^mechanism') then held = w.left == 0
        elseif w.left > 0 then short = true end
    end
    return held and short
end

-- (0.109.1) What replan took off and the game would not place again (someone or something on the tile): its plan was
-- lost for good. Asked again once a day; dropped once anything stands there. True when the record changed.
function pay_owed(st, now)
    local keep, changed = {}, false
    for _, o in ipairs(st.owed) do
        local pos = {x = o.x, y = o.y, z = o.z}
        local okb, there = pcall(function() return dfhack.buildings.findAtTile(xyz2pos(o.x, o.y, o.z)) end)
        if o.at > now then o.at, changed = now, true end                 -- (an older save)
        if okb and there then changed = true
        elseif not okb or now - o.at < DAY or reqscript('ai-status').is_halted() then table.insert(keep, o)
        else
            o.at, o.n, changed = now, o.n + 1, true
            if place(o.key, pos, o.room) then
                local nb = dfhack.buildings.findAtTile(xyz2pos(o.x, o.y, o.z))
                if nb then st.seen[tostring(nb.id)] = {t = o.t or now, k = kind_of(nb), x = o.x, y = o.y, z = o.z, re = true} end
            elseif o.n < OWED_TRIES then table.insert(keep, o) end
        end
    end
    st.owed = keep
    return changed
end

-- (the features' `ensure`, not the report: a report only reads)
function settle_owed()
    local st = load_state()
    if #st.owed > 0 and pay_owed(st, now_tick()) then U.site_put(KEY, st); LAST = nil end
end

-- (0.113) Builders the game turned back ("... cancels Construct building: Dangerous terrain"): counted at the piece they
-- stood by. The shore well of 25 Dec waited 97 days in one game and stood in none of five; it was told as "nobody has
-- come", while the states show a builder on it and the game its word for turning one back. True when a record changed.
NEAR_BUILDER, HEARD = 6, HEARD or nil
function turned_back(open_, now)
    local from, any = HEARD, false
    HEARD = now
    if not from or from >= now then return false end
    local ok, list = pcall(function() return reqscript('ai-hazards').announcements(from + 1) end)
    for _, r in ipairs(ok and type(list) == 'table' and list or {}) do
        local why = tostring(r.text):lower():match('cancels construct building: (.+)')
        if why and r.x then
            local best, far
            for _, o in ipairs(open_) do
                -- from its edge, not its middle; one on another level only where none is near on his own
                local d = math.max((o.b.x1 or o.b.centerx) - r.x, r.x - (o.b.x2 or o.b.centerx),
                                   (o.b.y1 or o.b.centery) - r.y, r.y - (o.b.y2 or o.b.centery), 0)
                local dz = math.abs(o.b.z - r.z)
                if d <= NEAR_BUILDER and dz <= 1 then
                    d = d + dz * (NEAR_BUILDER + 1)
                    if not far or d < far then best, far = o.rec, d end
                end
            end
            if best then any = true; best.back, best.why = (tonumber(best.back) or 0) + 1, why:gsub('[%.%s]+$', ''):sub(1, 40) end
        end
    end
    return any
end

-- (0.117) how each piece stood at the last look, for the line that tells it gone. 26 Dec: 13 beds and a lever twice of
-- the refuge vanished 1 to 7 days after they were placed, and nothing written said from which state.
WAS = WAS or {}
local function state_word(r)
    if r.worker then return 'a builder at it' end
    if r.wants then return 'waiting for parts' end
    if r.nojob then return 'no building job' end
    if r.suspended then return 'suspended (' .. tostring(r.why or 'no word why'):sub(1, 40) .. ')' end
    return 'its job waiting for a builder'
end

function watch()
    local now = now_tick()
    local st = load_state()
    local changed, there, open_ = false, {}, {}
    for _, b in ipairs(df.global.world.buildings.all) do
        if unfinished(b) and not select(2, job_of(b)) then
            local k = tostring(b.id)
            there[k] = true
            local rec = st.seen[k]
            if type(rec) ~= 'table' or type(rec.t) ~= 'number' or rec.t > now then
                rec = {t = now, k = kind_of(b), x = b.centerx, y = b.centery, z = b.z}
                st.seen[k], changed = rec, true
            end
            table.insert(open_, {b = b, rec = rec})
        end
    end
    -- the ones followed that wait no more: they stand, or are gone unbuilt
    for k, rec in pairs(st.seen) do
        if not there[k] then
            st.seen[k], changed = nil, true
            local b = df.building.find(tonumber(k) or -1)
            local stands = b ~= nil
            if not stands and rec.k == 'Construction' then
                local okc, c = pcall(function() return dfhack.constructions.findAtTile(xyz2pos(rec.x, rec.y, rec.z)) end)
                stands = not okc or c ~= nil
            end
            if stands then st.done = (st.done or 0) + 1
            else
                table.insert(st.gone, {id = tonumber(k), k = rec.k, x = rec.x, y = rec.y, z = rec.z, at = now,
                                       days = math.max(0, (now - (tonumber(rec.t) or now)) // DAY), last = WAS[k]})
                while #st.gone > GONE_MAX do table.remove(st.gone, 1) end
            end
        end
    end
    table.sort(open_, function(p, q)
        if p.rec.t ~= q.rec.t then return p.rec.t < q.rec.t end
        return p.b.id < q.b.id
    end)
    for i = #open_, SEEN_MAX + 1, -1 do st.seen[tostring(open_[i].b.id)] = nil end
    if turned_back(open_, now) then changed = true end
    if changed then U.site_put(KEY, st) end
    local tools = {memo = {}, ez = function(z) return z end}
    pcall(function() local off = builder().elevation_offset(); tools.ez = function(z) return z + off end end)
    pcall(function() tools.bp = require('plugins.buildingplan') end)
    pcall(function() tools.sm = require('plugins.suspendmanager') end)
    pcall(function() tools.groups = builder().citizen_groups() end)
    pcall(function() tools.hold = hold() end)
    local out = {n = #open_, done = st.done or 0, tick = now, list = {}, gone = #st.gone > 0 and st.gone or nil}
    local walls, more, was = 0, {}, {}
    for _, o in ipairs(open_) do
        local wall = o.rec.k == 'Construction'
        if wall then walls = walls + 1 end
        if #out.list < ROWS_MAX and not (wall and walls > WALLS_MAX) then
            local ok, r = pcall(describe, o.b, o.rec, now, tools)
            if ok then
                table.insert(out.list, r)
                was[tostring(o.b.id)] = state_word(r)
            else
                out.unread = (out.unread or 0) + 1
                table.insert(more, o.b.id)
            end
        else table.insert(more, o.b.id) end
    end
    if #more > 0 then out.more = more end
    WAS = was
    local first, spare = {}, 0
    for _, o in ipairs(open_) do
        pcall(function()
            if #first < FIRST_MAX and is_planned(o.b, tools.bp) and essential(o.b) then
                local q
                for _, w in ipairs(wants_of(o.b, tools.bp)) do
                    if w.left > 0 and w.q and w.q > 0 then q = q or {}; q[w.thing] = w.q end
                end
                if q then
                    local kind = kind_of(o.b)
                    table.insert(first, {id = o.b.id, kind = kind == 'Trap' and 'Lever' or kind, x = o.b.centerx,
                                         y = o.b.centery, e = tools.ez(o.b.z), days = math.max(0, (now - o.rec.t) // DAY),
                                         q = q})
                end
            elseif spare_trap(o.b, tools.bp) then spare = spare + 1 end
        end)
    end
    if #first > 0 then out.first = first end
    pcall(function()
        local shops = {}
        for _, o in ipairs(open_) do
            local kind = shop_kind(o.b)
            -- (0.109.1) one out of reach, or this old, won't come: it holds no new one back
            local days = (now - o.rec.t) // DAY
            if kind and days < SHOP_WAIT_DAYS and reached(o.b, tools.groups) ~= false then shops[kind] = (shops[kind] or 0) + 1 end
        end
        if next(shops) then out.shops = shops end
    end)
    if spare > 0 then out.spare = spare end
    return out
end

local function plan_tool()
    local ok, bp = pcall(require, 'plugins.buildingplan')
    return ok and bp and bp.makeTopPriority and bp or nil
end

function make_first(a)
    if type(a.ids) ~= 'table' or #a.ids == 0 then return {ok = false, rejected = true, error = 'built_first needs ids'} end
    local bp = plan_tool()
    if not bp then return {ok = false, error = 'buildingplan has no makeTopPriority here'} end
    local out = {ok = true, moved = {}, dry_run = a.dry_run or nil}
    for i = math.min(#a.ids, FIRST_MAX), 1, -1 do        -- the last first: each goes before those put there already
        local id = math.tointeger(tonumber(a.ids[i]))
        local b = id and df.building.find(id) or nil
        if b and unfinished(b) and is_planned(b, bp) and essential(b)
                and (a.dry_run or pcall(bp.makeTopPriority, b)) then
            table.insert(out.moved, 1, id)
        end
    end
    if not a.dry_run then LAST = nil end
    if #out.moved == 0 then return {ok = false, rejected = true, error = 'none of them waits for a part any more'} end
    return out
end

-- Why this building may not be replanned, or nil, and the key to place.
function replan_key(b, as)
    if not b then return nil, 'no such building' end
    if not unfinished(b) then return nil, 'it is built' end
    local j, down = job_of(b)
    if down then return nil, 'it is being taken down' end
    if j and dfhack.job.getWorker(j) then return nil, 'a dwarf is on it' end
    -- DFHack's deconstruct (Buildings.cpp) takes only stage 0 off at once; one
    -- begun gets a dwarf's job to take it down, and still stands when the new one is placed
    local oks, stage = pcall(function() return b:getBuildStage() end)
    if not oks or stage ~= 0 then return nil, 'it is begun: a dwarf has worked on it' end
    if tostring(b.name or '') ~= '' then return nil, 'it has a name' end
    if not own(b) and not level_piece(b) then return nil, 'the AI has no record of planning it' end
    local kind, trap = kind_of(b), nil
    if kind == 'Trap' then trap = trap_of(b) end
    if as == 'stonefall' then
        if trap ~= 'WeaponTrap' then return nil, 'it is no weapon trap' end
        return 'Ts', nil, 'Tw'
    end
    local key = trap and TRAPS[trap] or AGAIN[kind]
    if not key then return nil, ('a %s is kept by its own rule'):format(trap or kind) end
    return key, nil, key
end

function place(key, pos, room)        -- room: (0.110) a level's furniture, no gate's
    local ok, good = pcall(function()
        return (builder().qf_try('build', {{x = 0, y = 0, text = key}}, pos.z, pos.x, pos.y, false))
    end)
    if ok and good and not room then pcall(function() reqscript('ai-gates').note_gate_planned(pos) end) end
    if ok and good and key == 'Tw' then pcall(function() reqscript('ai-killzone').trap_blades_only(pos) end) end
    return ok and good == true
end

function replan(a)
    local as = a.as
    if as ~= 'stonefall' and as ~= 'again' then
        return {ok = false, rejected = true, error = "built_replan: as is 'stonefall' or 'again'"}
    end
    if type(a.ids) ~= 'table' or #a.ids == 0 then
        return {ok = false, rejected = true, error = 'built_replan needs ids'}
    end
    local out = {ok = true, as = as, placed = {}, dry_run = a.dry_run or nil}
    local why, st = nil, load_state()
    for i, id in ipairs(a.ids) do
        if i > IDS_MAX then break end
        id = math.tointeger(tonumber(id))
        local b = id and df.building.find(id) or nil
        local key, no, old = replan_key(b, as)
        if not key then why = why or no
        elseif a.dry_run then table.insert(out.placed, id)
        else
            local pos, room = {x = b.centerx, y = b.centery, z = b.z}, not own(b)
            dfhack.buildings.deconstruct(b)          -- not begun: gone at once, its parts let go
            local good = place(key, pos, room)
            if good then st.seen[tostring(id)] = nil
            elseif old ~= key and place(old, pos, room) then       -- as it was, rather than nothing
                st.seen[tostring(id)] = nil
                why = why or 'the game would not place it another way: put back as it was'
            else                                             -- its record stays: the watch says it is gone
                why = ('the game would not place it again: nothing stands at x%d y%d now'):format(pos.x, pos.y)
                out.lost = (out.lost or 0) + 1
                table.insert(st.owed, {key = old, room = room or nil, x = pos.x, y = pos.y, z = pos.z, at = now_tick(), n = 0,
                                       t = type(st.seen[tostring(id)]) == 'table' and st.seen[tostring(id)].t or nil})
                while #st.owed > OWED_MAX do table.remove(st.owed, 1) end
            end
            local nb = dfhack.buildings.findAtTile(xyz2pos(pos.x, pos.y, pos.z))
            if nb then
                st.seen[tostring(nb.id)] = {t = now_tick(), k = kind_of(nb), x = pos.x, y = pos.y, z = pos.z, re = true}
                if good then table.insert(out.placed, nb.id) end
            end
        end
    end
    if not a.dry_run then U.site_put(KEY, st); LAST = nil end
    out.why = why
    if #out.placed == 0 then
        return {ok = false, rejected = out.lost == nil or nil, error = why or 'nothing to replan', lost = out.lost}
    end
    return out
end

-- The mechanism this planned trap holds lies in the walk group of `near`. What can't be read: yes, as before.
function holds_near(b, near)
    local ok, far = pcall(function()
        local want = near and dfhack.maps.getWalkableGroup(xyz2pos(near.x, near.y, near.z)) or 0
        if want == 0 then return false end
        for _, r in ipairs(job_of(b).items) do
            if r.item:getType() == df.item_type.TRAPPARTS then
                return dfhack.maps.getWalkableGroup(xyz2pos(dfhack.items.getPosition(r.item))) ~= want
            end
        end
        return false
    end)
    return not (ok and far)
end

-- Mechanisms let go by n planned traps that wait for another part; the traps are placed again. How many.
-- near: the lever's tile: only those whose mechanism lies where its mechanic can walk; fewer than n: none is touched
function spare_mechanisms(n, near)
    local bp, ids = plan_tool(), {}
    if not bp then return 0 end
    for _, b in ipairs(df.global.world.buildings.all) do
        local ok, yes = pcall(function() return unfinished(b) and spare_trap(b, bp) and holds_near(b, near) end)
        if ok and yes then table.insert(ids, b.id) end
    end
    table.sort(ids, function(p, q) return p > q end)      -- the newest first: the oldest is nearest to done
    while #ids > n do table.remove(ids) end
    if #ids == 0 or #ids < n then return 0 end
    local ages = {}
    for _, id in ipairs(ids) do
        local b, rec = df.building.find(id), load_state().seen[tostring(id)]
        ages[('%d,%d,%d'):format(b.centerx, b.centery, b.z)] = type(rec) == 'table' and rec.t or nil
    end
    local r = replan({ids = ids, as = 'again'})
    -- the same traps, not new ones: their age and their right to one replan kept
    local st = load_state()
    for _, id in ipairs(r.placed or {}) do
        local rec = st.seen[tostring(id)]
        if rec then rec.t, rec.re = ages[('%d,%d,%d'):format(rec.x, rec.y, rec.z)] or rec.t, nil end
    end
    U.site_put(KEY, st)
    return #(r.placed or {})
end

-- Read again once half a game day has passed (every building is walked).
LAST = LAST or nil
function report()
    local now = now_tick()
    if not LAST or now < LAST.tick or now - LAST.tick >= DAY // 2 then LAST = watch() end
    return LAST
end

FEATURE = {
    name = 'built',
    actions = {built_replan = replan, built_first = make_first,
               library_first = function(a) return reqscript('ai-paper').library_first(a) end,
               carry_first = function(a) return reqscript('ai-carry').carry_first(a) end},
    dry_ok = {'built_replan', 'built_first', 'library_first', 'carry_first'},
    sections = {built_watch = function() return report() end, carry = function() return reqscript('ai-carry').report() end},
    ensure = settle_owed,
    on_load = function() LAST = nil; pcall(function() reqscript('ai-carry').forget() end); pcall(function() reqscript('ai-meal-stacks').forget() end) end,
    on_unload = function() LAST = nil; pcall(function() reqscript('ai-carry').forget() end); pcall(function() reqscript('ai-meal-stacks').forget() end) end,
}
