-- ai-builder-farms-crops: what grows where: the crops' seasons, each plot's crop set, the crops' and farms' reports.
--
-- (0.112) A part of ai-builder, not a script of its own: ai-builder.lua loads it into its own environment, right after
-- ai-builder-farms, so every name here is reqscript('ai-builder').name and the names defined there are in reach.

PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-farms-crops'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local ez, plant_flag = FARMS_PART_LOCALS.ez, FARMS_PART_LOCALS.plant_flag   -- the locals of ai-builder-farms

-- (0.105.5) May this plant be set on a plot at `place` (seasons aside)?
-- DF's own list: seeds (SEED), underground crops underground only, surface
-- crops on the surface in a biome they have, GOOD/EVIL/SAVAGE plants only
-- where the land is so. Biome unknown: any surface crop is let through.
function crop_grows_on(raw, place)
    if plant_flag(raw, 'SEED') == false then return false end
    local under = crop_underground(raw)
    if place.under then return under end
    if under then return false end
    if place.biome and plant_flag(raw, 'BIOME_' .. place.biome) == false then return false end
    local a = place.align
    if a then
        if plant_flag(raw, 'GOOD') and not a.good then return false end
        if plant_flag(raw, 'EVIL') and not a.evil then return false end
        if plant_flag(raw, 'SAVAGE') and not a.savage then return false end
    end
    return true
end

-- (0.105.5) Seeds the planters can take, by plant index (not held, see
-- item_held, nor rotten). seed_free: also for the plants in store.
function seed_free(it) return not (item_held(it) or it.flags.rotten) end
function seed_stock()
    local out = {}
    for _, it in ipairs(df.global.world.items.other.SEEDS) do
        if seed_free(it) then
            local idx = it:getMaterialIndex()
            out[idx] = (out[idx] or 0) + it:getStackSize()
        end
    end
    return out
end

function farm_plot_buildings()
    local out = {}
    for _, b in ipairs(df.global.world.buildings.all) do
        if b:getType() == df.building_type.FarmPlot then table.insert(out, b) end
    end
    return out
end

