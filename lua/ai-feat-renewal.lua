--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-renewal (0.109): an old fort changes a little, seldom, and never what it still needs.
--
-- 5 Dec run: six forts, five years. Three or four fields of the first spring lay bare on dead
-- ground to the last day in every one of them, the first craft shop stood on among seven newer
-- ones, and nothing was ever taken down. brain/planner_renewal.py says when (the pace, the calm);
-- here is what may change, looked at every SURVEY_DAYS, and the work itself, one thing at a time:
--
--   fields     plots where nothing the fort has seeds of has grown for a year, on ground the
--              living plots already make up for: taken down, and never laid there again
--   furniture  in a dining or meeting hall, wooden or poor tables and chairs give way to better
--              ones lying in store: two at a time, each new piece set where the old one stood
--   workshop   the first shop of a kind with three or more, idle a month while others stand
--              and one more is idle too: left to empty, taken down, and a named statue stands
--              there (no statue: a small furniture store)
--   hall       a dining hall with fewer floor tiles than citizens grows once, on one side, into
--              solid rock no other work lies in, with tables and chairs that are in store already
--
--   section renewal       {now, can = {kind = {key, n, what}}, past = {...}, n}; the work goes on
--                         here, a step a day, while the AI acts and no danger is about
--   action renewal_begin  {kind, wood_ok, dry_run}: looked at again on the spot; never two at once,
--                         never the same thing twice (`tried`; one that came to nothing again after
--                         RETRY_YEARS), never more than YEAR_MAX a year
--   action renewal_switch {on, dry_run}: off, nothing is looked for either (kept with the save)
-- The brain switched off (renewal_on): nothing new begins; one under way is brought to its end,
-- so no hall is left with a piece missing.

-- constructBuilding is in library/lua/dfhack/buildings.lua, added to dfhack.buildings only by this
-- require: without it set_item's pcall hid the missing name, and a cleared table was never set again
pcall(function() require('dfhack.buildings') end)

KEY = 'ai-overseer/renewal'
DAY = 1200
YEAR_DAYS = 336
SURVEY_DAYS = 3
YEAR_MAX = 3               -- begun in one game year, whatever the brain asks
RETRY_YEARS = 2            -- (0.118s) one called off barred its kind of shop, its hall, its field for good
IDLE_DAYS = 28             -- the first shop idle at every look this long
PAIRS_MIN, PAIRS_MAX, PAIRS_AT_ONCE = 3, 6, 2
PLOTS_MAX = 8
SEAT_DAYS = 7              -- a seat both pieces are kept from this long gets any piece there is
STEP_MAX_DAYS = {fields = 84, furniture = 84, workshop = 112, hall = 168}
PUSH_DAYS, SHOP_LOOSE_DAYS = 14, 7   -- (0.110 9.1)
EMPTY_DAYS = 28            -- a shop that hasn't emptied by then is kept
HALL_MIN_CITIZENS = 40
HALL_DEPTH, HALL_CLEAR = 3, 2       -- tiles dug, and solid rock kept beyond them on every side
HALL_SIDE_MIN, HALL_SIDE_MAX = 5, 20
HALL_SETS = 4              -- tables with a chair, at most
PAST_MAX = 30
SHOPS = {                  -- the first of a kind: its name, and what it becomes
    Craftsdwarfs = {'the first craft shop', "the Crafters' Memorial"},
    Masons = {"the first masons' shop", "the Masons' Memorial"},
    Carpenters = {"the first carpenters' shop", "the Carpenters' Memorial"},
    Still = {'the first brewery', "the Brewers' Memorial"},
}
SEATS = {Chair = 'c', Table = 't'}

local U = reqscript('ai-util')
function builder() return reqscript('ai-builder') end
function furnish() return reqscript('ai-homes') end        -- (0.109.2) its part ai-homes-furnish can't be asked for by name
-- nil when it is quiet and the AI acts, else why not (swapped by the tests)
function waits()
    if builder().sweep_acting() ~= true then return 'the AI is not acting' end
    return reqscript('ai-feat-homes').unquiet()
end

local function int(v) return math.tointeger(tonumber(v)) end
local function idk(v) return tostring(int(v)) end         -- (json may hand a whole number back as 7.0)
local function no(why) return {ok = false, rejected = true, error = why} end
local function now_tick() return U.abs_tick() end             -- (r6) not protected: an error goes to the caller

function load_state()
    local d = U.site_get(KEY, {})
    d = type(d) == 'table' and d or {}
    for _, k in ipairs({'past', 'tried', 'bare', 'idle', 'shut', 'can', 'strips'}) do
        d[k] = type(d[k]) == 'table' and d[k] or {}
    end
    d.n = int(d.n) or 0
    return d
end
local function save(d) return U.site_put(KEY, d) end

-- --- small reads -----------------------------------------------------------------------

