-- ai-feat-stores (0.110): the season's fields, clothes under the armour, a pile for the
-- bins, and the grazers no grass was found for. The rules and the evidence are in
-- brain/planner_stores.py.
--@module = true
PART_VERSION = '0.110.0'

local U = reqscript('ai-util')

local SEASON = {'spring', 'summer', 'autumn', 'winter'}
local DRESS_KEY = 'ai-overseer/dress-over'     -- "squad:place" -> the tick its uniform went over clothes
local BINS_KEY = 'ai-overseer/bin-piles'       -- the ids of the piles made here
local BARE_DAYS = 5          -- bare this long, his uniform a piece short: over clothes
local OVER_DAYS = 14         -- worn over clothes this long at least
local DAY = 1200
local CULL_DAYS = 14
SEEN = SEEN or {}            -- "squad:place" -> the tick he was first seen bare, since the script was loaded

local function now_tick() return U.now_tick(0) end

local function store(key)
    local d = U.site_get(key, {})
    return type(d) == 'table' and d or {}
end

---------------------------------------------------------------------------
-- The season's fields. a.plan = {spring = {{'CROP_ID', tiles}, ...}, ...}.
-- A plot keeps a crop the plan wants; a sown one keeps what is in it until the
-- harvest; a crop the player chose stays (it counts). The rest take the crops
-- still short, the few-tiled crops first and on the smallest plot that will do
-- (a.first: these before all others, the brewable ones of a thirsty fort); what
-- nobody needs lies fallow. When too few plots can take the crops planned, a
-- plot keeps a crop that grows there (but one of a.rest, with plenty in store);
-- when none can take any this season, nothing is changed and that is said.
---------------------------------------------------------------------------

-- rows: {{idx, left}} for one season; free: plots still open. grows(plot, idx) -> bool.
-- Returns {plot index -> idx}.
function deal(rows, free, grows)
    local out = {}
    table.sort(rows, function(a, b)
        if (a.first == true) ~= (b.first == true) then return a.first == true end
        if a.left ~= b.left then return a.left < b.left end
        return a.idx < b.idx
    end)
    table.sort(free, function(a, b) if a.tiles ~= b.tiles then return a.tiles < b.tiles end return a.n < b.n end)
    for _, r in ipairs(rows) do
        while r.left > 0 do
            -- the biggest plot that fits in what is short, else the smallest there is
            local pick
            for i, p in ipairs(free) do
                if grows(p, r.idx) and (not pick or p.tiles <= r.left) then pick = i end
            end
            if not pick then break end
            local p = table.remove(free, pick)
            out[p.n] = r.idx
            r.left = r.left - p.tiles
        end
    end
    return out
end

local function set_of(list)
    local out = {}
    for _, v in ipairs(type(list) == 'table' and list or {}) do out[v] = true end
    return out
end

local function plan_rows(list, first)
    local rows = {}
    for _, e in ipairs(type(list) == 'table' and list or {}) do
        local id, n = e[1], math.tointeger(tonumber(e[2]))
        if type(id) == 'string' and n and n > 0 and n <= 2000 then
            for i, raw in ipairs(df.global.world.raws.plants.all) do
                if raw.id == id then table.insert(rows, {idx = i, id = id, left = n, first = first[id] or nil}) break end
            end
        end
    end
    return rows
end