function current_season()
    return math.max(0, math.min(3, df.global.cur_year_tick // 100800))   -- 3 months of 28 days
end

-- (0.106) one crop a plot a season (ai-feat-farms), or nil: switched off, or the file is missing
local function settler(data)
    if data.settle == false then return nil end
    local ok, F = pcall(reqscript, 'ai-feat-farms')
    return ok and type(F) == 'table' and F.pick_record and F or nil
end
local function season_number() return (tonumber(df.global.cur_year) or 0) * 4 + current_season() end

local function plant_raw(idx)
    if not idx or idx < 0 then return nil end
    return df.plant_raw.find(idx)
end

function farm_crops_data()
    local d = site_get(FARM_CROPS_KEY)
    if type(d.set) ~= 'table' then d.set = {} end
    return d
end

-- (0.105.5) Per plot: where it is, what it holds each season, whether that
-- grows there, and what it could grow from the seeds in store (DF's menu).
function farm_plot_list(seeds, season, all)
    local out = {}
    -- (0.105.33 B4) the crops the AI set itself (ai_now: this season's is
    -- the AI's), so the brain asks for a drink swap only where the bridge makes one
    local okd, cd = pcall(farm_crops_data)
    local set = okd and type(cd) == 'table' and type(cd.set) == 'table' and cd.set or {}
    local F = okd and type(cd) == 'table' and settler(cd) or nil
    -- (0.117 speed) the crops in store that grow on such a place in season s, asked once: a fort's 35 plots are of two
    -- or three places (under ground or not, the biome, the land's kind), and each asked the raws for every seed kind
    local grown = {}
    local function growing(place, s)
        local a = place.align
        local k = ('%s|%s|%s|%s'):format(tostring(place.under), tostring(place.biome),
                                         a and ('%s%s%s'):format(tostring(a.good), tostring(a.evil), tostring(a.savage)) or '', s)
        local g = grown[k]
        if g then return g end
        g = {}
        for idx, c in pairs(seeds) do
            local r = c > 0 and plant_raw(idx)
            if r and crop_in_season(r, s) and crop_grows_on(r, place) then
                table.insert(g, {idx = idx, brews = plant_brews(r) ~= nil})
            end
        end
        grown[k] = g
        return g
    end
    for _, b in ipairs(farm_plot_buildings()) do
        if #out >= 40 and not all then break end
        local place = plot_place(b.centerx, b.centery, b.z)
        local p = {id = b.id, x = b.centerx, y = b.centery, elevation = ez(b.z),
                   tiles = (b.x2 - b.x1 + 1) * (b.y2 - b.y1 + 1),
                   underground = place.under, biome = place.biome and place.biome:lower() or nil,
                   crops = {}, options = 0, options_any = 0}
        local any = {}
        for s = 0, 3 do
            local id = b.plant_id[s]
            local raw = plant_raw(id)
            p.crops[s + 1] = raw and raw.id or ''
            local cands, nb = growing(place, s), 0
            local n = #cands
            for _, c in ipairs(cands) do
                any[c.idx] = true
                if s == season and c.brews then nb = nb + 1 end
            end
            if s == season then
                p.options = n
                -- (0.105.36) the brewable crops that grow on this plot this
                -- season (its biome too, as set_farm_crops tests it): the
                -- brain asks for a drink swap only where one can be made
                p.brew_options = nb
                p.fallow = raw == nil
                -- (0.105.7 review) a crop whose seeds have run out can't be
                -- sown again: not "fine" (no_seeds), so the plot is moved on
                p.ok_now = raw ~= nil and crop_in_season(raw, s) and crop_grows_on(raw, place)
                    and (seeds[id] or 0) > 0
                if raw ~= nil and (seeds[id] or 0) <= 0 then p.no_seeds = true end
                local mine = set[tostring(b.id)]
                p.ai_now = raw ~= nil and type(mine) == 'table' and mine[s + 1] == id or false
                -- (0.106) settled: this season's crop stands, nothing to ask
                if F and raw ~= nil and crop_in_season(raw, s) and crop_grows_on(raw, place) then
                    local left = F.fresh(F.pick_record(cd, tostring(b.id), s, season_number()), cands)
                    p.settled = F.crop_stands(true, seeds[id] or 0, b, #left)
                    p.brew_options = 0          -- only those it has not had this season
                    for _, c in ipairs(left) do if c.brews then p.brew_options = p.brew_options + 1 end end
                end
            end
        end
        for _ in pairs(any) do p.options_any = p.options_any + 1 end
        -- nothing the fort has seeds of grows here in any season (DF's menu
        -- shows only "Leave fallow")
        p.dead = p.options_any == 0 or nil
        -- (0.110, 1.13) sowing is what empties the store of seed: a crop in the ground now or lately
        pcall(function() local S = reqscript('ai-feat-farms'); p.lately = S.sown_lately(b) or nil; p.sown = S.sown(b) or nil end)
        table.insert(out, p)
    end
    return out
end

-- (0.105.5) Sets each farm plot's crop for every season where a crop the
-- fort has seeds of grows there, the current season first. A season's crop
-- is changed only when the slot is empty, holds a crop that can't grow
-- there, or holds the crop the AI set itself last time (a crop the player
-- chose that grows there is kept). The pick: while drink is short
-- (params.drink) the brewable crops first; a thread crop on one plot when
-- params.thread; else spread over the crops (fewest plots first, then the
-- most seeds). This season's seeds are shared out by the plots' tiles.
-- (0.105.24) params.variety: brewable crops first, one no plot grows yet
-- before a second plot of the same (drinks of several kinds).
function set_farm_crops(params, dry_run)
    local season = current_season()
    local seeds = seed_stock()
    local plots = farm_plot_buildings()
    if #plots == 0 then return {ok = false, error = 'the fort has no farm plots'} end
    local data = farm_crops_data()
    local F = settler(data)              -- (0.106)
    local kinds = params.variety == true and F and F.crop_kinds and F.crop_kinds(plots, plant_brews) or nil
    local left = {}
    for k, v in pairs(seeds) do left[k] = v end
    local used = {[0] = {}, {}, {}, {}}
    local thread_set = {}
    -- (0.105.31) seasons some plot already grows a fibre crop in (the mood
    -- reserve's plant cloth: params.thread swaps one AI-set plot to fibre
    -- only where none does)
    local thread_now = {}
    -- (0.107) params.thread_plots: this many; past the first only in seasons to come (nothing sown is lost)
    local function fibre_short(s, k)
        local n = (thread_now[s] or 0) + (thread_set[s] or 0)
        return n == 0 or (k > 0 and n < (tonumber(params.thread_plots) or 1))
    end
    for _, b in ipairs(plots) do
        for k = 0, 3 do
            local okr, r = pcall(plant_raw, b.plant_id[k])
            if okr and r and plant_thread(r) then thread_now[k] = (thread_now[k] or 0) + 1 end
        end
    end
    -- (0.105.31 reserve fixes) a plot season swapped back for drink
    -- (params.drink) belongs to the drink for that season and the next: the
    -- thread swap doesn't take it again (they swapped it to and fro each call)
    local okn, now_season = pcall(function() return (tonumber(df.global.cur_year) or 0) * 4 + season end)
    now_season = okn and now_season or season
    if type(data.drink_held) ~= 'table' then data.drink_held = {} end
    local changed, dead, kept, set_plots = 0, 0, 0, {}
    for _, b in ipairs(plots) do
        local place = plot_place(b.centerx, b.centery, b.z)
        local tiles = (b.x2 - b.x1 + 1) * (b.y2 - b.y1 + 1)
        local key = tostring(b.id)
        local mine = type(data.set[key]) == 'table' and data.set[key] or {}
        local held = type(data.drink_held[key]) == 'table' and data.drink_held[key] or {}
        local plot_out, any = {id = b.id, crops = {}}, false
        for k = 0, 3 do
            local s = (season + k) % 4
            local cands = {}
            for idx, n in pairs(seeds) do
                local r = n > 0 and plant_raw(idx)
                -- (0.105.6) A (2 Nov): the current season took a crop only while
                -- seeds were left over after the plots already sown; with 7 plump
                -- helmet seeds for 21 tiles two plots stayed bare while the report
                -- counted the crop as an option, and the rule fired every day. A
                -- plot with fewer seeds than tiles is still partly sown, so any
                -- seed in store will do; the leftover only orders the choice.
                if r and crop_in_season(r, s) and crop_grows_on(r, place) then
                    table.insert(cands, {idx = idx, raw = r, brews = plant_brews(r) ~= nil,
                                         thread = plant_thread(r), seeds = n,
                                         left = s == season and (left[idx] or 0) or n})
                end
            end
            if #cands > 0 then any = true end
            local cur = b.plant_id[s]
            local cur_raw = plant_raw(cur)
            -- (0.105.7 review) with no seed of it left in store the slot is as
            -- good as fallow: another crop with seeds goes in (if there is one)
            local cur_ok = cur_raw ~= nil and crop_in_season(cur_raw, s) and crop_grows_on(cur_raw, place)
            -- (0.106) decided once a season: no way back to a crop this plot has
            -- had this season, and a sown plot keeps its crop
            local rec = F and F.pick_record(data, key, s, now_season + k) or nil
            if rec then
                if cur_ok then
                    if not F.was_picked(rec, cur) then table.insert(rec.t, cur) end
                    cands = F.fresh(rec, cands)
                end
                cur_ok = cur_ok and F.crop_stands(k == 0, seeds[cur] or 0, b, #cands)
            else
                cur_ok = cur_ok and ((seeds[cur] or 0) > 0 or #cands == 0)
            end
            local ours = mine[s + 1] ~= nil and mine[s + 1] == cur
            -- the AI's own crop is kept too while it still grows there, unless
            -- drink is short and it doesn't brew while a brewable one could
            -- go in (no churn of plots already sown)
            local swap = false
            if cur_ok and ours and params.drink == true and plant_brews(cur_raw) == nil then
                for _, c in ipairs(cands) do if c.brews then swap = true break end end
            end
            -- (0.105.24) drink of one kind: B and E's dwarves upset by "the same
            -- old booze" (SameBooze, the worst stress in both, 2-5 Nov): with
            -- params.variety the AI's own brewable crop another plot already
            -- grows this season gives way to a brewable one nobody grows yet
            -- (0.109.1) not one plot a season but as many as the seeds sow (crop_kinds)
            if kinds then
                local other = cur_ok and ours and not swap and kinds.other(s, cur, cands, tiles)
                if other then cands, swap = {other}, true end
            elseif cur_ok and ours and not swap and params.variety == true and plant_brews(cur_raw) ~= nil
                    and (used[s][cur] or 0) >= 1 then
                for _, c in ipairs(cands) do
                    if c.brews and c.idx ~= cur and (used[s][c.idx] or 0) == 0 then swap = true break end
                end
            end
            -- (0.105.31) params.thread: one of the AI's own plots gives way to a
            -- fibre crop in a season no plot grows one (F, 8 Nov: a weaver's
            -- mood needed plant cloth, no fibre crop on any plot, and died)
            local drink_owns = tonumber(held[s + 1]) ~= nil and now_season - tonumber(held[s + 1]) <= 1
            if cur_ok and ours and not swap and params.thread == true and fibre_short(s, k)
                    and not plant_thread(cur_raw) and not drink_owns then
                for _, c in ipairs(cands) do
                    -- (0.118) never a brewable crop for one that isn't while drink is short: nothing swaps it back this season
                    if c.thread and (c.brews or params.drink ~= true or plant_brews(cur_raw) == nil) then swap = true break end
                end
            end
            if cur_ok and not swap then
                if not ours then kept = kept + 1 end
                used[s][cur] = (used[s][cur] or 0) + 1
                if s == season then left[cur] = (left[cur] or 0) - tiles end
                if ours then plot_out.crops[SEASON_FLAGS[s + 1]:lower()] = cur_raw.id end
            elseif #cands > 0 then
                local want_thread = params.thread == true and (not thread_set[s] or fibre_short(s, k))
                -- (0.107.1) DF empties a plot's four seasons as its building is finished:
                -- the crop the AI chose for it before goes back in, not another
                local again = cur_raw == nil and mine[s + 1] or nil
                table.sort(cands, function(a, c)
                    if (params.drink == true or params.variety == true) and a.brews ~= c.brews then return a.brews end
                    -- (0.105.24) variety: a brewable crop no plot grows yet this season first
                    if params.variety == true and a.brews and c.brews then
                        local ua, uc = used[s][a.idx] or 0, used[s][c.idx] or 0
                        if (ua == 0) ~= (uc == 0) then return ua == 0 end
                    end
                    if again and (a.idx == again) ~= (c.idx == again) then return a.idx == again end
                    if want_thread and a.thread ~= c.thread then return a.thread end
                    -- (0.105.6) a crop with seeds left over first, then the least used
                    if (a.left > 0) ~= (c.left > 0) then return a.left > 0 end
                    local ua, uc = used[s][a.idx] or 0, used[s][c.idx] or 0
                    if ua ~= uc then return ua < uc end
                    if a.seeds ~= c.seeds then return a.seeds > c.seeds end
                    return a.idx < c.idx
                end)
                local pick = cands[1]
                -- (0.105.31 reserve fixes) swapped back for drink: the drink's for a season
                if swap and params.drink == true and pick.brews and pick.idx ~= cur then held[s + 1] = now_season end
                used[s][pick.idx] = (used[s][pick.idx] or 0) + 1
                if pick.thread then thread_set[s] = (thread_set[s] or 0) + (pick.idx ~= cur and 1 or 0) end
                if s == season then left[pick.idx] = (left[pick.idx] or 0) - tiles end
                if pick.idx ~= cur then
                    changed = changed + 1
                    if not dry_run then b.plant_id[s] = pick.idx end
                end
                mine[s + 1] = pick.idx
                if rec and not F.was_picked(rec, pick.idx) then table.insert(rec.t, pick.idx) end
                plot_out.crops[SEASON_FLAGS[s + 1]:lower()] = pick.raw.id
            end
        end
        if not any then dead = dead + 1 end
        data.set[key] = mine
        data.drink_held[key] = next(held) and held or nil
        table.insert(set_plots, plot_out)
    end
    local out = {ok = true, plots = #plots, changed = changed, kept = kept, dead = dead > 0 and dead or nil,
                 dry_run = dry_run or nil, set = set_plots}
    local any_set = false
    for _, p in ipairs(set_plots) do if next(p.crops) then any_set = true break end end
    -- (0.105.31 reserve fixes) a fibre crop asked and none grows on any plot
    -- this season (no fibre seed grows where the plots are, or the plots are
    -- the drink's): said, so the brain waits for the next season
    if params.thread == true and not thread_now[season] and not thread_set[season] then
        out.thread_none = true
        out.reason = 'no fibre crop the fort has seeds of can go on its plots this season '
            .. '(none grows where they are, or the plots are kept for drink)'
    end
    if changed == 0 and kept == 0 and not any_set then
        out.ok, out.error = false, ('no crop the fort has seeds of grows on any of its %d plot(s) '
            .. '(underground crops need underground plots)'):format(#plots)
        return out
    end
    if not dry_run then
        -- (0.105.33 L5) plots gone since: their entries dropped (the site data
        -- grew without bound)
        local live = {}
        for _, b in ipairs(plots) do live[tostring(b.id)] = true end
        for _, t in ipairs({data.set, data.drink_held, data.picks or {}}) do
            local gone = {}
            for k in pairs(t) do if not live[tostring(k)] then table.insert(gone, k) end end
            for _, k in ipairs(gone) do t[k] = nil end
        end
        data.ai = true
        site_put(FARM_CROPS_KEY, data)
    end
    return out
end


-- (0.99.6) The crops the fort has seeds for: seeds and stock of each, what it
-- brews from, the seasons it grows in, above or below ground; and what the
-- plots grow this season. For steering autofarm toward drink.
local function crops_report()
    local crops, other = {}, df.global.world.items.other
    local by_idx = {}                    -- (0.117 speed) a kind's raws looked up once, not for each of 2,000 plants
    local function crop(idx)
        if by_idx[idx] then return by_idx[idx] end
        local raw = df.plant_raw.find(idx)
        if not raw then return nil end
        local c = crops[raw.id]
        if not c then
            -- (0.105.5) Hammerstirred (2 Nov): every crop showed all four
            -- seasons and plump helmets "surface": read through the same
            -- tests set_farm_crops uses (crop_in_season, crop_underground)
            local seasons = {}
            for k = 0, 3 do
                if crop_in_season(raw, k) then table.insert(seasons, SEASON_FLAGS[k + 1]:lower()) end
            end
            local under = crop_underground(raw)
            c = {name = raw.name, seeds = 0, stock = 0, brews = plant_brews(raw), seasons = seasons,
                 underground = under, planted = 0, thread = plant_thread(raw) or nil,
                 seed = plant_flag(raw, 'SEED') ~= false or nil}
            crops[raw.id] = c
        end
        by_idx[idx] = c
        return c
    end
    for _, it in ipairs(other.SEEDS) do
        if seed_free(it) then
            local c = crop(it:getMaterialIndex())
            if c then c.seeds = c.seeds + it:getStackSize() end
        end
    end
    for _, it in ipairs(other.PLANT) do
        if seed_free(it) then
            local c = crop(it:getMaterialIndex())       -- (0.111) with every seed sown too: 2,800 plump helmets read as 0
            if c then c.stock = c.stock + it:getStackSize() end
        end
    end
    local season = current_season()
    local plots_under, plots_above = 0, 0
    for _, b in ipairs(farm_plot_buildings()) do
        -- (0.105.5) DF's own underground test for the plot (plot_place)
        if plot_place(b.centerx, b.centery, b.z).under then plots_under = plots_under + 1
        else plots_above = plots_above + 1 end
        local id = b.plant_id[season]
        if id and id >= 0 then
            local c = crop(id)
            if c then c.planted = c.planted + 1 end
        end
    end
    -- (0.105.5) per plot: its crops by season, whether this season's grows
    -- there, how many crops in store could, and plots where none ever could
    local okp, list = pcall(farm_plot_list, seed_stock(), season, true)
    local out = {crops = crops, season = SEASON_FLAGS[season + 1]:lower(),
                 plots_underground = plots_under, plots_surface = plots_above}
    if okp then
        out.plot_list = list
        local fallow, dead, wrong = 0, 0, 0
        for _, p in ipairs(list) do
            if p.dead then dead = dead + 1
            elseif p.fallow then fallow = fallow + 1
            elseif not p.ok_now then wrong = wrong + 1 end
        end
        out.plots_fallow, out.plots_dead, out.plots_wrong = fallow, dead, wrong
        -- fallow plots that could grow something this season
        local idle = 0
        for _, p in ipairs(list) do
            if not p.dead and (p.fallow or not p.ok_now) and p.options > 0 then idle = idle + 1 end
        end
        out.plots_idle = idle
    else
        out.plot_list_error = tostring(list):sub(1, 120)
    end
    return out
end

-- Report section: the fort's farm plots (built or still waiting to be built).
function farms_report()
    local plots, tiles, built = 0, 0, 0
    for _, b in ipairs(df.global.world.buildings.all) do
        if b:getType() == df.building_type.FarmPlot then
            plots = plots + 1
            tiles = tiles + (b.x2 - b.x1 + 1) * (b.y2 - b.y1 + 1)
            if b.flags.exists then built = built + 1 end
        end
    end
    local out = {plots = plots, tiles = tiles, built = built}
    pcall(function() out.settle = settler(farm_crops_data()) ~= nil end)      -- (0.106) whatever the crops say
    local ok, cr = pcall(crops_report)
    if ok and cr then
        out.crops, out.season = cr.crops, cr.season
        out.plots_underground, out.plots_surface = cr.plots_underground, cr.plots_surface
        -- (0.105.5) the plots one by one, and the counts the planner reads
        out.plot_list, out.plot_list_error = cr.plot_list, cr.plot_list_error
        out.plots_fallow, out.plots_dead, out.plots_wrong, out.plots_idle =
            cr.plots_fallow, cr.plots_dead, cr.plots_wrong, cr.plots_idle
        out.crops_by_ai = farm_crops_data().ai == true or nil
        -- (r2h6) the plants whose seeds the AI keeps from the cooks (the
        -- bridge's seed_reserve, site data ai-overseer/kitchen-seeds)
        local okb, held = pcall(function()
            local d = dfhack.persistent.getSiteData('ai-overseer/kitchen-seeds', {bans = {}})
            local ids = {}
            for id in pairs(type(d) == 'table' and type(d.bans) == 'table' and d.bans or {}) do
                table.insert(ids, tostring(id))
            end
            table.sort(ids)
            return ids
        end)
        out.seed_bans = okb and held or nil
    else
        out.crops_error = tostring(cr):sub(1, 120)
    end
    return out
end