local function find(id) id = int(id); return id and df.building.find(id) or nil end
local function item(id) id = int(id); return id and df.item.find(id) or nil end
local function at(x, y, z) return dfhack.buildings.findAtTile(xyz2pos(x, y, z)) end
local function kind_of(b) return df.building_type[b:getType()] end
local function built(b) return b:getBuildStage() >= b:getMaxBuildStage() end
local function plain(b) return tostring(b.name or '') == '' end
local function free(it) return it ~= nil and (it.flags.on_ground or U.in_shop ~= nil and U.in_shop(it)) and U.item_free(it) == true end
local function has_job(b, what)
    for _, j in ipairs(b.jobs) do if not what or df.job_type[j.job_type] == what then return true end end
    return false
end

-- (0.110 9.1) push (brain/features/f_showpieces.py): what is to be taken down before other work
local function first(b)
    local jobs = {}
    for _, j in ipairs(b.jobs) do if df.job_type[j.job_type] == 'DestroyBuilding' then table.insert(jobs, j) end end
    if #jobs > 0 then pcall(function() reqscript('ai-feat-donow').want('renewal', jobs) end) end
end

-- (0.110 9.1) a shop that is to go takes no more of the manager's orders; given back as it was when it is kept.
-- How it was is on record before anything changes: a save that failed left it shut for good
local function closed(st, b, w, shut)
    pcall(function()
        local f = b.profile.flags
        if shut and w.blocked == nil then
            w.blocked = f.block_general_orders == true
            if save(st) == false then w.blocked = nil return end
            f.block_general_orders = true
        elseif not shut and w.blocked == false then f.block_general_orders, w.blocked = false, nil end
    end)
end

-- a taking-down still waiting when its work is ended here: it must not happen unwatched later
local function call_off(b)
    for i = #b.jobs - 1, 0, -1 do
        local j = b.jobs[i]
        if df.job_type[j.job_type] == 'DestroyBuilding' then pcall(dfhack.job.removeJob, j) end
    end
end

-- the one piece a table or chair is made of; nil when anything else is in it, too
local function piece(b)
    if #b.contained_items ~= 1 then return nil end
    return b.contained_items[0].item
end

-- the loose things in a shop (not what it is built of)
local function loose(b)
    local n = 0
    for _, ci in ipairs(b.contained_items) do if ci.use_mode ~= 2 then n = n + 1 end end
    return n
end

local function wooden(it)
    local ok, yes = pcall(function()
        local f = dfhack.matinfo.decode(it:getMaterial(), it:getMaterialIndex()).material.flags
        return f.WOOD == true or f.STRUCTURAL_PLANT_MAT == true
    end)
    return ok and yes
end

-- Is `new` better to look at than `old`? Wood for stone or metal; or twice its worth.
-- vn, vo, wn, wo: their worth and whether they are wood
local function finer(vn, wn, vo, wo, wood_ok)
    if wn and not wo and not wood_ok then return false end
    if wo and not wn and not wood_ok and vn >= vo then return true end
    return vn >= 2 * math.max(1, vo)
end
function better(new, old, wood_ok)
    return finer(dfhack.items.getValue(new), wooden(new), dfhack.items.getValue(old), wooden(old), wood_ok)
end

local function step_ok(a, b)
    local ok, yes = pcall(dfhack.maps.canWalkBetween, a, b)
    return ok and yes == true
end

-- Pure: how many of the living plots are above ground, the ripe bare ones, and whether the
-- others make up for them (else a new field would only be laid somewhere as bad).
function fields_spared(plots, ripe)
    local live, live_out, gone, gone_out = 0, 0, 0, 0
    for _, p in ipairs(plots) do
        if ripe[tostring(p.id)] then
            gone = gone + p.tiles
            if not p.underground then gone_out = gone_out + 1 end
        elseif not p.dead then
            live = live + p.tiles
            if not p.underground then live_out = live_out + 1 end
        end
    end
    return gone > 0 and live >= gone and (gone_out == 0 or live_out > 0)
end

-- the halls that may change: the AI's own dining and meeting halls, nobody's room, full
-- rectangles, largest first
function halls()
    local areas, out = builder().level_areas(), {}
    for _, list in ipairs({'ZONE_DINING_HALL', 'ZONE_MEETING_HALL'}) do
        for _, z in ipairs(df.global.world.buildings.other[list]) do
            local mine = z.assigned_unit_id == -1 and z.spec_sub_flag.active
                and builder().inside_any(areas, z.x1, z.y1, z.z) and builder().inside_any(areas, z.x2, z.y2, z.z)
            for y = z.y1, z.y2 do
                for x = z.x1, z.x2 do
                    mine = mine and dfhack.buildings.containsTile(z, x, y)
                end
            end
            if mine then
                table.insert(out, {id = z.id, x1 = z.x1, y1 = z.y1, x2 = z.x2, y2 = z.y2, z = z.z,
                                   dining = list == 'ZONE_DINING_HALL',
                                   tiles = (z.x2 - z.x1 + 1) * (z.y2 - z.y1 + 1)})
            end
        end
    end
    table.sort(out, function(a, b) if a.tiles ~= b.tiles then return a.tiles > b.tiles end return a.id < b.id end)
    return out