function fields(a)
    if type(a.plan) ~= 'table' then return {ok = false, rejected = true, error = 'stores_fields needs a plan by season'} end
    local dry = a.dry_run == true
    local B, F = reqscript('ai-builder'), reqscript('ai-feat-farms')
    local plots = B.farm_plot_buildings()
    if #plots == 0 then return {ok = false, rejected = true, error = 'the fort has no farm plots'} end
    local data, now_s = B.farm_crops_data(), B.current_season()
    if type(data.set) ~= 'table' then data.set = {} end
    local cur_n = (tonumber(df.global.cur_year) or 0) * 4 + now_s
    local places, raws, first, rest, sets = {}, {}, set_of(a.first), set_of(a.rest), {}
    local below = set_of(a.under)                 -- the crops of the caverns' kind
    local function raw(i)
        if i == nil or i < 0 then return nil end
        if raws[i] == nil then raws[i] = df.plant_raw.find(i) or false end
        return raws[i] or nil
    end
    for i, b in ipairs(plots) do places[i] = B.plot_place(b.centerx, b.centery, b.z) end
    local out = {ok = true, dry_run = dry or nil, plots = #plots, changed = 0, fallow = 0, sown = 0, tiles = 0, kept = 0, unmet = 0}
    for k = 0, 3 do
        local s = (now_s + k) % 4
        local rows, want, asked = plan_rows(a.plan[SEASON[s + 1]], first), {}, 0
        for _, r in ipairs(rows) do want[r.idx] = r; asked = asked + r.left end
        local free = {}
        local function count(idx, tiles)
            if want[idx] then want[idx].left = want[idx].left - tiles end
        end
        for i, b in ipairs(plots) do
            local key, tiles = tostring(b.id), (b.x2 - b.x1 + 1) * (b.y2 - b.y1 + 1)
            local mine = type(data.set[key]) == 'table' and data.set[key] or {}
            local cur = b.plant_id[s]
            local r = raw(cur)
            local fits = r ~= nil and B.crop_in_season(r, s) and B.crop_grows_on(r, places[i])
            if fits and k == 0 and F.sown(b) ~= false then        -- (unreadable: taken as sown)
                count(cur, tiles)
                out.sown, out.tiles = out.sown + 1, out.tiles + tiles
            elseif fits and mine[s + 1] ~= cur then               -- the player's own choice
                count(cur, tiles)
                out.kept = out.kept + 1
                if k == 0 then out.tiles = out.tiles + tiles end
            else
                table.insert(free, {n = i, b = b, key = key, tiles = tiles, cur = fits and cur or -1})
            end
        end
        -- those that hold a wanted crop already keep it
        local open = {}
        local function grows(p, idx)
            local r = raw(idx)
            return r ~= nil and B.crop_in_season(r, s) and B.crop_grows_on(r, places[p.n])
        end
        local function owed_first(p)              -- a crop that comes first is short and grows here
            for _, r in ipairs(rows) do if r.first and r.left > 0 and grows(p, r.idx) then return true end end
            return false
        end
        table.sort(free, function(x, y) if x.tiles ~= y.tiles then return x.tiles > y.tiles end return x.n < y.n end)
        local got, all = {}, {}
        for _, p in ipairs(free) do
            all[#all + 1] = p
            if p.cur >= 0 and want[p.cur] and want[p.cur].left > 0 and (want[p.cur].first or not owed_first(p)) then
                got[p.n] = p.cur
                count(p.cur, p.tiles)
            else
                table.insert(open, p)
            end
        end
        local dealt = deal(rows, open, grows)
        local unmet, any = {[true] = 0, [false] = 0}, false
        for _, r in ipairs(rows) do
            local u = below[r.id] == true
            unmet[u] = unmet[u] + math.max(0, r.left)
            if k == 0 and not any then
                for i in ipairs(plots) do any = any or grows({n = i}, r.idx) end
            end
        end
        if k == 0 then
            out.unmet = unmet[true] + unmet[false]
            if asked > 0 and not any then
                return {ok = false, unmet = out.unmet, error = 'no plot can take any crop of the plan this season'}
            end
        end
        for _, p in ipairs(all) do
            local idx = got[p.n] or dealt[p.n] or -1
            local u = places[p.n].under == true
            if idx < 0 and p.cur >= 0 and unmet[u] > 0 and not rest[raw(p.cur).id] then
                idx, unmet[u] = p.cur, unmet[u] - p.tiles
            end
            if p.b.plant_id[s] ~= idx then
                out.changed = out.changed + 1
                table.insert(sets, {b = p.b, s = s, idx = idx})
            end
            if k == 0 then
                if idx < 0 then out.fallow = out.fallow + 1 else out.tiles = out.tiles + p.tiles end
            end
            if not dry then
                local mine = type(data.set[p.key]) == 'table' and data.set[p.key] or {}
                for j = 1, 4 do if mine[j] == nil then mine[j] = -1 end end
                mine[s + 1] = idx
                data.set[p.key] = mine
                if idx >= 0 and data.settle ~= false then
                    local rec = F.pick_record(data, p.key, s, cur_n + k)
                    if not F.was_picked(rec, idx) then table.insert(rec.t, idx) end
                end
            end
        end
    end
    if not dry then
        for _, w in ipairs(sets) do w.b.plant_id[w.s] = w.idx end
        data.ai = true
        U.site_put(B.FARM_CROPS_KEY, data)
    end
    return out
end

---------------------------------------------------------------------------
-- Clothes under the armour
---------------------------------------------------------------------------

local PARTS = {{'pants', 'PANTS'}, {'shoes', 'SHOES'}, {'body', 'ARMOR'}}

local function worn_types(u)
    local out, ids, mode = {}, {}, df.inv_item_role_type.Worn
    for _, inv in ipairs(u.inventory) do
        if inv.mode == mode then
            out[df.item_type[inv.item:getType()]] = true
            if inv.item.id then ids[inv.item.id] = true end
        end
    end
    return out, ids
end

-- (0.111) No metal piece of this kind lies free anywhere (fort A, 25 Dec: 21 without greaves, 0 spare): then waiting
-- five days for the game to hand one out leaves the man bare for nothing. Unread: false. Asked once a look.
local function none_free(memo, kind)
    if memo[kind] == nil then
        local ok, none = pcall(function()
            local G = reqscript('ai-military-gear')
            for _, id in ipairs(G.equipment_lists().items_unassigned[kind]) do
                local it = df.item.find(id)
                if it and G.metal_token(it) then return false end
            end
            return true
        end)
        memo[kind] = ok and none == true
    end
    return memo[kind]
end

-- Every filled place of the squads the AI dressed: f(key, position, unit, bare, given).
-- bare: a part he wears nothing on and his uniform has no piece for; given: a piece for every part.
-- (0.111, with gear_on) idle: a part he wears nothing on though a piece is given (it lies out of his reach, or in
-- another's hands: one man in each fort, 25 Dec); unworn: some given piece he doesn't have on.
local function each_place(f)
    local M = reqscript('ai-military')
    local look, free = M.gear_mode ~= nil and M.gear_mode() ~= false, {}
    for sid in pairs(M.ai_uniforms()) do
        local sq = df.squad.find(tonumber(sid) or -1)
        for i = 0, (sq and #sq.positions or 0) - 1 do
            local pos = sq.positions[i]
            local hf = pos.occupant ~= -1 and df.historical_figure.find(pos.occupant)
            local u = hf and df.unit.find(hf.unit_id)
            if u and dfhack.units.isActive(u) and not dfhack.units.isDead(u) then
                local worn, ids = worn_types(u)
                local bare, given, idle, unworn, vain = false, true, false, false, false
                for _, part in ipairs(PARTS) do
                    local have, his = 0, false
                    for _, spec in ipairs(pos.equipment.uniform[df.uniform_category[part[1]]]) do
                        if #spec.assigned > 0 then have = have + 1 end
                        for _, id in ipairs(spec.assigned) do his = his or ids[id] == true end
                    end
                    if have == 0 then given = false end
                    if have == 0 and not worn[part[2]] then bare, vain = true, vain or look and none_free(free, part[2]) end
                    if look and have > 0 and not worn[part[2]] then idle = true end
                    if look and have > 0 and not his and part[1] ~= 'shoes' then unworn = true end      -- (his own shoes keep the boots off)
                end
                f(sid .. ':' .. i, pos, u, bare, given, idle, unworn, vain)    -- (i from 0: a DF vector)
            end
        end
    end
end

local LEFT = -1        -- in the book: its man is gone, the place's uniform is still to be put back

-- Is this place's uniform worn over clothes by this file's choice? (ai-military-uniforms
-- replace_clothing leaves it.)
function over_clothes(squad_id, place)
    local at = store(DRESS_KEY)[tostring(squad_id) .. ':' .. tostring(place)]
    return at ~= nil and tonumber(at) ~= LEFT
end

local function gear_update()
    for _, f in ipairs({'armor', 'shoes', 'gloves', 'pants'}) do
        pcall(function() df.global.plotinfo.equipment.update[f] = true end)
    end
end

function dress(a, count_only)
    local dry, off = count_only or a.dry_run == true, a.off == true
    local over, now, live = store(DRESS_KEY), now_tick(), {}
    local out = {ok = true, dry_run = dry or nil, due = 0, back = 0, over = 0, bare = 0}
    each_place(function(key, pos, u, bare, given, idle, unworn, vain)
        live[key] = true
        local wait = vain and DAY or (bare and 1 or 2) * BARE_DAYS * DAY              -- (0.111) a piece just given is fetched first
        bare = bare or idle
        if bare then
            out.bare = out.bare + 1
            if not SEEN[key] or SEEN[key] > now then SEEN[key] = now end
        else
            SEEN[key] = nil
        end
        local at = tonumber(over[key])
        if at == LEFT then                                            -- (another man's exception, not his)
            at, out.back = nil, out.back + 1
            if not dry then pos.equipment.flags.replace_clothing = true; over[key] = nil end
        end
        if at then
            -- (0.118w) nor while he goes bare beside a piece given him: it would take the rest of his clothes too
            -- (0.111) given and not on him: he would stand bare again; a man off duty is not waited for for ever
            if off or (given and not bare and (now < at or now - at >= (unworn and 4 or 1) * OVER_DAYS * DAY)) then
                out.back = out.back + 1
                if not dry then pos.equipment.flags.replace_clothing = true; over[key] = nil end
            else
                out.over = out.over + 1
                if pos.equipment.flags.replace_clothing then          -- (a new uniform set it again)
                    out.due = out.due + 1
                    if not dry then pos.equipment.flags.replace_clothing = false end
                end
            end
        elseif not off and bare and now - SEEN[key] >= wait and pos.equipment.flags.replace_clothing then
            out.due = out.due + 1
            if not dry then
                pos.equipment.flags.replace_clothing = false
                over[key] = now
                out.over = out.over + 1
            end
        end
    end)
    local left = false
    for key in pairs(over) do                                         -- the man left the squad
        if not live[key] then
            local sid, i = key:match('^(%d+):(%d+)$')
            local sq = sid and df.squad.find(tonumber(sid))
            local pos = sq and tonumber(i) < #sq.positions and sq.positions[tonumber(i)] or nil
            if tonumber(over[key]) ~= LEFT then left = true end
            if pos then out.back = out.back + 1 end
            if pos and not dry then pos.equipment.flags.replace_clothing = true end
            over[key] = pos and dry and LEFT or nil
        end
    end
    if left and a.dry_run ~= true then U.site_put(DRESS_KEY, over) end     -- (a report only notes it; the action puts it back)
    if not dry then
        U.site_put(DRESS_KEY, over)
        if out.due + out.back > 0 then gear_update()
        else out.ok, out.rejected, out.error = false, true, 'no soldier\'s clothes to change' end
    end
    return out
end

---------------------------------------------------------------------------
-- Bins
---------------------------------------------------------------------------

local function goods_pile(sp)
    local f = sp.settings.flags
    return f.finished_goods and not (f.food or f.stone or f.wood or f.refuse or f.corpses)
end

local function empty_bin(it)
    local f = it.flags
    if f.forbid or f.dump or f.in_job or f.trader or f.in_building or f.removed or not f.on_ground then return false end
    return #dfhack.items.getContainedItems(it) == 0
end

-- {full = the piles full with no bin on them, empty = empty bins in no use (on no pile, or on
-- one that takes no bins and only stores them), made}
local function bin_state()
    local piles, out = {}, {full = 0, empty = 0, piles = 0, made = 0, list = {}}
    for _, sp in ipairs(df.global.world.buildings.other.STOCKPILE) do
        if goods_pile(sp) then
            table.insert(piles, sp)
            local used, bins, tiles = {}, 0, 0
            for _, it in ipairs(dfhack.buildings.getStockpileContents(sp)) do
                local x, y = dfhack.items.getPosition(it)
                if x then used[y * 4096 + x] = true end
                if df.item_type[it:getType()] == 'BIN' then bins = bins + 1 end
            end
            for x = sp.x1, sp.x2 do for y = sp.y1, sp.y2 do
                if dfhack.buildings.containsTile(sp, x, y) then
                    tiles = tiles + 1
                    if used[y * 4096 + x] then used.n = (used.n or 0) + 1 end
                end
            end end
            -- (0.111) four tiles of five: the last ones are always on some hauler's way (25 Dec: 10 of 114 free, 227 goods waiting)
            if tiles >= 6 and (used.n or 0) * 5 >= tiles * 4 and bins * 2 < tiles then
                out.full = out.full + 1
                table.insert(out.list, {sp = sp, singles = tiles - bins})
            end
        end
    end
    out.piles = #piles
    for _, it in ipairs(df.global.world.items.other.BIN) do
        if empty_bin(it) then
            local b = dfhack.buildings.findAtTile(xyz2pos(dfhack.items.getPosition(it)))
            if not (b and b:getType() == df.building_type.Stockpile and b.storage.max_bins > 0) then
                out.empty = out.empty + 1
            end
        end
    end
    for _, id in ipairs(store(BINS_KEY)) do if df.building.find(id) then out.made = out.made + 1 end end
    return out
end

-- (0.113) The bin piles of a fort begun before 0.113 took from the full goods piles by link, and so never got an empty
-- bin from anywhere else; three of them, and no better one was made. Those links come off, once in a fort's life: a
-- link the player makes after it stays, and so does any from a pile of another kind.
FREED_KEY = 'ai-overseer/bin-piles-freed'
function free_bin_piles()
    if store(FREED_KEY).done or reqscript('ai-status').is_halted() then return end
    local n = 0
    for _, id in ipairs(store(BINS_KEY)) do
        local b = df.building.find(id)
        if b and b:getType() == df.building_type.Stockpile then n = n + reqscript('ai-pile-links').unlink_pile(b, goods_pile) end
    end
    U.site_put(FREED_KEY, {done = true, links = n})
end

-- A small pile whose every tile takes a bin, near the fullest one: what is made from now on goes into its bins.
-- (0.113) Not linked to the full ones: a linked pile takes its empty bins from its links alone, and those have none.
function bin_pile(a)
    local st, dry = bin_state(), a.dry_run == true
    if st.full == 0 then return {ok = false, rejected = true, error = 'no goods pile is full without bins'} end
    if st.made >= 3 then return {ok = false, rejected = true, error = 'the fort has three piles of bins'} end
    table.sort(st.list, function(p, q) if p.singles ~= q.singles then return p.singles > q.singles end return p.sp.id < q.sp.id end)
    local B, S = reqscript('ai-builder'), reqscript('ai-food-store')
    local refused                          -- (0.111) one spot refused is not all: the smaller ones and the other piles are tried
    for _, row in ipairs(st.list) do
        local sp = row.sp
        local box = {x1 = sp.x1, y1 = sp.y1, x2 = sp.x2, y2 = sp.y2, z = sp.z}
        for _, wh in ipairs({{5, 5}, {5, 3}, {3, 5}, {4, 4}, {3, 3}}) do
            local r = S.inside_rect(box, wh[1], wh[2], 25)
            if r then
                local cell = {{x = 0, y = 0, text = ('g(%dx%d)'):format(r.w, r.h)}}
                local good, why = B.qf_try('place', cell, r.z, r.x, r.y, dry)
                if not good then refused = 'the game refused the pile (' .. tostring(why) .. ')' goto next_size end
                local out = {ok = true, dry_run = dry or nil, x = r.x, y = r.y, w = r.w, h = r.h}
                if dry then return out end
                local new = dfhack.buildings.findAtTile(xyz2pos(r.x, r.y, r.z))
                if not new or new:getType() ~= df.building_type.Stockpile then
                    return {ok = false, error = 'the new pile was not found'}
                end
                new.storage.max_bins = r.w * r.h
                local ids = store(BINS_KEY)
                table.insert(ids, new.id)
                U.site_put(BINS_KEY, ids)
                out.pile_id = new.id
                return out
            end
            ::next_size::
        end
    end
    return {ok = false, error = refused or 'no free roofed floor near the full goods piles'}
end

---------------------------------------------------------------------------
-- (0.111) Loose things sorted for the storage survey (ai-builder-rooms storage_survey)
---------------------------------------------------------------------------

-- Shirts, trousers and shoes of cloth or leather: DF puts them on a finished goods pile, never on an armour pile
-- (the probes of 25 Dec: 77 and 51 "pieces of armour" in the clothier's and the leatherworks, armour piles half empty).
function clothing(item)
    local ok, level = pcall(function() return item.subtype.armorlevel end)
    return ok and level == 0
end

-- The walk group most citizens stand in, or nil.
function home_group()
    local n, best = {}, nil
    for _, u in ipairs(U.report_citizens()) do
        local ok, g = pcall(function() return dfhack.maps.getWalkableGroup(xyz2pos(dfhack.units.getPosition(u))) end)
        if ok and g and g ~= 0 then
            n[g] = (n[g] or 0) + 1
            if not best or n[g] > n[best] then best = g end
        end
    end
    return best
end

-- sort(row, item[, x, y, z]) adds to a kind's row: clothes, clothes_in_workshops (both in `loose` already), and
-- cut_off, clothes_cut_off: those lying where the citizens can't walk. x nil: it lies in a workshop.
local ARMOUR = {ARMOR = true, HELM = true, PANTS = true, GLOVES = true, SHOES = true}
function loose_sorter()
    local ok, home = pcall(home_group)
    if not ok then home = nil end
    local function add(row, k) row[k] = (row[k] or 0) + 1 end
    return function(row, item, x, y, z)
        local okt, name = pcall(function() return df.item_type[item:getType()] end)
        local cloth = okt and ARMOUR[name] and clothing(item)
        if cloth then add(row, x and 'clothes' or 'clothes_in_workshops') end
        if x and home then
            local okg, g = pcall(function() return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) end)
            if okg and g ~= home then add(row, cloth and 'clothes_cut_off' or 'cut_off') end
        end
    end
end

---------------------------------------------------------------------------
-- A grazer without grass, the hungriest first: never a pet, a war or hunting animal, a named
-- one, one the AI keeps, or the last male or female of its kind; and only one that has itself
-- gone a.days without a pasture.
---------------------------------------------------------------------------

local BARE_KEY = 'ai-overseer/grazers-bare'      -- unit id -> the tick it was first seen without a pasture

-- Every grazer without a pasture and since when; those that got one, died or left are forgotten.
local function bare_since(units, now)
    local old, new, changed = store(BARE_KEY), {}, false
    for _, u in ipairs(units) do
        local key = tostring(u.id)
        local at = tonumber(old[key])
        if not at or at > now then at, changed = now, true end
        new[key] = at
    end
    for key in pairs(old) do if new[key] == nil then changed = true end end
    if changed then U.site_put(BARE_KEY, new) end
    return new
end

-- The ones the butcher may have, each with the days it has gone without: {{u, days}, ...}.
local function spare_grazers()
    local H, S = reqscript('ai-herd'), reqscript('ai-society')
    local kept = H.kept_all()
    local n = {}
    for _, u in ipairs(U.units_active()) do
        if H.fort_animal(u) and dfhack.units.isAdult(u) and not u.flags2.slaughter then
            local k = u.race .. ':' .. u.sex
            n[k] = (n[k] or 0) + 1
        end
    end
    local list, now, out, waiting = S.unpastured_grazers(), now_tick(), {}, false
    local since = bare_since(list, now)
    for _, u in ipairs(list) do
        if u.flags2.slaughter then waiting = true
        elseif not kept[u.id] and not dfhack.units.isWar(u) and not dfhack.units.isHunter(u) and not dfhack.units.isPet(u)
                and not u.name.has_name and dfhack.units.isAdult(u) and (n[u.race .. ':' .. u.sex] or 0) > 1 then
            table.insert(out, {u = u, days = (now - since[tostring(u.id)]) // DAY})
        end
    end
    return out, waiting
end

function cull(a)
    local list, waiting = spare_grazers()
    if waiting then return {ok = false, rejected = true, error = 'one already waits for the butcher'} end
    local best, most
    for _, r in ipairs(list) do
        if r.days >= (tonumber(a.days) or CULL_DAYS) then
            local hunger = r.u.counters2.hunger_timer
            if not most or hunger > most then best, most = r.u, hunger end
        end
    end
    if not best then return {ok = false, rejected = true, error = 'no spare grazer without grass'} end
    if a.dry_run ~= true then best.flags2.slaughter = true end
    return {ok = true, dry_run = a.dry_run == true or nil, unit_id = best.id, hunger = most}
end

---------------------------------------------------------------------------

local CACHE = {}
function report()
    local now = now_tick()
    if CACHE.out and now >= CACHE.t and now - CACHE.t < DAY // 2 then return CACHE.out end
    local out = {fields = true}
    local ok, d = pcall(dress, {}, true)
    out.dress = ok and {due = d.due, back = d.back, over = d.over, bare = d.bare} or {error = tostring(d):sub(1, 120)}
    if ok then out.dress.over = out.dress.over + d.back end
    local okb, b = pcall(bin_state)
    out.bins = okb and {full = b.full, empty = b.empty, piles = b.piles, made = b.made} or {error = tostring(b):sub(1, 120)}
    local okg, goods = pcall(function() return reqscript('ai-goods-piles').report() end)       -- (0.118) why goods stay in the shops
    out.goods = okg and goods or {error = tostring(goods):sub(1, 120)}
    local okh, spare, waiting = pcall(spare_grazers)
    if okh then
        out.herd = {days = {}}
        if not waiting then for _, r in ipairs(spare) do table.insert(out.herd.days, r.days) end end
    else out.herd = {error = tostring(spare):sub(1, 120)} end
    CACHE = {out = out, t = now}
    return out
end

local function acting(f)
    return function(a) local r = f(a); if a.dry_run ~= true then CACHE = {} end return r end
end

FEATURE = {
    name = 'stores',
    actions = {stores_fields = acting(fields), stores_dress = acting(function(a) return dress(a) end),
               stores_bin_pile = acting(bin_pile), stores_cull = acting(cull)},
    dry_ok = {'stores_fields', 'stores_dress', 'stores_bin_pile', 'stores_cull'},
    sections = {stores_watch = report},
    ensure = free_bin_piles,
}