end

-- Has this been tried? One that ended with nothing changed may be tried again; a dig that was stopped may not
-- (there was a reason), nor one whose end is no longer on record.
local function barred(st, key)
    local year = st.tried[key]
    if not year then return false end
    if key:match('^hall:') or df.global.cur_year - (int(year) or df.global.cur_year) < RETRY_YEARS then return true end
    if key:match('^fields:') then return false end             -- (one taken down is gone, and no id comes twice)
    for i = #st.past, 1, -1 do
        if st.past[i].key == key then return st.past[i].ok ~= false end
    end
    return true
end

-- --- what could change ------------------------------------------------------------------

local FIND = {}

-- nothing sown on it, nothing the fort has seeds of would grow
local function bare(p)
    for _, c in ipairs(p.crops) do if c ~= '' then return false end end
    return p.dead == true
end

function FIND.fields(st, now)
    local B = builder()
    local plots = B.farm_plot_list(B.seed_stock(), B.current_season(), true)
    local seen, ripe, ids, n = {}, {}, {}, 0
    for _, p in ipairs(plots) do
        local k, b = tostring(p.id), find(p.id)
        if bare(p) and b and plain(b) then
            local since = int(st.bare[k])
            seen[k] = since and since <= now and since or now
            if now - seen[k] >= YEAR_DAYS * DAY and not barred(st, 'fields:' .. k) and n < PLOTS_MAX then
                n, ripe[k] = n + 1, true
                table.insert(ids, p.id)
            end
        end
    end
    st.bare = seen
    if n == 0 or not fields_spared(plots, ripe) then return nil end
    return {key = 'fields:' .. tostring(ids[1]), n = n, ids = ids, what = ('%d bare field%s'):format(n, n == 1 and '' or 's')}
end

function FIND.furniture(st, now, a)
    local stock = furnish().stock_furniture()
    local group_at = builder().walk_group
    local worth = {}                                   -- (each piece's worth and wood read once: 0.109 w2)
    for kind in pairs(SEATS) do                        -- the finest first
        for _, r in ipairs(stock[kind] or {}) do
            worth[r] = dfhack.items.getValue(r.it)
            r.wood = wooden(r.it)
            r.group = group_at(r.pos.x, r.pos.y, r.pos.z)
        end
        table.sort(stock[kind] or {}, function(p, q)
            if worth[p] ~= worth[q] then return worth[p] > worth[q] end
            return p.it.id < q.it.id
        end)
    end
    for _, h in ipairs(halls()) do
        local key = 'furniture:' .. h.id
        if not barred(st, key) then
            local taken, pairs_ = {}, {}
            for y = h.y1, h.y2 do
                for x = h.x1, h.x2 do
                    local b = #pairs_ < PAIRS_MAX and at(x, y, h.z) or nil
                    local kind = b and SEATS[kind_of(b)] and kind_of(b)
                    if kind and built(b) and plain(b) and not has_job(b) then
                        local old, best = piece(b), nil
                        if old and not old.flags.artifact then
                            local g, vo, wo = group_at(x, y, h.z), dfhack.items.getValue(old), wooden(old)
                            for _, r in ipairs(stock[kind] or {}) do
                                if worth[r] < vo then break end      -- none finer after it
                                if not taken[r.it.id] and r.group == g and g ~= 0 and finer(worth[r], r.wood, vo, wo, a and a.wood_ok) then
                                    best = r.it
                                    break
                                end
                            end
                        end
                        if best then
                            taken[best.id] = true
                            table.insert(pairs_, {b = b.id, kind = kind, x = x, y = y, new = best.id, old = old.id})
                        end
                    end
                end
            end
            if #pairs_ >= PAIRS_MIN then
                return {key = key, n = #pairs_, z = h.z, pairs = pairs_,
                        what = ('%d old tables and chairs of %s'):format(#pairs_, h.dining and 'a dining hall' or 'a meeting hall')}
            end
        end
    end
end

local function open_to_all(b)
    local p = b.profile
    local okf, shut = pcall(function() return p.flags.block_general_orders end)      -- (one shut to them brews nothing)
    return p.max_level >= 3000 and p.min_level == 0 and #p.permitted_workers == 0 and not (okf and shut == true)
end

-- How many other shops of its kind stand for anyone to work in, and whether one of them is idle.
local function stand_ins(b, kind)
    local n, idle = 0, false
    for _, o in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
        if o.id ~= b.id and df.workshop_type[o.type] == kind and built(o) and open_to_all(o)
                and not has_job(o, 'DestroyBuilding') then
            n, idle = n + 1, idle or #o.jobs == 0
        end
    end
    return n, idle
end

function FIND.workshop(st, now)
    local areas, by, seen = builder().level_areas(), {}, {}
    for _, b in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
        local kind = df.workshop_type[b.type]
        if SHOPS[kind] and built(b) then by[kind] = by[kind] or {}; table.insert(by[kind], b) end
    end
    local best
    for _, kind in ipairs({'Craftsdwarfs', 'Masons', 'Carpenters', 'Still'}) do
        local list = by[kind] or {}
        table.sort(list, function(a, b) return a.id < b.id end)
        local first, key = list[1], 'workshop:' .. kind
        if #list >= 3 and not barred(st, key) and plain(first) and open_to_all(first) and #first.jobs == 0
                and first.x2 - first.x1 == 2 and first.y2 - first.y1 == 2
                and builder().inside_any(areas, first.centerx, first.centery, first.z) then
            local others, spare = stand_ins(first, kind)
            local since = int(st.idle[tostring(first.id)])
            since = since and since <= now and since or now
            seen[tostring(first.id)] = since
            if others >= 2 and spare and now - since >= IDLE_DAYS * DAY and not best then
                best = {key = key, n = #list, b = first.id, x = first.centerx, y = first.centery, z = first.z,
                        kind = kind, what = SHOPS[kind][1], became = SHOPS[kind][2]}
            end
        end
    end
    st.idle = seen
    return best
end

-- The strips a hall could grow by: HALL_DEPTH rows of solid rock along a whole side, with
-- HALL_CLEAR more of it all round (so no room, cell, gate, cavern, water or sky lies near),
-- ordinary rock or soil above, and no level still being dug there.
local function strip_box(s)
    local x1, y1, x2, y2 = s.x1 - HALL_CLEAR, s.y1 - HALL_CLEAR, s.x2 + HALL_CLEAR, s.y2 + HALL_CLEAR
    -- on the hall's own side the clear rock starts at its wall
    if s.side == 'west' then x2 = s.x2 elseif s.side == 'east' then x1 = s.x1
    elseif s.side == 'north' then y2 = s.y2 else y1 = s.y1 end
    return x1, y1, x2, y2
end

function strip_ok(s, h, open_)
    local B = builder()
    local x1, y1, x2, y2 = strip_box(s)
    for _, a in ipairs(open_) do if B.overlaps({x1 = x1, y1 = y1, x2 = x2, y2 = y2, z = h.z}, a) then return false end end
    for y = y1, y2 do
        for x = x1, x2 do
            if not B.natural_wall(B.tile_info(x, y, h.z)) or #B.zone_types(x, y, h.z) > 0 then return false end
            local up = B.tile_info(x, y, h.z + 1)
            if not up or up.liquid or up.aquifer or up.warm or up.feature or up.outside then return false end
        end
    end
    local tiles = {}
    for y = s.y1, s.y2 do for x = s.x1, s.x2 do table.insert(tiles, {x = x, y = y}) end end
    return B.dig_check_tiles(tiles, h.z, 'renewal') == nil
end

function hall_strip(h, open_)
    local w, t, D = h.x2 - h.x1 + 1, h.y2 - h.y1 + 1, HALL_DEPTH
    local sides = {
        {side = 'north', len = w, x1 = h.x1, x2 = h.x2, y1 = h.y1 - D, y2 = h.y1 - 1},
        {side = 'south', len = w, x1 = h.x1, x2 = h.x2, y1 = h.y2 + 1, y2 = h.y2 + D},
        {side = 'west', len = t, x1 = h.x1 - D, x2 = h.x1 - 1, y1 = h.y1, y2 = h.y2},
        {side = 'east', len = t, x1 = h.x2 + 1, x2 = h.x2 + D, y1 = h.y1, y2 = h.y2}}
    table.sort(sides, function(a, b) if a.len ~= b.len then return a.len > b.len end return a.side < b.side end)
    for _, s in ipairs(sides) do
        if s.len >= HALL_SIDE_MIN and s.len <= HALL_SIDE_MAX and strip_ok(s, h, open_) then return s end
    end
end

function FIND.hall(st)
    local n = #dfhack.units.getCitizens(true)
    if n < HALL_MIN_CITIZENS then return nil end
    local main
    for _, h in ipairs(halls()) do if h.dining then main = h break end end
    if not main or main.tiles >= n or st.tried['hall:' .. main.id] then return nil end
    local stock = furnish().stock_furniture()
    local sets = math.min(#(stock.Table or {}), #(stock.Chair or {}), HALL_SETS)
    if sets < 2 then return nil end
    local B, open_ = builder(), {}
    for _, p in ipairs(B.open_projects(B.load_projects())) do
        for _, a in ipairs(B.project_areas(p)) do table.insert(open_, a) end
    end
    local s = hall_strip(main, open_)
    if not s then return nil end
    return {key = 'hall:' .. main.id, n = (s.x2 - s.x1 + 1) * (s.y2 - s.y1 + 1), z = main.z, sets = sets,
            x1 = s.x1, y1 = s.y1, x2 = s.x2, y2 = s.y2, side = s.side, what = 'the great dining hall'}
end

KINDS = {'fields', 'furniture', 'workshop', 'hall'}

-- (0.109 w2) What could change, a kind at a time: breath(true) pauses between two kinds (ai-slices hunt), never
-- inside one, for a kind holds the game's own items. st: {bare, idle, tried}, bare and idle brought up to date
local function look_over(st, now, breath)
    local out = {can = {}}
    for i, k in ipairs(KINDS) do
        if breath and i > 1 then breath(true) end
        local ok, r = pcall(FIND[k], st, now)
        local wood
        if ok and not r and k == 'furniture' then      -- what only a timbered fort would call finer
            if breath then breath(true) end
            ok, r = pcall(FIND[k], st, now, {wood_ok = true})
            wood = true
        end
        if ok and r then out.can[k] = {key = r.key, n = r.n, what = r.what, wood_only = wood}
        elseif not ok then out.errors = out.errors or {}; out.errors[k] = tostring(r):sub(1, 160) end
    end
    out.bare, out.idle = st.bare, st.idle
    return out
end

-- true once st has it all; until then the last survey's answers stand
function survey(st, now)
    local mine = {bare = st.bare, idle = st.idle, tried = st.tried, past = st.past}
    local function find(breath) return look_over(mine, now, breath) end
    local state, r = 'done', nil
    local ok, S = pcall(reqscript, 'ai-slices')
    if ok and type(S) == 'table' and type(S.hunt) == 'function' then
        state, r = S.hunt('renewal', {key = tostring(st.n), now = now, fn = find})
    else r = find() end
    if state == 'looking' then return false end
    if state == 'done' then st.can, st.errors, st.bare, st.idle = r.can, r.errors, r.bare, r.idle end
    st.at = now
    return true
end

-- --- the work, a step a day -----------------------------------------------------------------

-- ended: ok false when it was called off with nothing changed or left half done (said why)
local function finish(st, now, ok, became)
    local w = st.now
    st.n = st.n + 1
    if ok then st.done = (int(st.done) or 0) + 1 end
    table.insert(st.past, {n = st.n, kind = w.kind, key = w.key, what = w.what, became = became, ok = ok,
                           at = now, year = df.global.cur_year, begun = w.begun})
    while #st.past > PAST_MAX do table.remove(st.past, 1) end
    st.now = nil
end

local function set_item(kind, x, y, z, it)
    if at(x, y, z) then return nil end
    local ok, b = pcall(dfhack.buildings.constructBuilding,
                        {type = df.building_type[kind], pos = xyz2pos(x, y, z), items = {it}})
    return ok and b or nil
end

local STEP = {}

function STEP.fields(st, w, now, days)
    -- seeds may have come since, or the other fields gone: then what still stands stays
    local B, ripe, left, stop = builder(), {}, 0, days >= STEP_MAX_DAYS.fields * (w.push and 2 or 1)
    local plots = B.farm_plot_list(B.seed_stock(), B.current_season(), true)
    for _, id in ipairs(w.ids) do if find(id) then ripe[idk(id)] = true end end
    for _, p in ipairs(plots) do if ripe[idk(p.id)] and not bare(p) then stop = true end end
    if next(ripe) and not fields_spared(plots, ripe) then stop = true end
    for _, id in ipairs(w.ids) do
        local b = find(id)
        if b and kind_of(b) == 'FarmPlot' then
            left = left + 1
            if w.box[idk(id)] == nil then
                w.box[idk(id)] = {x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2, z = b.z}
            end
            if not stop and not has_job(b, 'DestroyBuilding') then dfhack.buildings.deconstruct(b) end
            b = find(id)                                   -- (0.118) one taken down at once is freed
            if b and not stop and w.push and days >= PUSH_DAYS then first(b) end
        end
    end
    if left > 0 and not stop then return end
    for _, id in ipairs(w.ids) do
        local box = w.box[idk(id)]
        local b = find(id)
        if b then call_off(b) elseif box then table.insert(st.shut, box) end
    end
    finish(st, now, left < #w.ids, left == #w.ids and (w.push and days >= STEP_MAX_DAYS.fields * 2 and 'kept: nobody took them down' or 'kept: they are of use again') or left == 0 and 'open ground again' or ('open ground, but for %d'):format(left))
end

function STEP.furniture(st, w, now, days)
    local busy, up, waiting = 0, 0, {}
    local late, over = days >= STEP_MAX_DAYS.furniture, days >= 2 * STEP_MAX_DAYS.furniture
    for _, p in ipairs(w.pairs) do
        local b = at(p.x, p.y, w.z)
        if p.s == 'down' then
            if b and b.id == int(p.b) then             -- its job was lost: asked again
                if not has_job(b) then dfhack.buildings.deconstruct(b) end
                b = find(p.b)                          -- (0.118s) hurried, too, as a field or a shop is
                if b and w.push and days >= PUSH_DAYS then first(b) end
            elseif b then p.s = 'up'                   -- another rule was quicker
            else
                local new, old = item(p.new), item(p.old)
                p.bare = int(p.bare) or now            -- (no seat here since)
                p.good = free(new) and set_item(p.kind, p.x, p.y, w.z, new) ~= nil or nil
                if not p.good and not (free(old) and set_item(p.kind, p.x, p.y, w.z, old))
                        and (late or not (new or old) or now - p.bare >= SEAT_DAYS * DAY) then
                    builder().qf_try('build', {{x = 0, y = 0, text = SEATS[p.kind]}}, w.z, p.x, p.y, false)
                end
                if at(p.x, p.y, w.z) then p.s = 'up' end
            end
        elseif p.s == 'up' then
            if not b then p.s = 'down'
            elseif built(b) then p.s = p.good and 'done' or 'kept' end
        end
        if p.s == 'down' or p.s == 'up' then busy = busy + 1
        elseif p.s == 'done' then up = up + 1
        elseif p.s == nil then table.insert(waiting, p) end
    end
    for _, p in ipairs(waiting) do
        local b, new = find(p.b), item(p.new)
        if late or not (b and built(b) and not has_job(b) and piece(b) and piece(b).id == int(p.old)) or not free(new) then
            p.s = 'kept'                               -- as it stands
        elseif busy < PAIRS_AT_ONCE then
            dfhack.buildings.deconstruct(b)
            p.s, busy = 'down', busy + 1
        else return end
    end
    if busy > 0 and not over then return end
    for _, p in ipairs(w.pairs) do
        local b = p.s == 'down' and find(p.b)
        if b then call_off(b) end
    end
    finish(st, now, up > 0, up > 0 and ('%d finer pieces stand in their place'):format(up) or 'kept: the better pieces were taken')
end

function STEP.workshop(st, w, now, days)
    local b = find(w.b)
    if b then
        if w.push then closed(st, b, w, true) end
        local others = stand_ins(b, w.kind2)
        if others < 2 or days >= STEP_MAX_DAYS.workshop then
            call_off(b)
            closed(st, b, w, false)
            return finish(st, now, false, others < 2 and 'kept: the fort needs it after all' or 'kept: nobody took it down')
        end
        if w.down then
            -- its job is gone and it stands: called off (the player, or the game), so it stays
            if not has_job(b, 'DestroyBuilding') then
                closed(st, b, w, false)
                finish(st, now, false, 'kept: its end was called off')
            elseif w.push and now - w.down >= PUSH_DAYS * DAY then first(b) end
        -- (what lies in it falls to the floor there and is carried off, before the statue comes)
        elseif #b.jobs == 0 and (loose(b) == 0 or w.push and days >= SHOP_LOOSE_DAYS) then
            dfhack.buildings.deconstruct(b)
            w.down = now
        elseif days >= EMPTY_DAYS * (w.push and 2 or 1) then
            closed(st, b, w, false)
            finish(st, now, false, 'kept: it is still in use')
        end
        return
    end
    local here, HF = at(w.x, w.y, w.z), furnish()
    if w.new then
        if here and here.id == int(w.new) then
            if built(here) then
                here.name = w.became
                finish(st, now, true, w.became)
            elseif days >= STEP_MAX_DAYS.workshop then finish(st, now, true, w.became .. ', its statue still to come') end
            return
        end
        w.new = nil
    end
    if here then return finish(st, now, true, 'room for new work') end
    for dy = -1, 1 do                                  -- the haulers first
        for dx = -1, 1 do
            local t = builder().tile_info(w.x + dx, w.y + dy, w.z)
            if t and t.items and days < EMPTY_DAYS * 2 then return end
        end
    end
    if HF.keeps_way(w.x, w.y, w.z) then
        for _, r in ipairs(HF.stock_furniture().Statue or {}) do
            if step_ok(xyz2pos(r.pos.x, r.pos.y, r.pos.z), xyz2pos(w.x, w.y, w.z)) then
                local s = set_item('Statue', w.x, w.y, w.z, r.it)
                if s then w.new = s.id return end
            end
        end
    end
    if days < EMPTY_DAYS * 2 then return end           -- a statue may still be made
    local ok = builder().qf_try('place', {{x = 0, y = 0, text = 'u(3x3)'}}, w.z, w.x - 1, w.y - 1, false)
    finish(st, now, true, ok and 'a store for furniture' or 'an empty room')
end

-- What shows now that the strip must not go on (nil: nothing): water, magma, damp or warm rock on
-- it or over it, or the solid rock round it (strip_box) opened or marked by any other work since.
function strip_danger(w)
    local B = builder()
    local x1, y1, x2, y2 = strip_box(w)
    for y = y1, y2 do
        for x = x1, x2 do
            local t, up = B.tile_info(x, y, w.z), B.tile_info(x, y, w.z + 1)
            if x < w.x1 or x > w.x2 or y < w.y1 or y > w.y2 then
                if not B.natural_wall(t) then return true end
            elseif not t or t.liquid or t.aquifer or t.warm or t.feature then return true end
            if not up or up.liquid or up.aquifer or up.warm or up.feature or up.outside then return true end
        end
    end
    return nil
end

function STEP.hall(st, w, now, days)
    local B = builder()
    local open_, rock, jobs = 0, {}, B.job_tiles()
    for y = w.y1, w.y2 do
        for x = w.x1, w.x2 do
            local t = B.tile_info(x, y, w.z)
            if t and t.shape == 'FLOOR' then open_ = open_ + 1
            elseif t and not t.designated and not jobs[('%d,%d,%d'):format(x, y, w.z)] then
                table.insert(rock, {x = x, y = y, ok = B.natural_wall(t)})
            end
        end
    end
    local all = (w.x2 - w.x1 + 1) * (w.y2 - w.y1 + 1)
    if w.set then
        local stand, stock = true, nil
        for _, p in ipairs(w.set) do
            local b = at(p.x, p.y, w.z)
            if not b then
                stock = stock or furnish().stock_furniture()
                for i, r in ipairs(stock[p.kind] or {}) do
                    if step_ok(xyz2pos(r.pos.x, r.pos.y, r.pos.z), xyz2pos(p.x, p.y, w.z)) then
                        set_item(p.kind, p.x, p.y, w.z, r.it)
                        table.remove(stock[p.kind], i)
                        break
                    end
                end
            end
            stand = stand and b ~= nil and built(b)
        end
        if stand or days >= STEP_MAX_DAYS.hall then
            finish(st, now, true, ('%d tiles larger%s'):format(all, stand and '' or ', its furniture still to come'))
        end
        return
    end
    if open_ < all or not w.zone then
        -- marked once only: the game takes a mark off damp or warm rock it has just shown (as the
        -- player does his), and a tile marked again is dug through, whatever is behind it
        local bad = strip_danger(w) or (w.marked and #rock > 0)
        for _, r in ipairs(rock) do bad = bad or not r.ok end
        if bad or days >= STEP_MAX_DAYS.hall then
            -- water, warm rock or a hollow showed: what is left stays rock
            if w.marked then pcall(B.quickfort_apply, 'dig', {{x = 0, y = 0, text = ('d(%dx%d)'):format(w.x2 - w.x1 + 1, w.y2 - w.y1 + 1)}},
                  w.z, w.x1, w.y1, 'undo') end
            return finish(st, now, false, open_ > 0 and 'an alcove: the rock would not let it go on' or 'left as it was')
        end
        local cells = {}
        for _, r in ipairs(rock) do table.insert(cells, {x = r.x - w.x1, y = r.y - w.y1, text = 'd'}) end
        if #cells > 0 then w.marked = B.qf_try('dig', cells, w.z, w.x1, w.y1, false) == true or nil end
        if open_ < all then return end
    end
    if not w.zone then
        w.zone = B.qf_try('zone', {{x = 0, y = 0, text = ('h(%dx%d)'):format(w.x2 - w.x1 + 1, w.y2 - w.y1 + 1)}},
                          w.z, w.x1, w.y1, false) == true or nil
        if w.zone then table.insert(st.strips, {x1 = w.x1, y1 = w.y1, x2 = w.x2, y2 = w.y2, z = w.z}) end
        if not w.zone and days < STEP_MAX_DAYS.hall then return end
    end
    -- tables along the middle row of the new part, a chair on the hall's side of each (set by the next steps, from the store)
    w.set = {}
    for i = 1, int(w.sets) do
        local d, spots = 2 * i - 1, nil
        if w.side == 'north' then spots = {{w.x1 + d, w.y1 + 1}, {w.x1 + d, w.y2}}
        elseif w.side == 'south' then spots = {{w.x1 + d, w.y1 + 1}, {w.x1 + d, w.y1}}
        elseif w.side == 'west' then spots = {{w.x1 + 1, w.y1 + d}, {w.x2, w.y1 + d}}
        else spots = {{w.x1 + 1, w.y1 + d}, {w.x1, w.y1 + d}} end
        for j, kind in ipairs({'Table', 'Chair'}) do
            local x, y = spots[j][1], spots[j][2]
            if x <= w.x2 and y <= w.y2 then
                table.insert(w.set, {x = x, y = y, kind = kind})
            end
        end
    end
end

-- --- the section and the action ---------------------------------------------------------------

function tick()
    local st, now = load_state(), now_tick()
    local w, was = st.now, st.n
    if not w then
        if st.off then return st, now, was end
        if not int(st.at) or st.at > now or now - st.at >= SURVEY_DAYS * DAY then
            if survey(st, now) then save(st) end
        end
        return st, now, was
    end
    if (int(w.at) or 0) > now then w.at = nil end
    if w.at and now - w.at < DAY then return st, now, was end
    local ok, why = pcall(waits)
    w.waits = not ok and 'the danger could not be read' or why or nil
    if not w.waits then
        w.at = now
        local okw, err = pcall(STEP[w.kind], st, w, now, (now - w.since) // DAY)
        w.error = not okw and tostring(err):sub(1, 160) or nil
        if w.error and now - w.since >= 2 * YEAR_DAYS * DAY then
            local b = w.b and find(w.b)
            if b then call_off(b); closed(st, b, w, false) end
            finish(st, now, false, 'left as it is')
        end
    end
    save(st)
    return st, now, was
end

function report()
    local st, now, was = tick()
    local out = {n = st.n, was = was, done = st.done, past = st.past, can = (st.now or st.off) and {} or st.can,
                 errors = st.errors, shut = #st.shut, off = st.off}
    local w = st.now
    if w then
        out.now = {kind = w.kind, key = w.key, what = w.what, days = (now - w.since) // DAY, waits = w.waits, error = w.error, push = w.push}
    end
    return out
end

function begin(a)
    if not FIND[a.kind or ''] then return no('renewal_begin: kind is fields, furniture, workshop or hall') end
    local st, now = load_state(), now_tick()
    if st.off then return no('renewals are switched off') end
    if st.now then return no('one renewal is under way: ' .. tostring(st.now.what)) end
    local n = 0
    for _, p in ipairs(st.past) do if p.begun == df.global.cur_year then n = n + 1 end end
    if n >= YEAR_MAX then return no(('%d renewals this year already'):format(n)) end
    local okw, why = pcall(waits)
    if not okw or why then return no(okw and why or 'the danger could not be read') end
    local ok, r = pcall(FIND[a.kind], st, now, a)
    if not ok then return {ok = false, error = tostring(r):sub(1, 160)} end
    if not r then
        if not a.dry_run then st.can[a.kind] = nil; save(st) end
        return no('nothing there to renew now')
    end
    local out = {ok = true, kind = a.kind, what = r.what, n = r.n, became = r.became, dry_run = a.dry_run or nil}
    if a.dry_run then return out end
    r.kind2, r.kind = r.kind, a.kind
    r.since, r.begun = now, df.global.cur_year
    r.push = a.push == true or nil
    if a.kind == 'fields' then
        r.box = {}
        for _, id in ipairs(r.ids) do st.tried['fields:' .. idk(id)] = r.begun end
    end
    st.tried[r.key], st.now = r.begun, r
    save(st)
    return out
end

-- (0.110 9.1) showpieces_on switched off: the renewal under way goes on under its old rules
function unpush(dry)
    local st = load_state()
    local w = st.now
    if not (w and w.push) then return no('no renewal is being hurried') end
    if dry then return {ok = true, dry_run = true} end
    w.push = nil
    if save(st) == false then return {ok = false, error = 'it could not be kept with the fort'} end
    local b = w.b and find(w.b)
    if b then closed(st, b, w, false); save(st) end
    pcall(function() reqscript('ai-feat-donow').want('renewal', {}, {whole = true}) end)
    return {ok = true}
end

function switch(a)
    if type(a.on) ~= 'boolean' then return no('renewal_switch needs on = true or false') end
    if a.dry_run ~= true then
        local st = load_state()
        st.off = not a.on or nil
        if not a.on then st.can, st.bare, st.idle = {}, {}, {} end      -- (bare or idle at every look since: none is made now)
        if a.on then st.at = nil end                 -- (looked at afresh)
        if save(st) == false then return {ok = false, error = 'it could not be kept with the fort'} end
    end
    return {ok = true, on = a.on, dry_run = a.dry_run or nil}
end

-- The ground of fields taken down: no plot is laid there again (ai-builder-farms find_farm_spots).
function shut_fields()
    local ok, st = pcall(load_state)
    return ok and st.shut or {}
end

-- Is this zone a hall's new strip? It is part of everybody's hall, not a hall to spare
-- (ai-nobles gave the smallest free one to the first noble who wants a dining room).
function is_strip(zone)
    local ok, st = pcall(load_state)
    for _, s in ipairs(ok and st.strips or {}) do
        if zone.z == int(s.z) and zone.x1 == int(s.x1) and zone.y1 == int(s.y1) and zone.x2 == int(s.x2)
                and zone.y2 == int(s.y2) then return true end
    end
    return false
end

FEATURE = {
    name = 'renewal',
    actions = {renewal_begin = begin, renewal_switch = switch},
    dry_ok = {'renewal_begin', 'renewal_switch'},
    sections = {renewal = report},
}
